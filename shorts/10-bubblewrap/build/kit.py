"""Кирпичи выпуска «Пузырчатая плёнка»: бесконечная плёнка с лопающимися пузырьками, мягкие сдвиги, моргание, хлопок.

Всё в пикселях картинки 1080×1920; numpy + Pillow. Используется из draw.py.
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))        # папка shorts/ (с -I её нет в путях)
from fx import core  # noqa: E402

W, H, FPS = core.W, core.H, core.FPS
F32 = np.float32
PICS = Path(__file__).resolve().parents[1] / "frames"
NAMES = {p.stem.split("-")[0]: p for p in sorted(PICS.glob("w*.png"))}
_CACHE = {}


def pic(key):
    """Картинка выпуска по короткому имени: w01 … w07c (uint8)."""
    if key not in _CACHE:
        _CACHE[key] = core.load(NAMES[key])
    return _CACHE[key]


def u8(a):
    return np.clip(a + 0.5, 0, 255).astype(np.uint8)


def ease(x):
    return float(core.ease(x))


def lerp(a, b, t):
    return a + (b - a) * t


def ramp(x, a, b):
    """0 до a, 1 после b, между ними плавно (массивы и числа)."""
    return core.ease((np.asarray(x, dtype=F32) - a) / (b - a))


def blur(a, r):
    """Размытие массива: uint8 H×W×3, либо маска 0…1."""
    if a.ndim == 2:
        return np.asarray(Image.fromarray(u8(a * 255)).filter(ImageFilter.GaussianBlur(r)), dtype=F32) / 255
    return np.asarray(Image.fromarray(a).filter(ImageFilter.GaussianBlur(r)))


def mix(a, b, m):
    """a → b по маске m (H×W) или числу; результат uint8."""
    if np.isscalar(m):
        if m <= 0:
            return a.copy()
        if m >= 1:
            return b.copy()
    else:
        m = m[..., None]
    a = a.astype(F32)
    return u8(a + (b.astype(F32) - a) * m)


def poly(pts, soft=3.0):
    return core.soft_mask((H, W), polys=[pts], blur=soft)


def sample(img, x, y):
    """Билинейная выборка: img H×W×C, координаты — массивы любой формы (за краем — крайний пиксель)."""
    h, w = img.shape[:2]
    x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001)
    x0, y0 = x.astype(np.int32), y.astype(np.int32)
    fx, fy = (x - x0)[..., None].astype(F32), (y - y0)[..., None].astype(F32)
    i = y0 * w + x0
    flat = img.reshape(-1, img.shape[2])
    a, b, c, d = flat[i].astype(F32), flat[i + 1].astype(F32), flat[i + w].astype(F32), flat[i + w + 1].astype(F32)
    top = a + (b - a) * fx
    return top + (c + (d - c) * fx - top) * fy


def grid(box):
    x0, y0, x1, y1 = box
    return np.meshgrid(np.arange(x0, x1, dtype=F32), np.arange(y0, y1, dtype=F32))


def warp(frame, box, dx, dy, gain=None):
    """Сдвигает содержимое прямоугольника: в точке (x, y) окажется то, что было в (x − dx, y − dy). gain — яркость."""
    x0, y0, x1, y1 = box
    gx, gy = grid(box)
    out = frame.copy()
    part = sample(frame, gx - dx, gy - dy)
    if gain is not None:
        part *= gain[..., None]
    out[y0:y1, x0:x1] = u8(part)
    return out


def nudge(frame, spots):
    """Мягкий сдвиг целых кусков (голова, кисть): spots — (cx, cy, rx, ry, dx, dy). Внутри эллипса всё едет жёстко,
    снаружи сдвиг плавно сходит на нет к 1,9 радиуса — лица и руки не тянутся."""
    spots = [s for s in spots if abs(s[4]) + abs(s[5]) > 0.05]
    if not spots:
        return frame
    k = 1.9
    x0 = max(int(min(s[0] - s[2] * k for s in spots)), 0)
    y0 = max(int(min(s[1] - s[3] * k for s in spots)), 0)
    x1 = min(int(max(s[0] + s[2] * k for s in spots)) + 1, W)
    y1 = min(int(max(s[1] + s[3] * k for s in spots)) + 1, H)
    gx, gy = grid((x0, y0, x1, y1))
    dx, dy = np.zeros_like(gx), np.zeros_like(gx)
    for cx, cy, rx, ry, sx, sy in spots:
        m = 1 - core.ease((np.hypot((gx - cx) / rx, (gy - cy) / ry) - 1) / (k - 1))
        dx += m * sx
        dy += m * sy
    return warp(frame, (x0, y0, x1, y1), dx, dy)


def blink(frame, eyes, c):
    """Веко опускается на долю c (0…1). eyes — (cx, cy, полуширина, верх, низ, наклон°[, высота кожи века]):
    верх/низ — насколько веки отстоят от середины глаза. Кожа века с ресницами растягивается вниз поверх глаза."""
    if c <= 0.01:
        return frame
    out = frame.copy()
    for cx, cy, a, up, dn, tilt, *skin in eyes:
        skin = skin[0] if skin else up * 1.5
        r = int(a * 1.5) + 4
        box = (int(cx) - r, int(cy) - r, int(cx) + r, int(cy) + r)
        gx, gy = grid(box)
        co, si = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
        u, v = (gx - cx) * co + (gy - cy) * si, -(gx - cx) * si + (gy - cy) * co
        arc = np.sqrt(np.clip(1 - (u / a) ** 2, 0, 1))
        top, bot = -up * arc, dn * arc
        edge = top + (bot - top) * c                                   # где сейчас край верхнего века
        lash = 3.0
        anchor = top - skin
        band = 5.0                                                     # ресницы едут как есть, тянется только кожа над ними
        stretch = anchor + (v - anchor) * (top - band - anchor) / np.maximum(edge - band - anchor, 1e-3)
        src = np.where(v > edge - band, v - edge + top, stretch)
        on = core.ease((a * 1.02 - np.abs(u)) / (a * 0.16)) * np.clip(edge + lash + 0.5 - v, 0, 1) * (v > anchor)
        sv = np.where(on > 0, src, v)
        px = sample(frame, cx + u * co - sv * si, cy + u * si + sv * co)
        x0, y0, x1, y1 = box
        base = frame[y0:y1, x0:x1].astype(F32)
        out[y0:y1, x0:x1] = u8(base + (px - base) * on[..., None])
    return out


def blink_at(i, at, hold=2, close=2, reopen=3):
    """Насколько закрыт глаз на кадре i, если моргание началось на кадре at."""
    k = i - at
    if k < 0:
        return 0.0
    if k < close:
        return (k + 1) / close
    if k < close + hold:
        return 1.0
    return max(1 - (k - close - hold + 1) / reopen, 0.0)


def add(frame, a, color, x0=0, y0=0, light=False):
    """Красит float-кадр на месте цветом по прозрачности a; light — прибавляет свет."""
    h, w = a.shape
    fx0, fy0 = max(x0, 0), max(y0, 0)
    fx1, fy1 = min(x0 + w, frame.shape[1]), min(y0 + h, frame.shape[0])
    if fx0 >= fx1 or fy0 >= fy1:
        return
    a = a[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0, None]
    part = frame[fy0:fy1, fx0:fx1]
    col = np.asarray(color, dtype=F32)
    part += col * a if light else (col - part) * a


def burst(frame, x, y, r, age, seed=0, rays=9, power=1.0, life=6):
    """«Хлоп» одного пузырька на float-кадре: вспышка, кольцо и короткие лучики. age — кадров после хлопка."""
    if age < 0 or age >= life or r < 1.5:
        return
    R = int(r * 2.6) + 4
    gx = np.arange(-R, R + 1, dtype=F32)[None, :] - (x - round(x))
    gy = np.arange(-R, R + 1, dtype=F32)[:, None] - (y - round(y))
    d = np.hypot(gx, gy)
    q = age / life
    out = np.zeros_like(d)
    if age < 2:
        out += np.exp(-(d / (r * 0.75)) ** 2) * (0.85 if age < 1 else 0.35)
    rr, w = r * (0.75 + 0.95 * (1 - (1 - q) ** 2)), max(r * 0.065 * (1 - q * 0.6), 1.0)
    out += np.clip(1.5 - np.abs(d - rr) / w, 0, 1) * (1 - q) ** 1.2 * 0.8
    if rays and r > 7:
        rng = np.random.default_rng((seed + 77) % 2 ** 31)
        ph = rng.uniform(0, 6.28)
        ang = (np.arctan2(gy, gx) - ph) * rays / (2 * math.pi)
        off = np.abs(ang - np.round(ang)) * 2 * math.pi / rays * d
        a, b = r * (1.2 + 0.9 * q), r * (1.55 + 0.95 * q)
        out += np.clip(1.4 - off / max(r * 0.05, 1.0), 0, 1) * np.clip((d - a) / 3, 0, 1) * np.clip((b - d) / 3, 0, 1) * (1 - q)
    add(frame, np.clip(out * power, 0, 1), (255, 250, 240), round(x) - R, round(y) - R)


def shake(i, at, amp, dur=8, seed=1):
    k = i - at
    if k < 0 or k >= dur:
        return 0.0, 0.0
    q = (1 - k / dur) ** 2
    rng = np.random.default_rng(seed * 1000 + int(k))
    return float(amp * q * rng.uniform(-1, 1)), float(amp * q * rng.uniform(-1, 1))


def star(frame, x, y, size, q):
    """Блик-звёздочка силой q (0…1) на float-кадре."""
    if q <= 0:
        return
    R = int(size * 1.6)
    dx, dy = np.arange(-R, R + 1, dtype=F32)[None, :], np.arange(-R, R + 1, dtype=F32)[:, None]
    arm = size * (0.25 + 0.3 * q)
    a = np.exp(-np.abs(dx) / arm) * np.exp(-dy * dy / (size * 0.07 + 2)) + np.exp(-np.abs(dy) / arm) * np.exp(-dx * dx / (size * 0.07 + 2))
    a += np.exp(-(dx * dx + dy * dy) / (2 * (size * 0.14) ** 2))
    add(frame, np.clip(a * q, 0, 1), (255, 255, 255), int(x) - R, int(y) - R)


# ---------- плёнка ----------
class Film:
    """Бесконечная пузырчатая плёнка из пары w02 (целая) / w02b (лопнувшая): каждый пузырёк живёт сам.

    Узлы сетки (c, r): середина пузырька x = OX + DX·(c + (r нечётный)/2), y = OY + DY·r в «пикселях плёнки».
    Картинка взята плитками по три столбца и восемь рядов, поэтому плёнка продолжается в любую сторону."""
    DX, DY, OX, OY, R = 218.8, 199.45, 104.0, 112.0, 101.0
    LEVELS = (2.0, 1.0, 0.5, 0.25, 0.125)

    def __init__(self):
        a, b = pic("w02").astype(F32), pic("w02b").astype(F32)
        gx, gy = grid((0, 0, W, H))
        *_, d = self.cell(gx, gy)
        gap = d > 106
        b = b * (a[gap].mean(0) / b[gap].mean(0))                      # тон лопнувшей — как у целой (по перемычкам)
        self.tone = a.mean((0, 1))
        inner = np.clip((self.R + 3 - d) / 8, 0, 1)[..., None]           # складки заметнее, кружок чуть темнее: видно, что воздуха нет
        b += ((self.tone + (b - b.mean((0, 1))) * 1.4) * 0.92 - b) * inner
        self.lv = []
        for im in (a, b):
            im = Image.fromarray(u8(im))
            row = {}
            for s in self.LEVELS:
                j = im if s == 1 else im.resize((round(W * s), round(H * s)), Image.LANCZOS if s > 1 else Image.BOX)
                if s > 1:
                    j = j.filter(ImageFilter.UnsharpMask(3, 90, 1))
                row[s] = np.asarray(j)
            self.lv.append(row)

    @classmethod
    def centre(cls, c, r):
        return cls.OX + cls.DX * (c + (r % 2) * 0.5), cls.OY + cls.DY * r

    def cell(self, X, Y):
        """Ближайший пузырёк для каждой точки: (столбец, ряд, dx, dy, расстояние)."""
        best = None
        r0 = np.floor((Y - self.OY) / self.DY)
        for r in (r0, r0 + 1):
            odd = np.mod(r, 2)
            c = np.round((X - self.OX) / self.DX - odd * 0.5)
            dx = X - (self.OX + self.DX * (c + odd * 0.5))
            dy = Y - (self.OY + self.DY * r)
            d = np.hypot(dx, dy)
            if best is None:
                best = [c, r, dx, dy, d]
            else:
                m = d < best[4]
                best = [np.where(m, n, o) for n, o in zip((c, r, dx, dy, d), best)]
        return best[0].astype(np.int32), best[1].astype(np.int32), best[2], best[3], best[4]

    def level(self, z):
        return min((s for s in self.LEVELS if s >= z * 0.85), default=2.0)

    def paint(self, X, Y, z, popped, dome=None):
        """Цвет плёнки в точках (X, Y) плёнки; z — пикселей экрана на пиксель плёнки (для сглаживания).

        popped(c, r) → bool-массив «лопнул»; dome(c, r) → рост купола 0…1,1 (1 — целый, < 1 — ещё надувается поверх плоского)."""
        s = self.level(z)
        full, flat = self.lv[0][s], self.lv[1][s]
        c, r, dx, dy, d = self.cell(X, Y)
        px = self.OX + self.DX * (np.mod(c, 3) + 1 - np.mod(r, 2) + np.mod(r, 2) * 0.5)
        py = self.OY + self.DY * (np.mod(r, 8) + np.where(np.mod(r, 8) < 1, 8, 0))
        pop = popped(c, r)
        out = np.empty(X.shape + (3,), dtype=F32)
        g = None if dome is None else dome(c, r)
        use_flat = pop if g is None else pop | (g < 0.999)
        m = use_flat
        if m.any():
            out[m] = sample(flat, (px[m] + dx[m] + 0.5) * s - 0.5, (py[m] + dy[m] + 0.5) * s - 0.5)
        m = ~use_flat
        if m.any():
            out[m] = sample(full, (px[m] + dx[m] + 0.5) * s - 0.5, (py[m] + dy[m] + 0.5) * s - 0.5)
        if g is not None:
            m = ~pop & (np.abs(g - 1) > 1e-3) & (g > 0.06) & (d < self.R * g * 1.04)
            if m.any():
                k = 1 / g[m]
                px1 = sample(full, (px[m] + dx[m] * k + 0.5) * s - 0.5, (py[m] + dy[m] * k + 0.5) * s - 0.5)
                e = np.clip((self.R * g[m] * 1.04 - d[m]) * z / 2.5, 0, 1)[:, None] * np.clip(g[m] * 2, 0, 1)[:, None]
                out[m] += (px1 - out[m]) * e
        return out, (c, r, dx, dy, d)

    def view(self, cx, cy, z, at, popped, dome=None, box=(0, 0, W, H)):
        """Плоский вид: точка плёнки (cx, cy) стоит на экране в точке at, масштаб z. Возвращает float-кадр (или его часть)."""
        x = (np.arange(box[0], box[2], dtype=F32) - at[0]) / z + cx
        y = (np.arange(box[1], box[3], dtype=F32) - at[1]) / z + cy
        X, Y = np.meshgrid(x, y)
        return self.paint(X, Y, z, popped, dome)[0]


_FILM = []


def film():
    if not _FILM:
        _FILM.append(Film())
    return _FILM[0]


class Pops:
    """Когда лопается каждый пузырёк: таблица кадров (по умолчанию — никогда)."""
    N = 60

    def __init__(self):
        self.t = np.full((2 * self.N, 2 * self.N), 1e9, dtype=F32)

    def set(self, c, r, f):
        self.t[c + self.N, r + self.N] = f

    def get(self, c, r):
        return self.t[np.clip(c + self.N, 0, 2 * self.N - 1), np.clip(r + self.N, 0, 2 * self.N - 1)]

    def popped(self, i):
        return lambda c, r: self.get(c, r) <= i

    def fresh(self, i, life=6):
        """Пузырьки, лопнувшие за последние life кадров: [(c, r, возраст), …]."""
        cs, rs = np.nonzero((self.t <= i) & (self.t > i - life))
        return [(int(c) - self.N, int(r) - self.N, i - float(self.t[c, r])) for c, r in zip(cs, rs)]


def rings_from(c0, r0, far):
    """Пузырьки вокруг (c0, r0) по удалению: [(c, r, расстояние в шагах, угол), …]."""
    x0, y0 = Film.centre(c0, r0)
    out, k = [], int(far) + 2
    for r in range(r0 - k, r0 + k + 1):
        for c in range(c0 - k, c0 + k + 1):
            x, y = Film.centre(c, r)
            d = math.hypot(x - x0, y - y0) / Film.DX
            if d <= far:
                out.append((c, r, d, math.atan2(y - y0, x - x0)))
    return sorted(out, key=lambda v: (round(v[2] * 1.6), v[3]))


def patch_pop(frame, x, y, r, age, seed=0, ry=None, alpha=1.0, power=1.0):
    """Один пузырёк на обычной картинке лопнул: вместо купола — смятый кружок с w02b в тон картинки, сверху «хлоп».
    frame — float-кадр, age — кадров после хлопка."""
    if age < 0:
        return
    ry = ry or r
    f = film()
    R = int(max(r, ry) * 1.25) + 2
    x0, y0, x1, y1 = max(int(x) - R, 0), max(int(y) - R, 0), min(int(x) + R + 1, W), min(int(y) + R + 1, H)
    gx, gy = grid((x0, y0, x1, y1))
    dx, dy = (gx - x) / r, (gy - y) / ry
    d = np.hypot(dx, dy)
    c, rr = 1 + seed % 3, 1 + seed % 7
    cx, cy = Film.centre(c, rr)
    s = f.level(r / Film.R)
    flat = sample(f.lv[1][s], (cx + dx * Film.R * 0.98) * s, (cy + dy * Film.R * 0.98) * s)
    part = frame[y0:y1, x0:x1]
    inside = d < 1
    if not inside.any():
        return
    tone = part[inside].mean(0) * 0.96
    flat = tone + (flat - f.tone) * 1.25
    m = np.clip((1.0 - d) * r / 2.0, 0, 1)[..., None] * alpha
    part += (flat - part) * m
    burst(frame, x, y, (r + ry) / 2, age, seed, power=power)
