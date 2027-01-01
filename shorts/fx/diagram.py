"""Научная схема: карточка, которая всплывает поверх кадра, и движение вдоль линии — свет, воздух, тепло, вода, ток.

Откуда взято: карточка-схема орбиты со всплытием за 5 кадров и точкой со следом (01-orbit), тёмная плашка и лучи
со стрелками на схеме глаза (02-reindeer). Саму схему (планету, глаз в разрезе) рисует скрипт выпуска на слое от panel();
библиотека даёт плашку, всплытие и движение по пути. Координаты и размеры — в пикселях кадра 1080×1920.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import core
from .core import FPS, INK

PANEL = (9, 14, 26)                 # тёмная плашка схемы глаза
AIR, HEAT, LIGHT, WATER = (140, 205, 255), (255, 150, 90), (255, 243, 205), (90, 170, 255)


def panel(w, h, radius=44, fill=(*PANEL, 232), outline=(255, 255, 255, 56), border=2):
    """Пустая карточка: тёмная полупрозрачная плашка со скруглёнными углами → слой RGBA w×h. Дальше на ней рисует выпуск."""
    s = 3
    im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((s, s, w * s - s - 1, h * s - s - 1), radius=radius * s, fill=fill, outline=outline, width=border * s)
    return np.array(im.resize((w, h), Image.LANCZOS))


def card(src, n=None, layer=None, center=(430, 1290), at=0, rise=5, until=None, shadow=True):
    """Карточка всплывает поверх кадра: за rise кадров проявляется и дорастает с 90 % до полного размера, под ней — мягкая тень.

    layer   слой RGBA в размере «кадра 1080» (на пробном кадре меньшего размера уменьшится сам) или функция
            кадр → слой, если содержимое карточки движется (точка на орбите);
    center  где середина карточки; at — кадр появления; until — с какого кадра она так же уходит (None — остаётся).
    """
    ready = {}

    def fitted(lay, k):
        lay = np.asarray(lay)
        if k == 1.0:
            return lay
        im = Image.fromarray(lay, "RGBA")
        return np.array(im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS))

    for i, frame in enumerate(core.as_frames(src, n)):
        e = float(core.ease((i - at + 1) / max(rise, 1))) if i >= at else 0.0
        if until is not None and i >= until:
            e *= 1 - float(core.ease((i - until + 1) / max(rise, 1)))
        if e <= 0 or layer is None:
            yield frame
            continue
        k = core.scale_of(frame)
        if callable(layer):
            lay = fitted(layer(i), k)
        else:
            if "lay" not in ready:
                ready["lay"] = fitted(layer, k)
            lay = ready["lay"]
        out = frame
        if shadow:
            if ready.get("shadow_for") != lay.shape[:2]:              # тень — размытый силуэт карточки, считается один раз
                pad = round(48 * k)
                sil = Image.new("L", (lay.shape[1] + 2 * pad, lay.shape[0] + 2 * pad), 0)
                sil.paste(Image.fromarray(lay[..., 3]), (pad, pad))
                sh = np.zeros((sil.height, sil.width, 4), dtype=np.uint8)
                sh[..., 3] = (np.asarray(sil.filter(ImageFilter.GaussianBlur(16 * k)), dtype=np.float32) * 0.6).astype(np.uint8)
                ready["shadow"], ready["shadow_for"] = sh, lay.shape[:2]
            out = core.place(out, ready["shadow"], (center[0] * k, (center[1] + 12) * k), opacity=e)
        yield core.place(out, lay, (center[0] * k, center[1] * k), grow=0.9 + 0.1 * e, opacity=e)


def bezier(points, steps=48):
    """Кривая Безье по 3 точкам (квадратичная) или по 4 (кубическая) → ломаная из steps отрезков для flow()."""
    p = np.asarray(points, dtype=np.float64)
    t = np.linspace(0, 1, steps + 1)[:, None]
    if len(p) == 3:
        out = (1 - t) ** 2 * p[0] + 2 * (1 - t) * t * p[1] + t ** 2 * p[2]
    elif len(p) == 4:
        out = (1 - t) ** 3 * p[0] + 3 * (1 - t) ** 2 * t * p[1] + 3 * (1 - t) * t ** 2 * p[2] + t ** 3 * p[3]
    else:
        raise ValueError("bezier: нужно 3 или 4 точки")
    return [tuple(v) for v in out.tolist()]


def _walk(pts):
    """Путь, размеченный по длине: возвращает (длина, функция s → точка, функция (s0, s1) → кусок ломаной)."""
    p = np.asarray(pts, dtype=np.float64)
    acc = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    total = float(acc[-1])

    def at(s):
        s = min(max(s, 0.0), total)
        return float(np.interp(s, acc, p[:, 0])), float(np.interp(s, acc, p[:, 1]))

    def piece(s0, s1):
        s0, s1 = max(s0, 0.0), min(s1, total)
        inner = acc[(acc > s0) & (acc < s1)]
        return [at(s) for s in (s0, *inner.tolist(), s1)]

    return total, at, piece


def flow(src, n=None, path=((200, 1000), (880, 1000)), kind="dashes", color=AIR, width=8.0, speed=260.0, dash=(26.0, 20.0),
         glow=0.7, at=0, draw=8, until=None, arrow=True):
    """Движение вдоль линии: по ломаной или кривой (см. bezier) бегут штрихи, точки, луч со стрелкой или «комета».

    path    точки пути [(x, y), …] от начала к концу;
    kind    "dashes" — бегущие штрихи (воздух, вода); "dots" — бегущие точки (частицы, капли);
            "arrow"  — луч: линия вырастает от начала к концу, на острие стрелка, потом стоит (свет: туда и обратно);
            "comet"  — яркая точка со следом ходит по пути, сам путь виден бледной линией (станция на орбите, ток, тепло);
    color, width — цвет и толщина; speed — скорость бега, px/с; dash — (штрих, промежуток);
    glow    сила свечения (0 — без него); at — кадр появления; draw — за сколько кадров путь проявляется от начала к концу;
    until   с какого кадра всё гаснет (None — остаётся); arrow — стрелка на конце пути (для "dashes" и "dots").
    У краёв пути штрихи и точки гаснут плавно, а не выскакивают.
    """
    ready = None
    for i, frame in enumerate(core.as_frames(src, n)):
        age = i - at
        if age < 0:
            yield frame
            continue
        fade = 1.0 if until is None or i < until else 1 - float(core.ease((i - until + 1) / 5))
        if fade <= 0:
            yield frame
            continue
        k = core.scale_of(frame)
        if ready is None:
            pts = [(x * k, y * k) for x, y in path]
            total, where, piece = _walk(pts)
            pad = round((width * 2.2 + 26) * k) + 2                    # поля под стрелку и свечение
            x0, y0 = int(min(p[0] for p in pts)) - pad, int(min(p[1] for p in pts)) - pad
            x1, y1 = int(max(p[0] for p in pts)) + pad + 1, int(max(p[1] for p in pts)) + pad + 1
            ready = (total, where, piece, x0, y0, x1, y1)
        total, where, piece, x0, y0, x1, y1 = ready
        s = 2                                                          # рисуем вдвое крупнее — линии гладкие
        mask = Image.new("L", ((x1 - x0) * s, (y1 - y0) * s), 0)
        d = ImageDraw.Draw(mask)
        wd = width * k

        def loc(p):
            return ((p[0] - x0) * s, (p[1] - y0) * s)

        def stroke(s0, s1, a, w=wd):
            """Кусок пути от s0 до s1 толщиной w, плотность a (0…1), концы круглые."""
            if s1 <= s0 or a <= 0:
                return
            line = [loc(p) for p in piece(s0, s1)]
            v = round(255 * min(a, 1.0))
            d.line(line, fill=v, width=max(1, round(w * s)), joint="curve")
            for px, py in (line[0], line[-1]):
                d.ellipse([px - w * s / 2, py - w * s / 2, px + w * s / 2, py + w * s / 2], fill=v)

        def head(at_s, a, size=1.0):
            """Стрелка остриём в точке пути at_s, по направлению пути."""
            tip, back = where(at_s), where(at_s - max(wd * 1.5, 2.0))
            ux, uy = tip[0] - back[0], tip[1] - back[1]
            ln = math.hypot(ux, uy) or 1.0
            ux, uy = ux / ln, uy / ln
            hl, hw = wd * 3.4 * size, wd * 1.9 * size
            tip = (tip[0] + ux * hl * 0.45, tip[1] + uy * hl * 0.45)
            base = (tip[0] - ux * hl, tip[1] - uy * hl)
            d.polygon([loc(tip), loc((base[0] - uy * hw, base[1] + ux * hw)), loc((base[0] + uy * hw, base[1] - ux * hw))],
                      fill=round(255 * min(a, 1.0)))

        reach = total * float(core.ease_out((age + 1) / max(draw, 1)))      # докуда путь уже проявился
        run = speed * k * age / FPS
        edge = max(0.12 * total, 1.0)                                  # на этой длине у краёв штрихи гаснут
        if kind in ("dashes", "dots"):
            on, gap = dash[0] * k, dash[1] * k
            if kind == "dots":
                on, gap = 0.01, (dash[0] + dash[1]) * k
            step = on + gap
            j0 = run % step - step
            while j0 < reach:
                mid = j0 + on / 2
                a = min(1.0, mid / edge, (total - mid) / edge)
                if kind == "dots":
                    stroke(mid - 0.01, mid + 0.01, a, wd * 1.5)
                else:
                    stroke(j0, min(j0 + on, reach), a)
                j0 += step
            if arrow and reach >= total - 1:
                head(total, 1.0)
        elif kind == "arrow":
            stroke(0.0, reach, 1.0)
            head(reach, 1.0)
        elif kind == "comet":
            stroke(0.0, reach, 0.22, wd * 0.55)                        # бледная дорожка
            pos = run % total
            tail = min(6 * (dash[0] + dash[1]) * k, total * 0.6)
            steps = 24
            for j in range(steps, 0, -1):                              # след: гаснет к хвосту (как за точкой станции)
                s1 = pos - tail * (j - 1) / steps
                s0 = pos - tail * j / steps
                if s1 <= 0 or s0 >= reach:
                    continue
                stroke(s0, min(s1 + 1.0, reach), (1 - j / steps) ** 1.2 * 0.9)
            if pos <= reach:
                stroke(pos - 0.01, pos + 0.01, 1.0, wd * 2.1)
        else:
            raise ValueError(f"не знаю вид «{kind}»; есть: dashes, dots, arrow, comet")
        a = np.asarray(mask.resize((x1 - x0, y1 - y0), Image.LANCZOS))
        lay = np.zeros(a.shape + (4,), dtype=np.uint8)
        lay[..., :3] = color
        lay[..., 3] = a
        if glow > 0:
            lay = core.glow(lay, wd * 1.1, 1.5 * glow, color)
        if kind == "comet" and pos <= reach:                           # сердцевина точки — светлая с тёмной каймой
            hx, hy = where(pos)
            dot = Image.new("RGBA", (round(wd * 6) + 4, round(wd * 6) + 4), (0, 0, 0, 0))
            dd = ImageDraw.Draw(dot)
            c, r = dot.width / 2, wd * 1.05
            dd.ellipse([c - r - 2.5 * k, c - r - 2.5 * k, c + r + 2.5 * k, c + r + 2.5 * k], fill=(*INK, 255))
            dd.ellipse([c - r, c - r, c + r, c + r], fill=(255, 255, 255, 255))
            lay = _stack(lay, dot, (hx - x0, hy - y0))
        yield core.over(frame, lay, (x0, y0), opacity=fade)


def _stack(lay, top, center):
    """Кладёт маленький слой RGBA поверх слоя RGBA (оба с прозрачностью), центром в точку center."""
    out = Image.fromarray(lay, "RGBA")
    out.alpha_composite(top, (max(0, round(center[0] - top.width / 2)), max(0, round(center[1] - top.height / 2))))
    return np.array(out)
