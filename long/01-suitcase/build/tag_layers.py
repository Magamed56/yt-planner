"""Слои крупного плана бирки (k02 мятая / k02b ровная): чистый фон, чемодан, верёвка, бумага, старые бирки.

Бирка живёт в координатах ровной картинки k02b. Мятая k02 развёрнута в те же координаты, поэтому расправление —
это движение одной и той же бумаги (поворот вокруг люверса + выпрямление контура + волна разглаживания), а не наплыв.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import road_kit as K

EYE = (914.0, 312.0)                       # люверс на ровной картинке
TILT = 14.0                                # на мятой бирка отклонена на столько градусов
NUMBER = "4072915386"                      # тот же номер, что на табло рамки в 3D
B_OUT = [(805, 258), (910, 257), (1012, 258), (1050, 297), (1088, 338), (1089, 460), (1089, 580), (1089, 700), (1088, 820), (1060, 852), (910, 853), (755, 853), (724, 815), (724, 700), (725, 590), (726, 460), (726, 338), (765, 297)]
A_OUT = [(838, 219), (945, 244), (1050, 270), (1074, 291), (1089, 322), (1062, 458), (1030, 568), (1000, 700), (967, 840), (925, 878), (780, 852), (640, 827), (611, 775), (632, 677), (660, 575), (696, 440), (754, 298), (790, 258)]
CORD = [(850, 31), (870, 17), (890, 13), (905, 19), (918, 17), (935, 15), (950, 23), (963, 40), (973, 65), (981, 100), (982, 140), (976, 185), (967, 225), (959, 258), (944, 259), (943, 275), (940, 296), (930, 308), (912, 313), (901, 308), (896, 290), (893, 262), (890, 240), (884, 215), (880, 187), (899, 187), (908, 205), (918, 226), (922, 200), (925, 170), (925, 140), (920, 105), (912, 75), (903, 52), (893, 38), (875, 34)]
CORD_GAP = [(925, 42), (936, 65), (944, 95), (949, 130), (950, 170), (949, 205), (955, 180), (957, 130), (954, 95), (947, 62), (935, 42)]
CORD_A = [(890, 215), (914, 228), (952, 232), (962, 250), (953, 282), (946, 300), (925, 312), (905, 312), (898, 290), (894, 250)]
CASE = [(0, 218), (300, 219), (352, 219), (352, 180), (365, 140), (395, 95), (440, 60), (500, 40), (590, 32), (760, 29), (900, 33), (1020, 42), (1100, 65), (1150, 105), (1185, 155), (1200, 215), (1205, 240), (1300, 244), (1400, 262), (1470, 290), (1520, 325), (1548, 365), (1556, 405), (1567, 445), (1568, 560), (1567, 634), (1580, 640), (1578, 705), (1620, 725), (1645, 765), (1650, 810), (1635, 860), (1600, 892), (1560, 898), (1505, 885), (1470, 850), (1456, 815), (1400, 838), (1100, 866), (700, 900), (300, 932), (0, 957)]
HANDLE_HOLE = [(514, 246), (520, 222), (545, 197), (575, 189), (700, 186), (900, 186), (1010, 187), (1030, 205), (1040, 235), (1000, 236), (900, 231), (700, 226), (560, 222), (514, 222)]


def paper_print(seed=3, number=NUMBER, top=560, high=156, plane=True):
    """Штрихкод и номер: маска краски 0…1 в координатах ровной бирки."""
    im = Image.new("L", (K.W, K.H), 0)
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)
    x = 772
    while x < 1042:
        w = int(rng.choice([3, 3, 5, 8]))
        d.rectangle([x, top, min(x + w, 1042), top + high], fill=255)
        x += w + int(rng.choice([4, 4, 6, 9]))
    f = ImageFont.truetype(K.FONT, 39)
    for i, c in enumerate(number):
        d.text((772 + i * 30, top + high + 36), c, font=f, fill=255, anchor="mm")
    if plane:
        d.rounded_rectangle([772, 398, 1042, 410], 5, fill=255)
        _plane(d, (907, 480), 46, 255)
    return K.arr(im.filter(ImageFilter.GaussianBlur(0.7))) / 255


def _plane(d, c, r, fill):
    """Значок самолёта (знак, не слово)."""
    p = [(0, -1), (.1, -.85), (.13, -.3), (.95, .25), (.95, .42), (.13, .16), (.1, .62), (.36, .84), (.36, .97), (0, .86), (-.36, .97), (-.36, .84), (-.1, .62), (-.13, .16), (-.95, .42), (-.95, .25), (-.13, -.3), (-.1, -.85)]
    a = math.radians(90)
    d.polygon([(c[0] + r * (x * math.cos(a) - y * math.sin(a)), c[1] + r * (x * math.sin(a) + y * math.cos(a))) for x, y in p], fill=fill)


class Layers:
    def __init__(self, parts=("tag", "bg")):
        A, B = K.load("k02-tag-crumpled.png"), K.load("k02b-tag-smooth.png")
        a, b = K.arr(A), K.arr(B)
        mA, mB = K.matte(A, K.poly(A_OUT), r=5, band=7, eps=60), K.matte(B, K.poly(B_OUT), r=5, band=7, eps=60)
        cord = np.clip(K.poly(CORD, blur=0.8) - K.poly(CORD_GAP, blur=0.8), 0, 1)
        yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)

        # ---- чемодан без бирки: снаружи бирки — настоящие пиксели, под ней — рёбра, протянутые слева направо
        light = np.maximum(a, b)                                 # тени двух бирок лежат в разных местах — берём светлое
        oA, oB = K.grow(mA > 0.05, 8), K.grow(mB > 0.05, 8)
        base = np.where(oA[..., None], b, np.where(oB[..., None], a, light))
        XL, XR = 680, 1102                                       # здесь обе картинки видят сам чемодан
        hole = (oA & oB) | ((xx > XL) & (xx < 735) & oA & (yy > 250)) | ((xx > 1060) & (xx < XR) & (yy > 262) & (yy < 880) & oB)
        slope = np.interp(np.arange(K.H), [240, 400, 480, 900], [0.0, -0.03, -0.058, -0.075])[:, None].astype(np.float32)
        k = np.clip((xx - XL) / (XR - XL), 0, 1)[..., None]
        fill = K.bilinear(base, np.full_like(xx, XL), yy + slope * (XL - xx)) * (1 - k) + K.bilinear(base, np.full_like(xx, XR), yy + slope * (XR - xx)) * k
        soft = np.clip(K.box(hole.astype(np.float32), 3) * 2 - 0.5, 0, 1)[..., None] * (hole | oA | oB)[..., None]
        soft = np.where(hole[..., None], 1.0, 0.0)
        clean = base * (1 - soft) + fill * soft
        keep = cord[..., None]
        self.clean = Image.fromarray(np.clip(clean * (1 - keep) + b * keep, 0, 255).round().astype(np.uint8))
        self.cord = K.cut(B, cord)

        # ---- бумага: обе картинки в координатах ровной бирки
        x0, y0, x1, y1 = self.box = (640, 190, 1180, 920)
        self.gx, self.gy = xx[y0:y1, x0:x1], yy[y0:y1, x0:x1]
        t = math.radians(-TILT)
        ux = lambda p: (EYE[0] + (p[0] - EYE[0] - 7) * math.cos(t) - (p[1] - EYE[1] - 1) * math.sin(t), EYE[1] + (p[0] - EYE[0] - 7) * math.sin(t) + (p[1] - EYE[1] - 1) * math.cos(t))
        src, dst = B_OUT + [(914, 312), (880, 312), (948, 312), (914, 345)], [ux(p) for p in A_OUT] + [(914, 312), (880, 312), (948, 312), (914, 345)]
        fx, fy = K.tps(src, dst)(self.gx.astype(float), self.gy.astype(float))
        self.dx, self.dy = (fx - self.gx).astype(np.float32), (fy - self.gy).astype(np.float32)   # на сколько смята точка (уже без наклона)
        ax, ay = self._to_screen(self.gx + self.dx, self.gy + self.dy, TILT, 7, 1)
        ax, ay = ax.astype(np.float32), ay.astype(np.float32)
        pa, pb = self._no_cord(a, K.poly(CORD_A)), self._no_cord(b, K.poly(CORD))
        self.texA, self.texB = K.bilinear(pa, ax, ay), pb[y0:y1, x0:x1].copy()
        self.alA, self.alB = K.bilinear(mA, ax, ay), mB[y0:y1, x0:x1].copy()
        ink = paper_print()
        lum = K.box(self.texA.mean(-1), 5)
        gy_, gx_ = np.gradient(K.box(lum, 4))
        n = 11 / (np.percentile(np.hypot(gx_, gy_), 97) + 1e-3)
        inkA = K.bilinear(ink, self.gx + np.clip(gx_ * n, -16, 16), self.gy + np.clip(gy_ * n, -16, 16))
        inkB = ink[y0:y1, x0:x1]
        tint = np.array([0.24, 0.2, 0.22], np.float32)
        self.plain = self.texB.copy()
        self.texA *= 1 - inkA[..., None] * (1 - tint) * 0.9
        self.texB *= 1 - inkB[..., None] * (1 - tint) * 0.9
        if "bg" in parts:
            self._background(b)

    def _to_screen(self, x, y, deg, sx=0.0, sy=0.0):
        t = math.radians(deg); c, s = math.cos(t), math.sin(t)
        return EYE[0] + sx + (x - EYE[0]) * c - (y - EYE[1]) * s, EYE[1] + sy + (x - EYE[0]) * s + (y - EYE[1]) * c

    def _no_cord(self, g, m):
        """Убрать верёвку с бумаги: бумага дотягивается с боков, внутри люверса остаётся тьма."""
        hole = (m > 0.02)
        y0, y1, x0, x1 = 200, 330, 850, 1000
        sub, h = g[y0:y1, x0:x1].copy(), K.grow(hole, 4)[y0:y1, x0:x1]
        yy, xx = np.mgrid[y0:y1, x0:x1]
        ring = np.hypot(xx - EYE[0] - (7 if g[313, 921].sum() and m is not None and hole[228, 914] and not hole[150, 940] else 0), yy - EYE[1])
        fill = K.diffuse(sub, h | (ring < 38))
        h2 = h & (ring > 36)
        sub[h2] = fill[h2]
        inner = h & (ring <= 24)
        sub[inner] = (26, 20, 20)
        rim = h & (ring > 24) & (ring <= 36)
        sub[rim] = np.array([150, 112, 62]) * (0.75 + 0.45 * np.cos((ring[rim] - 29) / 5))[:, None]
        out = g.copy(); out[y0:y1, x0:x1] = sub
        return out

    def _background(self, b):
        """Зал и лента без чемодана: размытый зал — построчно справа, лента — вдоль её полос."""
        case = K.poly(CASE)
        case = np.clip(case - K.poly(HANDLE_HOLE), 0, 1)
        self.case_m = np.maximum(K.matte(self.clean, case, r=5, band=6, eps=60), K.poly(CORD, blur=0.8))
        yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)
        h = K.grow(case > 0.05, 16) | K.grow(K.poly(CORD) > 0, 6) | (K.poly(CORD_GAP) > 0)
        h |= (yy > 175) & (yy < 262) & (xx > 470) & (xx < 1110)
        h |= (yy > 600) & (yy < 1062 - xx * 0.07) & (xx < 1700)      # контактная тень под чемоданом
        g = K.arr(self.clean)
        sx = K.tri(xx, 1705, 1912).astype(np.float32)
        tilt = lambda y: np.interp(y, [520, 608, 670, 750, 890], [0, -0.014, -0.0635, -0.0722, -0.0735]).astype(np.float32)   # наклон полос ленты
        y0 = yy
        for _ in range(8):
            y0 = yy - tilt(y0) * (xx - 1800)
        from_y = y0 + tilt(y0) * (sx - 1800)
        belt = K.bilinear(g, sx, from_y)
        soft = K.box(K.box(g, 12), 12)
        ha, hx = K.tri(xx, 1262, 1905).astype(np.float32), K.tri(xx, 1600, 1905).astype(np.float32)
        edge = (463 + 0.11 * (hx - 1585) - 466) * np.clip((yy - 250) / 90, 0, 1)   # дальний край ленты выпрямлен
        up = np.clip((262 - yy) / 40, 0, 1)[..., None]
        hall = K.bilinear(soft, ha, yy) * up + K.bilinear(soft, hx, yy + edge) * (1 - up)
        wide = K.hblur(hall, 60)
        q = np.clip((yy - 250) / 60, 0, 1)[..., None] * np.clip((xx[..., None] * -1 + 1560) / 60, 0, 1)
        hall = hall * (1 - q) + wide * q
        near = K.hblur(K.bilinear(g, hx, yy + edge), 40)
        w1, w2 = np.clip((yy - 455) / 10, 0, 1)[..., None], np.clip((from_y - 512) / 90, 0, 1)[..., None]
        fill = (hall * (1 - w1) + near * w1) * (1 - w2) + belt * w2
        self.bg = K.seam(g, h, fill)
        self.case = K.cut(self.clean, self.case_m)

    # ---------------- кадр ----------------
    def paper(self, s, deg=0.0, wave=None, print_=True):
        """Бирка RGBA (премультиплицированная, весь кадр не нужен): s — 0 мятая … 1 ровная. → (картинка, прямоугольник)."""
        x0, y0, x1, y1 = 540, 180, 1190, 930
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        ang = TILT * (1 - K.smooth(s)) + deg
        off = 7 * (1 - s)
        t = math.radians(-ang); c, sn = math.cos(t), math.sin(t)
        px, py = EYE[0] + (xx - EYE[0] - off) * c - (yy - EYE[1]) * sn, EYE[1] + (xx - EYE[0] - off) * sn + (yy - EYE[1]) * c
        gx0, gy0, gx1, gy1 = self.box

        def flat(v):                                             # волна разглаживания: сверху вниз
            u = np.clip((v - 258) / 600, 0, 1)
            z = np.clip((s * 1.55 - u * 0.55), 0, 1)
            return z * z * (3 - 2 * z)
        qx, qy = px, py
        for _ in range(3):
            k = 1 - flat(qy)
            sx, sy = K.bilinear(self.dx, qx - gx0, qy - gy0), K.bilinear(self.dy, qx - gx0, qy - gy0)
            qx, qy = px - sx * k, py - sy * k
        m = flat(qy)[..., None]
        u, v = qx - gx0, qy - gy0
        inside = (u > 1) & (v > 1) & (u < gx1 - gx0 - 2) & (v < gy1 - gy0 - 2)
        col = K.bilinear(self.texA, u, v) * (1 - m) + K.bilinear(self.texB, u, v) * m
        al = (K.bilinear(self.alA, u, v) * (1 - m[..., 0]) + K.bilinear(self.alB, u, v) * m[..., 0]) * inside
        if 0 < s < 1:                                            # свет скользит по разглаженной полосе
            front = np.exp(-((m[..., 0] - 0.5) / 0.22) ** 2)
            col = col * (1 + 0.10 * front[..., None])
        out = np.dstack([np.clip(col, 0, 255), al * 255]).round().astype(np.uint8)
        return Image.fromarray(out, "RGBA"), (x0, y0)
