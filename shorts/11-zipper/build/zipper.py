"""Механика молнии для выпуска 11: два ряда зубчиков идут по дугам сквозь бегунок. Только numpy и Pillow.

Что здесь честно (см. notes.md):
  · зубчики жёсткие: каждый сидит на своей тесьме и только едет и поворачивается вместе с ней;
  · ряды сдвинуты ровно на полшага и движутся с одной скоростью (фаза общая) — поэтому чередуются;
  · на изгибе концы зубчиков расходятся (шаг на конце = шаг · (1 + длина/радиус)) — туда и входит соседний;
  · на прямом участке бугорок выше зазора: вынуть зубчик вбок нельзя;
  · проникновения нет: check() меряет наименьший зазор между зубчиками, клином и стенками по всем фазам.

Геометрия — в пикселях мира (при увеличении 1 — пиксели кадра 1080×1920). Левый зубчик описан в своих координатах:
x — от тесьмы к концу, y — вниз; правый — его отражение. Вид зубчика (цвет, фаска, блик) снят с картинки z06.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
P = 138.23                      # шаг зубчиков одного ряда на z06, px
BASE = 448.0                    # основание левого ряда в сцепленной молнии (край тесьмы на z06)
TAPE = 54.0                     # на сколько тесьма заходит под зубчики
YE = 1170.0                     # здесь изгиб кончается: ниже ряд прямой
Y0, Y1 = -760, 3700             # строки мира, для которых посчитана ткань
TOP, BOTTOM = 712.0, 1282.0     # верх и низ бегунка
T = 13 * P                      # длина бесшовного куска ткани


# ---------- форма зубчика ----------
def outline(body=48.5, head=31.5, tip=125.5, bump=(93.0, 15.0, 11.5), dent=(93.0, 15.5, 15.0), n=10):
    """Контур левого зубчика: тело у тесьмы, головка, круглый бугорок сверху и ямка снизу — (x, высота, радиус)."""
    def arc(cx, cy, r, a0, a1, k=n):
        return [(cx + r * math.cos(q), cy + r * math.sin(q)) for q in np.radians(np.linspace(a0, a1, k))]

    def knob(x0, h, r, y0, fillet=5.0, k=17):
        """Округлый бугорок высотой h и полушириной r над линией y0, у основания — плавный переход."""
        u = np.linspace(-1, 1, k)
        top = [(x0 + r * math.sin(q), y0 - h + r * (1 - math.cos(q))) for q in np.radians(84 * u)]
        return [(x0 - r - fillet, y0), (x0 - r - fillet * 0.3, y0 - fillet * 0.25)] + top + [(x0 + r + fillet * 0.3, y0 - fillet * 0.25), (x0 + r + fillet, y0)]

    p = arc(11, -body + 11, 11, 180, 270) + arc(50, -body + 9, 9, 270, 320)
    p += [(61, -head - 3), (65, -head - 0.6), (69, -head)]
    if bump:
        p += knob(bump[0], bump[1], bump[2], -head)
    p += arc(tip - 13, -head + 13, 13, 270, 360) + arc(tip - 13, head - 13, 13, 0, 90)
    if dent:
        p += knob(dent[0], dent[1], dent[2], head, 3.0)[::-1]
    p += [(69, head), (65, head + 0.6), (61, head + 3)]
    p += arc(50, body - 9, 9, 40, 90) + arc(11, body - 11, 11, 90, 180)
    return np.array(p)


TOOTH = outline()


def signed(px, py, poly, chunk=60000):
    """Расстояние от точек до контура: плюс — внутри, минус — снаружи."""
    shape = px.shape
    px, py = px.ravel().astype(np.float32), py.ravel().astype(np.float32)
    a = poly.astype(np.float32)
    b = np.roll(a, -1, 0)
    d = b - a
    l2 = np.maximum((d ** 2).sum(1), 1e-9)
    out = np.empty(len(px), dtype=np.float32)
    for i in range(0, len(px), chunk):
        x, y = px[i:i + chunk, None], py[i:i + chunk, None]
        t = np.clip(((x - a[:, 0]) * d[:, 0] + (y - a[:, 1]) * d[:, 1]) / l2, 0, 1)
        dist = np.sqrt(((x - a[:, 0] - t * d[:, 0]) ** 2 + (y - a[:, 1] - t * d[:, 1]) ** 2).min(1))
        cross = ((a[:, 1] > y) != (b[:, 1] > y)) & (x < d[:, 0] * (y - a[:, 1]) / np.where(d[:, 1] == 0, 1e-9, d[:, 1]) + a[:, 0])
        out[i:i + chunk] = np.where(cross.sum(1) % 2 == 1, dist, -dist)
    return out.reshape(shape)


# ---------- путь ряда ----------
class Path_:
    """Ось основания левого ряда: сверху наклон th0, потом дуга радиуса R, ниже ye — прямо вниз. s — длина пути, 0 — конец дуги."""

    def __init__(self, R=330.0, th0=0.40, ramp=80.0, base=BASE, ye=YE, up=2600.0, down=4200.0, ds=0.5):
        s = np.arange(0, up, ds)
        ln = th0 * R
        k = np.clip(s / ramp, 0, 1) * np.clip((ln + ramp - s) / ramp, 0, 1) / R
        th = np.cumsum(k) * ds
        th *= th0 / th[-1]
        x, y = base - np.cumsum(np.sin(th)) * ds, ye - np.cumsum(np.cos(th)) * ds
        self.s = np.concatenate([-s[::-1], [down]])
        self.x = np.concatenate([x[::-1], [base]])
        self.y = np.concatenate([y[::-1], [ye + down]])
        self.th = np.concatenate([th[::-1], [0.0]])
        self.bend = ln + ramp                                   # длина изогнутого участка

    def at(self, s):
        return float(np.interp(s, self.s, self.x)), float(np.interp(s, self.s, self.y)), float(np.interp(s, self.s, self.th))

    def by_y(self, y):
        """(x, наклон, s) там, где ось проходит высоту y."""
        return np.interp(y, self.y, self.x), np.interp(y, self.y, self.th), np.interp(y, self.y, self.s)


def put(poly, x, y, th):
    """Контур зубчика на место: поворот вместе с тесьмой."""
    c, s = math.cos(th), math.sin(th)
    return np.stack([x + poly[:, 0] * c + poly[:, 1] * s, y - poly[:, 0] * s + poly[:, 1] * c], 1)


def mirror(poly):
    return poly * [-1, 1] + [W, 0]


def dense(p, step=2.0):
    out = []
    for a, b in zip(p, np.roll(p, -1, 0)):
        k = max(1, int(np.hypot(*(b - a)) / step))
        out.append(a + (b - a) * (np.arange(k)[:, None] / k))
    return np.concatenate(out)


PATH = Path_()


# ---------- бегунок ----------
def smooth_line(pts, k=8):
    """Кривая Катмулла — Рома через точки."""
    p = np.array(pts, dtype=float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        for t in np.arange(k) / k:
            a, b, c, d = p[i - 1:i + 3]
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [p[-2]])


def _shapes():
    ys = np.linspace(TOP - 90, BOTTOM + 60, 60)
    x, th, _ = PATH.by_y(ys)
    inner = np.stack([x - 6.0 * np.cos(th) - 0 * ys, ys + 6.0 * np.sin(th)], 1)       # внутренняя стенка: 6 px от основания ряда
    # внешний контур: плечи сверху, талия, низ — как у бегунка на z02
    def wall(y):
        return float(np.interp(y, inner[:, 1], inner[:, 0]))
    left = [(540, TOP - 6), (470, TOP - 3), (390, TOP + 8), (wall(TOP + 40) - 18, TOP + 32), (wall(TOP + 95) - 40, TOP + 92),
            (wall(TOP + 170) - 42, TOP + 168), (wall(TOP + 250) - 38, TOP + 250), (wall(TOP + 340) - 35, TOP + 340),
            (wall(TOP + 440) - 34, TOP + 440), (wall(BOTTOM - 36) - 34, BOTTOM - 40), (wall(BOTTOM) - 16, BOTTOM - 7), (wall(BOTTOM) + 14, BOTTOM), (540, BOTTOM)]
    c = smooth_line(left)
    outer = np.vstack([c, mirror(c)[::-1][1:-1]])
    lane = np.vstack([inner, mirror(inner)[::-1]])
    # клин: на 7 px уже, чем проход между концами зубчиков
    dp = dense(TOOTH)
    pts = np.concatenate([put(dp, *PATH.at((k + f / 48) * P)) for f in range(48) for k in range(-6, 2)])
    wy = np.arange(TOP + 6, 1100, 8.0)
    half = []
    for y in wy:
        m = np.abs(pts[:, 1] - y) < 9
        half.append(540 - pts[m, 0].max() - 7.0 if m.any() else -1)
    half = np.array(half)
    keep = half > 9
    wy, half = wy[keep], half[keep]
    nose = [(540 - 9 * math.cos(q), wy[-1] + 4 + 9 * math.sin(q)) for q in np.linspace(0.2, math.pi / 2, 6)]
    r = 16.0                                                     # скруглить верхние углы
    half[0], half[1] = min(half[0], half[2]) - r * 0.8, min(half[1], half[2]) - r * 0.25
    side = np.array([(540 - h, y) for h, y in zip(half, wy)] + nose)
    wedge = np.vstack([side, mirror(side)[::-1][1:]])
    return inner, outer, lane, wedge


INNER, OUTER, LANE, WEDGE = _shapes()


def check(phases=32):
    """Наименьшие зазоры (px) по всем фазам: зубчик — зубчик, зубчик — клин, зубчик — стенка; и ход бугорка относительно зазора."""
    dp = dense(TOOTH)
    tooth, wedge, wall = 1e9, 1e9, 1e9
    for f in range(phases):
        ph = f / phases
        left = [((k + ph) * P, PATH.at((k + ph) * P)) for k in range(-6, 3)]
        right = [((k + ph + 0.5) * P, PATH.at((k + ph + 0.5) * P)) for k in range(-7, 3)]
        for i, (s, at) in enumerate(left):
            a = put(dp, *at)
            for s2, at2 in right:
                if abs(s - s2) < 1.3 * P:
                    tooth = min(tooth, -float(signed(a[:, 0], a[:, 1], mirror(put(TOOTH, *at2))).max()))
            if i:
                tooth = min(tooth, -float(signed(a[:, 0], a[:, 1], put(TOOTH, *left[i - 1][1])).max()))
            wedge = min(wedge, -float(signed(a[:, 0], a[:, 1], WEDGE).max()))
            m = (a[:, 1] > TOP) & (a[:, 1] < BOTTOM)
            if m.any():
                wall = min(wall, float(signed(a[m, 0], a[m, 1], LANE).min()))
    s = PATH.at
    gap = lambda p0: float(np.hypot(*(np.array(tip_of(s(p0 - P), 31.5)) - tip_of(s(p0), -31.5))))      # noqa: E731
    return {"зубчик—зубчик": round(tooth, 2), "зубчик—клин": round(wedge, 2), "зубчик—стенка": round(wall, 2),
            "зазор между головками одного ряда, прямо": round(gap(3 * P), 1), "то же на изгибе": round(max(gap(-q) for q in range(0, 300, 10)), 1),
            "нужно соседнему (головка + бугорок)": 63 + 15}


def tip_of(at, y, x=92.0):
    """Точка зубчика (x, y) в мире для положения at."""
    return tuple(put(np.array([[x, y]]), *at)[0])


# ---------- латунь: цвет по расстоянию до края и направлению фаски, снято с зубчика z06 ----------
def gauss(a, sigma):
    """Гауссово размытие массива float32 без потери точности."""
    r = max(int(sigma * 2.6), 1)
    k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * sigma * sigma)).astype(np.float32)
    k /= k.sum()
    out = np.pad(a, ((r, r), (0, 0)), "edge")
    out = sum(k[i] * out[i:i + a.shape[0]] for i in range(2 * r + 1))
    out = np.pad(out, ((0, 0), (r, r)), "edge")
    return sum(k[i] * out[:, i:i + a.shape[1]] for i in range(2 * r + 1))


class Brass:
    DIST = 22

    def __init__(self, z06):
        u = 3
        x0, y0, x1, y1 = 436, 834, 586, 956
        crop = Image.fromarray(z06[y0:y1, x0:x1])
        big = np.asarray(crop.resize((crop.width * u, crop.height * u), Image.LANCZOS), dtype=np.float32)
        poly = self.picture_outline(z06)
        gx, gy = np.meshgrid((np.arange(big.shape[1]) + 0.5) / u + x0 - 0.5, (np.arange(big.shape[0]) + 0.5) / u + y0 - 0.5)
        d = signed(gx - BASE, gy - 893.6, poly)
        ang = self.angle(d)
        self.bins = 32
        lut = np.zeros((self.bins, self.DIST + 1, 3))
        cnt = np.zeros((self.bins, self.DIST + 1))
        m = (d > 0.3) & (d < self.DIST + 0.5)
        ia = np.round((ang[m] / (2 * math.pi) * self.bins)).astype(int) % self.bins
        idd = np.clip(np.round(d[m]).astype(int), 0, self.DIST)
        np.add.at(lut, (ia, idd), big[m])
        np.add.at(cnt, (ia, idd), 1)
        flat = big[(d > 24)].mean(0) if (d > 24).any() else big[d > 18].mean(0)
        w = cnt[..., None]
        # сгладить по углу (соседние углы) и заполнить пустые ячейки
        acc, acw = np.zeros_like(lut), np.zeros_like(w)
        for k in range(-6, 7):
            g = math.exp(-k * k / 6.0)
            acc += np.roll(lut, k, 0) * g
            acw += np.roll(w, k, 0) * g
        lut = np.where(acw > 0.5, acc / np.maximum(acw, 1e-6), flat)
        fade = np.clip((np.arange(self.DIST + 1) - 13) / 7.0, 0, 1)[None, :, None]
        self.lut = (lut * (1 - fade) + flat * fade).astype(np.float32)
        self.flat = flat.astype(np.float32)

    @staticmethod
    def picture_outline(z06):
        """Контур зубчика на самой картинке — без бугорка и ямки."""
        return outline(body=49.5, head=32.5, tip=125.0, bump=None, dent=None)

    @staticmethod
    def angle(d):
        gy, gx = np.gradient(d)
        return np.arctan2(-gy, -gx) % (2 * math.pi)             # куда смотрит фаска (наружу)

    def shade(self, d, scale=1.0, soft=0.0):
        """Поле расстояний → цвет латуни (float32 H×W×3). scale — ширина фаски относительно зубчика;
        soft — на сколько пикселей поля сгладить изломы фаски в углах."""
        ang = self.angle(gauss(d, soft) if soft else d)
        fa = ang / (2 * math.pi) * self.bins
        a0 = np.floor(fa).astype(int)
        ta = (fa - a0)[..., None].astype(np.float32)
        q = np.clip(d / scale, 0, self.DIST - 0.001)
        d0 = np.floor(q).astype(int)
        td = (q - d0)[..., None].astype(np.float32)
        L, b = self.lut, self.bins
        top = L[a0 % b, d0] * (1 - td) + L[a0 % b, d0 + 1] * td
        bot = L[(a0 + 1) % b, d0] * (1 - td) + L[(a0 + 1) % b, d0 + 1] * td
        return top * (1 - ta) + bot * ta


def rgba(rgb, alpha):
    return Image.fromarray(np.dstack([np.clip(rgb + 0.5, 0, 255), np.clip(alpha * 255 + 0.5, 0, 255)]).astype(np.uint8), "RGBA")


def lerp(a, b, t):
    return a + (b - a) * t


def blur_f(a, r):
    """Размытие одноканального float32 0…1."""
    return np.asarray(Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), dtype=np.float32) / 255


# ---------- сцена ----------
class Scene:
    """Вся молния: ткань, зубчики, бегунок. render(фаза, камера…) → кадр uint8.

    Фаза — сколько зубчиков каждого ряда уже прошло сквозь бегунок; растёт — застёгиваем, падает — расстёгиваем."""
    SPR = (1.0, 1.5, 2.25, 3.2)         # во сколько раз крупнее мира заготовлены зубчики
    PAD = 10

    def __init__(self, frames, cover=True):
        frames = Path(frames)
        self.z06 = np.asarray(Image.open(frames / "z06-closed.png").convert("RGB"))
        self.brass = Brass(self.z06)
        self._teeth()
        self._fabric()
        self._slider(frames)

    # --- зубчик
    def _teeth(self):
        self.sprite = {}
        pad = self.PAD
        x0, y0, x1, y1 = -pad, -52 - pad, 126 + pad, 50 + pad
        self.spr_box = (x0, y0)
        rng = np.random.default_rng(4)
        for k in self.SPR:
            w, h = int(round((x1 - x0) * k)), int(round((y1 - y0) * k))
            gx, gy = np.meshgrid((np.arange(w) + 0.5) / k + x0, (np.arange(h) + 0.5) / k + y0)
            d = signed(gx, gy, TOOTH)
            col = self.brass.shade(np.maximum(d, 0), soft=2.6 * k)
            grain = rng.standard_normal((h, w)).astype(np.float32)           # тонкая матовость вдоль зубчика
            grain = np.asarray(Image.fromarray(grain).resize((max(w // 9, 1), h), Image.BOX).resize((w, h), Image.BICUBIC))
            col *= (1 + 0.03 * grain / max(float(grain.std()), 1e-6) * np.clip(d / 8, 0, 1))[..., None]
            a = np.clip(d * k + 0.5, 0, 1)
            hot = np.clip(col * np.array([1.12, 1.22, 1.55]) + np.array([34, 44, 30]), 0, 255)
            cold = rgba(col, a)
            hot = rgba(hot, a)
            self.sprite[k] = {(0, 0): cold, (0, 1): hot, (1, 0): cold.transpose(Image.FLIP_LEFT_RIGHT), (1, 1): hot.transpose(Image.FLIP_LEFT_RIGHT)}

    # --- ткань: где в картинке z06 лежит каждая точка мира
    def _fabric(self):
        z = self.z06.astype(np.float32)
        n, m = int(round(T)), 1920 - int(round(T))                 # бесшовный кусок по вертикали
        tile = z[:n].copy()
        t = np.linspace(0, 1, m)[:, None, None]
        tile[:m] = z[n:n + m] * (1 - t) + z[:m] * t
        self.tile = tile
        self.tn = n
        rows = np.arange(Y0, Y1, dtype=np.float32)
        xs = np.arange(W // 2, dtype=np.float32) + 0.5
        yy = np.repeat(rows[:, None], len(xs), 1)
        yc = yy.copy()                                             # точка оси, от которой отсчитана эта точка ткани
        D0 = 170.0                                                 # дальше этого ткань не заворачивается — иначе складка
        for _ in range(26):
            x, th, s = PATH.by_y(yc)
            d = (x - xs[None, :]) / np.maximum(np.cos(th), 0.3)
            reach = np.where(d > 0, D0 * (1 - np.exp(-np.maximum(d, 0) / D0)), d)
            yc += 0.6 * (yy - reach * np.sin(th) - yc)
        x, th, s = PATH.by_y(yc)
        d = (x - xs[None, :]) / np.cos(th)
        self.fs = s.astype(np.float32)                             # длина вдоль тесьмы
        d = d.astype(np.float32)
        under = np.clip(-d, 0, None)
        tri = np.abs((under + 30) % 60 - 30)                       # под зубчиками — та же тесьма
        self.fx = np.clip(np.where(d >= 0, BASE - d, BASE - 1 - tri), 0, BASE - 1).astype(np.float32)
        self.tape = np.clip(d + TAPE + 0.5, 0, 1)                  # где есть тесьма
        edge = np.clip(1 - np.abs(d + 4) / 9, 0, 1) * (d < 5)
        shade = np.where(d < 0, 0.66, 1.0) * (1 - 0.35 * np.clip(1 - np.abs(d) / 5, 0, 1)) * (1 - 0.25 * np.clip((-d - TAPE + 12) / 12, 0, 1))
        # мягкие складки расходятся от бегунка
        r = np.hypot((xs[None, :] - 540) / 1.3, yy - 940)
        q = (yy - 940) * 0.9 + (540 - xs[None, :]) * 0.62
        folds = np.sin(q / 88.0) * 0.6 + np.sin(q / 47.0 + 1.3) * 0.4
        shade = shade * (1 + 0.13 * folds * np.exp(-np.maximum(r - 180, 0) / 520) * np.clip((d - 70) / 90, 0, 1))
        self.shade = (shade * (1 - 0.0 * edge)).astype(np.float32)
        far = np.clip((-d - TAPE) / 60, 0, 1)                      # тень от тесьмы на подкладке
        self.inner_shade = (0.20 + 0.22 * far).astype(np.float32)
        fx = (np.arange(W) + 0.5 - 120) * 0.45                     # подкладка: ткань вдвое крупнее, стыки плитки спрятаны под тесьмой
        self.ix = (379 - np.abs(fx % 758 - 379)).astype(np.float32)

    # --- бегунок
    def _slider(self, frames):
        k = 2
        bx0, by0, bx1, by1 = 200, int(TOP) - 40, 880, int(BOTTOM) + 50
        self.sl_box = (bx0, by0, k)
        w, h = bx1 - bx0, by1 - by0
        gx, gy = np.meshgrid(np.arange(w) + bx0 + 0.5, np.arange(h) + by0 + 0.5)
        half = gx[:, :w // 2], gy[:, :w // 2]                      # симметрия: считаем половину

        def field(poly):
            d = signed(*half, poly)
            d = np.hstack([d, d[:, ::-1]])
            return np.asarray(Image.fromarray(d.astype(np.float32)).resize((w * k, h * k), Image.BICUBIC))

        out, lane, wedge = field(OUTER), field(LANE), field(WEDGE)
        walls = np.minimum(out, -lane)
        aa = lambda d: np.clip(d * k + 0.5, 0, 1)                   # noqa: E731
        a_wall, a_wedge = aa(walls), aa(wedge)
        col = self.brass.shade(np.maximum(walls, 0), 1.0, 5 * k) * (1 - a_wedge[..., None]) + self.brass.shade(np.maximum(wedge, 0), 1.7, 9 * k) * a_wedge[..., None]
        yy = (np.arange(h * k) / k + by0)[:, None]
        light = 1.10 - 0.20 * np.clip((yy - TOP) / (BOTTOM - TOP), 0, 1)     # сверху светлее
        solid = np.maximum(a_wall, a_wedge)
        self.solid = rgba(col * light[..., None], solid)
        self.wedge_hot = rgba(np.clip(self.brass.shade(np.maximum(wedge, 0), 1.7, 9 * k) * [1.15, 1.25, 1.6] + [40, 50, 36], 0, 255), a_wedge)
        sh = blur_f(solid, 9 * k)
        sh = np.roll(sh, 5 * k, 0) * 0.75
        self.solid_shadow = rgba(np.zeros((h * k, w * k, 3)) + [10, 12, 14], sh)
        # дно бегунка: тёмная бронза, идёт в слой ткани
        fl = aa(out)[::k, ::k]
        inner = np.clip(np.minimum(out, 60)[::k, ::k] / 60, 0, 1)
        floor = np.array([118, 80, 38], dtype=np.float32) * (0.62 + 0.5 * inner[..., None]) * (1.12 - 0.3 * np.clip((gy - TOP) / 560, 0, 1))[..., None]
        self.floor_a = np.zeros((Y1 - Y0, W), dtype=np.float32)
        self.floor_c = (by0 - Y0, by1 - Y0, bx0, bx1, floor.astype(np.float32))
        self.floor_a[by0 - Y0:by1 - Y0, bx0:bx1] = fl
        halo = blur_f(aa(out), 16 * k)
        self.out_shadow = rgba(np.zeros((h * k, w * k, 3)) + [4, 14, 16], np.roll(halo, 8 * k, 0) * 0.62)
        # крышка: бегунок с z02, растянутый построчно под наш контур
        z02 = np.asarray(Image.open(frames / "z02-macro-slider.png").convert("RGB")).astype(np.float32)
        sy0, sy1 = 919.0, 1236.0
        g = z02[..., 0] - z02[..., 2]
        rows = np.arange(h * k) / k + by0 + 0.25
        sy = sy0 + (rows - (TOP - 6)) / (BOTTOM - TOP + 6) * (sy1 - sy0)
        cover = np.zeros((h * k, w * k, 3), dtype=np.float32)
        prev = None
        xs = np.arange(w * k) / k + bx0 + 0.25
        for j, v in enumerate(sy):
            v = min(max(v, sy0 + 1.0), sy1 - 1.0)
            i = int(v)
            f = v - i
            row = z02[i] * (1 - f) + z02[i + 1] * f
            br = np.flatnonzero(g[int(round(v)), 380:700] > 40) + 380
            if len(br) > 20:
                prev = (br[0] + 2.0, br[-1] - 2.0)
            on = np.flatnonzero(out[j] > 0)
            if len(on) < 2:
                continue
            a, b = xs[on[0]], xs[on[-1]]
            c = 540.5
            # середина (выпуклая полоса 481…601) растягивается меньше краёв
            u = np.where(xs < 540, c - np.interp(540 - xs, [0, 108, 540 - a], [0, c - 481, c - prev[0]]),
                         c + np.interp(xs - 540, [0, 108, b - 540], [0, 601 - c, prev[1] - c]))
            iu = np.clip(u.astype(int), 0, W - 2)
            fu = (u - iu)[:, None]
            cover[j] = row[iu] * (1 - fu) + row[iu + 1] * fu
        rim = np.clip(1 - np.maximum(out, 0) / 5, 0, 1)[..., None]
        cover = cover * (1 - 0.35 * rim)
        self.cover = rgba(cover, aa(out))

    # --- рисование
    def fabric(self, ya, yb, phase):
        """Строки мира ya…yb (целые): ткань с тесьмой и дном бегунка."""
        a, b = ya - Y0, yb - Y0
        fs, fx = self.fs[a:b], self.fx[a:b]
        v = (fs - phase * P) % T
        v = v * (self.tn / T)
        i = v.astype(np.int32) % self.tn
        f = (v - np.floor(v))[..., None]
        xi = fx.astype(np.int32)
        j = np.where(i + 1 >= self.tn, 0, i + 1)
        flat = self.tile.reshape(-1, 3)
        left = flat[i * W + xi] * (1 - f) + flat[j * W + xi] * f
        xr = W - 1 - xi
        right = flat[i * W + xr] * (1 - f) + flat[j * W + xr] * f
        sh = self.shade[a:b][..., None]
        left *= sh
        right *= sh
        out = np.empty((b - a, W, 3), dtype=np.float32)
        # подкладка видна только там, где нет тесьмы
        tp = self.tape[a:b]
        rows = np.arange(ya, yb, dtype=np.float32) - phase * P
        vi = rows % T * (self.tn / T)
        i0 = vi.astype(np.int32) % self.tn
        f0 = (vi - np.floor(vi))[:, None, None]
        ix = self.ix.astype(np.int32)
        lin = self.tile[i0][:, ix] * (1 - f0) + self.tile[(i0 + 1) % self.tn][:, ix] * f0
        ish = self.inner_shade[a:b]
        lin *= np.hstack([ish, ish[:, ::-1]])[..., None]
        full = lin
        r0, r1, c0, c1, col = self.floor_c
        u0, u1 = max(r0, a), min(r1, b)
        if u0 < u1:
            fa = self.floor_a[u0:u1, c0:c1][..., None]
            part = full[u0 - a:u1 - a, c0:c1]
            part += (col[u0 - r0:u1 - r0] - part) * fa
        t = tp[..., None]
        out[:, :W // 2] = full[:, :W // 2] + (left - full[:, :W // 2]) * t
        out[:, W // 2:] = full[:, W // 2:] + (right[:, ::-1] - full[:, W // 2:]) * t[:, ::-1]
        return out

    def teeth(self, phase, ya, yb):
        """Какие зубчики видны между строками ya…yb: [(сторона, номер, s, положение)]. Номер закреплён за зубчиком."""
        out = []
        sa, sb = float(PATH.by_y(ya - 90)[2]), float(PATH.by_y(yb + 90)[2])
        for side in (0, 1):
            off = 0.5 * side
            for k in range(math.ceil(sa / P - phase - off), math.floor(sb / P - phase - off) + 1):
                s = (k + off + phase) * P
                out.append((side, k, s, PATH.at(s)))
        return out

    def render(self, phase, cam=(540.0, 960.0, 1.0), cover=0.0, slider=True, hot=None, wedge=0.0, pull=0.0, under=None, decor=None, mask=None):
        """cam = (cx, cy, zoom) в мире; cover — непрозрачность крышки 0…1 (или маска кадра H×W через mask: 1 — крышка видна);
        hot — {(сторона, номер): 0…1} подсветка зубчиков; wedge — подсветка клина; pull — px, на которые тянут половины врозь;
        decor(pil, to) — рисование поверх зубчиков, under(pil, to) — под ними; to(x, y) переводит точку мира в кадр."""
        cx, cy, z = cam
        hw, hh = W / 2 / z, H / 2 / z
        cx = min(max(cx, hw), W - hw)
        ya, yb = int(math.floor(cy - hh)) - 2, int(math.ceil(cy + hh)) + 2
        bg = np.clip(self.fabric(ya, yb, phase) + 0.5, 0, 255).astype(np.uint8)
        im = Image.fromarray(bg).resize((W, H), Image.BICUBIC if z < 1.6 else Image.BICUBIC, box=(cx - hw, cy - hh - ya, cx + hw, cy + hh - ya))

        def to(x, y):
            return (x - cx + hw) * z, (y - cy + hh) * z

        if slider:
            self._stamp(im, self.out_shadow, to, z)
        vis = self.teeth(phase, cy - hh, cy + hh)
        # тени зубчиков
        q = 2
        sh = Image.new("L", (W // q, H // q), 0)
        dr = ImageDraw.Draw(sh)
        polys = {}
        for side, k, s, at in vis:
            p = put(TOOTH, *at)
            p = mirror(p) if side else p
            p = p + [pull * (1 if side else -1), 0]
            polys[(side, k)] = p
            dr.polygon([((x + 1 - cx + hw) * z / q, (y + 4 - cy + hh) * z / q) for x, y in p], fill=200)
        sh = sh.filter(ImageFilter.GaussianBlur(4.5 * z / q)).resize((W, H), Image.BILINEAR)
        im.paste((6, 16, 18), (0, 0, W, H), sh)
        if under:
            under(im, to)
        size = next((k for k in self.SPR if k >= z * 0.98), self.SPR[-1])
        for side, k, s, at in vis:
            h = 0.0 if not hot else hot.get((side, k), 0.0)
            spr = self.sprite[size][(side, 0)]
            if h > 0:
                spr = Image.blend(spr, self.sprite[size][(side, 1)], min(h, 1.0))
            x, y, th = at
            self._tooth(im, spr, size, side, x - pull, y, th, to, z)
        if decor:
            decor(im, to, polys)
        if slider:
            self._stamp(im, self.solid_shadow, to, z)
            self._stamp(im, self.solid, to, z)
            if wedge > 0:
                self._stamp(im, self.wedge_hot, to, z, wedge)
            if cover > 0:
                self._stamp(im, self.cover, to, z, cover, mask)
        return np.asarray(im)

    def _tooth(self, im, spr, k, side, x, y, th, to, z):
        """Кладёт зубчик: поворот вокруг основания, дробные координаты."""
        x0, y0 = self.spr_box
        w, h = spr.width / k, spr.height / k
        c, s = math.cos(th), math.sin(th)
        corners = [(x + a * c + b * s, y - a * s + b * c) for a in (x0, x0 + w) for b in (y0, y0 + h)]
        if side:
            corners = [(W - a, b) for a, b in corners]
        pts = [to(*p) for p in corners]
        bx0, by0 = math.floor(min(p[0] for p in pts)), math.floor(min(p[1] for p in pts))
        bx1, by1 = math.ceil(max(p[0] for p in pts)), math.ceil(max(p[1] for p in pts))
        bw, bh = bx1 - bx0, by1 - by0
        if bx1 <= 0 or by1 <= 0 or bx0 >= W or by0 >= H:
            return
        ox, oy = to(W - x if side else x, y)                        # основание в кадре
        # обратное отображение: пиксель кадра → пиксель спрайта
        g = k / z
        if not side:
            A = (c * g, -s * g, 0, s * g, c * g, 0)
            u0, v0 = -x0 * k, -y0 * k
        else:
            A = (c * g, s * g, 0, -s * g, c * g, 0)
            u0, v0 = spr.width + x0 * k, -y0 * k
        dx, dy = bx0 - ox, by0 - oy
        coef = (A[0], A[1], A[0] * dx + A[1] * dy + u0, A[3], A[4], A[3] * dx + A[4] * dy + v0)
        part = spr.transform((bw, bh), Image.AFFINE, coef, Image.BICUBIC)
        im.paste(part.convert("RGB"), (bx0, by0), part.getchannel("A"))

    def _stamp(self, im, layer, to, z, alpha=1.0, mask=None):
        """Слой бегунка (мир, вдвое крупнее) — в кадр."""
        x0, y0, k = self.sl_box
        px, py = to(x0, y0)
        w, h = layer.width / k * z, layer.height / k * z
        bx0, by0, bx1, by1 = max(math.floor(px), 0), max(math.floor(py), 0), min(math.ceil(px + w), W), min(math.ceil(py + h), H)
        if bx0 >= bx1 or by0 >= by1:
            return
        box = ((bx0 - px) * k / z, (by0 - py) * k / z, (bx1 - px) * k / z, (by1 - py) * k / z)
        box = (max(box[0], 0), max(box[1], 0), min(box[2], layer.width), min(box[3], layer.height))
        part = layer.resize((bx1 - bx0, by1 - by0), Image.BILINEAR, box=box)
        a = part.getchannel("A")
        if alpha < 1 or mask is not None:
            arr = np.asarray(a, dtype=np.float32) * alpha
            if mask is not None:
                arr = arr * mask[by0:by1, bx0:bx1]
            a = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        im.paste(part.convert("RGB"), (bx0, by0), a)
