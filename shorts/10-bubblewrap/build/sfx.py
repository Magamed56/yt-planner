#!/usr/bin/env python3
"""Звуки выпуска про пузырчатую плёнку: синтез numpy, чужих записей нет (кроме шагов CC0). Запуск: draw.py sounds.

Хлопок плёнки — короткий щелчок плёнки (шум 0,8–7 кГц, ~4 мс) и воздух, который вылетел (тон падает за ~15 мс); пузырьки разного
размера звучат на разной высоте. Шорох — шум с мелким треском. Гул станка — низкие тоны с ударами валиков.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fx.sound import SR, save_wav, thud, whoosh  # noqa: E402


def band(y, lo, hi):
    """Полоса частот через БПФ с мягкими краями."""
    f = np.fft.rfftfreq(len(y), 1 / SR)
    g = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(np.fft.rfft(y) * g, len(y))


def t_(dur):
    return np.arange(int(SR * dur)) / SR


def norm(y):
    return y / max(float(np.abs(y).max()), 1e-9)


def snap(size=1.0, seed=1, dur=0.13):
    """Один хлопок: size больше — ниже и глуше."""
    rng = np.random.default_rng(seed)
    t = t_(dur)
    crack = norm(band(rng.standard_normal(len(t)) * np.exp(-t / 0.0032), 900 / size, 7500 / size))
    f = (330 + 900 * np.exp(-t / 0.007)) / size
    air = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (0.017 * size)) * (1 - np.exp(-t / 0.0008))
    flap = norm(band(rng.standard_normal(len(t)) * np.exp(-t / 0.022), 1500, 5000))
    y = 0.75 * crack + 0.9 * air + 0.10 * flap
    return y * np.minimum(1, (dur - t) / 0.02)


def rustle(dur, seed=2, grains=90, shape=None):
    """Шорох плёнки: тихий шум и много мелких тресков. shape(x 0…1) — громкость по времени."""
    rng = np.random.default_rng(seed)
    t = t_(dur)
    x = t / dur
    env = shape(x) if shape else np.sin(np.pi * x) ** 0.6
    y = band(rng.standard_normal(len(t)), 2200, 8000) * 0.16
    for _ in range(int(grains * dur)):
        k = rng.integers(0, max(len(t) - 900, 1))
        n = rng.integers(200, 900)
        y[k:k + n] += rng.standard_normal(n) * np.exp(-np.arange(n) / rng.uniform(30, 160)) * rng.uniform(0.15, 1.0)
    return norm(band(y, 1100, 9000)) * env


def put(y, at, x, gain=1.0):
    k = int(at * SR)
    n = min(len(x), len(y) - k)
    if n > 0 and k >= 0:
        y[k:k + n] += x[:n] * gain


def reel(dur=0.75):
    """Барабан года: щелчки замедляются, в конце — стопор."""
    y = np.zeros(int(SR * (dur + 0.25)))
    at, step, j = 0.0, 0.026, 0
    while at < dur - 0.05:
        t = t_(0.03)
        tick = np.sin(2 * np.pi * (1500 + 200 * (j % 3)) * t) * np.exp(-t / 0.0035) + 0.5 * np.sin(2 * np.pi * 620 * t) * np.exp(-t / 0.006)
        put(y, at, tick, 0.5)
        at, step, j = at + step, step * 1.085, j + 1
    put(y, dur, norm(thud(0.11, 260, 130)), 1.0)
    t = t_(0.2)
    put(y, dur, np.sin(2 * np.pi * 2093 * t) * np.exp(-t / 0.05), 0.22)
    return y


def machine(dur=2.1):
    """Станок: гул и мерный стук валиков."""
    t = t_(dur)
    rng = np.random.default_rng(3)
    y = 0.5 * np.sin(2 * np.pi * 110 * t) + 0.35 * np.sin(2 * np.pi * 165 * t + 1) + 0.2 * np.sin(2 * np.pi * 223 * t)
    y *= 0.7 + 0.3 * np.sin(2 * np.pi * 5.2 * t) ** 2
    y += 0.5 * norm(band(rng.standard_normal(len(t)), 300, 1500)) * (0.5 + 0.5 * np.sin(2 * np.pi * 5.2 * t)) ** 3
    for k in np.arange(0.05, dur - 0.1, 0.385):
        put(y, k, norm(thud(0.07, 330, 190, seed=5)), 0.55)
    return y * np.minimum(1, t / 0.12) * np.minimum(1, (dur - t) / 0.25)


def inflate(dur=0.95):
    """Пузырьки надуваются ряд за рядом: мягкие «буп» вверх."""
    y = np.zeros(int(SR * (dur + 0.2)))
    for j in range(9):
        t = t_(0.10)
        f = (300 + 38 * j) * (1 + 0.55 * t / 0.10)
        put(y, j * dur / 9, np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.10) ** 1.5, 0.8)
    n = len(y)
    x = np.linspace(0, 1, n)
    y += 0.25 * norm(band(np.random.default_rng(4).standard_normal(n), 700, 3000)) * np.sin(np.pi * x) ** 1.2
    return y


def peel():
    """Плёнка отрывается от стены: треск чаще и чаще."""
    rng = np.random.default_rng(6)
    y = np.zeros(int(SR * 0.42))
    for k in np.sort(0.36 * rng.random(70) ** 0.6):
        n = rng.integers(150, 500)
        put(y, k, rng.standard_normal(n) * np.exp(-np.arange(n) / 70), rng.uniform(0.3, 1) * (0.3 + k * 2))
    return norm(band(y, 700, 7000))


def flop():
    """Мягкий шлепок плёнки на голову."""
    y = np.zeros(int(SR * 0.5))
    put(y, 0, norm(thud(0.14, 190, 80, knock=0.25)), 1.0)
    put(y, 0.005, rustle(0.42, 8, 160, lambda x: np.exp(-x * 5)), 0.75)
    for j, k in enumerate((0.03, 0.085, 0.16)):
        put(y, k, snap(0.9 + 0.1 * j, 40 + j), 0.28)
    return y


def fall(dur=1.45):
    """Яйцо падает замедленно: свист вниз."""
    t = t_(dur)
    f = 1250 * (430 / 1250) ** (t / dur)
    y = np.sin(2 * np.pi * np.cumsum(f * (1 + 0.006 * np.sin(2 * np.pi * 6 * t))) / SR)
    return y * np.minimum(1, t / 0.25) * np.minimum(1, (dur - t) / 0.06) * (0.35 + 0.65 * t / dur)


def boing():
    """Мягкая посадка: воздух пружинит."""
    t = t_(0.42)
    f = 150 + 120 * np.exp(-t / 0.05) + 26 * np.sin(2 * np.pi * 9 * t) * np.exp(-t / 0.16)
    y = (np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.35 * np.sin(4 * np.pi * np.cumsum(f) / SR)) * np.exp(-t / 0.12) * (1 - np.exp(-t / 0.004))
    return y * np.minimum(1, (0.42 - t) / 0.05)


def avalanche(dur=0.66):
    """Лопается всё подряд: хлопки гуще и гуще, обрыв в тишину."""
    rng = np.random.default_rng(9)
    y = np.zeros(int(SR * (dur + 0.06)))
    for k in np.sort(dur * rng.random(78) ** 0.62):
        put(y, k, snap(rng.uniform(0.6, 1.35), int(rng.integers(1e6)), 0.07), rng.uniform(0.25, 0.8) * (0.45 + 0.7 * k / dur))
    t = np.arange(len(y)) / SR
    return y * np.clip((dur + 0.05 - t) / 0.015, 0, 1)


def glint():
    t = t_(0.7)
    y = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / d) for f, a, d in ((2637, 1, 0.16), (3951, 0.55, 0.11), (5274, 0.3, 0.07)))
    t2 = np.maximum(t - 0.07, 0)
    return (y * (1 - np.exp(-t / 0.003)) + 0.7 * np.sin(2 * np.pi * 3520 * t2) * np.exp(-t2 / 0.15) * (t > 0.07)) * np.minimum(1, (0.7 - t) / 0.1)


SOUNDS = {
    "pop-a": lambda: snap(1.0, 1), "pop-b": lambda: snap(0.82, 2), "pop-c": lambda: snap(1.22, 3), "pop-d": lambda: snap(0.7, 4),
    "pop-big": lambda: snap(1.5, 5, 0.16),
    "smooth": lambda: rustle(1.5, 12, 110), "wrap": lambda: rustle(1.25, 13, 150, lambda x: 0.35 + 0.65 * np.sin(np.pi * x)),
    "roll": lambda: rustle(1.2, 14, 190, lambda x: np.sin(np.pi * x) ** 0.5 * (0.6 + 0.4 * np.sin(2 * np.pi * 5 * x) ** 2)),
    "shine": lambda: whoosh(0.5, 900, 3600, 0.5), "reel": reel, "reel-long": lambda: reel(1.2), "machine": machine, "inflate": inflate, "peel": peel, "flop": flop, "fall": fall,
    "boing": boing, "thud": lambda: thud(0.16, 150, 70, 0.4), "avalanche": avalanche, "glint": glint, "dive": lambda: whoosh(0.62, 260, 3000, 0.85),
}


def make(folder):
    for name, fn in SOUNDS.items():
        save_wav(Path(folder) / f"wrap-{name}.wav", fn())
    for j in (1, 3):                                                    # шаги по дереву: Kenney, CC0 (shorts/sfx/index.json)
        src = Path(__file__).resolve().parents[2] / f"mandarin/audio/sfx/footstep_wood_00{j}.mp3"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-ar", str(SR), "-ac", "1", str(Path(folder) / f"wrap-step-{j}.wav")], check=True)
    return list(SOUNDS) + ["step-1", "step-3"]
