#!/usr/bin/env python3
"""Шумы и механика для длинных роликов: синтез на numpy, без чужих записей. WAV 48 кГц.

    python3 -I long/build/sfx.py <папка>            # все звуки → <папка>/<имя>.wav
    python3 -I long/build/sfx.py <папка> belt duck  # только названные

belt     гул и стук роликов ленты (фон, секунд 12; в сборке зацикливается)
hall     большой зал с лентами (стерео-фон)
flaps    резиновые шторки хлопают
beeps    десять коротких писков считывателя и сигнал «принято»
laser    тонкое жужжание лазерной рамки
ct       томограф: раскрутка и гул
pusher   пневматический толкатель: пшик и удар
duck     писк резиновой утки
whoosh   взмах воздуха на смене плана

На слух кодом не проверить: после сборки ролик надо послушать.
"""
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000


def _t(dur):
    return np.arange(int(dur * SR)) / SR


def _noise(n, seed):
    return np.random.default_rng(seed).standard_normal(n)


def _band(y, lo=0.0, hi=0.0):
    """Полоса lo…hi Гц: плавные срезы через БПФ."""
    n = len(y)
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.ones_like(f)
    if lo:
        g /= np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** 4)
    if hi:
        g /= np.sqrt(1 + (f / hi) ** 4)
    return np.fft.irfft(np.fft.rfft(y) * g, n)


def _norm(y, peak=0.5):
    m = float(np.abs(y).max())
    return y if m == 0 else y / m * peak


def _fade(y, a=0.01, d=0.03):
    y = y.copy()
    na, nd = int(a * SR), int(d * SR)
    y[:na] *= np.linspace(0, 1, na)
    y[-nd:] *= np.linspace(1, 0, nd)
    return y


def _put(buf, y, at):
    i = int(at * SR)
    j = min(len(buf), i + len(y))
    if j > i:
        buf[i:j] += y[:j - i]


def _reverb(y, rt=1.2, mix=0.3, seed=11):
    """Дешёвое эхо зала: свёртка с затухающим шумом."""
    n = int(rt * SR)
    ir = _noise(n, seed) * np.exp(-_t(rt) * 6.9 / rt)
    size = len(y) + n
    wet = np.fft.irfft(np.fft.rfft(y, size) * np.fft.rfft(ir, size), size)
    wet = _band(wet, 120, 5000)
    out = np.zeros(size)
    out[:len(y)] = y
    return out + wet / (np.abs(wet).max() + 1e-9) * np.abs(y).max() * mix


def belt(dur=12.0, seed=1):
    t = _t(dur)
    n = len(t)
    hum = 0.5 * np.sin(2 * np.pi * 50 * t + 0.3 * np.sin(2 * np.pi * 0.7 * t)) + 0.25 * np.sin(2 * np.pi * 100 * t) \
        + 0.1 * np.sin(2 * np.pi * 150 * t + 1)
    rumble = _norm(_band(_noise(n, seed), 30, 220), 1.0)
    hiss = _norm(_band(_noise(n, seed + 1), 1500, 6000), 1.0) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.4 * t))
    ticks = np.zeros(n)
    rng = np.random.default_rng(seed + 2)
    at = 0.05
    while at < dur - 0.05:                                   # ролики: ровный перестук с живой неровностью
        m = int(0.03 * SR)
        k = _band(_noise(m, int(rng.integers(1e6))), 900, 4500) * np.exp(-_t(0.03) / 0.006)
        k += 0.5 * np.sin(2 * np.pi * rng.uniform(260, 380) * _t(0.03)) * np.exp(-_t(0.03) / 0.01)
        _put(ticks, k * rng.uniform(0.5, 1.0), at)
        at += rng.uniform(0.095, 0.135)
    y = 0.45 * hum + 0.8 * rumble + 0.1 * hiss + 0.5 * _norm(ticks, 1.0)
    k = int(0.5 * SR)                                        # бесшовная петля: хвост вмешан в начало
    y[:k] = y[:k] * np.linspace(0, 1, k) + y[-k:] * np.linspace(1, 0, k)
    return _norm(y[:-k], 0.5)


def hall(dur=10.0, seed=21):
    def side(s):
        t = _t(dur)
        n = len(t)
        base = _norm(_band(_noise(n, s), 40, 420), 1.0) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.23 * t + s))
        far = np.zeros(n)
        rng = np.random.default_rng(s + 5)
        for _ in range(int(dur * 14)):                       # далёкий перестук множества лент
            k = _band(_noise(int(0.04 * SR), int(rng.integers(1e6))), 500, 2500) * np.exp(-_t(0.04) / 0.008)
            _put(far, k * rng.uniform(0.2, 1.0), rng.uniform(0, dur - 0.1))
        y = 0.8 * base + 0.35 * _norm(far, 1.0) + 0.25 * np.sin(2 * np.pi * 50 * t)
        return _fade(_reverb(y, 1.6, 0.5, s + 9)[:n], 0.6, 0.8)
    return _norm(np.stack([side(seed), side(seed + 40)], axis=1), 0.5)


