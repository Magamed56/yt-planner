#!/usr/bin/env python3
"""Всё, что в выпуске «Мыльный пузырь на морозе» рисуется кодом. Локально и бесплатно: numpy, Pillow, ffmpeg, shorts/fx.

    python3 -I shorts/08-bubble/build/draw.py <папка картинок> <папка для клипов> [--cfg build/ru-q.json] [имена…]
    python3 -I shorts/08-bubble/build/draw.py                       # картинки frames/, клипы overlays/, все клипы и звуки
    python3 -I shorts/08-bubble/build/draw.py frames overlays front heat sheet

Клипы 1080×1920, 24 к/с, H.264 (имя файла = имя клипа + .mp4):
  hook     радужный пузырь, по которому снизу уже ползут кристаллы — под вопрос в начале
  b01      герой выдувает пузырь: пар изо рта, снег, плёнка переливается, значок «−20°»
  front    кромка льда b02 → b03: перистые языки ползут снизу вверх, кромка светится
  globe    оторвавшиеся льдинки кружат по пузырю, как снег в стеклянном шаре
  heat     стоп-кадр-схема: тёплое пятно у основания, течения вверх по меридианам, льдинки уносит
  fast     ускорение времени: лёд b03 → b04 доходит до макушки, по нему пробегают искорки
  b06      друг тянется потрогать: снег, блики на ледяном шаре
  shatter  b04 → b05: шар хрупко осыпается
  b07      развязка: наезд на лица, последние льдинки
  sounds   audio/sfx/bubble-*.wav — хруст, звон, ветер, потрескивание (синтез, чужих записей нет)
  sheet    контактный лист готовых клипов → <папка для клипов>/sheet.jpg

Времена событий внутри клипов — блок TIMES ниже (секунды от начала клипа), по умолчанию русский дубль.
Для другого языка времена лежат в настройках сборки: "_draw": {"tag": "en", "front": {...}, "heat": {...}, ...} —
клипы, названные в "_draw", пишутся с хвостом «-en» (front-en.mp4). То же можно задать в командной строке: heat.flow=2.6.
Клип должен быть не короче своего сегмента в build/<язык>.json.

Лёд не нарисован кодом: он берётся с картинок b03/b04. Код ведёт кромку (по высоте пузыря, с забеганием вперёд
по светлым «перьям» самой картинки), светит её, двигает цвет плёнки, льдинки, стрелки и осколки.
"""
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))       # папка shorts/ (с -I её нет в путях)
from fx import core, diagram, freeze, hud, particles, sound  # noqa: E402

EP = Path(__file__).resolve().parent.parent
W, H, FPS = core.W, core.H, core.FPS

# ================= 1. Под картинки (px кадра 1080×1920) =================
BUBBLE = (539, 1109, 372)       # макро b02–b05: центр и радиус пузыря. Измерено подгонкой окружности:
#                                 b02 (539, 1111, 372), b03 (539, 1110, 371), b04 (538, 1106, 372), b05 (537, 1105, 371)
SNOWLINE = 0.09                 # ниже этой доли высоты пузырь спрятан в снегу (0 — низ окружности, 1 — макушка)
HALF = 0.56                     # докуда доходит лёд на b03 (кончики перьев)
POKE = (0.15, -0.72)            # откуда бегут трещины при поломке — в радиусах от центра (дыра на b05 сверху)
B01_BUBBLE = (857, 904, 188)    # b01: пузырь у палочки
MOUTH = (432, 972)              # b01: откуда идёт пар (перед губами)
BREATH = -7                     # куда дует герой, градусы (0 — вправо, −90 — вверх)
B06_BUBBLE = (547, 1371, 143)   # b06: ледяной шар на перилах
B07_SHARDS = (560, 1490)        # b07: кучка осколков на перилах
BADGE = {"center": (800, 610), "size": 128}     # значок «−20°» на b01: над пузырём, ниже полосы подписей
FF_AT = (150, 640)              # значок «▶▶» в клипе fast
# Где снег НЕ идёт (лица и ладонь): эллипсы (cx, cy, rx, ry)
NO_SNOW = {
    "b01": [(250, 860, 270, 300), (857, 904, 215, 215)],
    "b06": [(300, 900, 230, 270), (860, 960, 230, 270), (490, 1010, 110, 150)],
    "b07": [(280, 890, 230, 270), (850, 970, 230, 270), (500, 1010, 110, 150)],
}

# ================= 2. Времена (секунды от начала клипа; русский дубль) =================
TIMES = {
    "hook": {"len": 2.9, "keys": [(0.0, 0.25), (0.8, 0.32), (1.2, 0.34), (2.8, 0.47)]},
    "b01": {"len": 2.6, "badge": 0.2, "breath": [(0.0, 0.75), (1.35, 2.0)]},
    # keys — ход кромки: (секунда, доля высоты пузыря[, плавность]); идёт рывками, как настоящий лёд
    "front": {"len": 3.4, "keys": [(0.7, SNOWLINE), (1.2, 0.21, "out"), (1.55, 0.25), (2.1, 0.41), (2.35, 0.44), (2.7, HALF + 0.02)]},
    "globe": {"len": 5.2, "first": 0.25, "full": 3.0},
    "heat": {"len": 5.3, "warm": 0.6, "flow": 2.4, "ice": 3.45},
    "fast": {"len": 2.8, "keys": [(0.1, SNOWLINE), (0.85, 0.5), (1.75, 1.1)], "shine": 1.85},
    "b06": {"len": 2.1},
    "shatter": {"len": 1.0, "at": 0.125},
    "b07": {"len": 2.4},
}
ORDER = ["hook", "b01", "front", "globe", "heat", "fast", "b06", "shatter", "b07"]
PICS = {"b01": "b01-blow", "b02": "b02-macro-liquid", "b03": "b03-macro-half", "b04": "b04-macro-frozen",
        "b05": "b05-macro-broken", "b06": "b06-poke", "b07": "b07-deadpan"}

LEAD, WOB, SOFT = 0.075, 0.05, 0.012    # насколько перья забегают вперёд кромки, её неровность и резкость (доли высоты пузыря)
ICE_EDGE, ICE_HALO, ICE_FRESH = (200, 235, 255), (95, 175, 255), (130, 165, 205)
WARM, HOT = (255, 128, 40), (255, 214, 150)
FLOW_LAMS = (0.0, -0.62, 0.62, -1.12, 1.12)  # меридианы стрелок течения (долгота, радианы; 0 — к зрителю), середина первой
FLOW = 3.6                              # за сколько секунд цвета плёнки проходят полный круг


# ================= 3. Мелкие кирпичи =================
def sstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def nframes(sec):
    return max(1, round(sec * FPS))


