"""Параллакс: фон и передний слой двигаются с разной скоростью — в плоской картинке появляется глубина.

Передний слой — PNG с прозрачностью того же размера, что фон (герой, ветка, рама окна), совмещённый с фоном.
Сама библиотека предметы не вырезает и фон за ними не дорисовывает. Поэтому два режима:
  • anchor не задан — «честный» параллакс: передний слой сдвигается и растёт сильнее фона. Нужен фон, на котором этого
    предмета НЕТ (иначе из-под слоя выглянет его двойник);
  • anchor=(x, y) — слой «приклеен» к фону в этой точке и только растёт быстрее него. Годится и тогда, когда предмет
    остался на фоне: при наезде слой закрывает собственную копию. Слой можно вырезать из той же картинки — cutout().
Без переднего слоя это обычная камера (core.camera). Координаты — в пикселях кадра 1080×1920.
"""
import numpy as np
from PIL import Image

from . import core


def cutout(img, mask):
    """Передний слой из самой картинки: кадр + мягкая маска 0…1 (core.soft_mask по фигуре героя) → слой RGBA."""
    out = np.empty(img.shape[:2] + (4,), dtype=np.uint8)
    out[..., :3] = img
    out[..., 3] = np.clip(mask * 255 + 0.5, 0, 255).astype(np.uint8)
    return out


def parallax(bg, n=None, fg=None, keys=None, start=(540, 960, 1.0), end=(540, 960, 1.12), depth=1.5, anchor=None, ease="smooth"):
    """Камера по фону + передний слой, который двигается в depth раз сильнее.

    bg      фон: картинка или поток кадров; fg — слой RGBA (массив) по размеру фона или None;
    start, end  ход камеры (cx, cy, zoom) за n кадров; вместо них можно дать keys, как у core.camera();
    depth   во сколько раз передний слой «ближе»: 1.0 — движется вместе с фоном, 1.3…1.8 — заметная глубина;
    anchor  None — честный параллакс (сдвиг и рост, нужен чистый фон); точка (x, y) — только опережающий рост вокруг
            этой точки (центр героя), фон может быть с героем.
    """
    if keys is None:
        if n is None:
            raise ValueError("parallax: нужно число кадров n или keys")
        keys = [(0, *start), (n - 1, *end, ease)]
    layer = None
    for i, frame in enumerate(core.as_frames(bg, n)):
        h, w = frame.shape[:2]
        k = core.scale_of(frame)
        cx, cy, z = core.camera_at(keys, i, (core.W, core.W * h / w))
        out = core.shot(frame, cx, cy, z)
        if fg is None:
            yield out
            continue
        if layer is None:
            layer = Image.fromarray(np.asarray(fg), "RGBA")
            if layer.size != (w, h):
                layer = layer.resize((w, h), Image.LANCZOS)
            layer = layer.convert("RGBa")                              # цвет заранее умножен на прозрачность: края без каймы
        zf = z ** depth
        cxp, cyp = cx * k, cy * k                                      # всё дальше — в настоящих пикселях
        if anchor is None:                                             # слой ближе к камере: и сдвиг, и масштаб сильнее
            tx = w / 2 - zf * (w / 2 + depth * (cxp - w / 2))
            ty = h / 2 - zf * (h / 2 + depth * (cyp - h / 2))
        else:                                                          # слой держится за точку фона и растёт вокруг неё
            ax, ay = anchor[0] * k, anchor[1] * k
            tx = w / 2 + z * (ax - cxp) - zf * ax
            ty = h / 2 + z * (ay - cyp) - zf * ay
        moved = layer.transform((w, h), Image.EXTENT, (-tx / zf, -ty / zf, (w - tx) / zf, (h - ty) / zf), Image.BICUBIC).convert("RGBA")
        canvas = Image.fromarray(out)
        canvas.paste(moved, (0, 0), moved)
        yield np.asarray(canvas)
