#!/usr/bin/env python3
"""Всё, что в выпуске «Орбита» нарисовано в монтаже. Локально и бесплатно: Pillow + numpy + ffmpeg.

    python3 -I shorts/01-orbit/build/draw.py            # всё заново (≈ 1 мин)
    python3 -I shorts/01-orbit/build/draw.py card pouch  # только названное: sunrise daynight card pouch badge labels

Пишет в shorts/01-orbit/overlays/ (на эти файлы ссылаются build/ru.json и build/en.json):
  sunrise.mp4      ночь → рассвет: свет приходит справа, от иллюминатора (кадры 0–1 ночь, 2–11 рассвет, дальше день)
  daynight.mp4     день → ночь → день → ночь (два заката и рассвет подряд), дальше ночь
  orbit-card.mp4   общий план с карточкой-схемой: Земля, тень, орбита, точка станции; когда точка входит
                   в тень (кадр CARD_IN), в отсеке темнеет. Наезд камеры уже внутри клипа — продолжает сегмент
                   перед ним (zoom до CARD_Z0), поэтому в настройках у клипа zoom не ставится
  pouch.mp4        пакетик вплывает слева и покачивается, герой переводит на него взгляд (01-wake → 03-breakfast)
  badge-x16.png    «☀ ×16» — общий для обоих языков
  label-90-ru.png, label-90-en.png — подпись схемы «≈ 90 мин» / «≈ 90 min» (единственное, что зависит от языка)

Все клипы 1080×1920, 24 к/с, без текста — годятся для обоих языков; время задают настройки (frames / until).
Клипы кодируются так же, как сборщик кодирует картинки (та же матрица цвета), поэтому на склейках цвет не скачет.
"""
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

EP = Path(__file__).resolve().parent.parent
OUT = EP / "overlays"
W, H, FPS = 1080, 1920, 24
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
YELLOW, INK, WHITE = (255, 217, 59), (20, 18, 16), (255, 255, 255)

# --- схема: место карточки в кадре и ход точки (кадры клипа) ---
CARD_BOX = (60, 1050, 800, 1530)      # над нижней пятой кадра, левее иллюминатора, ниже подбородка
CARD_Z0, CARD_ZRATE = 1.05, 0.0007    # наезд общего плана: с этого масштаба кончается сегмент перед карточкой
CARD_IN = 56                          # на этом кадре точка входит в тень Земли и в отсеке начинает темнеть
CARD_DIM = 9                          # за сколько кадров темнеет
CARD_FRAMES = 96
EARTH, R_EARTH, R_ORBIT = (424, 186), 106, 150    # в координатах карточки
LABEL_AT = (430, 1466)                # центр подписи «≈ 90 мин» в кадре
BADGE_AT = (440, 1285)                # центр «☀ ×16» в кадре (на спальнике: ни лица, ни иллюминатора)


def load(name):
    return np.asarray(Image.open(EP / "frames" / name).convert("RGB"), dtype=np.float32)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def writer(name):
    """Кадры RGB → mp4 почти без потерь; цветовая матрица — та же по умолчанию, что у сборщика для PNG."""
    OUT.mkdir(exist_ok=True)
    return subprocess.Popen(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "9", "-pix_fmt", "yuv420p",
         "-g", "48", str(OUT / name)], stdin=subprocess.PIPE)


def put(proc, frame):
    proc.stdin.write(np.clip(frame + 0.5, 0, 255).astype(np.uint8).tobytes())


def done(proc, name, n):
    proc.stdin.close()
    if proc.wait():
        sys.exit(f"ffmpeg не записал {name}")
    print(f"{name}: {n} кадров")


# ---------- свет: ночь ↔ день ----------
_X = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :, None]      # 0 — левый край, 1 — правый (там иллюминатор)


