#!/usr/bin/env python3
"""Звуки главы plane: шторка контейнера, чемоданы встают в ряд, «ряд собран», скрип пола, бирка на ветру.

    python3 -I build/sfx_plane.py [папка] [--times f.json]      (по умолчанию — audio/sfx; от голоса не зависят)

На слух кодом не проверить: после сборки главу надо послушать.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "build")]
from sfx import SR, _band, _click, _fade, _hum, _noise, _norm, _put, _reverb, _t, _thud, save_wav  # noqa: E402


def curtain():
    """Шторка контейнера опускается и защёлкивается."""
    d = .62; t = _t(d); y = np.zeros(int(1.0 * SR))
    _put(y, _norm(_band(_noise(len(t), 501), 400, 4200), 1.0) * (.35 + .65 * (np.sin(2 * np.pi * (26 + 20 * t) * t) > .2)) * np.sin(np.pi * np.minimum(t / d, 1)) ** .6, 0)
    _put(y, 1.1 * _thud(110, .05, 502, .7), d - .02); _put(y, .6 * _click(503, 1800, 8000, .006), d + .12)
    return _norm(_fade(y), .45)


def thunk(f, seed):
    """Пластиковый чемодан встал на место."""
    y = np.zeros(int(.5 * SR))
    _put(y, _thud(f, .055, seed, .9), 0); _put(y, .45 * _thud(f * 1.7, .03, seed + 1, .6, .15), .045)
    return _norm(_reverb(y, .45, .22, seed + 2)[:int(.6 * SR)], .5)


def line():
    """Ряд собран: быстрая лесенка игровых сигналов (своя, не мелодия из игры)."""
    y = np.zeros(int(.95 * SR))
    for i, f in enumerate((523, 659, 784, 1047, 1319)):
        t = _t(.11 if i < 4 else .42)
        sq = np.sign(np.sin(2 * np.pi * f * t)) * .5 + .5 * np.sin(2 * np.pi * f * t)
        _put(y, sq * np.exp(-t / (.05 if i < 4 else .15)) * np.minimum(t / .003, 1), .068 * i)
    return _norm(_band(y, 150, 6500), .34)


def creak():
    """Пол проседает: глухой удар и длинный металлический скрип."""
    d = 1.15; t = _t(d); y = np.zeros(int(1.5 * SR))
    f = 92 + 46 * np.sin(np.pi * t / d) + 9 * np.sin(2 * np.pi * 5 * t)
    stick = np.maximum(np.sin(2 * np.pi * np.cumsum(f) / SR), 0) ** 6
    _put(y, .8 * _norm(_band(stick * (1 + .4 * _noise(len(t), 511)), 300, 2800), 1.0) * np.sin(np.pi * t / d) ** .7, .1)
    _put(y, 1.0 * _thud(58, .12, 512, .5, .5), 0)
    return _norm(_fade(y, .002, .2), .45)


def flutter(dur=1.9):
    """Бирка треплется на ветру."""
    t = _t(dur); y = .25 * _norm(_band(_noise(len(t), 521), 250, 1400), 1.0)
    at, rng = .05, np.random.default_rng(6)
    while at < dur - .12:
        u = _t(.06); _put(y, rng.uniform(.5, 1) * _norm(_band(_noise(len(u), int(at * 1000)), 700, 5200), 1.0) * np.exp(-u / .012), at)
        at += rng.uniform(.075, .15)
    return _norm(_fade(y, .1, .25), .36)


def sad():
    """Разочарование: мягкий звук сползает вниз."""
    d = .85; t = _t(d); f = 420 - 210 * (t / d) ** 1.2 + 7 * np.sin(2 * np.pi * 5.5 * t) * (t / d)
    return _norm(_fade(_band(_hum(f, (1, .5, .28, .12)), 120, 2400) * np.minimum(t / .03, 1) * (1 - .6 * t / d), .01, .2), .3)


def main():
    a = sys.argv[1:]; out = Path(a[0]) if a and not a[0].startswith("--") else HERE.parent / "audio" / "sfx"
    out.mkdir(parents=True, exist_ok=True)
    for n, y in {"curtain": curtain(), "thunk1": thunk(118, 531), "thunk2": thunk(96, 541), "thunk3": thunk(132, 551), "thunk4": thunk(106, 561), "line": line(), "creak": creak(), "flutter": flutter(), "sad": sad()}.items():
        save_wav(out / f"plane_{n}.wav", y)
    print("звуки plane готовы")


if __name__ == "__main__":
    main()
