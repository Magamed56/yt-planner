"""«Почти четыре беды из десяти»: десять чемоданов на ленте, три падают, жёлтый балансирует на краю — «почти» четвёртый.

    python3 -I build/transfer_ten.py ten <выход.mp4> [--times …] [--stills "сек,сек"]

ten  almost-0.1 → phew-0.25
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import road_kit as K  # noqa: E402
from tag_layers import _plane  # noqa: E402
from transfer_run import triangle  # noqa: E402

QUAD = [(961, 411), (1199, 369), (1199, 674), (961, 673)]     # синий чемодан в стене k05b — почти анфас
CW, CH = 150, 182
TONES = [(.52, .78, 1.05), (1.28, .55, .5), (.5, 1.12, .78), (1.16, .8, .45), (.98, .72, 1.2), None, (.45, 1.02, 1.08), (1.3, .68, .86), (.72, 1.02, .5), (1.06, 1.02, .98)]
FALL = [1, 4, 8]                                              # кто падает
YELLOW = 5
FLOOR = 742


def sprites():
    im = K.load("k05b-hold-done.png")
    # распрямить: точки четырёхугольника → прямоугольник
    k = 2; w, h = CW * k, CH * k
    A, B = [], []
    for (u, v), (x, y) in zip([(0, 0), (w, 0), (w, h), (0, h)], QUAD):
        A += [[u, v, 1, 0, 0, 0, -u * x, -v * x], [0, 0, 0, u, v, 1, -u * y, -v * y]]; B += [x, y]
    c = np.linalg.solve(np.array(A, float), np.array(B, float))
    face = im.transform((w, h), Image.Transform.PERSPECTIVE, tuple(c), Image.Resampling.BICUBIC)
    g = np.asarray(face, np.float32)
    lum = g.mean(-1, keepdims=True)
    body = np.clip((g.max(-1, keepdims=True) - g.min(-1, keepdims=True) - 22) / 30, 0, 1)   # цветной корпус, чёрное не трогаем
    out = []
    for i, tone in enumerate(TONES):
        col = np.array(tone or (1.62, 1.16, .18), np.float32)
        c = np.clip(lum * col * 1.22, 0, 255) * body + g * .9 * (1 - body)
        pad = 40
        sp = Image.new("RGBA", (w + 2 * pad, h + 2 * pad + 26 * k), (0, 0, 0, 0)); d = ImageDraw.Draw(sp)
        x0, y0 = pad, pad + 20 * k
        d.rounded_rectangle([x0 + w * .3, y0 - 17 * k, x0 + w * .7, y0 + 12 * k], 9 * k, outline=(34, 32, 36, 255), width=6 * k)   # ручка
        for q in (.16, .84):
            d.ellipse([x0 + w * q - 9 * k, y0 + h - 7 * k, x0 + w * q + 9 * k, y0 + h + 11 * k], fill=(28, 26, 30, 255))
        m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], 13 * k, fill=255)
        sp.paste(Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)), (x0, y0), m)
        if tone is None:
            for (cx, cy, r, f) in ((.66, .27, .13, (255, 98, 82)), (.72, .76, .115, (70, 190, 200))):
                d.ellipse([x0 + w * cx - w * r, y0 + h * cy - w * r, x0 + w * cx + w * r, y0 + h * cy + w * r], fill=(*f, 255), outline=(255, 255, 255, 255), width=2 * k)
        out.append(sp)
    return out, (w / 2 + pad, pad + 20 * k + h + 9 * k), k


def hits(T):
    """Моменты четырёх бед: три падения и «почти» — жёлтый."""
    a, b = T("four-0.1"), T("ten-0.1")
    gap = max(min((b - a) / 4.2, .42), .18)
    return [a + i * gap for i in range(4)]


def ten(T):
    sp, foot, k = sprites()
    t0, t_ten, t_here = T("almost-0.1"), T("ten-0.1"), T("here-0.05")
    hit = dict(zip([*FALL, YELLOW], hits(T)))
    yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)
    bg = np.array([14, 20, 38], np.float32) + np.exp(-((yy - 560) / 330) ** 2 - ((xx - 960) / 900) ** 2)[..., None] * np.array([30, 42, 76], np.float32)
    belt = ((yy > FLOOR - 4) & (yy < FLOOR + 92))[..., None]
    side = ((yy >= FLOOR + 62) & (yy < FLOOR + 92))[..., None]
    sign = triangle(150)

    def text(im, s, c, size, fill, z=1.0, a=1.0):
        lay = Image.new("RGBA", (900, 380), (0, 0, 0, 0))
        ImageDraw.Draw(lay).text((450, 190), s, font=ImageFont.truetype(K.FONT, size), fill=(*fill, 255), anchor="mm", stroke_width=10, stroke_fill=(10, 14, 28, 255))
        K.paste(im, lay, K.pose((450, 190), c, 0, z), alpha=a)

    def draw(t):
        s = t - t0
        g = bg.copy()
        run = 120 * s
        slat = ((xx + .5 * (yy - FLOOR) - run) % 64)
        b = np.where(slat < 4, 26, 62 - .12 * (yy - FLOOR))[..., None] * np.array([1, 1.02, 1.1], np.float32)
        b = np.where(side, 118 + 26 * np.cos((xx[..., None] + 200 * 0) / 150) - 1.1 * (yy[..., None] - FLOOR - 62), b) * (1, 1, 1.05)
        g = np.where(belt, b, g).astype(np.float32)
        # красный свет под теми, кто упал
        for n, h in hit.items():
            x = 105 + 190 * n
            q = K.ramp(t, h, h + .12)
            if n == YELLOW:
                q *= .45 + .45 * math.sin((t - h) * 17)
            col = np.array([230, 34, 34], np.float32) if q > 0 else 0
            if q > 0:
                g += (np.exp(-((xx - x) / 100) ** 2 - ((yy - 640) / 190) ** 2))[..., None] * col * q * .55
        im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))
        for n in range(10):
            x = 105 + 190 * n
            p = K.back(K.ramp(t, t0 + .03 * n, t0 + .03 * n + .28), 1.4)        # въезжают один за другим
            x += 1100 * (1 - p)
            y, deg, piv = FLOOR + 26 + 1.2 * math.sin(s * 19 + n * 2), .6 * math.sin(s * 8 + n), 0
            if n in FALL and t > hit[n]:                       # опрокинулся набок и подпрыгнул
                u = t - hit[n]
                d = (-1, 1, -1)[FALL.index(n)]
                a = min((u / .3) ** 2, 1)
                deg = d * (90 * a - (7 * math.exp(-(u - .3) * 9) * abs(math.sin((u - .3) * 22)) if u > .3 else 0))
                lie = math.radians(abs(deg))
                low = (CH * math.cos(lie) + CW * math.sin(lie)) / 2   # насколько центр выше пола
                y -= low + 34 * math.sin(math.pi * a) * (a < 1)
                piv = None
            if n == YELLOW and t > hit[n]:                     # «почти»: встал на угол и качается, но не падает
                u = t - hit[n]
                deg = 19 * (1 - math.exp(-u * 7)) + 9 * math.sin(u * 6.2) * (1 - math.exp(-u * 4))
                x -= 16 * (1 - math.exp(-u * 7))
                piv = CW / 2
            lam = (255, 70, 60) if (n in FALL and t > hit[n]) or (n == YELLOW and t > hit[n] and math.sin((t - hit[n]) * 17) > -.1) else (80, 235, 140)
            M = K.pose((foot[0], foot[1] - CH / 2 * k), (x, y), deg, 1 / k) if piv is None else K.pose((foot[0] + piv * k, foot[1]), (x + piv, y), deg, 1 / k)
            sh = Image.new("RGBA", (240, 40), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse([20, 8, 220, 32], fill=(0, 0, 0, 150))
            K.paste(im, sh.filter(ImageFilter.GaussianBlur(5)), at=(int(x - 120), FLOOR + 10))
            K.paste(im, sp[n], M)
            # лампочка над каждым
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([x - 30, 452, x + 30, 464], 6, fill=(60, 68, 92))
            d.ellipse([x - 15, 458, x + 15, 488], fill=lam, outline=(255, 255, 255), width=2)
        # крупно: 4/10
        move = K.smooth(K.ramp(t, t_here - .25, t_here + .1))
        cx = K.lerp(960, 420, move); z0 = K.lerp(1, .78, move)
        n4 = sum(t > h for h in hit.values())
        if n4:
            last = max(h for h in hit.values() if t > h)
            pz = 1 + .22 * K.bump(t, last, .02, .18)
            q = K.back(K.ramp(t, t_ten, t_ten + .26), 2.2)
            slide = K.smooth(K.ramp(t, t_ten - .05, t_ten + .15))
            text(im, str(n4), (cx - 190 * z0 * slide, 240), 250, (255, 84, 72), z0 * pz)
            if q > .02:
                text(im, "/10", (cx + 130 * z0, 240), 250, (255, 255, 255), z0 * q)
                text(im, "≈", (cx - 372 * z0, 250), 170, (255, 214, 64), z0 * q)
        # «именно здесь»: между двумя самолётами
        q = K.ramp(t, t_here - .1, t_here + .2)
        if q > 0:
            lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
            xs = (1010, 1690)
            for x in xs:
                _plane(d, (x, 240), 78, (236, 241, 255, 255))
            for i in range(13):                               # пунктир бежит от самолёта к самолёту
                u = (i + (s * 2.2) % 1) / 13
                x = K.lerp(xs[0] + 110, xs[1] - 110, u)
                if abs(x - 1350) > 95:
                    d.ellipse([x - 8, 232, x + 8, 248], fill=(255, 210, 60, 255))
            K.paste(im, lay, alpha=K.smooth(q))
            z = K.back(q, 2.6) * (1 + .09 * abs(math.sin((t - t_here) * 7)))
            K.paste(im, sign, K.pose((75, 84), (1350, 236), 0, z), alpha=K.clamp(q * 3))
        return im
    return draw


if __name__ == "__main__":
    K.cli({"ten": ("almost-0.1", "phew-0.25", ten)}, "transfer")
