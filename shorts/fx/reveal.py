"""Рентген и разрез: сквозь внешнюю картинку видна «внутренняя» — в круглом окне или за бегущей полосой.

Обе картинки должны быть одного кадра и совпадать пиксель в пиксель (как 01-eye-summer и 02-eye-winter у оленя):
внутренности библиотека не рисует, она только открывает вторую картинку. Край окна подсвечен линией со свечением.
Общий механизм — core.divide(), тот же, что у разделённого экрана.
"""
import math

import numpy as np

from .core import as_frames, divide, line_field, scale_of, track

XRAY = (150, 225, 255)          # холодный голубой — цвет «просвечивания»


def xray_window(outer, inner, n=None, center=(540, 960), radius=220, rim=7.0, color=XRAY, glow=14.0):
    """Круглое окно-рентген: внутри круга — внутренняя картинка, снаружи — внешняя.

    center, radius — число/точка или ключи: окно может появляться (radius от 0, плавность "overshoot"), ездить и расти;
    rim — толщина светящегося ободка, glow — радиус его свечения.
    """
    grid = None
    for i, (fo, fi) in enumerate(zip(as_frames(outer, n), as_frames(inner, n))):
        if grid is None:
            if fo.shape != fi.shape:
                raise ValueError(f"картинки разного размера: {fo.shape} и {fi.shape}")
            k = scale_of(fo)
            h, w = fo.shape[:2]
            grid = (np.arange(w, dtype=np.float32)[None, :], np.arange(h, dtype=np.float32)[:, None])
        r = track(radius, i) * k
        if r <= 0.5:
            yield fo
            continue
        cx, cy = track(center, i)
        d = r - np.hypot(grid[0] - cx * k, grid[1] - cy * k)
        yield divide(fo, fi, d, rim * k, color, glow=glow * k)


def xray_wipe(outer, inner, n=None, pos=None, band=None, axis="x", tilt=0.0, flip=False, line=5.0, color=XRAY, glow=16.0):
    """Бегущая граница: по одну её сторону внешняя картинка, по другую — внутренняя.

    pos    где граница (пиксели кадра 1080×1920): число или ключи; по умолчанию проходит весь кадр за n кадров —
           начинает и заканчивает целиком за кадром, так что первый кадр равен внешней картинке, а последний —
           внутренней (у полосы-сканера — снова внешней);
    band   None — всё, что граница прошла, остаётся открытым (разрез); число — открыта только полоса такой ширины
           вокруг границы (сканер: внутреннее видно, пока полоса над ним);
    axis   "x" — граница вертикальная и едет по горизонтали, "y" — горизонтальная; tilt — наклон в градусах;
    flip   открывать с другой стороны от границы (для движения справа налево или снизу вверх).
    """
    dist = None
    for i, (fo, fi) in enumerate(zip(as_frames(outer, n), as_frames(inner, n))):
        if dist is None:
            if fo.shape != fi.shape:
                raise ValueError(f"картинки разного размера: {fo.shape} и {fi.shape}")
            k = scale_of(fo)
            dist = line_field(fo, axis, tilt)
            if pos is None:
                if n is None:
                    raise ValueError("без pos нужно число кадров n — граница проходит кадр за весь клип")
                far, across = (fo.shape[1] / k, fo.shape[0] / k) if axis == "x" else (fo.shape[0] / k, fo.shape[1] / k)
                co, si = math.cos(math.radians(tilt)), abs(math.sin(math.radians(tilt)))
                reach = (band or 0) / 2 + max(line / 2 + 1, 4 * glow) + 2 / k        # докуда достаёт полоса со свечением
                pad = (reach + across / 2 * si) / co          # с таким запасом она целиком за кадром и в начале, и в конце
                pos = [(0, -pad), (n - 1, far + pad, "in_out")]
                if flip:
                    pos = [(0, far + pad), (n - 1, -pad, "in_out")]
        d = dist(track(pos, i) * k)
        if band is not None:
            d = band * k / 2 - np.abs(d)
        elif not flip:
            d = -d
        yield divide(fo, fi, d, line * k, color, glow=glow * k)
