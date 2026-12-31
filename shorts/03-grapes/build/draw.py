#!/usr/bin/env python3
"""Всё, что в выпуске «Виноград» рисуется в монтаже. Локально и бесплатно: Python (Pillow, numpy) и ffmpeg.

    python3 -I shorts/03-grapes/build/draw.py                  # всё: клипы и звуки (≈ 3,5 мин)
    python3 -I shorts/03-grapes/build/draw.py sounds           # только звуки
    python3 -I shorts/03-grapes/build/draw.py clock            # один клип: plate-intro, clock, plate-months или plate-ask
    python3 -I shorts/03-grapes/build/draw.py stills <папка>   # контрольные кадры chk-*.png — в <папку> вне репозитория (≈ 20 с)

Из frames/01-plate-grape.png (тарелка с ОДНОЙ ягодой) и frames/03-clock.png (часы с пустым диском) делает:

  overlays/plate-intro.mp4    12 ягод сеткой 3×4, на кадре POP_FRAME двенадцатая (правая нижняя) исчезает с хлопком
  overlays/clock.mp4          часы: 12 меток-виноградин и обе стрелки на двенадцати; с кадра MARK_FRAME метки
                              загораются по одной (1 → 12, по часовой стрелке)
  overlays/plate-months.mp4   та же тарелка с 11 ягодами: у ягод появляются номера 1–12, место 12 пустое и жёлтое
  overlays/plate-ask.mp4      наезд на пустое место 12, остальное притемнено, контур мигает
  audio/sfx/pop.wav, bell.wav тихий хлопок и мягкий удар колокола (синтез, чужих записей нет)

Двенадцать ягод собраны руками из одной: ягода вырезана мягкой маской, тарелка под ней и под её тенью
восстановлена, ягода поставлена 12 раз с разным поворотом, размером и яркостью, у каждой своя тень.
В клипах нет слов — только цифры, поэтому один видеоряд годится для обоих языков. Наезд камеры вшит в клипы
(идёт с постоянной скоростью), так что настройки языка просто берут из клипа столько кадров, сколько длится фраза:
{"clip": "overlays/plate-intro.mp4", "frames": [POP_FRAME - <кадр хлопка в ролике>, null], "until": …}.
"""
import math
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

EP = Path(__file__).resolve().parent.parent
OUT = EP / "overlays"
SFX = EP / "audio" / "sfx"
W, H, FPS = 1080, 1920, 24
S = 2                                   # «мир» рисуется вдвое крупнее кадра: наезд до 2× остаётся резким
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
YELLOW, INK = (255, 217, 59), (20, 18, 16)          # жёлтый ключевых слов и тёмная обводка — как в подписях

# ---------- раскладка тарелки (в пикселях исходной картинки) ----------
COLS, ROWS = (432, 550, 668), (712, 866, 1020, 1174)        # центры ягод: 3 в ряд, 4 ряда
GRAPE = 0.78                                                # размер ягод относительно исходной
# номер: (поворот°, размер, сжатие по ширине, яркость, красный канал, сдвиг x, сдвиг y, черешок)
LOOKS = {
    1: (-13, 1.00, 1.00, 1.02, 1.00, 2, -1, True),
    2: (9, 0.95, 1.03, 0.97, 1.02, -2, 2, False),
    3: (-19, 1.04, 0.98, 1.00, 0.98, 1, 1, True),
    4: (16, 0.97, 1.02, 1.03, 1.01, -1, -2, True),
    5: (-5, 1.05, 0.97, 0.96, 0.99, 2, 2, False),
    6: (20, 0.93, 1.00, 1.01, 1.03, -2, 0, True),
    7: (-17, 1.02, 1.04, 0.98, 1.00, 0, -2, False),
    8: (4, 0.98, 0.99, 1.04, 0.97, 3, 1, True),
    9: (-9, 0.94, 1.02, 0.99, 1.02, -1, 2, True),
    10: (13, 1.03, 0.98, 0.97, 1.01, 1, -1, False),
    11: (-20, 0.96, 1.01, 1.02, 0.98, -3, 1, True),
    12: (7, 1.00, 1.00, 1.00, 1.00, 0, 0, True),
}
POP_FRAME, POP_LEN = 60, 7              # plate-intro.mp4: на этом кадре двенадцатая начинает исчезать
MARK_FRAME, MARK_STEP = 30, 8           # clock.mp4: первая метка загорается здесь, следующая — через столько кадров
NUM_FRAME, NUM_STEP = 5, 2              # plate-months.mp4: первый номер появляется здесь, следующий — через столько кадров
CLIP_FRAMES = {"plate-intro": 156, "clock": 150, "plate-months": 126, "plate-ask": 66}


