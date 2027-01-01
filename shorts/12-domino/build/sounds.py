#!/usr/bin/env python3
"""Звуки выпуска «Домино» — свой набор, весь из кода (numpy): стук костяшек, «бум», свет, ветер, натуга.

    python3 -I sounds.py <папка audio/sfx>

Пишет domino-*.wav: 48 кГц, моно, пик −3 дБ. Стук — модель бруска: чем больше костяшка (k = 0…13, рост ×1,5),
тем ниже тон и дольше звон; поэтому ряд сам собой звучит «выше → ниже».
"""
import math
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000
rng = np.random.default_rng(12)


def t_(sec):
    return np.arange(int(sec * SR), dtype=np.float64) / SR


def band(x, lo, hi, soft=0.35):
    """Полоса lo…hi Гц с мягкими краями (в октавах)."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    f[0] = 1e-3
    a = 1 / (1 + np.exp(-(np.log2(f / lo)) / (soft / 4))) * 1 / (1 + np.exp((np.log2(f / hi)) / (soft / 4)))
    return np.fft.irfft(np.fft.rfft(x) * a, len(x))


def noise(sec):
    return rng.normal(0, 1, int(sec * SR))


def put(dst, x, at, g=1.0):
    i = int(at * SR)
    n = min(len(x), len(dst) - i)
    if n > 0:
        dst[i:i + n] += x[:n] * g


def tok(k, bounce=True):
    """Удар костяшки k (0 — меньше ногтя, 13 — выше героя) о соседку."""
    f1 = 3000 * 1.5 ** (-0.62 * k)
    tau = 0.016 * 1.5 ** (0.36 * k)
    L = min(0.12 + tau * 7, 1.3)
    t = t_(L)
    y = np.zeros_like(t)
    for m, a, d in ((1, 1, 1), (1.53, 0.65, 0.8), (2.21, 0.5, 0.6), (2.94, 0.34, 0.45), (4.3, 0.22, 0.3)):
        f = f1 * m * (1 + rng.normal(0, 0.012))
        if f < 15000:
            y += a * np.sin(2 * math.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-t / (tau * d))
    click = band(noise(L), min(900 + 2200 * 1.5 ** (-0.3 * k), 3000), 9000) * np.exp(-t / (0.0018 + 0.0006 * k))
    y = y / np.abs(y).max() + click / np.abs(click).max() * (0.55 - 0.018 * k)
    if k >= 5:                                              # крупная отдаёт в пол
        y += 0.34 * np.sin(2 * math.pi * f1 * 0.62 * t * (1 - 0.12 * np.clip(t / 0.2, 0, 1))) * np.exp(-t / (tau * 1.5)) * np.clip(t / 0.004, 0, 1)
    y *= np.clip(t / 0.0006, 0, 1)
    if bounce:
        d = 0.028 + 0.006 * k
        z = np.zeros(len(y) + int(d * SR))
        put(z, y, 0)
        put(z, y, d, 0.16)
        y = z
    return y


def sweep_noise(sec, f0, f1, width=1.1, env=None):
    """Шум, полоса которого едет от f0 к f1."""
    n = int(sec * SR)
    hop, win = 512, 2048
    out = np.zeros(n + win)
    src = rng.normal(0, 1, n + win)
    w = np.hanning(win)
    f = np.fft.rfftfreq(win, 1 / SR)
    f[0] = 1
    for i in range(0, n, hop):
        c = f0 * (f1 / f0) ** (i / n)
        g = np.exp(-(np.log2(f / c) / width) ** 2)
        out[i:i + win] += np.fft.irfft(np.fft.rfft(src[i:i + win] * w) * g, win) * w
    out = out[:n]
    t = np.arange(n) / n
    return out / np.abs(out).max() * (env(t) if env else 1)


def gliss(sec, f0, f1, parts=((1, 1), (2, 0.35), (3, 0.14)), curve=1.0):
    t = t_(sec)
    f = f0 * (f1 / f0) ** ((t / sec) ** curve)
    ph = 2 * math.pi * np.cumsum(f) / SR
    return sum(a * np.sin(ph * m) for m, a in parts)


def room(x, sec=0.5, g=0.18, lo=180, hi=3500):
    """Отзвук спортзала: короткий, негромкий."""
    n = int(sec * SR)
    ir = band(rng.normal(0, 1, n), lo, hi) * np.exp(-np.arange(n) / SR / (sec / 5))
    ir[:int(0.012 * SR)] = 0
    ir /= np.sqrt((ir ** 2).sum())
    m = len(x) + n
    wet = np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)
    y = np.zeros(m)
    y[:len(x)] = x
    return y + wet * g


def pull():
    """Отъезд от крохи к гиганту: воздух уходит вниз, по дороге мелькают костяшки всё крупнее. 1,0 с, конец = приезд."""
    y = sweep_noise(1.0, 3200, 170, 1.0, lambda t: t ** 1.6 * np.clip((1 - t) / 0.06, 0, 1)) * 0.8
    for j in range(9):
        put(y, tok(j + 1, False), 0.14 + 0.8 * (1 - (1 - j / 9) ** 1.25), 0.16 + 0.02 * j)
    return y


def land():
    return room(tok(12) * 0.7 + np.pad(np.sin(2 * math.pi * np.cumsum(95 * np.exp(-t_(0.5) * 2.2) + 42) / SR) * np.exp(-t_(0.5) / 0.13), (0, max(len(tok(12)) - int(0.5 * SR), 0)))[:len(tok(12))], 0.6, 0.25)


def ping():
    """Контур ногтя прыгает на костяшку: тонкий стеклянный росчерк."""
    t = t_(0.42)
    y = sum(a * np.sin(2 * math.pi * f * t) * np.exp(-t / d) for f, a, d in ((1760, 1, 0.09), (2640, 0.5, 0.07), (3960, 0.2, 0.05)))
    y *= np.clip(t / 0.012, 0, 1)
    return y + 0.35 * sweep_noise(0.42, 2200, 5200, 0.6, lambda q: np.sin(math.pi * np.clip(q * 1.6, 0, 1)) ** 2)


def glow():
    """Костяшка хранит энергию: тёплый гул, медленно разгорается. 2,6 с."""
    t = t_(2.6)
    vib = 1 + 0.004 * np.sin(2 * math.pi * 5.1 * t)
    y = sum(a * np.sin(2 * math.pi * np.cumsum(f * vib) / SR + p) for f, a, p in ((196, 1, 0), (294, 0.6, 1), (392, 0.45, 2), (588, 0.2, 3), (784, 0.1, 4)))
    return y * np.clip(t / 0.9, 0, 1) ** 1.5 * np.clip((2.6 - t) / 0.7, 0, 1) * (1 + 0.18 * np.sin(2 * math.pi * 7 * t))


def rise():
    """Контур поднимают с пола: тон ползёт вверх и встаёт. 0,9 с."""
    y = gliss(0.9, 165, 392, curve=0.8) * np.clip(t_(0.9) / 0.08, 0, 1) * np.clip((0.9 - t_(0.9)) / 0.12, 0, 1)
    return y + 0.25 * sweep_noise(0.9, 500, 1900, 0.8, lambda q: np.sin(math.pi * q) ** 1.5)


def spark():
    """Свет перескакивает в соседку: короткий искристый «вжик»."""
    y = 0.6 * sweep_noise(0.4, 5200, 900, 0.7, lambda q: np.clip(q / 0.04, 0, 1) * (1 - q) ** 2)
    for j in range(14):
        t = t_(0.06)
        put(y, np.sin(2 * math.pi * rng.uniform(1400, 4200) * t) * np.exp(-t / 0.012), 0.01 + 0.3 * (j / 14) ** 1.3, 0.3 * (1 - j / 15))
    return y


def boom():
    """Падает гигант: щелчок-удар, тело 110–260 Гц (слышно и на телефоне), низ, раскат по залу, дребезг мелочи. 2,4 с."""
    L = 2.4
    t = t_(L)
    sub = np.sin(2 * math.pi * np.cumsum(38 + 62 * np.exp(-t * 9)) / SR) * np.exp(-t / 0.42)
    body = np.tanh(2.2 * sum(a * np.sin(2 * math.pi * np.cumsum(f * (1 + 0.35 * np.exp(-t * 22))) / SR) for f, a in ((112, 1), (171, 0.7), (258, 0.45)))) * np.exp(-t / 0.24)
    crack = band(noise(L), 350, 5200) * np.exp(-t / 0.022)
    y = sub * 0.5 + body * 1.0 + crack / np.abs(crack).max() * 0.8
    roll = band(noise(L), 60, 420) * np.exp(-t / 0.5) * np.clip(t / 0.03, 0, 1)
    y += roll / np.abs(roll).max() * 0.42
    for j in range(16):                                     # костяшки догоняют и ложатся
        put(y, tok(int(rng.integers(3, 9)), False), 0.13 + 1.1 * (j / 16) ** 1.5, 0.13 * (1 - j / 18))
    y *= np.clip(t / 0.001, 0, 1) * np.clip((L - t) / 0.4, 0, 1)
    return room(np.tanh(y * 1.25), 0.9, 0.3, 90, 2600)


def wind():
    """Порыв от удара: волосы и шнурки. 1,7 с."""
    L = 1.7
    t = t_(L)
    y = sweep_noise(L, 900, 380, 1.3, lambda q: np.clip(q / 0.09, 0, 1) * (1 - q) ** 1.3)
    flap = np.clip(np.sin(2 * math.pi * 10.5 * t + 2 * np.sin(5 * t)), 0, 1) ** 3
    f = band(noise(L), 700, 2600) * flap * np.exp(-t / 0.6) * np.clip(t / 0.15, 0, 1)
    return y + 0.35 * f / np.abs(f).max()


def slab():
    """№ 29 встаёт рядом с башней: каменный низкий удар с раскатом."""
    a = tok(13)
    n = int(1.3 * SR)
    y = np.zeros(n)
    put(y, a, 0, 0.9)
    t = t_(1.3)
    y += 0.6 * np.tanh(1.8 * np.sin(2 * math.pi * np.cumsum(70 + 60 * np.exp(-t * 14)) / SR)) * np.exp(-t / 0.22)
    r = band(noise(1.3), 70, 600) * np.exp(-t / 0.35) * np.clip(t / 0.02, 0, 1)
    return room(y + 0.35 * r / np.abs(r).max(), 0.9, 0.25, 90, 1800)


def city():
    """Город на закате: ветер на высоте и далёкий гул. 4 с, подложка."""
    L = 4.0
    t = t_(L)
    a = band(noise(L), 120, 900) * (0.6 + 0.4 * np.sin(2 * math.pi * 0.31 * t))
    b = band(noise(L), 45, 180) * 0.8
    return (a + b) * np.clip(t / 0.4, 0, 1) * np.clip((L - t) / 0.5, 0, 1)


def strain():
    """Друг тужится: скрип подошв и поскрипывание под руками, плита ни с места. 1,15 с."""
    L = 1.15
    t = t_(L)
    y = np.zeros_like(t)
    for at, d, f0, f1, g in ((0.02, 0.30, 820, 1060, 0.8), (0.36, 0.20, 1120, 900, 0.5), (0.62, 0.34, 760, 1180, 1.0)):
        q = t_(d)
        grain = 0.5 + 0.5 * np.sign(np.sin(2 * math.pi * np.cumsum(58 + 26 * np.sin(9 * q)) / SR))
        s = gliss(d, f0, f1, ((1, 1), (2, 0.5), (3, 0.35), (4, 0.2))) * (0.35 + 0.65 * grain) * np.sin(math.pi * q / d) ** 0.7
        put(y, s, at, g)
    return band(y, 500, 5200) + 0.10 * band(noise(L), 150, 500) * np.sin(math.pi * t / L)


def dive():
    """Камера ныряет к крохе: воздух поднимается и обрывается у самого пола. 1,0 с."""
    return sweep_noise(1.0, 260, 2600, 1.0, lambda q: q ** 1.4 * np.clip((1 - q) / 0.12, 0, 1))


def puff():
    """Камера/костяшка встала: мягкий выдох пыли."""
    return sweep_noise(0.5, 700, 260, 1.2, lambda q: np.clip(q / 0.05, 0, 1) * (1 - q) ** 2)


def save(path, y):
    y = y - y.mean()
    n = min(240, len(y) // 8)
    y[-n:] *= np.linspace(1, 0, n)
    y = y / np.abs(y).max() * 10 ** (-3 / 20)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((y * 32767).astype("<i2").tobytes())


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for k in range(14):
        save(out / f"domino-tok{k:02d}.wav", room(tok(k), 0.35, 0.08 + 0.008 * k))
    for f in (pull, land, ping, glow, rise, spark, boom, wind, slab, city, strain, dive, puff):
        save(out / f"domino-{f.__name__}.wav", f())
    print(len(list(out.glob("domino-*.wav"))), "звуков в", out)


if __name__ == "__main__":
    main()