def light(dark, wake, p, soft=0.75):
    """p = 0 ночь … 1 день. Свет идёт волной от правого края: это рассвет в иллюминаторе, а не простой наплыв."""
    if p <= 0:
        return dark
    if p >= 1:
        return wake
    a = np.clip((p * (1 + soft) - (1 - _X)) / soft, 0, 1)
    return dark + (wake - dark) * (a * a * (3 - 2 * a))


def sunrise():
    dark, wake = load("02-dark.png"), load("01-wake.png")
    n, sweep = 120, 10
    out = writer("sunrise.mp4")
    for f in range(n):
        put(out, light(dark, wake, ease((f - 1) / sweep)))
    done(out, "sunrise.mp4", n)


def daynight():
    dark, wake = load("02-dark.png"), load("01-wake.png")
    keys = [(0, 1), (3, 1), (11, 0), (16, 0), (24, 1), (29, 1), (37, 0)]      # (кадр, свет) — дальше ночь
    n = 80
    out = writer("daynight.mp4")
    for f in range(n):
        p = keys[-1][1]
        for (f0, p0), (f1, p1) in zip(keys, keys[1:]):
            if f0 <= f <= f1:
                p = p0 + (p1 - p0) * ease((f - f0) / (f1 - f0))
                break
        put(out, light(dark, wake, p))
    done(out, "daynight.mp4", n)


# ---------- схема орбиты ----------
S = 2                                   # рисуем вдвое крупнее и уменьшаем — края выходят гладкими
SHADOW_HALF = math.degrees(math.asin(R_EARTH / R_ORBIT))        # половина дуги орбиты, лежащей в тени


def orbit_xy(deg, r=R_ORBIT):
    """Угол считается от оси «прочь от Солнца» (вправо), против часовой стрелки."""
    return EARTH[0] + r * math.cos(math.radians(deg)), EARTH[1] - r * math.sin(math.radians(deg))


def in_shadow(deg):
    return abs((deg + 180) % 360 - 180) < SHADOW_HALF


