"""Человек за пультом: набирает номер, чемодан под зелёным светом уезжает по ленте; потом — крупно, герой с клавиатурой.

    python3 -I build/tag_operator.py desk|hero <выход.mp4> [--times …] [--stills "сек,сек"]

desk   types-0.05 → around-0.1   k03: пальцы стучат, на табло встают цифры; на «и чемодан» — k03b, лента поехала
hero   hero-0.05 → old-0.15      k03b крупно: лента уже пустая, свет на человеке, блик на очках
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import road_kit as K  # noqa: E402
from tag_layers import NUMBER, paper_print  # noqa: E402

CASE = [(1092, 380), (1098, 350), (1115, 325), (1145, 311), (1150, 297), (1172, 293), (1190, 300), (1195, 280), (1210, 262), (1235, 254), (1280, 252), (1310, 260), (1328, 280), (1334, 305), (1390, 312), (1412, 330), (1426, 355), (1431, 420), (1436, 560), (1439, 605), (1433, 612), (1439, 640), (1430, 660), (1410, 666), (1395, 655), (1390, 635), (1375, 632), (1370, 648), (1350, 655), (1335, 645), (1335, 633), (1200, 635), (1187, 640), (1187, 660), (1170, 675), (1150, 673), (1137, 655), (1130, 655), (1110, 659), (1095, 645), (1092, 620), (1096, 600), (1089, 588)]
CASE_HOLE = [(1216, 304), (1222, 286), (1240, 278), (1285, 278), (1299, 286), (1304, 304)]
SMALL = {"beige": [(1196, 212), (1215, 206), (1270, 209), (1281, 222), (1281, 244), (1262, 248), (1198, 241)],
         "red": [(1340, 235), (1350, 229), (1370, 225), (1408, 231), (1415, 240), (1414, 269), (1400, 273), (1370, 271), (1341, 265)],
         "blue": [(1545, 275), (1560, 264), (1590, 261), (1640, 261), (1680, 265), (1691, 280), (1691, 300), (1687, 322), (1676, 341), (1650, 338), (1620, 341), (1600, 339), (1558, 333), (1546, 320)]}
FOOT = {"beige": (1238, 245), "red": (1377, 271), "blue": (1619, 338)}
# планки ленты: (номер планки, 0 — ближний край … 1 — дальний) → точка кадра
SLATS = {(0, 0): (1195, 690), (1, 0): (1275, 713), (2, 0): (1358, 742), (3, 0): (1448, 772), (4, 0): (1548, 800), (5, 0): (1668, 838), (6, 0): (1812, 880),
         (-3, 1): (1545, 608), (-2, 1): (1617, 622), (-1, 1): (1690, 637), (0, 1): (1762, 655), (1, 1): (1845, 675), (2, 1): (1940, 694)}
BELT = [(770, 459), (1090, 514), (1290, 556), (1440, 587), (1545, 607), (1690, 636), (1845, 674), (1920, 690), (1920, 912), (1812, 879), (1668, 836), (1548, 799), (1448, 769), (1358, 740), (1275, 712), (1195, 688), (1040, 641), (945, 612), (938, 605), (905, 556), (880, 528), (830, 490)]
WIN = (872, 458, 1.18)                                        # рабочее окно: ноги и пустой пол остаются за кадром


def homography(pairs):
    A = []
    for (a, b), (x, y) in pairs.items():
        A += [[a, b, 1, 0, 0, 0, -x * a, -x * b, -x], [0, 0, 0, a, b, 1, -y * a, -y * b, -y]]
    return np.linalg.svd(np.array(A, float))[2][-1].reshape(3, 3)


def apply(Hm, a, b):
    w = Hm[2, 0] * a + Hm[2, 1] * b + Hm[2, 2]
    return (Hm[0, 0] * a + Hm[0, 1] * b + Hm[0, 2]) / w, (Hm[1, 0] * a + Hm[1, 1] * b + Hm[1, 2]) / w


class Hall:
    def __init__(self):
        self.A, self.B = K.load("k03-operator.png"), K.load("k03b-operator-ok.png")
        holes = np.zeros((K.H, K.W), bool)
        m = {}
        for k, p in SMALL.items():
            m[k] = K.matte(self.B, K.poly(p), r=4, band=5, eps=80)
            holes |= K.grow(m[k] > 0.05, 5)
        self.small = {k: K.bbox(K.cut(self.B, v)) for k, v in m.items()}
        keep = K.grow(K.poly(CASE) > 0, 3)
        self.A0, self.B0 = (Image.fromarray(self._far_empty(im, m, keep).round().astype(np.uint8)) for im in (self.A, self.B))
        case = np.clip(K.poly(CASE) - K.poly(CASE_HOLE), 0, 1)
        self.case_m = K.matte(self.B, case, r=4, band=5, eps=60)
        self.case, self.case_at = K.bbox(K.cut(self.B, self.case_m))
        caseA = np.clip(K.poly(CASE) - K.poly(CASE_HOLE), 0, 1)
        self.front = K.bbox(K.cut(self.A, K.matte(self.A, caseA * (np.mgrid[0:K.H, 0:K.W][0] < 330), r=4, band=4, eps=60)))
        # лента: координаты планок для каждого пикселя
        Hm = homography(SLATS); Hi = np.linalg.inv(Hm)
        self.r = r = (740, 450, 1920, 920)
        yy, xx = np.mgrid[r[1]:r[3], r[0]:r[2]].astype(np.float64)
        self.a, self.b = apply(Hi, xx, yy)
        self.Hm = Hm
        self.bm = (K.poly(BELT, blur=1.0))[r[1]:r[3], r[0]:r[2]]
        self.B1 = self._empty()
        depth = np.array([(1100, .48), (1238, .56), (1377, .66), (1620, 1.0), (1920, 1.5)])
        xs = np.arange(1100, 1960, 2.0)
        self.u = np.concatenate([[0], np.cumsum(2 / np.interp(xs[:-1], *depth.T))]); self.xs = xs
        self.depth = lambda x: float(np.interp(x, *depth.T))
        self.queue = [("blue", 1619, None), ("red", 1377, None), ("beige", 1238, None)] + [(k, None, (i + 1) * 150) for i, k in enumerate(("blue", "red", "blue", "beige", "red", "blue", "beige", "red", "beige", "blue"))]
        self.tone = {3: (1.35, .95, .5), 4: (.35, .95, .75), 6: (.7, .6, 1.2), 7: (.5, .9, 1.25), 10: (1.2, 1.15, 1.1), 12: (.5, 1.1, .8)}
        self.sprites = {}
        ink = paper_print()[560:716 + 56, 766:1048]
        self.mini = Image.fromarray((ink * 255).astype(np.uint8)).resize((58, 32), Image.Resampling.LANCZOS)

    @staticmethod
    def _far_empty(im, m, keep):
        """Дальняя лента без чемоданов: полосы ленты протянуты сквозь дырку по её наклону."""
        g = K.arr(im)
        yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)
        for k, sl in (("beige", .22), ("red", .235), ("blue", .255)):
            hole = K.grow(m[k] > .05, 6) & ~keep
            xs = np.nonzero(hole.any(0))[0]; XL, XR = float(xs[0] - 6), float(xs[-1] + 7)
            soft = K.box(g, 1)
            L, R = K.bilinear(soft, np.full_like(xx, XL), yy + sl * (XL - xx)), K.bilinear(soft, np.full_like(xx, XR), yy + sl * (XR - xx))
            q = K.smooth((xx - XL) / (XR - XL))
            hit = keep[np.clip(yy + sl * (XR - xx), 0, K.H - 1).astype(int), int(XR)]    # справа уже наш чемодан — берём только левый край
            q = (q * (1 - np.clip(K.box(hit.astype(np.float32), 3) * 2, 0, 1)))[..., None]
            a = np.clip(K.box(hole.astype(np.float32), 2) * 1.6, 0, 1)[..., None] * ~keep[..., None]
            g = g * (1 - a) + (L * (1 - q) + R * q) * a
        return g

    def _empty(self):
        """k03b без чемодана: над лентой — полосы соседнего фона, на ленте — те же планки со сдвигом."""
        g = K.arr(self.B0)
        # зелёный свет, нарисованный вокруг чемодана, снимаем: в кадре он едет вместе с чемоданом
        wgt = K.box(K.poly([(1030, 200), (1460, 200), (1920, 560), (1920, 915), (1500, 915), (1030, 700)]), 24)
        ex = np.maximum(g[..., 1] - np.maximum(g[..., 0] * .98, g[..., 2] * .9), 0) * wgt
        g[..., 1] -= ex; g[..., 0] += ex * .22; g[..., 2] += ex * .3
        yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)
        hole = K.grow(self.case_m > 0.03, 7)
        hole |= K.grow(K.poly([(1085, 640), (1440, 640), (1440, 672), (1180, 690), (1085, 668)]) > 0, 3)
        hole |= K.poly([(1185, 238), (1330, 238), (1340, 275), (1185, 275)]) > 0
        XL, XR = 1074.0, 1462.0
        sl = np.interp(yy[:, 0], [200, 320, 480, 540, 600], [0.235, 0.25, 0.19, 0.175, 0.2])[:, None].astype(np.float32)
        soft = K.box(g, 1)
        L, R = K.bilinear(soft, np.full_like(xx, XL), yy + sl * (XL - xx)), K.bilinear(soft, np.full_like(xx, XR), yy + sl * (XR - xx))
        k = np.clip((xx - XL) / (XR - XL), 0, 1)
        k = np.where(yy - 0.2 * (xx - XL) < 455, np.clip(k * 3, 0, 1), k)[..., None]
        out = K.arr(K.seam(g, hole, L * (1 - k) + R * k))
        r = self.r
        sub, h = out[r[1]:r[3], r[0]:r[2]], hole[r[1]:r[3], r[0]:r[2]] & (self.bm > 0.5)
        # планка продолжается сама собой: вдоль неё берём кусок справа от чемодана (для дальних — слева)
        belt = K.poly(BELT) > .97
        bb = np.linspace(-.3, 1.25, 400)
        ia = np.linspace(self.a[h].min() - .01, self.a[h].max() + .01, 260)
        gx, gy = apply(self.Hm, ia[:, None], bb[None])
        ix, iy = np.clip(gx, 0, K.W - 1).astype(int), np.clip(gy, 0, K.H - 1).astype(int)
        free = belt[iy, ix] & ~hole[iy, ix] & (gx > 940)
        tone = lambda c: (c.mean(-1, keepdims=True) * np.array([1.015, .985, 1.03], np.float32))
        # перспектива ленты не идеальна: слева от дырки планки ушли от расчётных — номер планки плавно сводим к обоим краям
        nn = np.arange(-10, 1.0); off = np.array([-1.49, -1.25, -1.13, -1.01, -.93, -.73, -.59, -.47, -.39, -.32, -.27])
        kx = np.clip((1440 - (r[0] + np.arange(sub.shape[1]))) / 365.0, 0, 1)[None]
        num = self.a.copy()
        for _ in range(6):
            num = self.a - kx * np.interp(num, nn, off)
        near = num > -2.94                                       # граница двух заливок — по щели между планками
        fills, wts = [], []
        for side, a, okw in ((free & (gx > 1440), num, near), (free & (gx < 1085) & (bb > .06), num + np.interp(num, nn, off), ~near)):
            n = side.sum(1)
            lo = np.where(n > 0, bb[np.argmax(side, 1)], 0); hi = np.where(n > 0, bb[len(bb) - 1 - np.argmax(side[:, ::-1], 1)], 0)
            lo, hi, w = np.interp(a, ia, lo), np.interp(a, ia, hi), np.interp(a, ia, (n > 6) * 1.0)
            span = np.maximum(hi - lo, .02)
            q = np.abs((self.b - lo + span) % (2 * span) - span)
            sx, sy = apply(self.Hm, a, np.where(lo > self.b, lo + q, hi - np.abs((hi - self.b + span) % (2 * span) - span)))
            fills.append(tone(K.bilinear(g, np.clip(sx, 0, K.W - 2).astype(np.float32), np.clip(sy, 0, K.H - 2).astype(np.float32))))
            wts.append(np.where((w > .98) & okw, 1.0, 0.0))
        fill = np.where(wts[0][..., None] > 0, fills[0], fills[1]).astype(np.float32)
        c0 = 1086 - r[0]; rows = near[:, c0 + 6] & h[:, c0 + 6] & (self.bm[:, c0 - 12] > .9)   # у левого края — яркость соседней планки
        if rows.any():
            fill *= 1 + (sub[rows, c0 - 16:c0 - 6].mean() / fill[rows, c0 + 2:c0 + 12].mean() - 1) * np.where(near, kx ** 3, 0)[..., None].astype(np.float32)
        bw = self.bm[..., None] * np.clip(1.6 - np.abs(self.r[0] + np.arange(sub.shape[1]) - 1265) / 400, 0, 1)[None, :, None]
        base = sub * (1 - bw) + tone(sub) * bw
        okm = h & ((wts[0] + wts[1]) > 0)
        sub2 = K.arr(K.seam(base, okm, np.where(okm[..., None], fill, base)))
        out[r[1]:r[3], r[0]:r[2]] = sub2
        return Image.fromarray(np.clip(out, 0, 255).round().astype(np.uint8))

    def roll(self, im, shift):
        """Лента едет: планки сдвигаются вперёд на shift шагов, свет на ленте стоит на месте."""
        r = self.r
        f = shift % 1.0
        if f < 0.004 or f > 0.996:
            return im
        g = K.arr(im)
        acc = 0
        for o, w in ((-f, 1 - f), (1 - f, f)):
            sx, sy = apply(self.Hm, self.a + o, self.b)
            acc = acc + K.bilinear(g, np.clip(sx, 0, K.W - 2).astype(np.float32), np.clip(sy, 0, K.H - 2).astype(np.float32)) * np.float32(w)
        sub = g[r[1]:r[3], r[0]:r[2]]
        m = self.bm[..., None]
        g[r[1]:r[3], r[0]:r[2]] = sub * (1 - m) + acc * m
        return Image.fromarray(np.clip(g, 0, 255).round().astype(np.uint8))

    def far(self, im, dt):
        """Чемоданы на дальней ленте едут к нам."""
        for i, (k, x0, lag) in enumerate(self.queue):
            u = (np.interp(x0, self.xs, self.u) if x0 else 10 - lag) + 74 * dt
            if u < 0 or u > self.u[-1]:
                continue
            x = float(np.interp(u, self.u, self.xs)); d = self.depth(x)
            y = float(np.interp(x, [1100, 1238, 1377, 1620, 1760, 1920], [222, 245, 271, 338, 377, 422]))
            sp, at = self.small[k]
            if i in self.tone:
                if i not in self.sprites:
                    a = np.asarray(sp, np.float32).copy(); g = a[..., :3].mean(-1, keepdims=True)
                    a[..., :3] = np.clip(g * np.array(self.tone[i], np.float32) * 1.05, 0, 255)
                    self.sprites[i] = Image.fromarray(a.astype(np.uint8), "RGBA")
                sp = self.sprites[i]
            s = d / self.depth(FOOT[k][0])
            K.paste(im, sp, K.pose((FOOT[k][0] - at[0], FOOT[k][1] - at[1]), (x, y), 0, s), alpha=K.clamp(u / 30))
        return im

    def barcode(self, im, c, deg):
        """Штрихкод на маленькой белой бирке (там, где бумага видна)."""
        w, h = self.mini.size
        t = math.radians(deg)
        x0, y0, x1, y1 = c[0] - 45, c[1] - 40, c[0] + 45, c[1] + 40
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        u, v = (xx - c[0]) * math.cos(t) + (yy - c[1]) * math.sin(t) + w / 2, -(xx - c[0]) * math.sin(t) + (yy - c[1]) * math.cos(t) + h / 2
        ink = K.bilinear(np.asarray(self.mini, np.float32) / 255, u, v) * (u > 0) * (v > 0) * (u < w - 1) * (v < h - 1)
        g = np.asarray(im.crop((x0, y0, x1, y1)), np.float32)
        white = np.clip((g.min(-1) - 165) / 30, 0, 1)
        im.paste(Image.fromarray((g * (1 - .8 * (ink * white)[..., None])).round().astype(np.uint8)), (x0, y0))
        return im


def tap(im, rect, fingers, lift):
    """Пальцы стучат: кончики приподнимаются на несколько пикселей, ладонь на месте."""
    x0, y0, x1, y1 = rect
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    w = np.clip((yy - y0 - 8) / (y1 - y0 - 26), 0, 1)
    w = w * w * np.clip((y1 - 2 - yy) / 14, 0, 1)
    f = np.zeros_like(xx)
    for (x, _), a in zip(fingers, lift):
        f += a * np.exp(-((xx - x) / 13) ** 2)
    f *= w
    if np.abs(f).max() > .05:
        im.paste(Image.fromarray(np.clip(K.warp(im, np.zeros_like(f), f, rect), 0, 255).round().astype(np.uint8)), (x0, y0))
    return im


def panel(n, t, ok):
    """Табло номера: n цифр набрано, ok 0…1 — позеленело. Только цифры и галочка."""
    s, w, h = 2, 812, 132
    im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    col = tuple(int(K.lerp(a, b, ok)) for a, b in zip((255, 196, 84), (92, 240, 150)))
    d.rounded_rectangle([0, 0, w * s - 1, h * s - 1], 30 * s, fill=(12, 20, 38, 232), outline=(*col, 235), width=4 * s)
    f = ImageFont.truetype(K.FONT, 74 * s)
    for i in range(10):
        x = (52 + i * 64) * s
        if i < n:
            d.text((x, h * s / 2), NUMBER[i], font=f, fill=(*col, 255), anchor="mm")
        else:
            on = i == n and (t * 3) % 1 < .6
            d.rounded_rectangle([x - 19 * s, (h / 2 + 22) * s, x + 19 * s, (h / 2 + 29) * s], 3 * s, fill=(*col, 255 if on else 90))
    c = ((w - 74) * s, h * s / 2); r = 40 * s * (K.back(ok) if ok else 0)
    if ok > 0.05:
        d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(46, 190, 104, 255))
        d.line([(c[0] - r * .45, c[1]), (c[0] - r * .1, c[1] + r * .36), (c[0] + r * .48, c[1] - r * .34)], fill=(255, 255, 255, 255), width=max(int(r * .2), 1), joint="curve")
    else:
        for k in range(3):                                      # ожидание: три точки бегут
            a = .35 + .65 * max(0, math.sin(t * 7 - k * .9))
            d.ellipse([c[0] + (k - 1) * 24 * s - 7 * s, c[1] - 7 * s, c[0] + (k - 1) * 24 * s + 7 * s, c[1] + 7 * s], fill=(*col, int(255 * a)))
    return im.resize((w, h), Image.Resampling.LANCZOS)


def key_times(a, b):
    """Десять нажатий между a и b с живой неровностью."""
    j = [0, .2, -.15, .1, -.1, .25, -.2, .1, -.05, 0]
    return [a + (b - a) * (i + .55 * j[i]) / 9 for i in range(10)]


def soft_light(im, c, r, color, k, squash=1.0):
    if k < .01:
        return im
    f = K.glow((K.W // 8, K.H // 8), (c[0] / 8, c[1] / 8), r / 8, color, k, squash)
    f = np.stack([np.asarray(Image.fromarray(f[..., i]).resize((K.W, K.H), Image.Resampling.BILINEAR)) for i in range(3)], -1)
    return Image.fromarray(K.screen(im, f).round().astype(np.uint8))


def desk(T):
    W = Hall(); t0, t_back = T("types-0.05"), T("back-0.06")
    keys = key_times(T("types+0.12"), max(T("minutes-0.1"), T("types+1.3")))
    t_ok, t_go = keys[-1] + .22, t_back + .16
    t_out = max(T("around-0.1") - .15, t_go + 1.0)
    gap = lambda x: (712 + .312 * (x - 1275)) - (553 + .2105 * (x - 1275))
    fa, fb = [(474, 0), (507, 0), (530, 0), (553, 0)], [(410, 0), (438, 0), (463, 0), (487, 0)]

    def draw(t):
        second = t >= t_back
        go = max(t - t_go, 0) / (t_out - t_go)
        im = (W.B1 if second else W.A0).copy()
        W.far(im, t - t0)
        n = sum(t >= k for k in keys)
        last = max([k for k in keys if k <= t], default=-9)
        if second:
            x = 1265 + 740 * go ** 1.7
            a0, a1 = apply(np.linalg.inv(W.Hm), 1265., 640.)[0], apply(np.linalg.inv(W.Hm), x, 640 + .262 * (x - 1265))[0]
            im = W.roll(im, a1 - a0)
            s = gap(x) / gap(1265)
            y = 655 + .262 * (x - 1265) + (1.5 * math.sin(t * 21) if 0 < go < 1 else 0)
            lamp = .30 + .5 * K.bump(t, t_back + .03, .03, .7)
            im = soft_light(im, (x - 90, y - 330), 330 * s, (70, 255, 130), lamp * .62)
            im = soft_light(im, (x + 40, y + 20), 330 * s, (70, 255, 120), lamp, .22)
            K.paste(im, W.case, K.pose((1265 - W.case_at[0], 655 - W.case_at[1]), (x, y), swing(t, t_go, -1.2), s))
        else:
            K.paste(im, W.front[0], at=W.front[1])
            W.barcode(im, (1133, 367), 24.5)
            order = [1, 3, 0, 2, 1, 2, 3, 0, 2, 1]
            lift = [0] * 4
            for i, k in enumerate(keys):                        # палец поднимается перед ударом и бьёт в момент цифры
                lift[order[i]] += 6.5 * max(0, 1 - abs(t - k + .07) / .075)
            tap(im, (440, 538, 585, 628), fa, lift)
            im = soft_light(im, (430, 420), 420, (90, 170, 255), .17 + .05 * math.sin(t * 9) + .22 * K.bump(t, last, .01, .2))
        ok = K.ramp(t, t_ok, t_ok + .22)
        p = K.back(K.ramp(t, t0 + .02, t0 + .24), 1.5) * (1 - K.smooth(K.ramp(t, t_go + .35, t_go + .6)))
        out = K.crop(im, WIN[0] + 4 * math.sin(t * .9), WIN[1] + 2 * math.sin(t * .7), WIN[2] + .035 * K.smooth(K.ramp(t, t0, t_back)) * (not second))
        if p > .02:
            pn = panel(n, t, ok)
            z = (.9 + .1 * p) * (1 + .035 * K.bump(t, last, .01, .12) + .06 * K.bump(t, t_ok, .02, .3))
            K.paste(out, pn, K.pose((pn.width / 2, pn.height / 2), (1385, 118 - 190 * (1 - min(p, 1))), 0, z), alpha=min(p, 1))
        return out
    return draw


def swing(t, t0, amp, f=1.9, tau=.35):
    return 0.0 if t < t0 else amp * math.exp(-(t - t0) / tau) * math.sin(2 * math.pi * f * (t - t0))


def star(im, c, r, k):
    """Блик-звёздочка на очках."""
    if k < .02:
        return im
    n = int(r * 2) + 2
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) - n / 2
    a = .3
    u, v = xx * math.cos(a) + yy * math.sin(a), -xx * math.sin(a) + yy * math.cos(a)
    f = np.exp(-np.abs(u) / (r * .03) - np.abs(v) / (r * .32)) + np.exp(-np.abs(v) / (r * .03) - np.abs(u) / (r * .32)) + .8 * np.exp(-(u * u + v * v) / (r * .13) ** 2)
    x, y = int(c[0] - n / 2), int(c[1] - n / 2)
    bx = (max(x, 0), max(y, 0), min(x + n, im.width), min(y + n, im.height))
    g = np.asarray(im.crop(bx), np.float32)
    f = f[bx[1] - y:bx[3] - y, bx[0] - x:bx[2] - x, None]
    im.paste(Image.fromarray(np.clip(g + 255 * k * f * np.array([1, .97, .86]), 0, 255).astype(np.uint8)), bx[:2])
    return im


def hero(T):
    W = Hall(); t0, t_kb, t1 = T("hero-0.05"), T("keyb"), T("old-0.15")
    fb = [(412, 0), (440, 0), (465, 0), (487, 0)]
    hits = [t_kb + .05 + .13 * i for i in range(7)]
    yy, xx = np.mgrid[0:K.H // 8, 0:K.W // 8].astype(np.float32) * 8
    # луч сверху на человека: остальное чуть темнее
    cone = np.clip(1.25 - np.abs(xx - 520 - (yy - 300) * .02) / (230 + yy * .42), 0, 1)
    cone = np.asarray(Image.fromarray(cone * cone * (3 - 2 * cone)).resize((K.W, K.H), Image.Resampling.BILINEAR))[..., None]

    def draw(t):
        im = W.B1.copy()
        W.far(im, t - t0 + 1.2)
        im = W.roll(im, (t - t0) * 1.15)
        lift = [0] * 4
        for i, k in enumerate(hits):
            lift[(i * 3 + 1) % 4] += 5.5 * max(0, 1 - abs(t - k + .07) / .075)
        tap(im, (385, 560, 522, 632), fb, lift)
        k = K.smooth(K.ramp(t, t0, t0 + .5))
        g = K.arr(im)
        gray = g.mean(-1, keepdims=True)
        dim = g * .62 + gray * .1
        lit = g * np.array([1.1, 1.05, .96], np.float32) + 6
        im = Image.fromarray(np.clip(g * (1 - k) + (dim * (1 - cone) + lit * cone) * k, 0, 255).round().astype(np.uint8))
        im = star(im, (563, 183), 150, K.bump(t, t0 + .62, .12, .9) * (.9 + .1 * math.sin(t * 30)))
        return K.crop(im, 650 + 5 * math.sin(t * .8), 418 - 6 * K.ramp(t, t0, t1), 1.68 + .05 * K.smooth(K.ramp(t, t0, t1)))
    return draw


if __name__ == "__main__":
    K.cli({"desk": ("types-0.05", "around-0.1", desk), "hero": ("hero-0.05", "old-0.15", hero)}, "tag")
