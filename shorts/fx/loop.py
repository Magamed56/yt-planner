"""Бесшовная петля: конец клипа переходит в его начало.

Три способа, от точного к приблизительному:
  1. Точная петля у самих частиц: particles.steam(…, loop=True) и particles.dust(…, loop=True) через n кадров
     повторяются кадр в кадр — шва нет вовсе.
  2. crossfade() — хвост клипа наплывом переходит в его начало. Хорошо для «фактур» на неподвижной картинке: снег,
     дождь, пар, мерцание. Для движения камеры или героя не годится: в наплыве будет двоиться.
  3. pingpong() — клип вперёд и назад. Шва нет при любом содержании, но движение разворачивается (снег полетит вверх),
     поэтому годится только для того, что естественно качается туда-сюда: наезд-отъезд, покачивание, дыхание света.
И отдельно to_start() — финал ролика наплывом возвращается к его первому кадру, чтобы Shorts замыкался в кольцо.
"""
from collections import deque

import numpy as np

from . import core


def _mix(a, b, t):
    return np.clip(a.astype(np.float32) * (1 - t) + b.astype(np.float32) * t + 0.5, 0, 255).astype(np.uint8)


def crossfade(frames, blend=12):
    """Петля наплывом: из N кадров получается N − blend; последние blend кадров — наплыв с хвоста на начало клипа.

    Первый кадр результата — кадр blend исходного клипа (петля просто начинается с другого места), а после
    последнего кадра результата естественно идёт первый. В памяти держится только 2·blend кадров.
    """
    head, tail = [], deque()
    for frame in frames:
        if len(head) < blend:
            head.append(frame)
            continue
        tail.append(frame)
        if len(tail) > blend:
            yield tail.popleft()
    if len(head) < blend or len(tail) < blend:
        raise ValueError(f"crossfade: клип короче двух наплывов ({len(head) + len(tail)} кадров при blend={blend})")
    for j in range(blend):
        yield _mix(tail[j], head[j], float(core.ease((j + 1) / (blend + 1))))


def pingpong(frames):
    """Клип вперёд, потом назад (без повтора крайних кадров): 2N − 2 кадров, которые замыкаются в кольцо. Держит весь клип в памяти."""
    kept = list(frames)
    yield from kept
    yield from kept[-2:0:-1]


def to_start(frames, first, blend=10):
    """Возврат к началу: последние blend кадров потока наплывом переходят в картинку first (первый кадр ролика).
    Длина клипа не меняется; после него ролик можно начинать заново — шва не будет."""
    tail = deque()
    for frame in frames:
        tail.append(frame)
        if len(tail) > blend:
            yield tail.popleft()
    for j, frame in enumerate(tail):
        yield _mix(frame, first, float(core.ease((j + 1) / len(tail))))


def seam(frames):
    """Насколько заметен шов петли: (скачок с последнего кадра на первый, обычный шаг между соседними кадрами) —
    средняя разница яркости на пиксель. У хорошей петли первое число не больше второго."""
    kept = list(frames)
    if len(kept) < 3:
        raise ValueError("seam: нужно хотя бы три кадра")

    def step(a, b):
        return float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean())

    steps = sorted(step(a, b) for a, b in zip(kept, kept[1:]))
    return step(kept[-1], kept[0]), steps[len(steps) // 2]