def card_static():
    cw, ch = CARD_BOX[2] - CARD_BOX[0], CARD_BOX[3] - CARD_BOX[1]
    w, h = cw * S, ch * S
    ex, ey = EARTH[0] * S, EARTH[1] * S
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # фон: тёмный космос, слева тёплое свечение — там Солнце
    glow = np.clip(1 - np.hypot(xx + 70 * S, yy - ey) / (330 * S), 0, 1) ** 2
    bg = np.stack([22 + 150 * glow, 34 + 100 * glow, 78 + 10 * glow, np.full_like(xx, 255)], axis=-1)
    img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    rng = np.random.default_rng(16)
    for _ in range(46):                                               # редкие звёзды
        x, y, r = rng.uniform(170 * S, w), rng.uniform(0, h), rng.uniform(0.8, 2.0) * S
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, int(rng.uniform(60, 150))))
    # край Солнца и лучи — свет идёт слева направо
    d.ellipse((-150 * S, ey - 110 * S, 26 * S, ey + 110 * S), fill=(255, 224, 90, 255))
    d.ellipse((-150 * S, ey - 110 * S, 26 * S, ey + 110 * S), outline=(255, 244, 190, 255), width=3 * S)
    for dy in (-72, 0, 72):
        y, x0, x1 = ey + dy * S, 56 * S, 206 * S
        d.line((x0, y, x1 - 16 * S, y), fill=(255, 217, 59, 235), width=7 * S)
        d.polygon([(x1, y), (x1 - 30 * S, y - 16 * S), (x1 - 30 * S, y + 16 * S)], fill=(255, 217, 59, 235))
    # тень Земли: полоса вправо от планеты
    shade = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shade).rectangle((ex, ey - R_EARTH * S, w, ey + R_EARTH * S), fill=235)
    img.paste(Image.new("RGBA", (w, h), (2, 4, 14, 255)), (0, 0), shade.filter(ImageFilter.GaussianBlur(3 * S)))
    d = ImageDraw.Draw(img, "RGBA")
    for sy in (-1, 1):                                                # границы тени пунктиром
        for x in range(ex + 6 * S, w, 26 * S):
            d.line((x, ey + sy * R_EARTH * S, x + 12 * S, ey + sy * R_EARTH * S), fill=(170, 185, 230, 190), width=2 * S)
    # орбита: пунктирное кольцо, в тени — тусклее
    for a in range(0, 360, 8):
        col = (115, 128, 175, 170) if in_shadow(a + 2.5) else (225, 234, 255, 235)
        box = (ex - R_ORBIT * S, ey - R_ORBIT * S, ex + R_ORBIT * S, ey + R_ORBIT * S)
        d.arc(box, start=-(a + 5), end=-a, fill=col, width=5 * S)
    # Земля: левая половина освещена, правая — ночь с огоньками городов
    r = R_EARTH * S
    disc = Image.new("L", (w, h), 0)
    ImageDraw.Draw(disc).ellipse((ex - r, ey - r, ex + r, ey + r), fill=255)
    day = Image.new("RGBA", (w, h), (46, 138, 232, 255))
    dd = ImageDraw.Draw(day)
    dd.ellipse((ex - r * 1.15, ey - r * 1.15, ex + r * 0.35, ey + r * 0.75), fill=(72, 166, 246, 255))    # блик со стороны Солнца
    for bx, by, bw, bh in ((-0.62, -0.42, 0.42, 0.34), (-0.36, -0.10, 0.30, 0.46), (-0.80, 0.22, 0.30, 0.26),
                           (-0.30, 0.52, 0.26, 0.22), (0.10, -0.62, 0.40, 0.24), (0.24, 0.10, 0.30, 0.40), (0.50, -0.20, 0.26, 0.3)):
        dd.ellipse((ex + bx * r, ey + by * r, ex + (bx + bw) * r, ey + (by + bh) * r), fill=(74, 178, 104, 255))
    for bx, by, bw, bh in ((-0.9, -0.16, 0.5, 0.09), (-0.5, 0.36, 0.5, 0.08), (-0.2, -0.7, 0.4, 0.08)):
        dd.ellipse((ex + bx * r, ey + by * r, ex + (bx + bw) * r, ey + (by + bh) * r), fill=(240, 248, 255, 235))
    night = Image.new("RGBA", (w, h), (12, 20, 50, 255))
    dn = ImageDraw.Draw(night)
    for bx, by, bw, bh in ((0.10, -0.62, 0.40, 0.24), (0.24, 0.10, 0.30, 0.40), (0.50, -0.20, 0.26, 0.3)):
        dn.ellipse((ex + bx * r, ey + by * r, ex + (bx + bw) * r, ey + (by + bh) * r), fill=(20, 32, 62, 255))
    for _ in range(26):                                               # города на ночной стороне
        a, q = rng.uniform(-1.3, 1.3), rng.uniform(0.15, 0.9)
        x, y, pr = ex + q * r * math.cos(a), ey + q * r * math.sin(a), rng.uniform(1.2, 2.4) * S
        dn.ellipse((x - pr, y - pr, x + pr, y + pr), fill=(255, 214, 120, 255))
    lit = Image.new("L", (w, h), 0)
    ImageDraw.Draw(lit).rectangle((0, 0, ex, h), fill=255)             # терминатор — вертикаль по центру планеты
    lit = lit.filter(ImageFilter.GaussianBlur(7 * S))
    planet = Image.composite(day, night, lit)
    img.paste(planet, (0, 0), disc)
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse((ex - r, ey - r, ex + r, ey + r), outline=(190, 225, 255, 200), width=2 * S)
    # форма карточки: скруглённые углы и светлая рамка
    shape = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shape).rounded_rectangle((0, 0, w - 1, h - 1), radius=44 * S, fill=255)
    img.putalpha(shape)
    ImageDraw.Draw(img, "RGBA").rounded_rectangle((2 * S, 2 * S, w - 1 - 2 * S, h - 1 - 2 * S), radius=42 * S,
                                                    outline=(255, 255, 255, 235), width=5 * S)
    return img


