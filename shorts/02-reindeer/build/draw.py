#!/usr/bin/env python3
"""Всё, что в выпуске «Зимнее зрение» рисуется в монтаже — локально и бесплатно (Pillow, numpy, ffmpeg).

    python3 -I shorts/02-reindeer/build/draw.py            # всё (≈ 20 с)
    python3 -I shorts/02-reindeer/build/draw.py card       # только названное: eye, close, card

Пишет в shorts/02-reindeer/overlays/ (всё общее для RU и EN, кроме двух подписей схемы):
  eye-summer.mp4       летний глаз: по морде проходит свет «фонарика», в зрачке загорается золотой отсвет
  eye-winter-in.mp4    наплыв лето → зима (ракурс тот же), отсвет гаснет
  eye-winter-blue.mp4  зимний глаз: в зрачке загорается синий отсвет
  eye-winter-blue.png  он же готовым кадром (фон под схему и для отъезда)
  eye-split.mp4        сравнение: слева лето с золотым отсветом, справа зима с синим, линия через зрачок
  close-eyes.mp4       03-meet → 04-night-mode: герой закрывает глаза (наплыв в 4 кадра)
  card.png, ray-in.png, ray-out.png                 схема глаза в разрезе (без слов), луч туда и луч обратно
  label-retina-<язык>.png, label-layer-<язык>.png   подписи схемы

Клипы — в полный кадр и без движения камеры: наезд и все времена задаёт сборщик (segments и overlays
в build/<язык>.json), поэтому один и тот же клип годится обоим языкам. Отсвет рисуется только внутри
зрачка, поверх него остаются блики роговицы: ни лучей из глаза, ни свечения радужки.
"""
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

EP = Path(__file__).resolve().parents[1]
OUT = EP / "overlays"
W, H, FPS = 1080, 1920, 24
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"

# Зрачок на 01-eye-summer / 02-eye-winter (кадры совпадают пиксель в пиксель): центр, полуоси, «квадратность».
PUPIL = (571.0, 972.0, 84.0, 69.0, 2.3)
GOLD = ((1.00, 0.83, 0.42), (0.78, 0.48, 0.07), (0.26, 0.13, 0.00))    # отсвет: середина, кольцо, край
BLUE = ((0.40, 0.70, 1.00), (0.05, 0.26, 0.80), (0.00, 0.04, 0.28))
WARM, COOL = (1.00, 0.95, 0.82), (0.86, 0.95, 1.00)                      # оттенок света «фонарика»

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)


def load(name):
    return np.asarray(Image.open(EP / "frames" / name).convert("RGB"), dtype=np.float32) / 255


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def eyeshine(colors):
    """Отсвет: мягкий свет из глубины зрачка, к краю гаснет. Возвращает слой RGB (0…1), вне зрачка — ноль."""
    cx, cy, a, b, n = PUPIL
    rho = (np.abs((xx - cx) / a) ** n + np.abs((yy - cy) / b) ** n) ** (1 / n)
    mask = smooth((1 - rho) * min(a, b) / 10)                 # 10 пикселей мягкого края, наружу не выходит
    r = np.clip(np.hypot((xx - cx) / a, (yy - cy - 5) / b), 0, 1)
    core, mid, edge = (np.array(c, dtype=np.float32) for c in colors)
    t1, t2 = smooth(r / 0.65)[..., None], smooth((r - 0.45) / 0.55)[..., None]
    col = (core * (1 - t1) + mid * t1) * (1 - t2) + edge * t2
    return col * mask[..., None] * 0.95


def lit(img, at, power, tint, sigma=300.0):
    """Пятно света на картинке (фонарик со стороны зрителя): мягко высветляет шерсть вокруг точки at."""
    if power <= 0:
        return img
    spot = np.exp(-((xx - at[0]) ** 2 + (yy - at[1]) ** 2) / (2 * sigma * sigma))[..., None]
    return np.clip(img * (1 + power * spot * np.array(tint, dtype=np.float32)), 0, 1)


def screen(img, layer, alpha):
    """Свет складывается с тем, что уже есть в кадре (блики и отражение неба остаются поверх отсвета)."""
    return 1 - (1 - img) * (1 - np.clip(layer * alpha, 0, 1))


