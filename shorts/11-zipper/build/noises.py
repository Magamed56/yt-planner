#!/usr/bin/env python3
"""Звуки выпуска: «вжик» собран из щелчков отдельных зубчиков — каждый щелчок стоит там, где зубчик на экране садится на место.

Запускает draw.py (sounds). На каждый клип — одна дорожка той же длины: audio/sfx/zipper-<клип><суффикс>.wav. Громкости внутри
дорожки уже разложены; где в это время звучит голос (поле speech из times.py), дорожка приглушена на DUCK дБ.
Всё синтезировано здесь (numpy), записей нет. На слух кодом не проверить.
"""
import math

import numpy as np

SR = 48000
DUCK = -13.0
DUCK_BY = {"hook": -7.0}                        # под вопросом «вжик» слышнее: это первая секунда ролика


def band(n, lo, hi, seed, slope=0.0):
    r = np.random.default_rng(seed).standard_normal(n)
    s = np.fft.rfft(r)
    f = np.fft.rfftfreq(n, 1 / SR)
    g = 1 / (1 + (lo / np.maximum(f, 1)) ** 6) / (1 + (f / hi) ** 6) * (np.maximum(f, 50) / 1000) ** slope
    y = np.fft.irfft(s * g, n)
    return y / max(np.abs(y).max(), 1e-9)


def tooth(k, bright=1.0, long=1.0):
    """Щелчок одного латунного зубчика: несколько коротких звонких мод и тик удара."""
    r = np.random.default_rng(1000 + k % 24)
    t = np.arange(int(SR * 0.045 * long)) / SR
    y = np.zeros(len(t))
    for f, a, tau in ((1480, 0.7, 0.0045), (2630, 1.0, 0.0038), (4150, 0.8 * bright, 0.0026), (6400, 0.6 * bright, 0.0016)):
        y += a * np.sin(2 * math.pi * f * r.uniform(0.965, 1.035) * t + r.uniform(0, 6.28)) * np.exp(-t / (tau * long))
    y += 0.9 * r.standard_normal(len(t)) * np.exp(-t / 0.0007)
    y *= np.minimum(t / 0.0002, 1)
    return y / np.abs(y).max()


TEETH = {}


def put(y, at, x, gain):
    i = int(round(at * SR))
    if i < 0:
        x, i = x[-i:], 0
    n = min(len(x), len(y) - i)
    if n > 0:
        y[i:i + n] += x[:n] * gain


def clicks(y, ts, gain, bright=1.0):
    """Щелчки по моментам ts: чем чаще, тем тише каждый (иначе «вжик» громче одиночного щелчка в разы)."""
    ts = np.asarray(ts, float)
    for i, t in enumerate(ts):
        gap = min(ts[i] - ts[i - 1] if i else 1, ts[i + 1] - t if i + 1 < len(ts) else 1)
        g = min(1.0, (gap / 0.055) ** 0.42)
        k = (i * 7) % 24
        if (k, bright) not in TEETH:
            TEETH[k, bright] = tooth(k, bright)
        put(y, t, TEETH[k, bright], gain * g * (0.85 + 0.3 * ((i * 37) % 10) / 10))


def zipped(y, pos, t0, t1, count, gain, hiss=0.35):
    """Рывок бегунка: pos(t) 0…1 — где он; count — сколько зубчиков на всём пути. Щелчки по пути, шорох тесьмы — по скорости."""
    ts = np.arange(t0, t1, 1 / 4000)
    v = np.maximum.accumulate(np.array([pos(t) for t in ts])) if pos(t1) >= pos(t0) else -np.minimum.accumulate(np.array([pos(t) for t in ts]))
    k = np.floor(v * count)
    clicks(y, ts[1:][np.diff(k) != 0], gain, 1.15)
    sp = np.abs(np.gradient(v, ts))
    sp = np.interp(np.arange(len(y)) / SR, ts, sp / max(sp.max(), 1e-6), 0, 0)
    y += band(len(y), 1600, 7800, 5) * sp ** 1.2 * gain * hiss


def whoosh(dur, lo, hi, seed=3, rise=0.5):
    n = int(SR * dur)
    t = np.arange(n) / n
    b = np.where(t < rise, t / rise, (1 - t) / (1 - rise)) ** 1.5
    a, c = band(n, lo, lo * 2.2, seed, -0.3), band(n, hi * 0.5, hi, seed + 1, -0.3)
    y = (a * (1 - b) + c * b) * np.sin(math.pi * t) ** 2
    return y / np.abs(y).max()


def clunk(seed=1, low=150.0, dur=0.22):
    """Ряд упёрся в ряд: глухой удар и дребезг нескольких зубчиков."""
    y = np.zeros(int(SR * dur))
    t = np.arange(len(y)) / SR
    y += np.sin(2 * math.pi * (low * t + 60 * 0.02 * (1 - np.exp(-t / 0.02)))) * np.exp(-t / 0.045) * np.minimum(t / 0.001, 1)
    r = np.random.default_rng(seed)
    for i in range(7):
        put(y, abs(r.normal(0, 0.007)) + 0.011 * i * r.uniform(0.3, 1), tooth(int(r.integers(24)), 0.8, 1.3), 0.75 * math.exp(-i / 3))
    return y / np.abs(y).max()


