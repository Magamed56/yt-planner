"""Свет и время: смена дня и ночи волной света, пятно «фонарика», отсвет в зрачке, ход часовых стрелок.

Откуда взято: рассвет и «день → ночь → день» в отсеке станции (01-orbit: свет приходит волной от иллюминатора, а не
простым наплывом), свет фонарика и золотой/синий отсвет в глазу оленя (02-reindeer), стрелки на пустом диске часов
(03-grapes). Ускорение времени — это быстрые ключи level у relight() и быстрый ход стрелок у clock().
Координаты и размеры — в пикселях кадра 1080×1920.
"""
import math

import numpy as np
from PIL import Image, ImageDraw

from . import core

WARM, COOL = (1.00, 0.95, 0.82), (0.86, 0.95, 1.00)                       # оттенок света фонарика
GOLD = ((1.00, 0.83, 0.42), (0.78, 0.48, 0.07), (0.26, 0.13, 0.00))     # отсвет: середина, кольцо, край
BLUE = ((0.40, 0.70, 1.00), (0.05, 0.26, 0.80), (0.00, 0.04, 0.28))
_SIDES = {"right": (1, 0), "left": (-1, 0), "top": (0, -1), "bottom": (0, 1)}


def relight(dark, bright, n=None, level=1.0, source="right", soft=0.75):
    """Смена света между двумя картинками одного кадра: тёмной (ночь) и светлой (день).

    level   0 — ночь … 1 — день: число или ключи. Рассвет: [(1, 0), (11, 1)]; два заката и рассвет подряд (ускоренные
            сутки на орбите): [(0, 1), (3, 1), (11, 0), (16, 0), (24, 1), (29, 1), (37, 0)];
    source  откуда приходит свет: "right", "left", "top", "bottom" — волна идёт от этого края (там окно, иллюминатор);
            None — ровный наплыв по всему кадру;
    soft    ширина волны (доля кадра): меньше — граница света резче.
    Ночь и день отдаются теми же массивами, что пришли (их не надо менять), промежуточные кадры — новые.
    """
    if dark.shape != bright.shape:
        raise ValueError(f"картинки разного размера: {dark.shape} и {bright.shape}")
    if n is None:
        raise ValueError("relight: нужно число кадров n")
    h, w = dark.shape[:2]
    lo, diff = dark.astype(np.float32), bright.astype(np.float32) - dark.astype(np.float32)
    ramp = None
    if source is not None:
        vx, vy = _SIDES[source]
        xs, ys = np.linspace(0, 1, w, dtype=np.float32)[None, :], np.linspace(0, 1, h, dtype=np.float32)[:, None]
        ramp = ((xs if vx > 0 else 1 - xs) if vx else (ys if vy > 0 else 1 - ys)) * np.ones((h, w), dtype=np.float32)
    for i in range(n):
        p = float(core.track(level, i))
        if p <= 0:
            yield dark
        elif p >= 1:
            yield bright
        elif ramp is None:
            yield np.clip(lo + diff * p + 0.5, 0, 255).astype(np.uint8)
        else:
            a = np.clip((p * (1 + soft) - (1 - ramp)) / soft, 0, 1)
            yield np.clip(lo + diff * (a * a * (3 - 2 * a))[..., None] + 0.5, 0, 255).astype(np.uint8)


def spotlight(src, n=None, at=(540, 960), power=0.4, tint=WARM, sigma=300.0):
    """Пятно света на картинке (фонарик со стороны зрителя): мягко высветляет всё вокруг точки.

    at      где пятно: точка или ключи — свет может подлететь и остановиться ([(0, (-200, 1350)), (20, (571, 972), "out")]);
    power   сила: число или ключи (0.42 — яркая вспышка, 0.12 — ровный свет); tint — оттенок (WARM, COOL); sigma — размер пятна.
    """
    for i, frame in enumerate(core.as_frames(src, n)):
        pw = float(core.track(power, i))
        if pw <= 0:
            yield frame
            continue
        k = core.scale_of(frame)
        h, w = frame.shape[:2]
        x, y = core.track(at, i)
        sg = sigma * k
        gx = np.exp(-((np.arange(w, dtype=np.float32) - x * k) ** 2) / (2 * sg * sg))[None, :, None]
        gy = np.exp(-((np.arange(h, dtype=np.float32) - y * k) ** 2) / (2 * sg * sg))[:, None, None]
        img = frame.astype(np.float32)
        img *= 1 + (gy * gx) * (pw * np.asarray(tint, dtype=np.float32))
        yield np.clip(img + 0.5, 0, 255).astype(np.uint8)


