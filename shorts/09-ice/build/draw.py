#!/usr/bin/env python3
"""Всё, что в выпуске «Почему лёд трещит в стакане?» рисуется кодом. Локально и бесплатно: numpy, Pillow, ffmpeg.

    python3 -I shorts/09-ice/build/draw.py <папка картинок> <папка для клипов> [что рисовать…]

    …/times.py ru-q                                 # 1) времена событий из настроек → build/times-ru-q.json и segments
    …/draw.py frames overlays --times build/times-ru-q.json            # 2) все восемь клипов (≈ 2,5 мин, по два разом)
    …/draw.py frames overlays --times build/times-en-q.json --suffix=-en     # клипы другого языка: свои времена и числа
    …/draw.py frames overlays --times … drop crack  # только названные
    …/draw.py frames overlays drop.sec=2.6 drop.hit=1.2    # свои времена на один запуск (секунды от начала клипа)
    …/draw.py frames overlays geo.cube_w=700 cold   # своя геометрия на один запуск (насовсем — править GEO ниже)
    …/draw.py frames overlays sounds                # звуки ice-*.wav → audio/sfx/
    …/draw.py frames overlays guides                # картинки с разметкой GEO → <папка клипов>/guides/ (подгонка под новые кадры)
    …/draw.py frames overlays sheet                 # контактный лист готовых клипов → <папка клипов>/sheet.jpg

Картинки — i01-hold … i07-final (png/jpg) по shorts/09-ice/frames.md. Клипы 1080×1920, 24 к/с, H.264, без звука и
без букв (в кадре только числа: «−18°» и «+20°»; для EN — свои, cold.text и thermal.text):

  hook     i05         вопрос: герой слушает стакан, от кубика кольца звука (голова ниже заголовка)
  drop     i01 → i02   замедленное падение кубика, всплеск, ударное кольцо на слове «крак»
  listen   i05         крупно: кубик стенки не касается, трещит сам
  cold     i03         отъезд от кубика, индикатор «−18°» в середине
  thermal  i03         тепловизор бегущей полосой: корка греется, стрелки расширения и «держит», «+20°»
  crack    i03 → i04   нарисованные трещины i04 растут рывками из середины, стоп-кадр с кольцом
  tea      i06         пар над кружкой, капли с кубика, камера переходит с друга на героя
  final    i06 → i07   кубик падает в чай, всплеск и встряска; клуб пара открывает первый кадр ролика (петля)

Клипы cold→thermal→crack и tea→final стыкуются кадр в кадр (камера, пузырьки, пар), если каждый следующий начинается
там, где кончился предыдущий по своему "sec" — это и делает times.py. После правки времён перерисовать клипы, потом story.py.
У каждого клипа в конце запас SPARE кадров. Полоса подписей (сверху 215–520 px) свободна от лиц.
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
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # папка shorts/ (с -I её нет в путях)
from fx import core, freeze, hud, particles, reveal, sound  # noqa: E402

W, H, FPS = core.W, core.H, core.FPS
SPARE = 12                           # запас кадров в конце каждого клипа
CAPTIONS = 540                       # ниже этой линии (px экрана) должна оставаться голова героя: выше — подписи

# ---------- геометрия картинок: ВЫСТАВИТЬ ПОД НАСТОЯЩИЕ КАДРЫ ----------
# Всё в пикселях картинки 1080×1920. Проверка глазами: draw.py <картинки> <клипы> guides.
GEO = {
    # макро i03 / i04: кубик в лимонаде (виден с трёх сторон, поэтому контур — многоугольник)
    "cube": (525, 1045),             # середина «звезды» трещин на i04: отсюда растут трещины, здесь стоит «−18°»
    "cube_poly": [(412, 758), (850, 792), (882, 828), (886, 1262), (862, 1300), (690, 1408), (214, 1352), (183, 1320),
                  (178, 868), (198, 846)],      # контур кубика по часовой стрелке
    "cube_w": 648, "cube_h": 648, "cube_round": 0.2, "cube_tilt": 0.0,   # запасной вариант: кубик квадратом (если cube_poly = None)
    "macro_surface": 650,            # зеркало лимонада на макро: выше пузырьки не поднимаются
    # кухня i01 / i02 / i05: герой, стакан
    "hold": (497, 1161, 100, 112),    # кубик в пальцах на i01: центр, ширина, высота (он вырезается и падает)
    "hold_zone": (330, 1010, 625, 1258),    # рука с кубиком: эта часть кадра первой меняется на i02 (пальцы разжались)
    "surface": (517, 1335, 186),     # зеркало лимонада на i01/i02: середина, высота, ширина
    "liquid": (426, 1345, 612, 1700),    # лимонад в стакане на i01/i02: лево, верх, право, низ (там поднимаются пузырьки)
    "liquid5": (426, 1385, 606, 1712),   # он же на i05 (стакан стоит чуть ниже)
    "sunk": (512, 1338),             # куда кубик входит в лимонад на i02 (середина всплеска): отсюда вспышка и кольца
    "sunk5": (515, 1366, 92),        # кубик в стакане на i05: центр и размер
    "sunk5_poly": [(471, 1361), (512, 1347), (562, 1359), (560, 1388), (472, 1389)],    # его видимая часть: трещинки рисуются только на ней
    "boy_top": 690,                  # линия волос героя на i01/i02 — камера не поднимет лицо в полосу подписей
    "listen_at": (556, 1272, 1.76),  # куда и как крупно смотрит камера на i05 (кубик, стенка стакана, глаза героя)
    # чай i06 / i07
    "mug": (382, 1220, 140),         # зеркало чая в кружке: середина, высота, ширина (отсюда пар и всплеск)
    "tea_cube": (399, 1001, 62),     # кубик над кружкой на i06
    "tea_drip": (400, 1060),         # нарисованная капля под ним: отсюда срываются капли в чай
    "tea_calm": (286, 1085, 482, 1236),    # место всплеска на i07: до удара здесь стоит спокойный чай с i06
    "tea_top": 770,                  # линия волос героев на i06/i07
    "tea_at": (500, 1020),           # середина кадра для камеры на i06/i07
}

# ---------- времена: секунды от начала своего клипа (по умолчанию — раскладка plan.md) ----------
P = {
    "hook": {"sec": 2.2, "cracks": [0.3, 0.95, 1.97]},                     # вопрос: кольца на «лёд», «трещит» и в паузе после вопроса
    "drop": {"sec": 2.1, "release": 0.12, "hit": 0.86, "crack": 1.42},     # «бросаю» · «лимонад» · «крак!»
    "listen": {"sec": 3.1, "cracks": [1.3, 2.75]},                         # паузы после «о стекло» и «сам»
    "cold": {"sec": 2.5, "label": 1.1, "text": "−18"},                     # label — «минус восемнадцать»; text — для EN «0»
    "thermal": {"sec": 6.0, "wipe": 0.0, "hot": 0.6, "push": 2.9, "core": 4.0, "hold": 5.1, "text": "+20", "cam_t": [], "cam": []},   # cam — свой проезд (EN); полоса · «тёплый» · «расширяется» · «середина» · «не пускает»
    "crack": {"sec": 3.0, "back": 0.1, "jerks": [0.95, 1.25, 1.5, 1.85], "freeze": 2.05},   # back < 0 — без возврата из тепловизора
    "tea": {"sec": 3.0, "drip": [0.5, 1.7], "pan": 1.5},                    # pan — камера переходит с друга на героя («будет громче»)
    "final": {"sec": 2.9, "release": 0.1, "hit": 0.35, "loop": 0.5},        # кубик отпущен · удар; loop — длина наплыва к первому кадру, 0 — без петли
}
ORDER = ["hook", "drop", "listen", "cold", "thermal", "crack", "tea", "final"]

ICE = (190, 232, 255)                # холодный голубой: «−18°», стрелки «держит»
HOT = (255, 217, 59)                 # жёлтый подписей: «+20°»
LEMON_DROP, TEA_DROP = (252, 238, 160), (186, 116, 54)


def fr(sec):
    return int(round(sec * FPS))


def ease(x):
    return float(core.ease(x))


def ease_out(x):
    return float(core.ease_out(x))


# ---------- картинки ----------
def picture(folder, name):
    """Картинка выпуска по имени без расширения."""
    for ext in ("png", "jpg", "jpeg", "webp"):
        path = Path(folder) / f"{name}.{ext}"
        if path.exists():
            return core.load(path)
    sys.exit(f"нет картинки {name}.png в {folder}")


def mix(a, b, t):
    """Наплыв двух кадров; t — число или маска H×W×1."""
    if np.isscalar(t):
        if t <= 0:
            return a.copy()
        if t >= 1:
            return b.copy()
    out = a.astype(np.float32)
    out += (b.astype(np.float32) - out) * t
    return (out + 0.5).astype(np.uint8)


# ---------- мелкие кисти (рисуют в готовый кадр на месте) ----------
def dot(buf, x, y, r, soft, a, tx=0.0, ty=0.0):
    """Мягкая точка радиуса r в буфер прозрачности; (tx, ty) — хвост (капля в полёте). Перекрытия — по максимуму."""
    pad = r + soft + 1.0
    x0, x1 = int(math.floor(min(x, x + tx) - pad)), int(math.ceil(max(x, x + tx) + pad)) + 1
    y0, y1 = int(math.floor(min(y, y + ty) - pad)), int(math.ceil(max(y, y + ty) + pad)) + 1
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, buf.shape[1]), min(y1, buf.shape[0])
    if x0 >= x1 or y0 >= y1:
        return
    dx = np.arange(x0, x1, dtype=np.float32) - x
    dy = (np.arange(y0, y1, dtype=np.float32) - y)[:, None]
    if tx == 0.0 and ty == 0.0:
        s = np.clip((r - np.hypot(dx, dy)) / soft + 0.5, 0, 1) * a
    else:
        h = np.clip((dx * tx + dy * ty) / (tx * tx + ty * ty), 0, 1)
        s = np.clip((r * (1 - 0.55 * h) - np.hypot(dx - h * tx, dy - h * ty)) / soft + 0.5, 0, 1) * (a * (1 - 0.6 * h))
    view = buf[y0:y1, x0:x1]
    np.maximum(view, s, out=view)


def circle(buf, x, y, r, w, a):
    """Тонкое колечко (ободок пузырька)."""
    pad = r + w + 1.0
    x0, y0 = max(int(x - pad), 0), max(int(y - pad), 0)
    x1, y1 = min(int(x + pad) + 2, buf.shape[1]), min(int(y + pad) + 2, buf.shape[0])
    if x0 >= x1 or y0 >= y1:
        return
    d = np.hypot(np.arange(x0, x1, dtype=np.float32) - x, (np.arange(y0, y1, dtype=np.float32) - y)[:, None])
    view = buf[y0:y1, x0:x1]
    np.maximum(view, np.clip(1 - np.abs(d - r) / w, 0, 1) * a, out=view)


def paint(frame, a, color, box=None, add=False):
    """Красит кадр цветом по прозрачности a (float32 0…1); box — (x0, y0) угла a в кадре. add — прибавить свет."""
    x0, y0 = box or (0, 0)
    h, w = a.shape
    part = frame[y0:y0 + h, x0:x0 + w].astype(np.float32)
    col = np.asarray(color, dtype=np.float32)
    if add:
        part += col * a[..., None]
    else:
        part += (col - part) * a[..., None]
    frame[y0:y0 + h, x0:x0 + w] = np.clip(part + 0.5, 0, 255).astype(np.uint8)
    return frame


def glow(frame, c, radius, strength, color=(255, 255, 255)):
    """Вспышка: мягкое светлое пятно вокруг точки c."""
    if strength <= 0:
        return frame
    r = int(radius * 2.4)
    x0, y0, x1, y1 = max(int(c[0]) - r, 0), max(int(c[1]) - r, 0), min(int(c[0]) + r, W), min(int(c[1]) + r, H)
    if x0 >= x1 or y0 >= y1:
        return frame
    gx = np.exp(-((np.arange(x0, x1, dtype=np.float32) - c[0]) ** 2) / (2 * radius * radius))
    gy = np.exp(-((np.arange(y0, y1, dtype=np.float32) - c[1]) ** 2) / (2 * radius * radius))[:, None]
    return paint(frame, np.minimum(gy * gx * strength, 1.0), color, (x0, y0))


def rings(frame, c, items, color=(255, 255, 255), dark=0.32):
    """Кольца вокруг точки c: items — [(радиус, толщина, плотность), …]. Под светлой линией — тёмная кайма:
    кольцо читается и на светлой стене, и на тёмном столе."""
    items = [(r, w, a) for r, w, a in items if a > 0.01 and r > 1]
    if not items:
        return frame
    reach = int(max(r + w for r, w, _ in items)) + 8
    x0, y0, x1, y1 = max(int(c[0]) - reach, 0), max(int(c[1]) - reach, 0), min(int(c[0]) + reach, W), min(int(c[1]) + reach, H)
    if x0 >= x1 or y0 >= y1:
        return frame
    s = 2
    lite, shade = Image.new("L", ((x1 - x0) * s, (y1 - y0) * s), 0), Image.new("L", ((x1 - x0) * s, (y1 - y0) * s), 0)
    dl, ds = ImageDraw.Draw(lite), ImageDraw.Draw(shade)
    cx, cy = (c[0] - x0) * s, (c[1] - y0) * s
    for r, w, a in items:
        ds.ellipse([cx - r * s, cy - r * s, cx + r * s, cy + r * s], outline=round(255 * a * dark), width=max(1, round((w + 5) * s)))
        dl.ellipse([cx - r * s, cy - r * s, cx + r * s, cy + r * s], outline=round(255 * a), width=max(1, round(w * s)))
    size = (x1 - x0, y1 - y0)
    paint(frame, np.asarray(shade.resize(size, Image.LANCZOS).filter(ImageFilter.GaussianBlur(2.5)), dtype=np.float32) / 255, core.INK, (x0, y0))
    paint(frame, np.asarray(lite.resize(size, Image.LANCZOS), dtype=np.float32) / 255, color, (x0, y0))
    return frame


def sparkle(frame, c, age, size=60, life=10):
    """Блик-звёздочка на льду: вспыхивает и гаснет."""
    if not 0 <= age < life:
        return frame
    q = math.sin(math.pi * (age + 0.5) / life)
    r = int(size * 1.2)
    x0, y0 = int(c[0]) - r, int(c[1]) - r
    if x0 < 0 or y0 < 0 or x0 + 2 * r > W or y0 + 2 * r > H:
        return frame
    dx = np.arange(-r, r, dtype=np.float32)[None, :]
    dy = np.arange(-r, r, dtype=np.float32)[:, None]
    arm = size * q
    star = np.exp(-np.abs(dx) / (arm * 0.35 + 1)) * np.exp(-(dy * dy) / 5.0) + np.exp(-np.abs(dy) / (arm * 0.35 + 1)) * np.exp(-(dx * dx) / 5.0)
    star += 1.2 * np.exp(-(dx * dx + dy * dy) / (2 * (4 + 5 * q) ** 2))
    return paint(frame, np.clip(star * q, 0, 1), (255, 255, 255), (x0, y0))


def shake(f, at, amp, dur=8, seed=1):
    """Ударная встряска камеры: дрожь с затуханием, (dx, dy) на кадр f."""
    age = f - at
    if age < 0 or age >= dur:
        return 0.0, 0.0
    q = (1 - age / dur) ** 2
    rng = np.random.default_rng(seed * 1000 + age)
    return float(amp * q * rng.uniform(-1, 1)), float(amp * q * rng.uniform(-1, 1))


def shoot(frames, cam):
    """Камера: cam(кадр) → (cx, cy, zoom) в пикселях картинки; окно за край картинки не выходит."""
    for i, frame in enumerate(frames):
        cx, cy, z = cam(i)
        yield core.shot(frame, cx, cy, z)


def keep_head(cx, cy, z, top):
    """Камера не поднимает верх головы героя (top, px картинки) в полосу подписей."""
    return cx, min(cy, top + (H / 2 - CAPTIONS) / z), z


# ---------- пузырьки ----------
class Bubbles:
    """Пузырьки газа: поднимаются по «дорожкам», покачиваются, у верха гаснут. Положение — функция времени:
    соседние клипы продолжают друг друга без скачка.

    lanes — [(x0, x1, низ, верх, вес), …]; size — радиус (от, до); speed — px/с; vis — маска 0…1 (где их видно)."""

    def __init__(self, lanes, count, seed, size=(2.0, 5.0), speed=(70, 150), vis=None, opacity=0.85):
        rng = np.random.default_rng(seed)
        wts = np.array([ln[4] for ln in lanes], dtype=np.float64)
        self.items = []
        for _ in range(count):
            x0, x1, bottom, top, _ = lanes[int(rng.choice(len(lanes), p=wts / wts.sum()))]
            r = rng.uniform(*size) * rng.uniform(0.6, 1.0)
            self.items.append((rng.uniform(x0, x1), bottom, bottom - top, rng.uniform(*speed) * (0.7 + 0.3 * r / size[1]),
                               rng.uniform(0, bottom - top), r, rng.uniform(2, 7), rng.uniform(0.7, 1.5), rng.uniform(0, 6.28),
                               rng.uniform(0.55, 1.0) * opacity))
        xs = [v for ln in lanes for v in ln[:2]]
        ys = [v for ln in lanes for v in ln[2:4]]
        self.box = (max(int(min(xs)) - 24, 0), max(int(min(ys)) - 24, 0), min(int(max(xs)) + 24, W), min(int(max(ys)) + 24, H))
        self.vis = None if vis is None else vis[self.box[1]:self.box[3], self.box[0]:self.box[2]]

    def draw(self, frame, t):
        x0, y0, x1, y1 = self.box
        buf = np.zeros((y1 - y0, x1 - x0), dtype=np.float32)
        for x, bottom, span, v, off, r, amp, per, ph, a in self.items:
            q = ((off + v * t) % span) / span
            y = bottom - q * span
            x = x + amp * math.sin(2 * math.pi * t / per + ph)
            a *= min(q / 0.08, (1 - q) / 0.12, 1.0)
            if r < 3.2:
                dot(buf, x - x0, y - y0, r, 1.0, a * 0.9)
            else:
                circle(buf, x - x0, y - y0, r, 1.5, a)
                dot(buf, x - x0, y - y0, r, 1.2, a * 0.22)
                dot(buf, x - x0 - r * 0.38, y - y0 - r * 0.38, r * 0.28, 0.8, a)
        if self.vis is not None:
            buf *= self.vis
        return paint(frame, buf, (255, 253, 236), (x0, y0))


# ---------- капли всплеска ----------
class Splash:
    """Всплеск-корона: капли вылетают с зеркала жидкости и падают под тяжестью. Время — «своё» (tau), его можно
    растягивать: так всплеск замедляется и почти замирает, а потом срывается вниз."""

    def __init__(self, surface, count, seed, speed=1.0, gravity=2300.0, size=1.0, fan=58.0):
        cx, cy, width = surface
        rng = np.random.default_rng(seed)
        self.y, self.g, self.items = cy, gravity, []
        for j in range(count):
            crown = j < count * 0.6                                     # венец по краю воронки; остальные — отлетающие брызги
            u = rng.uniform(-1, 1)
            ang = math.radians(-90 + u * fan * (1.0 if crown else 1.25) + rng.uniform(-8, 8))
            v = (rng.uniform(300, 520) if crown else rng.uniform(520, 980)) * speed
            self.items.append((cx + u * width * (0.42 if crown else 0.3), cy - rng.uniform(0, 6), math.cos(ang) * v, math.sin(ang) * v,
                               (rng.uniform(3.0, 6.4) if crown else rng.uniform(2.0, 4.6)) * size, rng.uniform(0, 0.05)))

    def draw(self, frame, tau, streak, color):
        """tau — секунды «своего» времени с удара; streak — во сколько раз сейчас замедлено время (длина хвоста капли)."""
        if tau <= 0:
            return frame
        body = np.zeros((H, W), dtype=np.float32)
        spec = np.zeros((H, W), dtype=np.float32)
        edge = np.zeros((H, W), dtype=np.float32)
        for x0, y0, vx, vy, r, born in self.items:
            age = tau - born
            if age <= 0:
                continue
            x, y = x0 + vx * age, y0 + vy * age + 0.5 * self.g * age * age
            vy1 = vy + self.g * age
            if (y > self.y + 4 and vy1 > 0 and abs(x - x0) < 140) or y > H or not 0 < x < W:
                continue                                                # упала обратно в стакан или улетела
            a = min(age / 0.012, 1.0)
            k = 0.022 * min(max(streak, 0.12), 1.0)
            dot(body, x, y, r, 1.3, 0.92 * a, -vx * k, -vy1 * k)
            circle(edge, x, y, r, 1.1, a)
            dot(spec, x - r * 0.3, y - r * 0.34, r * 0.3, 0.9, 0.95 * a)
        ys = np.flatnonzero(body.max(axis=1) > 0)
        if len(ys) == 0:
            return frame
        y0, y1 = max(int(ys[0]) - 2, 0), int(ys[-1]) + 3
        paint(frame[y0:y1], body[y0:y1] * 0.62, color)                              # прозрачное тело капли
        paint(frame[y0:y1], edge[y0:y1] * 0.6, tuple(int(c * 0.62) for c in color))  # тонкий тёмный край: видна и на светлом
        paint(frame[y0:y1], spec[y0:y1], (255, 255, 255))
        return frame


def warp(hit, resume=None, floor=0.05, span=14.0):
    """Растянутое время всплеска: после удара (hit, с) оно идёт вполовину скорости и быстро тормозит почти до нуля (floor);
    с момента resume — снова обычное. Возвращает tau(t) и speed(t)."""
    ts = np.arange(0, span, 1 / (FPS * 10))

    def speed(t):
        t = np.asarray(t, dtype=np.float64)
        s = np.where(t < hit, 0.0, floor + 0.55 * np.exp(-np.maximum(t - hit, 0) / 0.2))
        if resume is not None:
            s = np.where(t >= resume, np.minimum(s + (1 - s) * np.clip((t - resume) / 0.12, 0, 1), 1.0), s)
        return s

    acc = np.cumsum(speed(ts)) / (FPS * 10)
    return (lambda t: float(np.interp(t, ts, acc))), (lambda t: float(speed(t)))


# ---------- летящий кубик ----------
def cut_cube(img):
    """Кубик из пальцев героя (i01) — отдельным слоем RGBA с мягким скруглённым краем и полями под поворот."""
    cx, cy, w, h = GEO["hold"]
    img = img.copy()
    (fx0, fx1), seam = (int(cx - w / 2) - 4, int(cx + w * 0.3)), int(cy - h / 2) + 4    # кончик пальца лежит на верхней грани: закрываем его отражением льда
    for k in range(1, 16):
        img[seam - k, fx0:fx1] = img[seam + k, fx0:fx1]
    pad = int(max(w, h) * 0.3)
    x0, y0, x1, y1 = int(cx - w / 2) - pad, int(cy - h / 2) - pad, int(cx + w / 2) + pad, int(cy + h / 2) + pad
    s = 4
    m = Image.new("L", ((x1 - x0) * s, (y1 - y0) * s), 0)
    ImageDraw.Draw(m).rounded_rectangle((pad * s, pad * s, (x1 - x0 - pad) * s, (y1 - y0 - pad) * s), radius=min(w, h) * 0.2 * s, fill=255)
    m = m.resize((x1 - x0, y1 - y0), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.6))
    return Image.fromarray(np.dstack([img[y0:y1, x0:x1], np.asarray(m)]), "RGBA")


def put_cube(frame, sprite, cx, cy, angle, alpha=1.0):
    """Кладёт кубик центром в (cx, cy) с поворотом; alpha — общая прозрачность."""
    if alpha <= 0:
        return frame
    im = sprite.rotate(angle, resample=Image.BICUBIC, expand=True)
    arr = np.asarray(im, dtype=np.float32)
    x0, y0 = int(round(cx - im.width / 2)), int(round(cy - im.height / 2))
    ax0, ay0, ax1, ay1 = max(x0, 0), max(y0, 0), min(x0 + im.width, W), min(y0 + im.height, H)
    if ax0 >= ax1 or ay0 >= ay1:
        return frame
    part = arr[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0]
    dst = frame[ay0:ay1, ax0:ax1].astype(np.float32)
    dst += (part[..., :3] - dst) * (part[..., 3:4] / 255 * alpha)
    frame[ay0:ay1, ax0:ax1] = np.clip(dst + 0.5, 0, 255).astype(np.uint8)
    return frame


def ticks(frame, c, size, age, seed, life=10, stay=0.0, mask=None):
    """Короткие ломаные трещинки на маленьком кубике в стакане: вспыхивают на треск и гаснут (stay > 0 — остаются бледным следом)."""
    if age < 0 or (age >= life and stay <= 0):
        return frame
    rng = np.random.default_rng(seed)
    r = int(size * 0.7) + 6
    x0, y0 = int(c[0]) - r, int(c[1]) - r
    if x0 < 0 or y0 < 0 or x0 + 2 * r > W or y0 + 2 * r > H:
        return frame
    s = 3
    im = Image.new("L", (2 * r * s, 2 * r * s), 0)
    d = ImageDraw.Draw(im)
    for j in range(5):
        ang = 2 * math.pi * j / 5 + rng.uniform(-0.4, 0.4)
        x, y = r * s + rng.uniform(-4, 4) * s, r * s + rng.uniform(-4, 4) * s
        pts = [(x, y)]
        for _ in range(3):
            ang += rng.uniform(-0.7, 0.7)
            step = size * rng.uniform(0.12, 0.2) * s
            x, y = x + math.cos(ang) * step, y + math.sin(ang) * step
            pts.append((x, y))
        d.line(pts, fill=255, width=round(2.6 * s), joint="curve")
    a = np.asarray(im.resize((2 * r, 2 * r), Image.LANCZOS), dtype=np.float32) / 255
    halo = np.asarray(im.resize((2 * r, 2 * r), Image.LANCZOS).filter(ImageFilter.GaussianBlur(5)), dtype=np.float32) / 255
    q = max(1 - age / life, 0.0) ** 0.8
    if mask is not None:
        part = mask[y0:y0 + 2 * r, x0:x0 + 2 * r]
        a, halo = a * part, halo * part
    return paint(frame, np.clip(a * max(q, stay) + halo * 1.1 * q, 0, 1), (255, 255, 255), (x0, y0))


def shock(frame, c, age, power=1.0, count=2, reach=520, life=12, width=7.0):
    """Ударная вспышка и расходящиеся кольца от точки c (age — кадров с удара)."""
    if age < 0:
        return frame
    if age < 4:
        glow(frame, c, 120 * power * (1 + 0.35 * age), (0.62, 0.42, 0.2, 0.08)[age] * min(power, 1.0))
    items = []
    for j in range(count):
        a = age - 2 * j
        if 1 <= a < life:                                                    # в первый кадр — только вспышка: точка-кружок выглядела бы кнопкой
            q = a / life
            items.append((34 + reach * (1 - 0.2 * j) * ease_out(q), max(width * (1 - 0.65 * q), 1.5), (1 - q) ** 1.4 * 0.92))
    return rings(frame, c, items)


# ---------- кубик крупно: форма, глубина под поверхностью ----------
class Cube:
    """Контур кубика на макро-кадре и «глубина» каждой точки: сколько пикселей от неё до ближайшей грани
    (внутри — плюс, снаружи — минус). На этом стоят тепловая картинка, трещины, стрелки и пузырьки вдоль граней."""

    def __init__(self):
        self.c = GEO["cube"]
        xs, ys = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
        if GEO["cube_poly"]:
            pts = [tuple(p) for p in GEO["cube_poly"]]
            im = Image.new("L", (W, H), 0)
            ImageDraw.Draw(im).polygon(pts, fill=255)
            dist = np.full((H, W), 1e9, dtype=np.float32)
            for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
                ex, ey = bx - ax, by - ay
                u = np.clip(((xs - ax) * ex + (ys - ay) * ey) / max(ex * ex + ey * ey, 1e-6), 0, 1)
                np.minimum(dist, np.hypot(xs - ax - u * ex, ys - ay - u * ey), out=dist)
            self.depth = np.where(np.asarray(im) > 127, dist, -dist)
        else:
            hw, hh = GEO["cube_w"] / 2, GEO["cube_h"] / 2
            rad = GEO["cube_round"] * min(hw, hh)
            co, si = math.cos(math.radians(GEO["cube_tilt"])), math.sin(math.radians(GEO["cube_tilt"]))
            px, py = (xs - self.c[0]) * co + (ys - self.c[1]) * si, -(xs - self.c[0]) * si + (ys - self.c[1]) * co
            qx, qy = np.abs(px) - (hw - rad), np.abs(py) - (hh - rad)
            self.depth = -(np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rad)
        self.depth = self.depth.astype(np.float32)
        self.core = float(self.depth.max())                              # глубина самой середины
        ys_in, xs_in = np.nonzero(self.depth > 0)
        self.box = (int(xs_in.min()), int(ys_in.min()), int(xs_in.max()) + 1, int(ys_in.max()) + 1)
        self.inside = np.clip(self.depth / 3 + 0.5, 0, 1)                # маска кубика с мягким краем

    def at(self, x, y):
        xi, yi = int(round(x)), int(round(y))
        return float(self.depth[yi, xi]) if 0 <= xi < W and 0 <= yi < H else -1e9

    def edge(self, ang):
        """Расстояние от центра до грани по направлению ang (радианы)."""
        r = 0.0
        while self.at(self.c[0] + math.cos(ang) * r, self.c[1] + math.sin(ang) * r) > 0 and r < 2000:
            r += 2.0
        return r

    def lanes(self):
        """Дорожки пузырьков: плотно вдоль боковых граней, редко — по остальному лимонаду."""
        x0, y0, x1, y1 = self.box
        top = GEO["macro_surface"] + 14
        return [(x0 - 46, x0 - 4, y1 + 260, top, 3.0), (x1 + 4, x1 + 46, y1 + 260, top, 3.0),
                (x0 + 60, x1 - 60, y0 + 40, top, 1.2), (30, x0 - 60, H + 20, top, 1.5), (x1 + 60, W - 30, H + 20, top, 1.5)]


def macro_bubbles(cube):
    return Bubbles(cube.lanes(), 64, seed=21, size=(3.0, 10.0), speed=(110, 230), vis=1 - cube.inside)


# ---------- тепловизор ----------
STOPS = [(0.00, (14, 26, 138)), (0.20, (26, 92, 236)), (0.40, (54, 196, 246)), (0.52, (150, 236, 186)),
         (0.64, (252, 228, 92)), (0.80, (255, 140, 40)), (1.00, (224, 38, 30))]      # −18° … +20°
LUT = np.stack([np.interp(np.linspace(0, 1, 1024), [s[0] for s in STOPS], [s[1][c] for s in STOPS]) for c in range(3)], axis=1).astype(np.float32)
ERFC_X = np.linspace(0, 4, 400)
ERFC_Y = np.array([math.erfc(x) for x in ERFC_X])
T_SKIN = 0.80                        # температура самой поверхности льда на шкале 0…1 (между середкой и лимонадом)


class Thermal:
    """Тепловая картинка макро-кадра, построенная из формы кубика: лимонад тёплый (красный), у поверхности льда он
    чуть остывает, внутрь кубика тепло уходит по закону остывания/нагрева стенки (erfc): тонкая оранжевая корка,
    за ней жёлтый и голубой, середина синяя. heat 0…1 — как глубоко тепло уже прошло. Под кубиком — струйка
    остывшего лимонада, она тонет. Светлые рёбра и блики исходной картинки остаются — видно, что это тот же кубик."""

    def __init__(self, img, cube):
        self.cube = cube
        lum = np.asarray(Image.fromarray(img).convert("L"), dtype=np.float32)
        blur = np.asarray(Image.fromarray(img).convert("L").filter(ImageFilter.GaussianBlur(14)), dtype=np.float32)
        self.detail = 1 + np.clip((lum - blur) / 255, -0.18, 0.3)[..., None] * 1.5
        d = cube.depth
        x0, y0, x1, y1 = cube.box
        self.box = (max(x0 - 2, 0), max(y0 - 2, 0), min(x1 + 2, W), min(y1 + 2, H))
        self.d_in = np.clip(d[self.box[1]:self.box[3], self.box[0]:self.box[2]], 0, None)
        self.m_in = cube.inside[self.box[1]:self.box[3], self.box[0]:self.box[2]]
        self.near = np.exp(np.minimum(d, 0) / 34.0)                              # остывший слой лимонада у самого льда
        xs = np.arange(W, dtype=np.float32)[None, :]
        ys = np.arange(H, dtype=np.float32)[:, None]
        below = np.clip((ys - y1 + 40) / 80, 0, 1) * np.exp(-np.clip(ys - y1, 0, None) / 380)
        self.plume = below * np.exp(-((xs - cube.c[0]) / (0.36 * (x1 - x0))) ** 2) * (1 - cube.inside)
        rng = np.random.default_rng(6)
        low = Image.fromarray((rng.random(((H + 1100) // 70 + 2, W // 70 + 2)) * 255).astype(np.uint8))
        self.noise = np.asarray(low.resize((W, H + 1100), Image.BICUBIC), dtype=np.float32) / 255
        vg = np.hypot((xs - W / 2) / (W * 0.95), (ys - H * 0.56) / (H * 0.75))
        self.vignette = (1 - 0.3 * np.clip(vg, 0, 1) ** 2)[..., None]

    def frame(self, heat, t):
        """Кадр тепловизора: heat 0…1 — прогрев корки, t — секунды (дрожание и струйка)."""
        off = int(t * 46) % 1000
        n_down = self.noise[1000 - off:1000 - off + H]                           # узор плывёт вниз — холодное тонет
        temp = 1.0 - (1 - T_SKIN) * self.near - 0.2 * self.plume * (0.45 + 0.9 * n_down) + (n_down - 0.5) * 0.05
        delta = 0.085 * self.cube.core + 0.40 * self.cube.core * math.sqrt(max(heat, 0.0))   # глубина прогрева ~ √времени
        x0, y0, x1, y1 = self.box
        inner = T_SKIN * np.interp(self.d_in / delta, ERFC_X, ERFC_Y).astype(np.float32)
        part = temp[y0:y1, x0:x1]
        part += (inner - part) * self.m_in
        rgb = LUT[(np.clip(temp, 0, 1) * 1023).astype(np.int32)] * self.detail * self.vignette
        return np.clip(rgb + 0.5, 0, 255).astype(np.uint8)


def arrows(frame, items):
    """Стрелки на кадре: items — [(x0, y0, x1, y1, толщина, цвет, плотность), …]. Тёмная кайма и лёгкое свечение."""
    items = [it for it in items if it[6] > 0.01]
    if not items:
        return frame
    pad = 40
    xs = [v for it in items for v in (it[0], it[2])]
    ys = [v for it in items for v in (it[1], it[3])]
    x0, y0, x1, y1 = max(int(min(xs)) - pad, 0), max(int(min(ys)) - pad, 0), min(int(max(xs)) + pad, W), min(int(max(ys)) + pad, H)
    s = 2
    size = ((x1 - x0) * s, (y1 - y0) * s)
    lay = Image.new("RGBA", size, (0, 0, 0, 0))
    edge = Image.new("L", size, 0)
    for ax, ay, bx, by, wd, col, a in items:
        ln = math.hypot(bx - ax, by - ay) or 1.0
        ux, uy = (bx - ax) / ln, (by - ay) / ln
        hl, hw = wd * 2.5, wd * 1.55
        neck = (bx - ux * hl, by - uy * hl)

        def loc(p):
            return ((p[0] - x0) * s, (p[1] - y0) * s)

        shaft = [loc((ax, ay)), loc(neck)]
        head = [loc((bx, by)), loc((neck[0] - uy * hw, neck[1] + ux * hw)), loc((neck[0] + uy * hw, neck[1] - ux * hw))]
        de = ImageDraw.Draw(edge)
        de.line(shaft, fill=round(255 * a), width=round((wd + 9) * s))
        de.ellipse([shaft[0][0] - (wd + 9) * s / 2, shaft[0][1] - (wd + 9) * s / 2, shaft[0][0] + (wd + 9) * s / 2, shaft[0][1] + (wd + 9) * s / 2], fill=round(255 * a))
        big = [loc((bx + ux * 7, by + uy * 7)), loc((neck[0] - ux * 5 - uy * (hw + 7), neck[1] - uy * 5 + ux * (hw + 7))),
               loc((neck[0] - ux * 5 + uy * (hw + 7), neck[1] - uy * 5 - ux * (hw + 7)))]
        de.polygon(big, fill=round(255 * a))
        one = Image.new("RGBA", size, (0, 0, 0, 0))
        do = ImageDraw.Draw(one)
        do.line(shaft, fill=(*col, round(255 * a)), width=round(wd * s))
        do.ellipse([shaft[0][0] - wd * s / 2, shaft[0][1] - wd * s / 2, shaft[0][0] + wd * s / 2, shaft[0][1] + wd * s / 2], fill=(*col, round(255 * a)))
        do.polygon(head, fill=(*col, round(255 * a)))
        lay.alpha_composite(one)
    small = (x1 - x0, y1 - y0)
    paint(frame, np.asarray(edge.resize(small, Image.LANCZOS), dtype=np.float32) / 255 * 0.82, core.INK, (x0, y0))
    top = np.asarray(lay.resize(small, Image.LANCZOS), dtype=np.float32)
    part = frame[y0:y1, x0:x1].astype(np.float32)
    part += (top[..., :3] - part) * (top[..., 3:4] / 255)
    frame[y0:y1, x0:x1] = np.clip(part + 0.5, 0, 255).astype(np.uint8)
    return frame


def heat_arrows(cube, t, show):
    """Тепло лимонада идёт в лёд: короткие оранжевые стрелки бегут снаружи к граням, гаснут у льда и рождаются снова."""
    out = []
    for j in range(12):
        if j in (7, 8):                                                      # слева сверху стоит «+20°»
            continue
        a = (j + 0.5) * math.pi / 6
        q = (t * 1.25 + (j * 5 % 12) / 12) % 1.0
        r1 = cube.edge(a) + 104 - 92 * q                                     # остриё: издали — к самой грани
        al = show * min(q / 0.25, 1.0, (1 - q) / 0.2)
        co, si = math.cos(a), math.sin(a)
        out.append((cube.c[0] + co * (r1 + 58), cube.c[1] + si * (r1 + 58), cube.c[0] + co * r1, cube.c[1] + si * r1, 14.0, (255, 196, 70), al))
    return out


def stress_arrows(cube, t, grow_out, grow_in):
    """Стрелки тепловой схемы на момент t (с): восемь наружу на корке — она расширяется и «толкает»;
    четыре внутрь у середины — холодная середина держит. grow_* 0…1 — появление."""
    cx, cy = cube.c
    tilt = math.radians(GEO["cube_tilt"])
    out = []
    push = math.sin(math.pi * ((t * 1.15) % 1.0)) ** 2                      # корка толкает наружу рывками
    for j in range(8):
        a = tilt + j * math.pi / 4
        g = ease_out((grow_out * 8 - j * 0.45) / 4.4)
        if g <= 0:
            continue
        r0 = cube.edge(a) - 30
        r1 = r0 + (52 + 26 * push) * g + 20
        out.append((cx + math.cos(a) * (r0 + 10 * push), cy + math.sin(a) * (r0 + 10 * push), cx + math.cos(a) * r1, cy + math.sin(a) * r1,
                    17.0, (255, 246, 220), min(g * 1.4, 1.0)))
    hold = math.sin(math.pi * ((t * 1.15 + 0.5) % 1.0)) ** 2               # середина «тянет» в противофазе
    for j in range(4):
        a = tilt + math.pi / 4 + j * math.pi / 2
        g = ease_out((grow_in * 4 - j * 0.4) / 2.8)
        if g <= 0:
            continue
        edge = cube.edge(a)
        r0, r1 = edge * 0.66 - 6 * hold, edge * 0.66 - (70 + 12 * hold) * g - 16
        out.append((cx + math.cos(a) * r0, cy + math.sin(a) * r0, cx + math.cos(a) * r1, cy + math.sin(a) * r1, 15.0, ICE, min(g * 1.4, 1.0)))
    return out


# ---------- трещины ----------
class Cracks:
    """Дерево трещин из середины кубика: главные лучи идут к граням ломаной линией, от них отходят ветки.
    g — как далеко (px пути от середины) трещины уже дошли: рост задаётся одним числом, поэтому рывки — это
    просто скачки g. У главных лучей есть «плоскость скола» — полупрозрачная светлая грань, как во льду."""

    def __init__(self, cube, seed=7):
        self.cube, self.items = cube, []
        rng = np.random.default_rng(seed)
        n = 11
        for j in range(n):
            self._grow(rng, cube.c, 2 * math.pi * j / n + rng.uniform(-0.2, 0.2), 0.0, 8.0, 0, 1e9)
        self.reach = max(it["s0"] + it["len"][-1] for it in self.items)
        x0, y0, x1, y1 = cube.box
        self.box = (max(x0 - 30, 0), max(y0 - 30, 0), min(x1 + 30, W), min(y1 + 30, H))

    def _grow(self, rng, start, ang, s0, width, level, limit):
        pts, total, home = [tuple(start)], 0.0, ang
        while total < limit:
            step = rng.uniform(40, 96) if level == 0 else rng.uniform(22, 54)
            ang = 0.55 * ang + 0.45 * home + rng.normal(0, 0.2)              # ломается, но держит направление
            x, y = pts[-1][0] + math.cos(ang) * step, pts[-1][1] + math.sin(ang) * step
            if self.cube.at(x, y) < 12:                                      # дошла до грани
                while step > 4 and self.cube.at(x, y) < 6:
                    step -= 4
                    x, y = pts[-1][0] + math.cos(ang) * step, pts[-1][1] + math.sin(ang) * step
                if step > 4:
                    pts.append((x, y))
                    total += step
                break
            pts.append((x, y))
            total += step
            if level < 2 and len(pts) > 1 and rng.random() < (0.5 if level == 0 else 0.16):
                side = rng.choice([-1.0, 1.0])
                self._grow(rng, (x, y), ang + side * rng.uniform(0.45, 1.0), s0 + total, width * 0.55, level + 1, rng.uniform(60, 170))
        if len(pts) < 2:
            return
        arr = np.array(pts, dtype=np.float32)
        ln = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(arr, axis=0).T))])
        lean = rng.uniform(0, 2 * math.pi)
        self.items.append({"pts": arr, "len": ln, "s0": s0, "w": width, "level": level,
                           "lean": (math.cos(lean) * rng.uniform(26, 70), math.sin(lean) * rng.uniform(26, 70))})

    def visible(self, it, g):
        """Видимая часть ветки при фронте g: точки ломаной (последняя — на фронте)."""
        reach = g - it["s0"]
        if reach <= 0:
            return None
        ln, pts = it["len"], it["pts"]
        if reach >= ln[-1]:
            return pts, ln
        k = int(np.searchsorted(ln, reach))
        q = (reach - ln[k - 1]) / max(ln[k] - ln[k - 1], 1e-6)
        tip = pts[k - 1] + (pts[k] - pts[k - 1]) * q
        return np.vstack([pts[:k], tip[None]]), np.concatenate([ln[:k], [reach]])

    def draw(self, frame, g, flash=0.0, opacity=1.0):
        if g <= 0 or opacity <= 0:
            return frame
        x0, y0, x1, y1 = self.box
        s = 2
        size = ((x1 - x0) * s, (y1 - y0) * s)
        line, plane = Image.new("L", size, 0), Image.new("L", size, 0)
        dl, dp = ImageDraw.Draw(line), ImageDraw.Draw(plane)
        for it in self.items:
            vis = self.visible(it, g)
            if vis is None:
                continue
            pts, ln = vis
            loc = [((p[0] - x0) * s, (p[1] - y0) * s) for p in pts]
            whole = it["len"][-1]
            for j in range(len(loc) - 1):
                wd = it["w"] * (1 - 0.72 * ln[j] / max(whole, 1.0)) * (0.55 if j == len(loc) - 2 and ln[-1] < whole else 1.0)
                dl.line([loc[j], loc[j + 1]], fill=255, width=max(2, round(wd * s)))
                rr = wd * s / 2
                dl.ellipse([loc[j][0] - rr, loc[j][1] - rr, loc[j][0] + rr, loc[j][1] + rr], fill=255)
            if it["level"] == 0 and len(loc) > 2:                            # плоскость скола: лист, уходящий вглубь льда
                lx, ly = it["lean"]
                far = [(p[0] + lx * s * min(ln[j] / 90, 1.0) * (1 - 0.5 * ln[j] / whole), p[1] + ly * s * min(ln[j] / 90, 1.0) * (1 - 0.5 * ln[j] / whole))
                       for j, p in enumerate(loc)]
                dp.polygon(loc + far[::-1], fill=255)
        small = (x1 - x0, y1 - y0)
        core_a = np.asarray(line.resize(small, Image.LANCZOS), dtype=np.float32) / 255
        halo = np.asarray(line.resize(small, Image.BILINEAR).filter(ImageFilter.GaussianBlur(7)), dtype=np.float32) / 255
        wide = np.asarray(line.resize(small, Image.BILINEAR).filter(ImageFilter.GaussianBlur(22)), dtype=np.float32) / 255
        sheet = np.asarray(plane.resize(small, Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255
        inside = self.cube.inside[y0:y1, x0:x1]
        paint(frame, np.clip(sheet * 0.3 + wide * (0.3 + 1.6 * flash), 0, 0.85) * inside * opacity, (240, 248, 255), (x0, y0))
        paint(frame, np.clip(halo * (1.0 + 1.6 * flash), 0, 0.9) * inside * opacity, (236, 246, 255), (x0, y0))
        paint(frame, np.clip(core_a * 1.25, 0, 1) * inside * opacity, (255, 255, 255), (x0, y0))
        return frame


class Painted:
    """Настоящие трещины с картинки i04 растут из середины: открываются внутри рваного фронта — у каждого луча свой вылет.
    g — как далеко (px от середины) ушёл фронт; рывок = скачок g. Берётся только то, что на i04 светлее, чем на i03,
    поэтому грани кубика при росте не двоятся."""

    def __init__(self, img, img4, cube, seed=5):
        x0, y0, x1, y1 = self.box = cube.box
        a, b = img[y0:y1, x0:x1].astype(np.float32), img4[y0:y1, x0:x1].astype(np.float32)
        lum = (b - a) @ np.array([0.3, 0.59, 0.11], dtype=np.float32)
        self.bright = np.clip((lum - 14) / 60, 0, 1)
        self.gain = (b - a) * np.clip((lum - 5) / 14, 0, 1)[..., None]       # цвет — ровно как на i04
        xs, ys = np.meshgrid(np.arange(x0, x1, dtype=np.float32) - cube.c[0], np.arange(y0, y1, dtype=np.float32) - cube.c[1])
        rng = np.random.default_rng(seed)
        n = 26
        lobes = rng.uniform(0.62, 1.25, n)
        k = (np.arctan2(ys, xs) / (2 * math.pi) % 1.0) * n
        lo = np.floor(k).astype(int) % n
        q = k - np.floor(k)
        self.r = np.hypot(xs, ys) / (lobes[lo] * (1 - q) + lobes[(lo + 1) % n] * q)      # путь до точки по «своему» лучу
        self.inside = np.clip((cube.depth[y0:y1, x0:x1] - 3) / 5, 0, 1)
        self.reach = float(np.percentile(self.r[(self.inside > 0) & (self.bright > 0.3)], 97)) + 30

    def draw(self, frame, g, flash=0.0):
        if g <= 0:
            return frame
        x0, y0, x1, y1 = self.box
        m = np.clip((g - self.r) / 16, 0, 1) * self.inside
        tip = np.exp(-((g - self.r - 14) / 26) ** 2) * self.bright * self.inside           # светящийся край роста
        part = frame[y0:y1, x0:x1].astype(np.float32)
        part += self.gain * m[..., None]
        part += (np.array([255, 253, 246], dtype=np.float32) - part) * np.clip(tip * (0.12 + 0.8 * flash) + 0.45 * flash * m * self.bright, 0, 1)[..., None]
        frame[y0:y1, x0:x1] = np.clip(part + 0.5, 0, 255).astype(np.uint8)
        return frame


# ---------- камеры крупного плана: общие для cold → thermal → crack, чтобы стыки были кадр в кадр ----------
Z_COLD = (1.5, 1.1)                  # cold: вынырнули у самого кубика и плавно отъезжаем
Z_THERMAL = 1.06                     # thermal: медленный отъезд 1.1 → 1.06 (видно, как корка распирает)…
Z_CORE = 1.14                        # …и наезд к середине, когда речь о ней; с него же начинается crack
Z_FREEZE = 1.18                      # crack: рывки и резкий наезд к стоп-кадру


def macro_t0(name):
    """Сколько секунд крупного плана прошло к началу клипа: пузырьки и стрелки продолжаются без скачка."""
    t = 0.0
    for prev in ("cold", "thermal", "crack"):
        if prev == name:
            return t
        t += P[prev]["sec"]


def label_cold(frames, at=-99):
    return hud.counter(frames, values=[(at, P["cold"]["text"])], center=GEO["cube"], size=124, color=ICE, suffix="°")


def label_hot(frames, cube, at=-99):
    x0, y0, _, _ = cube.box
    z = 1.1
    spot = (max(GEO["cube"][0] + (x0 + 40 - GEO["cube"][0]) * z, 190), max(GEO["cube"][1] + (y0 - GEO["cube"][1]) * z - 118, CAPTIONS + 80))
    return hud.counter(frames, values=[(at, P["thermal"]["text"])], center=spot, size=112, color=HOT, suffix="°")


def label_world(frames, text, color, world, size, at, cam):
    """Число, прибитое к точке картинки world (не к экрану): едет вместе с камерой cam. Вид и подскок — как у hud.counter."""
    piece = core.text([(text, color), ("°", hud.WHITE)], size)
    for i, frame in enumerate(frames):
        if i < at:
            yield frame
            continue
        cx, cy, z = cam(i)
        cx, cy = min(max(cx, W / 2 / z), W - W / 2 / z), min(max(cy, H / 2 / z), H - H / 2 / z)
        yield core.place(frame, piece, ((world[0] - cx) * z + W / 2, (world[1] - cy) * z + H / 2), grow=hud.BOUNCE[i - at] if i - at < len(hud.BOUNCE) else 1.0)


# ---------- клипы ----------
def clip_drop(pics):
    """i01 → i02: пальцы разжались, кубик медленно падает, входит в лимонад — корона брызг, время вязнет, «крак»."""
    p = P["drop"]
    a, b = picture(pics, "i01-hold"), picture(pics, "i02-splash")
    n = fr(p["sec"])
    f_rel, f_hit, f_crack = fr(p["release"]), fr(p["hit"]), fr(p["crack"])
    hx, hy, hw, hh = GEO["hold"]
    sx, sy = GEO["sunk"]
    zone = core.soft_mask((H, W), boxes=[GEO["hold_zone"]], blur=14)[..., None]
    cube = cut_cube(a)
    bub = glass_bubbles()
    splash = Splash(GEO["surface"], 44, seed=3)
    tau, speed = warp(p["hit"], resume=p["crack"], floor=SLOW)

    def frames():
        for i in range(n + SPARE):
            t = i / FPS
            e_hand, e_rest = ease((i - f_rel + 1) / 3), ease((i - f_hit + 1) / 3)
            base = a.copy() if e_hand <= 0 else b.copy() if e_rest >= 1 else mix(a, b, zone * e_hand + (1 - zone) * e_rest)
            bub.draw(base, t)
            if f_rel <= i < f_hit + 2:
                q = (i - f_rel) / max(f_hit - f_rel, 1)
                y = hy + (sy - hy) * min(q, 1.1) ** 1.8                                         # замедленное падение с разгоном
                put_cube(base, cube, hx + (sx - hx) * min(q, 1.0) ** 1.5, y, -22 * q,
                         alpha=1 - ease((y - (sy - hh * 0.75)) / (hh * 0.7)))                   # уходит под всплеск
            if i < f_rel + 7:
                sparkle(base, (hx - hw * 0.26, hy - hh * 0.3), i, size=50, life=f_rel + 7)      # блик на кубике в пальцах
            if i >= f_hit:
                splash.draw(base, tau(t), speed(t), LEMON_DROP)
            shock(base, (sx, sy), i - f_crack, power=1.0, count=2, reach=560, life=13)
            yield base

    cam = drop_camera()
    return shoot(frames(), cam), n + SPARE


def glass_bubbles(key="liquid"):
    x0, y0, x1, y1 = GEO[key]
    vis = core.soft_mask((H, W), boxes=[(x0 + 6, y0 + 4, x1 - 6, y1 - 4)], blur=7)
    return Bubbles([(x0 + 12, x1 - 12, y1 - 6, y0 + 2, 1.0)], 34, seed=14, size=(1.6, 4.6), speed=(60, 150), vis=vis)


DROP_END = 1.32                      # увеличение, на котором кончается drop и начинается listen
SLOW = 0.1                           # во сколько раз замедлен всплеск, пока кубик «думает» (до первого «крак»)


def drop_camera():
    """Камера клипа drop: следит за кубиком сверху вниз, на «крак» — короткий толчок. Конечное положение — начало listen."""
    p = P["drop"]
    hx, hy = GEO["hold"][:2]
    sx, sy = GEO["sunk"]
    top = GEO["boy_top"]
    f_hit, f_crack = fr(p["hit"]), fr(p["crack"])
    keys = [(0, *keep_head((hx + W / 2) / 2, hy - 60, 1.08, top)),
            (f_hit + 2, *keep_head(sx, sy - 150, 1.2, top), "in_out"),
            (f_crack - 1, *keep_head(sx, sy - 150, 1.29, top), "linear"),       # пока время вязнет — медленный наезд
            (f_crack + 3, *keep_head(sx, sy - 150, 1.37, top), "out"),
            (f_crack + 12, *keep_head(sx, sy - 150, DROP_END, top), "in_out")]

    def cam(i):
        cx, cy, z = core.camera_at(keys, i)
        dx, dy = shake(i, f_crack, 11, dur=9, seed=2)
        return cx + dx, cy + dy, z

    return cam


def bob(frame, c, rad, dy):
    """Кубик в стакане покачивается: мягкий сдвиг по вертикали на dy px внутри эллипса rad вокруг c."""
    x0, y0, x1, y1 = int(c[0] - rad[0]), int(c[1] - rad[1]), int(c[0] + rad[0]), int(c[1] + rad[1])
    xs, ys = np.meshgrid(np.arange(x0, x1, dtype=np.float32), np.arange(y0, y1, dtype=np.float32))
    d = np.hypot((xs - c[0]) / rad[0], (ys - c[1]) / rad[1])
    sy = ys - dy * (1 - np.clip((d - 0.55) / 0.45, 0, 1) ** 2 * (3 - 2 * np.clip((d - 0.55) / 0.45, 0, 1)))
    lo = np.clip(np.floor(sy).astype(np.int32), 0, H - 2)
    q = (sy - lo)[..., None]
    xi = xs.astype(np.int32)
    src = frame[lo, xi].astype(np.float32) * (1 - q) + frame[lo + 1, xi].astype(np.float32) * q
    frame[y0:y1, x0:x1] = (src + 0.5).astype(np.uint8)
    return frame


def listening(img, cracks, total, t0, reach=330, stay=0.0, seed=30):
    """Общая сцена i05: герой слушает стакан — кубик покачивается, пузырьки, на каждый треск вспышка и кольца звука."""
    bub, s5 = glass_bubbles("liquid5"), GEO["sunk5"]
    on_ice = Image.new("L", (W, H), 0)
    ImageDraw.Draw(on_ice).polygon(GEO["sunk5_poly"], fill=255)
    on_ice = np.asarray(on_ice.filter(ImageFilter.GaussianBlur(1.5)), dtype=np.float32) / 255
    for i in range(total):
        t = t0 + i / FPS
        last = max([fc for fc in cracks if fc <= i], default=None)
        kick = 0.0 if last is None else 4.0 * math.exp(-(i - last) / 5) * math.cos((i - last) * 1.3)      # треск подбрасывает кубик
        base = bob(img.copy(), (s5[0], s5[1] + 6), (72, 40), 2.6 * math.sin(2 * math.pi * t / 1.5) + kick)
        bub.draw(base, t)
        for j, fc in enumerate(cracks):
            ticks(base, s5[:2], s5[2], i - fc, seed=seed + j, life=11, stay=stay, mask=on_ice)
            shock(base, s5[:2], i - fc, power=0.6, count=3, reach=reach + 40 * j, life=17, width=4.5)
        yield base


def clip_hook(pics):
    """i05: вопрос ролика. Герой прижался ухом к стакану, от кубика расходятся кольца звука; голова — ниже заголовка."""
    p = P["hook"]
    n = fr(p["sec"])
    cracks = [fr(c) for c in p["cracks"]]
    keys = [(0, 540, 1063, 1.12), (n + SPARE, 548, 1086, 1.21, "in_out")]

    def cam(i):
        cx, cy, z = core.camera_at(keys, i)
        for j, fc in enumerate(cracks):
            dx, dy = shake(i, fc, 8, dur=7, seed=60 + j)
            cx, cy = cx + dx, cy + dy
        return cx, cy, z

    return shoot(listening(picture(pics, "i05-listen"), cracks, n + SPARE, 0.0), cam), n + SPARE


def clip_listen(pics):
    """i05 крупно: камера быстро подъезжает к стакану — кубик стенки не касается, но трещит сам. Трещинки остаются на льду."""
    p = P["listen"]
    n = fr(p["sec"])
    cracks = [fr(c) for c in p["cracks"]]
    lx, ly, lz = GEO["listen_at"]
    keys = [(0, 545, 1150, 1.26), (11, lx, ly, lz - 0.1, "in_out"), (n + SPARE, lx + 16, ly + 4, lz, "linear")]

    def cam(i):
        cx, cy, z = core.camera_at(keys, i)
        for j, fc in enumerate(cracks):
            dx, dy = shake(i, fc, 7, dur=7, seed=10 + j)
            cx, cy = cx + dx, cy + dy
        return cx, cy, z

    return shoot(listening(picture(pics, "i05-listen"), cracks, n + SPARE, 7.0, reach=230, stay=0.5, seed=34), cam), n + SPARE


def clip_cold(pics):
    """i03: плавный наезд на кубик, по граням бегут пузырьки, по льду проходит блик; в середине встаёт «−18°»
    и проступает холодная синева."""
    p = P["cold"]
    img = picture(pics, "i03-macro-clear")
    cube = Cube()
    n = fr(p["sec"])
    f_label = fr(p["label"])
    bub = macro_bubbles(cube)
    deep = (np.clip((cube.depth - 0.25 * cube.core) / (0.6 * cube.core), 0, 1) ** 1.5)
    x0, y0, x1, y1 = cube.box
    diag = (np.arange(W, dtype=np.float32)[None, :] - x0) + (np.arange(H, dtype=np.float32)[:, None] - y0)

    def frames():
        for i in range(n + SPARE):
            base = img.copy()
            q = i / 22                                                       # блик пробегает по льду в первую секунду
            if q < 1.25:
                band = np.exp(-((diag - (-120 + (x1 - x0 + y1 - y0 + 240) * q)) / 58) ** 2) * cube.inside * 0.42
                paint(base, band[y0:y1, x0:x1], (255, 255, 255), (x0, y0))
            cold = ease((i - f_label + 1) / 7) * (0.34 + 0.05 * math.sin((i - f_label) / 5))
            if cold > 0:
                paint(base, deep[y0:y1, x0:x1] * cold, (96, 170, 255), (x0, y0))
            bub.draw(base, i / FPS)
            yield base

    keys = [(0, *core.zoom_at(cube.c, Z_COLD[0])), (n - 1, *core.zoom_at(cube.c, Z_COLD[1]), "out")]
    out = shoot(frames(), lambda i: core.camera_at(keys, i))
    return label_cold(out, at=f_label), n + SPARE


def thermal_pair(img, cube, bub, therm, t0, heat, grow, cam, total, cold_tint=0.34, inflow=lambda i: 0.0):
    """Два согласованных потока крупного плана: обычный кадр и тот же кадр тепловизором (со стрелками)."""
    deep = (np.clip((cube.depth - 0.25 * cube.core) / (0.6 * cube.core), 0, 1) ** 1.5)
    x0, y0, x1, y1 = cube.box

    def plain():
        for i in range(total):
            base = img.copy()
            paint(base, deep[y0:y1, x0:x1] * cold_tint, (96, 170, 255), (x0, y0))
            bub.draw(base, t0 + i / FPS)
            yield base

    def hot():
        for i in range(total):
            t = t0 + i / FPS
            base = therm.frame(heat(i), t)
            bub.draw(base, t)
            g_out, g_in = grow(i)
            arrows(base, heat_arrows(cube, t, inflow(i)) + stress_arrows(cube, t, g_out, g_in))
            yield base

    return shoot(plain(), cam), shoot(hot(), cam)


def clip_thermal(pics):
    """i03 тепловизором: сверху вниз проходит светящаяся полоса и оставляет тепловую картинку. Корка краснеет всё
    глубже, на ней — стрелки наружу (расширяется), у середины — стрелки внутрь (держит); снаружи «+20°»."""
    p = P["thermal"]
    img = picture(pics, "i03-macro-clear")
    cube = Cube()
    n = fr(p["sec"])
    total = n + SPARE
    f_wipe, f_hot, f_push, f_core, f_hold = fr(p["wipe"]), fr(p["hot"]), fr(p["push"]), fr(p["core"]), fr(p["hold"])
    wipe_len = 24
    keys = [(0, *core.zoom_at(cube.c, Z_COLD[1])), (max(f_core - 2, 2), *core.zoom_at(cube.c, Z_THERMAL), "in_out"),
            (min(f_core + 20, n - 2), *core.zoom_at(cube.c, Z_CORE), "in_out"), (n - 1, *core.zoom_at(cube.c, Z_CORE))]
    if p["cam"]:                                                             # проезд по ключам настроек: [середина x, y, увеличение, плавность] (или "cube" и увеличение)
        stops = [(*core.zoom_at(cube.c, c[1]), c[2]) if c[0] == "cube" else tuple(c) for c in p["cam"]]
        keys = [(0, *core.zoom_at(cube.c, Z_COLD[1]))] + [(fr(t), *c) for t, c in zip(p["cam_t"], stops)]
    plain, hot = thermal_pair(
        img, cube, macro_bubbles(cube), Thermal(img, cube), macro_t0("thermal"),
        heat=lambda i: min(max((i - f_wipe) / max(n - 1 - f_wipe, 1), 0.0), 1.0),
        grow=lambda i: (min(max((i - f_push) / 9, 0.0), 1.0), min(max((i - f_hold) / 8, 0.0), 1.0)),
        cam=lambda i: core.camera_at(keys, i), total=total,
        inflow=lambda i: ease((i - f_hot - 4) / 6) * (1 - ease((i - f_push + 6) / 6)))
    out = reveal.xray_wipe(plain, hot, total, pos=[(f_wipe, -140), (f_wipe + wipe_len, H + 140, "in_out")], axis="y", tilt=-7,
                           line=6.0, glow=20.0)
    if p["cam"]:
        def cam(i):
            return core.camera_at(keys, i)

        x0, y0, _, _ = cube.box                                              # место «тепло» — то же, что у label_hot на стыке с crack
        spot = [cube.c[k] + (v - cube.c[k]) / Z_CORE for k, v in enumerate((max(cube.c[0] + (x0 + 40 - cube.c[0]) * 1.1, 190), max(cube.c[1] + (y0 - cube.c[1]) * 1.1 - 118, CAPTIONS + 80)))]
        out = label_world(out, P["cold"]["text"], ICE, cube.c, 124, -99, cam)
        return label_world(out, p["text"], HOT, spot, 112, f_hot, cam), total
    out = label_cold(out)
    return label_hot(out, cube, at=f_hot), total


def clip_crack(pics):
    """i03 → i04: тепловизор сходит обратной полосой, из середины рывками растут трещины (вспышка, толчок камеры,
    ледяная крошка); на последнем рывке — подмена на i04, кадр замирает, вокруг кубика кольцо."""
    p = P["crack"]
    img, img4 = picture(pics, "i03-macro-clear"), picture(pics, "i04-macro-cracked")
    cube = Cube()
    tree = Painted(img, img4, cube)
    n = fr(p["sec"])
    total = n + SPARE
    t0 = macro_t0("crack")
    jerks = [fr(j) for j in p["jerks"]]
    f_freeze = max(fr(p["freeze"]), jerks[-1] + 1)
    f_back = fr(p["back"]) if p["back"] >= 0 else None
    back_len = 12
    share = np.array([0.2, 0.2, 0.2, 0.4] if len(jerks) == 4 else [1 / len(jerks)] * len(jerks))
    share = share / share.sum()
    bub = macro_bubbles(cube)
    deep = (np.clip((cube.depth - 0.25 * cube.core) / (0.6 * cube.core), 0, 1) ** 1.5)
    x0, y0, x1, y1 = cube.box

    def front(i):
        """Фронт трещин на кадре i: скачок на каждом рывке и еле заметное подрастание между ними."""
        g = 0.0
        for fj, sh in zip(jerks, share):
            if i >= fj:
                g += tree.reach * sh * (0.9 * ease_out((i - fj + 1) / 3) + 0.1 * min((i - fj) / 8, 1.0))
        return g

    def hit(i):
        """Сила вспышки от ближайшего рывка."""
        return max([(0.0)] + [(1.0, 0.6, 0.3, 0.12)[i - fj] for fj in jerks if 0 <= i - fj < 4])

    def frozen(i):
        return min(i, f_freeze + 5)                                          # после стоп-кадра время стоит

    def plain():
        for i in range(total):
            j = frozen(i)
            base = img.copy()
            tint = 0.34 * (1 - ease((j - jerks[0] + 1) / 6))                 # синева середины уходит с первой трещиной
            if tint > 0:
                paint(base, deep[y0:y1, x0:x1] * tint, (96, 170, 255), (x0, y0))
            bub.draw(base, t0 + j / FPS)
            tree.draw(base, front(j), flash=hit(j))
            if hit(j) > 0:
                paint(base, cube.inside[y0:y1, x0:x1] * 0.16 * hit(j), (255, 255, 255), (x0, y0))
            e = ease((i - f_freeze + 1) / 3)                                 # подмена на нарисованный треснувший кубик
            if e > 0:
                base = mix(base, img4, e)
                glow(base, cube.c, cube.core * 0.9, 0.5 * math.sin(math.pi * min((i - f_freeze + 1) / 7, 1.0)))
            yield base

    keys = [(0, *core.zoom_at(cube.c, Z_CORE)), (max(f_freeze - 1, 1), *core.zoom_at(cube.c, Z_CORE - 0.04), "linear"),
            (f_freeze + 5, *core.zoom_at(cube.c, Z_FREEZE), "out")]

    def cam(i):
        cx, cy, z = core.camera_at(keys, i)
        for k, fj in enumerate(jerks):
            age = i - fj
            if 0 <= age < 6 and i < f_freeze + 5:
                z *= 1 + 0.028 * (1 - age / 6) ** 2                          # толчок к кубику на каждом рывке
            dx, dy = shake(i, fj, 7 + 2 * k, dur=6, seed=20 + k)
            cx, cy = cx + dx, cy + dy
        return cx, cy, z

    out = shoot(plain(), cam)
    if f_back is not None:                                                   # тепловизор из конца клипа thermal сходит снизу вверх
        _, hot = thermal_pair(img, cube, bub, Thermal(img, cube), t0, heat=lambda i: 1.0, grow=lambda i: (1.0, 1.0), cam=cam, total=total)
        hot = label_hot(label_cold(hot), cube)
        out = reveal.xray_wipe(hot, out, total, pos=[(f_back, H + 140), (f_back + back_len, -140, "in_out")], axis="y", tilt=-7,
                               flip=True, line=6.0, glow=20.0)
    for k, fj in enumerate(jerks):                                           # ледяная крошка из середины на каждом рывке
        out = particles.sparks(out, origin=cube.c, count=10 + 4 * k, speed=0.55 + 0.1 * k, gravity=500, life=(0.25, 0.6), at=fj,
                               seed=50 + k, color=(236, 247, 255))
    r = max(x1 - x0, y1 - y0) / 2 * Z_FREEZE
    out = freeze.dim(out, spots=[(*cube.c, r * 1.18, r * 1.18)], amount=0.36, at=f_freeze + 1, fade=6, blur=60)
    out = freeze.rings(out, spots=[(*cube.c, r * 1.16, r * 1.16)], at=f_freeze + 2, color=(236, 248, 255), width=9.0, glow=0.8, pulse=1.0)
    return out, total


def tea_camera():
    """Камера чайных кадров, одна на tea и final (t — секунды от начала tea): сначала друг с кубиком, на ответ героя —
    переход к нему, перед ударом — быстрый отъезд на обоих. Плавает, как с рук. Макушки — ниже подписей."""
    t_pan, t_end = P["tea"]["pan"], P["tea"]["sec"]
    t_rel, t_hit = t_end + P["final"]["release"], t_end + P["final"]["hit"]
    t_out = t_end + P["final"]["sec"]
    keys = [(0, 452, 958, 1.13), (t_pan, 452, 962, 1.2, "linear"), (t_pan + 0.6, 628, 962, 1.21, "in_out"), (t_rel - 0.05, 634, 962, 1.24, "linear"),
            (t_hit, 530, 966, 1.04, "out"), (t_hit + 0.2, 518, 972, 1.09, "out"), (t_out, 500, 975, 1.16, "linear")]

    def at(t):
        cx, cy, z = core.camera_at(keys, t)
        return cx + 5 * math.sin(2 * math.pi * t / 2.9), cy + 4 * math.sin(2 * math.pi * t / 2.1 + 1.0), z

    return at


def mug_rim():
    mx, my, mw = GEO["mug"]
    return (mx - mw * 0.36, my - 4, mx + mw * 0.3, my - 4)


def tea_steam(frames):
    """Лёгкий пар над кружкой: прозрачные клубы, за ними видно и кубик, и чай."""
    return particles.steam(frames, origin=mug_rim(), count=16, speed=1.35, spread=14, size=0.7, life=(1.0, 1.9), opacity=STEAM, seed=3)


STEAM = 0.13                         # плотность клубов пара (их много внахлёст — больше 0,2 сливается в белое пятно)


def tea_drips(base, i, drips):
    """Капли с тающего кубика: набухает, срывается, падает в чай — на чае кружок."""
    dx, y_from = GEO["tea_drip"]
    mx, my, mw = GEO["mug"]
    fall = 7
    for f_drip in drips:
        age = i - f_drip
        if 0 <= age < 6:
            buf = np.zeros((H, W), dtype=np.float32)
            dot(buf, dx, y_from + age * 0.8, 3.0 + age * 0.6, 1.2, 0.95)
            paint(base, buf, (240, 248, 252))
        elif 6 <= age < 6 + fall:
            q = (age - 6 + 1) / fall
            buf = np.zeros((H, W), dtype=np.float32)
            dot(buf, dx + (mx - dx) * q * 0.5, y_from + 6 + (my - y_from - 6) * q * q, 6.0, 1.2, 0.95, 0, -30 * q)
            paint(base, buf, (240, 248, 252))
        elif 6 + fall <= age < 6 + fall + 8:
            a = (age - 6 - fall) / 8
            lay = Image.new("L", (W, H), 0)
            rx = 8 + mw * 0.34 * ease_out(a)
            ImageDraw.Draw(lay).ellipse([mx - rx, my - rx * 0.24, mx + rx, my + rx * 0.24], outline=round(210 * (1 - a)), width=3)
            paint(base, np.asarray(lay, dtype=np.float32) / 255, (255, 226, 180))
    return base


def clip_tea(pics):
    """i06: над кружкой пар, с кубика капает в чай; камера переходит с друга на героя."""
    p = P["tea"]
    img = picture(pics, "i06-tea")
    n = fr(p["sec"])
    total = n + SPARE
    drips = [fr(d) for d in (p["drip"] if isinstance(p["drip"], list) else [p["drip"]])]
    tx, ty, ts = GEO["tea_cube"]

    def frames():
        for i in range(total):
            base = img.copy()
            sparkle(base, (tx - ts * 0.26, ty - ts * 0.3), i - 2, size=54, life=12)
            sparkle(base, (tx + ts * 0.2, ty - ts * 0.1), i - fr(p["pan"]) - 6, size=44, life=12)
            yield tea_drips(base, i, drips)

    cam = tea_camera()
    return shoot(tea_steam(frames()), lambda i: cam(i / FPS)), total


def steam_wipe(frames, first, total, blend, c):
    """Петля: из точки c (кружка) вырастает клуб пара, закрывает кадр и открывает картинку first — первый кадр ролика."""
    rng = np.random.default_rng(17)
    puffs = np.zeros((H, W), dtype=np.float32)
    for cell, amp in ((210, 1.0), (95, 0.45)):
        low = Image.fromarray((rng.random((H // cell + 3, W // cell + 3)) * 255).astype(np.uint8))
        puffs += amp * np.asarray(low.resize((W, H), Image.BICUBIC), dtype=np.float32) / 255
    d = np.hypot(np.arange(W, dtype=np.float32)[None, :] - c[0], np.arange(H, dtype=np.float32)[:, None] - c[1]) + 330 * (puffs - 0.7)
    far = float(d.max())
    for i, frame in enumerate(frames):
        k = i - (total - blend)
        if k < 0:
            yield frame
            continue
        r = -260 + (far + 620) * ((k + 1) / blend) ** 1.25
        m = np.clip((r - 170 - d) / 190, 0, 1)
        m = (m * m * (3 - 2 * m))[..., None]
        fog = np.exp(-(np.clip(np.abs(r - 90 - d) - 60, 0, None) / 120) ** 2)[..., None] * 0.9
        out = frame.astype(np.float32) * (1 - m) + first.astype(np.float32) * m
        out += (np.array([250, 244, 238], dtype=np.float32) - out) * fog
        yield np.clip(out + 0.5, 0, 255).astype(np.uint8) if k < blend - 1 else first


def clip_final(pics):
    """i06 → i07: друг разжал пальцы (герой уже заткнул уши), кубик летит в кружку — всплеск, вспышка, кольца, встряска:
    громче, чем в лимонаде. Пар валит гуще. В конце клуб пара закрывает кадр и открывает первый кадр ролика: Shorts замыкается в кольцо."""
    p = P["final"]
    a, b = picture(pics, "i06-tea"), picture(pics, "i07-final")
    n = fr(p["sec"])
    f_rel, f_hit = fr(p["release"]), fr(p["hit"])
    t0 = P["tea"]["sec"]
    lead = fr(t0)                                                            # пар продолжается с клипа tea
    mx, my, mw = GEO["mug"]
    splash = Splash((mx, my, mw * 0.8), 34, seed=9, speed=0.9, gravity=2300, size=1.15, fan=46)
    calm = core.soft_mask((H, W), boxes=[GEO["tea_calm"]], blur=10)[..., None]
    before = mix(b, a, calm)                                                 # поза i07, но чай ещё спокойный
    hold = cut_cube(picture(pics, "i01-hold"))
    k = GEO["tea_cube"][2] / GEO["hold"][2]
    cube = hold.resize((round(hold.width * k), round(hold.height * k)), Image.LANCZOS)
    cx, cy = GEO["tea_cube"][:2]

    def frames():
        for i in range(-lead, n):
            if i < 0:
                yield a
                continue
            if i < f_hit:
                base = (a if i < f_rel else before).copy()                  # смена позы одним кадром: наплыв дал бы лишние руки
                if i >= f_rel:
                    q = (i - f_rel + 1) / max(f_hit - f_rel, 1)
                    put_cube(base, cube, cx + (mx - 6 - cx) * q, cy + 8 + (my - cy - 22) * q ** 1.7, -40 * q, alpha=1 if q < 1 else 0.6)
            else:
                base = b.copy()
                splash.draw(base, (i - f_hit + 0.6) / FPS, 1.0, TEA_DROP)
                shock(base, (mx, my - 10), i - f_hit, power=1.1, count=3, reach=680, life=15, width=9.0)
            yield base

    out = tea_steam(frames())
    out = particles.steam(out, origin=mug_rim(), count=34, speed=2.3, spread=26, size=1.15, life=(0.9, 1.9), opacity=STEAM * 1.25,
                          at=(lead + f_hit, lead + f_hit + 22), seed=12)     # после удара — клуб пара вверх, к очкам
    out = (f for i, f in enumerate(out) if i >= lead)
    sway = tea_camera()

    def cam(i):
        cx, cy, z = sway(t0 + i / FPS)
        dx, dy = shake(i, f_hit, 20, dur=11, seed=4)
        return cx + dx, cy + dy, z

    out = shoot(out, cam)
    blend = fr(p["loop"])
    if blend > 0:
        first = next(iter(clip_hook(pics)[0]))
        out = steam_wipe(out, first, n, blend, (430, 1230))
        tail = (first for _ in range(SPARE))
    else:
        out = list(out)
        tail = (out[-1] for _ in range(SPARE))

    def joined():
        yield from out
        yield from tail

    return joined(), n + SPARE


CLIPS = {"hook": clip_hook, "drop": clip_drop, "listen": clip_listen, "cold": clip_cold, "thermal": clip_thermal, "crack": clip_crack,
         "tea": clip_tea, "final": clip_final}


# ---------- звуки (синтез, чужих записей нет) ----------
def sounds(out):
    """Звуки выпуска → <out>/ice-*.wav. Треск льда: сухой широкополосный щелчок (доли миллисекунды), за ним осколочные
    щелчки и высокое негармоничное «дзынь» стенок стакана. На слух кодом не проверяется — слушать готовый ролик."""
    sr = sound.SR
    out = Path(out)

    def band(n, lo, hi, rng):
        spec = np.fft.rfft(rng.standard_normal(n))
        f = np.maximum(np.fft.rfftfreq(n, 1 / sr), 1)
        y = np.fft.irfft(spec * np.exp(-0.5 * (np.log(f / math.sqrt(lo * hi)) / (0.55 * math.log(hi / lo))) ** 2), n)
        return y / np.abs(y).max()

    def add(y, t0, seg, gain):
        a = int(t0 * sr)
        seg = seg[:max(len(y) - a, 0)]
        y[a:a + len(seg)] += gain * seg

    def snap(rng, tau, lo=1100, hi=9000):
        """Один щелчок: мгновенный удар и спад tau секунд."""
        n = int(max(tau * 9, 0.004) * sr)
        t = np.arange(n) / sr
        return band(n, lo, hi, rng) * np.minimum(t / 0.00015, 1) * np.exp(-t / tau)

    def mode(f, tau, rng):
        t = np.arange(int(tau * 7 * sr)) / sr
        return np.sin(2 * math.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-t / tau) * np.minimum(t / 0.0004, 1)

    def crack(seed, total=0.7, pitch=1.0, debris=7, ring=1.0, body=0.0, spread=0.07, drive=2.2):
        rng = np.random.default_rng(seed)
        y = np.zeros(int(total * sr))
        add(y, 0.0, snap(rng, 0.0058), 1.0)                                  # сам разлом
        add(y, 0.0, snap(rng, 0.0009, 4000, 15000), 0.8)
        add(y, 0.0065 * rng.uniform(0.8, 1.3), snap(rng, 0.0050, 1500, 10000), 0.85)     # сразу второй — «кр-рак»
        add(y, 0.017 * rng.uniform(0.8, 1.3), snap(rng, 0.0045, 1800, 11000), 0.6)
        for f, tau, g in ((740, 0.016, 0.5), (1280, 0.014, 0.5), (1930, 0.012, 0.35)):    # короткое «тук» самого льда
            add(y, 0.0, mode(f * pitch, tau, rng), g)
        for f, tau, g in ((2870, 0.13, 0.17), (4130, 0.11, 0.20), (5480, 0.08, 0.15), (7020, 0.055, 0.11), (8900, 0.04, 0.07)):   # «дзынь»
            add(y, 0.001, mode(f * pitch * rng.uniform(0.985, 1.015), tau, rng), g * ring)
        for _ in range(debris):                                              # осколочные щелчки следом
            t0 = 0.03 + abs(rng.normal(0, spread))
            add(y, t0, snap(rng, rng.uniform(0.0006, 0.0016), 2500, 12000), rng.uniform(0.12, 0.4) * math.exp(-t0 / 0.14))
            if rng.random() < 0.5:
                add(y, t0, mode(rng.uniform(3500, 8200), rng.uniform(0.02, 0.05), rng), 0.07 * ring)
        if body > 0:                                                         # низкий толчок — только у громких
            t = np.arange(int(0.16 * sr)) / sr
            add(y, 0.0, np.sin(2 * math.pi * (85 * t + 110 * 0.018 * (1 - np.exp(-t / 0.018)))) * np.exp(-t / 0.034) * np.minimum(t / 0.001, 1), body)
        k = int(0.05 * sr)
        y[-k:] *= np.linspace(1, 0, k)
        return np.tanh(drive * y / np.abs(y).max())                          # насыщение: щелчок плотнее, «дзынь» слышнее

    def splash(seed, total=0.9, low=300.0, drops=12, wet=1.0):
        rng = np.random.default_rng(seed)
        n = int(total * sr)
        t = np.arange(n) / sr
        y = np.zeros(n)
        add(y, 0.0, sound._blip(low, low * 2.1, 0.13, 0.045), 0.9)          # «бульк» — воздух, захваченный кубиком
        add(y, 0.055, sound._blip(low * 1.5, low * 3.0, 0.10, 0.03), 0.5)
        y += band(n, 700, 5200, rng) * np.minimum(t / 0.012, 1) * np.exp(-t / 0.075) * 0.55 * wet
        y += band(n, 2500, 9000, rng) * np.minimum(t / 0.03, 1) * np.exp(-t / 0.16) * 0.16 * wet
        for _ in range(drops):                                               # падающие капли
            add(y, rng.uniform(0.12, 0.6), sound._blip(rng.uniform(900, 2100), rng.uniform(2200, 3600), 0.04, 0.012), rng.uniform(0.06, 0.2))
        k = int(0.08 * sr)
        y[-k:] *= np.linspace(1, 0, k)
        return y

    def fizz(seed, total=1.6):
        """Шипение газировки: россыпь крошечных лопающихся пузырьков, к концу реже."""
        rng = np.random.default_rng(seed)
        y = np.zeros(int(total * sr))
        for _ in range(420):
            add(y, total * rng.random() ** 1.5, snap(rng, rng.uniform(0.0003, 0.0009), 4000, 14000), rng.uniform(0.1, 1.0) ** 2)
        t = np.arange(len(y)) / sr
        return y * np.minimum(t / 0.05, 1) * np.minimum((total - t) / 0.6, 1)

    def puff(seed, total=0.8):
        """«Пшш» пара."""
        n = int(total * sr)
        t = np.arange(n) / n
        return band(n, 1400, 7500, np.random.default_rng(seed)) * np.sin(math.pi * t ** 0.7) ** 2

    made = {
        "ice-crack-big": crack(3, total=0.85, debris=12, ring=1.15, body=0.55),      # первый «крак» и разлом кубика
        "ice-crack-a": crack(11, pitch=1.08, debris=5),
        "ice-crack-b": crack(12, pitch=0.93, debris=7),
        "ice-crack-c": crack(13, total=0.4, pitch=1.2, debris=3, ring=0.8, spread=0.04),
        "ice-crack-tea": crack(21, total=1.1, pitch=0.86, debris=20, ring=1.3, body=0.9, spread=0.13),     # в чае — громче и дольше
        "ice-splash": splash(5),
        "ice-splash-tea": splash(6, low=230.0, drops=16, wet=1.2),
        "ice-fizz": fizz(7),
        "ice-drip": sound.drip(f0=520, f1=1250),
        "ice-wipe": sound.whoosh(0.3, 600, 3200),
        "ice-puff": puff(9),
    }
    for name, y in made.items():
        sound.save_wav(out / f"{name}.wav", y)
    return list(made)


# ---------- разметка и контактный лист ----------
def guides(pics, out):
    """Картинки с нарисованной геометрией GEO: по ним видно, что сдвинуть под настоящие кадры."""
    out = Path(out) / "guides"
    out.mkdir(parents=True, exist_ok=True)
    red, blue = (255, 40, 60), (40, 120, 255)

    def box(d, c, size, color):
        d.rectangle([c[0] - size / 2, c[1] - size / 2, c[0] + size / 2, c[1] + size / 2], outline=color, width=4)

    def save(name, draw):
        im = Image.fromarray(picture(pics, name))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 215, W, 520], outline=(255, 255, 255), width=2)                    # полоса подписей
        draw(d)
        im.save(out / f"{name}.jpg", quality=88)
        print(out / f"{name}.jpg")

    def kitchen(cube_key):
        def draw(d):
            if cube_key == "hold":
                hx, hy, hw, hh = GEO["hold"]
                d.rectangle([hx - hw / 2, hy - hh / 2, hx + hw / 2, hy + hh / 2], outline=red, width=3)
                d.rectangle(GEO["hold_zone"], outline=red, width=2)
            elif cube_key == "sunk":
                box(d, GEO["sunk"], 16, red)
                d.rectangle(GEO["hold_zone"], outline=red, width=2)
            else:
                box(d, GEO[cube_key][:2], GEO[cube_key][2], red)
            if cube_key != "sunk5":
                sx, sy, sw = GEO["surface"]
                d.line([sx - sw / 2, sy, sx + sw / 2, sy], fill=blue, width=5)
            d.rectangle(GEO["liquid5" if cube_key == "sunk5" else "liquid"], outline=blue, width=2)
            top = GEO["boy_top"] if cube_key != "sunk5" else None
            if top:
                d.line([0, top, W, top], fill=(0, 200, 0), width=3)
            else:
                lx, ly, lz = GEO["listen_at"]
                d.rectangle([lx - W / 2 / lz, ly - H / 2 / lz, lx + W / 2 / lz, ly + H / 2 / lz], outline=(0, 200, 0), width=3)
        return draw

    def macro(d):
        cube = Cube()
        edge = Image.fromarray(((np.abs(cube.depth) < 2.5) * 255).astype(np.uint8))
        d.bitmap((0, 0), edge, fill=red)
        d.ellipse([cube.c[0] - 8, cube.c[1] - 8, cube.c[0] + 8, cube.c[1] + 8], fill=red)
        d.line([0, GEO["macro_surface"], W, GEO["macro_surface"]], fill=blue, width=3)

    def tea(d):
        mx, my, mw = GEO["mug"]
        d.line([mx - mw / 2, my, mx + mw / 2, my], fill=blue, width=5)
        box(d, GEO["tea_cube"][:2], GEO["tea_cube"][2], red)
        d.line([0, GEO["tea_top"], W, GEO["tea_top"]], fill=(0, 200, 0), width=3)
        d.ellipse([GEO["tea_at"][0] - 8, GEO["tea_at"][1] - 8, GEO["tea_at"][0] + 8, GEO["tea_at"][1] + 8], fill=(0, 200, 0))

    save("i01-hold", kitchen("hold"))
    save("i02-splash", kitchen("sunk"))
    save("i05-listen", kitchen("sunk5"))
    save("i03-macro-clear", macro)
    save("i04-macro-cracked", macro)
    save("i06-tea", tea)
    save("i07-final", tea)


def sheet(out, suffix="", cols=6):
    """Контактный лист: по cols кадров на клип (первый, последний и равномерно между ними)."""
    out = Path(out)
    tw, th = 270, 480
    names = [n for n in ORDER if (out / f"{n}{suffix}.mp4").exists()]
    page = Image.new("RGB", (cols * tw, len(names) * th), (0, 0, 0))
    for r, name in enumerate(names):
        count = core.clip_info(out / f"{name}{suffix}.mp4")[2]
        want = {round(j * (count - 1) / (cols - 1)): j for j in range(cols)}
        for i, frame in enumerate(core.read_clip(out / f"{name}{suffix}.mp4")):
            if i in want:
                im = Image.fromarray(frame).resize((tw, th), Image.LANCZOS)
                ImageDraw.Draw(im).text((8, 6), f"{i}", fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
                page.paste(im, (want[i] * tw, r * th))
    page.save(out / f"sheet{suffix}.jpg", quality=86)
    print(out / f"sheet{suffix}.jpg", "—", ", ".join(names))


# ---------- запуск ----------
def apply(over_p, over_geo):
    for (name, key), val in over_p:
        P[name][key] = val
    GEO.update(over_geo)


def render(job):
    name, pics, out, suffix, over_p, over_geo = job
    apply(over_p, over_geo)
    t = time.time()
    frames, total = CLIPS[name](pics)
    wrote = core.write_clip(Path(out) / f"{name}{suffix}.mp4", frames)
    assert wrote == total, (name, wrote, total)
    return f"{name}{suffix}.mp4: {wrote} кадров = {wrote / FPS:.2f} с (из них запас {SPARE}), отрисовка {time.time() - t:.0f} с"


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    pics, out = Path(argv[0]), Path(argv[1])
    names, over_p, over_geo, extra, suffix = [], [], {}, [], ""
    rest = list(argv[2:])
    while rest:
        arg = rest.pop(0)
        if arg == "--times":
            for name, vals in json.loads(Path(rest.pop(0)).read_text(encoding="utf-8")).items():
                if name == "geo":
                    over_geo.update(vals)
                elif name in P:
                    over_p += [((name, k), v) for k, v in vals.items() if k in P[name]]
        elif arg.startswith("--suffix="):
            suffix = arg.split("=", 1)[1]
        elif "=" in arg:
            key, val = arg.split("=", 1)
            head, _, field = key.partition(".")
            if head == "geo" and field in GEO:
                over_geo[field] = json.loads(val)
            elif head in P and field in P[head]:
                over_p.append(((head, field), json.loads(val)))
                if head not in names:
                    names.append(head)
            else:
                sys.exit(f"не знаю параметр «{key}»: клипы — {', '.join(P)}; геометрия — geo.<имя из GEO>")
        elif arg in CLIPS:
            if arg not in names:
                names.append(arg)
        elif arg in ("guides", "sheet", "sounds"):
            extra.append(arg)
        else:
            sys.exit(f"не знаю «{arg}»: есть {', '.join(CLIPS)}, guides, sheet, sounds, --times файл, --suffix=-ru")
    apply(over_p, over_geo)
    if not names and not extra:
        names = list(ORDER)
    out.mkdir(parents=True, exist_ok=True)
    if "guides" in extra:
        guides(pics, out)
    if names:
        t = time.time()
        jobs = [(n, str(pics), str(out), suffix, over_p, over_geo) for n in ORDER if n in names]
        with ProcessPoolExecutor(max_workers=min(2, len(jobs))) as pool:
            for line in pool.map(render, jobs):
                print(line, flush=True)
        print(f"всего {time.time() - t:.0f} с")
    if "sounds" in extra:
        folder = Path(__file__).resolve().parents[1] / "audio" / "sfx"
        print("звуки:", ", ".join(sounds(folder)), "→", folder)
    if "sheet" in extra:
        sheet(out, suffix)


if __name__ == "__main__":
    main(sys.argv[1:])
