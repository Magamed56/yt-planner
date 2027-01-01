"""Ключевые кадры: плавная подмена одной картинки другой, выровненной с ней, — моргание, смена выражения, взгляд.

Откуда взято: «герой закрывает глаза» за 4 кадра (02-reindeer, close-eyes.mp4) и взгляд на пакетик (01-orbit), где
менялось только лицо — остальной кадр оставался от первой картинки. Картинки должны совпадать пиксель в пиксель
везде, кроме того, что меняется; если нейросеть перерисовала ещё и фон — ограничь подмену маской (mask или diff_mask).
"""
import numpy as np
from PIL import Image, ImageFilter

from . import core


def diff_mask(a, b, threshold=12, grow=9, blur=6):
    """Где две выровненные картинки отличаются → мягкая маска 0…1 (мелкий шум отбрасывается, дырки закрываются).
    grow и blur — в пикселях кадра 1080×1920. Доля единиц в маске заодно показывает, насколько картинки совпадают."""
    k = core.scale_of(a)
    d = np.abs(a.astype(np.int16) - b.astype(np.int16)).max(axis=2)
    m = Image.fromarray(((d > threshold) * 255).astype(np.uint8))
    g = max(3, int(grow * k) // 2 * 2 + 1)
    m = m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(g)).filter(ImageFilter.MaxFilter(g)).filter(ImageFilter.MinFilter(g))
    return np.asarray(m.filter(ImageFilter.GaussianBlur(blur * k)), dtype=np.float32) / 255


def swap(images, n, keys, fade=4, mask=None):
    """Подмена картинок по ключам.

    images  список выровненных картинок одного размера; keys — [(кадр, номер картинки), …]: с этого кадра начинается
            переход к картинке с таким номером (до первого ключа стоит images[0]);
    fade    за сколько кадров идёт переход (4 — как у закрывающихся глаз; 1–2 — резкое моргание);
    mask    маска 0…1 по размеру кадра: менять только здесь (лицо), остальное всегда берётся из images[0].
    """
    keys = sorted(keys)
    base = images[0]
    if any(im.shape != base.shape for im in images):
        raise ValueError("swap: картинки должны быть одного размера")
    m = None if mask is None else mask[..., None].astype(np.float32)
    ready = {}

    def whole(j):
        """Картинка j целиком, уже с учётом маски."""
        if j not in ready:
            if m is None or j == 0:
                ready[j] = images[j]
            else:
                ready[j] = np.clip(base + (images[j].astype(np.float32) - base) * m + 0.5, 0, 255).astype(np.uint8)
        return ready[j]

    for i in range(n):
        past = [kf for kf in keys if kf[0] <= i]
        if not past:
            yield base
            continue
        since, cur = past[-1]
        prev = past[-2][1] if len(past) > 1 else 0
        t = (i - since + 1) / (fade + 1)
        if t >= 1 or prev == cur:
            yield whole(cur)
        else:
            a, b = whole(prev).astype(np.float32), whole(cur).astype(np.float32)
            yield np.clip(a + (b - a) * float(core.ease(t)) + 0.5, 0, 255).astype(np.uint8)


def blink(opened, closed, n, at=(10,), close=2, hold=2, reopen=3, mask=None):
    """Моргание: глаза закрываются за close кадров, hold кадров закрыты, открываются за reopen.
    opened, closed — две выровненные картинки; at — кадры, на которых начинаются моргания."""
    state = np.zeros(n, dtype=np.float32)                            # 0 — открыты, 1 — закрыты
    for f in at:
        for i in range(n):
            if f <= i < f + close:
                state[i] = max(state[i], (i - f + 1) / close)
            elif f + close <= i < f + close + hold:
                state[i] = 1.0
            elif f + close + hold <= i < f + close + hold + reopen:
                state[i] = max(state[i], 1 - (i - f - close - hold + 1) / (reopen + 1))
    a = opened.astype(np.float32)
    diff = closed.astype(np.float32) - a
    if mask is not None:
        diff = diff * mask[..., None]
    shut = None
    for i in range(n):
        s = float(state[i])
        if s <= 0:
            yield opened
        elif s >= 1:
            if shut is None:
                shut = np.clip(a + diff + 0.5, 0, 255).astype(np.uint8)
            yield shut
        else:
            yield np.clip(a + diff * float(core.ease(s)) + 0.5, 0, 255).astype(np.uint8)
