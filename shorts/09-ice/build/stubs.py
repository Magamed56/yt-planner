#!/usr/bin/env python3
"""Картинки-заглушки для выпуска про лёд — чтобы проверять draw.py, пока владелец не прислал настоящие кадры.

    python3 -I shorts/09-ice/build/stubs.py <папка>        # папка ВНЕ репозитория; в shorts/09-ice/frames/ не класть

Рисует кодом (Pillow) семь картинок 1080×1920 с теми же именами и той же раскладкой, что в frames.md:
i01-hold, i02-splash, i03-macro-clear, i04-macro-cracked, i05-listen, i06-tea, i07-final.
Это схемы, а не иллюстрации: важно только, ГДЕ стоят кубик, стакан, кружка и герои. Числа GEO в draw.py
по умолчанию подогнаны под эти заглушки; под настоящие картинки их надо выставить заново (draw.py … guides).
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, S = 1080, 1920, 2          # рисуем вдвое крупнее и уменьшаем — края гладкие
SKIN, HAIR, HOODIE = (238, 186, 150), (38, 30, 34), (205, 214, 226)
LEMON, LEMON_DEEP = (250, 232, 140), (236, 196, 84)
GINGER, SWEATER, TEA = (214, 106, 40), (196, 44, 44), (150, 84, 36)


def P(*v):
    return [x * S for x in v]


def canvas(color):
    return Image.new("RGB", (W * S, H * S), color)


def done(im, path):
    im.resize((W, H), Image.LANCZOS).save(path, optimize=True)
    print(path)


def vgrad(top, bottom, y0=0, y1=H):
    t = np.clip((np.arange(H * S, dtype=np.float32) / S - y0) / max(y1 - y0, 1), 0, 1)[:, None, None]
    arr = np.asarray(top, dtype=np.float32) * (1 - t) + np.asarray(bottom, dtype=np.float32) * t
    return Image.fromarray(np.broadcast_to(arr, (H * S, W * S, 3)).astype(np.uint8))


def soft(im, layer, blur):
    """Кладёт слой RGBA, размыв его (мягкие тени и блики)."""
    im.paste(layer.filter(ImageFilter.GaussianBlur(blur * S)), (0, 0), layer.filter(ImageFilter.GaussianBlur(blur * S)))


def kitchen():
    im = vgrad((246, 236, 214), (232, 214, 186), 0, 1300)
    d = ImageDraw.Draw(im)
    d.rectangle(P(700, 90, 1080, 900), fill=(214, 232, 244))                      # окно справа
    for x in (700, 880):
        d.rectangle(P(x, 90, x + 14, 900), fill=(250, 248, 240))
    d.rectangle(P(700, 480, 1080, 494), fill=(250, 248, 240))
    d.rectangle(P(60, 150, 420, 170), fill=(196, 170, 138))                       # полка
    d.ellipse(P(120, 60, 230, 150), fill=(120, 160, 110))
    d.rectangle(P(290, 90, 350, 150), fill=(236, 226, 210))
    d.rectangle(P(0, 1060, 1080, 1090), fill=(206, 188, 164))                     # столешница за спиной
    d.rectangle(P(0, 1090, 1080, 1500), fill=(190, 176, 160))
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse(P(560, -200, 1400, 900), fill=(255, 250, 225, 90))
    soft(im, glow, 90)
    return im


def table(im):
    d = ImageDraw.Draw(im)
    d.rectangle(P(0, 1560, 1080, 1920), fill=(150, 96, 58))
    for y in range(1580, 1920, 34):
        d.line(P(0, y, 1080, y + 6), fill=(134, 84, 50), width=2 * S)
    d.rectangle(P(0, 1560, 1080, 1572), fill=(176, 120, 76))


def curls(d, cx, cy, r, color=HAIR, seed=1):
    rng = np.random.default_rng(seed)
    for _ in range(46):
        a, q = rng.uniform(math.pi * 0.98, math.pi * 2.02), rng.uniform(0.55, 1.08)
        x, y = cx + math.cos(a) * r * q, cy + math.sin(a) * r * q * 0.92
        rr = rng.uniform(0.22, 0.34) * r
        d.ellipse(P(x - rr, y - rr, x + rr, y + rr), fill=color)


def head(d, cx, cy, r, hair=HAIR, wide=False, glasses=None, seed=1, look=(0, 0)):
    d.ellipse(P(cx - r, cy - r * 1.08, cx + r, cy + r * 1.08), fill=SKIN)
    d.ellipse(P(cx + r * 0.9, cy - r * 0.1, cx + r * 1.12, cy + r * 0.28), fill=SKIN)      # ухо
    d.ellipse(P(cx - r * 1.12, cy - r * 0.1, cx - r * 0.9, cy + r * 0.28), fill=SKIN)
    curls(d, cx, cy - r * 0.42, r * 1.02, hair, seed)
    e = r * (0.17 if wide else 0.13)
    for sx in (-0.38, 0.38):
        ex, ey = cx + sx * r, cy + r * 0.08
        d.ellipse(P(ex - e, ey - e, ex + e, ey + e), fill=(255, 255, 255))
        d.ellipse(P(ex - e * 0.55 + look[0], ey - e * 0.55 + look[1], ex + e * 0.55 + look[0], ey + e * 0.55 + look[1]), fill=(60, 44, 30))
        d.arc(P(ex - e * 1.5, ey - e * (2.9 if wide else 2.2), ex + e * 1.5, ey - e * 0.6), 200, 340, fill=hair, width=round(r * 0.05 * S))
        if glasses:
            g = r * 0.3
            d.ellipse(P(ex - g, ey - g, ex + g, ey + g), fill=glasses, outline=(40, 40, 50), width=4 * S)
    rng = np.random.default_rng(seed + 9)
    for _ in range(14):                                                          # веснушки
        fx, fy = cx + rng.uniform(-0.5, 0.5) * r, cy + rng.uniform(0.28, 0.48) * r
        d.ellipse(P(fx - 2, fy - 2, fx + 2, fy + 2), fill=(196, 130, 100))
    d.arc(P(cx - r * 0.3, cy + r * 0.38, cx + r * 0.3, cy + r * 0.72), 20, 160, fill=(150, 80, 70), width=round(r * 0.05 * S))


def body(d, cx, top, w, color, bottom=1600):
    d.rounded_rectangle(P(cx - w / 2, top, cx + w / 2, bottom), radius=w * 0.32 * S, fill=color)


def arm(d, a, b, color, hand=True, w=74):
    d.line(P(*a, *b), fill=color, width=w * S)
    d.ellipse(P(a[0] - w / 2, a[1] - w / 2, a[0] + w / 2, a[1] + w / 2), fill=color)
    if hand:
        d.ellipse(P(b[0] - 46, b[1] - 46, b[0] + 46, b[1] + 46), fill=SKIN)


def ice(im, cx, cy, size, tilt=8):
    """Маленький прозрачный кубик."""
    lay = Image.new("RGBA", (round(size * 1.6) * S, round(size * 1.6) * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    c, h = lay.width / 2, size * S / 2
    d.rounded_rectangle((c - h, c - h, c + h, c + h), radius=h * 0.26, fill=(226, 242, 252, 190), outline=(255, 255, 255, 255), width=4 * S)
    d.rounded_rectangle((c - h * 0.62, c - h * 0.62, c + h * 0.62, c + h * 0.62), radius=h * 0.2, outline=(255, 255, 255, 150), width=2 * S)
    d.line((c - h * 0.7, c - h * 0.45, c - h * 0.2, c - h * 0.75), fill=(255, 255, 255, 240), width=5 * S)
    lay = lay.rotate(tilt, resample=Image.BICUBIC)
    im.paste(lay, (round(cx * S - lay.width / 2), round(cy * S - lay.height / 2)), lay)


GLASS = (425, 1180, 655, 1620)       # стакан: лево, верх (край), право, дно
SURFACE = 1240                        # уровень лимонада


def glass(im, cube=None, splash=False):
    x0, y0, x1, y1 = GLASS
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle(P(x0 + 8, SURFACE, x1 - 8, y1 - 10), radius=22 * S, fill=(*LEMON, 235))
    d.rectangle(P(x0 + 8, SURFACE, x1 - 8, SURFACE + 30), fill=(*LEMON, 235))
    d.ellipse(P(x0 + 8, SURFACE - 14, x1 - 8, SURFACE + 14), fill=(255, 244, 176, 255))
    im.paste(lay, (0, 0), lay)
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(5)
    for _ in range(26):
        bx, by, br = rng.uniform(x0 + 24, x1 - 24), rng.uniform(SURFACE + 30, y1 - 30), rng.uniform(2, 5)
        d.ellipse(P(bx - br, by - br, bx + br, by + br), outline=(255, 252, 226), width=S)
    if cube:
        ice(im, *cube)
    if splash:
        for k in range(9):                                                       # корона
            a = -math.pi * (0.12 + 0.76 * k / 8)
            bx, by = 540 + math.cos(a) * 96, SURFACE - 6
            tx, ty = 540 + math.cos(a) * 150, SURFACE + math.sin(a) * 120 - 18
            d.line(P(bx, by, tx, ty), fill=(255, 246, 190), width=9 * S)
            d.ellipse(P(tx - 11, ty - 11, tx + 11, ty + 11), fill=(255, 248, 200))
        for bx, by, br in ((430, 1060, 9), (640, 1040, 7), (590, 1000, 6), (470, 1010, 5), (690, 1110, 6)):
            d.ellipse(P(bx - br, by - br, bx + br, by + br), fill=(255, 246, 190))
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle(P(x0, y0, x1, y1), radius=26 * S, outline=(255, 255, 255, 235), width=5 * S, fill=(255, 255, 255, 26))
    d.line(P(x0 + 26, y0 + 40, x0 + 26, y1 - 60), fill=(255, 255, 255, 170), width=8 * S)
    d.ellipse(P(x1 - 40, y0 - 42, x1 + 44, y0 + 42), fill=(250, 214, 70, 255), outline=(255, 240, 150, 255), width=6 * S)   # долька лимона
    im.paste(lay, (0, 0), lay)


def scene_boy(pose):
    im = kitchen()
    d = ImageDraw.Draw(im)
    if pose == "listen":
        body(d, 330, 1260, 520, HOODIE)
        arm(d, (560, 1480), (760, 1540), HOODIE)
        table(im)
        glass(im, cube=(540, 1330, 118, 14))
        d = ImageDraw.Draw(im)
        head(d, 236, 1290, 168, wide=True, look=(8, 2))
    else:
        body(d, 470, 1060, 560, HOODIE)
        head(d, 440, 830, 176, look=(5, 8))
        arm(d, (740, 1200), (640, 1010), HOODIE)
        d.ellipse(P(726, 1470, 856, 1590), fill=HOODIE)
        table(im)
        glass(im, cube=(540, 1246, 118, 12) if pose == "splash" else None, splash=pose == "splash")
        d = ImageDraw.Draw(im)
        if pose == "hold":
            ice(im, 540, 1040, 118)
            d.line(P(620, 1000, 588, 1010), fill=SKIN, width=30 * S)                 # два пальца держат кубик
            d.line(P(626, 1030, 592, 1064), fill=SKIN, width=30 * S)
        else:
            d.line(P(620, 990, 596, 960), fill=SKIN, width=30 * S)                   # пальцы разжаты
            d.line(P(630, 1030, 610, 1066), fill=SKIN, width=30 * S)
    return im


MUG = (250, 1120, 420, 1330)          # кружка друга: лево, верх, право, низ


def scene_tea(final):
    im = kitchen()
    d = ImageDraw.Draw(im)
    body(d, 300, 1030, 500, SWEATER)                                                # друг слева
    head(d, 300, 800, 170, hair=GINGER, seed=4, glasses=(240, 244, 248) if final else (214, 232, 244, 255), look=(6, 8))
    body(d, 810, 1090, 480, HOODIE)                                                 # герой справа
    head(d, 800, 870, 166, look=(-8, 4))
    table(im)
    d = ImageDraw.Draw(im)
    arm(d, (150, 1300), (250, 1250), SWEATER)                                       # рука с кружкой
    x0, y0, x1, y1 = MUG
    d.rounded_rectangle(P(x0, y0, x1, y1), radius=24 * S, fill=(246, 244, 238))
    d.arc(P(x1 - 30, y0 + 40, x1 + 60, y1 - 40), -90, 90, fill=(246, 244, 238), width=18 * S)
    d.ellipse(P(x0 + 10, y0 - 16, x1 - 10, y0 + 20), fill=TEA)
    if final:
        for k in range(7):                                                          # всплеск над кружкой
            a = -math.pi * (0.15 + 0.7 * k / 6)
            tx, ty = 335 + math.cos(a) * 120, y0 + math.sin(a) * 130
            d.line(P(335 + math.cos(a) * 60, y0, tx, ty), fill=(176, 108, 50), width=9 * S)
            d.ellipse(P(tx - 10, ty - 10, tx + 10, ty + 10), fill=(186, 118, 58))
        arm(d, (440, 1230), (420, 1040), SWEATER)
        arm(d, (700, 1180), (690, 900), HOODIE, hand=False)                         # пальцы в ушах
        arm(d, (920, 1180), (910, 900), HOODIE, hand=False)
        d.ellipse(P(640, 850, 700, 910), fill=SKIN)
        d.ellipse(P(900, 850, 960, 910), fill=SKIN)
    else:
        arm(d, (440, 1230), (360, 960), SWEATER)                                    # рука с кубиком над кружкой
        ice(im, 335, 930, 104)
        d = ImageDraw.Draw(im)
        arm(d, (690, 1240), (650, 1060), HOODIE)                                    # ладони «подожди»
        arm(d, (930, 1240), (960, 1060), HOODIE)
    return im


CUBE = (540, 1114, 648)               # макро: центр кубика (58 % высоты) и ширина (60 % кадра)


def scene_macro(cracked):
    im = vgrad((252, 240, 168), (238, 200, 92))
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse(P(380, 300, 1300, 1300), fill=(255, 252, 214, 150))
    soft(im, glow, 120)
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(3)
    for _ in range(70):
        bx, by, br = rng.uniform(20, 1060), rng.uniform(560, 1900), rng.uniform(2, 7)
        d.ellipse(P(bx - br, by - br, bx + br, by + br), outline=(255, 253, 232), width=S)
    cx, cy, w = CUBE
    h = w / 2
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    box = P(cx - h, cy - h, cx + h, cy + h)
    d.rounded_rectangle(box, radius=h * 0.2 * S, fill=(244, 248, 240, 130))
    shade = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(shade).polygon(P(cx - h, cy + h, cx + h, cy + h, cx + h, cy - h * 0.2), fill=(206, 170, 80, 110))
    lay.alpha_composite(shade.filter(ImageFilter.GaussianBlur(60 * S)))
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius=h * 0.2 * S, fill=255)
    lay.putalpha(Image.composite(lay.getchannel("A"), Image.new("L", im.size, 0), mask))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle(box, radius=h * 0.2 * S, outline=(255, 255, 255, 255), width=7 * S)
    ins = h * 0.26
    d.rounded_rectangle(P(cx - h + ins, cy - h + ins, cx + h - ins, cy + h - ins), radius=h * 0.14 * S, outline=(255, 255, 255, 120), width=3 * S)
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):                            # рёбра к внутренней грани
        d.line(P(cx + sx * (h - 12), cy + sy * (h - 12), cx + sx * (h - ins), cy + sy * (h - ins)), fill=(255, 255, 255, 110), width=3 * S)
    d.line(P(cx - h + 40, cy - h + 150, cx - h + 150, cy - h + 40), fill=(255, 255, 255, 235), width=14 * S)
    d.line(P(cx - h + 44, cy - h + 210, cx - h + 80, cy - h + 174), fill=(255, 255, 255, 200), width=10 * S)
    im.paste(lay, (0, 0), lay)
    if cracked:
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        rng = np.random.default_rng(12)
        for k in range(9):
            a = 2 * math.pi * k / 9 + rng.uniform(-0.25, 0.25)
            x, y, pts = cx, cy, [(cx, cy)]
            for _ in range(7):
                a2 = a + rng.uniform(-0.5, 0.5)
                x, y = x + math.cos(a2) * 44, y + math.sin(a2) * 44
                if max(abs(x - cx), abs(y - cy)) > h - 30:
                    break
                pts.append((x, y))
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                d.line(P(ax, ay, bx, by), fill=(255, 255, 255, 245), width=5 * S)
            if len(pts) > 3:
                d.polygon(P(*pts[0], *pts[2], pts[3][0] + 26, pts[3][1] - 18), fill=(255, 255, 255, 70))
        lay2 = lay.filter(ImageFilter.GaussianBlur(5 * S))
        im.paste(lay2, (0, 0), lay2)
        im.paste(lay, (0, 0), lay)
    return im


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    if "shorts/09-ice/frames" in str(out.resolve()):
        sys.exit("заглушки не кладём в папку настоящих картинок")
    out.mkdir(parents=True, exist_ok=True)
    done(scene_boy("hold"), out / "i01-hold.png")
    done(scene_boy("splash"), out / "i02-splash.png")
    done(scene_macro(False), out / "i03-macro-clear.png")
    done(scene_macro(True), out / "i04-macro-cracked.png")
    done(scene_boy("listen"), out / "i05-listen.png")
    done(scene_tea(False), out / "i06-tea.png")
    done(scene_tea(True), out / "i07-final.png")
