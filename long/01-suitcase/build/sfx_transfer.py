#!/usr/bin/env python3
"""Звуки главы transfer: сирена, бег, сердце с тиканьем, «время вышло», падающие чемоданы, одышка, нарастание перед обрывом.

    python3 -I build/sfx_transfer.py [папка] [--times f.json]      (по умолчанию — audio/sfx)

transfer_pulse, transfer_ten и transfer_rise привязаны к якорям голоса — после записи голоса пересчитать.
На слух кодом не проверить: после сборки главу надо послушать.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "build")]
import road_kit as K  # noqa: E402
from sfx import SR, _band, _click, _fade, _hum, _noise, _norm, _put, _reverb, _t, _thud, save_wav  # noqa: E402


def alarm(dur=3.48):
    """Тревога: далёкий двухтонный сигнал, оборот мигалки 1,15 раза в секунду."""
    t = _t(dur); f = 430 + 120 * np.sin(2 * np.pi * 1.15 * t)
    y = _band(_hum(f, (1, .45, .3, .12)), 200, 1800) * (.65 + .35 * np.sin(2 * np.pi * 1.15 * t))
    return _norm(_fade(_reverb(y, 1.1, .4)[:len(t)], .2, .25), .3)


def boom():
    """Низкий удар: «самое опасное место», «Пересадка!»."""
    t = _t(1.3); y = np.sin(2 * np.pi * (52 + 50 * np.exp(-t / .05)) * t) * np.exp(-t / .38) + .5 * _norm(_band(_noise(len(t), 601), 80, 900), 1.0) * np.exp(-t / .09)
    return _norm(_fade(y, .002, .2), .6)


def steps(dur=6.5, rate=3.1):
    """Бег двоих по гладкому полу."""
    y = np.zeros(int(dur * SR)); rng = np.random.default_rng(3)
    for who, (ph, g, f) in enumerate(((0, 1, 120), (.35, .7, 150))):
        k = 0
        while (k + ph) / rate < dur - .15:
            _put(y, g * rng.uniform(.75, 1) * (_thud(f, .022, 610 + k + 50 * who, .8, .12) + .3 * _click(660 + k + 50 * who, 2000, 7000, .008, .12)), (k + ph) / rate); k += 1
    return _norm(_reverb(y, .6, .2)[:len(y)], .4)


def pulse(T):
    """Сердце и тиканье часов: удары — те же времена, что у сердечка на табло."""
    from transfer_split import beats
    b = beats(T); t0 = b[0]; y = np.zeros(int((b[-1] - t0 + .6) * SR)); n = len(b)
    for i, x in enumerate(b):
        g = .6 + .4 * i / n
        _put(y, g * _thud(58, .07, 701, .05, .3), x - t0); _put(y, .6 * g * _thud(48, .06, 702, .04, .28), x - t0 + .13)
        u = _t(.03); _put(y, .22 * np.sin(2 * np.pi * (2300 if i % 2 else 1900) * u) * np.exp(-u / .004), x - t0)
    return _norm(y, .6)


def zero():
    """Время вышло: три резких гудка."""
    y = np.zeros(int(.95 * SR))
    for i in range(3):
        t = _t(.17); _put(y, _fade(_band(np.sign(np.sin(2 * np.pi * 740 * t)) + .5 * np.sin(2 * np.pi * 1480 * t), 300, 4200), .004, .03), .25 * i)
    return _norm(y, .34)


def fall(T):
    """Чемоданы падают один за другим, жёлтый балансирует и поскрипывает."""
    from transfer_ten import hits
    h, t0 = hits(T), T("almost-0.1"); last = T("phew-0.25")
    y = np.zeros(int((last - t0 + .1) * SR))
    for i, x in enumerate(h[:-1]):
        _put(y, .9 * _thud(104 - 8 * i, .07, 720 + i, .9), x + .3 - t0); _put(y, .35 * _thud(170, .03, 730 + i, .8, .12), x + .44 - t0)
    d = last - h[-1] - .1
    if d > .2:
        t = _t(d); w = np.abs(np.cos(6.2 * t)) ** 8
        _put(y, .16 * _norm(_band(np.maximum(np.sin(2 * np.pi * np.cumsum(210 + 60 * np.sin(6.2 * t)) / SR), 0) ** 6, 500, 3000), 1.0) * w, h[-1] - t0)
    return _norm(_fade(y, .001, .05), .5)


def pant(dur=3.4):
    """Отдышка двоих."""
    y = np.zeros(int(dur * SR)); at, i = .05, 0
    while at < dur - .5:
        for g, lo, hi, d, o in ((1, 500, 2600, .24, 0), (.6, 900, 3800, .2, .3)):
            t = _t(d); _put(y, g * (1 - .5 * at / dur) * _norm(_band(_noise(len(t), 740 + i), lo, hi), 1.0) * np.sin(np.pi * t / d) ** 1.5, at + o)
        at += .58 + .03 * i; i += 1
    return _norm(_fade(y, .02, .2), .2)


def rise(T):
    """Нарастание от «Вот это…» до обрыва: шум и тон вверх, конец — резко."""
    d = T("END") - T("this-0.15"); t = _t(d); k = t / d
    y = k ** 2.2 * (.6 * _norm(_band(_noise(len(t), 760), 300, 5000), 1.0) * (.4 + .6 * k) + _hum(70 + 150 * k ** 2, (1, .5, .3, .2)))
    return _norm(_fade(y, .1, .015), .4)


def main():
    a = sys.argv[1:]; out = Path(a[0]) if a and not a[0].startswith("--") else HERE.parent / "audio" / "sfx"
    T = K.Times("transfer", path=a[a.index("--times") + 1] if "--times" in a else None)
    out.mkdir(parents=True, exist_ok=True)
    for n, y in {"alarm": alarm(), "boom": boom(), "steps": steps(), "pulse": pulse(T), "zero": zero(), "ten": fall(T), "pant": pant(), "rise": rise(T)}.items():
        save_wav(out / f"transfer_{n}.wav", y)
    print("звуки transfer готовы")


if __name__ == "__main__":
    main()
