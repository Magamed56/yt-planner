"""Два бега сразу: слева герои, справа чемодан (3D), у обоих часы 40:00; потом 3D на весь экран и часы до нуля.

    python3 -I build/transfer_split.py split <выход.mp4> [--times …] [--render папка с transfer-ru-3d.mp4] [--stills "сек,сек"]

split  you-0.1 → almost-0.1
beats(T) — удары сердца (секунды главы): их же берёт sfx_transfer.py, чтобы звук и сердечко совпадали.
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import road_kit as K  # noqa: E402

ORIGIN = "him-0.15"                                           # где у 3D-сцены ноль (как в chapters/transfer-ru.json)


def beats(T):
    """Сердце разгоняется: от 1,5 удара в секунду до 3,2 к моменту «не успевает»."""
    t, end, out = T("yourun-0.1"), T("late+1.0"), []
    a = t
    while t < end:
        out.append(round(t, 3))
        t += 1 / K.lerp(1.5, 3.2, K.clamp((t - a) / (end - a)))
    return out


def clock_left(T, t):
    """Минуты на часах (в секундах): 40:00 → 0."""
    a, b = T("yourun"), T("late+1.0")
    return 2400 * (1 - K.clamp((t - a) / (b - a))) ** .8 if t > a else 2400


def clock(sec, t, red=0.0, heart=0.0):
    """Табло часов: только цифры и сердечко."""
    s, w, h = 2, 400, 116
    im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    col = tuple(int(K.lerp(a, b, red)) for a, b in zip((255, 214, 64), (255, 72, 62)))
    d.rounded_rectangle([2, 2, w * s - 3, h * s - 3], 30 * s, fill=(12, 18, 34, 238), outline=(*col, 255), width=5 * s)
    f = ImageFont.truetype(K.FONT, 78 * s)
    m, c = divmod(int(math.ceil(sec)), 60)
    y = h * s / 2
    for i, ch in enumerate(f"{m:02d}{c:02d}"):
        d.text(((134 + (0, 54, 128, 182)[i]) * s, y), ch, font=f, fill=(*col, 255), anchor="mm")
    if sec <= 0 or (t * 2) % 1 < .62 or sec >= 2400:
        for dy in (-15, 15):
            d.ellipse([(225 - 6) * s, y + (dy - 6) * s, (225 + 6) * s, y + (dy + 6) * s], fill=(*col, 255))
    # сердечко
    r = 19 * s * (1 + .34 * heart); cx, cy = 62 * s, y - 2 * s
    pts = []
    for k in range(60):
        q = 2 * math.pi * k / 60
        pts.append((cx + r * 1.15 * math.sin(q) ** 3, cy - r * (13 * math.cos(q) - 5 * math.cos(2 * q) - 2 * math.cos(3 * q) - math.cos(4 * q)) / 13.5))
    d.polygon(pts, fill=(240, 54, 66, 255))
    return im.resize((w, h), Image.Resampling.LANCZOS)


def split(T):
    from transfer_run import Runners
    R = Runners()
    D = K.Clip(T.render / f"transfer-{T.lang}-3d.mp4")
    zero = T(ORIGIN)
    t0, t_him, t_full, t_late, t_end = T("you-0.1"), T("him-0.1"), T("hruns-0.1"), T("late"), T("late+1.0")
    bt = beats(T)
    yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)
    vig = np.clip((np.hypot((xx - 960) / 960, (yy - 540) / 540) - .62) / .8, 0, 1)[..., None]

    def beat(t):
        last = max([b for b in bt if b <= t], default=None)
        return 0.0 if last is None else math.exp(-(t - last) * 9)

    def draw(t):
        h = beat(t)
        # граница экранов: 1980 (героев видно целиком) → 960 → −60 (чемодан на весь экран)
        edge = K.lerp(2000, 960, K.smooth(K.ramp(t, t0, t0 + .32)))
        edge = K.lerp(edge, -80, K.smooth(K.ramp(t, t_full, t_full + .34)))
        im = D(max(t - zero, 0))
        off = round(452 * (1 - K.smooth(K.ramp(t, t_full, t_full + .34))))   # пока экран разделён, чемодан — в середине своей половины
        if off:
            im = Image.fromarray(np.roll(np.asarray(im), off, 1))
        if edge > -60:
            wait = 1 - K.smooth(K.ramp(t, t_him, t_him + .25))  # пока речь о «тебе», правая половина ждёт в тени
            if wait > .01:
                g = K.arr(im)
                g = g * (1 - wait) + (g.mean(-1, keepdims=True) * np.array([.34, .38, .5], np.float32)) * wait
                im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))
            kick = .025 * h
            q = K.smooth(K.ramp(t, t0, t0 + .32))
            left = R.frame(t, dx=K.lerp(0, -322, q), dy=K.lerp(0, 112, q), z=K.lerp(1.02, .9, q) + kick * .4, speed=1.15 + .3 * K.ramp(t, T("yourun-0.1"), T("yourun+0.3")))
            m = np.clip((edge - (xx - 960) * 0 - (xx + .075 * (yy - 540))) / 2 + .5, 0, 1)
            M = Image.fromarray((m * 255).astype(np.uint8))
            im.paste(left, (0, 0), M)
            d = ImageDraw.Draw(im)
            e = lambda y: edge - .075 * (y - 540)
            d.polygon([(e(-5) - 8, -5), (e(-5) + 8, -5), (e(1085) + 8, 1085), (e(1085) - 8, 1085)], fill=(255, 255, 255))
        sec = clock_left(T, t)
        full = K.smooth(K.ramp(t, t_full, t_full + .34))
        red = K.clamp((t - (t_late - 1.2)) / 1.2)
        if t > t_end:
            red = 1.0 if (t * 4) % 1 < .6 else .25
        # тревожная рамка к концу
        k = .55 * K.ramp(t, t_late - 1.5, t_end) * (.55 + .45 * h)
        if k > .01:
            g = K.arr(im)
            im = Image.fromarray(np.clip(g * (1 - k * vig) + np.array([205, 16, 20], np.float32) * k * vig, 0, 255).astype(np.uint8))
        for who, at0, x, y in (("you40", T("you40-0.05"), 262, 92), ("him40", T("him40-0.05"), 1446, 92)):
            p = K.ramp(t, at0, at0 + .24)
            if p <= 0:
                continue
            a = 1.0
            if who == "you40":
                a = 1 - full
                s2 = sec
            else:
                x = K.lerp(x, 1640, full); y = K.lerp(y, 98, full)
                s2 = sec if t > T("yourun") else 2400
            if a < .02:
                continue
            z = K.back(p, 2.6) * (1 + .03 * h) * (1.0 if who == "you40" else K.lerp(1, 1.12, full))
            z *= 1 + .12 * K.bump(t, t_end, .03, .4)
            sp = clock(s2, t, red, h)
            K.paste(im, sp, K.pose((200, 58), (x, y), 0, z), alpha=a * K.clamp(p * 3))
        sh = 7 * math.exp(-(t - t_end) * 9) * math.sin((t - t_end) * 80) if t > t_end else 0
        return K.crop(im, 960 + sh, 540, 1.012) if abs(sh) > .3 else im
    return draw


if __name__ == "__main__":
    K.cli({"split": ("you-0.1", "almost-0.1", split)}, "transfer")
