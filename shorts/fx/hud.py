"""Игровые элементы поверх кадра: счётчик с подскоком, шкала-индикатор, таймер-кольцо.

Откуда взято: значок «☀ ×16» (01-orbit) и номера 1–12, появляющиеся с подскоком (03-grapes). В элементах только цифры
и знаки — видеоряд остаётся общим для RU и EN. Координаты и размеры — в пикселях кадра 1080×1920.
Не ставь их в полосу подписей (сверху ≈ 215–520 px), в нижнюю треть кадра и к правому краю (кнопки YouTube) —
shorts/RULES.md, раздел 6. Значения по умолчанию стоят в свободной зоне слева.
"""
import math

from PIL import Image, ImageDraw

from . import core
from .core import INK, WHITE, YELLOW

BOUNCE = (1.55, 1.22, 1.06)         # размер цифры в первые кадры после смены — как у номеров на ягодах
COLD, HOT = (90, 170, 255), (255, 96, 60)


def count_up(first, last, frame_from, frame_to, fmt="{}"):
    """Значения для counter(): числа от first до last равномерно между кадрами: count_up(1, 16, 0, 45, "×{}")."""
    steps = abs(last - first)
    sign = 1 if last >= first else -1
    return [(round(frame_from + (frame_to - frame_from) * j / max(steps, 1)), fmt.format(first + sign * j)) for j in range(steps + 1)]


def counter(src, n=None, values=(), center=(540, 700), size=150, color=YELLOW, stroke=None, bounce=BOUNCE, prefix="", suffix=""):
    """Счётчик: крупное число с обводкой; при каждой смене значения подскакивает (увеличивается и садится на место).

    values  [(кадр, "текст"), …] — с какого кадра что показывать (до первого кадра счётчика нет); см. count_up();
    center  середина надписи; size — кегль; color — цвет числа; prefix, suffix — белые знаки до и после («×», «°»).
    """
    values = sorted(values)
    pieces = {}
    for i, frame in enumerate(core.as_frames(src, n)):
        now = [v for v in values if v[0] <= i]
        if not now:
            yield frame
            continue
        k = core.scale_of(frame)
        since, label = now[-1]
        if label not in pieces:
            parts = [(t, c) for t, c in ((prefix, WHITE), (str(label), color), (suffix, WHITE)) if t]
            pieces[label] = core.text(parts, size * k, stroke=None if stroke is None else stroke * k)
        age = i - since
        yield core.place(frame, pieces[label], (center[0] * k, center[1] * k), grow=bounce[age] if age < len(bounce) else 1.0)


def gauge(src, n=None, box=(70, 780, 130, 1240), level=0.5, colors=(COLD, HOT), back=(9, 14, 26, 215), ticks=0, at=0, rise=5):
    """Шкала-индикатор (градусник, заряд, уровень): тёмная капсула и столбик, который плавно растёт и меняет цвет.

    box     (x0, y0, x1, y1): высокая — столбик растёт снизу вверх, широкая — слева направо;
    level   заполнение 0…1: число или ключи [(кадр, уровень), …];
    colors  цвет пустой и полной шкалы (между ними — плавный переход); ticks — сколько делений нанести;
    at      кадр появления, rise — за сколько кадров шкала проявляется.
    """
    s = 3
    for i, frame in enumerate(core.as_frames(src, n)):
        e = float(core.ease((i - at + 1) / max(rise, 1))) if i >= at else 0.0
        if e <= 0:
            yield frame
            continue
        k = core.scale_of(frame)
        w, h = max(2, round((box[2] - box[0]) * k)), max(2, round((box[3] - box[1]) * k))
        tall = h >= w
        lv = min(max(float(core.track(level, i)), 0.0), 1.0)
        col = tuple(round(a + (b - a) * lv) for a, b in zip(*colors))
        im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        rad = min(w, h) * s / 2
        d.rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius=rad, fill=back, outline=(255, 255, 255, 90), width=max(1, round(2 * k * s)))
        m = max(2, round(min(w, h) * 0.16)) * s                       # зазор между капсулой и столбиком
        bar = Image.new("RGBA", im.size, (0, 0, 0, 0))
        bd = ImageDraw.Draw(bar)
        if tall:
            top = h * s - m - (h * s - 2 * m) * lv
            bd.rectangle((m, top, w * s - m, h * s - m), fill=(*col, 255))
            bd.rectangle((m, top, w * s - m, min(top + 3 * k * s, h * s - m)), fill=(255, 255, 255, 235))      # светлая кромка уровня
        else:
            right = m + (w * s - 2 * m) * lv
            bd.rectangle((m, m, right, h * s - m), fill=(*col, 255))
            bd.rectangle((max(right - 3 * k * s, m), m, right, h * s - m), fill=(255, 255, 255, 235))
        shape = Image.new("L", im.size, 0)                            # столбик обрезается по скруглению капсулы
        ImageDraw.Draw(shape).rounded_rectangle((m, m, w * s - m - 1, h * s - m - 1), radius=max(rad - m, 1), fill=255)
        im.paste(bar, (0, 0), Image.composite(bar.getchannel("A"), Image.new("L", im.size, 0), shape))
        d = ImageDraw.Draw(im)
        for j in range(1, ticks + 1):
            q = j / (ticks + 1)
            if tall:
                y = h * s - m - (h * s - 2 * m) * q
                d.line((w * s * 0.55, y, w * s - m, y), fill=(255, 255, 255, 150), width=max(1, round(2 * k * s)))
            else:
                x = m + (w * s - 2 * m) * q
                d.line((x, m, x, h * s * 0.45), fill=(255, 255, 255, 150), width=max(1, round(2 * k * s)))
        yield core.over(frame, im.resize((w, h), Image.LANCZOS), (box[0] * k, box[1] * k), opacity=e)