def write_clip(name, frames):
    """Кадры (float RGB 0…1; одинаковые подряд можно отдавать тем же объектом) → mp4 24 к/с."""
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "8", "-pix_fmt", "yuv444p", str(OUT / name)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    last, raw, n = None, b"", 0
    for f in frames:
        if f is not last:
            raw, last = (np.clip(f, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes(), f
        proc.stdin.write(raw)
        n += 1
    proc.stdin.close()
    if proc.wait():
        raise SystemExit(f"ffmpeg не записал {name}")
    print(f"{name}: {n} кадров ({n / FPS:.2f} с)")


def save_png(name, arr):
    Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)).save(OUT / name)
    print(name)


# ---------- глаз: лето, зима, сравнение ----------
def eye_clips():
    summer, winter = load("01-eye-summer.png"), load("02-eye-winter.png")
    gold, blue = eyeshine(GOLD), eyeshine(BLUE)
    eye = PUPIL[:2]

    # 1. Лето: свет приходит снизу слева и останавливается на глазу, отсвет загорается, когда свет дошёл.
    def summer_frames(total=110):
        hold = None
        for f in range(total):
            t = f / FPS
            if t >= 1.5:
                hold = screen(lit(summer, eye, 0.12, WARM), gold, 1.0) if hold is None else hold
                yield hold
                continue
            k = 1 - (1 - min(t / 0.85, 1)) ** 3                              # свет подлетает и тормозит
            at = (-200 + (eye[0] + 200) * k, 1350 + (eye[1] - 1350) * k)
            power = 0.42 * float(smooth(t / 0.15)) - 0.30 * float(smooth((t - 0.85) / 0.65))
            yield screen(lit(summer, at, power, WARM), gold, float(smooth((t - 0.50) / 0.45)))

    frames = list(summer_frames())
    write_clip("eye-summer.mp4", frames)
    summer_gold = frames[-1]

    # 2. Наплыв на зиму за 7 кадров; зимний глаз пока без отсвета.
    write_clip("eye-winter-in.mp4", [summer_gold * (1 - k) + winter * k if k < 1 else winter
                                    for k in (float(smooth((f + 1) / 8)) for f in range(60))])

    # 3. Синий отсвет: загорается за треть секунды, чуть ярче нормы и обратно.
    bloom = [0.20, 0.50, 0.80, 1.00, 1.12, 1.08, 1.03]
    winter_blue = screen(lit(winter, eye, 0.10, COOL), blue, 1.0)
    write_clip("eye-winter-blue.mp4", [screen(lit(winter, eye, 0.10 * min(a, 1), COOL), blue, a) for a in bloom]
               + [winter_blue] * (48 - len(bloom)))
    save_png("eye-winter-blue.png", winter_blue)

    # 4. Сравнение: одна и та же точка съёмки, линия идёт через центр зрачка. Зимняя половина въезжает справа.
    sun, snow = badge("sun"), badge("snow")

    def split(xd, icons):
        k = smooth((xx - xd) / 1.5 + 0.5)[..., None]                         # граница шириной ~1,5 пикселя
        out = summer_gold * (1 - k) + winter_blue * k
        d = np.abs(xx - xd)[..., None]
        out = out * (1 - 0.35 * smooth(1 - d / 16))                          # лёгкая тень по обе стороны линии
        out = out * (1 - smooth(4 - d)) + smooth(4 - d)                      # сама линия, белая, 6 пикселей
        if icons > 0:
            for img, at in ((sun, (eye[0] - 230, 590)), (snow, (eye[0] + 230, 590))):
                out = paste(out, img, at, icons)
        return out

    steady = split(eye[0], 1.0)
    write_clip("eye-split.mp4", [split(eye[0] + 300 * (1 - (f / 10)) ** 3, float(smooth((f - 7) / 6))) if f < 13 else steady
                                for f in range(72)])


def paste(img, rgba, center, alpha=1.0):
    """Кладёт значок (RGBA, float) центром в точку center."""
    h, w = rgba.shape[:2]
    x0, y0 = round(center[0] - w / 2), round(center[1] - h / 2)
    out = img.copy()
    a = rgba[..., 3:] * alpha
    out[y0:y0 + h, x0:x0 + w] = out[y0:y0 + h, x0:x0 + w] * (1 - a) + rgba[..., :3] * a
    return out


