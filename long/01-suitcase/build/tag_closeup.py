"""Крупный план бирки: мнётся, расправляется, веер старых бирок, сканер читает старую, чемодан уезжает без тебя.

    python3 -I build/tag_closeup.py crumple|smooth|joke <выход.mp4> [--times …] [--stills "сек,сек"]

crumple  0 → lasers-0.25      ровная бирка едет на ленте; мимо пролетает чужой чемодан — и бирка смята
smooth   he-0.05 → types-0.05 бумага разглаживается сверху вниз
joke     old-0.15 → END       старые бирки веером → «Снимай!» → сканер цепляет старую → чемодан уезжает → пустая лента
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import road_kit as K  # noqa: E402
import tag_layers as TL  # noqa: E402

INK = (62, 50, 56)
OLD = [                                    # угол в веере, цвет бумаги, значок, задержка
    (-79, (246, 190, 120), "snow", 0.14), (-53, (244, 170, 150), "sun", 0.05), (-27, (168, 218, 190), "wave", 0.0),
    (80, (205, 184, 232), "cactus", 0.17), (54, (250, 214, 150), "mount", 0.08), (27, (146, 212, 226), "palm", 0.02)]


def icon(name, r=86):
    """Значки отпусков: рисунки без букв."""
    s = 4
    im = Image.new("RGBA", (r * 2 * s, r * 2 * s), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    c = r * s
    P = lambda x, y: (c + x * r * s, c + y * r * s)

    def pol(p, f):
        d.polygon([P(*q) for q in p], fill=f)

    def circ(x, y, q, f):
        d.ellipse([*P(x - q, y - q), *P(x + q, y + q)], fill=f)
    if name == "sun":
        for i in range(12):
            a = i * math.pi / 6
            pol([(0.62 * math.cos(a - .1), 0.62 * math.sin(a - .1)), (0.95 * math.cos(a), 0.95 * math.sin(a)), (0.62 * math.cos(a + .1), 0.62 * math.sin(a + .1))], (214, 92, 40, 255))
        circ(0, 0, 0.5, (238, 142, 44, 255))
    if name == "palm":
        circ(0.42, -0.5, 0.3, (232, 92, 62, 255))
        d.pieslice([*P(-.9, .5), *P(.9, 1.3)], 180, 360, fill=(214, 158, 84, 255))
        pol([(-.12, .62), (.1, .62), (-.02, 0), (-.12, -.35), (-.22, -.33), (-.14, 0.05)], (126, 82, 54, 255))
        for a, l in ((-2.7, .8), (-2.1, .7), (-1.2, .68), (-.5, .72), (.05, .66), (3.3, .72)):
            ex, ey = -.17 + l * math.cos(a), -.36 + l * math.sin(a) * .8 + .2
            mx, my = -.17 + l * .5 * math.cos(a), -.36 + l * .5 * math.sin(a) * .8 - .16
            pol([(-.17, -.4), (mx, my - .07), (ex, ey), (mx, my + .1), (-.17, -.3)], (52, 138, 92, 255))
    if name == "mount":
        pol([(-.95, .62), (-.3, -.5), (.2, .3), (.34, .1), (.95, .62)], (86, 112, 150, 255))
        pol([(-.3, -.5), (-.5, -.14), (-.34, -.06), (-.26, -.18), (-.14, -.02), (-.04, -.08)], (255, 255, 255, 255))
        circ(.55, -.5, .2, (238, 150, 54, 255))
    if name == "snow":
        for i in range(6):
            a = i * math.pi / 3
            d.line([P(0, 0), P(.86 * math.cos(a), .86 * math.sin(a))], fill=(54, 104, 168, 255), width=int(.1 * r * s))
            for q in (.45, .66):
                for da in (.7, -.7):
                    d.line([P(q * math.cos(a), q * math.sin(a)), P(q * math.cos(a) + .24 * math.cos(a + da), q * math.sin(a) + .24 * math.sin(a + da))], fill=(54, 104, 168, 255), width=int(.08 * r * s))
    if name == "wave":
        for j, y in enumerate((-.2, .16, .52)):
            p = [(x / 20 - .9, y + .13 * math.sin(x / 20 * 8 + j)) for x in range(37)]
            d.line([P(*q) for q in p], fill=(32, 118, 158, 255), width=int(.12 * r * s), joint="curve")
        circ(.4, -.62, .24, (238, 132, 54, 255))
    if name == "cactus":
        g = (58, 140, 96, 255)
        d.rounded_rectangle([*P(-.15, -.75), *P(.15, .7)], int(.15 * r * s), fill=g)
        for sx in (-1, 1):
            y = .1 if sx < 0 else -.12
            a, b = sorted((sx * .1, sx * .55)); d.rounded_rectangle([*P(a, y), *P(b, y + .22)], int(.1 * r * s), fill=g)
            a, b = sorted((sx * .34, sx * .56)); d.rounded_rectangle([*P(a, y - .42), *P(b, y + .22)], int(.1 * r * s), fill=g)
        pol([(-.7, .78), (.7, .78), (.5, .62), (-.5, .62)], (206, 150, 92, 255))
    return im.resize((2 * r, 2 * r), Image.Resampling.LANCZOS)


class Old:
    """Старая бирка: та же бумага, другой цвет, потёртости, значок вместо самолёта."""

    def __init__(self, L, color, name, seed):
        x0, y0, x1, y1 = L.box
        rng = np.random.default_rng(seed)
        number = "".join(str(v) for v in rng.integers(0, 10, 10))
        ink = TL.paper_print(seed, number, 388, 140, plane=False)[y0:y1, x0:x1].copy()   # у каждой старой бирки — свой номер
        yy, xx = np.mgrid[y0:y1, x0:x1]
        plain = L.plain
        worn = np.asarray(Image.fromarray((rng.random((28, 20)) * 255).astype(np.uint8)).resize((x1 - x0, y1 - y0), Image.Resampling.BICUBIC), np.float32) / 255
        ink *= np.clip(0.45 + worn * 0.9, 0, 1)                  # старая краска местами стёрлась
        col = plain / plain[400:500, 200:300].mean() * np.array(color, np.float32) * (0.9 + 0.12 * worn[..., None])
        ring = np.hypot(xx - TL.EYE[0], yy - TL.EYE[1]) < 37
        col[ring] = plain[ring]
        col = col * (1 - ink[..., None] * 0.72) + np.array(INK, np.float32) * ink[..., None] * 0.72
        im = Image.fromarray(np.dstack([np.clip(col, 0, 255), L.alB * 255]).round().astype(np.uint8), "RGBA")
        ic = icon(name, 104); im.alpha_composite(ic, (907 - x0 - ic.width // 2, 712 - y0 - ic.height // 2))
        self.im, self.sh, self.off = im, K.shadow(im, 11, pad=40), (x0, y0)

    def put(self, dst, deg, shift=(0, 0), sh=0.4, k=1.0, sx=1.0):
        piv = (TL.EYE[0] - self.off[0], TL.EYE[1] - self.off[1])
        to = (TL.EYE[0] + shift[0], TL.EYE[1] + shift[1])
        if sh > 0:
            K.paste(dst, self.sh, K.pose((piv[0] + 40, piv[1] + 40), (to[0] - 9, to[1] + 10), deg, k * sx, k), alpha=sh)
        K.paste(dst, self.im, K.pose(piv, to, deg, k * sx, k))


class World:
    """Общий кадр: зал едет за спиной, чемодан стоит на ленте, бирка висит на верёвке."""

    def __init__(self):
        self.L = L = TL.Layers()
        self.case, self.case_at = K.bbox(L.case)
        b = K.arr(L.bg)
        self.belt = L.bg
        tile = np.concatenate([b[:475], b[:475, ::-1]], 1)       # зал закольцован зеркально — может ехать сколько угодно
        self.hall = Image.fromarray(np.concatenate([tile, b[:475]], 1).astype(np.uint8))
        yy = np.mgrid[0:475, 0:1][0]
        self.hall_a = Image.fromarray((np.clip((472 - yy) / 16, 0, 1) * np.ones((475, K.W)) * 255).astype(np.uint8))
        self.flat, self.cramp = {}, {}
        yy, xx = np.mgrid[0:K.H // 4, 0:K.W // 4].astype(np.float32) * 4
        self.red = np.clip(1 - xx / 1150, 0, 1) ** 1.6 * np.clip(1.15 - yy / 1300, 0, 1)
        self.sun = np.exp(-(((xx + 60) / 900) ** 2 + ((yy - 300) / 620) ** 2))

    def back(self, scroll, still=False):
        im = (self.L.clean if still else self.belt).copy()       # пока чемодан стоит на месте, лента под ним — настоящая
        x = int(round(scroll)) % (2 * K.W)
        im.paste(self.hall.crop((x, 0, x + K.W, 475)), (0, 0), self.hall_a)
        return im

    def paper(self, s, deg):
        """(картинка, точка, угол доворота): для покоя — один раз посчитанная бумага."""
        if s in (0, 1):
            if s not in self.flat:
                self.flat[s] = self.L.paper(s, 0)
            return (*self.flat[s], deg)
        return (*self.L.paper(s, deg), 0.0)

    def tag(self, dst, s, deg, shift=(0, 0), sh=0.55):
        im, at, rest = self.paper(s, deg)
        key = (s, id(im))
        if key not in self.cramp:
            self.cramp = {key: K.shadow(im, 15)}
        piv = (TL.EYE[0] - at[0], TL.EYE[1] - at[1])
        K.paste(dst, self.cramp[key], K.pose((piv[0] + 60, piv[1] + 60), (TL.EYE[0] + shift[0] - 16, TL.EYE[1] + shift[1] + 12), rest), alpha=sh)
        K.paste(dst, im, K.pose(piv, (TL.EYE[0] + shift[0], TL.EYE[1] + shift[1]), rest))

    def light(self, im, field, color, k):
        if abs(k) < 0.004:
            return im
        f = np.asarray(Image.fromarray(field).resize((K.W, K.H), Image.Resampling.BILINEAR))[..., None] * k
        g = K.arr(im)
        return Image.fromarray(np.clip(g * (1 + f * (np.array(color, np.float32) / 128 - 1)) + f * np.array(color, np.float32) * 0.16, 0, 255).round().astype(np.uint8))


def passer():
    """Чужой тёмный чемодан, который проносится перед самой камерой (сильно смазан движением)."""
    f = K.load("k03-operator.png").crop((1085, 245, 1445, 680))
    m = Image.new("L", f.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([8, 62, 350, 400], 40, fill=255)
    g = K.arr(f).mean(-1, keepdims=True) * np.array([0.34, 0.42, 0.66])
    f = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)); f.putalpha(m)
    f = f.resize((1500, 1812), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(14))
    a = np.pad(np.asarray(K.premul(f), np.float32), ((0, 0), (420, 420), (0, 0)))
    a = K.hblur(a, 200)
    a[..., :3] = a[..., :3] * 255 / np.maximum(a[..., 3:], 1)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def swing(t, t0, amp, f=1.7, tau=0.7):
    return 0.0 if t < t0 else amp * math.exp(-(t - t0) / tau) * math.cos(2 * math.pi * f * (t - t0))


def crumple(T):
    W = World(); P = passer(); hit, bad = T("crumple+0.12"), T("bad")

    def draw(t):
        s = 1 - K.ramp(t, hit - 0.05, hit + 0.06)
        jolt = swing(t, hit, 15, 2.6, 0.22)
        bob = 1.2 * math.sin(t * 9.3) + 0.8 * math.sin(t * 15.1)
        deg = 2.6 * math.sin(t * 2.3) * (1 - 0.6 * K.ramp(t, hit, hit + .1)) + swing(t, hit, -9, 1.5, 0.6)
        im = W.back(-150 * t, True)
        K.paste(im, W.case, at=(W.case_at[0], W.case_at[1]))
        W.tag(im, s, deg)
        K.paste(im, W.L.cord)
        pulse = 0.25 * math.sin(t * 2.0) + (0.55 + 0.45 * math.sin((t - bad) * 7.5)) * K.ramp(t, bad - 0.05, bad + 0.3) * 0.9
        im = W.light(im, W.red, (255, 60, 50), pulse)
        k = (t - hit) / 0.34
        if -0.62 < k < 0.72:
            K.paste(im, P, at=(int(960 - P.width / 2 - k * 5200), -330))
        return K.crop(im, 935 - jolt + 4 * math.sin(t * .9), 552 + bob * .5 + jolt * .6, 1.14)
    return draw


def smooth(T):
    W = World(); a, b = T("fix-0.1"), T("fix+0.95")

    def draw(t):
        s = K.ramp(t, a, b)
        s = 0.0 if s <= 0 else 1.0 if s >= 1 else s ** 1.15
        im = W.back(0, True)
        K.paste(im, W.case, at=W.case_at)
        W.tag(im, s, 1.3 * math.sin(t * 2.1) * (1 - K.smooth(s)) + swing(t, b, 2.2, 1.4, .5))
        K.paste(im, W.L.cord)
        u = K.ramp(t, a - 0.25, b + 0.1)                         # мягкая тень руки идёт вместе с волной
        if 0 < u < 1:
            y = 250 + 760 * u
            g = K.arr(im)
            yy, xx = np.mgrid[0:K.H // 8, 0:K.W // 8].astype(np.float32) * 8
            f = np.exp(-(((xx - 1010 - 50 * math.sin(u * 9)) / 230) ** 2 + ((yy - y) / 120) ** 2)) * 0.34 * min(1, 4 * u, 4 * (1 - u))
            f = np.asarray(Image.fromarray(f).resize((K.W, K.H), Image.Resampling.BILINEAR))[..., None]
            im = Image.fromarray((g * (1 - f)).round().astype(np.uint8))
        im = W.light(im, W.red, (120, 128, 150), 0.95)           # у поста человека красной тревоги нет — свет ровный
        im = W.light(im, W.sun, (255, 232, 190), 0.25 + 0.3 * K.smooth(s))
        return K.crop(im, 925 + 4 * math.sin(t), 572, 1.2)
    return draw


def brackets(im, box, color, k):
    """Рамка-прицел: уголки вокруг штрихкода."""
    x0, y0, x1, y1 = box
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for x, sx in ((x0, 1), (x1, -1)):
        for y, sy in ((y0, 1), (y1, -1)):
            d.line([(x, y + sy * 52), (x, y), (x + sx * 52, y)], fill=(*color, int(255 * k)), width=11, joint="curve")
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(*color, int(255 * k)))
    return lay


def joke(T):
    W = World(); L = W.L
    olds = [Old(L, c, n, 40 + i) for i, (_, c, n, _) in enumerate(OLD)]
    t_old, t_col, t_off, t_tag, t_scan, t_read, t_go, t_vac, t_wo = (T(x) for x in ("old+0.35", "collect", "off+0.05", "oldtag", "scanner", "reads", "leaves+0.1", "vac", "without-0.05"))
    t_exit = max(t_go + .9, min(t_vac + 1.0, t_wo - .25))
    keep = 5                                                    # «пальма» остаётся — её и прочтёт сканер
    yy, xx = np.mgrid[0:K.H // 4, 0:K.W // 4].astype(np.float32) * 4

    def fan(i, t):
        ang, _, _, d = OLD[i]
        rest = 3.0 * (i - 2.5)
        a = K.lerp(rest * .5, ang * 0.36, K.back(K.ramp(t, t_old + d, t_old + d + .4), 2.4))
        a = K.lerp(a, ang, K.back(K.ramp(t, t_col + d, t_col + d + .45), 2.2))
        return a + 1.6 * math.sin(t * 3.1 + i) * K.ramp(t, t_old, t_old + 1)

    def fall(i, t):                                              # сорвало: вверх-вбок, потом вниз, крутится
        u = t - t_off - 0.05 * (i % 3)
        if u <= 0:
            return 0, 0, 0
        sx = 1 if OLD[i][0] < 0 else -1                       # слетает наружу, не через главную бирку
        return sx * (380 + 190 * (i % 3)) * u * 1.9, -900 * u + 3300 * u * u, sx * (230 + 70 * i) * u

    def draw(t):
        go = max(t - t_go, 0)
        far = lambda q: 1760 * max((q - t_go) / (t_exit - t_go), 0) ** 1.9
        dist = far(t); v = dist - far(t - 1 / K.FPS)
        im = W.back(0)
        shake = swing(t, t_off, 9, 4.5, .18)
        if dist < 2300:
            case = W.case if v < 14 else W.case.filter(ImageFilter.BoxBlur((min(v * .45, 30), 0)))
            K.paste(im, case, at=(int(W.case_at[0] - dist), W.case_at[1]))
            lag = -min(go * 30, 16) if go else 0                 # бирки отстают от чемодана
            order = [0, 3, 1, 4, 2]
            if t < t_off + 1.2:
                for i in order:
                    fx, fy, fr = fall(i, t)
                    if fr == 0:
                        olds[i].put(im, fan(i, t), (-dist, 0))
            front = K.smooth(K.ramp(t, t_tag - .05, t_tag + .45))
            a_keep = K.lerp(fan(keep, min(t, t_off + .2)), 27, K.ramp(t, t_off, t_off + .3))
            a_keep = K.lerp(a_keep, 13 + 1.5 * math.sin(t * 2.2), front) + lag + swing(t, t_read + .35, 3, 3, .2)
            if front < .5:
                olds[keep].put(im, a_keep, (-dist, 0))
            W.tag(im, 1, K.lerp(1.2 * math.sin(t * 2.4) + swing(t, t_off, -7, 1.8, .4), -11 + math.sin(t * 2), front) + lag, (-dist, 0))
            if front >= .5:
                olds[keep].put(im, a_keep, (-dist, 0), sh=.55)
            K.paste(im, L.cord, at=(-int(dist), 0))
            if t < t_off + 1.2:
                for i in order:
                    fx, fy, fr = fall(i, t)
                    if fr:
                        olds[i].put(im, fan(i, t_off) + fr, (fx, fy), sh=0, k=1 + .25 * (t - t_off))
        im = W.light(im, W.red, (120, 128, 150), 0.7)
        glow = np.zeros((K.H // 4, K.W // 4, 3), np.float32)
        # ---- сканер: красная линия идёт по биркам и цепляется за старую
        sc = K.ramp(t, t_scan - .05, t_scan + .1) * (1 - K.ramp(t, t_go, t_go + .12))
        lock, hit = K.ramp(t, t_read, t_read + .12), K.ramp(t, t_read + .28, t_read + .36)
        a = math.radians(13)
        bx, by = TL.EYE[0] - 166 * math.sin(a) - 7, TL.EYE[1] + 166 * math.cos(a)    # центр штрихкода старой бирки
        if sc > 0:
            col = np.array([255, 40, 36], np.float32) * (1 - hit) + np.array([60, 255, 130], np.float32) * hit
            u = K.ramp(t, t_scan, t_read)
            x = K.lerp(1180 - 760 * (0.5 - 0.5 * math.cos(math.pi * u)), bx, K.smooth(lock)) + 118 * math.sin((t - t_read) * 24) * lock
            beam = np.exp(-np.abs(xx - x) / 8) + .3 * np.exp(-np.abs(xx - x) / 70)
            glow += beam[..., None] * col * sc * np.clip(1.15 - np.abs(yy - 560) / 620, 0, 1)[..., None] * (1 - hit)
            flash = K.bump(t, t_read + .32, .04, 1.1)            # принято: бирка вспыхивает зелёным
            glow += np.exp(-(((xx - bx) / 260) ** 2 + ((yy - by - 60) / 300) ** 2))[..., None] * np.array([40, 200, 100], np.float32) * flash * .6
        sun = K.smooth(K.ramp(t, t_go + .2, t_vac + .5)) * (1 - K.ramp(t, t_wo - .05, t_wo + .03))
        glow += W.sun[..., None] * np.array([255, 176, 84], np.float32) * sun * (.9 + .08 * math.sin(t * 5))
        if glow.max() > 1:
            g = np.stack([np.asarray(Image.fromarray(np.minimum(glow[..., c], 255)).resize((K.W, K.H), Image.Resampling.BILINEAR)) for c in range(3)], -1)
            im = Image.fromarray(K.screen(im, g).round().astype(np.uint8))
        if lock > 0 and sc > 0:
            z = K.lerp(1.5, 1.0, K.back(lock))
            col = (80, 240, 140) if hit > .5 else (255, 70, 60)
            lay = brackets(im, (bx - 158 * z, by - 92 * z, bx + 158 * z, by + 118 * z), col, lock * sc)
            lay = K.affine(K.premul(lay), K.pose((bx, by), (bx, by), 13))
            im.paste(Image.alpha_composite(im.convert("RGBA"), _unpre(lay)).convert("RGB"))
            if hit > .5:
                _check(im, (bx + 236, by - 40), 62 * K.back(K.ramp(t, t_read + .3, t_read + .55)) * sc)
        # ---- «Без тебя»: свет погас, на пустую ленту планирует одна бирка
        if t > t_wo:
            dark = .30 * K.ramp(t, t_wo, t_wo + .06)
            im = Image.fromarray((K.arr(im) * (1 - dark)).round().astype(np.uint8))
            u = K.ramp(t, t_wo - .1, t_wo + 1.25)
            y = K.lerp(-430, 560, u ** .8)
            sw = math.sin(u * 9.5) * (1 - u)
            o = olds[1]
            flat = K.lerp(1, .36, K.smooth(K.ramp(u, .72, 1)))
            M = K.pose((274, 370), (1010 + 190 * sw, y + 90 * abs(sw)), 62 * sw + 74 * K.smooth(u), .62, .62)
            S = np.array([[1, 0, 0], [0, flat, (1 - flat) * y]])
            M3 = S @ np.vstack([M, [0, 0, 1]])
            sh = K.pose((314, 410), (1010 + 190 * sw, 640), 62 * sw + 74 * K.smooth(u), .62, .62)
            Ss = np.array([[1, 0, 0], [0, .33, .67 * 640]])
            K.paste(im, o.sh, Ss @ np.vstack([sh, [0, 0, 1]]), alpha=.55 * u * u)
            K.paste(im, o.im, M3)
        # ---- камера: веер целиком → ближе к двум биркам → снова шире
        k = K.smooth(K.ramp(t, t_tag - .05, t_scan)) * (1 - K.smooth(K.ramp(t, t_go - .15, t_go + .45)))
        return K.crop(im, K.lerp(930, 905, k) + shake + 4 * math.sin(t * .8), K.lerp(520, 560, k) + shake * .5, K.lerp(1.04, 1.3, k))
    return draw


def _unpre(im):
    a = np.asarray(im, dtype=np.float32).copy()
    a[..., :3] = np.minimum(a[..., :3] * 255 / np.maximum(a[..., 3:], 1), 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def _check(im, c, r):
    """Зелёный кружок с галочкой."""
    if r < 2:
        return
    s = 3; n = int(r * 2.6) * s
    lay = Image.new("RGBA", (n, n), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); m = n / 2; q = r * s
    d.ellipse([m - q, m - q, m + q, m + q], fill=(46, 190, 104, 255), outline=(255, 255, 255, 255), width=int(q * .12))
    d.line([(m - q * .46, m + q * .02), (m - q * .1, m + q * .38), (m + q * .5, m - q * .34)], fill=(255, 255, 255, 255), width=int(q * .2), joint="curve")
    lay = lay.resize((n // s, n // s), Image.Resampling.LANCZOS)
    im.paste(lay, (int(c[0] - lay.width / 2), int(c[1] - lay.height / 2)), lay)


if __name__ == "__main__":
    K.cli({"crumple": (0, "lasers-0.25", crumple), "smooth": ("he-0.05", "types-0.05", smooth), "joke": ("old-0.15", "END", joke)}, "tag")
