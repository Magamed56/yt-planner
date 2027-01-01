"""Грузчик складывает чемоданы (k05 → k05b): места в стене пустуют и заполняются на словах, последним — жёлтый, «тетрис».

    python3 -I build/plane_hold.py stack|tetris <выход.mp4> [--times …] [--stills "сек,сек"]

stack    small-0.1 → game-0.05   дверь и маленький самолёт; грузчик; руки; чемоданы встают на «Один / к другому / Плотно / Ровно»
tetris   game-0.05 → there-0.1   жёлтый встал (k05b), ряд вспыхивает, как в игре; на «тяжёлый» пол проседает
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import road_kit as K  # noqa: E402
from plane_cart import glow  # noqa: E402

PIECES = {
    "pink": [(1466, 712), (1470, 694), (1485, 685), (1775, 683), (1792, 692), (1797, 712), (1796, 905), (1788, 930), (1768, 936), (1735, 930), (1500, 906), (1476, 892), (1467, 870)],
    "lilac": [(1463, 345), (1470, 328), (1492, 316), (1740, 275), (1765, 271), (1786, 280), (1791, 300), (1790, 655), (1775, 677), (1750, 681), (1500, 677), (1472, 662), (1463, 640)],
    "navy": [(1448, 92), (1455, 70), (1480, 58), (1630, 11), (1658, 7), (1671, 20), (1675, 262), (1660, 284), (1638, 287), (1480, 313), (1455, 308), (1448, 285)],
    "orange": [(1670, 50), (1676, 26), (1700, 0), (1920, 0), (1920, 226), (1745, 262), (1725, 276), (1700, 274), (1682, 260), (1674, 235)]}
VIEW = (1244, 528, 1.42)                                      # грузчик и стена


def cam(im, cx, cy, zoom, deg=0.0):
    """Камера с наклоном."""
    if abs(deg) < .01:
        return K.crop(im, cx, cy, zoom)
    hw, hh, e = K.W / 2 / zoom, K.H / 2 / zoom, abs(math.sin(math.radians(deg)))
    hw, hh = hw + hh * e + 1, hh + hw * e + 1
    cx, cy = min(max(cx, hw), K.W - hw), min(max(cy, hh), K.H - hh)
    a, s = math.radians(deg), 1 / zoom
    c, n = math.cos(a) * s, math.sin(a) * s
    return im.transform((K.W, K.H), Image.Transform.AFFINE, (c, n, cx - c * K.W / 2 - n * K.H / 2, -n, c, cy + n * K.W / 2 - c * K.H / 2), Image.Resampling.BICUBIC)


class Hold:
    def __init__(self, name):
        self.im = im = K.load(name)
        self.pieces, holes = {}, np.zeros((K.H, K.W), np.float32)
        for k, p in PIECES.items():
            m = K.poly(p, blur=1.0)
            self.pieces[k] = K.bbox(K.cut(im, m))
            holes = np.maximum(holes, np.clip(K.poly(p, blur=3.5) * 1.5, 0, 1))
        # пустое место: тёмная глубина отсека с дальней стенкой и рёбрами
        yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)
        d = np.array([30, 25, 25], np.float32) + np.clip((yy - 250) / 700, 0, 1)[..., None] * np.array([16, 13, 14], np.float32)
        rib = np.exp(-(((xx - 1400 + .06 * yy) % 118 - 59) / 7) ** 2)
        lit = np.exp(-(((xx - 1400 + .06 * yy) % 118 - 66) / 4) ** 2)
        d = d * (1 - .35 * rib[..., None]) + lit[..., None] * np.array([26, 21, 19], np.float32)
        d += np.exp(-np.abs(yy - (676 - .0 * xx)) / 5)[..., None] * np.array([40, 34, 32], np.float32) * (xx > 1455)[..., None]   # полка
        self.empty = Image.fromarray(np.clip(K.arr(im) * (1 - holes[..., None]) + d * holes[..., None], 0, 255).astype(np.uint8))

    def piece(self, im, name, q, t, hit):
        """Чемодан встаёт на место: прилетает со стороны зрителя, стук, лёгкая пыль."""
        sp, at = self.pieces[name]
        cx, cy = at[0] + sp.width / 2, at[1] + sp.height / 2
        e = q * q
        z = 1 + .34 * (1 - e)
        ox, oy = 330 * (1 - e), 90 * (1 - e)
        k = K.bump(t, hit, .01, .12)
        M = K.pose((sp.width / 2, sp.height / 2), (cx + ox, cy + oy), -5 * (1 - e), z * (1 + .012 * k))
        if q < 1:
            K.paste(im, K.shadow(sp, 22, (8, 5, 5), 40, .7), K.pose((sp.width / 2 + 40, sp.height / 2 + 40), (cx + ox * .6, cy + oy * .5 + 20), 0, z), alpha=.8 * e)
        K.paste(im, sp, M, alpha=K.clamp(q * 5))


def sway(im, rect, c, s, dx, dy):
    """Мягкое движение области: середина сдвигается на dx, dy, края стоят."""
    if abs(dx) + abs(dy) < .05:
        return im
    x0, y0, x1, y1 = rect
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    w = np.exp(-(np.abs((xx - c[0]) / s[0]) ** 3 + np.abs((yy - c[1]) / s[1]) ** 3))
    e = np.minimum(np.minimum(xx - x0, x1 - 1 - xx), np.minimum(yy - y0, y1 - 1 - yy))
    w *= np.clip(e / 24, 0, 1)
    im.paste(Image.fromarray(np.clip(K.warp(im, w * dx, w * dy, rect), 0, 255).round().astype(np.uint8)), (x0, y0))
    return im


def dust(im, rng_seed, c, span, t, t0, n=26, color=(255, 236, 205)):
    """Пылинки разлетаются из щели после стука."""
    s = t - t0
    if not 0 <= s < .8:
        return im
    rng = np.random.default_rng(rng_seed)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for _ in range(n):
        x = c[0] + rng.uniform(-1, 1) * span; vx, vy = rng.uniform(-150, 150), rng.uniform(-170, -20)
        px, py = x + vx * s * (1 - s * .4), c[1] + vy * s + 210 * s * s
        r = rng.uniform(2, 5.5)
        d.ellipse([px - r, py - r, px + r, py + r], fill=(*color, int(190 * (1 - s / .8) ** 1.4)))
    im.paste(lay, (0, 0), lay)
    return im


def lamps(im, t):
    a = .5 + .12 * math.sin(t * 2.1) - (.45 if (t * .37) % 1 < .018 or .04 < (t * .37) % 1 < .05 else 0)
    glow(im, (1230, 52), 170, (255, 208, 140), a * .62)
    glow(im, (140, 102), 110, (255, 208, 140), a * .5)


def stack(T):
    H = Hold("k05-hold.png")
    t0, t_in, t_hands, t_wall = T("small-0.1"), T("loader-0.15"), T("hands-0.15"), T("one-0.25")
    hit = {"pink": T("one+0.12"), "lilac": T("other+0.2"), "navy": T("tight+0.1"), "orange": T("level+0.1")}
    names = list(hit)
    for a, b in zip(names, names[1:]):                          # не два стука сразу, как бы быстро ни говорили
        hit[b] = max(hit[b], hit[a] + .3)
    # тележки за дверью уезжают: чехлы вырезаны, под ними — асфальт
    pc = [(172, 590), (185, 576), (408, 574), (412, 590), (412, 652), (404, 672), (176, 672), (170, 650)]
    m = K.poly(pc, blur=1)
    carts, c_at = K.bbox(K.cut(H.im, m))
    door = K.poly([(92, 120), (100, 90), (175, 90), (530, 210), (530, 232), (505, 800), (80, 828), (82, 560)], blur=1.5)
    g = K.arr(H.empty)
    hole = K.grow(m > .03, 4)
    yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)
    fill = K.bilinear(K.hblur(g, 10), np.full_like(xx, 452), yy)
    fl = K.bilinear(K.hblur(g, 10), np.full_like(xx, 150), yy)
    q = np.clip((xx - 165) / 255, 0, 1)[..., None]
    plate = K.arr(K.seam(H.empty, hole, fl * (1 - q) + fill * q))
    # облака: голубое небо в проёме едет отдельно
    sky = door * np.clip((plate[..., 2] - plate[..., 0] - 18) / 40, 0, 1) * (yy < 480) * np.clip((xx - 130) / 20, 0, 1)
    cloud = np.zeros((K.H, K.W), np.float32)
    rng = np.random.default_rng(4)
    for _ in range(26):
        cx, cy, r = rng.uniform(0, 620), rng.uniform(150, 400), rng.uniform(12, 30)
        cloud += .5 * np.exp(-(((xx - cx) / (r * 2.2)) ** 2 + ((yy - cy) / (r * .6)) ** 2))
    cloud = np.clip(cloud - .12, 0, .8)
    dr = (slice(80, 840), slice(70, 540))

    def draw(t):
        s = t - t0
        im = H.empty.copy()
        # за дверью
        g = plate[dr].copy()
        c = K.bilinear(cloud[dr][..., None], np.clip((xx[dr] - 70 - 16 * s) % 470, 0, 468).astype(np.float32), yy[dr] - 80)[..., 0]
        a = (c * sky[dr])[..., None]
        g = g * (1 - a) + 255 * a
        sub = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))
        K.paste(sub, carts, at=(c_at[0] - 70 - 24 * s, c_at[1] - 80 + .8 * math.sin(s * 19)))
        base = np.asarray(im.crop((70, 80, 540, 840)), np.float32)
        dm = door[dr][..., None]
        im.paste(Image.fromarray((base * (1 - dm) + np.asarray(sub, np.float32) * dm).round().astype(np.uint8)), (70, 80))
        # стена
        shake = 0.0
        for k, h in hit.items():
            q = K.ramp(t, h - .2, h)
            if q > 0:
                H.piece(im, k, q, t, h)
                shake += K.bump(t, h, .01, .09)
        for i, (k, h) in enumerate(hit.items()):
            p = PIECES[k]
            dust(im, 10 + i, (sum(x for x, _ in p) / len(p), max(y for _, y in p) - 6), 130, t, h)
        # грузчик дышит, на «руками» заталкивает жёлтый
        push = 0
        if t_hands <= t:
            w = t - t_hands
            push = 9 * math.sin(min(w * 7.4, 40)) * math.exp(-max(w - .9, 0) * 2.2)
        sway(im, (930, 230, 1462, 770), (1215, 500), (250, 285), push + 2.0 * math.sin(s * 2.2), .35 * push + 1.5 * math.sin(s * 3.1))
        sway(im, (470, 90, 1010, 620), (760, 330), (230, 260), 1.6 * math.sin(s * 1.7) - push * .25, 3.0 * math.sin(s * 2.6))
        lamps(im, t)
        sh = 7 * shake * math.sin(t * 90)
        if t < t_in:
            return K.crop(im, 370 + 7 * s, 425, 2.45)
        if t < t_hands:
            return K.crop(im, 960, 470, 1.0)
        if t < t_wall:
            return K.crop(im, 1190, 556, 1.95)
        return K.crop(im, VIEW[0], VIEW[1] + sh, VIEW[2])
    return draw


def tetris(T):
    H = Hold("k05b-hold-done.png")
    t0, t_h = T("game-0.05"), max(T("heavy"), T("game-0.05") + .9)
    row = K.poly([(962, 412), (1180, 370), (1205, 378), (1215, 352), (1440, 318), (1462, 330), (1480, 318), (1770, 271), (1790, 290), (1810, 262), (1920, 242), (1920, 676), (962, 672)], blur=2)[..., None]
    yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)
    rng = np.random.default_rng(8)
    cols = [(92, 140, 196), (250, 180, 20), (180, 148, 205), (236, 200, 160), (255, 255, 255)]
    bits = [(rng.uniform(980, 1910), rng.uniform(300, 660), rng.uniform(-420, 420), rng.uniform(-620, -120), rng.choice([14, 18, 24, 30]), cols[rng.integers(5)], rng.uniform(-400, 400)) for _ in range(70)]
    grains = [(rng.uniform(560, 1900), rng.uniform(.0, .5), rng.uniform(1.5, 4)) for _ in range(90)]

    def draw(t):
        s = t - t0
        im = H.im.copy()
        # ряд собран: три коротких вспышки слева направо
        on = sum(K.bump(t, t0 + .02 + .17 * i, .02, .13) for i in range(3))
        g = K.arr(im)
        sweep = np.exp(-((xx - 960 - 1500 * K.ramp(s, 0, .42)) / 150) ** 2)[..., None]
        g += row * (np.array([255, 250, 225], np.float32) - g) * np.clip(.5 * on + .6 * sweep * (s < .5), 0, .9)
        im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))
        if s < 1.1:                                             # кубики, как в игре, разлетаются от ряда
            lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
            for x, y, vx, vy, a, c, w in bits:
                px, py = x + vx * s, y + vy * s + 950 * s * s
                th = math.radians(w * s); h = a / 2 * (1 - .5 * s)
                pts = [(px + h * (math.cos(th) * i - math.sin(th) * j), py + h * (math.sin(th) * i + math.cos(th) * j)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                d.polygon(pts, fill=(*c, int(255 * K.clamp((1.1 - s) * 2.2))), outline=(255, 255, 255, int(200 * K.clamp((1.1 - s) * 2.2))))
            im.paste(lay, (0, 0), lay)
        sway(im, (440, 90, 1000, 640), (740, 330), (230, 260), 1.6 * math.sin(s * 1.9), 3.4 * math.sin(s * 2.9))
        h = t - t_h
        sag, tilt = 0.0, 0.0
        if h > 0:                                               # тяжёлый: пол просел и качнулся, с потолка сыплется пыль
            sag = 34 * (1 - math.exp(-h * 9) * math.cos(h * 13))
            tilt = 1.5 * (1 - math.exp(-h * 5) * math.cos(h * 10))
            lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
            for x, lag, r in grains:
                u = h - lag
                if u > 0:
                    y = 130 - .09 * (x - 900) + 260 * u + 420 * u * u
                    d.ellipse([x - r, y - r * (1 + u * 2), x + r, y + r * (1 + u * 2)], fill=(250, 232, 200, int(150 * K.clamp(1.3 - u))))
            im.paste(lay, (0, 0), lay)
        lamps(im, t + (.3 * math.sin(h * 40) if 0 < h < .4 else 0))
        sh = 12 * math.exp(-s * 11) * math.sin(s * 80) + (7 * math.exp(-h * 9) * math.sin(h * 75) if h > 0 else 0)
        return cam(im, VIEW[0], VIEW[1] - sag + sh, VIEW[2], tilt)
    return draw


if __name__ == "__main__":
    K.cli({"stack": ("small-0.1", "game-0.05", stack), "tetris": ("game-0.05", "there-0.1", tetris)}, "plane")
