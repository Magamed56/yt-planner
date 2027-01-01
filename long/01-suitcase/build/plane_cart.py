"""Тележка едет к самолёту (k04). Камера едет рядом с поездом: он почти стоит в кадре, фон уходит, асфальт бежит, колёса крутятся.

    python3 -I build/plane_cart.py cart|wave <выход.mp4> [--times …] [--stills "сек,сек"]

cart   0 → big-0.1           общий план: маячок, фары, вентилятор двигателя, бирка треплется
wave   waves-0.1 → dont-0.3  то же в круглом окне, крупно: жёлтый чемодан «машет» биркой
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import road_kit as K  # noqa: E402

TRAIN = [(95, 560), (118, 556), (118, 500), (165, 492), (215, 492), (255, 500), (258, 512), (330, 518), (378, 532), (382, 556), (420, 545), (430, 508), (470, 492), (560, 500), (592, 515), (594, 530), (640, 518), (700, 535), (702, 560), (730, 560), (740, 500), (800, 487), (850, 490), (856, 425), (905, 408), (912, 382), (975, 378), (992, 400), (1050, 425), (1054, 500), (1100, 488), (1160, 488), (1225, 505), (1228, 560), (1262, 570), (1264, 655), (1230, 668), (1330, 660), (1350, 580), (1438, 550), (1438, 510), (1452, 505), (1465, 390), (1490, 372), (1565, 370), (1565, 325), (1610, 315), (1620, 370), (1700, 380), (1750, 550), (1795, 575), (1802, 655), (1822, 660), (1820, 715), (1760, 730), (1745, 760), (1650, 760), (1600, 760), (1520, 760), (1460, 775), (1400, 760), (1370, 720), (1330, 715), (1235, 690), (1210, 745), (1140, 745), (1100, 762), (1050, 750), (960, 735), (850, 745), (800, 752), (765, 730), (715, 720), (640, 735), (590, 738), (560, 715), (470, 725), (430, 730), (400, 700), (300, 705), (260, 715), (170, 710), (130, 708), (110, 670), (85, 640)]
# колёса: центр, радиус диска по x и по y, оборотов на пиксель пути
WHEELS = [(137, 670, 21, 24), (261, 673, 21, 24), (431, 684, 24, 28), (587, 690, 26, 30), (798, 700, 29, 33), (1082, 706, 31, 35), (1437, 695, 44, 50)]
CASE = (855, 378, 1052, 612)
TAG_TOP, TAG = (1005, 412), [(998, 414), (1020, 408), (1034, 420), (1046, 470), (1024, 480), (1010, 470)]


class Apron:
    def __init__(self):
        self.im = im = K.load("k04-apron.png")
        g = K.arr(im)
        m = K.poly(TRAIN, blur=.8)
        self.train = K.cut(im, m)
        hole = K.grow(m > .02, 5)
        # фон под поездом: строка за строкой, от левого края к правому
        fill = g.copy()
        soft = K.hblur(g, 6)
        for y in range(300, 800):
            xs = np.nonzero(hole[y])[0]
            if not len(xs):
                continue
            cuts = np.nonzero(np.diff(xs) > 1)[0]
            for a, b in zip(np.r_[xs[0], xs[cuts + 1]], np.r_[xs[cuts], xs[-1]]):
                n = b - a + 1
                q = np.linspace(0, 1, n)[:, None]
                la, rb = max(a - 9, 0), min(b + 9, K.W - 1)
                fill[y, a:b + 1] = soft[y, la] * (1 - q) + soft[y, rb] * q
        self.plate = K.arr(K.seam(im, hole, fill))
        rng = np.random.default_rng(5)
        # асфальт: зерно и длинные полосы, которые бегут мимо
        n = rng.normal(0, 1, (K.H, K.W)).astype(np.float32)
        n = K.hblur(np.repeat(n[..., None], 1, 2), 16)[..., 0]
        self.streak = n / n.std()
        self.tag = None
        self._tag()

    def _tag(self):
        g = K.arr(self.im)
        m = K.matte(self.im, K.poly(TAG), r=3, band=3, eps=60)
        self.tag, self.tag_at = K.bbox(K.cut(self.im, m))
        hole = K.grow(m > .05, 3)
        yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)
        side = K.bilinear(K.box(g, 1), np.clip(xx - 124, 0, K.W - 1), yy + 2)
        im = K.seam(self.im, hole, side)
        self.body = K.cut(im, K.poly(TRAIN, blur=.8))

    def frame(self, t, v=560.0, drift=30.0, wave=0.0, hop=1.0, t0=0.0):
        """v — скорость асфальта (px/с у колёс), drift — скорость дальнего фона, wave — размах бирки."""
        s = t - t0
        d = drift * s
        yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)
        # фон уходит влево; асфальт — тем быстрее, чем ближе
        k = np.clip((yy - 505) / 190, 0, None)
        far = 1 - K.smooth((yy - 590) / 90)                      # тень и отблеск под поездом едут вместе с ним
        bg = K.bilinear(self.plate, K.tri(xx + d * far, 0, K.W - 1).astype(np.float32), yy) if d else self.plate.copy()
        gr = np.clip((yy - 560) / 90, 0, 1)
        # смазанная дорога: яркость по строкам + бегущие полосы
        st = self.streak[yy.astype(int), ((xx + v * s * np.clip(k, .25, 3)) % K.W).astype(int)]
        bg += (st * (2.2 + 2.6 * np.clip(k, 0, 1.4)) * gr)[..., None] * np.array([1, .93, .88], np.float32)
        im = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8))
        # вентилятор двигателя
        c = (778 - d, 409)
        self.spin(im, self.im, (778, 409), (52, 55), c, -s * 260, .9)
        y = hop * (1.6 * math.sin(s * 15.1) + 1.1 * math.sin(s * 23.7 + 1))
        K.paste(im, self.body, at=(0, round(y * .7)))
        for (x, yw, rx, ry) in WHEELS:
            self.spin(im, self.im, (x, yw), (rx, ry), (x, yw + y * .3), s * v / (ry * 1.5) * 57.3, 1.0)
        # жёлтый чемодан подпрыгивает в тележке
        a = -24 + wave * math.sin(s * 2 * math.pi * 1.9) + 13 * math.sin(s * 9.3) + 7 * math.sin(s * 17)
        K.paste(im, self.tag, K.pose((TAG_TOP[0] - self.tag_at[0], TAG_TOP[1] - self.tag_at[1]), (TAG_TOP[0], TAG_TOP[1] + y * .7), a if wave else a + 24))
        # маячок и фары
        f = s * 1.7 % 1
        b = math.exp(-((f - .2) / .1) ** 2) + .55 * math.exp(-((f - .45) / .07) ** 2)
        glow(im, (1594, 334), 170, (255, 150, 40), .95 * b)
        glow(im, (1594, 334), 26, (255, 230, 170), .9 * b)
        for p in ((1693, 610), (1790, 605)):
            glow(im, p, 46, (255, 214, 140), .5 + .12 * math.sin(s * 21 + p[0]))
        return im

    def spin(self, im, src, c, r, to, deg, blur):
        """Поворот диска: эллипс разворачиваем в круг, крутим, сжимаем обратно."""
        key = (c, r)
        if not hasattr(self, "discs"):
            self.discs = {}
        if key not in self.discs:
            n = int(max(r) * 2) + 8
            yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) - n / 2
            D = np.stack([np.hypot(xx, yy), np.arctan2(yy, xx)])
            self.discs[key] = (K.arr(src), D, n)
        g, (R, A), n = self.discs[key]
        rm = max(r)
        a = math.radians(deg % 360)
        acc = 0
        for o in (-.16, -.08, 0, .08, .16):
            u, v = R * np.cos(A - a + o * blur), R * np.sin(A - a + o * blur)
            acc = acc + K.bilinear(g, (c[0] + u * r[0] / rm).astype(np.float32), (c[1] + v * r[1] / rm).astype(np.float32))
        disc = Image.fromarray(np.dstack([np.clip(acc / 5, 0, 255), np.clip((rm - R) * .5, 0, 1) * 255]).astype(np.uint8), "RGBA")
        K.paste(im, disc, K.pose((n / 2, n / 2), to, 0, r[0] / rm, r[1] / rm))


def glow(im, c, r, color, k):
    """Световое пятно только в своём окне — быстро."""
    if k < .01:
        return
    R = int(r * 2.2)
    x0, y0, x1, y1 = max(int(c[0]) - R, 0), max(int(c[1]) - R, 0), min(int(c[0]) + R, im.width), min(int(c[1]) + R, im.height)
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    f = np.exp(-((xx - c[0]) ** 2 + (yy - c[1]) ** 2) / (r * r))[..., None] * np.array(color, np.float32) * k
    g = np.asarray(im.crop((x0, y0, x1, y1)), np.float32)
    im.paste(Image.fromarray(np.clip(255 - (255 - g) * (255 - np.clip(f, 0, 255)) / 255, 0, 255).astype(np.uint8)), (x0, y0))


def cart(T):
    A = Apron(); t1 = T("big-0.1")
    def draw(t):
        im = A.frame(t, v=620, drift=92 / t1, wave=10)
        return K.crop(im, 921, 500, 1.06)
    return draw


def porthole(w=K.W, h=K.H):
    """Рамка иллюминатора не в фокусе: мягкий край овала, за ним — светлая стенка салона."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = (np.abs((xx - w / 2) / 800) ** 2.7 + np.abs((yy - 505) / 560) ** 2.7) ** (1 / 2.7)
    a = np.clip((r - .93) / .10, 0, 1); a = a * a * (3 - 2 * a)
    lip = np.exp(-((r - 1.02) / .035) ** 2)
    c = np.array([214, 200, 196], np.float32) * (1.02 - .22 * np.clip(r - 1, 0, 1))[..., None] - lip[..., None] * 46
    c *= (1 - .18 * xx / w)[..., None]
    return Image.fromarray(np.dstack([np.clip(c, 0, 255), a * 255]).astype(np.uint8), "RGBA")


def wave(T):
    A = Apron(); W = porthole(); t0 = T("waves-0.1")
    def draw(t):
        s = t - t0
        im = A.frame(t, v=420, drift=22, wave=34, t0=t0 - .2)
        out = K.crop(im, 985 + 3 * math.sin(s * 2), 455, 2.45)
        # блик на стекле
        g = np.asarray(out, np.float32)
        yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)
        b = np.exp(-((xx - yy * .5 - 420 - 60 * s) / 120) ** 2) + .6 * np.exp(-((xx - yy * .5 - 640 - 60 * s) / 40) ** 2)
        out = Image.fromarray(np.clip(g + b[..., None] * 26, 0, 255).astype(np.uint8))
        K.paste(out, W, at=(0, 0))
        return out
    return draw


if __name__ == "__main__":
    K.cli({"cart": (0, "big-0.1", cart), "wave": ("waves-0.1", "dont-0.3", wave)}, "plane")