def shine(src, n=None, center=(571, 972), axes=(84, 69), colors=GOLD, level=1.0, square=2.3):
    """Отсвет из глубины зрачка (или светящееся окошко, индикатор): мягкий свет внутри овала, к краю гаснет.

    center, axes  середина и полуоси овала; square — «квадратность» (2 — эллипс, больше — ближе к скруглённому прямоугольнику);
    colors        три цвета 0…1: середина, кольцо, край (GOLD, BLUE); level — яркость: число или ключи (можно чуть больше 1 —
                  короткая вспышка: [(0, 0.2), (3, 1.0), (4, 1.12), (6, 1.0)]).
    Свет складывается с картинкой («экран»): блики, которые уже есть в зрачке, остаются поверх. За край овала не выходит.
    """
    for i, frame in enumerate(core.as_frames(src, n)):
        lv = float(core.track(level, i))
        if lv <= 0:
            yield frame
            continue
        k = core.scale_of(frame)
        cx, cy, a, b = center[0] * k, center[1] * k, axes[0] * k, axes[1] * k
        x0, y0 = max(int(cx - a) - 2, 0), max(int(cy - b) - 2, 0)
        x1, y1 = min(int(cx + a) + 3, frame.shape[1]), min(int(cy + b) + 3, frame.shape[0])
        if x0 >= x1 or y0 >= y1:
            yield frame
            continue
        xs, ys = np.arange(x0, x1, dtype=np.float32)[None, :], np.arange(y0, y1, dtype=np.float32)[:, None]
        rho = (np.abs((xs - cx) / a) ** square + np.abs((ys - cy) / b) ** square) ** (1 / square)
        mask = core.ease((1 - rho) * min(a, b) / (10 * k))              # мягкий край ≈ 10 px, наружу не выходит
        r = np.clip(np.hypot((xs - cx) / a, (ys - cy - 5 * k) / b), 0, 1)
        core_c, mid, edge = (np.asarray(c, dtype=np.float32) for c in colors)
        t1, t2 = core.ease(r / 0.65)[..., None], core.ease((r - 0.45) / 0.55)[..., None]
        lay = ((core_c * (1 - t1) + mid * t1) * (1 - t2) + edge * t2) * mask[..., None] * 0.95
        out = frame.copy()
        part = out[y0:y1, x0:x1].astype(np.float32) / 255
        out[y0:y1, x0:x1] = np.clip((1 - (1 - part) * (1 - np.clip(lay * lv, 0, 1))) * 255 + 0.5, 0, 255).astype(np.uint8)
        yield out


def clock(src, n=None, center=(540, 1133), radius=(116, 104), hours=(9.0, 12.0), ease="in_out", tilt=0.0, ticks=12,
          minute=(28, 24, 22), hour=(78, 66, 56), tick=(128, 132, 96)):
    """Ход часов: на пустом диске часов с картинки рисуются стрелки и идут от одного времени к другому (ускоренное время).

    center, radius  середина диска и его полуоси (rx, ry) — диск на картинке обычно слегка сплюснут; tilt — его наклон, градусы;
    hours           (от, до) в часах: (9.0, 12.0) — три часа за клип (нужен n), или ключи [(кадр, час), …];
    ticks           сколько меток по кругу (0 — без меток, если они есть на картинке);
    minute, hour, tick — цвета минутной стрелки, часовой и меток.
    Когда минутная стрелка летит быстро, она смазывается в веер — без «мельницы». Циферблат библиотека не рисует:
    нужна картинка с пустым диском (как frames/03-clock.png у «Винограда»).
    """
    if not core.is_keys(hours):
        if n is None:
            raise ValueError("clock: для hours=(от, до) нужно число кадров n")
        hours = [(0, hours[0]), (n - 1, hours[1], ease)]
    size = 560                                                        # рисуем крупный круг, потом сжимаем в овал диска
    c, big = size / 2, size / 2 - 20

    def hand(d, turn, half, back, length, fill):
        """Стрелка-клин: поворот в оборотах от «двенадцати» по часовой."""
        a = 2 * math.pi * turn
        ux, uy = math.sin(a), -math.cos(a)
        px, py = -uy, ux
        pts = [(-half, -back), (half, -back), (half * 0.78, length * 0.76), (0, length), (-half * 0.78, length * 0.76)]
        d.polygon([(c + px * w + ux * l, c + py * w + uy * l) for w, l in pts], fill=fill)

    prev = None
    for i, frame in enumerate(core.as_frames(src, n)):
        k = core.scale_of(frame)
        now = float(core.track(hours, i))
        before = now if prev is None else prev
        prev = now
        face = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(face)
        for j in range(ticks):
            a = 2 * math.pi * j / ticks
            r0, r1 = big * 0.74, big * 0.88
            d.line((c + math.sin(a) * r0, c - math.cos(a) * r0, c + math.sin(a) * r1, c - math.cos(a) * r1),
                   fill=(*tick, 235), width=round(big * (0.05 if j % 3 == 0 else 0.03)))
        hand(d, now / 12, big * 0.066, big * 0.10, big * 0.46, (*hour, 255))
        steps = min(12, max(1, round(abs(now - before) * 360 / 5)))   # смаз: по одному положению на каждые 5° хода
        acc = np.zeros((size, size), dtype=np.float32)
        for j in range(steps):
            m = Image.new("L", (size, size), 0)
            hand(ImageDraw.Draw(m), before + (now - before) * (j + 1) / steps, big * 0.030, big * 0.17, big * 0.665, 255)
            acc += np.asarray(m, dtype=np.float32)
        lay = np.zeros((size, size, 4), dtype=np.uint8)
        lay[..., :3] = minute
        lay[..., 3] = np.clip(acc / steps * (1.0 if steps == 1 else 1.6), 0, 255).astype(np.uint8)
        face = Image.alpha_composite(face, Image.fromarray(lay, "RGBA"))
        d = ImageDraw.Draw(face)
        d.ellipse((c - big * 0.075, c - big * 0.075, c + big * 0.075, c + big * 0.075), fill=(*minute, 255))
        d.ellipse((c - big * 0.028, c - big * 0.028, c + big * 0.028, c + big * 0.028), fill=(150, 132, 104, 255))
        sx, sy = radius[0] * k / big, radius[1] * k / big
        face = face.resize((max(2, round(size * sx)), max(2, round(size * sy))), Image.LANCZOS)
        if tilt:
            face = face.rotate(-tilt, Image.BICUBIC, expand=True)
        yield core.place(frame, face, (center[0] * k, center[1] * k))