def snap(seed=2):
    """Сел на место: два быстрых звонких щелчка."""
    y = np.zeros(int(SR * 0.14))
    put(y, 0.0, tooth(seed, 1.0, 1.5), 0.7)
    put(y, 0.022, tooth(seed + 5, 1.3, 2.2), 1.0)
    t = np.arange(len(y)) / SR
    y += 0.35 * np.sin(2 * math.pi * 210 * t) * np.exp(-t / 0.018)
    return y / np.abs(y).max()


def ting(f=1560.0, dur=0.5):
    """Тихая латунная нотка — акцент."""
    t = np.arange(int(SR * dur)) / SR
    y = sum(a * np.sin(2 * math.pi * f * m * t) * np.exp(-t / q) for m, a, q in ((1, 1, 0.11), (2.76, 0.4, 0.05), (5.4, 0.18, 0.02)))
    y *= np.minimum(t / 0.0015, 1) * np.minimum((dur - t) / 0.1, 1)
    return y / np.abs(y).max()


def nope(f=196.0):
    """Глухое «м-м»: не лезет."""
    y = np.zeros(int(SR * 0.30))
    for at, k in ((0.0, 1.0), (0.14, 0.84)):
        t = np.arange(int(SR * 0.11)) / SR
        x = np.tanh(2.2 * np.sin(2 * math.pi * f * k * t)) * np.minimum(t / 0.006, 1) * np.minimum((0.11 - t) / 0.03, 1)
        put(y, at, x, 1.0)
    s = np.fft.rfft(y)
    fr = np.fft.rfftfreq(len(y), 1 / SR)
    y = np.fft.irfft(s / (1 + (fr / 1100) ** 4), len(y))
    return y / np.abs(y).max()


def creak(dur=0.45, seed=4):
    """Ткань натянулась: скрип из частых мелких рывков."""
    n = int(SR * dur)
    t = np.arange(n) / SR
    r = np.random.default_rng(seed)
    y = band(n, 260, 1500, seed) * (0.3 + 0.7 * np.abs(np.sin(2 * math.pi * 23 * t + 3 * np.sin(9 * t)))) ** 3
    for _ in range(22):
        a = r.uniform(0, dur * 0.8)
        put(y, a, band(int(SR * 0.012), 500, 2600, int(r.integers(999))) * np.hanning(int(SR * 0.012)), r.uniform(0.2, 0.6))
    return y / np.abs(y).max() * np.sin(math.pi * np.clip(t / dur, 0, 1)) ** 0.7


def chomp(seed=1, f=300.0):
    """«Ням»: короткий всхлип ткани в бегунке и глухой «ам»."""
    n = int(SR * 0.19)
    t = np.arange(n) / SR
    ph = 2 * math.pi * np.cumsum(f * 0.55 + f * 0.75 * np.exp(-((t - 0.05) / 0.035) ** 2)) / SR
    y = (np.sin(ph) + 0.35 * np.sin(2 * ph)) * np.exp(-((t - 0.06) / 0.04) ** 2)
    y += 0.55 * band(n, 500, 3000, seed) * np.exp(-((t - 0.035) / 0.022) ** 2)
    return y / np.abs(y).max()


def gulp():
    """«Гульк» — проглотила."""
    t = np.arange(int(SR * 0.24)) / SR
    f = 150 + 330 * np.clip(t / 0.10, 0, 1) ** 2 - 210 * np.clip((t - 0.11) / 0.1, 0, 1)
    y = np.sin(2 * math.pi * np.cumsum(f) / SR) * (np.exp(-((t - 0.045) / 0.028) ** 2) * 0.8 + np.exp(-((t - 0.125) / 0.03) ** 2))
    return y / np.abs(y).max()


def slurp(dur=0.24):
    """Нитка втягивается: короткий свист вверх."""
    t = np.arange(int(SR * dur)) / SR
    f = 420 * (1900 / 420) ** (t / dur) ** 1.6
    y = (np.sin(2 * math.pi * np.cumsum(f) / SR) * 0.7 + 0.5 * band(len(t), 900, 5200, 8)) * np.sin(math.pi * t / dur) ** 0.8 * (0.5 + 0.5 * np.abs(np.sin(2 * math.pi * 31 * t)))
    return y / np.abs(y).max()


def poof():
    n = int(SR * 0.35)
    t = np.arange(n) / SR
    y = band(n, 120, 900, 6, -0.6) * np.exp(-t / 0.07) * np.minimum(t / 0.004, 1)
    return y / np.abs(y).max()