def flaps(seed=3):
    y = np.zeros(int(0.9 * SR))
    for at, amp in ((0.0, 1.0), (0.07, 0.8), (0.16, 0.55), (0.29, 0.35), (0.47, 0.2)):
        t = _t(0.16)
        slap = _band(_noise(len(t), seed + int(at * 100)), 150, 1800) * np.exp(-t / 0.022)
        body = 0.7 * np.sin(2 * np.pi * (110 - 250 * t) * t) * np.exp(-t / 0.05)
        _put(y, (_norm(slap, 1.0) + body) * amp, at)
    return _norm(y, 0.5)


def beeps(n=10, step=0.12, times=None, confirm=None):
    """times — свои моменты писков (секунды от начала); confirm — момент сигнала «принято»."""
    times = [i * step for i in range(n)] if times is None else list(times)
    confirm = times[-1] + 0.16 if confirm is None else confirm
    y = np.zeros(int((confirm + 0.45) * SR))
    for at in times:
        _put(y, 0.6 * _fade(np.sin(2 * np.pi * 2350 * _t(0.045)), 0.004, 0.008), at)
    _put(y, 0.8 * _fade(np.sin(2 * np.pi * 1320 * _t(0.09)), 0.004, 0.01), confirm)
    _put(y, 0.8 * _fade(np.sin(2 * np.pi * 1980 * _t(0.2)), 0.004, 0.12), confirm + 0.1)
    return _norm(y, 0.5)


def laser(dur=3.0):
    t = _t(dur)
    f = 3400 + 700 * np.sin(2 * np.pi * 6.5 * t)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.55 + 0.45 * np.sin(2 * np.pi * 13 * t))
    y += 0.3 * _norm(_band(_noise(len(t), 31), 2500, 7000), 1.0)
    return _norm(_fade(_band(y, 1800, 7500), 0.25, 0.4), 0.5)


def ct(dur=5.0):
    t = _t(dur)
    f = 90 + 150 * (1 - np.exp(-t / 0.5))                    # раскрутка кольца
    ph = 2 * np.pi * np.cumsum(f) / SR
    spin = 0.75 + 0.25 * np.sin(2 * np.pi * 5 * t)
    y = (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)) * spin
    y += 0.5 * _norm(_band(_noise(len(t), 41), 400, 2500), 1.0) * (0.6 + 0.4 * np.sin(2 * np.pi * 5 * t + 1))
    return _norm(_fade(y, 0.5, 0.7), 0.5)


def pusher(seed=51):
    y = np.zeros(int(0.7 * SR))
    t = _t(0.2)
    _put(y, 0.7 * _norm(_band(_noise(len(t), seed), 2500, 9000), 1.0) * np.minimum(t / 0.005, 1) * np.exp(-t / 0.05), 0.0)
    t = _t(0.3)
    thunk = np.sin(2 * np.pi * (140 - 230 * t) * t) * np.exp(-t / 0.06) + 0.6 * _norm(_band(_noise(len(t), seed + 1), 300, 2500), 1.0) * np.exp(-t / 0.012)
    _put(y, thunk, 0.07)
    t = _t(0.3)
    _put(y, 0.3 * _norm(_band(_noise(len(t), seed + 2), 3000, 9000), 1.0) * np.exp(-t / 0.09), 0.3)
    return _norm(y, 0.5)


def duck():
    def squeak(dur, f0, f1, f2):
        t = _t(dur)
        k = t / dur
        f = np.where(k < 0.4, f0 + (f1 - f0) * k / 0.4, f1 + (f2 - f1) * (k - 0.4) / 0.6)
        ph = 2 * np.pi * np.cumsum(f) / SR
        y = sum(np.sin(h * ph) / h for h in range(1, 6)) * (1 + 0.15 * np.sin(2 * np.pi * 55 * t))
        return _fade(_band(y, 700, 6000), 0.008, 0.03)
    y = np.zeros(int(0.5 * SR))
    _put(y, squeak(0.13, 1150, 1750, 1450), 0.0)
    _put(y, 0.6 * squeak(0.16, 900, 1300, 1050), 0.2)
    return _norm(y, 0.5)


def whoosh(dur=0.5, seed=61):
    t = _t(dur)
    k = t / dur
    y = np.zeros(len(t))
    for lo, hi, w in ((300, 900, 0.5), (900, 2600, 1.0), (2600, 6000, 0.6)):
        y += w * _norm(_band(_noise(len(t), seed + lo), lo, hi), 1.0) * np.exp(-((k - 0.25 - 0.25 * (lo / 2600)) / 0.22) ** 2)
    return _norm(_fade(y, 0.03, 0.08), 0.5)


ALL = {"belt": belt, "hall": hall, "flaps": flaps, "beeps": beeps, "laser": laser, "ct": ct, "pusher": pusher, "duck": duck, "whoosh": whoosh}


def save_wav(path, y):
    y = np.clip(np.asarray(y), -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1 if y.ndim == 1 else y.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((y * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[2:] or ALL:
        y = ALL[name]()
        save_wav(out / f"{name}.wav", y)
        print(f"{name}.wav  {len(y) / SR:.2f} с")