def card_frame(static, deg):
    """Карточка с точкой станции на угле deg и коротким следом за ней."""
    img = static.copy()
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay, "RGBA")
    dim = in_shadow(deg)
    core = (150, 165, 205) if dim else (255, 255, 255)
    for k in range(40, 0, -1):                                        # след: 40 коротких отрезков, гаснет к хвосту
        a = deg - k * 1.6
        if a < START_DEG:
            continue
        col = (120, 132, 178) if in_shadow(a) else (255, 228, 120)
        (x0, y0), (x1, y1) = orbit_xy(a), orbit_xy(a + 1.9)
        d.line((x0 * S, y0 * S, x1 * S, y1 * S), fill=(*col, int(255 * (1 - k / 40) ** 1.2)), width=10 * S)
    x, y = orbit_xy(deg)
    if not dim:                                                       # на свету точка сияет
        halo = Image.new("L", img.size, 0)
        ImageDraw.Draw(halo).ellipse(((x - 34) * S, (y - 34) * S, (x + 34) * S, (y + 34) * S), fill=170)
        lay.paste(Image.new("RGBA", img.size, (255, 226, 110, 255)), (0, 0), halo.filter(ImageFilter.GaussianBlur(9 * S)))
        d = ImageDraw.Draw(lay, "RGBA")
    d.ellipse(((x - 18) * S, (y - 18) * S, (x + 18) * S, (y + 18) * S), fill=(*INK, 255))
    d.ellipse(((x - 13) * S, (y - 13) * S, (x + 13) * S, (y + 13) * S), fill=(*core, 255))
    alpha = img.getchannel("A")
    img = Image.alpha_composite(img, lay)
    img.putalpha(alpha)                                               # след и сияние не вылезают за края карточки
    return img.resize((img.width // S, img.height // S), Image.LANCZOS)


# точка идёт против часовой стрелки с постоянной скоростью: старт сразу после выхода из тени, вход в тень на кадре CARD_IN
START_DEG = SHADOW_HALF + 12
DEG_PER_FRAME = (360 - SHADOW_HALF - START_DEG) / CARD_IN


def card():
    dark, wake = load("02-dark.png"), load("01-wake.png")
    static = card_static()
    cw, ch = CARD_BOX[2] - CARD_BOX[0], CARD_BOX[3] - CARD_BOX[1]
    shadow = Image.new("L", (cw + 120, ch + 120), 0)
    ImageDraw.Draw(shadow).rounded_rectangle((60, 60, cw + 60, ch + 60), radius=44, fill=150)
    shadow = shadow.filter(ImageFilter.GaussianBlur(16))
    out = writer("orbit-card.mp4")
    last = None
    for f in range(CARD_FRAMES):
        deg = START_DEG + DEG_PER_FRAME * f
        last = deg
        base = Image.fromarray(np.clip(light(dark, wake, 1 - ease((f - CARD_IN) / CARD_DIM)) + 0.5, 0, 255).astype(np.uint8))
        z = CARD_Z0 + CARD_ZRATE * f                                  # тот же наезд, что у сборщика: центр по ширине, верх на месте
        x0 = (W - W / z) / 2
        frame = base.transform((W, H), Image.EXTENT, (x0, 0, x0 + W / z, H / z), Image.BICUBIC)
        k = ease((f + 1) / 5)                                         # карточка появляется за 5 кадров, слегка вырастая
        c = card_frame(static, deg)
        if k < 1:
            sc = 0.9 + 0.1 * k
            c = c.resize((round(cw * sc), round(ch * sc)), Image.LANCZOS)
            c.putalpha(c.getchannel("A").point(lambda v: int(v * k)))
        cx, cy = (CARD_BOX[0] + CARD_BOX[2]) // 2, (CARD_BOX[1] + CARD_BOX[3]) // 2
        frame.paste((0, 0, 0), (CARD_BOX[0] - 60, CARD_BOX[1] - 48), shadow.point(lambda v: int(v * k)))
        frame.paste(c, (cx - c.width // 2, cy - c.height // 2), c)
        put(out, np.asarray(frame, dtype=np.float32))
    done(out, "orbit-card.mp4", CARD_FRAMES)
    turn = (360 - 2 * SHADOW_HALF) / DEG_PER_FRAME
    print(f"  точка: {DEG_PER_FRAME:.2f}° за кадр, вход в тень на кадре {CARD_IN}, выход из тени на кадре "
          f"{CARD_IN + 2 * SHADOW_HALF / DEG_PER_FRAME:.0f} — клип надо обрезать раньше (последний угол {last % 360:.0f}°); "
          f"виток — {(turn + 2 * SHADOW_HALF / DEG_PER_FRAME) / FPS:.1f} с")


# ---------- пакетик завтрака ----------
def pouch():
    wake, food = load("01-wake.png"), load("03-breakfast.png")
    diff = np.abs(wake - food).max(axis=2)
    box = (170, 690, 400, 970)                                        # вокруг пакетика на 03-breakfast
    m = Image.fromarray(((diff > 12) * 255).astype(np.uint8)).crop(box)
    m = m.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))        # закрыть дырки там, где фольга по цвету как фон
    ImageDraw.floodfill(m, (0, 0), 128)                                # всё, до чего добрались снаружи, — фон; остальное — пакетик
    m = m.point(lambda v: 0 if v == 128 else 255).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    sprite = Image.fromarray(food.astype(np.uint8)).crop(box).convert("RGBA")
    sprite.putalpha(m)
    mask_full = np.zeros((H, W, 1), np.float32)
    grow = np.asarray(m.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(2)), dtype=np.float32) / 255
    mask_full[box[1]:box[3], box[0]:box[2], 0] = grow
    clean = food * (1 - mask_full) + wake * mask_full                 # 03-breakfast без пакетика: меняется только лицо
    pad = 80
    big = Image.new("RGBA", (sprite.width + 2 * pad, sprite.height + 2 * pad), (0, 0, 0, 0))
    big.paste(sprite, (pad, pad))
    n, arrive = 130, 17
    out = writer("pouch.mp4")
    for f in range(n):
        t = f / FPS
        k = 1 - (1 - min(f / arrive, 1.0)) ** 3                       # вплывает слева и тормозит
        settle = ease((f - arrive * 0.6) / 12)                        # потом едва заметно покачивается — невесомость
        dx = -400 * (1 - k) + settle * 5.0 * math.sin(2 * math.pi * t / 3.6)
        dy = 46 * (1 - k) - settle * 6.0 * math.sin(2 * math.pi * (t - 0.5) / 2.9)
        rot = -34 * (1 - k) + settle * 2.6 * math.sin(2 * math.pi * (t - 0.3) / 3.3)
        look = ease((f - arrive * 0.55) / 5)                          # взгляд переходит на пакетик, когда тот подплыл
        frame = Image.fromarray(np.clip(wake + (clean - wake) * look + 0.5, 0, 255).astype(np.uint8))
        # спрайт: поворот вокруг своего центра и сдвиг с точностью до долей пикселя
        cx, cy = big.width / 2, big.height / 2
        co, si = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        fx, fy = dx - math.floor(dx), dy - math.floor(dy)
        mat = (co, si, cx - co * (cx + fx) - si * (cy + fy), -si, co, cy + si * (cx + fx) - co * (cy + fy))
        spr = big.transform(big.size, Image.AFFINE, mat, Image.BICUBIC)
        frame.paste(spr, (box[0] - pad + math.floor(dx), box[1] - pad + math.floor(dy)), spr)
        put(out, np.asarray(frame, dtype=np.float32))
    done(out, "pouch.mp4", n)


# ---------- надписи ----------
def outlined(text_parts, size, stroke):
    """Строка из кусков [(текст, цвет), …] с тёмной обводкой и мягкой тенью; возвращает RGBA по размеру текста."""
    font = ImageFont.truetype(FONT, size * S)
    full = "".join(t for t, _ in text_parts)
    l, t, r, b = font.getbbox(full, stroke_width=stroke * S)
    pad = 24 * S
    img = Image.new("RGBA", (r - l + 2 * pad, b - t + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    x = pad - l
    for layer, off, fill, alpha in ((sh, 5 * S, (0, 0, 0), 150), (img, 0, None, 255)):
        d, cur = ImageDraw.Draw(layer), x
        for part, col in text_parts:
            d.text((cur + off // 2, pad - t + off), part, font=font, fill=(*(fill or col), alpha),
                   stroke_width=stroke * S, stroke_fill=(*(fill or INK), alpha))
            cur += font.getlength(part)
    out = Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3 * S)), img)
    return out.resize((out.width // S, out.height // S), Image.LANCZOS)


def full_frame(piece, center, name):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x, y = center[0] - piece.width // 2, center[1] - piece.height // 2
    img.alpha_composite(piece, (x, y))
    OUT.mkdir(exist_ok=True)
    img.save(OUT / name)
    print(f"{name}: рисунок занимает x {x}–{x + piece.width}, y {y}–{y + piece.height}")


def labels():
    for lang, unit in (("ru", " мин"), ("en", " min")):
        full_frame(outlined([("≈ ", WHITE), ("90", YELLOW), (unit, WHITE)], 76, 5), LABEL_AT, f"label-90-{lang}.png")


def badge():
    num = outlined([("×16", YELLOW)], 228, 12)
    sun_r = 68 * S                                                    # значок солнца: «×16» — это рассветы, а не даты
    side = sun_r * 2 + 150 * S
    sun = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    c = side / 2
    for layer_fill, grow in ((INK, 12 * S), ((255, 190, 40), 0)):     # сначала тёмная обводка, потом сам значок
        d = ImageDraw.Draw(sun)
        for i in range(8):
            a = math.radians(i * 45 + 22.5)
            tip, base, half = sun_r * 1.62 + grow * 0.9, sun_r * 1.16 - grow * 0.4, sun_r * 0.24 + grow * 0.7
            px, py = math.cos(a), math.sin(a)
            d.polygon([(c + px * tip, c + py * tip), (c + px * base - py * half, c + py * base + px * half),
                       (c + px * base + py * half, c + py * base - px * half)], fill=(*layer_fill, 255))
        d.ellipse((c - sun_r - grow, c - sun_r - grow, c + sun_r + grow, c + sun_r + grow), fill=(*layer_fill, 255))
    ImageDraw.Draw(sun).ellipse((c - sun_r, c - sun_r, c + sun_r, c + sun_r), fill=(*YELLOW, 255))
    sun = sun.resize((side // S, side // S), Image.LANCZOS)
    gap = -34
    piece = Image.new("RGBA", (sun.width + gap + num.width, max(sun.height, num.height)), (0, 0, 0, 0))
    piece.alpha_composite(sun, (0, (piece.height - sun.height) // 2 + 6))
    piece.alpha_composite(num, (sun.width + gap, (piece.height - num.height) // 2))
    full_frame(piece, BADGE_AT, "badge-x16.png")


if __name__ == "__main__":
    todo = {"sunrise": sunrise, "daynight": daynight, "card": card, "pouch": pouch, "badge": badge, "labels": labels}
    for name in sys.argv[1:] or todo:
        if name not in todo:
            sys.exit(f"не знаю «{name}»; есть: {' '.join(todo)}")
        todo[name]()
