"""Заморозка времени: кадр притемняется, важные места остаются светлыми, вокруг них — кольца, к ним — подписи с выноской.

Откуда взято: притемнение с «окном света» — наезд на пустое место 12 у ягод (03-grapes, plate-ask); кольца с ударом —
красные штемпели на нулях индекса (05-santa-code) и мигающий жёлтый контур у ягод; подпись с выноской — схема глаза
(02-reindeer). Приёмы вкладываются друг в друга: callout(rings(dim(картинка, n, …), …), …).
Координаты и размеры — в пикселях кадра 1080×1920.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import core
from .core import INK, WHITE, YELLOW

STAMP_RED = (200, 30, 36)                               # краска штемпеля Санты
POP = ((1.42, 0.55), (1.16, 0.85), (0.97, 0.9))         # первые кадры кольца: размер и плотность (удар штемпеля)


def dim(src, n=None, spots=(), amount=0.45, at=0, fade=6, until=None, blur=34, gray=0.0):
    """Притемнение кадра с «окнами света».

    spots   важные места — эллипсы (x, y, rx, ry): внутри них картинка остаётся как была;
    amount  насколько темнеет остальное (0.45 — почти вдвое); gray — насколько оно ещё и обесцвечивается (0…1);
    at      с какого кадра; fade — за сколько кадров; until — с какого кадра свет возвращается (None — не возвращается);
    blur    мягкость края окон.
    """
    keep = None
    for i, frame in enumerate(core.as_frames(src, n)):
        if keep is None:
            keep = core.soft_mask(frame, ellipses=spots, blur=blur)[..., None]
        e = float(core.ease_out((i - at + 1) / max(fade, 1))) if i >= at else 0.0
        if until is not None and i >= until:
            e *= 1 - float(core.ease((i - until + 1) / max(fade, 1)))
        if e <= 0:
            yield frame
            continue
        img = frame.astype(np.float32)
        if gray > 0:
            lum = img @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
            img += (lum[..., None] - img) * (gray * e * (1 - keep))
        img *= 1 - amount * e * (1 - keep)
        yield np.clip(img + 0.5, 0, 255).astype(np.uint8)


def _ring_mask(rx, ry, width, tilt, dashes, s=4):
    """Контур эллипса — маска 'L' (в настоящих пикселях, с полями) и её половинные размеры."""
    pad = width + 3
    half_w, half_h = rx + pad, ry + pad
    size = (max(2, round(half_w * 2 * s)), max(2, round(half_h * 2 * s)))
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    c = (size[0] / 2, size[1] / 2)
    box = [c[0] - (rx + width / 2) * s, c[1] - (ry + width / 2) * s, c[0] + (rx + width / 2) * s, c[1] + (ry + width / 2) * s]
    wd = max(1, round(width * s))
    if dashes:
        step = 360 / dashes
        for j in range(dashes):                                       # пунктир — как контур пустого места у ягод
            d.arc(box, j * step, j * step + step * 0.58, fill=255, width=wd)
    else:
        d.ellipse(box, outline=255, width=wd)
    if tilt:
        m = m.rotate(tilt, resample=Image.BICUBIC)
    return m.resize((max(1, size[0] // s), max(1, size[1] // s)), Image.LANCZOS)


def _grain(size, cell, seed):
    """Неровность краски: плавный шум 0…1 (штемпель ложится неравномерно)."""
    rng = np.random.default_rng(seed)
    w, h = size
    small = Image.fromarray((rng.random((max(h // cell, 2), max(w // cell, 2))) * 255).astype(np.uint8))
    return np.asarray(small.resize((w, h), Image.BICUBIC), dtype=np.float32) / 255


def rings(src, n=None, spots=(), at=0, color=YELLOW, width=7.0, glow=0.6, pulse=0.0, dashes=0, tilt=0.0, ink=False, seed=40):
    """Кольца вокруг важных мест; каждое появляется с коротким «ударом» (крупнее → чуть меньше → на месте).

    spots   эллипсы (x, y, rx, ry) — по середине линии кольца;
    at      кадр появления: один на все или список по кольцам (штемпели Санты шли через 4 кадра);
    color, width — цвет и толщина линии; dashes — число штрихов пунктира (0 — сплошное); tilt — поворот, градусы;
    glow    сила свечения вокруг линии (0 — без него); pulse — мигание: кольцо «дышит» с периодом 16 кадров (0…1);
    ink     True — кольцо ложится как краска штемпеля на бумагу (умножением, неровно, без свечения): фактура бумаги
            остаётся видна. Для красного штемпеля: color=freeze.STAMP_RED, ink=True.
    """
    ats = list(at) if isinstance(at, (list, tuple)) else [at] * len(spots)
    if len(ats) != len(spots):
        raise ValueError("at: нужен один кадр или по кадру на каждое кольцо")
    cache = {}

    def sprite(j, k, grow, shine):
        """Готовое кольцо j: для краски — маска плотности (float), иначе слой RGBA с тёмной каймой и свечением."""
        key = (j, round(grow, 3), round(shine, 2))
        if key not in cache:
            if len(cache) > 64:
                cache.clear()
            _, _, rx, ry = spots[j]
            turn = tilt + (float(np.random.default_rng(seed + j).uniform(-5, 5)) if ink else 0.0)      # штемпель ставят рукой — чуть криво
            m = _ring_mask(rx * k * grow, ry * k * grow, width * k, turn, dashes)
            if ink:
                m = m.filter(ImageFilter.GaussianBlur(0.35 * k))
                uneven = np.clip(0.62 + 0.55 * _grain(m.size, max(2, round(5 * k)), seed + 30 + j), 0, 1)
                cache[key] = np.asarray(m, dtype=np.float32) / 255 * uneven
            else:
                pad = round(21 * k) + 2                               # поля под свечение
                big = Image.new("L", (m.width + 2 * pad, m.height + 2 * pad), 0)
                big.paste(m, (pad, pad))
                edge = np.asarray(big.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.2 * k)), dtype=np.float32)
                lay = np.zeros((big.height, big.width, 4), dtype=np.uint8)    # тёмная кайма — кольцо читается и на светлом
                lay[..., :3] = INK
                lay[..., 3] = np.clip(edge * 0.75, 0, 255).astype(np.uint8)
                top = np.zeros_like(lay)
                top[..., :3] = color
                top[..., 3] = np.asarray(big)
                lay = np.array(Image.alpha_composite(Image.fromarray(lay, "RGBA"), Image.fromarray(top, "RGBA")))
                cache[key] = core.glow(lay, 7 * k, 1.6 * shine, color) if shine > 0 else lay
        return cache[key]

    for i, frame in enumerate(core.as_frames(src, n)):
        k = core.scale_of(frame)
        out = frame
        for j, (x, y, rx, ry) in enumerate(spots):
            age = i - ats[j]
            if age < 0:
                continue
            grow, strength = POP[age] if age < len(POP) else (1.0, 1.0)
            beat = 0.5 - 0.5 * math.cos(2 * math.pi * (age - 3) / 16) if pulse > 0 else 0.0
            grow *= 1 + 0.10 * pulse * beat
            sp = sprite(j, k, grow, 0.0 if ink else glow * (0.55 + 0.45 * beat if pulse > 0 else 1.0))
            if ink:
                h, w = sp.shape
                x0, y0 = round(x * k - w / 2), round(y * k - h / 2)
                ax0, ay0, ax1, ay1 = max(x0, 0), max(y0, 0), min(x0 + w, out.shape[1]), min(y0 + h, out.shape[0])
                if ax0 >= ax1 or ay0 >= ay1:
                    continue
                if out is frame:
                    out = frame.copy()
                a = (sp[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0] * (0.9 * strength))[..., None]
                paper = out[ay0:ay1, ax0:ax1].astype(np.float32)
                tint = np.asarray(color, dtype=np.float32) / 255
                out[ay0:ay1, ax0:ax1] = np.clip(paper * (1 - a) + paper * tint * a + 0.5, 0, 255).astype(np.uint8)
            else:
                out = core.place(out, sp, (x * k, y * k), opacity=strength)
        yield out


def callout(src, n=None, anchor=(540, 960), text="", text_at=(760, 700), at=0, color=WHITE, size=54, line=4.0, draw=7, shelf=40):
    """Подпись-ярлык с линией-выноской: на месте anchor вспыхивает точка, от неё к подписи тянется линия, подпись всплывает.

    anchor   на что указываем; text_at — ближний к точке край подписи (середина по высоте): подпись встаёт справа от
             него, если он правее anchor, иначе слева;
    text     строка или куски [(текст, цвет), …]; пустая строка — только точка и линия (общий для языков видеоряд,
             а сами слова — PNG через core.overlay_png() и "overlays" сборщика);
    at       кадр начала; draw — за сколько кадров дотягивается линия; shelf — длина горизонтальной «полочки» у подписи.
    Слова в кадре делают клип языковым: для RU и EN его нужно отрендерить дважды.
    """
    piece = None
    for i, frame in enumerate(core.as_frames(src, n)):
        age = i - at
        if age < 0:
            yield frame
            continue
        k = core.scale_of(frame)
        side = 1 if text_at[0] >= anchor[0] else -1
        a = (anchor[0] * k, anchor[1] * k)
        e = ((text_at[0] - side * 14) * k, text_at[1] * k)               # конец полочки у самой подписи
        b = (e[0] - side * shelf * k, e[1])                            # излом: от точки сюда, дальше горизонтально
        pts, total = [a, b, e], math.dist(a, b) + math.dist(b, e)
        reach = total * float(core.ease_out((age + 1) / max(draw, 1)))
        pad = round((line + 10) * k) + 2
        x0, y0 = int(min(p[0] for p in pts)) - pad, int(min(p[1] for p in pts)) - pad
        x1, y1 = int(max(p[0] for p in pts)) + pad + 1, int(max(p[1] for p in pts)) + pad + 1
        s = 2
        lay = Image.new("RGBA", ((x1 - x0) * s, (y1 - y0) * s), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)

        def loc(p):
            return ((p[0] - x0) * s, (p[1] - y0) * s)

        shown, left = [a], reach                                      # ломаная, обрезанная по длине reach
        for p, q in zip(pts, pts[1:]):
            seg = math.dist(p, q)
            if left <= 0 or seg == 0:
                break
            t = min(left / seg, 1.0)
            shown.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
            left -= seg
        for col, wd in ((INK, line + 4), (color, line)):              # сначала тёмная подложка, потом линия
            if len(shown) > 1:
                d.line([loc(p) for p in shown], fill=(*col, 255 if col is color else 200), width=round(wd * k * s), joint="curve")
                for p in (shown[0], shown[-1]):
                    r = wd * k * s / 2
                    d.ellipse([loc(p)[0] - r, loc(p)[1] - r, loc(p)[0] + r, loc(p)[1] + r], fill=(*col, 255 if col is color else 200))
        rd = 9 * k * s * float(core.overshoot((age + 1) / 4))           # точка: вспыхивает с подскоком
        d.ellipse([loc(a)[0] - rd - 3 * k * s, loc(a)[1] - rd - 3 * k * s, loc(a)[0] + rd + 3 * k * s, loc(a)[1] + rd + 3 * k * s], fill=(*INK, 230))
        d.ellipse([loc(a)[0] - rd, loc(a)[1] - rd, loc(a)[0] + rd, loc(a)[1] + rd], fill=(*color, 255))
        out = core.over(frame, lay.resize((x1 - x0, y1 - y0), Image.LANCZOS), (x0, y0))
        seen = float(core.ease((age - draw * 0.6 + 1) / 4))
        if text and seen > 0:
            if piece is None:
                piece = core.text(text, size * k, fill=color)
            inner = piece.shape[1] - 2 * (size * k * 0.3 + 1)           # ширина самих букв, без полей слоя
            cx = text_at[0] * k + side * (inner / 2 + 6 * k * (1 - seen))
            out = core.place(out, piece, (cx, text_at[1] * k), opacity=seen)
        yield out