def keys_s(pairs):
    """[(секунда, значение[, плавность]), …] → ключи по кадрам для core.track."""
    return [(k[0] * FPS, *k[1:]) for k in pairs]


def blur(a, r, lo=0.0, hi=1.0):
    """Размытие поля по Гауссу; поле лежит в [lo, hi] (Pillow размывает только 8-битные картинки)."""
    im = Image.fromarray(np.clip((a - lo) * (255.0 / (hi - lo)), 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), dtype=np.float32) * ((hi - lo) / 255.0) + lo


def noise(shape, cell, seed):
    """Плавный шум 0…1: случайная сетка с шагом cell, растянутая до размера shape."""
    rng = np.random.default_rng(seed)
    h, w = shape
    small = Image.fromarray((rng.random((h // cell + 3, w // cell + 3)) * 255).astype(np.uint8))
    return np.asarray(small.resize((w, h), Image.BICUBIC), dtype=np.float32) / 255


def splat(buf, x, y, r, a, soft=1.0, tx=0.0, ty=0.0):
    """Мягкая точка в буфер яркости (по максимуму — без пересвета); (tx, ty) — хвост-штрих."""
    pad = r + soft + 1.0
    x0, x1 = int(math.floor(min(x, x + tx) - pad)), int(math.ceil(max(x, x + tx) + pad)) + 1
    y0, y1 = int(math.floor(min(y, y + ty) - pad)), int(math.ceil(max(y, y + ty) + pad)) + 1
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, buf.shape[1]), min(y1, buf.shape[0])
    if x0 >= x1 or y0 >= y1 or a <= 0:
        return
    dx = np.arange(x0, x1, dtype=np.float32) - x
    dy = (np.arange(y0, y1, dtype=np.float32) - y)[:, None]
    if tx == 0.0 and ty == 0.0:
        s = np.clip((r - np.hypot(dx, dy)) / soft + 0.5, 0, 1) * a
    else:
        h = np.clip((dx * tx + dy * ty) / (tx * tx + ty * ty), 0, 1)
        s = np.clip((r * (1 - 0.5 * h) - np.hypot(dx - h * tx, dy - h * ty)) / soft + 0.5, 0, 1) * (a * (1 - 0.7 * h))
    view = buf[y0:y1, x0:x1]
    np.maximum(view, s, out=view)


_STARS = {}


def star(buf, x, y, size, a):
    """Искорка-звёздочка с четырьмя лучами (блик на льду)."""
    key = max(3, int(round(size)))
    if key not in _STARS:
        k = int(key * 2.4)
        yy, xx = np.mgrid[-k:k + 1, -k:k + 1].astype(np.float32)
        ray = np.exp(-np.abs(xx) / (key * 0.055 + 0.7)) * np.exp(-np.abs(yy) / (key * 0.6))
        ray += np.exp(-np.abs(yy) / (key * 0.055 + 0.7)) * np.exp(-np.abs(xx) / (key * 0.6))
        _STARS[key] = np.clip(np.exp(-(xx * xx + yy * yy) / (2 * (key * 0.17) ** 2)) + 0.85 * ray, 0, 1)
    sp = _STARS[key]
    k = sp.shape[0] // 2
    xi, yi = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(xi - k, 0), max(yi - k, 0), min(xi + k + 1, buf.shape[1]), min(yi + k + 1, buf.shape[0])
    if x0 >= x1 or y0 >= y1 or a <= 0:
        return
    view = buf[y0:y1, x0:x1]
    np.maximum(view, sp[y0 - yi + k:y1 - yi + k, x0 - xi + k:x1 - xi + k] * a, out=view)


def _chroma(P):
    R, G, B = P[..., 0], P[..., 1], P[..., 2]
    return 0.299 * R + 0.587 * G + 0.114 * B, 0.596 * R - 0.274 * G - 0.322 * B, 0.211 * R - 0.523 * G + 0.312 * B


def swirl_mask(P, ball, belt=True):
    """Где на пузыре радужные разводы плёнки (0…1). Огни и окна, видные сквозь пузырь, в маску не попадают:
    их цвет меняться не должен. belt=True — огни ищем только в средней полосе диска (боке на макрокартинках)."""
    R, B = P[..., 0], P[..., 2]
    _, I, Q = _chroma(P)
    dev = np.hypot(I - blur(I, 26, -160, 160), Q - blur(Q, 26, -160, 160))
    rainbow = np.clip(blur(sstep((dev - 10) / 18), 12) * 1.7, 0, 1)
    lights = np.clip(blur(sstep((R - B - 60) / 50) * sstep((R - 150) / 50), 18) * 6.0, 0, 1)
    if belt:
        lights = lights * (1 - sstep((np.abs(ball.v + 0.05) - 0.30) / 0.12))
    return rainbow * (1 - lights) * ball.disk * sstep((0.96 - ball.r) / 0.07)


def film_flow(P, t, where, n):
    """Переливы мыльной плёнки: радужные разводы «текут». P — окно кадра float32 (меняется на месте), where — где (0…1).

    Поворачивается не сам цвет, а его отличие от среднего вокруг: разводы идут по кругу радуги, а небо, видное
    сквозь пузырь, остаётся своим. Где именно разводы — см. swirl_mask().
    """
    Y, I, Q = _chroma(P)
    Ib, Qb = blur(I, 26, -160, 160), blur(Q, 26, -160, 160)
    Di, Dq = I - Ib, Q - Qb
    th = (2 * math.pi * t / FLOW) * (0.6 + 0.8 * n) * where
    c, s = np.cos(th), np.sin(th)
    I2, Q2 = Ib + c * Di - s * Dq, Qb + s * Di + c * Dq
    P[..., 0] = Y + 0.956 * I2 + 0.621 * Q2
    P[..., 1] = Y - 0.272 * I2 - 0.647 * Q2
    P[..., 2] = Y - 1.106 * I2 + 1.703 * Q2


def paint(P, buf, color):
    """Красит окно кадра к цвету там, где буфер не пуст."""
    P += (np.asarray(color, dtype=np.float32) - P) * np.clip(buf, 0, 1)[..., None]


# ================= 4. Пузырь: геометрия, кромка льда, льдинки =================
class Ball:
    """Окно кадра вокруг пузыря и всё, что про него надо знать: где диск, какая там высота, шум для неровностей."""

    def __init__(self, bubble=BUBBLE, pad=70, seed=3):
        self.cx, self.cy, self.R = cx, cy, R = bubble
        self.x0, self.y0 = max(int(cx - R) - pad, 0), max(int(cy - R) - pad, 0)
        self.x1, self.y1 = min(int(cx + R) + pad + 1, W), min(int(cy + R) + pad + 1, H)
        self.sl = (slice(self.y0, self.y1), slice(self.x0, self.x1))
        xs = (np.arange(self.x0, self.x1, dtype=np.float32) + 0.5 - cx) / R
        ys = (np.arange(self.y0, self.y1, dtype=np.float32) + 0.5 - cy) / R
        self.u, self.v = np.meshgrid(xs, ys)
        self.r = np.hypot(self.u, self.v)
        self.disk = np.clip((1 - self.r) * R / 3 + 0.5, 0, 1)          # мягкий край диска
        self.a = (1 - self.v) / 2                                      # высота: 0 — низ, 1 — макушка
        self.n1, self.n2 = noise(self.u.shape, 110, seed), noise(self.u.shape, 64, seed + 1)

    def project(self, lam, phi):
        """Точка сферы (долгота: 0 — к зрителю; широта: 0 — экватор; радианы) → x, y в окне и глубина −1…1 (плюс — ближняя сторона)."""
        cf = np.cos(phi)
        return self.cx - self.x0 + self.R * cf * np.sin(lam), self.cy - self.y0 - self.R * np.sin(phi), cf * np.cos(lam)


class Ice:
    """Лёд картинки B наползает на картинку A внутри диска пузыря; вне диска картинки плавно сменяются."""

    def __init__(self, ball, A, B):
        self.ball, self.A, self.B = ball, A, B
        self.Af, self.Bf = A[ball.sl].astype(np.float32), B[ball.sl].astype(np.float32)
        light = self.Bf.min(axis=2)                                   # перья льда — самое белое на картинке
        spine = np.clip((light - blur(light, 22, 0, 255)) / 40, 0, 1)
        self.S = np.clip(blur(spine, 2.2) * 1.5, 0, 1)
        self.T = ball.a - LEAD * self.S + WOB * (ball.n1 - 0.5)       # «когда сюда дойдёт лёд»: перья — раньше
        self.swirl = swirl_mask(self.Af, ball)
        self._full = None

    def crisp(self, p):
        return sstep((p - self.T) / SOFT + 0.5) * self.ball.disk

    def patch(self, p, t, g=0.0, old=None, g_old=1.0, flow=1.0, glow=1.0):
        """Окно пузыря на ходу кромки p. g — общий переход к B (0…1); old — маска льда, который уже был на A:
        там картинка меняется плавно (g_old), а не по кромке. Возвращает окно float32 и маску льда."""
        ball = self.ball
        crisp = self.crisp(p)
        w = crisp if old is None else crisp * (1 - old * (1 - g_old))
        w = np.maximum(w, g)
        P = self.Af + (self.Bf - self.Af) * w[..., None]
        if flow > 0:
            film_flow(P, t * flow, self.swirl * (1 - crisp), ball.n2)
        if glow > 0:
            d = p - self.T
            icy = np.clip(0.3 + self.S, 0, 1) * ball.disk
            edge = np.exp(-((d - 0.006) / 0.012) ** 2) * icy
            fresh = np.clip(1 - d / 0.11, 0, 1) * crisp * self.S
            P += (edge * 0.8 * glow)[..., None] * np.asarray(ICE_EDGE, dtype=np.float32)
            P += (blur(edge, 7) * 1.1 * glow)[..., None] * np.asarray(ICE_HALO, dtype=np.float32)
            P += (fresh * 0.55 * glow)[..., None] * np.asarray(ICE_FRESH, dtype=np.float32)
        return P, crisp

    def frame(self, P, g=0.0):
        """Целый кадр: вне окна — A, B или их смесь; в окне — P."""
        if g <= 0:
            out = self.A.copy()
        elif g >= 1:
            out = self.B.copy()
        else:
            if self._full is None:
                self._full = (self.A.astype(np.float32), self.B.astype(np.float32) - self.A.astype(np.float32))
            out = (self._full[0] + self._full[1] * g + 0.5).astype(np.uint8)
        out[self.ball.sl] = np.clip(P + 0.5, 0, 255).astype(np.uint8)
        return out


class Flakes:
    """Льдинки на поверхности пузыря. Ближняя сторона — ярче и крупнее, дальняя — тусклее и мельче.

    mode="swirl" — отрываются от кромки льда и кружат вихрем, как снег в стеклянном шаре (число растёт);
    mode="rise"  — их несёт течением вверх по меридианам (схема с теплом).
    """

    def __init__(self, ball, n, seed, dur, mode="swirl", start=0.0, base=HALF, full=None):
        rng = np.random.default_rng(seed)
        self.ball, self.mode, self.n = ball, mode, n
        self.phi0 = math.asin(min(max(2 * base - 1, -1), 1)) - 0.06
        self.lam0 = rng.uniform(-math.pi, math.pi, n)
        self.size = np.where(rng.random(n) < 0.12, rng.uniform(6.5, 10.0, n), rng.uniform(2.6, 5.6, n))
        self.bright = rng.uniform(0.55, 1.0, n)
        self.spin, self.sph = rng.uniform(4, 11, n), rng.uniform(0, 2 * math.pi, n)
        self.ph = rng.uniform(0, 2 * math.pi, n)
        if mode == "swirl":
            full = full or dur * 0.6
            self.born = start + full * rng.random(n) ** 0.55          # сначала редкие, потом всё гуще
            self.born[:max(3, n // 40)] = start + rng.uniform(0, 0.25, max(3, n // 40))
            self.omega = 1.55 * rng.uniform(0.55, 1.35, n)            # вихрь крутится в одну сторону
            self.hmax = (1.42 - self.phi0) * rng.uniform(0.15, 1.0, n) ** 0.7
            self.per = rng.uniform(2.6, 5.0, n)
            self.eps, self.we = rng.uniform(0.02, 0.085, n), rng.uniform(3, 7, n) * rng.choice([-1, 1], n)
        else:
            self.lam0 = rng.choice(FLOW_LAMS, n) + rng.normal(0, 0.09, n)      # по тем же меридианам, что стрелки
            self.life = rng.uniform(1.2, 2.0, n)
            self.born = start + rng.uniform(0, 1, n) * self.life

    def draw(self, t, hide=None):
        """Два буфера яркости (дальняя сторона, ближняя) на момент t. hide — маска, за которой дальних не видно (лёд)."""
        ball = self.ball
        far, near = np.zeros(ball.u.shape, dtype=np.float32), np.zeros(ball.u.shape, dtype=np.float32)
        age = t - self.born
        if self.mode == "swirl":
            live = age > 0
            q = 0.5 - 0.5 * np.cos(2 * math.pi * age / self.per)
            phi = self.phi0 + 0.05 + self.hmax * (0.12 + 0.88 * q ** 0.8) * sstep(age / 0.9)
            lam = self.lam0 + self.omega * age + 0.3 * np.sin(4 * math.pi * age / self.per + self.ph)
            phi = phi + self.eps * np.sin(self.we * age + self.ph)
            lam = lam + self.eps * np.cos(self.we * age + self.ph) / np.maximum(np.cos(phi), 0.3)
            fade = sstep(age / 0.12) * (1 + 1.6 * np.exp(-np.maximum(age, 0) / 0.14))      # отрыв — вспышка
        else:
            live = age > 0
            age = np.where(live, age % self.life, 0)
            k = age / self.life
            phi = self.phi0 + 0.03 + (1.32 - self.phi0) * k ** 0.85
            lam = self.lam0 + 0.07 * np.sin(3.0 * age + self.ph)
            fade = sstep(k / 0.15) * sstep((1 - k) / 0.25)
        phi = np.minimum(phi, 1.5)
        x, y, z = ball.project(lam, phi)
        tw = 0.5 + 0.5 * np.abs(np.sin(self.spin * t + self.sph)) ** 3                      # льдинка поворачивается и сверкает
        ang = self.spin * 0.35 * t + self.sph
        for i in np.flatnonzero(live):
            zi = float(z[i])
            edge = 0.35 + 0.65 * min(abs(zi) * 2.2, 1.0)                                    # у края диска льдинка видна с ребра
            a = float(self.bright[i] * tw[i] * fade[i]) * edge
            r = float(self.size[i])
            if zi >= 0:
                r *= 0.8 + 0.5 * zi
                ln = r * 1.5
                splat(near, x[i], y[i], r * 2.3, a * 0.22, soft=r * 2.0)                    # ореол
                splat(near, x[i] - math.cos(ang[i]) * ln / 2, y[i] - math.sin(ang[i]) * ln / 2, r * 0.75, min(a, 1.0), soft=1.0,
                      tx=math.cos(ang[i]) * ln, ty=math.sin(ang[i]) * ln)
            else:
                if hide is not None and hide[min(max(int(y[i]), 0), hide.shape[0] - 1), min(max(int(x[i]), 0), hide.shape[1] - 1)] > 0.5:
                    continue
                splat(far, x[i], y[i], r * 0.62, a * 0.5, soft=1.6)
        return far, near


def put_flakes(P, bufs):
    paint(P, bufs[0], (165, 195, 240))
    paint(P, bufs[1], (250, 253, 255))


def macro_camera(frames, keys):
    """Камера по макрокартинке; ключи [(секунда, cx, cy, zoom[, плавность])]."""
    return core.camera(frames, keys=[(k[0] * FPS, *k[1:]) for k in keys])


def snow_warp(frames, tau, count=150, wind=-28.0, seed=11):
    """Снег, у которого время идёт по-своему: tau(i) — «секунды снегопада» на кадре i. При ускорении времени снежинки
    вытягиваются в штрихи (путь за кадр). Слои — те же, что у fx.particles.snow."""
    rng = np.random.default_rng(seed)
    mx, my = 120, 60
    lx, ly = W + 2 * mx, H + 2 * my
    parts = []
    for share, rr, soft, vv, aa in particles.SNOW_LAYERS:
        for _ in range(round(count * share)):
            parts.append((rng.uniform(0, lx), rng.uniform(0, ly), rng.uniform(*vv), rng.uniform(*rr), soft, rng.uniform(*aa),
                          rng.uniform(5, 14), rng.uniform(1.6, 3.2), rng.uniform(0, 2 * math.pi)))
    for i, frame in enumerate(frames):
        t, dt = tau(i), tau(i) - tau(i - 1)
        buf = np.zeros(frame.shape[:2], dtype=np.float32)
        for x0, y0, v, r, soft, alpha, amp, per, ph in parts:
            s = (y0 + v * t) % ly
            x = (x0 + wind * (s / v) + amp * math.sin(2 * math.pi * t / per + ph)) % lx - mx
            tail = v * dt * 0.8
            if tail > 3 * r:
                splat(buf, x, s - my, r, alpha * 0.8, soft, -wind * dt * 0.8, -tail)
            else:
                splat(buf, x, s - my, r, alpha, soft)
        out = frame.astype(np.float32)
        paint(out, buf, particles.SNOW_COLOR)
        yield np.clip(out + 0.5, 0, 255).astype(np.uint8)


# ================= 5. Значки (только цифры и знаки) =================
def badge(frames, at=5, until=None, center=None, size=None, low=-20):
    """Значок температуры «−20°»: число быстро падает до −20 и подскакивает. at — кадр появления, until — кадр, с которого значка нет."""
    vals = [(at + 2 * j, f"−{-round(v)}" if round(v) < 0 else f"{round(v)}") for j, v in enumerate((low + (20 if low == -20 else 36)) * (1 - j / 4) + low * j / 4 for j in range(5))]
    last = []

    def tap():
        for f in frames:
            last[:] = [f]
            yield f

    out = hud.counter(tap(), values=vals, center=center or BADGE["center"], size=size or BADGE["size"], color=(150, 214, 255), suffix="°")
    for i, f in enumerate(out):
        yield last[0] if until is not None and i >= until else f


def ff_icon(size=92):
    """Значок «▶▶» — ускорение времени."""
    s = 3
    im = Image.new("RGBA", (int(size * 2.3 * s), int(size * 1.5 * s)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for j in range(2):
        x = (0.18 + j * 0.88) * size * s
        tri = [(x, 0.2 * size * s), (x + size * s, 0.75 * size * s), (x, 1.3 * size * s)]
        d.polygon(tri, fill=(255, 255, 255, 255), outline=(*core.INK, 255), width=round(size * 0.075 * s))
    return np.array(im.resize((im.width // s, im.height // s), Image.LANCZOS))


# ================= 6. Клипы =================
def clip_hook(pic, tm):
    n = nframes(tm["len"])
    ball = Ball()
    ice = Ice(ball, pic("b02"), pic("b03"))
    pk = keys_s(tm["keys"])
    fl = Flakes(ball, 46, 21, tm["len"], full=tm["len"] * 0.9, base=0.3)

    def gen():
        for i in range(n):
            t = i / FPS
            p = core.track(pk, i)
            P, crisp = ice.patch(p, t + 1.0, flow=1.0, glow=1.25)
            fl.phi0 = math.asin(2 * p - 1)
            put_flakes(P, fl.draw(t + 1.2, hide=crisp))
            yield ice.frame(P)

    f = macro_camera(gen(), [(0, 539, 1020, 1.0), (tm["len"], 539, 1080, 1.07)])
    return particles.snow(f, count=110, seed=5), n


def clip_front(pic, tm):
    n = nframes(tm["len"])
    ball = Ball()
    ice = Ice(ball, pic("b02"), pic("b03"))
    pk = keys_s(tm["keys"])
    stop = pk[-1][0]                                   # на этом кадре кромка встала

    def gen():
        for i in range(n):
            t = i / FPS
            p = core.track(pk, i)
            g = float(core.smooth((i - stop + 2) / 12))               # кромка встала — картинка доходит до b03 целиком
            shine = 1.15 * (1 - g) + 0.18 * g * (0.6 + 0.4 * math.sin(7 * t))
            P, _ = ice.patch(p, t, g=g, flow=1.0, glow=shine)
            yield ice.frame(P, g)

    f = macro_camera(gen(), [(0, 539, 1085, 1.13), (0.6, 539, 1085, 1.13), (tm["len"] - 0.2, 539, 1040, 1.03)])
    return particles.snow(f, count=90, seed=8), n


def clip_globe(pic, tm):
    n = nframes(tm["len"])
    ball = Ball()
    B = pic("b03")
    ice = Ice(ball, B, B)
    fl = Flakes(ball, 470, 7, tm["len"], start=tm["first"], full=tm["full"])
    crisp = ice.crisp(HALF + 0.02)

    def gen():
        for i in range(n):
            t = i / FPS
            P = ice.Af.copy()
            film_flow(P, t + 3.0, ice.swirl * (1 - crisp), ball.n2)
            edge = np.exp(-((HALF - 0.01 - ice.T) / 0.03) ** 2) * ice.S * ball.disk       # кромка, от которой отрываются льдинки
            P += (edge * (0.28 + 0.14 * math.sin(5 * t)))[..., None] * np.asarray(ICE_EDGE, dtype=np.float32)
            put_flakes(P, fl.draw(t, hide=crisp))
            yield ice.frame(P)

    f = macro_camera(gen(), [(0, 539, 1040, 1.03), (tm["len"], 539, 985, 1.13)])
    return particles.snow(f, count=70, seed=13), n


def meridian(ball, lam, phi_a, phi_b, steps=26):
    """Меридиан пузыря на экране — путь для стрелки течения."""
    phi = np.linspace(phi_a, phi_b, steps)
    x, y, _ = ball.project(np.full(steps, lam), phi)
    return [(float(a) + ball.x0, float(b) + ball.y0) for a, b in zip(x, y)]


def clip_heat(pic, tm):
    n = nframes(tm["len"])
    ball = Ball()
    B = pic("b03")
    ice = Ice(ball, B, B)
    crisp = ice.crisp(HALF + 0.02)
    fl = Flakes(ball, 120, 31, tm["len"], mode="rise", start=tm["ice"])
    # тёплое пятно: у основания, где пузырь стоит на снегу, и вдоль кромки, где лёд как раз замерзает и отдаёт тепло
    glow = np.exp(-((ball.u / 0.62) ** 2 + ((ball.v - 0.66) / 0.40) ** 2)) * blur(ball.disk, 14)
    core_ = np.exp(-((ball.u / 0.34) ** 2 + ((ball.v - 0.72) / 0.20) ** 2)) * ball.disk
    rim = np.exp(-((ball.a - HALF + 0.05) / 0.06) ** 2) * ball.disk * (0.55 + 0.45 * ice.S)
    fw, ff, fi = (round(tm[k] * FPS) for k in ("warm", "flow", "ice"))

    def gen():
        for i in range(n):
            t = i / FPS
            P = ice.Af.copy()
            e = float(core.ease_out((i - fw) / 10)) if i >= fw else 0.0
            if e > 0:
                pulse = 0.85 + 0.15 * math.sin(2 * math.pi * (t - tm["warm"]) / 0.95)
                P += (np.asarray(WARM, dtype=np.float32) - P) * (np.clip(glow * 0.62 + rim * 0.3, 0, 0.8) * e * pulse)[..., None]
                P += ((glow * 0.22 + core_ * 0.16) * e * pulse)[..., None] * np.asarray(HOT, dtype=np.float32)
            if i >= fi:
                put_flakes(P, fl.draw(t, hide=crisp))
            yield ice.frame(P)

    f = freeze.dim(gen(), spots=[(ball.cx, ball.cy, ball.R + 26, ball.R + 26)], amount=0.42, at=0, fade=9, gray=0.35)
    phi0 = math.asin(2 * HALF - 1)
    for j, lam in enumerate(FLOW_LAMS):                                # течения: от кромки льда к макушке
        f = diagram.flow(f, path=meridian(ball, lam, phi0 + 0.10, 1.12), kind="dashes", color=(255, 170, 96), width=12,
                         speed=300, dash=(36, 26), glow=0.9, at=ff + j * 2, draw=9)
    f = macro_camera(f, [(0, 539, 1030, 1.0), (tm["len"], 539, 1030, 1.055, "linear")])
    return f, n


def clip_fast(pic, tm):
    n = nframes(tm["len"])
    ball = Ball()
    ice = Ice(ball, pic("b03"), pic("b04"))
    ice.swirl = ice.swirl * sstep((ball.a - HALF + 0.03) / 0.06)       # ниже — лёд b03: он не «переливается»
    pk = keys_s(tm["keys"])
    stop, fs = pk[-1][0], round(tm["shine"] * FPS)
    rng = np.random.default_rng(17)
    glints = []                                        # искорки: (x, y в окне, кадр вспышки, длительность, размер)
    while len(glints) < 46:
        u, v = rng.uniform(-0.9, 0.9, 2)
        if u * u + v * v > 0.8 or (1 - v) / 2 < SNOWLINE + 0.04:
            continue
        x, y = ball.cx - ball.x0 + u * ball.R, ball.cy - ball.y0 + v * ball.R
        if len(glints) < 26:                           # бегут вслед за кромкой
            when = next((i for i in range(n) if core.track(pk, i) > ice.T[int(y), int(x)] + 0.05), n) + rng.integers(0, 4)
        else:                                          # и ещё раз — когда по готовому шару проходит блик
            when = fs + (u * 0.85 + v * 0.5 + 1.0) * 7 + rng.integers(-1, 2)
        glints.append((x, y, int(when), int(rng.integers(5, 9)), float(rng.uniform(13, 34))))
    sweep_dir = ball.u * 0.86 + ball.v * 0.5
    icon = ff_icon()

    def tau(i):                                        # время летит, пока идёт кромка, потом возвращается к обычному
        return i / FPS + 2.6 * float(core.ease(i / 5)) * min(i, stop) / FPS

    def gen():
        for i in range(n):
            t = i / FPS
            p = core.track(pk, i)
            g = float(core.smooth((i - stop + 1) / 8))
            P, crisp = ice.patch(p, tau(i), g=g, flow=1.0, glow=1.2 * (1 - g))
            buf = np.zeros(ball.u.shape, dtype=np.float32)
            if i >= fs:                                # блик пробегает по готовому льду
                pos = -1.3 + 2.6 * (i - fs) / 11
                buf = np.exp(-((sweep_dir - pos) / 0.10) ** 2) * ball.disk * 0.30
            for x, y, when, dur, size in glints:
                if when <= i < when + dur:
                    star(buf, x, y, size, math.sin(math.pi * (i - when + 0.5) / dur) ** 1.3)
            paint(P, buf, (255, 255, 255))
            yield ice.frame(P, g)

    f = macro_camera(gen(), [(0, 539, 1030, 1.055), (tm["len"], 539, 1075, 1.0)])
    f = snow_warp(f, tau, count=120, seed=19)

    def with_icon(src):
        for i, frame in enumerate(src):
            if i > stop + 3:
                yield frame
                continue
            blink = 0.55 + 0.45 * math.sin(2 * math.pi * i / 8) ** 2
            yield core.place(frame, icon, FF_AT, grow=core.overshoot((i + 1) / 4), opacity=min(1.0, (stop + 4 - i) / 4) * blink)

    return with_icon(f), n


def clip_shatter(pic, tm):
    n = nframes(tm["len"])
    ball = Ball(pad=70)
    A, B = pic("b04"), pic("b05")
    ice = Ice(ball, A, B)
    at = round(tm["at"] * FPS)
    rng = np.random.default_rng(5)
    h, w = ball.u.shape
    # дыра — там, где b05 внутри диска заметно отличается от b04
    diff = np.abs(ice.Bf - ice.Af).mean(axis=2)
    hole = (blur(np.clip(diff / 60, 0, 1), 9) > 0.32) & (ball.r < 0.99)
    dist = np.hypot(ball.u - POKE[0], ball.v - POKE[1])               # трещина бежит от точки удара
    delay = dist / 1.9 * 4.0                                           # кадров до прихода трещины
    # осколки: дыру режем на куски (ячейки вокруг случайных точек)
    ys, xs = np.nonzero(hole)
    pick = rng.choice(len(xs), size=min(64, len(xs)), replace=False)
    sx, sy = xs[pick].astype(np.float32), ys[pick].astype(np.float32)
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    label = np.full((h, w), -1, dtype=np.int32)
    best = np.full((h, w), 1e9, dtype=np.float32)
    for j in range(len(sx)):
        d = (gx - sx[j]) ** 2 + (gy - sy[j]) ** 2 * 1.0
        m = d < best
        best[m], label[m] = d[m], j
    label[~hole] = -1
    shards = []
    cxp, cyp = ball.cx - ball.x0, ball.cy - ball.y0
    for j in range(len(sx)):
        m = label == j
        if m.sum() < 60:
            continue
        yy, xx = np.nonzero(m)
        x0, x1, y0, y1 = xx.min(), xx.max() + 1, yy.min(), yy.max() + 1
        rgba = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
        rgba[..., :3] = np.clip(ice.Af[y0:y1, x0:x1] * 1.06 + 8, 0, 255).astype(np.uint8)
        al = Image.fromarray((m[y0:y1, x0:x1] * 235).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
        rgba[..., 3] = np.asarray(al)
        mx, my = float(xx.mean()), float(yy.mean())
        ux, uy = mx - cxp, my - cyp
        ln = math.hypot(ux, uy) or 1.0
        sp = rng.uniform(70, 330)
        shards.append({"im": Image.fromarray(rgba, "RGBA"), "x": mx, "y": my, "vx": ux / ln * sp + rng.uniform(-60, 60),
                       "vy": uy / ln * sp * 0.6 - rng.uniform(0, 210), "t0": at + float(delay[int(my), int(mx)]) + rng.uniform(0, 1.2),
                       "rot": rng.uniform(-420, 420), "tum": rng.uniform(5, 13), "tph": rng.uniform(0, 6.28),
                       "sway": rng.uniform(0, 26), "ground": cyp + ball.R * rng.uniform(0.72, 0.86)})
    # ледяная пыль
    dust = [(float(xs[k]), float(ys[k]), rng.uniform(-260, 260), rng.uniform(-330, 80), rng.uniform(1.2, 3.2), rng.uniform(0.5, 1.0), rng.uniform(0.35, 0.8))
            for k in rng.choice(len(xs), size=min(170, len(xs)), replace=False)]
    # трещины: ломаные от точки удара
    cracks = Image.new("L", (w, h), 0)
    dc = ImageDraw.Draw(cracks)
    px, py = cxp + POKE[0] * ball.R, cyp + POKE[1] * ball.R
    for k in range(11):
        ang, x, y = 2 * math.pi * k / 11 + rng.uniform(-0.25, 0.25), px, py
        for step in range(int(rng.integers(6, 12))):
            ang += rng.uniform(-0.5, 0.5)
            ln = rng.uniform(24, 52)
            x2, y2 = x + math.cos(ang) * ln, y + math.sin(ang) * ln
            if math.hypot(x2 - cxp, y2 - cyp) > ball.R * 0.97:
                break
            dc.line([(x, y), (x2, y2)], fill=255, width=3 if step < 3 else 2)
            if rng.random() < 0.3:
                b = ang + rng.choice([-1, 1]) * rng.uniform(0.5, 1.0)
                dc.line([(x2, y2), (x2 + math.cos(b) * ln * 0.7, y2 + math.sin(b) * ln * 0.7)], fill=200, width=2)
            x, y = x2, y2
    cracks = np.asarray(cracks.filter(ImageFilter.GaussianBlur(0.9)), dtype=np.float32) / 255
    G = 2500.0

    def gen():
        for i in range(n):
            k = i - at
            wv = sstep((k - delay) / 2.5 + 0.2) * ball.disk if k >= 0 else np.zeros_like(delay)      # где шар уже сменился на разбитый
            g = float(core.ease((k - 3) / 8)) if k >= 3 else 0.0       # вне диска (осколки на снегу) — чуть позже
            P = ice.Af + (ice.Bf - ice.Af) * np.maximum(wv, g)[..., None]
            if -1 <= k < 6:                                            # трещины вспыхивают и гаснут
                seen = sstep((k + 1.5 - delay) / 1.5) * cracks * ball.disk * (1.0 if k < 2 else max(0.0, 1 - (k - 2) / 4))
                P += seen[..., None] * 200
            if 0 <= k < 5:
                flash = np.exp(-(dist / 0.5) ** 2) * (1 - k / 5) * 0.5 * ball.disk
                P += flash[..., None] * 255
            img = Image.fromarray(ice.frame(P, g))
            buf = np.zeros((H, W), dtype=np.float32)
            for s in shards:
                a = (i - s["t0"]) / FPS
                if a <= 0:
                    continue
                x = s["x"] + s["vx"] * a * (1 - 0.25 * min(a, 1)) + s["sway"] * math.sin(9 * a + s["tph"]) * a
                y = s["y"] + s["vy"] * a + 0.5 * G * a * a * 0.9
                over = y - s["ground"]
                op = 1.0 if over < 0 else max(0.0, 1 - over / 26)
                op *= min(1.0, a * FPS / 1.0)
                if op <= 0.02:
                    continue
                sq = 0.25 + 0.75 * abs(math.cos(s["tum"] * a + s["tph"]))                   # кувыркается: видна то плашмя, то ребром
                im = s["im"]
                im = im.resize((max(1, round(im.width * sq)), im.height), Image.BILINEAR).rotate(s["rot"] * a, resample=Image.BICUBIC, expand=True)
                if op < 1:
                    im.putalpha(im.getchannel("A").point(lambda v, op=op: int(v * op)))
                img.paste(im, (round(ball.x0 + x - im.width / 2), round(ball.y0 + y - im.height / 2)), im)
            if k >= 0:
                a = k / FPS
                for x0, y0, vx, vy, r, al, life in dust:
                    d0 = delay[int(y0), int(x0)] / FPS
                    b = a - d0
                    if 0 < b < life:
                        splat(buf, ball.x0 + x0 + vx * b * (1 - 0.3 * b), ball.y0 + y0 + vy * b + 0.5 * G * 0.5 * b * b, r,
                              al * (1 - b / life) ** 0.7 * (0.6 + 0.4 * math.sin(40 * b + x0)), soft=1.2, tx=-vx * 0.02, ty=-(vy + G * 0.5 * b) * 0.02)
            out = np.asarray(img, dtype=np.float32)
            paint(out, buf, (240, 248, 255))
            yield np.clip(out + 0.5, 0, 255).astype(np.uint8)

    shake = [(0, 0), (9, -7), (-8, 6), (6, -4), (-4, 3), (2, -2), (-1, 1)]
    cam = [(0, 539, 1060, 1.035)] + [(at + j, 539 + dx, 1060 + dy, 1.035, "linear") for j, (dx, dy) in enumerate(shake)]
    cam += [(at + len(shake), 539, 1060, 1.035, "linear"), (n - 1, 539, 1075, 1.0)]
    return core.camera(gen(), keys=cam), n


def hero_mask(name, img):
    return core.soft_mask(img, ellipses=NO_SNOW[name], blur=40, inside=False) if NO_SNOW.get(name) else None


def clip_b01(pic, tm):
    n = nframes(tm["len"])
    img = pic("b01")
    ball = Ball(B01_BUBBLE, pad=30, seed=9)
    src = img[ball.sl].astype(np.float32)
    swirl = swirl_mask(src, ball, belt=False)

    def gen():
        for i in range(n):
            P = src.copy()
            film_flow(P, i / FPS * 0.8, swirl, ball.n2)
            out = img.copy()
            out[ball.sl] = np.clip(P + 0.5, 0, 255).astype(np.uint8)
            yield out

    f = gen()
    for j, (a, b) in enumerate(tm["breath"]):                          # выдохи: пар идёт от губ к палочке и тает
        f = particles.steam(f, origin=MOUTH, count=15, speed=1.35, direction=BREATH, spread=15, size=0.62, life=(0.8, 1.4),
                            opacity=0.34, at=(round(a * FPS), round(b * FPS)), seed=3 + j)
    f = core.camera(f, keys=[(0, 505, 965, 1.035), (n - 1, 590, 950, 1.1)])
    f = particles.snow(f, mask=hero_mask("b01", img), seed=11)
    return badge(f, at=round(tm["badge"] * FPS), low=tm.get("low", -20)), n


def glint_layer(frames, spots, seed, every=5, size=(12, 26)):
    """Редкие искорки на льду: spots — круги (x, y, r), где они вспыхивают."""
    rng = np.random.default_rng(seed)
    live = []
    for i, frame in enumerate(frames):
        if i % every == 0:
            x, y, r = spots[int(rng.integers(len(spots)))]
            ang, d = rng.uniform(0, 2 * math.pi), r * math.sqrt(rng.random()) * 0.8
            live.append((x + math.cos(ang) * d, y + math.sin(ang) * d, i, int(rng.integers(5, 9)), float(rng.uniform(*size))))
        live = [g for g in live if i < g[2] + g[3]]
        buf = np.zeros(frame.shape[:2], dtype=np.float32)
        for x, y, t0, dur, sz in live:
            star(buf, x, y, sz, 0.9 * math.sin(math.pi * (i - t0 + 0.5) / dur) ** 1.3)
        out = frame.astype(np.float32)
        paint(out, buf, (255, 255, 255))
        yield np.clip(out + 0.5, 0, 255).astype(np.uint8)


def clip_b06(pic, tm):
    n = nframes(tm["len"])
    img = pic("b06")
    f = glint_layer(core.as_frames(img, n), [B06_BUBBLE], seed=4)
    f = core.camera(f, keys=[(0, 540, 980, 1.0), (n - 1, 565, 1090, 1.12, "out")])        # вслед за пальцем — к шару
    return particles.snow(f, mask=hero_mask("b06", img), count=230, seed=23), n


def clip_b07(pic, tm):
    n = nframes(tm["len"])
    img = pic("b07")
    f = particles.sparks(core.as_frames(img, n), origin=(B07_SHARDS[0], B07_SHARDS[1] - 70), count=34, speed=0.38, gravity=1500,
                         direction=-90, spread=80, life=(0.3, 0.7), at=0, seed=6, color=(235, 245, 255))
    f = glint_layer(f, [(B07_SHARDS[0], B07_SHARDS[1], 90)], seed=9, every=7, size=(9, 18))
    f = core.camera(f, keys=[(0, 575, 1063, 1.12), (8, 575, 965, 1.12, "out"), (n - 1, 575, 955, 1.17, "linear")])   # от осколков — рывком на лица
    return particles.snow(f, mask=hero_mask("b07", img), count=230, seed=29), n


CLIPS = {"hook": clip_hook, "b01": clip_b01, "front": clip_front, "globe": clip_globe, "heat": clip_heat, "fast": clip_fast,
         "b06": clip_b06, "shatter": clip_shatter, "b07": clip_b07}


# ================= 7. Звуки (синтез, 48 кГц моно) =================
def sounds(out):
    sr = sound.SR
    rng = np.random.default_rng(12)

    def ping(f, dur, tau, t0, total):
        y = np.zeros(int(total * sr), dtype=np.float64)
        t = np.arange(int(dur * sr)) / sr
        a = int(t0 * sr)
        seg = np.sin(2 * math.pi * f * t) * np.exp(-t / tau) * np.minimum(t / 0.002, 1)
        y[a:a + len(seg)] += seg[:len(y) - a]
        return y

    def hiss(dur, lo, hi, seed):
        """Шум в полосе lo…hi Гц."""
        n = int(dur * sr)
        spec = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
        fr = np.fft.rfftfreq(n, 1 / sr)
        spec *= np.exp(-0.5 * (np.log(np.maximum(fr, 1) / math.sqrt(lo * hi)) / (0.5 * math.log(hi / lo))) ** 2)
        return np.fft.irfft(spec, n)

    # хруст тонкого льда: плотная россыпь щелчков + звон осколков
    total = 0.75
    y = np.zeros(int(total * sr))
    for _ in range(26):
        t0 = abs(rng.normal(0, 0.07))
        d = rng.uniform(0.008, 0.03)
        seg = hiss(d, 2500, 9000, int(rng.integers(1e6))) * np.exp(-np.arange(int(d * sr)) / sr / (d / 4))
        a = int(t0 * sr)
        y[a:a + len(seg)] += seg[:len(y) - a] * rng.uniform(0.4, 1.0) / max(np.abs(seg).max(), 1e-9)
    for _ in range(12):
        y += ping(rng.uniform(2600, 7200), 0.3, rng.uniform(0.03, 0.09), rng.uniform(0.02, 0.4), total) * rng.uniform(0.12, 0.3)
    sound.save_wav(out / "bubble-crack.wav", y)
    # «дзынь» кристаллов: три высоких колокольчика
    total = 0.9
    y = sum(ping(f, 0.7, tau, t0, total) * g for f, tau, t0, g in
            ((2093, 0.22, 0.0, 1.0), (3136, 0.16, 0.0, 0.5), (2637, 0.2, 0.09, 0.8), (3951, 0.13, 0.09, 0.35), (3520, 0.24, 0.2, 0.7), (5274, 0.1, 0.2, 0.3)))
    sound.save_wav(out / "bubble-chime.wav", y)
    # потрескивание растущего льда: редкие тихие щелчки, к концу гуще
    total = 2.4
    y = np.zeros(int(total * sr))
    for _ in range(46):
        t0 = total * rng.random() ** 0.6
        d = rng.uniform(0.004, 0.012)
        seg = hiss(d, 3000, 10000, int(rng.integers(1e6))) * np.exp(-np.arange(int(d * sr)) / sr / (d / 3))
        a = int(t0 * sr)
        y[a:a + len(seg)] += seg[:len(y) - a] * rng.uniform(0.2, 1.0) / max(np.abs(seg).max(), 1e-9)
    sound.save_wav(out / "bubble-crackle.wav", y)
    # тихий зимний ветер
    total = 6.0
    t = np.arange(int(total * sr)) / sr
    y = hiss(total, 180, 650, 77) * (0.6 + 0.4 * np.sin(2 * math.pi * t / 3.7 + 1.0)) + 0.35 * hiss(total, 500, 1400, 78) * (0.5 + 0.5 * np.sin(2 * math.pi * t / 2.3))
    y *= np.minimum(t / 0.8, 1) * np.minimum((total - t) / 1.6, 1)
    sound.save_wav(out / "bubble-wind.wav", y)
    return ["bubble-crack.wav", "bubble-chime.wav", "bubble-crackle.wav", "bubble-wind.wav"]


# ================= 8. Запуск =================
def sheet(out, names, per=5):
    """Контактный лист: по per кадров каждого готового клипа."""
    tw, th = 216, 384
    rows = [(nm, out / f"{nm}.mp4") for nm in names if (out / f"{nm}.mp4").exists()]
    im = Image.new("RGB", (per * tw + 150, len(rows) * th), (14, 16, 24))
    d = ImageDraw.Draw(im)
    for r, (nm, path) in enumerate(rows):
        _, _, n = core.clip_info(path)
        want = sorted({round(j * (n - 1) / (per - 1)) for j in range(per)})
        for i, frame in enumerate(core.read_clip(path)):
            if i in want:
                im.paste(Image.fromarray(frame).resize((tw, th), Image.LANCZOS), (150 + want.index(i) * tw, r * th))
        d.text((10, r * th + 12), nm, font=core.font(28), fill=(255, 255, 255))
        d.text((10, r * th + 50), f"{n} к. / {n / FPS:.2f} с", font=core.font(20), fill=(170, 190, 220))
    im.save(out / "sheet.jpg", quality=88)
    return out / "sheet.jpg"


def render(job):
    name, imgs, out, tm, tag = job
    t0 = time.time()

    def pic(key):
        return core.load(Path(imgs) / f"{PICS[key]}.png")

    frames, n = CLIPS[name](pic, tm)
    path = Path(out) / f"{name}{tag}.mp4"
    got = core.write_clip(path, frames)
    return f"{path.name}: {got} кадров ({got / FPS:.2f} с) за {time.time() - t0:.0f} с"


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    cfg = next((argv[i + 1] for i, a in enumerate(argv) if a == "--cfg"), None)
    if cfg:
        args.remove(cfg)
    dirs = []
    while args and len(dirs) < 2 and "=" not in args[0] and args[0] not in CLIPS and args[0] not in ("sounds", "sheet"):
        dirs.append(Path(args.pop(0)))
    imgs = dirs[0] if dirs else EP / "frames"
    out = dirs[1] if len(dirs) > 1 else EP / "overlays"
    times = json.loads(json.dumps(TIMES))
    tagged, tag = set(), ""
    if cfg:
        block = json.loads(Path(cfg).read_text(encoding="utf-8")).get("_draw", {})
        tag = "-" + block["tag"] if block.get("tag") else ""
        for name, over in block.items():
            if name in times:
                times[name].update(over)
                tagged.add(name)
    for a in [a for a in args if "=" in a]:                            # heat.flow=2.6
        key, val = a.split("=", 1)
        name, par = key.split(".") if "." in key else (key, "len")
        times[name][par] = json.loads(val)
        args.remove(a)
    names = args or ORDER + ["sounds"]
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(nm, str(imgs), str(out), times[nm], tag if nm in tagged else "") for nm in names if nm in CLIPS]
    t0 = time.time()
    if jobs:
        with ProcessPoolExecutor(max_workers=min(4, len(jobs))) as pool:
            for line in pool.map(render, jobs):
                print(line, flush=True)
    if "sounds" in names:
        print("звуки:", ", ".join(sounds(EP / "audio/sfx" if out == EP / "overlays" else out)))
    if "sheet" in names:
        have = [p.stem for nm in ORDER for p in sorted(out.glob(f"{nm}*.mp4")) if p.stem == nm or p.stem.startswith(nm + "-")]
        print("лист:", sheet(out, have))
    print(f"всего {time.time() - t0:.0f} с")


if __name__ == "__main__":
    main(sys.argv[1:])
