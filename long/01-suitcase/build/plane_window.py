"""У иллюминатора (k06 → k06b): тележка подъезжает к окну, бирка «машет», друг машет в ответ.

    python3 -I build/plane_window.py window|bye <выход.mp4> [--times …] [--stills "сек,сек"]

window   there-0.1 → waves-0.1   тележка въезжает под окно, друг подпрыгивает от восторга
bye      dont-0.3 → END          k06b: друг машет; на «Это была бирка» рука замирает и опускается
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import road_kit as K  # noqa: E402
from plane_hold import sway  # noqa: E402

CART = [(110, 440), (122, 428), (205, 400), (216, 401), (300, 424), (321, 436), (323, 500), (329, 512), (322, 530), (318, 540), (316, 556), (302, 572), (268, 612), (244, 634), (226, 634), (150, 598), (112, 545), (114, 520), (112, 500)]
GLASS = [(112, 200), (104, 260), (101, 320), (99, 400), (103, 460), (113, 525), (129, 578), (150, 614), (180, 638), (215, 648), (255, 644), (298, 624), (330, 594), (352, 560), (378, 500), (398, 440), (410, 380), (415, 300), (412, 200)]
HAND_A = [(292, 372), (296, 362), (306, 364), (315, 385), (316, 330), (325, 321), (333, 328), (337, 340), (339, 318), (346, 310), (355, 315), (358, 340), (366, 328), (376, 327), (384, 340), (382, 440), (396, 418), (408, 418), (406, 432), (396, 460), (384, 492), (400, 520), (440, 560), (480, 600), (480, 700), (360, 620), (345, 575), (326, 545), (328, 515), (316, 500), (306, 470)]
HAND_B = [(276, 358), (283, 354), (291, 359), (309, 392), (316, 388), (290, 338), (290, 326), (297, 321), (306, 326), (326, 366), (332, 376), (308, 318), (309, 308), (317, 304), (325, 310), (350, 372), (356, 372), (338, 316), (338, 306), (346, 301), (353, 306), (372, 340), (385, 398), (390, 392), (392, 372), (402, 358), (414, 358), (414, 368), (408, 384), (404, 412), (394, 436), (386, 462), (393, 482), (392, 500), (372, 506), (348, 508), (342, 488), (338, 478), (322, 458), (306, 428), (304, 404)]
CUFF = [(333, 502), (338, 494), (347, 506), (372, 502), (390, 488), (396, 473), (405, 474), (414, 500), (440, 540), (480, 600), (480, 720), (380, 640), (340, 560)]
WRIST = (366, 492)


class Window:
    def __init__(self):
        self.A, self.B = K.load("k06-window.png"), K.load("k06b-deadpan.png")
        handB = K.matte(self.B, K.poly(HAND_B), r=3, band=4, eps=60)
        cart = K.poly(CART, blur=1.0)
        cm = np.clip(cart - K.grow(handB > .3, 2), 0, 1)
        # тень тележки: полупрозрачная, остальное — как есть
        self.cart, self.cart_at = K.bbox(K.cut(self.B, cm))
        glass = K.poly(GLASS, blur=1.2)
        self.glass = glass[..., None]
        gb = K.arr(self.B)
        hole = K.grow(cart > .03, 5) | K.grow(K.poly([(150, 560), (320, 540), (330, 560), (250, 640), (200, 632)]) > 0, 3) | K.grow(handB > .05, 5)
        src = glass > .9
        # асфальт: ровный цвет по краям дыры + зерно соседнего куска
        base = gb.copy()
        rim = (glass < .98) & (np.mgrid[0:K.H, 0:K.W][1] < 395)
        known = ~hole & ~rim
        fill = K.diffuse(np.where(known[..., None], gb, 0), ~known)
        yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)
        self.tarmac = np.clip(np.where((hole | rim)[..., None] & (glass > .01)[..., None], fill + np.random.default_rng(1).normal(0, 1.6, gb.shape[:2])[..., None], gb), 0, 255).astype(np.float32)
        # правый край окна за рукой: полосы рамы — вдоль их наклона
        sl = -.16
        xs = lambda y0: xx + sl * (y0 - yy)
        up = K.bilinear(gb, np.clip(xx - sl * (yy - 285), 0, K.W - 1).astype(np.float32), np.full_like(yy, 285))
        right = np.clip((xx - (404 - .13 * (yy - 300))) / 6, 0, 1)[..., None]
        plateB = np.where(hole[..., None], self.tarmac * (1 - right) + up * right, gb)
        self.plateB = np.clip(plateB, 0, 255)
        self.handB, self.handB_at = K.bbox(K.cut(self.B, handB))
        self.cuffB = K.bbox(K.cut(self.B, K.poly(CUFF, blur=.8)))
        ha = K.matte(self.A, K.poly(HAND_A), r=3, band=4, eps=60)
        self.handA = K.bbox(K.cut(self.A, ha))
        # в k06 по стеклу остались следы пальцев — берём стекло из чистой дорисовки
        self.tag = self._tag()

    @staticmethod
    def _tag():
        s = 6
        im = Image.new("RGBA", (18 * s, 30 * s), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.line([(9 * s, 1 * s), (9 * s, 8 * s)], fill=(250, 246, 240, 255), width=int(1.3 * s))
        d.polygon([(5 * s, 7 * s), (13 * s, 7 * s), (16 * s, 10 * s), (16 * s, 28 * s), (2 * s, 28 * s), (2 * s, 10 * s)], fill=(252, 250, 246, 255), outline=(120, 105, 100, 255), width=int(.9 * s))
        for i, w in enumerate((1, 2, 1, 1, 2)):
            x = (4.4 + i * 2.1) * s
            d.rectangle([x, 15 * s, x + w * .7 * s, 23 * s], fill=(70, 62, 66, 255))
        return im

    def outside(self, im, t, go, wag):
        """go 1 → 0: тележка ещё за краем окна → стоит под окном. Рисуем за стеклом."""
        x0, y0, x1, y1 = 90, 190, 425, 660
        g = Image.fromarray(self.tarmac[y0:y1, x0:x1].round().astype(np.uint8))
        ox, oy = -232 * go, -116 * go
        z = 1 - .16 * go
        b = (.9 * math.sin(t * 23) + .6 * math.sin(t * 37)) * (.35 + .65 * (go > 0.01))
        px, py = 215 - self.cart_at[0], 520 - self.cart_at[1]
        K.paste(g, self.cart, K.pose((px, py), (215 + ox - x0, 520 + oy + b - y0), .5 * math.sin(t * 5.3) * min(go * 4, 1), z))
        tx, ty = 284 + ox - x0, 436 + oy + b - y0
        K.paste(g, self.tag, K.pose((9 * 6, 6), (215 - x0 + ox + (284 - 215) * z, 520 - y0 + oy + b + (437 - 520) * z), wag, z / 6 * 1.15))
        m = self.glass[y0:y1, x0:x1]
        base = np.asarray(im.crop((x0, y0, x1, y1)), np.float32)
        im.paste(Image.fromarray((base * (1 - m) + np.asarray(g, np.float32) * m).round().astype(np.uint8)), (x0, y0))
        return im


def sun(im, t, k=1.0):
    """Солнечный блик медленно ползёт по спинкам кресел."""
    yy, xx = np.mgrid[0:K.H // 4, 0:K.W // 4].astype(np.float32) * 4
    u = xx - yy * .55
    f = sum(a * np.exp(-((u - c - 46 * t) / w) ** 2) for a, c, w in ((1, 620, 60), (.7, 800, 34), (.9, 1240, 70)))
    f = np.asarray(Image.fromarray(f).resize((K.W, K.H), Image.Resampling.BILINEAR))[..., None]
    g = K.arr(im)
    return Image.fromarray(np.clip(g * (1 + .13 * k * f) + f * 5 * k, 0, 255).astype(np.uint8))


def window(T):
    W = Window(); t0, t_ours = T("there-0.1"), T("ours")
    def draw(t):
        s = t - t0
        im = W.A.copy()
        go = (1 - K.clamp(s / max(t_ours + .35 - t0, .8))) ** 1.7
        W.outside(im, t, go, 20 * math.sin(t * 9) + 6 * math.sin(t * 15))
        K.paste(im, W.handA[0], at=W.handA[1])
        hop = 9 * abs(math.sin(s * 6.3)) * K.ramp(t, t_ours - .1, t_ours) + 2.5 * math.sin(s * 3)
        sway(im, (300, 10, 1000, 860), (600, 330), (260, 330), 0, hop)
        sway(im, (1040, 300, 1660, 980), (1330, 640), (220, 260), 0, 2.2 * math.sin(s * 2.0))
        im = sun(im, s)
        return K.crop(im, 560, 428, 1.7)
    return draw


def bye(T):
    W = Window(); t0, t_was = T("dont-0.3"), T("was+0.25")
    def draw(t):
        s = t - t0
        im = Image.fromarray(W.plateB.round().astype(np.uint8))
        calm = K.smooth(K.ramp(t, t_was, t_was + .55))
        W.outside(im, t, 0.0, (17 * math.sin(t * 9) + 5 * math.sin(t * 15)) * (1 - .75 * calm))
        a = 15 * math.sin(s * 2 * math.pi * 1.75) * (1 - calm) - 4 - 26 * K.smooth(K.ramp(t, t_was + .45, t_was + 1.1))
        h, at = W.handB, W.handB_at
        piv = (WRIST[0] - at[0], WRIST[1] - at[1])
        K.paste(im, h, K.pose(piv, (WRIST[0] + 1, WRIST[1] + 12), a * .6))
        K.paste(im, h, K.pose(piv, WRIST, a))
        K.paste(im, W.cuffB[0], at=W.cuffB[1])
        sway(im, (390, 60, 1000, 860), (620, 360), (230, 320), 0, 3.5 * math.sin(s * 5.5) * (1 - calm) + 5 * calm)
        sway(im, (1040, 300, 1660, 980), (1330, 640), (220, 260), 0, 2.2 * math.sin(s * 1.9))
        im = sun(im, s + 2.5)
        return K.crop(im, 940, 520, 1.045)
    return draw


if __name__ == "__main__":
    K.cli({"window": ("there-0.1", "waves-0.1", window), "bye": ("dont-0.3", "END", bye)}, "plane")