def cell(n):
    """Центр места n (1…12, по рядам слева направо) без случайного сдвига."""
    return COLS[(n - 1) % 3], ROWS[(n - 1) // 3]


# ---------- 1. Ягода: вырезаем из исходной картинки ----------
BX0, BY0, BX1, BY1 = 440, 840, 650, 1060          # окно вокруг ягоды
STEM = (558, 860, 606, 908)                       # где черешок


def hull(points):
    """Выпуклая оболочка (ягода выпуклая — так закрываются блик и выемка у черешка)."""
    pts = sorted(set(points))

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out
    lower, upper = half(pts), half(reversed(pts))
    return lower[:-1] + upper[:-1]


def cut_grape(base):
    """Ягода с прозрачным фоном (два варианта: с черешком и без) и центр её тела в окне."""
    c = np.asarray(base.crop((BX0, BY0, BX1, BY1))).astype(np.float32)
    yellow = (c[..., 0] + c[..., 1]) / 2 - c[..., 2]            # тарелка и тень ≈ 20–65, ягода 80–145, черешок 45–85
    sx0, sy0, sx1, sy1 = STEM[0] - BX0, STEM[1] - BY0, STEM[2] - BX0, STEM[3] - BY0
    body = yellow > 72
    body[sy0:sy1, sx0:sx1] = False                                # черешок — отдельно, иначе оболочка захватит тарелку рядом с ним
    ys, xs = np.nonzero(body)
    k = 4                                                       # рисуем маску вчетверо крупнее — край выходит гладким
    big = Image.new("L", (c.shape[1] * k, c.shape[0] * k), 0)
    ImageDraw.Draw(big).polygon([((x + 0.5) * k, (y + 0.5) * k) for x, y in hull(list(zip(xs.tolist(), ys.tolist())))], fill=255)
    body_a = big.filter(ImageFilter.GaussianBlur(2.4 * k)).resize((c.shape[1], c.shape[0]), Image.LANCZOS)
    body_a = body_a.point(lambda v: max(0, min(255, int((v - 132) * 255 / (198 - 132)))))    # чуть внутрь края: без светлой каймы
    stem = np.zeros(body.shape, bool)
    stem[sy0:sy1, sx0:sx1] = yellow[sy0:sy1, sx0:sx1] > 40
    stem_a = Image.fromarray((stem * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.9))
    stem_a = stem_a.point(lambda v: max(0, min(255, int((v - 70) * 255 / (170 - 70)))))
    # цвет у самого края смешан с белой тарелкой — заменяем его цветом ягоды изнутри, чтобы на тени не было светлой каймы
    inner = np.asarray(body_a.filter(ImageFilter.MinFilter(5))).astype(np.float32)[..., None] / 255
    inner = (inner > 0.98).astype(np.float32)
    soft = [np.asarray(Image.fromarray(ch.astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.2))).astype(np.float32)
            for ch in list(np.moveaxis(c * inner, 2, 0)) + [inner[..., 0] * 255]]
    spread = np.stack(soft[:3], axis=2) / np.maximum(soft[3][..., None] / 255, 0.02)
    in_stem = np.zeros(body.shape + (1,), np.float32)
    in_stem[sy0:sy1 - 6, sx0:sx1] = 1                              # черешок оставляем как есть
    keep = np.maximum(np.maximum(inner, in_stem), (soft[3][..., None] < 40).astype(np.float32))   # далеко от ягоды — не трогаем
    c = np.clip(c * keep + spread * (1 - keep), 0, 255)
    rgb = Image.fromarray(c.astype(np.uint8))
    with_stem, bare = rgb.copy(), rgb.copy()
    with_stem.putalpha(ImageChops.lighter(body_a, stem_a))
    bare.putalpha(body_a)
    return with_stem, bare, (float(xs.mean()), float(ys.mean()))


