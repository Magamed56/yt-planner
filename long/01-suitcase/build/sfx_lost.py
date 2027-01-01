#!/usr/bin/env python3
"""Звуки главы «Потерялся?» (синтез на numpy, помощники — из long/build/sfx.py). WAV 48 кГц.

    python3 -I long/01-suitcase/build/sfx_lost.py long/01-suitcase/audio/sfx

lost_clock    тиканье зальных часов: раз в секунду (фон, 4 с, зацикливается)
lost_jump     время прыгнуло: стрелки быстро стрекочут, воздух гаснет и возвращается
lost_net      по карте разбегаются точки: мелкие мягкие капли
lost_spot     прожектор: тяжёлый щелчок выключателя и гул лампы
lost_stick    наклейка хлопнула по пластику
lost_pen      ручка пишет по картону: трубка и семь цифр
lost_tear     бирка рвётся со шнурка
lost_ring     записка «звонит»: два коротких колокольчика
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "build"))
from sfx import SR, _band, _click, _fade, _noise, _norm, _put, _reverb, _t, _thud, save_wav  # noqa: E402


def clock():
    y = np.zeros(4 * SR)
    for i in range(4):
        _put(y, (1.0 if i % 2 else 0.8) * _click(301 + i % 2, 1800, 6500, 0.007), i + 0.02)
        _put(y, 0.35 * _thud(210, 0.02, 305, 0.3, 0.1), i + 0.02)
    return _norm(y, 0.35)


def jump():
    dur = 0.95
    t = _t(dur)
    k = t / dur
    y = np.zeros(len(t))
    at = 0.0
    while at < dur - 0.06:                                                                        # стрелки: чаще к середине
        _put(y, 0.5 * _click(311, 2200, 7000, 0.004), at)
        at += 0.085 - 0.055 * np.sin(np.pi * at / dur)
    air = _norm(_band(_noise(len(t), 313), 200, 1800), 1.0) * np.sin(np.pi * k) ** 2
    low = np.sin(2 * np.pi * np.cumsum(150 - 90 * np.sin(np.pi * k)) / SR) * np.sin(np.pi * k) ** 1.5
    return _norm(_fade(y + 0.7 * air + 0.5 * low, 0.02, 0.1), 0.42)


def net():
    dur = 2.6
    y = np.zeros(int(dur * SR))
    rng = np.random.default_rng(321)
    for i in range(34):
        t = _t(0.16)
        f = rng.choice([880, 1047, 1319, 1568, 1760, 2093])
        _put(y, rng.uniform(0.25, 0.8) * np.sin(2 * np.pi * f * t) * np.exp(-t / 0.035), (i / 34) ** 0.8 * (dur - 0.3) + rng.uniform(0, 0.03))
    return _norm(_reverb(y, 0.7, 0.3, 322), 0.3)


def spot():
    y = np.zeros(int(0.9 * SR))
    _put(y, _click(331, 900, 6000, 0.008), 0.0)
    _put(y, 1.1 * _thud(70, 0.11, 332, 0.5, 0.5), 0.012)
    t = _t(0.8)
    _put(y, 0.10 * (np.sin(2 * np.pi * 100 * t) + 0.5 * np.sin(2 * np.pi * 300 * t)) * np.minimum(t / 0.03, 1) * np.exp(-t / 0.3), 0.03)
    return _norm(_fade(_reverb(y, 0.8, 0.35, 333)[:int(1.4 * SR)], 0.002, 0.2), 0.5)


def stickr():
    y = np.zeros(int(0.22 * SR))
    _put(y, _click(341, 600, 5000, 0.009), 0.0)
    _put(y, 0.8 * _thud(180, 0.03, 342, 0.4, 0.15), 0.0)
    return _norm(y, 0.45)


def pen():
    dur = 1.45
    t = _t(dur)
    y = np.zeros(len(t))
    rng = np.random.default_rng(351)
    marks = [(0.0, 0.16), (0.18, 0.06), (0.26, 0.06)] + [(0.38 + i * 0.108, 0.085 if i not in (3, 6) else 0.035) for i in range(9)]
    for at, d in marks:
        n = _t(d)
        s = _norm(_band(_noise(len(n), int(rng.integers(1, 9999))), 1800, 7500), 1.0) * np.sin(np.pi * n / d) ** 0.6 * (0.7 + 0.3 * np.sin(2 * np.pi * 90 * n))
        _put(y, rng.uniform(0.7, 1) * s, at)
    return _norm(y, 0.3)


def tear():
    dur = 0.55
    t = _t(dur)
    rng = np.random.default_rng(361)
    y = np.zeros(len(t))
    for at in np.sort(rng.uniform(0.0, 0.2, 26)):                                                 # волокна лопаются одно за другим
        _put(y, rng.uniform(0.3, 1.0) * _click(int(rng.integers(1, 9999)), 1500, 9000, 0.004), at)
    rip = _norm(_band(_noise(len(t), 362), 1200, 8000), 1.0) * np.exp(-((t - 0.13) / 0.07) ** 2)
    snap = np.zeros(len(t))
    _put(snap, _thud(240, 0.02, 363, 0.8, 0.1), 0.2)
    return _norm(_fade(0.6 * y + 0.6 * rip + 0.7 * snap, 0.005, 0.1), 0.45)


def ringer():
    y = np.zeros(int(1.5 * SR))
    for at in (0.0, 0.8):
        t = _t(0.42)
        s = (np.sin(2 * np.pi * 1318 * t) + np.sin(2 * np.pi * 1661 * t) + 0.3 * np.sin(2 * np.pi * 2637 * t)) * (0.55 + 0.45 * np.sign(np.sin(2 * np.pi * 15 * t)))
        _put(y, _fade(s, 0.01, 0.12), at)
    return _norm(_band(y, 500, 6000), 0.3)


ALL = {"lost_clock": clock, "lost_jump": jump, "lost_net": net, "lost_spot": spot, "lost_stick": stickr, "lost_pen": pen, "lost_tear": tear, "lost_ring": ringer}

if __name__ == "__main__":
    out = Path(sys.argv[1])
    for name in sys.argv[2:] or ALL:
        y = ALL[name]()
        save_wav(out / f"{name}.wav", y)
        print(f"{name}.wav: {len(y) / SR:.2f} с, пик {np.abs(y).max():.2f}")
