#!/usr/bin/env python3
"""Звуки главы «Выдача и финал». WAV 48 кГц.

    python3 -I long/01-suitcase/build/sfx_final.py long/01-suitcase/audio/sfx

final_stop    лента встала: мотор сползает вниз, рывок металла
final_jerk    лента дёрнулась: удар муфты и мотор пошёл
final_party   хлопушка: хлопок и шорох бумажек
final_slam    кадр влетел и встал: удар с воздухом
final_plop    маленький чемоданчик плюхнулся: упругий шлепок и два подскока
final_steps   друг прыгает от нетерпения: глухие шаги
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "build"))
from sfx import SR, _band, _click, _fade, _noise, _norm, _put, _reverb, _t, _thud, save_wav  # noqa: E402


def _motor(dur, f0, f1, env, seed):
    t = _t(dur)
    f = np.interp(t, [0, dur], [f0, f1])
    p = 2 * np.pi * np.cumsum(f) / SR
    return (sum(a * np.sin(k * p) for k, a in ((1, 1), (2, 0.5), (3, 0.35), (5, 0.2))) + 0.5 * _norm(_band(_noise(len(t), seed), 150, 900), 1.0)) * np.interp(t / dur, *env)


def stop():
    y = np.zeros(int(1.3 * SR))
    _put(y, 0.5 * _motor(0.45, 78, 24, ([0, 0.1, 1], [0.8, 1, 0]), 501), 0.0)
    _put(y, 1.2 * _thud(66, 0.1, 502, 0.8, 0.5), 0.16)
    _put(y, 0.5 * _click(503, 700, 3500, 0.02, 0.12), 0.2)
    return _norm(_reverb(y, 1.1, 0.3, 504)[:int(1.9 * SR)], 0.5)


def jerk():
    y = np.zeros(int(1.5 * SR))
    _put(y, 1.2 * _thud(74, 0.09, 511, 0.9, 0.45), 0.0)
    _put(y, 0.6 * _click(512, 600, 3000, 0.02, 0.12), 0.05)
    _put(y, 0.5 * _thud(90, 0.06, 513, 0.6, 0.3), 0.19)
    _put(y, 0.4 * _motor(1.2, 26, 74, ([0, 0.3, 0.7, 1], [0, 1, 0.8, 0]), 514), 0.1)
    return _norm(y, 0.5)


def party():
    y = np.zeros(int(1.3 * SR))
    _put(y, 1.4 * _thud(190, 0.03, 521, 1.0, 0.2), 0.0)
    _put(y, 1.0 * _click(522, 500, 8000, 0.018, 0.1), 0.0)
    t = _t(1.1)
    _put(y, 0.35 * _norm(_band(_noise(len(t), 523), 2500, 9000), 1.0) * np.exp(-t / 0.28) * (0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 23 * t))), 0.03)
    return _norm(_fade(y, 0.001, 0.1), 0.42)


def slam():
    y = np.zeros(int(0.5 * SR))
    t = _t(0.16)
    _put(y, 0.7 * _norm(_band(_noise(len(t), 531), 400, 3500), 1.0) * (t / 0.16) ** 2, 0.0)
    _put(y, 1.2 * _thud(88, 0.07, 532, 0.7, 0.3), 0.15)
    return _norm(y, 0.5)


def plop():
    y = np.zeros(int(0.9 * SR))
    for at, g in ((0.0, 1.0), (0.24, 0.4), (0.42, 0.16)):
        t = _t(0.2)
        _put(y, g * np.sin(2 * np.pi * (330 * np.exp(-t / 0.05) + 150) * t) * np.exp(-t / 0.05), at)
        _put(y, 0.7 * g * _thud(150, 0.03, 541, 0.7, 0.15), at)
        _put(y, 0.25 * g * _click(542, 2500, 8000, 0.01, 0.06), at + 0.01)
    return _norm(y, 0.45)


def steps():
    y = np.zeros(int(0.9 * SR))
    for i, at in enumerate((0.0, 0.3, 0.6)):
        _put(y, (1.0 - 0.12 * i) * _thud(105, 0.05, 551 + i, 0.35, 0.2), at)
    return _norm(_reverb(y, 0.6, 0.2, 555)[:int(1.2 * SR)], 0.4)


ALL = {"final_stop": stop, "final_jerk": jerk, "final_party": party, "final_slam": slam, "final_plop": plop, "final_steps": steps}

if __name__ == "__main__":
    out = Path(sys.argv[1])
    for name in sys.argv[2:] or ALL:
        y = ALL[name]()
        save_wav(out / f"{name}.wav", y)
        print(f"{name}.wav: {len(y) / SR:.2f} с, пик {np.abs(y).max():.2f}")
