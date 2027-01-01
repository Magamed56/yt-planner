#!/usr/bin/env python3
"""Все клипы выпуска «Как молния на куртке соединяет сотни зубчиков?». Рисует код: numpy, Pillow, ffmpeg; локально и бесплатно.

    python3 -I shorts/11-zipper/build/draw.py <папка клипов> [--times build/times-ru-q.json] [--suffix=-en] [что рисовать…]
    …/draw.py <папка> hook pair                  # только названные
    …/draw.py <папка> hook.zip=0.3 unzip.sec=3   # свои времена на один запуск (секунды от начала клипа)
    …/draw.py <папка> sheet:12 [что…]            # вместо клипов — лист кадров через 12 (быстрая проверка глазами)
    …/draw.py <папка> sounds --times …           # звуки: щелчки зубчиков считаются из того же движения бегунка
    …/draw.py <папка> check                      # зазоры: зубчики, клин, стенки — по всем фазам

Клипы: 1080×1920, 24 к/с, без звука и букв (общие для RU и EN; времена — свои):
  hook    z01→z01b   вопрос: «вжик» до подбородка, потом камера мчится вдоль сотен зубчиков за бегунком
  zip     z01→z01b→z01  «вжик» на слове, перемотка назад, замедление и влёт в бегунок
  pair    z05        бугорок и ямка крупно: два зубчика встречаются и щёлкают
  jam     z05 ×24    прямые ряды тычутся друг в друга: зубчик с бугорком выше щели
  slider  механика   бегунок, рентген-окно, изгиб раскрывает щели, зубчик входит, ряд выпрямляется — заперт
  tug     z07        «дёргаю — держит»
  unzip   механика   бегунок вниз: клин разводит те же зубчики
  scarf   z08→z08b   молния втягивает шарф
  final   z08b→z01   невозмутимый герой, последняя нитка уходит в молнию; кадр сам расстёгивается до первого кадра (петля)
"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))          # папка shorts/ — библиотека fx
sys.path.insert(0, str(HERE))
import hero  # noqa: E402
import zipper as Z  # noqa: E402
from fx import core, sound, zoom  # noqa: E402
from hero import ease, u8  # noqa: E402

W, H, FPS = 1080, 1920, 24
SPARE = 8
LIFT = 80                                          # герой опущен: заголовок не ложится на волосы
PICS = HERE.parent / "frames"
YEL, RED, WHITE = (255, 217, 59), (255, 66, 48), (255, 255, 255)

# времена событий — секунды от начала клипа (по умолчанию прикидка по плану; настоящие приходят из --times)
P = {
    "hook": {"sec": 2.75, "zip": 0.22, "run": 1.30},
    "zip": {"sec": 4.45, "zip": 1.55, "back": 2.10, "slow": 2.75, "dive": 3.55},
    "pair": {"sec": 3.45, "bump": 0.85, "other": 1.55, "dent": 2.55},
    "jam": {"sec": 2.75, "hits": [0.75, 1.35], "narrow": 1.60},
    "slider": {"sec": 7.10, "bend": 0.95, "gaps": 1.95, "dive": 3.00, "straight": 4.35, "trap": 5.45},
    "tug": {"sec": 1.95, "pull": 0.10, "hold": 0.85},
    "unzip": {"sec": 3.30, "down": 0.20, "wedge": 1.45, "part": 2.25},
    "scarf": {"sec": 2.65, "eat": [0.35, 0.85, 1.45], "gone": 2.05},
    "final": {"sec": 3.35, "slurp": 2.0, "open": 2.45},
}
ORDER = list(P)


# ---------- общее ----------
def fr(t):
    return int(round(t * FPS))


class Lazy(dict):
    """Картинки и сцена — по одному разу и только когда понадобились."""

    def __missing__(self, key):
        v = self[key] = MAKE[key]()
        return v


def pic(name, lift=True):
    img = core.load(PICS / f"{name}.png")
    return hero.lower(img, LIFT) if lift else img


MAKE = {"z01": lambda: pic("z01-zip"), "z01b": lambda: pic("z01b-zipped"), "z07": lambda: pic("z07-tug"),
        "z08": lambda: pic("z08-scarf", False), "z08b": lambda: pic("z08b-final", False), "z05": lambda: pic("z05-tooth", False),
        "scene": lambda: Z.Scene(PICS), "up": lambda: zip_pose()}
G = Lazy()


def pchip(keys):
    """Плавная монотонная кривая через ключи [(t, значение), …]: скорость нигде не меняет знака и не прыгает."""
    t, v = np.array([k[0] for k in keys], float), np.array([k[1] for k in keys], float)
    for i in range(1, len(t)):                     # слова почти слиплись — ключи всё равно идут по порядку
        t[i] = max(t[i], t[i - 1] + 0.03)
    h, d = np.diff(t), np.diff(v) / np.diff(t)
    m = np.zeros(len(t))
    for i in range(1, len(t) - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    m[0], m[-1] = d[0], d[-1]

    def f(x):
        x = min(max(x, t[0]), t[-1])
        i = min(int(np.searchsorted(t, x, "right")) - 1, len(h) - 1)
        s = (x - t[i]) / h[i]
        return float((1 + 2 * s) * (1 - s) ** 2 * v[i] + s * (1 - s) ** 2 * h[i] * m[i] + s * s * (3 - 2 * s) * v[i + 1] + s * s * (s - 1) * h[i] * m[i + 1])
    return f


def cam_keys(keys):
    """Камера (cx, cy, zoom) по ключам [(t, cx, cy, zoom), …]; масштаб — в логарифме."""
    f = [pchip([(k[0], k[1]) for k in keys]), pchip([(k[0], k[2]) for k in keys]), pchip([(k[0], math.log(k[3])) for k in keys])]
    return lambda t: (f[0](t), f[1](t), math.exp(f[2](t)))


def glow_spot(frame, c, r, a, color=(255, 236, 170)):
    """Мягкое пятно света (прибавляется). frame — float32 или uint8; возвращает uint8."""
    if a <= 0:
        return frame if frame.dtype == np.uint8 else u8(frame)
    R = int(r * 2.5)
    x0, y0, x1, y1 = max(int(c[0]) - R, 0), max(int(c[1]) - R, 0), min(int(c[0]) + R, W), min(int(c[1]) + R, H)
    out = frame.copy() if frame.dtype == np.uint8 else u8(frame)
    if x0 >= x1 or y0 >= y1:
        return out
    g = np.exp(-((np.arange(x0, x1) - c[0]) ** 2)[None] / (2 * r * r) - ((np.arange(y0, y1) - c[1]) ** 2)[:, None] / (2 * r * r))
    g = (np.maximum(g - 0.044, 0) / 0.956 * a)[..., None]                    # к краю — ровно ноль, без видимой рамки
    out[y0:y1, x0:x1] = u8(out[y0:y1, x0:x1].astype(np.float32) + g.astype(np.float32) * np.array(color, np.float32))
    return out


def glint(frame, x, y, a, long=70, wide=7):
    """Блик на молнии: узкая светлая искра вдоль зубчиков и маленькая звёздочка."""
    if a <= 0.01:
        return frame
    out = frame.copy()
    R = int(long * 2.2)
    x0, y0, x1, y1 = max(int(x) - R, 0), max(int(y) - R, 0), min(int(x) + R, W), min(int(y) + R, H)
    if x0 >= x1 or y0 >= y1:
        return out
    dx, dy = (np.arange(x0, x1) - x)[None].astype(np.float32), (np.arange(y0, y1) - y)[:, None].astype(np.float32)
    g = np.exp(-dx ** 2 / (2 * wide ** 2) - dy ** 2 / (2 * long ** 2)) * 0.8
    g += np.exp(-np.abs(dx) / 16 - dy ** 2 / 9) + np.exp(-np.abs(dy) / 22 - dx ** 2 / 9) + np.exp(-(dx ** 2 + dy ** 2) / 90)
    part = out[y0:y1, x0:x1].astype(np.float32)
    out[y0:y1, x0:x1] = u8(part + (np.array([255, 248, 226], np.float32) - part) * np.clip(g * a, 0, 1)[..., None])
    return out


class Dust:
    """Пылинки в свете: медленно плывут, мерцают. Положение — функция времени."""

    def __init__(self, n=46, seed=3, size=(1.4, 3.6), a=0.5, box=(0, 0, W, H), drift=(14, -9)):
        r = np.random.default_rng(seed)
        self.p = [(r.uniform(box[0], box[2]), r.uniform(box[1], box[3]), r.uniform(*size), r.uniform(0.4, 1.0) * a, r.uniform(0, 6.28), r.uniform(0.5, 1.5),
                   r.uniform(0.5, 1.4)) for _ in range(n)]
        self.drift, self.box = drift, box

    def draw(self, frame, t, color=(255, 240, 214)):
        out = frame if frame.flags.writeable else frame.copy()
        for x, y, s, a, ph, w, k in self.p:
            bx = self.box
            x = bx[0] + (x - bx[0] + self.drift[0] * k * t + 8 * math.sin(w * t + ph)) % (bx[2] - bx[0])
            y = bx[1] + (y - bx[1] + self.drift[1] * k * t) % (bx[3] - bx[1])
            b = a * (0.55 + 0.45 * math.sin(2.1 * w * t + ph * 2))
            R = int(s * 2.4) + 1
            x0, y0 = int(x) - R, int(y) - R
            if b <= 0.02 or x0 < 0 or y0 < 0 or x0 + 2 * R >= W or y0 + 2 * R >= H:
                continue
            q = np.arange(2 * R)
            g = np.exp(-((q + x0 - x) ** 2)[None] / (2 * (s * 0.7) ** 2) - ((q + y0 - y) ** 2)[:, None] / (2 * (s * 0.7) ** 2))[..., None] * b
            part = out[y0:y0 + 2 * R, x0:x0 + 2 * R].astype(np.float32)
            out[y0:y0 + 2 * R, x0:x0 + 2 * R] = u8(part + (np.array(color, np.float32) - part) * g.astype(np.float32))
        return out


def shot(img, cx, cy, z):
    if abs(z - 1) < 1e-4:
        return img
    return core.shot(img, cx, cy, z)


def shade(img, a=0.56):
    """Мягкая тень сверху в крупных планах: подпись читается и не спорит с блестящей латунью."""
    if "shade" not in G:
        y = np.clip((np.arange(H) - 330) / 300.0, 0, 1)
        G["shade"] = (1 - y * y * (3 - 2 * y))[:, None, None].astype(np.float32)
    return u8(img.astype(np.float32) * (1 - a * G["shade"]))


def mix(a, b, t):
    return a.astype(np.float32) * (1 - t) + b.astype(np.float32) * t


# ---------- герой застёгивается: z01 ↔ z01b ----------
def zip_pose():
    pairs = [((440, 1370), (487, 1145)), ((540, 1355), (556, 1094)), ((553, 1345), (553, 1052)), ((556, 1312), (553, 1024)), ((551, 1386), (555, 1090)),
             ((350, 1430), (440, 1215)), ((395, 1320), (445, 1095)), ((300, 1500), (372, 1300)), ((110, 1450), (160, 1430)), ((170, 1560), (200, 1545)),
             ((215, 1140), (250, 1120)), ((490, 908), (482, 843)), ((625, 888), (620, 836)), ((560, 955), (552, 905)), ((580, 1000), (560, 945)),
             ((500, 1005), (500, 965)), ((650, 985), (620, 960)), ((572, 1057), (556, 1018)), ((520, 515), (540, 505)), ((735, 860), (725, 860)), ((400, 920), (392, 890)),
             ((262, 720), (275, 715)), ((795, 740), (790, 745)), ((290, 1000), (335, 990)), ((810, 1010), (752, 1000)), ((350, 1085), (470, 1020)), ((790, 1095), (640, 1020)),
             ((640, 1790), (640, 1790)), ((550, 1600), (550, 1600)), ((550, 1795), (548, 1795)), ((900, 1480), (900, 1480)), ((880, 1150), (850, 1140))]
    return hero.Pose(G["z01"], G["z01b"], [((a, b + LIFT), (c, d + LIFT)) for (a, b), (c, d) in pairs])


PULL = 0.30                                        # сколько длится «вжик», с


def pull_u(t, at, dur=PULL, back=0.035):
    """Ход руки с бегунком: маленький замах вниз, рывок вверх, упор в ворот. 0 — грудь, 1 — подбородок."""
    q = t - at
    if q < -0.14:
        return 0.0
    if q < 0:
        return -back * ease((q + 0.14) / 0.10)
    if q < dur:
        x = q / dur
        return -back + (1 + back) * (1 - (1 - x) ** 2.4 * (1 + 1.4 * x))
    return 1 + 0.012 * math.exp(-9 * (q - dur)) * math.sin(38 * (q - dur))


def pose_frame(t, u_of, idle=0.0):
    """Кадр героя в момент t со смазом по ходу затвора."""
    u0, u1 = u_of(t - 0.5 / FPS), u_of(t)
    S = 0.72                                       # переключение поз — ближе к концу хода: раньше у второй картинки тянется шея
    pose = G["up"]

    def one(u):
        return pose.at(u, "a" if u < S else "b")
    if abs(u1 - u0) < 0.012:
        if u1 in (0.0, 1.0) and not idle:
            return one(u1)
        return one(u1)
    return sum(one(u0 + (u1 - u0) * (k + 0.5) / 4) for k in range(4)) / 4


def speed_lines(frame, a, y0, y1, seed):
    """Короткие вертикальные штрихи вдоль молнии — след рывка."""
    if a <= 0.02:
        return frame
    r = np.random.default_rng(seed)
    im = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(im)
    for _ in range(9):
        x, y, ln = 553 + r.normal(0, 46), r.uniform(y0, y1), r.uniform(60, 190)
        d.line([(x, y), (x, y + ln)], fill=int(220 * a * r.uniform(0.4, 1)), width=int(r.integers(2, 5)))
    m = np.asarray(im.filter(ImageFilter.GaussianBlur(1.6)), np.float32)[..., None] / 255
    return u8(mix(frame, np.full_like(frame, 255), m * 0.8))


# ---------- 1. hook ----------
def run_motion(p):
    """Гонка вдоль молнии: фаза и камера во времени (для картинки и для звука)."""
    a, b = p["run"], p["sec"]
    d = b - a
    ph = pchip([(a, 0.0), (a + 0.45 * d, 3.4), (b, 6.2), (b + 1, 8.0)])
    cy = pchip([(a, 2640.0), (a + 0.55 * d, 1260.0), (b - 0.12 * d, 1010.0), (b, 1000.0), (b + 1, 985.0)])
    return ph, cy


def hook(p):
    ph, cy = run_motion(p)
    u_of = lambda t: pull_u(t, p["zip"])           # noqa: E731
    push = 0.20                                    # влёт камеры в молнию перед гонкой

    def f(i):
        t = i / FPS
        if i == 0:
            return G["z01"].copy()
        if t < p["run"]:
            img = u8(pose_frame(t, u_of))
            q = t - p["zip"]
            if 0 < q < PULL + 0.05:
                img = speed_lines(img, 1 - abs(q / PULL - 0.5) * 1.4, 1100 + LIFT, 1500 + LIFT, i)
            # блик догоняет бегунок по зубчикам
            g = (q - PULL) / 0.5
            if 0 < g < 1:
                img = glint(img, 551, 1790 + LIFT - g * 690, math.sin(math.pi * g))
            k = ease((t - (p["run"] - push)) / push) ** 2
            if k > 0:                              # короткий бросок камеры к зубчикам
                n = 9
                z = [1 + 2.6 * (ease((t - j / FPS / n * 0.8 - (p["run"] - push)) / push) ** 2) for j in range(n)]
                img = u8(sum(core.shot(img, *core.zoom_at((551, 1560), v)).astype(np.float32) for v in z) / n)
            return img
        n = 5 if t < p["run"] + 0.6 * (p["sec"] - p["run"]) else 2
        acc = 0
        for j in range(n):
            s = t - (j / n) * 0.40 / FPS
            acc = acc + G["scene"].render(ph(s), (540, cy(s), 1.0), cover=1.0).astype(np.float32)
        return shade(acc / n, 0.5)
    return f


# ---------- 2. zip ----------
def slow_phase(p):
    return pchip([(p["dive"] - 0.2, 0.0), (p["sec"], 1.5), (p["sec"] + 1, 2.6)])


def dive_cam(p):
    e = p["sec"]
    d = e - p["dive"]
    return cam_keys([(p["dive"] + 0.45 * d, 540, 960, 1.0), (p["dive"] + 0.62 * d, 540, 930, 1.12), (e, 540, 690, 2.5), (e + 1, 540, 660, 3.2)])


def zip_(p):
    back = 0.36

    def u_of(t):
        if t < p["back"]:
            e = ease(t / 0.15) * (1 - ease((t - p["zip"] + 0.32) / 0.16))      # пробует: вверх-вниз, вверх-вниз
            return pull_u(t, p["zip"]) + e * 0.085 * math.sin(2 * math.pi * 1.55 * t) * (0.75 + 0.25 * math.sin(5 * t))
        q = (t - p["back"]) / back
        if q < 1:
            return 1 - ease(q)
        s = (t - p["slow"]) / max(p["dive"] - p["slow"] + 0.4, 0.2)      # «медленно…» — рука едва ползёт
        return 0.15 * ease(s) if s > 0 else 0.0

    n_in = min(max(fr(0.45 * (p["sec"] - p["dive"])), 6), 7)           # влёт быстрый: лицо недолго проходит под подписью
    f0 = fr(p["dive"])
    cache = {}
    dust = Dust(60, seed=8, a=0.75, size=(1.5, 4.2), drift=(7, -5))
    ph, cam = slow_phase(p), dive_cam(p)

    def still(t):
        img = pose_frame(t, u_of)
        k = 1 - ease((t - p["slow"] + 0.1) / max(p["dive"] - p["slow"], 0.3))
        img = np.array(shot(u8(img), 553, 985, 1 + (0.10 + 0.025 * t / p["sec"]) * k))      # план ближе, чем в вопросе; к влёту — отпускает
        k = ease((t - p["slow"]) / 0.5)            # время тормозит: мягче свет, видны пылинки
        if k > 0:
            vig = 1 - 0.34 * k * np.clip(np.hypot((hero.GX - 553) / 760, (hero.GY - 1380) / 1100) - 0.25, 0, 1)
            img = dust.draw(u8(img * vig[..., None]), t, (255, 236, 200))
        q = t - p["zip"]
        if 0 < q < PULL + 0.05:
            img = speed_lines(u8(img), 1 - abs(q / PULL - 0.5) * 1.4, 1100 + LIFT, 1500 + LIFT, int(t * 1000))
        q = (t - p["back"]) / back
        if 0 < q < 1:
            img = speed_lines(u8(img), math.sin(math.pi * q) * 0.8, 1150 + LIFT, 1500 + LIFT, int(t * 1000))
        return u8(img)

    def f(i):
        t = i / FPS
        if i < f0:
            return still(t)
        if i < f0 + n_in:
            if "fly" not in cache:
                outer = still(f0 / FPS)
                u = u_of(f0 / FPS)
                y = 1345 + LIFT + (1052 - 1345) * u
                inner = G["scene"].render(ph((f0 + n_in) / FPS), cam((f0 + n_in) / FPS), cover=1.0)
                cache["fly"] = list(zoom.zoom_through(outer, inner, n_in + 1, (553, y), depth=9.0, ease="in_out", inner_point=(540, 985)))
            return cache["fly"][i - f0]
        n = 3
        acc = 0
        for j in range(n):
            s = t - j / n * 0.5 / FPS
            c = cam(s)
            acc = acc + G["scene"].render(ph(s), c, cover=1.0).astype(np.float32)
        img = acc / n
        e = ease((t - (p["sec"] - 0.16)) / 0.16)   # внутрь — в темноту между рядами
        return u8(img * (1 - 0.45 * e))
    return f


# ---------- зубчик z05 ----------
def tooth05():
    """Зубчик с картинки z05 (вид сбоку): вырезан с серого фона вместе со шнуром. Слои RGBA в нескольких размерах."""
    a = G["z05"].astype(np.float32)[880:1260, 2:1040]
    grey = np.array([215, 215, 215], np.float32)
    sat = a.max(2) - a.min(2)
    al = np.clip((sat - 14) / 22, 0, 1)
    al = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255
    al = np.clip((al - 0.45) / 0.5, 0, 1)
    col = np.where(al[..., None] > 0.02, grey + (a - grey) / np.maximum(al, 0.25)[..., None], a)
    col = np.clip(col, 0, 255)
    return col, al


X05, Y05 = 2, 880                                  # угол вырезки на картинке z05
BUMP05 = (793.0, 1101.0)                           # ось бугорка и середина бруска на z05
THICK05, HIGH05 = 165.0, 92.0                      # толщина бруска и высота бугорка
JAW05 = 95.0                                       # левый край «челюстей»


def bump05():
    if "s05" not in G:
        G["s05"] = {}
        G["s05raw"] = tooth05()
    return G["s05raw"]


def sprite05(k, flip=False, warm=0.0):
    col, al = bump05()
    key = (round(k, 4), flip, round(warm, 2))
    if key not in G["s05"]:
        c = np.clip(col * (1 + warm * np.array([0.12, 0.2, 0.5])) + warm * np.array([26, 32, 22]), 0, 255)
        im = Image.fromarray(np.dstack([c, al * 255]).astype(np.uint8), "RGBA")
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        G["s05"][key] = im.transpose(Image.FLIP_LEFT_RIGHT) if flip else im
    return G["s05"][key]


def lay05(im, k, x, y, flip=False, warm=0.0, shadow=0.5, rot=0.0):
    """Кладёт зубчик так, что ось бугорка — в x, середина бруска — в y (дробные px)."""
    spr = sprite05(k, flip, warm)
    ax = (BUMP05[0] - X05) * k
    ax = spr.width - ax if flip else ax
    ay = (BUMP05[1] - Y05) * k
    c, s = math.cos(rot), math.sin(rot)
    w, h = spr.size
    pts = [(x + (u - ax) * c - (v - ay) * s, y + (u - ax) * s + (v - ay) * c) for u in (0, w) for v in (0, h)]
    bx0, by0 = math.floor(min(p[0] for p in pts)), math.floor(min(p[1] for p in pts))
    bw, bh = math.ceil(max(p[0] for p in pts)) - bx0, math.ceil(max(p[1] for p in pts)) - by0
    if bx0 >= W or by0 >= H or bx0 + bw <= 0 or by0 + bh <= 0:
        return
    dx, dy = bx0 - x, by0 - y
    coef = (c, s, c * dx + s * dy + ax, -s, c, -s * dx + c * dy + ay)
    part = spr.transform((bw, bh), Image.AFFINE, coef, Image.BICUBIC)
    a = part.getchannel("A")
    if shadow:
        sh = a.filter(ImageFilter.GaussianBlur(13 * k + 3)).point(lambda v: int(v * shadow))
        im.paste((3, 12, 14), (bx0 + 2, by0 + int(20 * k)), sh)
    im.paste(part.convert("RGB"), (bx0, by0), a)


def backdrop(t, dark=1.0, speed=30.0):
    """Фон под крупные зубчики: мы внутри молнии — её же ряды далеко не в фокусе; медленно плывёт."""
    if "back" not in G:
        big = G["scene"].render(0.3, (540, 120, 1.15), slider=False)
        src = Image.fromarray(big).resize((1242, 2208), Image.BICUBIC).filter(ImageFilter.GaussianBlur(21))
        G["back"] = np.asarray(src, np.float32)
        g = 1.05 - 0.55 * np.clip(np.hypot((hero.GX - 540) / 900, (hero.GY - 1010) / 1250), 0, 1)
        G["backg"] = g[..., None].astype(np.float32) * np.array([0.62, 0.70, 0.74], np.float32)
    y = 60 + speed * t
    i = int(y)
    f = y - i
    b = G["back"]
    return (b[i:i + H, 81:81 + W] * (1 - f) + b[i + 1:i + 1 + H, 81:81 + W] * f) * G["backg"] * dark + np.array([2, 14, 17], np.float32)


def ring(im, c, r, a, color=YEL, width=7):
    """Кольцо-акцент с тёмной каймой."""
    if a <= 0.02 or r < 3:
        return
    s, R = 2, int(r + width * 2 + 10)
    box = (int(c[0]) - R, int(c[1]) - R)
    for w, col, k, bl in ((width + 7, (10, 14, 16), 0.45, 3), (width, color, 1.0, 0.6)):
        m = Image.new("L", (2 * R * s, 2 * R * s), 0)
        ox, oy = (c[0] - box[0]) * s, (c[1] - box[1]) * s
        ImageDraw.Draw(m).ellipse([ox - r * s, oy - r * s, ox + r * s, oy + r * s], outline=int(255 * a * k), width=int(w * s))
        m = m.resize((2 * R, 2 * R), Image.LANCZOS).filter(ImageFilter.GaussianBlur(bl))
        im.paste(col, box, m)


def flash05(im, x, y, a, r=150):
    """Вспышка-искра в точке щелчка."""
    if a <= 0.02:
        return im
    f = glow_spot(np.asarray(im), (x, y), r * 0.45, a, (255, 226, 150))
    im = Image.fromarray(f)
    d = Image.new("L", (W, H), 0)
    g = ImageDraw.Draw(d)
    for k in range(10):
        q = k * math.pi / 5 + 0.3
        r0, r1 = r * (0.45 + 0.5 * (1 - a)), r * (0.62 + 0.75 * (1 - a))
        g.line([(x + r0 * math.cos(q), y + r0 * math.sin(q)), (x + r1 * math.cos(q), y + r1 * math.sin(q))], fill=int(255 * a), width=6)
    im.paste((255, 244, 210), (0, 0), d.filter(ImageFilter.GaussianBlur(1)))
    return im


# ---------- 3. pair ----------
KP = 0.66                                          # масштаб зубчика в паре


def pair_click(p):
    """Щелчок — через 0,6 с после слова «ямка», но не позже, чем за 0,3 с до конца клипа."""
    return max(min(p["dent"] + 0.62, p["sec"] - 0.30), p["dent"] + 0.20)


def pair(p):
    dust = Dust(40, seed=5, a=0.45)
    y0 = 1120.0                                    # середина нижнего (левого) зубчика
    step = (THICK05 + 7) * KP                      # сцеплены: правый лежит на левом
    click = pair_click(p)

    def f(i):
        t = i / FPS
        im = Image.fromarray(u8(backdrop(t)))
        br = 5 * math.sin(2.2 * t)
        # левый выплывает слева, правый — справа и выше; потом правый садится на бугорок
        xl = 540 - 900 * (1 - float(core.overshoot(min(t / 0.55, 1), 1.1)))
        qr = (t - p["other"]) / 0.55
        xr = 540 + 900 * (1 - float(core.overshoot(min(max(qr, 0), 1), 1.1)))
        down = ease((t - (click - 0.30)) / 0.30) ** 1.6
        hover = 150 + 10 * math.sin(3.0 * t)
        yr = y0 - step - hover * (1 - down)
        sq = math.exp(-14 * (t - click)) * math.sin(60 * (t - click)) * 5 if t > click else 0
        wl = math.exp(-((t - p["bump"] - 0.15) / 0.28) ** 2)
        wr = math.exp(-((t - p["dent"] - 0.15) / 0.28) ** 2)
        sway = 0.030 * (1 - down)
        lay05(im, KP, xl, y0 + 2 * br * (1 - down) + sq, False, 0.0, rot=sway * math.sin(2.6 * t))
        if qr > 0:
            lay05(im, KP, xr, yr + sq, True, 0.0, rot=-sway * math.sin(2.9 * t + 1))
        # бугорок и ямка: свет и кольцо
        by, dy = y0 + 2 * br * (1 - down) - (THICK05 / 2 + HIGH05 * 0.45) * KP, yr + (THICK05 / 2 - 34) * KP
        for at, x, y, r in ((p["bump"], xl, by, 84), (p["dent"], xr, dy, 84)):
            q = t - at
            if 0 <= q < 0.85 and t < click - 0.05:
                a = min(q / 0.08, 1) * min((0.85 - q) / 0.25, 1)
                ring(im, (x, y), r * (0.7 + 0.3 * float(core.overshoot(min(q / 0.25, 1), 2.2))), a)
                im = Image.fromarray(glow_spot(np.asarray(im), (x, y), 62, 0.55 * a * (0.7 + 0.3 * math.sin(14 * q))))
        del wl, wr
        im = flash05(im, 540, y0 - THICK05 / 2 * KP - 30, max(0, 1 - (t - click) / 0.3) if t >= click else 0, 170)
        fade = ease(t / 0.14)
        return dust.draw(u8(np.asarray(im, np.float32) * (0.55 + 0.45 * fade)), t)
    return f


# ---------- 4. jam ----------
KJ = 0.56
PITCHJ = 2 * (THICK05 + 7) * KJ                    # шаг одного ряда: в сцепленной молнии зубчики этих двух рядов чередуются


def jam_limit():
    """На сколько px от полного сцепления прямые ряды упираются друг в друга (по вырезке z05, попиксельно)."""
    if "jam" in G:
        return G["jam"]
    spr = np.asarray(sprite05(KJ).getchannel("A")) > 128
    ax = round((BUMP05[0] - X05) * KJ)
    body = spr.copy()
    body[:, :int(280 * KJ)] = False                # шнур и челюсти в упоре не участвуют
    h, w = body.shape
    half = PITCHJ / 2
    size = (int(h + 3 * PITCHJ), 2 * w + 400)
    cx = size[1] // 2
    L = np.zeros(size, bool)
    L[int(PITCHJ):int(PITCHJ) + h, cx - ax:cx - ax + w] |= body
    fl = body[:, ::-1]
    d = 0
    for d in range(0, 260):
        R = np.zeros(size, bool)
        for s in (-half, half):
            y = int(round(PITCHJ + s))
            x = cx - (w - ax) + d
            R[y:y + h, x:x + w] |= fl
        if not (L & R).any():
            break
    G["jam"] = d
    return d


def bar(im, x, y0, y1, color, a, wide=52, w=13):
    """Размерная скоба «I»: сколько места нужно / сколько есть."""
    if a <= 0.02:
        return
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for ww, v in ((w, 255),):
        d.line([(x, y0), (x, y1)], fill=v, width=ww)
        for y in (y0, y1):
            d.line([(x - wide / 2, y), (x + wide / 2, y)], fill=v, width=ww)
    box = (int(x - wide), int(min(y0, y1) - 20), int(x + wide), int(max(y0, y1) + 20))
    m = m.crop(box)
    im.paste((8, 12, 14), (box[0], box[1]), m.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(2)).point(lambda v: int(v * 0.75 * a)))
    im.paste(color, (box[0], box[1]), m.filter(ImageFilter.GaussianBlur(0.7)).point(lambda v: int(v * a)))


def jam(p):
    dust = Dust(40, seed=6, a=0.4)
    lim = jam_limit() / 2 + 1.0                    # каждая сторона не доходит до середины на столько
    h1, h2 = p["hits"][0], p["hits"][1]
    far = 190.0
    # раздвижка: старт — пара из прошлого клипа расходится, удар, отскок, удар, дрожь под нажимом
    hold = pchip([(0.0, 60.0), (0.32, far), (h1 - 0.14, far * 0.9), (h1, 0.0)])
    zo = pchip([(0.0, math.log(KP / KJ)), (0.45, 0.0), (9, 0.0)])

    def gap(t):
        if t < h1:
            return hold(t)
        if t < h2:
            q = (t - h1) / (h2 - h1)
            return 95 * 4 * q * (1 - q) if q < 1 else 0.0
        return 9 * math.exp(-9 * (t - h2)) * abs(math.sin(26 * (t - h2)))

    def f(i):
        t = i / FPS
        shake = sum(13 * math.exp(-13 * (t - h)) * math.sin(70 * (t - h)) for h in (h1, h2) if t >= h)
        z = math.exp(zo(t))
        g = gap(t) + lim
        press = ease((t - h2) / 0.3)
        tremble = press * 1.6 * math.sin(2 * math.pi * 11 * t)
        im = Image.fromarray(u8(backdrop(t, 0.8)))
        cy = 1060.0
        y_of = lambda j: cy + (j * PITCHJ) * z + shake * 0.5      # noqa: E731
        xl, xr = 540 - g * z + tremble, 540 + g * z + tremble
        # тесьма каждого ряда: край ткани с зажатым бортиком
        draw_tape(im, xl - (BUMP05[0] - JAW05 - 100) * KJ * z, z, False, cy + shake * 0.5, t)
        draw_tape(im, xr + (BUMP05[0] - JAW05 - 100) * KJ * z, z, True, cy + shake * 0.5, t)
        for j in range(-6, 7):
            lay05(im, KJ * z, xl, y_of(j), False, 0, 0.45)
            lay05(im, KJ * z, xr, y_of(j - 0.5), True, 0, 0.45)
        # искры в точках упора
        for h in (h1, h2):
            a = max(0, 1 - (t - h) / 0.28) if t >= h else 0
            if a > 0:
                for j in (-1, 0, 1):
                    im = flash05(im, 540 + 8, y_of(j) - 26, a * (0.9 if h == h2 else 0.6), 80)
        # щели: сколько нужно (жёлтая скоба — зубчик с бугорком) и сколько есть (красная)
        q = t - p["narrow"]
        if q > 0:
            need = (THICK05 + HIGH05) * KJ
            have = PITCHJ - need
            a = min(q / 0.10, 1)
            pulse = 0.66 + 0.34 * math.sin(2 * math.pi * 2.2 * q)
            for j in (-1, 0, 1):                                                 # щель правого ряда: от бугорка нижнего до низа верхнего
                top = y_of(j - 0.5) + THICK05 / 2 * KJ
                m = Image.new("L", (W, H), 0)
                ImageDraw.Draw(m).rounded_rectangle([xr + 42, top - 2, xr + 300, top + have + 2], 10, fill=int(235 * a * pulse * (1 if j == 0 else 0.45)))
                im.paste(RED, (0, 0), m.filter(ImageFilter.GaussianBlur(4)))
            top = y_of(-0.5) + THICK05 / 2 * KJ
            bar(im, xr + 245, top, top + have, WHITE, a)
            go = ease((q - 0.38) / 0.34)                                         # «сколько нужно» переезжает к щели — не влезает
            yb = y_of(0) + THICK05 / 2 * KJ
            y1_ = yb + (top + have / 2 + need / 2 - yb) * go
            bar(im, xl - 12 + (xr + 150 - xl + 12) * go, y1_ - need, y1_, YEL, a)
        return dust.draw(shade(np.asarray(im)), t)
    return f


def draw_tape(im, x, z, right, cy, t):
    """Край тесьмы под зубчиками: z06 (бортик со строчкой), мягкая тень по краю."""
    if "tape" not in G:
        a = G["scene"].z06[:1797, 250:448]
        G["tape"] = Image.fromarray(a).resize((round(198 * 1.5), round(1797 * 1.5)), Image.BICUBIC)
        b = G["scene"].z06[:1797, 632:830]
        G["tapeR"] = Image.fromarray(b).resize((round(198 * 1.5), round(1797 * 1.5)), Image.BICUBIC)
    src = G["tapeR" if right else "tape"]
    w, h = round(src.width * z), H
    y0 = (src.height - H / z) / 2
    part = src.resize((w, h), Image.BILINEAR, box=(0, y0, src.width, y0 + H / z))
    xi = round(x) if right else round(x) - w
    sh = Image.new("L", (80, H), 0)
    ImageDraw.Draw(sh).rectangle([30, 0, 50, H], fill=170)
    sh = sh.filter(ImageFilter.GaussianBlur(11))
    im.paste((2, 10, 12), (round(x) - 40, 0), sh)
    im.paste(part, (xi, 0))
    ed = Image.linear_gradient("L").rotate(90).resize((26, H))           # скруглённый бортик
    ed = ed if not right else ed.transpose(Image.FLIP_LEFT_RIGHT)
    im.paste((2, 16, 18), (round(x) - 26 if not right else round(x), 0), ed.point(lambda v: int(v * 0.7)))
    if (right and xi + w < W) or (not right and xi > 0):                  # за тесьмой — та же ткань
        fill = G["scene"].z06[:, 20:240]
        fim = Image.fromarray(fill).resize((400, H), Image.BICUBIC)
        im.paste(fim, (xi + w, 0) if right else (xi - 400, 0))


# ---------- 5. slider ----------
def slider_motion(p):
    """Фаза и камера. Подсвеченный левый зубчик 0 входит между двумя правыми ровно на слово «ныряет» и встаёт на «выпрямился»."""
    e = p["sec"]
    dive, st = p["dive"], p["straight"]
    # s = фаза · шаг для зубчика с номером 0 левого ряда: −1,55 — на изгибе, +0,12 — уже на прямой
    ph = pchip([(0.0, -9.2), (0.36, -6.2), (p["bend"], -4.55), (p["gaps"], -3.15), (dive - 0.05, -1.75), (st - 0.15, 0.05), (p["trap"], 0.95), (e, 1.35), (e + 1, 1.9)])
    cam = cam_keys([(0.0, 540, 330, 1.0), (0.34, 540, 955, 1.0), (p["bend"] + 0.2, 540, 975, 1.06), (p["gaps"] + 0.1, 540, 960, 1.30), (dive + 0.15, 540, 975, 1.58),
                    (st, 540, 988, 1.62), (p["trap"], 540, 1004, 1.62), (e, 540, 1012, 1.58), (e + 1, 540, 1012, 1.5)])
    return ph, cam


def gap_poly(a, b, side, pull=0.0):
    """Щель между головками соседних зубчиков одного ряда: a — верхний, b — нижний (положения на пути)."""
    p = [Z.tip_of(a, 33, 70), Z.tip_of(a, 33, 124), Z.tip_of(b, -33, 124), Z.tip_of(b, -33, 70)]
    return [((W - x) if side else x, y) for x, y in p]


def soft_poly(im, pts, color, a, blur=7):
    if a <= 0.02:
        return
    x0, y0 = int(min(q[0] for q in pts)) - 30, int(min(q[1] for q in pts)) - 30
    x1, y1 = int(max(q[0] for q in pts)) + 30, int(max(q[1] for q in pts)) + 30
    if x1 <= 0 or y1 <= 0 or x0 >= W or y0 >= H:
        return
    m = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(m).polygon([(x - x0, y - y0) for x, y in pts], fill=int(255 * min(a, 1)))
    im.paste(color, (x0, y0), m.filter(ImageFilter.GaussianBlur(blur)))


def arrow_path(im, pts, a, color=(255, 255, 255), width=12, head=34, grow=1.0):
    """Стрелка вдоль ломаной (точки кадра); grow — какая доля уже нарисована."""
    if a <= 0.02 or grow <= 0.05:
        return
    p = np.array(pts, float)
    d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    L = d[-1] * min(grow, 1)
    at = lambda v: np.array([np.interp(v, d, p[:, 0]), np.interp(v, d, p[:, 1])])      # noqa: E731
    neck = max(L - head * 0.3, 0.0)
    q = np.array([at(v) for v in np.linspace(0, neck, 40)])
    tip = at(L)
    v = tip - at(max(L - head * 0.5, 0.0))
    v = v / max(np.hypot(*v), 1e-6)
    n = np.array([-v[1], v[0]])
    m = Image.new("L", (W, H), 0)
    g = ImageDraw.Draw(m)
    g.line([tuple(x) for x in q], fill=255, width=width, joint="curve")
    g.ellipse([q[0][0] - width / 2, q[0][1] - width / 2, q[0][0] + width / 2, q[0][1] + width / 2], fill=255)
    g.polygon([tuple(tip + v * head * 0.5), tuple(tip - v * head * 0.45 + n * head * 0.55), tuple(tip - v * head * 0.45 - n * head * 0.55)], fill=255)
    im.paste((6, 14, 16), (0, 0), m.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(3)).point(lambda x: int(x * 0.6 * a)))
    im.paste(color, (0, 0), m.filter(ImageFilter.GaussianBlur(0.8)).point(lambda x: int(x * a)))


def slider(p):
    ph, cam = slider_motion(p)
    yy, xx = hero.GY, hero.GX
    dust = Dust(34, seed=9, a=0.4)

    def f(i):
        t = i / FPS
        c = cam(t)
        F = ph(t)
        z = c[2]
        scr = lambda x, y: ((x - c[0]) * z + 540, (y - c[1]) * z + 960)     # noqa: E731
        # рентген-окно: круг раскрывается от середины бегунка
        q = (t - (p["bend"] - 0.28)) / 0.5
        cover, mask, rim = 1.0, None, None
        if q > 0:
            r = 520 * ease(q) * z
            o = scr(540, 985)
            dist = np.hypot(xx - o[0], yy - o[1]) - r
            if q >= 1:
                cover = 0.0
            else:
                mask = np.clip(dist / 2 + 0.5, 0, 1)
                rim = np.exp(-np.abs(dist) / 7) * (1 - ease((q - 0.6) / 0.4))
        # какой зубчик ведём
        warm = ease((t - (p["gaps"] + 0.35)) / 0.3)
        hot = {(0, 0): 0.95 * warm} if warm > 0 else None
        a_gap = ease((t - p["gaps"]) / 0.3) * (1 - ease((t - p["straight"]) / 0.4))
        a_arc = ease((t - p["bend"] - 0.10) / 0.25) * (1 - ease((t - p["gaps"] - 0.25) / 0.35))
        lock = t - p["trap"]

        def under(im, to):
            if a_gap <= 0:
                return
            for side in (0, 1):
                for k in range(-14, 10):
                    s = (k + 0.5 * side + F) * Z.P                      # верхний из пары
                    sb = s + Z.P
                    if not -430 < s + Z.P / 2 < -30:
                        continue
                    w = min((s + Z.P / 2 + 430) / 90, 1) * min((-30 - s - Z.P / 2) / 90, 1)
                    main = 1.0 if (side == 1 and k == -1 and warm > 0) else 0.42 if warm > 0 else 0.85
                    pulse = 0.72 + 0.28 * math.sin(2 * math.pi * 1.6 * (t - p["gaps"]))
                    soft_poly(im, [to(*q_) for q_ in gap_poly(Z.PATH.at(s), Z.PATH.at(sb), side)], (255, 226, 112), a_gap * w * main * pulse, 7 * z)

        img = G["scene"].render(F, c, cover=cover, hot=hot, under=under, mask=mask)
        if t < 0.34:                                                   # влетает снизу — со смазом
            ex = [G["scene"].render(ph(t - j / 4 * 0.5 / FPS), cam(t - j / 4 * 0.5 / FPS), cover=1.0).astype(np.float32) for j in range(1, 4)]
            img = u8((img.astype(np.float32) + sum(ex)) / 4)
        if a_arc > 0:                                                  # изгиб ряда: стрелки снаружи, вдоль обеих дуг
            im = Image.fromarray(img)
            for side in (0, 1):
                pts = [(Z.PATH.at(s), 92) for s in np.linspace(-470, 60, 30)]
                pts = [(x - d * math.cos(th), y + d * math.sin(th)) for (x, y, th), d in pts]
                arrow_path(im, [scr(W - x if side else x, y) for x, y in pts], a_arc, YEL, 17, 52, grow=ease((t - p["bend"] - 0.1) / 0.5))
            img = np.asarray(im)
        if rim is not None:
            img = u8(mix(img, np.full_like(img, 255), (rim * 0.9)[..., None]))
        # зубчик заперт: две скобы сверху и снизу смыкаются на нём, вспышка
        if lock > -0.05:
            x, y = Z.tip_of(Z.PATH.at(F * Z.P), 0, 96)
            X, Y = scr(x, y)
            im = Image.fromarray(img)
            q = min(max(lock / 0.22, 0), 1)
            a = min(max(lock / 0.1, 0), 1) * (1 - ease((lock - 1.0) / 0.3))
            off = (150 - 72 * float(core.overshoot(q, 2.0))) * z / 1.8
            for s in (-1, 1):
                arrow_path(im, [(X, Y + s * (off + 78 * z / 1.8)), (X, Y + s * off)], a, YEL, 15, 46)
            img = np.asarray(im)
            img = glow_spot(img, (X, Y), 90, 0.75 * max(0, 1 - lock / 0.35) if lock >= 0 else 0)
        # щелчок, когда подсвеченный сел на бугорок
        s0 = t - click_time(p)
        if 0 <= s0 < 0.3:
            X, Y = scr(*Z.tip_of(Z.PATH.at(F * Z.P), 34, 93))
            img = np.asarray(flash05(Image.fromarray(img), X, Y, 0.85 * (1 - s0 / 0.3), 110))
        return dust.draw(shade(img), t)
    return f


def crossings(ph, t0, t1, shift=0.0, both=True):
    """Моменты, когда очередной зубчик садится на место: фаза проходит целое (левый ряд) или половину (правый)."""
    ts = np.arange(t0, t1, 1 / 2000)
    v = np.array([ph(x) for x in ts]) * (2 if both else 1) + shift * (2 if both else 1)
    k = np.floor(v)
    i = np.flatnonzero(np.diff(k) != 0)
    return ts[i], (v[np.minimum(i + 20, len(v) - 1)] - v[np.maximum(i - 20, 0)]) / (ts[np.minimum(i + 20, len(v) - 1)] - ts[np.maximum(i - 20, 0)])


SEAT = 0.22                                        # зубчик считается севшим, когда до конца дуги осталось −0,22 шага


def click_time(p):
    ph, _ = slider_motion(p)
    ts = np.arange(p["dive"] - 0.3, p["trap"] + 0.3, 1 / 200)
    v = np.array([ph(x) for x in ts])
    return float(ts[int(np.argmax(v > -SEAT))])


# ---------- 6. tug ----------
def tug(p):
    img0, dust = G["z07"], Dust(30, seed=2, a=0.4)
    L = LIFT
    pts = [(318, 1275 + L), (780, 1275 + L), (100, 1330 + L), (965, 1330 + L), (430, 1290 + L), (670, 1290 + L), (553, 1060 + L), (553, 1275 + L), (553, 1500 + L), (553, 1700 + L), (553, 870 + L),
           (440, 1000 + L), (670, 1000 + L), (553, 700 + L), (380, 890 + L), (730, 890 + L), (320, 1000 + L), (770, 1000 + L), (270, 1700 + L), (810, 1700 + L), (553, 505 + L), (270, 700 + L), (790, 700 + L)]

    def force(t):
        a = ease((t - p["pull"]) / 0.16) * (1 - 0.55 * ease((t - p["hold"] + 0.18) / 0.14))
        b = ease((t - p["hold"]) / 0.12)
        return max(a, b)

    def chain(t):
        """«Держит!»: сцепленный ряд крупно. Половины тянут врозь — бугорки упираются в ямки, хода нет (зазор меньше 1 px мира)."""
        q = t - p["hold"]
        ph, cam = unzip_motion(P["unzip"])
        c0 = cam(0.0)
        F = ph(0.0)
        pull = 0.9 * min(q / 0.08, 1) * (0.72 + 0.28 * math.sin(2 * math.pi * 12 * q)) * (1 - ease((t - p["sec"] + 0.18) / 0.16))
        z = c0[2] * (1 + 0.10 * math.exp(-7 * q))
        cx = 540 + 1.6 * math.sin(2 * math.pi * 12.7 * q) * (1 - ease((t - p["sec"] + 0.18) / 0.16))
        img = G["scene"].render(F, (cx, c0[1], z), pull=pull)
        a = min(q / 0.10, 1) * (1 - ease((t - p["sec"] + 0.20) / 0.16))
        im = Image.fromarray(img)
        for s in (-1, 1):
            far = 250 + 26 * math.sin(2 * math.pi * 3 * q)
            for dy in (-210, 0, 210):
                arrow_path(im, [(540 + s * (far - 60), 1010 + dy), (540 + s * (far + 90), 1010 + dy)], a, YEL, 20, 62)
        out = np.array(im)
        g = q / 0.45
        return glint(out, 540, 1750 - 1150 * g, 0.9 * math.sin(math.pi * g), 110, 12) if 0 < g < 1 else out

    def f(i):
        t = i / FPS
        if t >= p["hold"]:
            return dust.draw(shade(chain(t)), t)
        k = force(t)
        j = math.sin(2 * math.pi * 11.3 * t) * k
        j2 = math.sin(2 * math.pi * 8.7 * t + 1) * k
        m = {0: (-17 * k + 2 * j, 2 * j2), 1: (17 * k + 2 * j2, -2 * j), 2: (-13 * k, 5 * k), 3: (13 * k, 5 * k), 4: (-13 * k, j), 5: (13 * k, -j), 6: (j, 4 * k), 7: (1.5 * j, 0), 8: (j, 0), 10: (2.5 * j, 7 * k + 1.5 * j2),
             11: (-5 * k + 2 * j, 7 * k), 12: (5 * k + 2 * j, 7 * k), 13: (2.5 * j, 7 * k), 14: (-3 * k + 2 * j, 6 * k), 15: (3 * k + 2 * j, 6 * k), 20: (3 * j, 7 * k + 2 * j2), 21: (3 * j, 7 * k), 22: (3 * j, 7 * k)}
        at = [(x + m.get(n, (0, 0))[0], y + m.get(n, (0, 0))[1]) for n, (x, y) in enumerate(pts)]
        out = u8(hero.bend(img0, at, pts))
        z = 1.0 + 0.05 * ease(t / 0.3) + 0.03 * ease((t - p["hold"]) / 0.12)
        out = np.array(shot(out, 540 + 2 * j, 1010 + 2 * j2, z))
        return dust.draw(out, t)
    return f


# ---------- 7. unzip ----------
def unzip_motion(p):
    """Сначала камера стоит на куртке, и бегунок въезжает сверху (куртка неподвижна: камера едет ровно вместе с тесьмой),
    потом камера держит бегунок: видно, как клин разводит зубчики; к концу — разгон."""
    e, w = p["sec"], p["wedge"]
    ph = pchip([(0.0, 26.0), (p["down"], 25.1), (p["down"] + 0.35 * (w - p["down"]), 23.4), (w - 0.10, 20.1), (w + 0.45 * (max(p["part"], w + 0.25) - w), 19.1), (max(p["part"], w + 0.25), 17.4), (e, 8.0), (e + 1, -4.0)])
    zo = pchip([(0.0, math.log(1.32)), (w, math.log(1.32)), (p["part"], math.log(1.30)), (e, math.log(1.05)), (e + 1, 0.0)])
    cy = pchip([(0.0, 1035.0), (w, 1035.0), (p["part"], 985.0), (e, 890.0), (e + 1, 850.0)])

    def cam(t):
        return 540.0, cy(t) + max(ph(t) - 20.1, 0.0) * Z.P, math.exp(zo(t))
    return ph, cam


def unzip(p):
    ph, cam = unzip_motion(p)
    dust = Dust(34, seed=12, a=0.4)

    def f(i):
        t = i / FPS
        v = abs(ph(t + 0.02) - ph(t - 0.02)) / 0.04
        n = 1 if v < 2.2 else 3 if v < 5 else 5
        w = ease((t - p["wedge"] + 0.1) / 0.2) * (1 - 0.5 * ease((t - p["part"] - 0.4) / 0.4))
        a = ease((t - p["part"]) / 0.18) * (1 - ease((t - p["part"] - 0.75) / 0.3))

        def decor(im, to, polys):
            if a > 0:                                                  # клин толкает концы врозь
                for s in (-1, 1):
                    pts = [(540 + s * (70 + 95 * q), 830 - 150 * q) for q in np.linspace(0, 1, 12)]
                    arrow_path(im, [to(*q) for q in pts], a, grow=ease((t - p["part"]) / 0.35), width=13, head=40)
        acc = 0
        for j in range(n):
            s = t - j / n * 0.5 / FPS
            pulse = w * (0.72 + 0.28 * math.sin(2 * math.pi * 2 * (t - p["wedge"])))
            acc = acc + G["scene"].render(ph(s), cam(s), wedge=pulse, decor=decor if a > 0 else None).astype(np.float32)
        img = acc / n
        if w > 0:
            c = cam(t)
            img = glow_spot(u8(img), (540, (790 - c[1]) * c[2] + 960), 90, 0.28 * w)
        return dust.draw(shade(img), t)
    return f


# ---------- 8. scarf ----------
SLID = (769.0, 1303.0)                             # бегунок друга на z08


class Tail:
    """Хвост шарфа под бегунком: вырезан, под ним восстановлена куртка; втягивается вверх, сужаясь у бегунка."""
    Y0, Y1 = 1322, 1878

    def __init__(self):
        a = G["z08"].astype(np.float32)
        b = G["z08b"]
        r, g, bl = a[..., 0], a[..., 1], a[..., 2]
        red = (g < 0.46 * r) & (r > 46) & (bl < 0.52 * r)
        zone = Image.new("L", (W, H), 0)
        ImageDraw.Draw(zone).polygon([(762, 1322), (776, 1322), (800, 1372), (812, 1480), (812, 1700), (806, 1872), (700, 1878), (580, 1822), (590, 1760), (636, 1560), (652, 1478), (700, 1380)], fill=255)
        zone = np.asarray(zone) > 0
        m = red & zone
        # края хвоста по строкам
        rows = np.arange(self.Y0, self.Y1)
        el, er = np.zeros(len(rows)), np.zeros(len(rows))
        for i, y in enumerate(rows):
            xs = np.flatnonzero(m[y])
            el[i], er[i] = (xs[0], xs[-1]) if len(xs) > 5 else (769, 770)
        hand = (rows > 1352) & (rows < 1512)        # здесь хвост закрыт кулаками: край — прямой между видимыми местами
        el[hand] = np.interp(rows[hand], [1352, 1512], [728, el[rows == 1512][0]])
        er[hand] = np.interp(rows[hand], [1352, 1512], [790, er[rows == 1512][0]])
        el[rows <= 1352] = np.interp(rows[rows <= 1352], [1322, 1352], [763, 728])
        er[rows <= 1352] = np.interp(rows[rows <= 1352], [1322, 1352], [775, 790])
        k = np.ones(9) / 9
        el2, er2 = np.convolve(np.pad(el, 4, "edge"), k, "valid"), np.convolve(np.pad(er, 4, "edge"), k, "valid")
        self.rows, self.el, self.er = rows, el2, er2
        # развёртка хвоста: строки — вдоль, столбцы — поперёк
        n = 240
        u = (np.arange(n) + 0.5) / n
        src = rows.astype(float).copy()
        src[src < 1516] = 1516 + (1516 - src[src < 1516])                   # под кулаками вязки не видно — берём соседнюю
        i = np.clip(np.round(src - self.Y0).astype(int), 0, len(rows) - 1)
        mx = el2[i][:, None] + (er2 - el2)[i][:, None] * u[None]
        my = np.repeat(src[:, None], n, 1)
        self.tex = hero.sample(G["z08"], mx.astype(np.float32), my.astype(np.float32))
        al = hero.sample((m * 255).astype(np.uint8)[..., None], mx.astype(np.float32), my.astype(np.float32))[..., 0] / 255
        al = np.where(src[:, None] < 1700, 1.0, al)                         # у бахромы — как на картинке
        self.al = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0)), np.float32) / 255
        # кулаки и рукава: что остаётся поверх
        skin = (g > 0.46 * r) & (g < 0.86 * r) & (r > 96)
        fist = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(fist)
        d.polygon([(628, 1392), (668, 1356), (728, 1356), (748, 1384), (746, 1420), (712, 1462), (690, 1480), (628, 1478), (618, 1440)], fill=255)
        d.polygon([(752, 1400), (790, 1374), (836, 1378), (884, 1430), (884, 1500), (800, 1500), (768, 1470), (752, 1434)], fill=255)
        near = np.asarray(Image.fromarray((red & zone).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(19))) > 0
        f = (np.asarray(fist) > 0) & ~red & ~(near & ~skin)                 # тёмно-красные щёлки у самого шарфа — не кулак
        self.fist = np.asarray(Image.fromarray((f * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(1.0)), np.float32)[..., None] / 255
        # куртка под хвостом: с z08b, подогнана по молнии и низу
        at = [(769, 1322), (769, 1500), (769, 1690), (560, 1690), (985, 1690), (575, 1500), (960, 1500), (769, 1760), (600, 1880), (940, 1880), (700, 1880)]
        fr_ = [(749, 1250), (750, 1500), (747, 1722), (560, 1722), (975, 1722), (580, 1500), (960, 1500), (752, 1775), (600, 1880), (940, 1880), (700, 1880)]
        # между кулаками должна быть куртка с молнией, а не кулаки z08b: берём зеркально полосу под ними
        b = b.astype(np.float32).copy()
        y0, y1, x0, x1 = 1335, 1500, 640, 870
        ramp = np.minimum(np.minimum((np.arange(x0, x1) - x0) / 14, (x1 - 1 - np.arange(x0, x1)) / 14), 1)[None] * np.minimum((np.arange(y0, y1) - y0) / 10, 1)[:, None]
        b[y0:y1, x0:x1] += (b[y1:2 * y1 - y0, x0:x1][::-1] - b[y0:y1, x0:x1]) * ramp[..., None].astype(np.float32)
        plate = hero.bend(u8(b), at, fr_)
        # красная кромка свитера продолжается за хвостом
        y0, y1 = 1684, 1768
        xs = np.arange(588, 815)
        src_x = 822 + np.abs((815 - xs) % 230 - 0) * 0.55
        hem = hero.sample(G["z08"], np.repeat(src_x[None].astype(np.float32), y1 - y0, 0), np.repeat(np.arange(y0, y1, dtype=np.float32)[:, None], len(xs), 1))
        hr = (hem[..., 1] < 0.5 * hem[..., 0]) & (hem[..., 0] > 40)
        hm = np.asarray(Image.fromarray((hr * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(7)).filter(ImageFilter.GaussianBlur(1.2)), np.float32)[..., None] / 255
        plate[y0:y1, 588:815] += (hem - plate[y0:y1, 588:815]) * hm
        hole = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(15))
        full = np.zeros((H, W), bool)                                       # весь силуэт хвоста, вместе с закрытым кулаками
        for i, y in enumerate(rows):
            full[y, int(el2[i]) - 6:int(er2[i]) + 7] = True
        hole = np.maximum(np.asarray(hole), (full & (np.arange(H)[:, None] < 1700)) * 255)
        hm = np.asarray(Image.fromarray(hole.astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), np.float32)[..., None] / 255
        leg = Image.new("L", (W, H), 0)                                     # тень хвоста на джинсах уходит вместе с хвостом
        ImageDraw.Draw(leg).polygon([(604, 1772), (800, 1772), (800, 1960), (604, 1960)], fill=255)
        hm = np.maximum(hm, np.asarray(leg.filter(ImageFilter.GaussianBlur(7)), np.float32)[..., None] / 255)
        self.clean = a + (plate - a) * hm
        self.clean += (a - self.clean) * self.fist

    def draw(self, shift, sway=0.0, tremble=0.0):
        """Кадр z08 с хвостом, втянутым на shift px."""
        out = self.clean.copy()
        rows = self.rows
        L = len(rows)
        src = rows + shift                                                  # какая строка шарфа сейчас на этой высоте
        k = np.clip((rows - 1490) / 170.0, 0, 1)
        k = k * k * (3 - 2 * k)
        j = np.clip(src - self.Y0, 0, L - 1).astype(int)
        el = self.el * (1 - k) + self.el[j] * k
        er = self.er * (1 - k) + self.er[j] * k
        sw = sway * np.clip((rows - 1500) / 300.0, 0, 1) ** 1.3 + tremble * np.sin(rows / 21.0)
        x0 = 575
        xs = np.arange(x0, 830, dtype=np.float32)
        u = (xs[None] - (el + sw)[:, None]) / np.maximum(er - el, 6)[:, None] * self.tex.shape[1]
        ok = (u > 0) & (u < self.tex.shape[1] - 1) & (src[:, None] < self.Y1 - 2)
        my = np.repeat((src - self.Y0)[:, None], len(xs), 1).astype(np.float32)
        col = hero.sample(self.tex.astype(np.float32), u.astype(np.float32), my)
        al = hero.sample((self.al * 255)[..., None].astype(np.float32), u.astype(np.float32), my)[..., 0] / 255
        edge = np.clip(np.minimum(u, self.tex.shape[1] - 1 - u) / self.tex.shape[1] * np.maximum(er - el, 6)[:, None] + 0.5, 0, 1)
        al = (al * ok * edge)[..., None]
        al = al * (1 - self.fist[rows[0]:rows[-1] + 1, x0:830])
        dark = 1 - 0.55 * np.clip(1 - (rows - 1322) / 40.0, 0, 1)           # у самого бегунка — в тень
        part = out[rows[0]:rows[-1] + 1, x0:830]
        part += (col * dark[:, None, None] - part) * al
        return out


def scarf_pose():
    pairs = [((769, 1300), (750, 1215)), ((769, 1400), (751, 1320)), ((680, 1415), (705, 1412)), ((820, 1425), (802, 1415)), ((760, 1000), (725, 1000)), ((716, 1010), (672, 975)), ((820, 970), (770, 1000)),
             ((795, 1070), (705, 1075)), ((745, 740), (760, 740)), ((560, 890), (580, 890)), ((950, 880), (965, 930)), ((915, 985), (870, 1040)), ((800, 1130), (745, 1135)),
             ((590, 1150), (605, 1150)), ((1000, 1100), (935, 1095)), ((520, 1380), (530, 1360)), ((1055, 1370), (1025, 1360)), ((560, 1700), (560, 1710)), ((990, 1690), (975, 1710)),
             ((290, 740), (310, 715)), ((290, 890), (272, 845)), ((400, 850), (390, 845)), ((365, 915), (330, 895)), ((390, 950), (330, 935)), ((370, 1000), (330, 985)), ((75, 740), (100, 740)), ((490, 720), (520, 750)),
             ((340, 1235), (328, 1230)), ((345, 1600), (335, 1610)), ((90, 1050), (100, 1030)), ((490, 1040), (485, 1030)), ((170, 1480), (230, 1340)), ((100, 1440), (90, 1420)), ((520, 1290), (535, 1290))]
    return pairs


MAKE["tail"] = Tail
MAKE["swap"] = lambda: hero.Pose(u8(G["tail"].draw(900)), G["z08b"], scarf_pose())


class Fluff:
    """Красные ворсинки: вылетают из молнии облачком и опускаются."""

    def __init__(self, c, n=54, seed=5, speed=1250):
        r = np.random.default_rng(seed)
        q = r.uniform(-math.pi, 0, n)
        v = r.uniform(0.25, 1.0, n) * speed
        self.c, self.vx, self.vy = c, np.cos(q) * v, np.sin(q) * v * 0.9
        self.s, self.a, self.w = r.uniform(5, 15, n), r.uniform(0, 6.28, n), r.uniform(-7, 7, n)
        self.col = [(int(150 + 60 * k), int(18 + 30 * k), int(22 + 26 * k)) for k in r.uniform(0, 1, n)]

    def draw(self, frame, t):
        if t <= 0 or t > 1.7:
            return frame
        k = (1 - math.exp(-5.5 * t)) / 5.5
        lay = Image.new("RGBA", (W, H), (150, 24, 28, 0))
        d = ImageDraw.Draw(lay)
        fade = min((1.7 - t) / 1.0, 1)
        for i in range(len(self.s)):
            x = self.c[0] + self.vx[i] * k + 12 * math.sin(2.5 * t + i)
            y = self.c[1] + self.vy[i] * k + 120 * t * t + 30 * t * (i % 3)
            q, s = self.a[i] + self.w[i] * t, self.s[i]
            a = int(255 * fade)
            if i % 3:                                                       # пушинка
                r = s * 0.42
                d.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=(*self.col[i], int(a * 0.85)))
            else:                                                           # короткий завиток нитки
                d.arc([x - s, y - s, x + s, y + s], math.degrees(q), math.degrees(q) + 170, fill=(*self.col[i], a), width=4)
        if t < 0.35:                                                        # первое облачко
            r = 40 + 420 * t
            g = Image.new("L", (W, H), 0)
            ImageDraw.Draw(g).ellipse([self.c[0] - r, self.c[1] - r * 0.7, self.c[0] + r, self.c[1] + r * 0.5], fill=int(150 * (1 - t / 0.35)))
            puff = g.filter(ImageFilter.GaussianBlur(26))
            im = Image.fromarray(frame)
            im.paste((196, 62, 58), (0, 0), puff)
        else:
            im = Image.fromarray(frame)
        im.paste(lay.convert("RGB"), (0, 0), lay.getchannel("A").filter(ImageFilter.GaussianBlur(0.9)))
        return np.asarray(im)


def scarf_motion(p):
    """Сколько px шарфа уже съедено: рывками на каждый «кусь», остаток — одним глотком."""
    keys, v = [(0.0, 0.0)], 0.0
    for n, e in enumerate(p["eat"]):
        keys += [(max(e - 0.03, keys[-1][0] + 0.02), v + 4)]
        v += (70, 95, 120)[min(n, 2)]
        keys += [(e + 0.20, v)]
    g = p["gone"]
    keys += [(max(g - 0.22, keys[-1][0] + 0.03), v + 10), (g + 0.10, 590.0), (g + 5, 600.0)]
    return pchip(keys)


def scarf(p):
    eaten = scarf_motion(p)
    g = p["gone"]
    fluff = Fluff((752, 1240))
    swap_at, dur = g + 0.10, 0.24
    dust = Dust(30, seed=2, a=0.35)
    body = [(769, 1302), (760, 1000), (745, 745), (850, 985), (680, 1010), (800, 1110), (560, 900), (945, 890), (680, 1415), (820, 1425), (640, 1150), (960, 1150)]
    fix = hero.FRAME + [(290, 740), (290, 900), (400, 850), (340, 1240), (345, 1600), (500, 1290), (1060, 1380), (540, 1400), (600, 1690), (960, 1690), (770, 1690)]

    def f(i):
        t = i / FPS
        v = eaten(t)
        if t < swap_at:
            bite = sum(math.exp(-((t - e - 0.06) / 0.09) ** 2) for e in p["eat"]) + 1.5 * math.exp(-((t - g) / 0.12) ** 2)
            tr = math.sin(2 * math.pi * 9 * t) * (0.6 + 0.8 * min(bite, 1))
            img = u8(G["tail"].draw(v, 9 * math.sin(4.2 * t) - 14 * min(bite, 1), 0.8 * tr))
            d = 15 * bite                                              # каждый «кусь» дёргает подбородок вниз, бегунок — вверх
            mv = [(1.5 * tr, -9 * bite), (tr, d), (1.5 * tr, d * 0.8), (tr, d), (tr, d), (tr, d), (tr, 0.7 * d), (tr, 0.7 * d), (-3 * bite + tr, 5 * bite), (3 * bite + tr, 5 * bite), (0, 0.3 * d), (0, 0.3 * d)]
            at = [(x + a, y + b) for (x, y), (a, b) in zip(body, mv)]
            img = u8(hero.bend(img, at, body, fix))
        else:
            q0, q1 = (t - 0.5 / FPS - swap_at) / dur, (t - swap_at) / dur
            e = lambda q: 1 - (1 - min(max(q, 0), 1)) ** 2.2           # noqa: E731
            img = u8(sum(G["swap"].at(e(q0 + (q1 - q0) * (k + 0.5) / 3), "a" if e(q0 + (q1 - q0) * (k + 0.5) / 3) < 0.5 else "b") for k in range(3)) / 3) if q0 < 1 else G["z08b"].copy()
        img = fluff.draw(img, t - swap_at + 0.03)
        return dust.draw(np.array(img), t)
    return f


# ---------- 9. final ----------
def yarn(frame, t, slurp):
    """Последняя нитка шарфа свисает из-под ворота друга; в конце молния её всасывает."""
    k = 1 - ease((t - slurp) / 0.22) ** 1.3
    if k <= 0.02:
        return frame
    x0, y0 = 752.0, 1204.0
    L = 150 * k
    sw = 16 * math.sin(3.1 * t) + 6 * math.sin(7.3 * t)
    wob = 7 * math.sin(40 * t) * (1 - k)
    p0, p1, p2, p3 = (x0 + 8, y0), (x0 + 44, y0 - 16), (x0 + 50 + sw * 0.4 + wob, y0 + 0.35 * L), (x0 + 42 + sw - wob, y0 + L * 0.92)
    q = np.linspace(0, 1, 26)[:, None]
    c = (1 - q) ** 3 * np.array(p0) + 3 * (1 - q) ** 2 * q * np.array(p1) + 3 * (1 - q) * q * q * np.array(p2) + q ** 3 * np.array(p3)
    im = Image.fromarray(frame)
    s = 2
    bx = (690, 1130)
    lay = Image.new("RGBA", (230 * s, 290 * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    pts = [((x - bx[0]) * s, (y - bx[1]) * s) for x, y in c]
    d.line([(x + 5, y + 7) for x, y in pts], fill=(20, 18, 8, 90), width=9 * s, joint="curve")
    d.line(pts, fill=(122, 16, 20, 255), width=10 * s, joint="curve")
    d.line([(x - 2, y - 2) for x, y in pts], fill=(196, 40, 42, 255), width=6 * s, joint="curve")
    for i in range(1, len(pts) - 1, 2):                                     # витки пряжи
        x, y = pts[i]
        d.line([(x - 6, y - 5), (x + 6, y + 5)], fill=(226, 84, 80, 235), width=3)
    ex, ey = pts[-1]
    for a in (-0.5, -0.15, 0.2, 0.55):                                      # распушённый конец
        d.line([(ex, ey), (ex + 34 * math.sin(a), ey + 34 * math.cos(a))], fill=(178, 30, 34, 255), width=6)
    lay = lay.resize((230, 290), Image.LANCZOS)
    im.paste(lay, bx, lay)
    return np.asarray(im)


def open_motion(p):
    """Кадр расстёгивается: где бегунок (сдвиг мира молнии вниз) и во сколько раз шире расходятся половины."""
    a, b = p["open"], p["sec"] - 1.0 / FPS
    d = b - a
    yo = pchip([(a, -1330.0), (a + 0.25 * d, -900.0), (a + 0.62 * d, 180.0), (a + 0.9 * d, 1900.0), (b, 3000.0), (b + 1, 3100.0)])
    return yo


def unzip_screen(pic_, behind, yo):
    """Половины картинки расходятся по кривым молнии, по краям — зубчики, между ними — следующий кадр."""
    rows = np.arange(H, dtype=np.float32)
    x, th, s = Z.PATH.by_y(rows - yo)
    d = (Z.BASE - x).astype(np.float32)                                     # на сколько разошлась каждая половина
    d = d * (1 + np.clip((d - 200) / 900, 0, 1.2))
    edge = 540 - d
    out = behind.astype(np.float32).copy()
    if d.max() < 0.5:
        return pic_
    sx = hero.GX + np.where(hero.GX < 540, d[:, None], -d[:, None])
    moved = hero.sample(pic_, sx, hero.GY)
    dist = np.where(hero.GX < 540, edge[:, None] - hero.GX, hero.GX - (W - edge)[:, None])      # + на ткани, − в проёме
    a = np.where(d[:, None] < 0.5, 1.0, np.clip(dist + 0.5, 0, 1))[..., None].astype(np.float32)
    sh = np.clip(1 + dist / 46, 0, 1) * (d[:, None] > 3)
    out *= (1 - 0.5 * sh * (dist < 0))[..., None]                            # тень половин на следующем кадре
    hem = 1 - 0.3 * np.clip(1 - np.abs(dist - 5) / 7, 0, 1) * np.clip(d[:, None] / 30, 0, 1)
    out += (moved * hem[..., None] - out) * a
    im = Image.fromarray(u8(out))
    sc = G["scene"]
    to = lambda a_, b_: (a_, b_)                                            # noqa: E731
    for k in range(-20, 1):                                                 # зубчики по краям проёма
        y = np.interp(k * Z.P, Z.PATH.s, Z.PATH.y) + yo
        if not -90 < y < H + 90 or k * Z.P > -250:
            continue
        for side in (0, 1):
            sy = y if side == 0 else np.interp((k + 0.5) * Z.P, Z.PATH.s, Z.PATH.y) + yo
            if not -90 < sy < H + 90:
                continue
            i = min(max(int(sy), 0), H - 1)
            sc._tooth(im, sc.sprite[1.0][(side, 0)], 1.0, side, float(edge[i]) - 16, float(sy), float(th[i]), to, 1.0)
    up = lambda a_, b_: (a_, b_ + yo)                                       # noqa: E731
    sc._stamp(im, sc.out_shadow, up, 1.0)
    sc._stamp(im, sc.cover, up, 1.0)
    return np.asarray(im)


def final(p):
    fluff = Fluff((752, 1240))
    yo = open_motion(p)
    dust = Dust(30, seed=2, a=0.35)
    prev = P["scarf"]
    since = prev["sec"] - (prev["gone"] + 0.07)                             # ворсинки ещё летят с прошлого клипа
    body = [(310, 715), (272, 845), (390, 845), (330, 935), (330, 985), (328, 1230), (285, 1310), (725, 1000), (760, 740), (745, 1135), (870, 1040), (580, 890), (965, 930), (705, 1412), (802, 1415), (750, 1215)]
    fix = hero.FRAME + [(335, 1610), (90, 1420), (535, 1300), (560, 1710), (975, 1710), (1025, 1380)]

    def f(i):
        t = i / FPS
        n = fr(p["sec"])
        if i >= n - 1:
            return G["z01"].copy()                                          # последний кадр — ровно первый кадр ролика
        # друг дрожит и тянется к герою, герой чуть подёргивает свой бегунок
        tr = math.sin(2 * math.pi * 7 * t)
        tugs = math.exp(-((t - 0.95) / 0.10) ** 2) + math.exp(-((t - 1.25) / 0.10) ** 2)
        gulp = math.exp(-((t - p["slurp"] - 0.16) / 0.08) ** 2)
        lean = -5 * ease(t / 1.2)
        mv = [(0, 1.5 * math.sin(1.7 * t))] * 5 + [(0, -9 * tugs), (0, -10 * tugs), (lean + 0.9 * tr, 10 * gulp), (lean + tr, 8 * gulp), (lean * 0.6, 7 * gulp), (lean + tr, 9 * gulp), (lean + tr, 6 * gulp), (lean + tr, 6 * gulp),
                                                     (0.9 * tr, 0), (-0.9 * tr, 0), (0, -12 * gulp)]
        img = u8(hero.bend(G["z08b"], [(x + a, y + b) for (x, y), (a, b) in zip(body, mv)], body, fix))
        img = yarn(img, t, p["slurp"])
        img = fluff.draw(img, t + since)
        img = dust.draw(np.array(img), t + prev["sec"])
        if t >= p["open"]:
            sub = 3
            acc = 0
            for j in range(sub):
                acc = acc + unzip_screen(img, G["z01"], yo(t - j / sub * 0.16 / FPS)).astype(np.float32)
            img = u8(acc / sub)
        return img
    return f


CLIPS = {"hook": hook, "zip": zip_, "pair": pair, "jam": jam, "slider": slider, "tug": tug, "unzip": unzip, "scarf": scarf, "final": final}


def main(argv):
    if not argv:
        sys.exit(__doc__)
    out, names, suffix, sheet = Path(argv[0]), [], "", 0
    it = iter(argv[1:])
    for a in it:
        if a == "--times":
            for k, v in json.loads(Path(next(it)).read_text(encoding="utf-8")).items():
                P[k].update(v)
        elif a.startswith("--suffix="):
            suffix = a.split("=", 1)[1]
        elif a.startswith("sheet:"):
            sheet = int(a[6:])
        elif "=" in a and "." in a.split("=")[0]:
            k, v = a.split("=", 1)
            c, e = k.split(".")
            P[c][e] = json.loads(v)
        else:
            names.append(a)
    if "check" in names:
        print(json.dumps(Z.check(48), ensure_ascii=False))
        return
    if "sounds" in names:
        import noises
        print(", ".join(noises.make(sys.modules[__name__], out, suffix)))
        return
    names = names or ORDER
    out.mkdir(parents=True, exist_ok=True)
    for name in names:
        t0 = time.time()
        f, n = CLIPS[name](P[name]), fr(P[name]["sec"])
        if sheet:
            idx = sorted(set(list(range(0, n, sheet)) + [n - 1]))
            cols, tw, th = 8, 270, 480
            s = Image.new("RGB", (cols * tw, math.ceil(len(idx) / cols) * th))
            for j, i in enumerate(idx):
                im = Image.fromarray(f(i)).resize((tw, th), Image.LANCZOS)
                d = ImageDraw.Draw(im)
                d.text((6, th - 24), f"{i} {i / FPS:.2f}", fill=(255, 255, 0), stroke_width=2, stroke_fill=(0, 0, 0), font=core.font(18))
                s.paste(im, ((j % cols) * tw, (j // cols) * th))
            s.save(out / f"{name}.jpg", quality=88)
        else:
            extra = 0 if name == "final" else SPARE
            core.write_clip(out / f"{name}{suffix}.mp4", (f(i) for i in range(n + extra)), preset="fast", crf=13)
        print(f"{name}: {n} кадров, {time.time() - t0:.0f} с", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
