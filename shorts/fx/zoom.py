"""Микромир и макромир: наезд в точку с переходом на вторую картинку — и обратный отъезд.

Вторая картинка не наплывает поверх, а «живёт» внутри первой в выбранной точке: камера летит в эту точку, и вторая
картинка вырастает из неё, пока не займёт весь кадр. Масштабы обеих картинок связаны (общая камера), поэтому движение
непрерывное. Отъезд (out=True) — то же самое в обратную сторону: от клетки к человеку, от человека к городу.

Сами картинки библиотека не рисует: нужны две готовые (например, 02-inhale и 03-macro из выпуска про нос).
"""
import math

import numpy as np
from PIL import Image

from . import core


def zoom_through(outer, inner, n, point, depth=6.0, ease="smooth", out=False, inner_point=None, feather=0.22, round_window=True):
    """Пролёт из внешней картинки во внутреннюю через точку point (пиксели кадра 1080×1920 на внешней картинке).

    outer, inner  две картинки одного размера (массивы);
    n             число кадров; depth — во сколько раз увеличится внешняя картинка к концу пролёта (4…10);
    ease          плавность хода ("smooth" — мягкий старт и мягкая остановка, "in_out", "linear");
    out           True — отъезд: начинаем с внутренней картинки во весь кадр и выезжаем наружу, к внешней;
    inner_point   какая точка внутренней картинки «приклеена» к point (по умолчанию её середина);
    feather       насколько размыт край внутренней картинки (доля её размера);
    round_window  True — пока внутренняя картинка мала, она видна в круглом окне, которое по мере роста расправляется
                  в полный кадр; False — всё время прямоугольник со скруглёнными углами.
    Первый кадр в точности равен внешней картинке, последний — внутренней (при out=True наоборот).
    Что видно по краям: пока внутренняя картинка меньше кадра, вокруг неё — сильно увеличенная (и потому мягкая) внешняя;
    на подлёте (внутренняя уже больше трёх четвертей кадра) этот фон наплывом сменяется самой внутренней картинкой
    в полный кадр — у краёв не остаётся каймы. Ничего не дорисовывается и не размывается искусственно.
    """
    if outer.shape != inner.shape:
        raise ValueError(f"картинки разного размера: {outer.shape} и {inner.shape}")
    h, w = outer.shape[:2]
    k = core.scale_of(outer)
    depth = max(float(depth), 1.5)
    px, py = point[0] * k, point[1] * k
    qx, qy = (w / 2, h / 2) if inner_point is None else (inner_point[0] * k, inner_point[1] * k)
    qx = min(max(qx, w - depth * (w - px)), depth * px)        # иначе на пределе наезда внешняя картинка не закроет кадр
    qy = min(max(qy, h - depth * (h - py)), depth * py)
    outer_pil = Image.fromarray(outer)
    full = inner.astype(np.float32)
    mips = [Image.fromarray(inner)]                            # внутренняя картинка в размерах 1, 1/2, 1/4, 1/8 — для мелкого вида
    while len(mips) < 4:
        mips.append(mips[0].resize((max(1, w >> len(mips)), max(1, h >> len(mips))), Image.LANCZOS))
    xs, ys = np.arange(w, dtype=np.float32)[None, :] + 0.5, np.arange(h, dtype=np.float32)[:, None] + 0.5     # центры пикселей
    fn = core.easing(ease)
    for i in range(n):
        u = float(fn(i / max(n - 1, 1)))
        if out:
            u = 1 - u
        sa = depth ** u                                        # масштаб внешней картинки
        sb = sa / depth                                        # масштаб внутренней: в конце ровно 1
        spx = px + (qx - px) * (sa - 1) / (depth - 1)          # где на экране сейчас общая точка
        spy = py + (qy - py) * (sa - 1) / (depth - 1)
        frame = core.shot(outer_pil, (px + (w / 2 - spx) / sa) / k, (py + (h / 2 - spy) / sa) / k, sa)
        seen = float(core.ease((u - 0.12) / 0.40))             # пока внутренняя картинка совсем мала, её не видно
        if seen <= 0:
            yield frame
            continue
        if sb >= 1:
            yield inner
            continue
        frame = frame.astype(np.float32)
        near = float(core.ease((sb - 0.75) / 0.20))            # подлёт: фон по краям наплывом становится внутренней картинкой
        if near > 0:
            frame += (full - frame) * near
        x0, y0 = spx - sb * qx, spy - sb * qy                  # прямоугольник внутренней картинки на экране
        x1, y1 = x0 + sb * w, y0 + sb * h
        m = min(max(round(math.log2(1 / sb)), 0), len(mips) - 1)
        f = 1 / (1 << m)
        small = mips[m].transform((w, h), Image.AFFINE, (f / sb, 0, -x0 * f / sb, 0, f / sb, -y0 * f / sb), Image.BICUBIC)
        # мягкий край: размыт внутрь картинки, за её границу не выходит. Круглое окно расправляется в прямоугольник
        rest = 1 - float(core.ease((sb - 0.45) / 0.45))
        soft = max(feather * min(sb * w, sb * h) / 2, 1.5)
        rad = 2 * soft
        ox, oy = xs - (x0 + x1) / 2, ys - (y0 + y1) / 2
        dx, dy = np.abs(ox) - (sb * w / 2 - rad), np.abs(oy) - (sb * h / 2 - rad)
        sdf = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - rad
        if round_window and rest > 0:
            sdf = sdf * (1 - rest) + (np.hypot(ox, oy) - min(sb * w, sb * h) / 2) * rest
        alpha = (core.ease(-sdf / soft) * seen)[..., None]
        frame += (np.asarray(small, dtype=np.float32) - frame) * alpha
        yield np.clip(frame + 0.5, 0, 255).astype(np.uint8)
