#!/usr/bin/env python3
"""Звуки главы «Магазин потерянного багажа». WAV 48 кГц.

    python3 -I long/01-suitcase/build/sfx_store.py long/01-suitcase/audio/sfx

store_room    тихий тёплый зал магазина (стерео-фон, зацикливается)
store_bell    колокольчик на двери
store_slide   чемодан едет по деревянной полке
store_coin    одна большая монета: звон и вращение
store_tally   счётчик цены: быстрая трескотня (зацикливается)
store_ding    счётчик дошёл: «дзынь»
store_gleam   блеск часов: короткий хрустальный отзвук
store_cloth   возня в куче одежды (фон, зацикливается)
store_turn    резкий поворот головы: короткий взмах
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "build"))
from sfx import SR, _band, _click, _fade, _loop, _noise, _norm, _put, _reverb, _t, _thud, save_wav  # noqa: E402


def _bell(f, dur, tau, parts=((1, 1), (2.76, 0.5), (5.4, 0.25), (8.9, 0.1))):
    t = _t(dur)
    return sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t / (tau / (0.6 + 0.4 * k))) for k, a in parts)


def room():
    n = int(8.5 * SR)
    t = np.arange(n) / SR
    y = np.stack([_norm(_band(_noise(n, 401 + c), 60, 420), 1.0) for c in (0, 1)], 1) + 0.25 * np.stack([_norm(_band(_noise(n, 405 + c), 700, 2600), 1.0) for c in (0, 1)], 1) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.37 * t))[:, None]
    return _norm(_loop(y), 0.22)


def bell():
    y = np.zeros(int(1.1 * SR))
    for at, f, g in ((0.0, 1480, 1.0), (0.11, 1865, 0.8), (0.24, 1480, 0.5), (0.36, 1865, 0.35)):
        _put(y, g * _bell(f, 0.7, 0.16), at)
    return _norm(_reverb(y, 0.9, 0.25, 411)[:int(1.6 * SR)], 0.36)


def slide():
    dur = 1.6
    t = _t(dur)
    k = t / dur
    y = _norm(_band(_noise(len(t), 421), 180, 1500), 1.0) * (0.55 + 0.45 * np.abs(np.sin(2 * np.pi * 11 * t * (1 + k)))) * np.sin(np.pi * np.minimum(k * 1.15, 1)) ** 0.7
    return _norm(_fade(y + 0.3 * np.sin(2 * np.pi * (62 + 30 * k) * t) * np.sin(np.pi * k), 0.05, 0.3), 0.36)


def coin():
    y = np.zeros(int(1.4 * SR))
    at = 0.0
    for i in range(7):                                                                            # монета вращается: звоны всё чаще и тише
        _put(y, (1.0 if i == 0 else 0.35 * 0.8 ** i) * _bell(3350, 0.8 if i == 0 else 0.12, 0.2 if i == 0 else 0.03, ((1, 1), (1.47, 0.8), (2.09, 0.4))), at)
        at += 0.11 * 0.82 ** i
    _put(y, 0.5 * _thud(120, 0.05, 431, 0.5, 0.2), 0.40)
    return _norm(y, 0.36)


def tally(dur=1.5):
    y = np.zeros(int(dur * SR))
    for i in range(int(dur / 0.05)):                                                              # ровная трескотня: зацикливается без шва
        _put(y, (0.5 + 0.2 * (i % 3)) * _click(441 + i % 5, 1400, 6000, 0.005), i * 0.05)
    return _norm(y, 0.36)


def ding():
    y = np.zeros(int(1.1 * SR))
    _put(y, _bell(2093, 1.0, 0.28), 0.0)
    _put(y, 0.7 * _bell(2637, 1.0, 0.25), 0.07)
    return _norm(y, 0.4)


def gleam():
    y = np.zeros(int(0.9 * SR))
    for i, f in enumerate((2637, 3136, 3951, 5274)):
        _put(y, (0.8 - 0.14 * i) * _bell(f, 0.6, 0.14, ((1, 1), (2.01, 0.2))), i * 0.045)
    return _norm(_reverb(y, 0.8, 0.35, 451)[:int(1.4 * SR)], 0.26)


def cloth():
    n = int(3.5 * SR)
    t = np.arange(n) / SR
    env = np.abs(np.sin(2 * np.pi * 1.7 * t)) ** 2 * 0.7 + np.abs(np.sin(2 * np.pi * 1.7 * t + 1.9)) ** 3 * 0.5
    return _norm(_loop(_norm(_band(_noise(n, 461), 350, 3200), 1.0) * (0.08 + env)), 0.3)


def turn():
    t = _t(0.26)
    k = t / 0.26
    y = _norm(_band(_noise(len(t), 471), 500, 4200), 1.0) * np.exp(-((k - 0.4) / 0.2) ** 2)
    return _norm(_fade(y, 0.01, 0.05), 0.4)


ALL = {"store_room": room, "store_bell": bell, "store_slide": slide, "store_coin": coin, "store_tally": tally, "store_ding": ding, "store_gleam": gleam, "store_cloth": cloth, "store_turn": turn}

if __name__ == "__main__":
    out = Path(sys.argv[1])
    for name in sys.argv[2:] or ALL:
        y = ALL[name]()
        save_wav(out / f"{name}.wav", y)
        print(f"{name}.wav: {len(y) / SR:.2f} с, пик {np.abs(y).max():.2f}")
