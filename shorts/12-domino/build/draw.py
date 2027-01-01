#!/usr/bin/env python3
"""Всё, что в выпуске «Домино» рисуется кодом. Локально и бесплатно: numpy, Pillow, ffmpeg.

    python3 -I shorts/12-domino/build/draw.py <папка картинок> <папка клипов> --times <times.json> [--suffix=-en] [--half] [клипы…]
    python3 -I shorts/12-domino/build/draw.py <картинки> <папка> --times … --stills boom:0.2,0.9,1.4      # отдельные кадры в jpg

Клипы (1080×1920, 24 к/с, без звука; букв нет, из знаков только «×1½» и номер костяшки):
  hook    d02 → d04     палец тянется к крохе → отъезд вдоль ряда ×1,5 до гиганта над героем
  tap     d01, d02      герой целится; крупно: контур ногтя надевается на кроху — она меньше; толчок, «тук»
  chain   d03b          настоящее падение в профиль; «×1½»; стоп-время: «подняли» = контур встаёт с пола и наливается светом;
                        шестая падает и отдаёт свет седьмой
  boom    d04, d04b     ряд докатывается до гиганта, зал достроен вправо — он падает целиком; пыль, ветер, герой d04b
  city    d05           22…29: каждая следующая ×1,5, двадцать девятая — ростом с башню; линия уровня
  only    d01 → d01b    тот самый толчок, невинное лицо
  friend  d06           друг разводит руками, пыль оседает
  final   d06b → d02    друг тужится, плита ни с места; камера ныряет к крохе на полу = первый кадр ролика (петля)
Времена — секунды от начала клипа, их считает times.py по словам голоса.
"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import plates as P  # noqa: E402
import scene as S  # noqa: E402
from fx import core  # noqa: E402

FPS = S.FPS
SPARE = 12
YEL, WHT = core.YELLOW, (255, 255, 255)

T = {       # времена по умолчанию (≈ 2,6 слова/с); настоящие приходят из times-<язык>.json
    "hook": {"sec": 2.95, "go": 1.2, "land": 2.15},
    "tap": {"sec": 3.3, "macro": 1.75, "nail": 1.95, "push": 2.62, "hit": 2.9},
    "chain": {"sec": 9.35, "h1": -0.66, "h2": -0.4, "tag": 0.6, "h3": 0.75, "h4": 1.85, "h5": 2.95, "h6": 3.85, "glow": 4.9, "lift": 6.1, "up": 6.9,
              "fall": 7.3, "h7": 8.5},
    "boom": {"sec": 3.2, "a": 0.3, "hits": [0.62, 0.9, 1.12], "boom": 1.85, "push": 2.2},
    "city": {"sec": 2.9, "first": 0.1, "last": 1.15, "line": 1.5},
    "only": {"sec": 2.3, "tap": 0.75},
    "friend": {"sec": 1.8, "acc": [0.2, 0.7, 1.1]},
    "final": {"sec": 2.6, "heave": [0.1, 0.75], "dive": 1.35},
}
ORDER = list(T)


# ---------- общее ----------
class Ctx:
    """Картинки и подложки готовятся один раз, когда впервые понадобились."""

    def __init__(self, frames):
        self.f = frames
        self._c = {}

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        if name not in self._c:
            self._c[name] = getattr(self, "mk_" + name)()
        return self._c[name]

    def mk_hall(self):
        return P.Hall(self.f)

    def mk_macro(self):
        return P.Macro(self.f)

    def mk_prof(self):
        return P.profile_plate(self.f)

    def mk_brick(self):
        return P.profile_sprite(self.f)

    def mk_city(self):
        return P.City(self.f)


def dot_layer(px=64):
    return S.tint(S.blob(px, 1.3), (255, 246, 225))


DOT = dot_layer()


class Motes:
    """Пылинки в свете окон: медленно плывут; положение — функция времени ролика."""

    def __init__(self, n, seed, box, r=(2.0, 4.5)):
        rng = np.random.default_rng(seed)
        x0, y0, x1, y1 = box
        self.p = [(rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(*r), rng.uniform(-14, 14), rng.uniform(-12, 4), rng.uniform(0, 6.28), rng.uniform(0.25, 0.6))
                  for _ in range(n)]

    def draw(self, frame, cam, t, alpha=1.0):
        for x, y, r, vx, vy, ph, o in self.p:
            tw = 0.55 + 0.45 * math.sin(ph + t * 2.1)
            S.put(frame, DOT, S.centered(x + vx * t + 6 * math.sin(ph + t), y + vy * t, r * 2, DOT), cam, o * tw * alpha, add=True)
        return frame


def shadow(frame, cam, row, i, th, strength=0.5):
    """Тень на полу под костяшкой: тянется за её проекцией."""
    q = row.corners(i, th)
    xr, yb, w, h = row.b[i]
    x0, x1 = q[:, 0].min(), q[:, 0].max()
    k = math.sin(th)
    hh = w * 0.34 * (1 - 0.35 * k)
    S.put(frame, S.SHADOW, S.at(x0 - w * 0.22, yb - hh * 0.42, (x1 - x0) + w * 0.44, hh, S.SHADOW), cam, strength)


_VIG = {}


def vignette(k=0.26):
    """Мягкое затемнение к углам экрана."""
    w, h = S.size()
    if (w, h) not in _VIG:
        x, y = (np.arange(w) / w - 0.5)[None, :] * 1.1, (np.arange(h) / h - 0.5)[:, None] * 1.25
        _VIG[w, h] = (1 - k * S.smooth((np.sqrt(x * x + y * y) - 0.25) / 0.6))[..., None].astype(np.float32)
    return _VIG[w, h]


def label(parts, size):
    return S.Sprite(core.text(parts, size))


_LAB = {}


def lab(parts, size):
    key = (str(parts), size)
    if key not in _LAB:
        _LAB[key] = label(parts, size)
    return _LAB[key]


def put_screen(frame, sp, x, y, px_h, alpha=1.0, rot=0.0):
    """Спрайт центром в точку экрана (x, y), высотой px_h экранных пикселей."""
    return S.put(frame, sp, S.centered(x, y, px_h, sp, rot), (S.W / 2, S.H / 2, 1.0), alpha)


def pop(t, t0, t1=None, rise=0.22):
    """(масштаб, прозрачность) для всплывающего знака: подскок и короткое угасание."""
    if t < t0 or (t1 is not None and t > t1 + 0.18):
        return 0.0, 0.0
    a = (t - t0) / rise
    s = float(core.overshoot(a)) if a < 1 else 1.0
    o = min(a * 2.5, 1.0) * (1 - S.clamp01((t - t1) / 0.18) if t1 is not None else 1)
    return max(s, 0.05), o


def strokes(frame, cam, shapes, alpha=1.0):
    """Тонкие линии поверх кадра с подсглаживанием. shapes: ("line", [(x, y), …], цвет, толщина экрана, dash) |
    ("dot", (x, y), радиус экрана, цвет) | ("poly", [(x, y), …], цвет заливки RGBA). Координаты — мировые."""
    if alpha <= 0.01:
        return frame
    k = 2
    w, h = S.size()
    pts = [S.to_screen(cam, x, y) for s in shapes for x, y in (s[1] if s[0] in ("line", "poly") else [s[1]])]
    m = 30 * S.SC
    x0, x1 = max(int(min(p[0] for p in pts) - m), 0), min(int(max(p[0] for p in pts) + m), w)
    y0, y1 = max(int(min(p[1] for p in pts) - m), 0), min(int(max(p[1] for p in pts) + m), h)
    if x0 >= x1 or y0 >= y1:
        return frame
    lay = Image.new("RGBA", ((x1 - x0) * k, (y1 - y0) * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    tr = lambda p: ((S.to_screen(cam, *p)[0] - x0) * k, (S.to_screen(cam, *p)[1] - y0) * k)  # noqa: E731
    for s in shapes:
        if s[0] == "poly":
            d.polygon([tr(p) for p in s[1]], fill=s[2])
        elif s[0] == "dot":
            (x, y), r = tr(s[1]), s[2] * S.SC * k
            d.ellipse([x - r * 1.35, y - r * 1.35, x + r * 1.35, y + r * 1.35], fill=(20, 18, 16, 170))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(*s[3], 255))
        else:
            q, col, wd, dash = [tr(p) for p in s[1]], s[2], s[3] * S.SC * k, s[4] * S.SC * k if len(s) > 4 and s[4] else 0
            segs = [q] if not dash else dashes(q, dash)
            for dark in (True, False):
                for g in segs:
                    d.line(g, fill=(20, 18, 16, 150) if dark else (*col, 255), width=max(1, round(wd + (4 * S.SC * k if dark else 0))), joint="curve")
    arr = np.asarray(lay.resize((x1 - x0, y1 - y0), Image.LANCZOS), dtype=np.float32)
    a = arr[..., 3:4] / 255 * alpha
    part = frame[y0:y1, x0:x1].astype(np.float32)
    frame[y0:y1, x0:x1] = np.clip(part + (arr[..., :3] - part) * a + 0.5, 0, 255).astype(np.uint8)
    return frame


def dashes(q, step):
    """Ломаная → штрихи длиной step с такими же промежутками."""
    out, cur, on, left = [], [q[0]], True, step
    for a, b in zip(q, q[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        pos = 0.0
        while L - pos > left:
            pos += left
            p = (a[0] + (b[0] - a[0]) * pos / L, a[1] + (b[1] - a[1]) * pos / L)
            if on:
                out.append(cur + [p])
            on, cur, left = not on, [p], step
        left -= L - pos
        cur.append(b)
    if on and len(cur) > 1:
        out.append(cur)
    return out


def arrow(p0, p1, col, wd, head):
    """Стрелка p0 → p1 (мир); head — длина наконечника в единицах мира."""
    a = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    w1 = (p1[0] - head * math.cos(a - 0.5), p1[1] - head * math.sin(a - 0.5))
    w2 = (p1[0] - head * math.cos(a + 0.5), p1[1] - head * math.sin(a + 0.5))
    return [("line", [p0, p1], col, wd), ("line", [w1, p1, w2], col, wd)]


class Sparks:
    """Искры удара: разлетаются из точки, падают, гаснут."""

    def __init__(self, n, seed, v=(200, 700), life=(0.25, 0.6), r=(4, 9), cone=(-2.9, 0.4)):
        rng = np.random.default_rng(seed)
        self.p = [(rng.uniform(*v), rng.uniform(*cone), rng.uniform(*life), rng.uniform(*r)) for _ in range(n)]

    def draw(self, frame, cam, x, y, age, scale=1.0, alpha=1.0):
        if age < 0:
            return frame
        for v, a, life, r in self.p:
            if age >= life:
                continue
            q = age / life
            d = (1 - math.exp(-4 * age)) / 4 * v * scale
            S.put(frame, S.WHITE_HOT, S.centered(x + d * math.cos(a), y + d * math.sin(a) + 260 * scale * age * age, r * 2.6 * scale * (1 - 0.5 * q), S.WHITE_HOT), cam,
                  (1 - q) * alpha, add=True)
        return frame


# ---------- ряд в зале: маленькие костяшки перед А ----------
SMALL_N = 10


def small_row(n=SMALL_N):
    """Костяшки меньше А, каждая в 1,5 раза ниже соседки справа; ряд идёт перед кроссовками героя."""
    out, right, h = [], P.D04[0][0], float(P.D04[0][3])
    for _ in range(n):
        h /= 1.5
        xr = right - 0.25 * h
        xl = xr - 0.42 * h
        out.append((xl, xr, 1368 + 26 * (1 - h / 201), h))
        right = xl
    return out[::-1]


def hall_bricks():
    return small_row() + [(x0, x1, yb, h) for x0, x1, yb, h in P.D04]


def draw_hall_row(frame, cam, row, th, hall, gain=None, lo=0):
    """Весь ряд зала под углами th. Маленькие — тот же спрайт, что у А, с собственным отблеском на полу."""
    n = row.n - 4
    for i in range(lo, row.n):
        xr, yb, w, h = row.b[i]
        if h * cam[2] < 1.2:
            continue
        if i < n:
            shadow(frame, cam, row, i, th[i], 0.55)
            if th[i] < 0.5:                               # отблеск на полу: перевёрнутая копия, тает книзу
                S.put(frame, hall.mirror, S.at(xr - w, yb, w, h * 1.3, hall.mirror), cam, 0.55 * (1 - th[i] / 0.5))
        elif th[i] > 0.01:
            shadow(frame, cam, row, i, th[i], 0.5)
    for i in range(lo, row.n):
        if row.b[i][3] * cam[2] < 0.8:
            continue
        sp = hall.sprites[max(i - n, 0)]
        k = 1 - 0.07 * math.sin(th[i])
        g = (k, k, k) if gain is None else tuple(k * c for c in gain)
        S.put(frame, sp, row.matrix(i, th[i], sp, 2), cam, 1.0, g)
    return frame


# ---------- 1. вопрос ----------
class Hook:
    """Макро: палец и кроха → отъезд вдоль ряда → гигант. Один мир: снимок макро лежит на полу зала маленькой вставкой."""
    TINY_SCREEN = (610, 1090, 78)                          # где и какой высоты кроха на экране в первом кадре (и в последнем кадре ролика)

    def __init__(self, c, t):
        self.c, self.t = c, t
        self.row = S.Row(hall_bricks())
        xr, yb, w, h = self.row.b[0]
        self.k = h / 52.0                                  # макро-пиксель в единицах зала
        self.o = (xr - w / 2 - 715 * self.k, yb - 1028 * self.k)
        sx, sy, sh = self.TINY_SCREEN
        z = sh / h
        self.c0 = (xr - w / 2 - (sx - 540) / z, yb - (sy - 960) / z, z)
        m = np.ones((S.H, S.W), np.float32)
        e = lambda n, a: np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / a, 0, 1)  # noqa: E731
        m = S.smooth(e(S.W, 300))[None, :] * S.smooth(e(S.H, 560))[:, None]
        self.base = S.Sprite(np.dstack([c.macro.plate, (m * 255).astype(np.uint8)]))
        self.solid = S.Sprite(np.dstack([c.macro.plate, np.full((S.H, S.W), 255, np.uint8)]))
        go, land = t["go"], t["land"]
        self.cam = S.CamPath([(0, *self.c0), (go, self.c0[0], self.c0[1], self.c0[2] * 1.06, "l"), (land, 540, 960, 1.0), (land + 1.2, 548, 975, 1.035, "l")])
        self.motes = Motes(26, 4, (380, 560, 1080, 1250))
        self.world = c.hall.world(c.hall.clean, (1, 1, 1, 1))

    def n(self, t):
        q = S.span(t, self.t["go"], self.t["land"])
        return 1 if not 0.08 < q < 0.97 else 8 if 0.2 < q < 0.9 else 4

    def hand_dx(self, t):
        """Палец: въезжает, примеривается, замирает у самой крохи."""
        q = float(S.out(S.span(t, -0.12, 0.62), 3))
        x = -330 * (1 - q)
        return x + 7 * math.sin(max(t - 0.62, 0) * 9.0) * math.exp(-max(t - 0.62, 0) * 1.5) * (t > 0.62)

    def draw(self, t):
        c, t_ = self.c, self.t
        cam = self.cam(t)
        z = cam[2]
        frame = self.world.view(cam)
        if z > 2.2:
            a = S.clamp01((z - 2.2) / 2.2)
            m = (self.k, 0, self.o[0], 0, self.k, self.o[1])
            full = S.clamp01((z / self.c0[2] - 0.86) / 0.12)      # пока снимок закрывает экран — целиком, дальше — с мягкими краями
            if full < 1:
                S.put(frame, self.base, m, cam, a)
            S.put(frame, self.solid, m, cam, a * full)
        th = np.zeros(self.row.n)
        la = t_["land"]
        if t > la - 0.06:                                  # гигант покачнулся от «приземления» камеры
            a = t - la + 0.06
            th[-1] = math.radians(1.1) * abs(math.sin(a * 7.5)) * math.exp(-a * 3.2)
        warm = S.smooth((z - 3) / 6)
        g = (1 + 0.14 * warm, 1 + 0.10 * warm, 1 + 0.08 * warm)
        if z > 2.2:
            x0, y0, w, h = c.macro.hand_at
            hx = self.hand_dx(t)
            S.put(frame, c.macro.hand_sprite, S.at(self.o[0] + (x0 + hx) * self.k, self.o[1] + y0 * self.k, w * self.k, h * self.k, c.macro.hand_sprite), cam,
                  S.clamp01((z - 2.2) / 2.2))
        draw_hall_row(frame, cam, self.row, th, c.hall, g)
        if t < t_["go"] + 0.3:                             # блик на крохе: вот она
            a = S.span(t, 0.5, 0.75) * (1 - S.span(t, 1.0, 1.35))
            xr, yb, w, h = self.row.b[0]
            S.put(frame, S.WARM, S.centered(xr - w / 2, yb - h / 2, h * 4.4, S.WARM), cam, 0.55 * a, add=True)
        self.motes.draw(frame, cam, t, S.clamp01((t - la + 0.3) / 0.3))
        return frame


# ---------- 2. толчок ----------
class Tap:
    """d01: герой целится. Потом макро: контур ногтя надевается на кроху, палец толкает, «тук» — и следующая пошла."""
    NAIL = (628, 929, 66, 38, math.radians(27))            # ноготь на d02: центр, длина, ширина, наклон

    def __init__(self, c, t):
        self.c, self.t = c, t
        self.a = P.load(c.f, "d01-tap")
        self.box = (0, 1080, 660, 1480)
        self.w = S.weight(self.box, poly=[(60, 1150), (200, 1140), (330, 1180), (470, 1290), (455, 1335), (330, 1330), (200, 1345), (90, 1330)], blur=16)
        self.head = (40, 600, 760, 1260)
        self.hw = S.weight(self.head, ellipse=(365, 930, 230, 215), blur=46)
        self.cam = S.CamPath([(0, 440, 1014, 1.2), (t["macro"] + 0.1, 455, 988, 1.28, "l")])
        bricks, x, h = [], 704.0, 52.0
        for _ in range(7):
            bricks.append((x, x + 0.42 * h, 1028, h))
            x += 0.42 * h + 0.25 * h
            h *= 1.5
        self.row = S.Row(bricks)
        self.mcam = S.CamPath([(t["macro"], 690, 955, 2.25), (t["push"], 694, 957, 2.35, "l"), (t["hit"] + 0.5, 742, 940, 2.0)])
        self.plate = S.Plate(c.macro.plate)
        self.sp = Sparks(9, 5, v=(60, 190), r=(2, 4))

    def n(self, t):
        return 3 if self.t["hit"] - 0.14 < t < self.t["hit"] + 0.04 else 1

    def draw(self, t):
        return self.face(t) if t < self.t["macro"] else self.close(t)

    def face(self, t):
        m = self.t["macro"]
        aim = math.radians(3.2) * math.sin(min(t / m, 1) * 2 * math.pi * 1.5) * S.smooth(t / 0.3)      # палец примеривается
        img = S.remap(self.a, *S.turn(self.box, (150, 1215), aim, self.w), self.box)
        nod = math.radians(0.8) * math.sin(t * 2.4)
        img = S.remap(img, *S.turn(self.head, (360, 1180), nod, self.hw), self.head)
        return S.Plate(img).view(self.cam(t))

    def close(self, t):
        t_, c = self.t, self.c
        cam = self.mcam(t)
        frame = self.plate.view(cam)
        push, hit = t_["push"], t_["hit"]
        touch = push + (hit - push) * 0.45
        back = -16 * S.smooth(S.span(t, push - 0.28, push))
        go = 52 * float(S.out(S.span(t, push, touch + 0.06), 2))
        dx = back * (1 - S.span(t, push, touch)) + go - 20 * S.smooth(S.span(t, hit + 0.02, hit + 0.3))
        th = self.row.angles(t, [touch, hit, hit + 0.42, hit + 0.95, hit + 1.6, hit + 2.4, hit + 3.3], hit + 5, kappa=1.7)[0]
        x0, y0, w, h = c.macro.hand_at
        S.put(frame, c.macro.hand_sprite, S.at(x0 + dx, y0, w, h, c.macro.hand_sprite), cam)
        for i in range(self.row.n):
            shadow(frame, cam, self.row, i, th[i], 0.5)
            xr, yb, w, h = self.row.b[i]
            S.put(frame, c.hall.mirror, S.at(xr - w, yb, w, h * 1.3, c.hall.mirror), cam, 0.6 * (1 - S.clamp01(th[i] / 0.5)))
        for i in range(self.row.n):
            S.put(frame, c.hall.sprites[0], self.row.matrix(i, th[i], c.hall.sprites[0], 2), cam, 1.0, (1.14, 1.10, 1.08))
        # контур ногтя перелетает на кроху и встаёт вокруг неё: она меньше ногтя
        n0 = t_["nail"]
        if n0 <= t < push + 0.05:
            nx, ny, nl, nw, na = self.NAIL
            q = float(S.smoother(S.span(t, n0 + 0.14, n0 + 0.44)))
            xr, yb, bw, bh = self.row.b[0]
            tx, ty, ta = xr - bw / 2, yb - nl / 2 - 0.5, math.radians(90)
            x, y = nx + (tx - nx) * q, ny + (ty - ny) * q - 46 * math.sin(math.pi * q)
            a = na + (ta - na) * q
            al = S.span(t, n0, n0 + 0.1) * (1 - S.span(t, push - 0.1, push + 0.05))
            co, si = math.cos(a), math.sin(a)
            pts = []
            for k in range(41):                             # сверхэллипс — форма ногтя
                u = 2 * math.pi * k / 40
                px = nl / 2 * math.copysign(abs(math.cos(u)) ** 0.62, math.cos(u))
                py = nw / 2 * math.copysign(abs(math.sin(u)) ** 0.62, math.sin(u))
                pts.append((x + px * co - py * si, y + px * si + py * co))
            strokes(frame, cam, [("line", pts, YEL, 7)], al)
        q = self.row.corners(0, th[0])[3]
        self.sp.draw(frame, cam, q[0], q[1], t - hit, 1.0, 0.8)
        return frame


# ---------- 3. ряд в профиль ----------
class Chain:
    def __init__(self, c, t):
        self.c, self.t = c, t
        self.row = S.Row([(x0, x1, P.D03_FLOOR, h) for x0, x1, h in P.D03])
        b = self.row.b
        self.fr = t["h6"] + 0.16                            # время встаёт: шестая едва качнулась
        self.hold = t["fall"] - self.fr
        self.ends = t["h7"] - self.hold + 1.35              # когда легла бы седьмая
        y = lambda z: P.D03_FLOOR + (960 - 1330) / z        # noqa: E731  линия пола всегда на одной высоте экрана
        k = [(-0.3, 196, 3.5), (t["h3"], 240, 3.0), (t["h4"], 352, 2.15), (t["h5"], 520, 1.5), (t["h6"] + 0.1, 790, 1.06), (t["glow"], 900, 0.98),
             (t["lift"], 1190, 0.84), (t["up"] + 0.1, 1190, 0.84), (t["fall"] + 0.3, 850, 0.92), (t["h7"], 880, 0.90), (t["h7"] + 0.9, 1120, 0.70)]
        ks = []
        for a in k:                                         # ключи по порядку времени, даже если слова тесные
            ks.append((max(a[0], ks[-1][0] + 0.12) if ks else a[0], a[1], y(a[2]), a[2]))
        self.cam = S.CamPath(ks, 0.12)
        sp = c.brick
        al = np.asarray(sp.mips[0])[..., 3].astype(np.float32) / 255
        v = 1 - (np.arange(sp.h) + 0.5) / sp.h
        core_ = 0.45 + 0.55 * np.exp(-(((np.arange(sp.w) - sp.w / 2) / (sp.w * 0.34)) ** 2))[None, :]
        rgb = np.array([255, 138, 30], np.float32) + (np.array([255, 224, 128], np.float32) - np.array([255, 138, 30], np.float32)) * ((core_ - 0.45) / 0.55)[..., None] ** 1.3
        rgb = np.broadcast_to(rgb, (sp.h, sp.w, 3)).astype(np.uint8)
        self.light = [S.Sprite(np.dstack([rgb, (al * S.smooth((l / 24 * 1.12 - v) / 0.12)[:, None] * 255).astype(np.uint8)])) for l in range(25)]
        self.sparks = [Sparks(16, 20 + i) for i in range(7)]
        self.dust = {i: S.Dust((b[i][0], b[i][0] + b[i][3] * 0.3, P.D03_FLOOR - 4), 10, 40 + i, speed=(30 + 20 * i, 90 + 60 * i), grow=(b[i][3] * 0.15, b[i][3] * 0.5),
                                life=(0.4, 0.9), up=(5, 20 + 8 * i), color=(176, 182, 205), opacity=0.3) for i in range(1, 6)}

    def sim(self, t):
        """Время падения: идёт, плавно встаёт на «стоячей», снова идёт."""
        if t <= self.fr:
            return t
        if t >= self.t["fall"]:
            a = t - self.t["fall"]
            return self.fr + (a if a > 0.3 else a * a / 0.6 + a * 0.5 * (1 - a / 0.3))      # трогается мягко
        return self.fr

    def n(self, t):
        t_ = self.t
        return 3 if any(0 < h - t < 0.16 for h in (t_["h3"], t_["h4"], t_["h5"], t_["h6"], t_["h7"])) or t > t_["h7"] + 0.35 else 1

    def draw(self, t):
        t_, row, sp = self.t, self.row, self.c.brick
        cam = self.cam(t)
        h7s = self.fr + (t_["h7"] - t_["fall"])
        th = row.angles(self.sim(t), [t_["h1"], t_["h2"], t_["h3"], t_["h4"], t_["h5"], t_["h6"], h7s], h7s + 1.35, kappa=2.0, kappa_last=2.6)[0]
        frame = self.c.prof.view(cam)
        dim = S.smooth(S.span(t, self.fr - 0.05, self.fr + 0.5)) * (1 - 0.75 * S.smooth(S.span(t, t_["h7"] - 0.1, t_["h7"] + 0.8)))
        if dim > 0.01:
            frame = (frame * (1 - 0.42 * dim)).astype(np.uint8)
        frame = (frame * vignette()).astype(np.uint8)
        for i in range(7):
            shadow(frame, cam, row, i, th[i], 0.6)
        # свет внутри стоячих: шестая и седьмая
        g = S.smooth(S.span(t, t_["glow"], t_["glow"] + 0.7))
        lvl = [0.0] * 7
        lift, up = t_["lift"], t_["up"]
        q = float(S.smooth(S.span(t, lift + 0.12, up)))      # контур поднимается с пола
        if t < lift:
            lvl[6] = g
        else:
            drop = 1 - S.smooth(S.span(t, lift - 0.02, lift + 0.14))
            lvl[6] = max(drop, math.sin(q * math.pi / 2)) if t < up else 1.0
        lvl[5] = S.smooth(S.span(t, t_["glow"] + 0.15, t_["glow"] + 0.9)) * max(math.cos(th[5]) * 1.15 - 0.15, 0) * (1 - 0.8 * S.span(t, t_["h7"], t_["h7"] + 0.25))
        if t > t_["h7"]:
            lvl[6] = max(math.cos(th[6]), 0)
        hit7 = t - t_["h7"]
        for i in (5, 6):
            if lvl[i] > 0.02:
                c = row.corners(i, th[i]).mean(0)
                w, h = row.b[i][2], row.b[i][3]
                pulse = 1 + 0.08 * math.sin(t * 7 + i) + (0.9 * math.exp(-hit7 * 5) if i == 6 and hit7 > 0 else 0)
                m = S.centered(c[0], c[1], h * 1.5, S.WARM, th[i])
                m = (m[0] * 0.5, m[1], c[0] - (m[0] * 0.5 * 128 + m[1] * 128), m[3] * 0.5, m[4], c[1] - (m[3] * 0.5 * 128 + m[4] * 128))
                S.put(frame, S.WARM, m, cam, 0.42 * lvl[i] * pulse * (0.8 + 0.2 * (i == 6)), add=True)
        for i in range(7):
            k = 1 - 0.10 * math.sin(th[i]) - 0.22 * dim * (i < 5)
            S.put(frame, sp, row.matrix(i, th[i], sp, 2), cam, 1.0, (k, k, k))
            if lvl[i] > 0.02:
                L = self.light[min(int(round(24 * min(lvl[i], 1))), 24)]
                S.put(frame, L, row.matrix(i, th[i], L, 2), cam, 0.84 + 0.06 * math.sin(t * 6 + i))
                self.embers(frame, cam, row, i, th[i], t, lvl[i])
        self.ghost(frame, cam, t, q)
        hits = {1: t_["h2"], 2: t_["h3"], 3: t_["h4"], 4: t_["h5"], 5: t_["h6"], 6: t_["h7"]}
        for i, h in hits.items():
            a = t - h
            if 0 <= a < 0.9 and not (i == 5 and t > self.fr + 0.3):
                p = row.corners(i - 1, row.lim[i - 1][0])[3]
                s = row.b[i][3] / 300
                S.put(frame, S.WHITE_HOT, S.centered(p[0], p[1], row.b[i][3] * 0.9, S.WHITE_HOT), cam, 0.8 * max(1 - a / 0.14, 0), add=True)
                self.sparks[i].draw(frame, cam, p[0], p[1], a, s, 0.9)
                if i in self.dust:
                    self.dust[i].draw(frame, cam, a)
        if 0 <= hit7 < 0.45:                                # свет шестой перетекает в седьмую
            p = row.corners(5, row.lim[5][0])[3]
            e = row.corners(6, th[6]).mean(0)
            for k in range(9):
                a = S.clamp01((hit7 - k * 0.018) / 0.3)
                if 0 < a < 1:
                    u = float(S.smooth(a))
                    x, y = p[0] + (e[0] - p[0]) * u, p[1] + (e[1] - p[1]) * u + 60 * math.sin(math.pi * u)
                    S.put(frame, S.WHITE_HOT, S.centered(x, y, 120 - k * 9, S.WHITE_HOT), cam, 0.7 - k * 0.06, add=True)
        # «×1½» над каждой следующей
        for i, t0, t1 in ((2, t_["tag"], t_["h4"] - 0.25), (3, t_["h4"] + 0.06, t_["h5"] - 0.25), (4, t_["h5"] + 0.06, t_["h6"] - 0.05)):
            s, o = pop(t, t0, t1)
            if o > 0:
                xr, yb, w, h = row.b[i]
                x, y = S.to_screen(cam, xr - w / 2, yb - h)
                put_screen(frame, lab([("×1½", YEL)], 150), x / S.SC + 10, max(y / S.SC - 120, 610), 190 * s * (1 + 0.06 * (i - 2)), o, -0.06)
        return frame

    def embers(self, frame, cam, row, i, th, t, lvl):
        """Искорки внутри стоячей костяшки: медленно поднимаются."""
        xr, yb, w, h = row.b[i]
        rng = np.random.default_rng(70 + i)
        co, si = math.cos(th), math.sin(th)
        for _ in range(16):
            u, v0, sp, r = rng.uniform(0.15, 0.85), rng.random(), rng.uniform(0.12, 0.3), rng.uniform(5, 11)
            v = (v0 + sp * t) % 1.0
            if v > lvl:
                continue
            uu, vv = -w * u, h * (0.04 + 0.92 * v)
            o = math.sin(math.pi * v) * 0.9
            S.put(frame, S.WHITE_HOT, S.centered(xr + uu * co + vv * si, yb - (vv * co - uu * si), r * 2.4, S.WHITE_HOT), cam, o, add=True)

    def ghost(self, frame, cam, t, q):
        """«Её ведь подняли»: контур костяшки встаёт с пола, её середина поднимается — вот откуда энергия."""
        t_ = self.t
        a = S.span(t, t_["lift"] - 0.05, t_["lift"] + 0.08) * (1 - S.span(t, t_["up"] + 0.02, t_["up"] + 0.3))
        if a <= 0:
            return
        xr, yb, w, h = self.row.b[6]
        pos = lambda th: ((xr + (-w / 2) * math.cos(th) + h / 2 * math.sin(th)), yb - (h / 2 * math.cos(th) + w / 2 * math.sin(th)))  # noqa: E731
        th = math.pi / 2 * (1 - q)
        c = S.quad(xr, yb, w, h, th)
        m = pos(th)
        shapes = [("poly", [tuple(p) for p in c], (255, 236, 190, 46)), ("line", [tuple(p) for p in c] + [tuple(c[0])], (255, 244, 220), 5)]
        arc = [pos(math.pi / 2 * (1 - q * k / 24)) for k in range(25)]
        if q > 0.03:
            shapes.append(("line", arc, YEL, 7, 20))
            shapes += arrow((m[0], yb - 6), (m[0], m[1] + 26), YEL, 8, 46 * min(q * 3, 1)) if yb - m[1] > 120 and q < 0.9 else []
        shapes.append(("dot", m, 15, YEL))
        strokes(frame, cam, shapes, a)
        if t > t_["up"]:
            f = t - t_["up"]
            S.put(frame, S.WARM, S.centered(xr - w / 2, yb - h / 2, h * 1.9, S.WARM), cam, 0.8 * max(1 - f / 0.35, 0), add=True)


# ---------- 4. гигант ----------
class Boom:
    def __init__(self, c, t):
        self.c, self.t = c, t
        self.row = S.Row(hall_bricks())
        n = self.row.n
        a = t["a"]
        small, step = [], 0.075                             # кроха → А: всё быстрее накатывает
        x = a
        for _ in range(n - 4):
            x -= step
            small.append(x)
            step *= 1.1
        self.hits = small[::-1] + [a] + list(t["hits"])
        b = t["boom"]
        self.cam = S.CamPath([(0, 400, 1090, 1.34), (a, 440, 1080, 1.28), (t["hits"][1], 620, 1010, 1.02), (b - 0.12, 756, 862, 0.715),
                              (max(t["push"], b + 0.35), 750, 866, 0.72), (max(t["push"], b + 0.35) + 0.75, 395, 1052, 1.30)], 0.05)
        x1 = self.row.b[-1][0]
        gx = x1 + 620
        self.back = S.Dust((x1 + 20, gx, 1330), 60, 7, speed=(300, 2200), grow=(160, 460), life=(1.1, 2.8), up=(60, 420), color=(236, 206, 172), dirs=(0.6, 0.4), opacity=0.75)
        self.front = S.Dust((x1 - 40, gx, 1392), 90, 8, speed=(300, 3600), grow=(150, 430), life=(0.9, 2.6), up=(-20, 150), color=(232, 200, 164), dirs=(0.72, 0.28), opacity=0.8, deep=90)
        self.gust = S.Dust((330, 760, 1386), 34, 9, speed=(700, 1700), grow=(90, 260), life=(0.5, 1.3), up=(0, 120), color=(234, 204, 170), dirs=(1.0, 0.0), t_spread=0.35, opacity=0.55, deep=60)
        self.puffs = [S.Dust((self.row.b[i][0], self.row.b[i][0] + 60, 1370), 9, 60 + i, speed=(40, 220), grow=(40, 120), life=(0.35, 0.8), up=(5, 40), opacity=0.35)
                      for i in range(n - 3, n)]
        self.hair = (0, 690, 320, 1120)
        w = S.weight(self.hair, poly=[(0, 715), (150, 715), (178, 760), (120, 800), (92, 830), (80, 900), (20, 900), (0, 880)], blur=12)
        X = np.arange(0, 320, dtype=np.float32)[None, :]
        self.hw = w * np.clip((175 - X) / 150, 0, 1)
        self.hood = S.weight(self.hair, poly=[(14, 900), (74, 900), (80, 975), (14, 960)], blur=9) + 0.9 * S.weight(self.hair, poly=[(206, 930), (275, 930), (275, 985), (206, 985)], blur=8)
        self.motes = Motes(30, 9, (300, 500, 1500, 1250))

    def n(self, t):
        b = self.t["boom"]
        return 3 if self.t["hits"][0] - 0.1 < t < b + 0.02 else 2 if t < b + 0.3 else 1

    def boy(self, t):
        """Герой B: волосы, капюшон и шнурки полощет ветер; порыв слабеет."""
        b = self.t["boom"]
        a = t - b - 0.10
        gust = 0.35 + 0.65 * math.exp(-max(a - 0.3, 0) * 0.9)
        x0, y0, x1, y1 = self.hair
        X, Y = np.arange(x0, x1, dtype=np.float32)[None, :], np.arange(y0, y1, dtype=np.float32)[:, None]
        ph = X * 0.055 + Y * 0.03 + t * 21
        dx = self.hw * (4.0 * np.sin(ph * 0.7 + 1) - 3) * gust
        dy = self.hw * 9.0 * np.sin(ph) * gust + self.hood * 4.5 * np.sin(t * 17 + X * 0.04) * gust
        return S.remap(self.c.hall.boy_b, dx, dy, self.hair)

    def draw(self, t):
        t_, hall, row = self.t, self.c.hall, self.row
        b = t_["boom"]
        cam = self.cam(t)
        sx, sy = S.shake(t, b, 17, 0.6)
        s2 = [S.shake(t, h, 3.5, 0.2, k) for k, h in enumerate(t_["hits"])]
        sx, sy = sx + sum(s[0] for s in s2), sy + sum(s[1] for s in s2)
        hw = 540 / cam[2]
        cam = (min(max(cam[0] + sx / cam[2], hw + 0.5), P.HALL["right"] - hw - 0.5), cam[1] + sy / cam[2], cam[2])
        th = row.angles(t, self.hits, b, kappa=1.9, kappa_last=2.9)[0]
        refl = [S.clamp01(1 - th[row.n - 4 + i] / 0.45) for i in range(4)]
        near = self.boy(t) if t > b + 0.10 else hall.clean
        frame = hall.world(near, refl).view(cam)
        self.motes.draw(frame, cam, t, 0.8)
        self.back.draw(frame, cam, t - b)
        draw_hall_row(frame, cam, row, th, hall)
        for k, h in enumerate(t_["hits"]):
            self.puffs[k].draw(frame, cam, t - h)
        self.front.draw(frame, cam, t - b)
        self.gust.draw(frame, cam, t - b - 0.06)
        a = t - b
        if 0 <= a < 0.12:                                   # вспышка удара
            frame = np.clip(frame.astype(np.float32) + 62 * (1 - a / 0.12), 0, 255).astype(np.uint8)
        return frame


# ---------- 5. небоскрёб ----------
class CityClip:
    def __init__(self, c, t):
        self.c, self.t = c, t
        n = 8
        self.k0 = 29 - n + 1
        a, b = t["first"], t["last"]
        self.ticks = [a + (b - a) * (i / (n - 1)) ** 0.92 for i in range(n)]
        self.cam = S.CamPath([(0, 600, 1290, 1.62), (self.ticks[3], 610, 1230, 1.45), (b + 0.25, 540, 960, 1.0), (b + 3, 545, 940, 1.03, "l")], 0.06)
        x0, y0, x1, y1 = c.city.giant_box
        self.base = (x0 + x1) / 2, 1580
        rng = np.random.default_rng(12)
        self.win = [(rng.uniform(205, 350), rng.uniform(900, 1500), rng.uniform(0, 6.28), rng.uniform(2, 6)) for _ in range(26)]
        self.birds = [(rng.uniform(-260, 120), rng.uniform(560, 760), rng.uniform(70, 110), rng.uniform(0, 6.28), rng.uniform(9, 15)) for _ in range(6)]
        box = (0, 730, 1080, 930)
        self.cbox = box
        self.cw = S.weight(box, poly=[(0, 760), (150, 760), (150, 915), (0, 915)], blur=14) + S.weight(box, poly=[(930, 740), (1080, 740), (1080, 925), (930, 925)], blur=14)
        self.dust = S.Dust((470, 890, 1585), 34, 15, speed=(30, 260), grow=(60, 170), life=(0.5, 1.3), up=(5, 60), color=(232, 190, 140), opacity=0.45)

    def n(self, t):
        return 1

    def draw(self, t):
        c, tk = self.c.city, self.ticks
        cam = self.cam(t)
        j = sum(t >= x for x in tk) - 1
        # рост текущей костяшки: между щелчками — рывок с небольшим перелётом
        full = j >= len(tk) - 1 and t > tk[-1] + 0.3
        img = c.full if full else c.plate
        img = S.remap(img, self.cw * (t * 5 - 6), self.cw * 0, self.cbox)
        x0, y0, x1, y1 = c.giant_box
        if not full and j >= 0:
            lay = img.copy()
            s1 = 1.5 ** (j - len(tk) + 1)
            s0 = s1 / 1.5
            q = float(core.overshoot(S.clamp01((t - tk[j]) / 0.13), 1.2))
            s = s0 + (s1 - s0) * q
            cx, by = 680, 1580
            h, w = (by - 672) * s, None
            sp = c.giant
            kx = s
            S_SC = S.SC
            S.SC = 1.0                                      # рисуем в полотно картинки, не в экран
            S.put(lay, sp, (kx, 0, cx - (cx - x0) * kx, 0, kx, by - (by - y0) * kx), (540, 960, 1.0))
            S.SC = S_SC
            a, bx = c.front, c.front_box
            reg = lay[bx[1]:bx[3], bx[0]:bx[2]]
            lay[bx[1]:bx[3], bx[0]:bx[2]] = S.lerp(reg, img[bx[1]:bx[3], bx[0]:bx[2]], a)
            img = lay
        else:
            s1, s, h = 1.0, 1.0, 908
        frame = S.Plate(img).view(cam)
        for x, y, ph, sp_ in self.win:                      # огоньки в окнах
            o = max(math.sin(ph + t * sp_), 0) ** 3
            S.put(frame, S.WARM, S.centered(x, y, 26, S.WARM), cam, 0.7 * o, add=True)
        self.dust.draw(frame, cam, t - tk[-1], 1.0)
        for x, y, v, ph, sz in self.birds:                  # птицы — для масштаба
            X, Y = x + v * t, y - 12 * t + 8 * math.sin(t * 2 + ph)
            f = math.sin(t * 15 + ph) * 0.7
            strokes(frame, cam, [("line", [(X - sz, Y - sz * f * 0.7), (X, Y), (X + sz, Y - sz * f * 0.7)], (52, 40, 62), 3.2)], 0.9)
        ln = self.t["line"]
        if t > ln:                                          # линия уровня: верх костяшки = верх башни
            q = float(S.out(S.span(t, ln, ln + 0.35)))
            xa, xb, y = 486, 486 - 300 * q, 674
            strokes(frame, cam, [("line", [(xa + 376 * 0, y), (xb, y)], YEL, 8, 24)], 1.0)
            if q > 0.9:
                strokes(frame, cam, arrow((166, 1590), (166, 1590 - (1590 - 690) * float(S.out(S.span(t, ln + 0.3, ln + 0.75)))), YEL, 8, 40)
                        + arrow((916, 1590), (916, 1590 - (1590 - 690) * float(S.out(S.span(t, ln + 0.3, ln + 0.75)))), YEL, 8, 40), S.span(t, ln + 0.3, ln + 0.4))
        if j >= 0:
            a = t - tk[j]
            last = j == len(tk) - 1
            g = 1 + (0.45 if last else 0.22) * math.exp(-a * (7 if last else 14))
            x, y = S.to_screen(cam, 680, 880)
            y = min(max(y / S.SC, 660), 1180)
            put_screen(frame, lab([(str(self.k0 + j), YEL if last else WHT)], 260), x / S.SC, y, 330 * g * (1.12 if last else 0.9), 1.0)
        return frame


# ---------- 6. «только первую» ----------
class Only:
    ROW = [(464, 1332, 46), (497, 1318, 62), (527, 1296, 74), (563, 1272, 84), (605, 1244, 96), (650, 1206, 104), (697, 1175, 120), (745, 1142, 140), (790, 1102, 160), (835, 1068, 176),
           (880, 1020, 210), (920, 990, 280), (970, 930, 340)]   # середины костяшек на d01b — по ним бежит свет

    def __init__(self, c, t):
        self.c, self.t = c, t
        a, b = P.load(c.f, "d01-tap"), P.load(c.f, "d01b-tapped")
        bad = P.soft_rect(S.H, S.W, [(20, 620, 720, 1420)], 8)
        b = np.clip(P.match(a, b, bad), 0, 255).astype(np.uint8)
        self.a, self.b = a, b
        self.box = (0, 1080, 660, 1480)
        self.w = S.weight(self.box, poly=[(60, 1138), (200, 1126), (335, 1160), (420, 1215), (480, 1270), (480, 1330), (330, 1342), (200, 1352), (90, 1335)], blur=9)
        keep = np.ones_like(self.w)                         # вторая костяшка на месте
        keep[1287 - 1080:, 472:] = 0
        self.w *= np.clip(S.fblur(keep, 3) * 2 - 1, 0, 1)
        self.head = (40, 600, 760, 1260)
        self.hw = S.weight(self.head, ellipse=(365, 930, 230, 215), blur=46)
        # кроха отдельно: пол под ней — из соседних пикселей
        p = a.astype(np.float32)
        P.fill_rows(p, 1311, 1320, 446, 469, (469, 474), (469, 474), amp=0.5)
        P.fill_rows(p, 1320, 1346, 444, 469, (434, 443), (469, 474), amp=0.5)
        self.a0 = np.clip(p, 0, 255).astype(np.uint8)
        self.tiny = S.Sprite(P.cut(a, (448, 1314, 465, 1341), 4))
        self.row = S.Row([(448, 465, 1341, 27), (476, 504, 1339, 47)])
        tp = t["tap"]
        self.cam = S.CamPath([(0, 418, 1006, 1.54), (tp + 0.10, 420, 1006, 1.57, "l"), (tp + 0.62, 430, 985, 1.24), (tp + 3, 434, 978, 1.21, "l")])   # волосы ниже однострочной подписи (y > 400)

    def n(self, t):
        return 1

    def draw(self, t):
        tp = self.t["tap"]
        fall = 0.13
        if t < tp + fall:
            push = math.radians(2.6) * (-S.smooth(S.span(t, tp - 0.42, tp - 0.12))) * (1 - S.smooth(S.span(t, tp - 0.10, tp)))
            base = self.a0
            th = self.row.angles(t, [tp, tp + fall], tp + 1)[0][0] if t > tp else 0.0
            img = S.remap(base, *S.turn(self.box, (150, 1215), push, self.w), self.box)
            sc, S.SC = S.SC, 1.0                            # кроха стоит отдельно: палец гнётся, она — нет
            S.put(img, self.tiny, self.row.matrix(0, th, self.tiny, 2), (540, 960, 1.0))
            S.SC = sc
        else:
            img = self.b
        nod = math.radians(0.9) * math.sin(max(t - tp - 0.2, 0) * 3.4)
        img = S.remap(img, *S.turn(self.head, (360, 1180), nod, self.hw), self.head)
        cam = self.cam(t)
        frame = S.Plate(img).view(cam)
        for i, (x, y, h) in enumerate(self.ROW):            # толчок побежал по ряду
            a = t - (tp + fall + 0.02 + i * 0.06)
            if 0 <= a < 0.5:
                S.put(frame, S.WARM, S.centered(x, y, h * 1.5, S.WARM), cam, 0.75 * math.exp(-a * 7), add=True)
        return frame


# ---------- 7. друг ----------
class Friend:
    def __init__(self, c, t):
        self.c, self.t = c, t
        self.a = P.load(c.f, "d06-friend")
        self.box = (560, 720, 1080, 1420)
        B = self.box
        self.la = S.weight(B, poly=[(585, 1000), (700, 985), (790, 930), (800, 1010), (700, 1080), (600, 1130)], blur=15)
        self.ra = S.weight(B, poly=[(905, 935), (985, 985), (1075, 1020), (1075, 1150), (960, 1120), (915, 1040)], blur=15)
        self.hd = S.weight(B, ellipse=(805, 850, 98, 92), blur=26)
        self.line = P.Strip(self.a, 972, 1030, 560, 1078, (545, 590), (1010, 1076), tol=40, box=(640, 1010))
        self.cam = S.CamPath([(0, 640, 1094, 1.27), (4, 632, 1085, 1.20, "l")])
        self.dust = S.Dust((60, 1050, 1420), 40, 22, speed=(10, 90), grow=(160, 420), life=(1.4, 3.4), up=(0, 30), color=(228, 205, 175), opacity=0.22, t_spread=0.0)
        self.motes = Motes(34, 10, (200, 700, 1080, 1500))

    def n(self, t):
        return 1

    def draw(self, t):
        acc = sum(math.exp(-((t - a - 0.12) / 0.11) ** 2) for a in self.t["acc"])
        sh = math.radians(5.5) * acc
        B = self.box
        dx1, dy1 = S.turn(B, (775, 965), sh, self.la)
        dx2, dy2 = S.turn(B, (925, 970), -sh, self.ra)
        dx3, dy3 = S.turn(B, (830, 935), math.radians(2.0) * math.sin(t * 5.2), self.hd)
        dy3 = dy3 - 5 * acc * self.hd
        dx, dy = dx1 + dx2 + dx3, dy1 + dy2 + dy3
        img = self.line.fix(S.remap(self.a, dx, dy, B), dx, dy, B)
        cam = self.cam(t)
        frame = S.Plate(img).view(cam)
        self.dust.draw(frame, cam, t + 0.5)
        self.motes.draw(frame, cam, t)
        return frame


# ---------- 8. финал и петля ----------
class Final:
    def __init__(self, c, t, hook_t):
        self.c, self.t = c, t
        a = P.load(c.f, "d06b-final")
        self.a = a
        self.box = (640, 880, 1040, 1420)
        B = self.box
        self.body = S.weight(B, poly=[(660, 905), (880, 905), (1000, 1100), (1010, 1250), (880, 1270), (760, 1240), (700, 1130), (670, 1050)], blur=24)
        self.line = P.Strip(a, 965, 1040, 640, 1075, (590, 640), (1000, 1070), span=True, tol=36, box=(650, 1000))
        self.pad = (340, 440)                               # поля слева и снизу: камера ныряет к крохе у края кадра
        bare = P.load(c.f, "d06-friend")                    # та же сцена без крохи — чистый пол
        bare = np.clip(P.match(a, bare, P.soft_rect(S.H, S.W, [(100, 700, 1080, 1560), (40, 1710, 120, 1810)], 10)), 0, 255).astype(np.uint8)
        fl = a.copy()
        fl[1690:, :200] = bare[1690:, :200]
        big = P.grow_down(P.grow_left(fl, self.pad[0], 1000, 1500), self.pad[1])
        self.field = big
        self.hook = Hook(c, hook_t)
        sx, sy, sh = Hook.TINY_SCREEN
        x, yb, w, h = P.TINY
        yb = yb + h / 2
        z = sh / h
        end = (x - (sx - 540) / z, yb - (sy - 960) / z, z)
        d = t["dive"]
        self.cam = S.CamPath([(0, 650, 1096, 1.42), (d, 645, 1092, 1.46, "l"), (max(t["sec"] - 0.10, d + 0.4), *end)])
        self.drops = [(k * 0.17, a_, v) for k, (a_, v) in enumerate([(-2.3, 230), (-0.9, 210), (-1.9, 270), (-1.2, 250), (-2.5, 200), (-0.7, 240), (-1.6, 280), (-2.1, 220), (-1.0, 260), (-1.8, 230)])]

    def n(self, t):
        d, e = self.t["dive"], self.t["sec"]
        q = S.span(t, d, e - 0.1)
        return 8 if 0.25 < q < 0.85 else 4 if 0.12 < q < 0.95 else 1

    def draw(self, t):
        t_ = self.t
        hv = sum(S.smooth(S.span(t, a, a + 0.18)) * (1 - S.smooth(S.span(t, a + 0.45, a + 0.6))) for a in t_["heave"])
        tr = 1.6 * hv * math.sin(t * 2 * math.pi * 11.3)
        B = self.box
        dx = self.body * (tr + 7 * hv)
        dy = self.body * (-8 * hv + 0.8 * hv * math.sin(t * 2 * math.pi * 9.1))
        img = self.line.fix(S.remap(self.a, dx, dy, B), dx, dy, B) if hv > 0 else self.a
        l = self.pad[0]
        cam = self.cam(t)
        if t > t_["dive"]:
            big = self.field
            big[:S.H, l:] = img
            pl = S.Plate(big, -l, 0)
        else:
            pl = S.Plate(img)
        frame = pl.view(cam)
        for t0, a, v in self.drops:                          # капли пота от натуги
            for h0 in t_["heave"]:
                q = (t - h0 - t0) / 0.45
                if 0 < q < 1:
                    s = q * 0.45
                    x, y = 775 + 70 * math.cos(a) + v * math.cos(a) * s, 985 + 60 * math.sin(a) + v * math.sin(a) * s + 520 * s * s
                    S.put(frame, DROP, S.centered(x, y, 15, DROP), cam, 1 - q * q)
        e = t_["sec"]
        k = S.smooth(S.span(t, e - 0.30, e - 1 / FPS))
        if k > 0:
            frame = S.lerp(frame, self.hook.draw(0.0), float(k))
        return frame


DROP = S.tint(S.blob(48, 0.6), (214, 236, 250))


# ---------- запуск ----------
def make(name, c, times):
    t = {**T[name], **times.get(name, {})}
    if name == "final":
        return Final(c, t, {**T["hook"], **times.get("hook", {})}), t
    return {"hook": Hook, "tap": Tap, "chain": Chain, "boom": Boom, "city": CityClip, "only": Only, "friend": Friend}[name](c, t), t


def frame_at(clip, t):
    n = clip.n(t)
    if n == 1:
        return clip.draw(t)
    acc = None
    for j in range(n):                                      # смаз: затвор открыт полкадра
        f = clip.draw(t + ((j + 0.5) / n - 0.5) * 0.5 / FPS).astype(np.float32)
        acc = f if acc is None else acc + f
    return np.clip(acc / n + 0.5, 0, 255).astype(np.uint8)


def main():
    args = sys.argv[1:]
    opt = {a.split("=")[0]: a.split("=", 1)[1] if "=" in a else True for a in args if a.startswith("--")}
    val = {}
    pos = []
    it = iter(args)
    for a in it:
        if a in ("--times", "--stills"):
            val[a] = next(it)
        elif not a.startswith("--"):
            pos.append(a)
    if len(pos) < 2:
        sys.exit(__doc__)
    frames, out = Path(pos[0]), Path(pos[1])
    times = json.loads(Path(val["--times"]).read_text(encoding="utf-8")) if "--times" in val else {}
    if "--half" in opt:
        S.SC = 0.5
    c = Ctx(frames)
    out.mkdir(parents=True, exist_ok=True)
    if "--stills" in val:
        for part in val["--stills"].split(";"):
            name, ts = part.split(":")
            clip, _ = make(name, c, times)
            ims = [Image.fromarray(frame_at(clip, float(x))) for x in ts.split(",")]
            w, h = ims[0].size
            cols = min(len(ims), 6)
            sh = Image.new("RGB", (cols * (w + 6), ((len(ims) + cols - 1) // cols) * (h + 6)))
            for i, im in enumerate(ims):
                sh.paste(im, ((i % cols) * (w + 6), (i // cols) * (h + 6)))
            sh.save(out / f"{name}.jpg", quality=90)
            print(out / f"{name}.jpg")
        return
    for name in pos[2:] or ORDER:
        t0 = time.time()
        clip, t = make(name, c, times)
        n = round(t["sec"] * FPS) + (0 if name == "final" else SPARE)
        core.write_clip(out / f"{name}{opt.get('--suffix', '')}.mp4", (frame_at(clip, i / FPS) for i in range(n)))
        print(f"{name}: {n} кадров за {time.time() - t0:.0f} с", flush=True)


if __name__ == "__main__":
    main()
