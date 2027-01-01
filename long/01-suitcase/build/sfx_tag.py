#!/usr/bin/env python3
"""Звуки главы tag: бумага, клавиши в такт цифрам, веер бирок, море, ветер над пустой лентой.

    python3 -I build/sfx_tag.py [папка] [--times f.json]      (по умолчанию — audio/sfx)

tag_typing привязан к якорям голоса (те же времена, что у цифр на табло) — после записи голоса пересчитать.
На слух кодом не проверить: после сборки главу надо послушать.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "build")]
import road_kit as K  # noqa: E402
from sfx import SR, _band, _click, _fade, _loop, _noise, _norm, _put, _reverb, _t, _thud, save_wav  # noqa: E402


def crinkle(dur=.55, n=46, seed=301, bias=1.0):
    """Бумагу мнут: россыпь сухих щелчков разной силы."""
    rng = np.random.default_rng(seed); y = np.zeros(int((dur + .1) * SR))
    for i in range(n):
        at = dur * rng.random() ** bias
        _put(y, rng.uniform(.15, 1) ** 2 * _click(seed + i, rng.uniform(900, 2600), rng.uniform(5000, 11000), rng.uniform(.002, .009)), at)
    y += .12 * _norm(_band(_noise(len(y), seed + 99), 1200, 7000), 1.0) * np.exp(-((_t(len(y) / SR)[:len(y)] - dur * .4) / (dur * .3)) ** 2)
    return _norm(_fade(y, .004, .05), .4)


def smooth():
    """Бумагу разглаживают ладонью: два длинных шороха и редкий хруст."""
    y = np.zeros(int(1.5 * SR))
    for at, d in ((.0, .55), (.62, .75)):
        t = _t(d); _put(y, _norm(_band(_noise(len(t), 311 + int(at * 9)), 900, 5200), 1.0) * np.sin(np.pi * t / d) ** 1.4, at)
    _put(y, .7 * crinkle(1.0, 16, 321), .05)
    return _norm(_fade(y, .01, .08), .32)


def typing(T):
    from tag_operator import key_times
    t0 = T("types-0.05"); ks = key_times(T("types+0.12"), max(T("minutes-0.1"), T("types+1.3")))
    y = np.zeros(int((ks[-1] - t0 + .6) * SR)); rng = np.random.default_rng(5)
    for i, k in enumerate(ks):
        _put(y, rng.uniform(.7, 1) * (_click(330 + i, 1200, 6500, .005) + .5 * _thud(190, .012, 350 + i, .2, .08)[:int(.05 * SR)]), k - t0)
        _put(y, .28 * _click(370 + i, 2500, 9000, .003), k - t0 + .05)
    return _norm(y, .45)


def fan():
    """Веер карточек: шесть хлопков вразбежку."""
    y = np.zeros(int(.9 * SR))
    for i in range(6):
        t = _t(.07); _put(y, (.5 + .08 * i) * _norm(_band(_noise(len(t), 380 + i), 700 + 180 * i, 6500), 1.0) * np.exp(-t / .014), .02 + .1 * i - .005 * i * i)
    return _norm(_fade(y), .4)


def rip():
    """Бирки срывают и бросают."""
    t = _t(.34); y = np.zeros(int(.8 * SR))
    _put(y, _norm(_band(_noise(len(t), 391) * (1 + .8 * np.sign(np.sin(2 * np.pi * (60 + 190 * t) * t))), 900, 8000), 1.0) * np.minimum(t / .02, 1) * np.clip((.34 - t) / .05, 0, 1), 0)
    for i, at in enumerate((.3, .37, .45, .55)):
        u = _t(.16); _put(y, .5 * _norm(_band(_noise(len(u), 395 + i), 500, 3600), 1.0) * np.sin(np.pi * u / .16) ** 2, at)
    return _norm(_fade(y), .42)


def sea(dur=4.2):
    """Волна набегает и уходит, далёкая чайка."""
    t = _t(dur); y = np.zeros(len(t))
    for c, w, a in ((.9, .55, 1.0), (2.7, .75, .8)):
        env = np.exp(-np.maximum(c - t, 0) ** 2 / (2 * (w * .6) ** 2)) * np.exp(-np.maximum(t - c, 0) / w)
        y += a * env * (_norm(_band(_noise(len(t), int(c * 100)), 250, 2600), 1.0) + .5 * _norm(_band(_noise(len(t), int(c * 100) + 1), 2500, 8000), 1.0) * np.clip((t - c + .2) / .4, 0, 1))
    for at in (1.25, 1.62):
        u = _t(.26); f = 1500 + 700 * np.sin(np.pi * u / .26) - 900 * u
        _put(y, .09 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * u / .26) ** 1.5, at)
    return _norm(_fade(y, .15, .6), .42)


def wind(dur=4.0):
    """Пустота: тонкий ветер."""
    t = _t(dur); a = _norm(_band(_noise(len(t), 410), 260, 620), 1.0); b = _norm(_band(_noise(len(t), 411), 700, 1100), 1.0)
    k = .5 + .5 * np.sin(2 * np.pi * .31 * t - 1.2)
    return _norm(_fade(a * (.4 + .6 * k) + .5 * b * k ** 2, .5, .8), .3)


def land():
    y = np.zeros(int(.3 * SR)); _put(y, _thud(210, .018, 420, .8, .1), 0); _put(y, .4 * crinkle(.12, 6, 421), .03)
    return _norm(y, .35)


def gleam():
    """Блик на очках."""
    y = np.zeros(int(1.1 * SR))
    for i, f in enumerate((2093, 2637, 3136, 4186)):
        t = _t(.8); _put(y, (1 - .15 * i) * np.sin(2 * np.pi * f * t) * np.exp(-t / .17) * np.minimum(t / .003, 1), .045 * i)
    return _norm(y, .22)


def main():
    a = sys.argv[1:]; out = Path(a[0]) if a and not a[0].startswith("--") else HERE.parent / "audio" / "sfx"
    T = K.Times("tag", path=a[a.index("--times") + 1] if "--times" in a else None)
    out.mkdir(parents=True, exist_ok=True)
    for n, y in {"crinkle": crinkle(), "smooth": smooth(), "typing": typing(T), "fan": fan(), "rip": rip(), "sea": sea(), "wind": wind(), "land": land(), "gleam": gleam()}.items():
        save_wav(out / f"tag_{n}.wav", y)
    print("звуки tag готовы")


if __name__ == "__main__":
    main()