def timer_ring(src, n=None, center=(160, 660), radius=84, width=16, start=0, end=None, color=YELLOW, back=(9, 14, 26, 205),
               seconds=None, drain=True):
    """Таймер-кольцо: дуга убывает (drain=True) или заполняется по часовой стрелке от «двенадцати».

    start, end  кадры начала и конца отсчёта (end по умолчанию — последний кадр клипа, тогда нужен n);
    seconds     число — в середине идёт обратный отсчёт с этого числа (цифра подскакивает при смене); None — без цифры.
    """
    if end is None:
        if n is None:
            raise ValueError("timer_ring: задай end или число кадров n")
        end = n - 1
    s = 3
    digits = {}
    last = (None, 0)
    for i, frame in enumerate(core.as_frames(src, n)):
        if i < start:
            yield frame
            continue
        k = core.scale_of(frame)
        q = min(max((i - start) / max(end - start, 1), 0.0), 1.0)
        e = float(core.ease((i - start + 1) / 4))
        r, wd = radius * k, width * k
        side = round((r + wd) * 2 + 8)
        im = Image.new("RGBA", (side * s, side * s), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        c = side * s / 2
        d.ellipse((c - (r + wd * 0.9) * s, c - (r + wd * 0.9) * s, c + (r + wd * 0.9) * s, c + (r + wd * 0.9) * s), fill=back)
        ring = (c - (r + wd / 2) * s, c - (r + wd / 2) * s, c + (r + wd / 2) * s, c + (r + wd / 2) * s)
        d.arc(ring, 0, 360, fill=(255, 255, 255, 56), width=round(wd * s))
        sweep = 360 * ((1 - q) if drain else q)
        if sweep > 0.5:
            d.arc(ring, -90, -90 + sweep, fill=(*color, 255), width=round(wd * s))
            for ang in (-90, -90 + sweep):                            # скруглённые концы дуги
                x, y = c + r * s * math.cos(math.radians(ang)), c + r * s * math.sin(math.radians(ang))
                d.ellipse((x - wd * s / 2, y - wd * s / 2, x + wd * s / 2, y + wd * s / 2), fill=(*color, 255))
        out = core.place(frame, im.resize((side, side), Image.LANCZOS), (center[0] * k, center[1] * k), opacity=e)
        if seconds is not None:
            left = max(0, math.ceil(seconds * (1 - q) - 1e-6))
            if left != last[0]:
                last = (left, i)
            if left not in digits:
                digits[left] = core.text(str(left), r * 0.95, fill=WHITE, stroke_fill=INK)
            age = i - last[1]
            out = core.place(out, digits[left], (center[0] * k, center[1] * k), grow=(1.3, 1.12, 1.04)[age] if age < 3 and i > start else 1.0,
                             opacity=e)
        yield out