def badge(kind, r=56, s=4):
    """Значок вместо слова: солнце (лето) или снежинка (зима) на тёмном кружке."""
    size = (r + 4) * 2
    im = Image.new("RGBA", (size * s, size * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = size * s / 2
    d.ellipse([c - r * s, c - r * s, c + r * s, c + r * s], fill=(9, 14, 26, 218), outline=(255, 255, 255, 70), width=2 * s)
    if kind == "sun":
        col = (255, 203, 74, 255)
        d.ellipse([c - 17 * s, c - 17 * s, c + 17 * s, c + 17 * s], fill=col)
        for i in range(8):
            a = np.pi * i / 4
            d.line([c + np.cos(a) * 25 * s, c + np.sin(a) * 25 * s, c + np.cos(a) * 37 * s, c + np.sin(a) * 37 * s], fill=col, width=7 * s)
    else:
        col = (214, 238, 255, 255)
        for i in range(6):
            a = np.pi * i / 3 + np.pi / 6
            ux, uy = np.cos(a), np.sin(a)
            d.line([c, c, c + ux * 37 * s, c + uy * 37 * s], fill=col, width=6 * s)
            for side in (-1, 1):                                             # короткие веточки на каждом луче
                b = a + side * np.pi / 3.2
                px, py = c + ux * 22 * s, c + uy * 22 * s
                d.line([px, py, px + np.cos(b) * 12 * s, py + np.sin(b) * 12 * s], fill=col, width=5 * s)
    im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255


# ---------- финал: герой закрывает глаза ----------
def close_eyes():
    a, b = load("03-meet.png"), load("04-night-mode.png")
    write_clip("close-eyes.mp4", [a * (1 - k) + b * k if k < 1 else b for k in ((f + 1) / 5 for f in range(72))])


# ---------- схема: глаз в разрезе (вид сбоку, свет приходит слева) ----------
CARD = (70, 940, 840, 572)          # x, y, ширина, высота карточки в кадре: ниже глаза, выше нижней пятой части
S = 3                               # рисуем втрое крупнее и уменьшаем — края выходят гладкими
EC, ER = (300, 286), 180            # центр и радиус глазного яблока (в координатах карточки)
PANEL = (9, 14, 26)
RETINA, LAYER = (255, 150, 125), (95, 175, 255)
HIT = (EC[0] + ER - 15, EC[1] + 4)  # здесь луч, пройдя сетчатку, упирается в отражающий слой
RAY_IN, RAY_OUT = ((26, 254), HIT), (HIT, (26, 330))
LABELS = {"ru": {"retina": "сетчатка", "layer": "отражающий слой"}, "en": {"retina": "retina", "layer": "reflective layer"}}


def p(*xy):
    return [v * S for v in xy]


def ring(d, center, r, width, start, end, color):
    """Дуга толщиной width с серединой на радиусе r; углы — по часовой стрелке от «трёх часов»."""
    rr = r + width / 2
    d.arc(p(center[0] - rr, center[1] - rr, center[0] + rr, center[1] + rr), start, end, fill=color, width=round(width * S))
    for ang in (start, end):                                                 # скруглённые концы
        x, y = center[0] + r * np.cos(np.radians(ang)), center[1] + r * np.sin(np.radians(ang))
        d.ellipse(p(x - width / 2, y - width / 2, x + width / 2, y + width / 2), fill=color)


def stroke(d, a, b, width, color):
    d.line(p(*a, *b), fill=color, width=round(width * S))
    for x, y in (a, b):
        d.ellipse(p(x - width / 2, y - width / 2, x + width / 2, y + width / 2), fill=color)


def arrow(d, a, b, at, color, width=8, head=30):
    """Луч от a к b со стрелкой в доле пути at."""
    stroke(d, a, b, width, color)
    ux, uy = np.array(b, dtype=float) - np.array(a, dtype=float)
    n = np.hypot(ux, uy)
    ux, uy = ux / n, uy / n
    tx, ty = a[0] + (b[0] - a[0]) * at + ux * head / 2, a[1] + (b[1] - a[1]) * at + uy * head / 2
    bx, by = tx - ux * head, ty - uy * head
    d.polygon(p(tx, ty, bx - uy * head * 0.55, by + ux * head * 0.55, bx + uy * head * 0.55, by - ux * head * 0.55), fill=color)


def layer():
    im = Image.new("RGBA", (CARD[2] * S, CARD[3] * S), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def to_frame(im, name):
    """Слой карточки → прозрачный PNG в полный кадр (накладывается сборщиком в точке 0,0)."""
    full = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    full.paste(im.resize((CARD[2], CARD[3]), Image.LANCZOS), (CARD[0], CARD[1]))
    full.save(OUT / name)
    print(name)


def card():
    cx, cy = EC
    # основа: тёмная плашка и глаз в разрезе — склера, роговица, радужка со зрачком, хрусталик, сетчатка, слой за ней
    im, d = layer()
    d.rounded_rectangle(p(1, 1, CARD[2] - 1, CARD[3] - 1), radius=44 * S, fill=(*PANEL, 232), outline=(255, 255, 255, 56), width=2 * S)
    d.ellipse(p(cx - ER + 3, cy - ER + 3, cx + ER - 3, cy + ER - 3), fill=(21, 33, 58, 255))               # стекловидное тело
    ring(d, EC, ER - 21, 11, 280, 80, (*RETINA, 255))                        # сетчатка выстилает глаз изнутри
    ring(d, EC, ER - 10, 10, 305, 55, (*LAYER, 255))                         # отражающий слой — сразу за сетчаткой
    ring(d, EC, ER, 7, 213, 147, (236, 241, 250, 255))                       # склера; спереди разрыв под роговицу
    ring(d, (cx - 99.1, cy), 110.9, 6, 117.9, 242.1, (176, 212, 255, 255))   # роговица
    d.ellipse(p(cx - 132, cy - 58, cx - 78, cy + 58), fill=(150, 200, 255, 60), outline=(190, 222, 255, 210), width=4 * S)   # хрусталик
    for sgn in (-1, 1):                                                      # радужка: между её краями — зрачок
        stroke(d, (cx - 150, cy + sgn * 90), (cx - 147, cy + sgn * 44), 11, (198, 130, 72, 255))
    to_frame(im, "card.png")

    # луч входит через зрачок и проходит сетчатку
    im, d = layer()
    arrow(d, *RAY_IN, 0.12, (255, 243, 205, 255))
    to_frame(im, "ray-in.png")

    # слой отражает его обратно — снова сквозь сетчатку и наружу через зрачок
    im, d = layer()
    arrow(d, *RAY_OUT, 0.88, (140, 205, 255, 255))
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse(p(HIT[0] - 20, HIT[1] - 20, HIT[0] + 20, HIT[1] + 20), fill=(190, 225, 255, 170))
    im = Image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7 * S)), im)
    ImageDraw.Draw(im).ellipse(p(HIT[0] - 8, HIT[1] - 8, HIT[0] + 8, HIT[1] + 8), fill=(255, 255, 255, 255))
    to_frame(im, "ray-out.png")

    # подписи: у каждого языка свои, место и выноски общие
    font = ImageFont.truetype(FONT, 54 * S)
    right = 806
    for lang, words in LABELS.items():
        # «сетчатка» — справа вверху, выноска к сетчатке
        im, d = layer()
        dot = (cx + (ER - 21) * np.cos(np.radians(-48)), cy + (ER - 21) * np.sin(np.radians(-48)))
        left = right - font.getlength(words["retina"]) / S
        stroke(d, dot, (468, 84), 4, (*RETINA, 255))
        stroke(d, (468, 84), (left - 16, 84), 4, (*RETINA, 255))
        d.ellipse(p(dot[0] - 8, dot[1] - 8, dot[0] + 8, dot[1] + 8), fill=(*RETINA, 255), outline=(*PANEL, 255), width=2 * S)
        d.text(p(right, 84), words["retina"], font=font, fill=(*RETINA, 255), anchor="rm", stroke_width=3 * S, stroke_fill=(*PANEL, 255))
        to_frame(im, f"label-retina-{lang}.png")

        # «отражающий слой» — под глазом, выноска к слою за сетчаткой
        im, d = layer()
        dot = (cx + (ER - 10) * np.cos(np.radians(48)), cy + (ER - 10) * np.sin(np.radians(48)))
        left = right - font.getlength(words["layer"]) / S
        stroke(d, dot, (max(left + 60, dot[0] + 12), 478), 4, (*LAYER, 255))
        d.ellipse(p(dot[0] - 8, dot[1] - 8, dot[0] + 8, dot[1] + 8), fill=(*LAYER, 255), outline=(*PANEL, 255), width=2 * S)
        d.text(p(right, 516), words["layer"], font=font, fill=(*LAYER, 255), anchor="rm", stroke_width=3 * S, stroke_fill=(*PANEL, 255))
        to_frame(im, f"label-layer-{lang}.png")


if __name__ == "__main__":
    import sys
    OUT.mkdir(exist_ok=True)
    parts = {"eye": eye_clips, "close": close_eyes, "card": card}
    for name in sys.argv[1:] or parts:           # без аргументов — всё; иначе только названное: eye, close, card
        parts[name]()