def make(D, out, suffix):
    """Дорожки всех клипов — из тех же функций движения, что и картинка."""
    from fx import sound
    P, done = D.P, []
    tracks = {c: np.zeros(int(SR * (p["sec"] + 0.25))) for c, p in P.items()}

    p, y = P["hook"], tracks["hook"]
    zipped(y, lambda t: D.pull_u(t, p["zip"]), p["zip"], p["zip"] + D.PULL, 62, 0.62)
    put(y, p["run"] - 0.20, whoosh(0.42, 350, 2600), 0.28)
    ph, cy = D.run_motion(p)
    zipped(y, lambda t: (cy(p["run"]) - cy(t)) / (cy(p["run"]) - cy(p["sec"] + 0.2)), p["run"], p["sec"] + 0.2, 44, 0.42, 0.25)   # зубчики мелькают мимо камеры

    p, y = P["zip"], tracks["zip"]
    zipped(y, lambda t: D.pull_u(t, p["zip"]), p["zip"], p["zip"] + D.PULL, 62, 0.70)
    zipped(y, lambda t: 1 - D.ease((t - p["back"]) / 0.36), p["back"], p["back"] + 0.36, 62, 0.34)
    for i, t in enumerate(np.arange(0.18, max(p["zip"] - 0.3, 0.2), 0.325)):                     # пробует бегунок туда-сюда
        clicks(y, [t, t + 0.04, t + 0.075], 0.09)
    q = np.linspace(p["slow"], p["dive"], 6)[1:]
    clicks(y, q, 0.20, 0.7)
    put(y, p["dive"] - 0.05, whoosh(max(0.45 * (p["sec"] - p["dive"]) + 0.25, 0.4), 160, 1500, 9, 0.7), 0.34)

    p, y = P["pair"], tracks["pair"]
    put(y, 0.0, whoosh(0.36, 300, 1800, 11, 0.35), 0.16)
    put(y, p["bump"], ting(1320), 0.13)
    put(y, p["other"], whoosh(0.36, 300, 1800, 12, 0.35), 0.16)
    put(y, p["dent"], ting(990), 0.13)
    put(y, D.pair_click(p), snap(3), 0.62)

    p, y = P["jam"], tracks["jam"]
    for i, h in enumerate(p["hits"]):
        put(y, h, clunk(1 + i, 150 - 14 * i), 0.60)
    put(y, p["narrow"] + 0.62, nope(), 0.20)

    p, y = P["slider"], tracks["slider"]
    ph, _ = D.slider_motion(p)
    ts, v = D.crossings(ph, 0.02, p["sec"] + 0.15, D.SEAT)
    c0 = D.click_time(p)
    put(y, 0.0, whoosh(0.34, 300, 2200, 13, 0.3), 0.26)
    clicks(y, [t for t in ts if abs(t - c0) > 0.08], 0.26, 0.85)
    put(y, p["bend"] - 0.28, whoosh(0.5, 900, 5200, 14, 0.4), 0.12)
    put(y, c0, snap(4), 0.50)
    put(y, p["trap"], clunk(5, 120, 0.16), 0.26)

    p, y = P["tug"], tracks["tug"]
    put(y, p["pull"] - 0.02, creak(max(p["hold"] - p["pull"], 0.3)), 0.24)
    put(y, p["hold"], clunk(8, 105, 0.26), 0.58)

    p, y = P["unzip"], tracks["unzip"]
    ph, _ = D.unzip_motion(p)
    ts, v = D.crossings(ph, 0.02, p["sec"] + 0.15, D.SEAT)
    clicks(y, ts, 0.34, 0.9)
    put(y, p["wedge"], ting(1180), 0.12)

    p, y = P["scarf"], tracks["scarf"]
    for i, e in enumerate(p["eat"]):
        put(y, e - 0.02, chomp(20 + i, 300 - 22 * i), 0.36)
        clicks(y, e + np.linspace(0, 0.15, 6 + i), 0.20)
    zipped(y, lambda t: D.ease((t - p["gone"] + 0.12) / 0.36), p["gone"] - 0.12, p["gone"] + 0.24, 52, 0.62)
    put(y, p["gone"] + 0.10, poof(), 0.42)
    put(y, p["gone"] + 0.30, gulp(), 0.42)

    p, y = P["final"], tracks["final"]
    put(y, p["slurp"], slurp(), 0.36)
    put(y, p["slurp"] + 0.24, gulp(), 0.24)
    yo = D.open_motion(p)
    e = p["sec"] - 1 / D.FPS
    zipped(y, lambda t: (yo(t) - yo(p["open"])) / (yo(e) - yo(p["open"])), p["open"], e, 58, 0.55)

    for c, y in tracks.items():
        t = np.arange(len(y)) / SR
        g = np.zeros(len(y))
        for a, b in P[c].get("speech", []):                                 # голос звучит — дорожка уходит вниз
            g = np.maximum(g, np.clip((t - a + 0.05) / 0.05, 0, 1) * np.clip((b + 0.07 - t) / 0.07, 0, 1))
        y *= 10 ** (DUCK_BY.get(c, DUCK) * g / 20)
        y[-int(SR * 0.04):] *= np.linspace(1, 0, int(SR * 0.04))
        m = max(float(np.abs(y).max()), 1e-6)
        name = f"zipper-{c}{suffix}.wav"
        sound.save_wav(out / name, y, peak_db=20 * math.log10(min(m, 0.9)))
        done.append(f"{name} {len(y) / SR:.2f} с, пик {20 * math.log10(m):.0f} дБ")
    return done