# ---------- 2. Чистая тарелка: убираем ягоду и её тень ----------
FILL = (358, 852, 628, 1186)                     # всё, что занято ягодой и тенью


def clean_plate(base):
    """Дно тарелки почти ровное: закрашиваем окно переходом от строк над ним к строкам под ним (по каждому столбцу)."""
    a = np.asarray(base).astype(np.float32)
    x0, y0, x1, y1 = FILL
    top = a[y0 - 20:y0 - 4, x0:x1].mean(axis=0)
    bot = a[y1 + 4:y1 + 20, x0:x1].mean(axis=0)
    t = ((np.arange(y0, y1) - (y0 - 12)) / ((y1 + 12) - (y0 - 12)))[:, None, None]
    fill = top[None] * (1 - t) + bot[None] * t
    rng = np.random.default_rng(12)
    grain = rng.normal(0, 1.0, fill.shape[:2] + (1,)).astype(np.float32)        # лёгкое зерно, как на остальной тарелке
    fill = fill + grain
    mask = Image.new("L", base.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((x0 + 8, y0 + 8, x1 - 8, y1 - 8), radius=30, fill=255)
    m = np.asarray(mask.filter(ImageFilter.GaussianBlur(5))).astype(np.float32)[y0:y1, x0:x1, None] / 255
    a[y0:y1, x0:x1] = a[y0:y1, x0:x1] * (1 - m) + fill * m
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


# ---------- 3. Тарелка с ягодами ----------
class Plate:
    def __init__(self):
        base = Image.open(EP / "frames" / "01-plate-grape.png").convert("RGB")
        assert base.size == (W, H)
        self.with_stem, self.bare, self.centre = cut_grape(base)
        self.clean = clean_plate(base)
        self.back = np.asarray(self.clean.resize((W * S, H * S), Image.BICUBIC)).astype(np.float32)
        self.sprites = {n: self.sprite(n) for n in LOOKS}
        self.cache = {}

    def sprite(self, n, grow=1.0):
        """Ягода n в размере «мира»: картинка с прозрачностью, её тень и левый верхний угол в «мире»."""
        rot, size, squeeze, light, red, dx, dy, stem = LOOKS[n]
        src = self.with_stem if stem else self.bare
        pad = 40                                                  # поля, чтобы поворот шёл вокруг центра тела
        cx, cy = self.centre
        half = int(max(cx, cy, src.width - cx, src.height - cy)) + pad
        sq = Image.new("RGBA", (half * 2, half * 2), (0, 0, 0, 0))
        sq.paste(src, (round(half - cx), round(half - cy)))
        k = GRAPE * size * grow * S
        sq = sq.resize((max(2, round(sq.width * k * squeeze)), max(2, round(sq.height * k))), Image.LANCZOS)
        sq = sq.rotate(rot, Image.BICUBIC, expand=True)
        r, g, b, al = sq.split()
        r = r.point(lambda v: min(255, int(v * light * red)))
        g = g.point(lambda v: min(255, int(v * light)))
        b = b.point(lambda v: min(255, int(v * light * (2 - red))))
        sq = Image.merge("RGBA", (r, g, b, al))
        # тень: свет справа сверху, как на исходной картинке — плотная у ягоды и мягкая подальше
        m = 70 * S
        sh = Image.new("L", (sq.width + 2 * m, sq.height + 2 * m), 0)
        near, far = sh.copy(), sh.copy()
        e = GRAPE * size * S
        near.paste(al, (m + round(-11 * e), m + round(18 * e)))
        far.paste(al, (m + round(-30 * e), m + round(46 * e)))
        near = near.filter(ImageFilter.GaussianBlur(6 * e)).point(lambda v: int(v * 0.86))
        far = far.filter(ImageFilter.GaussianBlur(14 * e)).point(lambda v: int(v * 0.68))
        shadow = ImageChops.lighter(near, far)
        x, y = cell(n)
        ox, oy = round((x + dx) * S - sq.width / 2), round((y + dy) * S - sq.height / 2)
        return sq, (ox, oy), shadow, (ox - m, oy - m)

    def world(self, grapes, fade=None):
        """«Мир» с ягодами из списка. fade = {n: (рост, видимость, тень)} — для исчезающей ягоды."""
        fade = fade or {}
        key = (tuple(grapes), tuple(sorted(fade.items())))
        if key in self.cache:
            return self.cache[key].copy()
        dark = np.zeros((H * S, W * S), np.float32)
        laid = []
        for n in grapes:
            grow, seen, shade = fade.get(n, (1.0, 1.0, 1.0))
            sq, at, shadow, sat = self.sprites[n] if grow == 1.0 else self.sprite(n, grow)
            s = np.asarray(shadow).astype(np.float32) / 255 * shade
            y0, x0 = sat[1], sat[0]
            dark[y0:y0 + s.shape[0], x0:x0 + s.shape[1]] = np.maximum(dark[y0:y0 + s.shape[0], x0:x0 + s.shape[1]], s)
            laid.append((sq, at, seen))
        tint = np.array([0.50, 0.46, 0.40], np.float32)             # цвет тени на исходной картинке: тёплый, чуть в жёлтое
        img = Image.fromarray(np.clip(self.back * (1 - dark[..., None] * (1 - tint)), 0, 255).astype(np.uint8)).convert("RGBA")
        for sq, at, seen in laid:
            if seen < 1.0:
                sq = sq.copy()
                sq.putalpha(sq.getchannel("A").point(lambda v: int(v * seen)))
            img.alpha_composite(sq, at)
        img = img.convert("RGB")
        if len(self.cache) < 6:
            self.cache[key] = img
        return img.copy()


def font(px):
    return ImageFont.truetype(FONT, round(px * S))


def label(text, px, fill, stroke=0, stroke_fill=INK):
    """Цифра отдельной картинкой с прозрачностью (в размере «мира»)."""
    f = font(px)
    sw = round(stroke * S)
    box = f.getbbox(text, stroke_width=sw, anchor="mm")
    w, h = box[2] - box[0] + 8, box[3] - box[1] + 8
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((w / 2 - (box[0] + box[2]) / 2, h / 2 - (box[1] + box[3]) / 2), text, font=f, fill=fill,
                            anchor="mm", stroke_width=sw, stroke_fill=stroke_fill)
    return im


def stamp(world, sprite, x, y, grow=1.0, seen=1.0):
    """Ставит картинку центром в точку (x, y) исходной картинки."""
    if grow != 1.0:
        sprite = sprite.resize((max(1, round(sprite.width * grow)), max(1, round(sprite.height * grow))), Image.LANCZOS)
    if seen < 1.0:
        sprite = sprite.copy()
        sprite.putalpha(sprite.getchannel("A").point(lambda v: int(v * seen)))
    layer = Image.new("RGBA", world.size, (0, 0, 0, 0))
    layer.paste(sprite, (round(x * S - sprite.width / 2), round(y * S - sprite.height / 2)))
    return Image.alpha_composite(world.convert("RGBA"), layer).convert("RGB")


def ring(world, n, colour, width, seen=1.0, grow=1.0, dashes=0, glow=0.0):
    """Контур пустого места n: овал размером с ягоду. dashes > 0 — пунктир."""
    x, y = cell(n)
    rx, ry = 53 * grow, 60 * grow
    k = 2                                                           # рисуем крупнее и уменьшаем — линия гладкая
    box = round(160 * S * k)
    im = Image.new("RGBA", (box, box), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = box / 2
    bb = (c - rx * S * k, c - ry * S * k, c + rx * S * k, c + ry * S * k)
    wd = max(1, round(width * S * k))
    if dashes:
        step = 360 / dashes
        for i in range(dashes):
            d.arc(bb, i * step, i * step + step * 0.58, fill=colour + (255,), width=wd)
    else:
        d.ellipse(bb, outline=colour + (255,), width=wd)
    im = im.rotate(-8, Image.BICUBIC).resize((box // k, box // k), Image.LANCZOS)
    if glow:
        halo = im.filter(ImageFilter.GaussianBlur(7 * S))
        halo.putalpha(halo.getchannel("A").point(lambda v: min(255, int(v * 1.6 * glow))))
        world = stamp(world, halo, x, y)
    return stamp(world, im, x, y, seen=seen)


NUM_AT = (-37, -63)                     # номер стоит слева над ягодой: там нет ни черешка, ни её тени
NUM_INK = (52, 40, 32)


def numbers(world, shown, big12=1.0, seen12=1.0, grow=None):
    """Номера 1…shown у ягод; 12 — крупный жёлтый на пустом месте. grow = {n: размер} — для появления."""
    grow = grow or {}
    for n in range(1, min(shown, 11) + 1):
        x, y = cell(n)
        dx, dy = LOOKS[n][5], LOOKS[n][6]
        g = grow.get(n, 1.0)
        world = stamp(world, label(str(n), 33, NUM_INK + (240,)), x + dx + NUM_AT[0], y + dy + NUM_AT[1], grow=g,
                      seen=min(1.0, 2.2 - g) if g > 1.2 else 1.0)
    if shown >= 12:
        x, y = cell(12)
        world = stamp(world, label("12", 58, YELLOW + (255,), stroke=4.5), x, y + 1, grow=big12 * grow.get(12, 1.0), seen=seen12)
    return world


# ---------- 4. Камера и запись клипа ----------
def shoot(world, cx, cy, zoom):
    """Кадр 1080×1920: окно «мира» с центром (cx, cy) исходной картинки и увеличением zoom."""
    w, h = W / zoom, H / zoom
    x0, y0 = min(max(cx - w / 2, 0), W - w), min(max(cy - h / 2, 0), H - h)
    return world.resize((W, H), Image.LANCZOS, box=(x0 * S, y0 * S, (x0 + w) * S, (y0 + h) * S))


def record(name, frames):
    """Пишет кадры в overlays/<name>.mp4 (24 к/с, почти без потерь)."""
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"{name}.mp4"
    ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "10",
                           "-pix_fmt", "yuv420p", "-r", str(FPS), str(target)], stdin=subprocess.PIPE)
    count = 0
    for frame in frames:
        ff.stdin.write(frame.tobytes())
        count += 1
    ff.stdin.close()
    if ff.wait() != 0:
        sys.exit(f"ffmpeg не записал {target}")
    print(f"{target.name}: {count} кадров")


def push(z0, per_second, i):
    """Наезд с постоянной скоростью: увеличение на кадре i."""
    return z0 * (1 + per_second) ** (i / FPS)


PLATE_C = (550, 948)                    # центр сетки ягод


def intro_frames(plate, only=None):
    """12 ягод → на POP_FRAME двенадцатая «лопается» и пропадает → 11 ягод и пунктир на пустом месте."""
    all12, first11 = list(range(1, 13)), list(range(1, 12))
    grow = (1.00, 1.09, 1.16, 1.10, 0.92, 0.70, 0.45)              # ягода чуть раздувается и сходит на нет
    seen = (1.00, 1.00, 0.92, 0.70, 0.42, 0.20, 0.07)
    x12, y12 = cell(12)
    for i in range(CLIP_FRAMES["plate-intro"]):
        if only is not None and i not in only:
            continue
        k = i - POP_FRAME
        if k < 0:
            world = plate.world(all12)
        elif k < POP_LEN:
            world = plate.world(all12, {12: (grow[k], seen[k], seen[k] ** 1.5)})
        else:
            world = plate.world(first11)
        if 1 <= k <= 6:                                             # короткие лучики вокруг — «хлоп»
            layer = Image.new("RGBA", world.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            r0, ln, al = 58 + 9 * k, 20 - 2.2 * k, int(235 * (1 - (k - 1) / 6.5))
            for j in range(10):
                a = math.radians(j * 36 + 12)
                d.line([((x12 + math.cos(a) * r0) * S, (y12 + math.sin(a) * r0) * S),
                        ((x12 + math.cos(a) * (r0 + ln)) * S, (y12 + math.sin(a) * (r0 + ln)) * S)],
                       fill=(122, 140, 38, al), width=round(4.5 * S))
            world = Image.alpha_composite(world.convert("RGBA"), layer).convert("RGB")
        if k >= 4:                                                  # пустое место остаётся заметным
            world = ring(world, 12, (92, 80, 68), 2.6, seen=min(1.0, (k - 3) / 6) * 0.62, dashes=13)
        yield shoot(world, *PLATE_C, push(1.12, 0.030, i))


MONTHS_Z = (1.30, 0.024)


def months_world(plate, shown=12, grow=None, flash=0.0):
    world = plate.world(list(range(1, 12)))
    if shown >= 12:
        world = ring(world, 12, YELLOW if flash else (92, 80, 68), 3.4 if flash else 2.6, dashes=13,
                     seen=1.0 if flash else 0.75, glow=flash)
    else:
        world = ring(world, 12, (92, 80, 68), 2.6, seen=0.62, dashes=13)
    return numbers(world, shown, grow=grow)


def months_frames(plate, only=None):
    """Номера 1–12 появляются по одному; 12 — на пустом месте, жёлтый и крупный."""
    at = [NUM_FRAME + NUM_STEP * n for n in range(12)]             # кадры, на которых появляются номера 1…12
    done = None
    for i in range(CLIP_FRAMES["plate-months"]):
        if only is not None and i not in only:
            continue
        shown = sum(1 for f in at if f <= i)
        grow = {n + 1: (1.55, 1.22, 1.06)[i - f] for n, f in enumerate(at[:11]) if 0 <= i - f < 3}
        k12 = i - at[11]
        if 0 <= k12 < 5:
            grow[12] = (1.7, 1.4, 1.18, 1.06, 1.0)[k12]
        flash = max(0.0, 1 - k12 / 9) if k12 >= 0 else 0.0
        if shown == 12 and not grow and not flash:
            done = done or months_world(plate)
            world = done
        else:
            world = months_world(plate, shown, grow, flash)
        yield shoot(world, *PLATE_C, push(*MONTHS_Z, i))


ASK_FROM = 88                            # с какого кадра plate-months.mp4 подхватываем камеру
ASK_C, ASK_Z = (578, 986), 1.70


def ask_frames(plate, only=None):
    """Быстрый наезд на пустое место 12: остальное темнеет, жёлтый контур и число мигают."""
    lit = numbers(plate.world(list(range(1, 12))), 11)
    x12, y12 = cell(12)
    spot = Image.new("L", (W * S, H * S), 0)
    ImageDraw.Draw(spot).ellipse(((x12 - 100) * S, (y12 - 108) * S, (x12 + 100) * S, (y12 + 108) * S), fill=255)
    spot = np.asarray(spot.filter(ImageFilter.GaussianBlur(34 * S))).astype(np.float32)[..., None] / 255
    dim = Image.fromarray((np.asarray(lit).astype(np.float32) * (0.60 + 0.40 * spot)).astype(np.uint8))
    start = numbers(ring(plate.world(list(range(1, 12))), 12, (92, 80, 68), 2.6, seen=0.75, dashes=13), 12)
    z0 = push(*MONTHS_Z, ASK_FROM)
    for i in range(CLIP_FRAMES["plate-ask"]):
        if only is not None and i not in only:
            continue
        t = min(1.0, (i + 1) / 6)
        e = 1 - (1 - t) ** 3                                        # быстрый старт, мягкая остановка
        world = Image.blend(start, dim, e) if t < 1 else dim
        beat = 0.5 - 0.5 * math.cos(2 * math.pi * (i - 3) / 16)     # 0…1, полтора мигания в секунду
        world = ring(world, 12, YELLOW, 4.2, grow=1.0 + 0.10 * beat, glow=0.55 + 0.45 * beat)
        world = ring(world, 12, INK, 1.3, grow=1.0 + 0.10 * beat + 0.045, seen=0.55)
        world = numbers(world, 12, big12=1.0 + 0.12 * beat) if t >= 1 else stamp(
            world, label("12", 58, YELLOW + (255,), stroke=4.5), x12, y12 + 1, grow=1.0 + 0.12 * beat)
        zoom = z0 * (ASK_Z / z0) ** e * (1 + 0.022) ** (max(i - 5, 0) / FPS)
        cx, cy = PLATE_C[0] + (ASK_C[0] - PLATE_C[0]) * e, PLATE_C[1] + (ASK_C[1] - PLATE_C[1]) * e
        yield shoot(world, cx, cy, zoom)


# ---------- 5. Часы ----------
DIAL = (539.45, 1132.87, 116.2, 103.5, 2.0)      # центр, полуоси и наклон светящегося диска на frames/03-clock.png
CLOCK_C = (540, 1158)


class Clock:
    def __init__(self):
        base = Image.open(EP / "frames" / "03-clock.png").convert("RGB")
        assert base.size == (W, H)
        self.back = base.resize((W * S, H * S), Image.BICUBIC)

    def face(self, lit, grow=None, glow=None):
        """Циферблат на прозрачном фоне: lit меток горит (1 → 12 по часовой), стрелки на двенадцати."""
        grow, glow = grow or {}, glow or {}
        R = 520                                                     # рисуем круг крупно, потом сжимаем в овал диска
        c = R + 40
        im = Image.new("RGBA", (2 * c, 2 * c), (0, 0, 0, 0))
        halo = Image.new("RGBA", im.size, (0, 0, 0, 0))
        hd = ImageDraw.Draw(halo)
        for n in range(1, 13):
            a = math.radians(n * 30)
            g = grow.get(n, 1.0)
            ln, wd = 0.118 * R * g, 0.088 * R * g                   # метка — маленькая виноградина, вытянута к центру
            m = Image.new("RGBA", (round(ln * 2) + 24, round(ln * 2) + 24), (0, 0, 0, 0))
            md = ImageDraw.Draw(m)
            mc = m.width / 2
            bb = (mc - wd, mc - ln, mc + wd, mc + ln)
            if n <= lit:
                md.ellipse(bb, fill=(176, 194, 58, 255), outline=(102, 118, 26, 255), width=round(0.014 * R))
                md.ellipse((mc - wd * 0.50, mc - ln * 0.62, mc - wd * 0.02, mc - ln * 0.12), fill=(234, 240, 160, 235))
            else:
                md.ellipse(bb, fill=(214, 212, 176, 120), outline=(128, 132, 96, 235), width=round(0.013 * R))
            m = m.rotate(-n * 30, Image.BICUBIC)
            px, py = c + math.sin(a) * 0.80 * R, c - math.cos(a) * 0.80 * R
            im.alpha_composite(m, (round(px - mc), round(py - mc)))
            if n <= lit:
                rr = 0.17 * R
                hd.ellipse((px - rr, py - rr, px + rr, py + rr), fill=(255, 196, 40, int(150 * glow.get(n, 0.42))))
        halo = halo.filter(ImageFilter.GaussianBlur(0.045 * R))
        d = ImageDraw.Draw(im)
        # часовая стрелка — короткая и широкая, минутная — длинная и тонкая; обе смотрят на двенадцать
        d.polygon([(c - 0.066 * R, c + 0.10 * R), (c + 0.066 * R, c + 0.10 * R), (c + 0.052 * R, c - 0.35 * R),
                   (c, c - 0.46 * R), (c - 0.052 * R, c - 0.35 * R)], fill=(78, 66, 56, 255))
        d.polygon([(c - 0.030 * R, c + 0.17 * R), (c + 0.030 * R, c + 0.17 * R), (c + 0.017 * R, c - 0.60 * R),
                   (c, c - 0.665 * R), (c - 0.017 * R, c - 0.60 * R)], fill=(28, 24, 22, 255))
        d.ellipse((c - 0.075 * R, c - 0.075 * R, c + 0.075 * R, c + 0.075 * R), fill=(28, 24, 22, 255))
        d.ellipse((c - 0.028 * R, c - 0.028 * R, c + 0.028 * R, c + 0.028 * R), fill=(150, 132, 104, 255))
        out = Image.alpha_composite(halo, im)
        cx, cy, ra, rb, tilt = DIAL
        out = out.resize((round(2 * c * ra / R * S), round(2 * c * rb / R * S)), Image.LANCZOS).rotate(-tilt, Image.BICUBIC, expand=True)
        return out, (round(cx * S - out.width / 2), round(cy * S - out.height / 2))

    def world(self, lit, grow=None, glow=None):
        img = self.back.convert("RGBA")
        img.alpha_composite(*self.face(lit, grow, glow))
        return img.convert("RGB")


def clock_frames(clock, only=None):
    """Метки-виноградины загораются по одной, начиная с MARK_FRAME; камера медленно наезжает на циферблат."""
    still = {}
    for i in range(CLIP_FRAMES["clock"]):
        if only is not None and i not in only:
            continue
        lit = 0 if i < MARK_FRAME else min(12, (i - MARK_FRAME) // MARK_STEP + 1)
        age = (i - MARK_FRAME) - (lit - 1) * MARK_STEP if lit else 99            # сколько кадров горит последняя метка
        if age < 7 and lit:
            world = clock.world(lit, {lit: (1.55, 1.32, 1.16, 1.07, 1.02, 1.0, 1.0)[age]}, {lit: 1.0 - 0.58 * age / 7})
        else:
            if lit not in still:
                still.clear()
                still[lit] = clock.world(lit)
            world = still[lit]
        yield shoot(world, *CLOCK_C, push(1.60, 0.040, i))


# ---------- 6. Звуки ----------
def save_wav(name, y, sr=48000):
    SFX.mkdir(parents=True, exist_ok=True)
    y = y / np.abs(y).max() * 10 ** (-6 / 20)                       # пик −6 дБ; громкость в ролике задаёт "gain" в настройках
    with wave.open(str(SFX / name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((y * 32767).astype("<i2").tobytes())
    print(f"{name}: {len(y) / sr:.2f} с")


def sounds():
    sr = 48000
    # хлопок: короткий тон, быстро падает по высоте и громкости («поп» пузырька)
    t = np.arange(int(sr * 0.16)) / sr
    f = 360 + 620 * np.exp(-t / 0.016)
    y = np.sin(2 * np.pi * np.cumsum(f) / sr) + 0.22 * np.sin(4 * np.pi * np.cumsum(f) / sr)
    y *= (1 - np.exp(-t / 0.0015)) * np.exp(-t / 0.028)
    y[-int(sr * 0.03):] *= np.linspace(1, 0, int(sr * 0.03))
    save_wav("pop.wav", y)
    # колокол: основной тон с призвуками (гул, терция, квинта, октава), каждый затухает по-своему
    t = np.arange(int(sr * 0.95)) / sr
    f0 = 392.0
    parts = ((0.5, 0.50, 0.40), (1.0, 1.00, 0.30), (1.19, 0.42, 0.24), (1.5, 0.26, 0.19), (2.0, 0.50, 0.16),
             (2.51, 0.16, 0.10), (3.01, 0.10, 0.08), (4.07, 0.05, 0.05))
    y = sum(a * np.exp(-t / tau) * np.sin(2 * np.pi * f0 * r * t) for r, a, tau in parts)
    y *= 1 - np.exp(-t / 0.004)
    y[-int(sr * 0.2):] *= np.linspace(1, 0, int(sr * 0.2)) ** 2
    save_wav("bell.wav", y)


# ---------- 7. Запуск ----------
STILLS = {"plate-intro": (0, POP_FRAME - 1, POP_FRAME + 2, POP_FRAME + 4, POP_FRAME + 40),
          "clock": (0, MARK_FRAME + 2, MARK_FRAME + 4 * MARK_STEP + 3, MARK_FRAME + 11 * MARK_STEP + 10),
          "plate-months": (0, NUM_FRAME + 12, 60), "plate-ask": (0, 2, 7, 15)}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("all", "sounds"):
        sounds()
    if mode == "sounds":
        return
    plate, clock = Plate(), Clock()
    makers = {"plate-intro": lambda only: intro_frames(plate, only), "clock": lambda only: clock_frames(clock, only),
              "plate-months": lambda only: months_frames(plate, only), "plate-ask": lambda only: ask_frames(plate, only)}
    if mode not in ("all", "stills") and mode not in makers or mode == "stills" and len(sys.argv) < 3:
        sys.exit(__doc__)
    for name, make in makers.items():
        if mode in makers and name != mode:
            continue
        if mode == "stills":
            folder = Path(sys.argv[2])
            folder.mkdir(parents=True, exist_ok=True)
            for i, frame in zip(STILLS[name], make(set(STILLS[name]))):
                frame.save(folder / f"chk-{name}-{i:03d}.png")
            print(f"{name}: контрольные кадры {STILLS[name]}")
        else:
            record(name, make(None))


if __name__ == "__main__":
    main()
