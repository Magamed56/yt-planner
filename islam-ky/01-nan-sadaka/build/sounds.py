#!/usr/bin/env python3
"""Естественные звуки выпуска одной дорожкой на всю длину — без музыки и без «эффектов».

    python3 -I build/sounds.py <папка сборки>      # читает ep/build/times.json, пишет ep/audio/sfx/nature.wav

Печь (гул и потрескивание), корочка, шуршание пакета, шаги, хлеб на скатерть, чай в пиалу. От начала салавата до конца хадиса
всё приглушено почти до нуля (HUSH), акцентов там нет. Времена — от сцен, секунд здесь нет.
"""
import json
import sys
import wave
from pathlib import Path

import numpy as np

SR, HUSH = 48000, -27.0
OUT = Path(sys.argv[1]) / "ep"
T = json.loads((OUT / "build/times.json").read_text(encoding="utf-8"))
FPS, N = T["fps"], round(T["frames"] / T["fps"] * SR)
rng = np.random.default_rng(55)
db = lambda x: 10 ** (x / 20)      # noqa: E731
S = {k: (v["f0"] / FPS, v["f1"] / FPS, v["ev"]) for k, v in T["scenes"].items()}


def band(n, lo, hi, tilt=0.0):
    """Шум в полосе lo…hi Гц; tilt — наклон спектра (−1 — «розовее»). Громкость RMS = 1."""
    f = np.fft.rfftfreq(n, 1 / SR)
    g = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4) * np.maximum(f / 1000, 0.02) ** tilt
    y = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * g, n)
    return y / max(np.sqrt(np.mean(y ** 2)), 1e-9)


def slow(n, rate, lo=0.0):
    """Плавное случайное дыхание громкости lo…1."""
    k = rng.random(int(n / SR * rate) + 4)
    return lo + (1 - lo) * np.interp(np.arange(n) / SR * rate, np.arange(len(k)), k)


def span(t0, t1, fin=0.15, fout=0.3):
    """Огибающая на всю длину: вход, держим, выход."""
    t = np.arange(N) / SR
    return np.clip((t - t0) / fin + 0.5, 0, 1) * np.clip((t1 - t) / fout + 0.5, 0, 1)


def put(buf, t, y, g=1.0):
    i = round(t * SR)
    if i < 0:
        y, i = y[-i:], 0
    m = min(len(y), N - i)
    if m > 0:
        buf[i:i + m] += y[:m] * g


def crackle(t0, t1, per_s, level, lo=900, hi=6500):
    """Потрескивание дров: редкие короткие щелчки разной силы."""
    buf = np.zeros(N)
    for t in np.sort(rng.uniform(t0, t1, rng.poisson(max(t1 - t0, 0) * per_s))):
        d = rng.uniform(0.003, 0.014)
        n = int(d * 6 * SR)
        y = band(n, lo * rng.uniform(0.7, 1.5), hi * rng.uniform(0.6, 1.2)) * np.exp(-np.arange(n) / SR / d)
        put(buf, t, y / np.abs(y).max(), db(level) * rng.uniform(0.15, 1.0) ** 1.7)
    return buf


def rustle(t, dur, level, lo=1500, hi=7500):
    """Шуршание бумаги или ткани."""
    buf = np.zeros(N)
    n = int(dur * SR)
    y = band(n, lo, hi, -0.4) * slow(n, 38, 0.05) ** 2 * np.sin(np.pi * np.linspace(0, 1, n)) ** 0.8
    put(buf, t, y / np.abs(y).max(), db(level))
    return buf


def step(t, level):
    """Мягкий шаг по утренней дороге: глухой удар подошвы и чуть песка."""
    buf = np.zeros(N)
    n = int(0.20 * SR)
    x = np.arange(n) / SR
    thump = band(n, 55, 190) * np.exp(-x / 0.030)
    grit = band(n, 1200, 5200, -0.3) * np.clip(x / 0.012, 0, 1) * np.exp(-x / 0.045)
    put(buf, t, thump / np.abs(thump).max() + 0.30 * grit / np.abs(grit).max(), db(level))
    return buf


mix = np.zeros(N)
hook0, oven0, crust0, answer0, friend0, town0 = (S[k][0] for k in ("hook", "oven", "crust", "answer", "friend", "town"))
# пекарня: тихий воздух, печь вдали, в самой печи — громче
mix += band(N, 90, 900, -0.8) * span(0, town0, 0.1, 0.5) * db(-52)
far, near = span(0, town0, 0.1, 0.5) * (1 - 0.7 * span(crust0, answer0)), span(oven0 + 0.30, crust0, 0.45, 0.25)
roar = band(N, 70, 420, -0.5) * slow(N, 9, 0.45)
mix += roar * (far * db(-47) + near * db(-33))
mix += crackle(0, town0, 7, -31) + crackle(oven0 + 0.25, crust0 + 0.05, 30, -22)
mix += crackle(crust0 + 0.1, answer0 - 0.1, 11, -30, 2600, 9000)                       # горячая корочка
mix += rustle(S["answer"][2]["here"] + answer0 - 0.15, 0.55, -29)                       # хлеб в пакете приподняли
# улица: воздух и шаги (под салаватом шагов нет, под хадисом — почти не слышны)
out0, out1 = town0, S["door"][0]
mix += band(N, 120, 1500, -0.9) * slow(N, 1.3, 0.5) * span(out0, out1, 0.8, 0.4) * db(-40)
for name, step_s, shift in (("walk", 0.54, 0.0), ("hands", 0.54, 0.34)):
    t0, t1, _ = S[name]
    for i in range(int((t1 - t0) / step_s) + 1):
        if t0 + i * step_s + shift < t1:
            mix += step(t0 + i * step_s + shift, -21 + rng.uniform(-2, 1))
# дом: шаг по половику, хлеб на скатерть
door0, table0 = S["door"][0], S["table"][0]
home1 = T["frames"] / FPS
mix += band(N, 90, 700, -0.8) * span(door0, home1, 0.4, 0.5) * db(-51)
mix += rustle(door0 + S["door"][2]["spend"], 0.45, -30)
land = table0 + S["table"][2]["down"] + 0.80
soft = band(int(0.25 * SR), 60, 260) * np.exp(-np.arange(int(0.25 * SR)) / SR / 0.040)
put(mix, land, soft / np.abs(soft).max(), db(-17))
mix += rustle(land - 0.02, 0.30, -32, 700, 3500)
# чай: струя и бульканье, тон чуть растёт вместе с уровнем
tea0, tea1, _ = S["tea"]
n = int((tea1 - tea0 + 0.35) * SR)
x = np.arange(n) / SR
pour = band(n, 900, 5200, -0.5) * slow(n, 30, 0.55) * 0.5
for _ in range(int(n / SR * 42)):
    at, d = rng.uniform(0, n / SR - 0.06), rng.uniform(0.008, 0.026)
    m = int(d * 4 * SR)
    y = np.arange(m) / SR
    f = rng.uniform(430, 1050) * (1 + 0.25 * at / (n / SR))
    b = np.sin(2 * np.pi * f * y * (1 + 5 * y)) * np.exp(-y / d) * np.clip(y / 0.002, 0, 1)
    pour[int(at * SR):int(at * SR) + m] += b[:len(pour) - int(at * SR)] * rng.uniform(0.3, 1.3)
pour *= np.clip(x / 0.12, 0, 1) * np.clip((n / SR - x) / 0.40, 0, 1)
put(mix, tea0 - 0.02, pour / np.sqrt(np.mean(pour ** 2)), db(-34))
mix += rustle(S["final"][0] + S["final"][2]["allah"] - 0.1, 0.5, -39, 500, 3000)        # рука на груди
# под салаватом и хадисом — почти ноль
q0, q1 = T["quiet"]
t = np.arange(N) / SR
duck = np.clip((t - (q0 - 0.25)) / 0.35, 0, 1) * np.clip((q1 + 0.20 - t) / 0.30, 0, 1)
mix *= 10 ** (HUSH * duck / 20)
e = int(0.05 * SR)
mix[:e] *= np.linspace(0, 1, e)
(OUT / "audio/sfx").mkdir(parents=True, exist_ok=True)
with wave.open(str(OUT / "audio/sfx/nature.wav"), "wb") as w:
    w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
    w.writeframes((np.clip(mix, -0.9, 0.9) * 32767).astype("<i2").tobytes())
rms = lambda a, b: 20 * np.log10(max(np.sqrt(np.mean(mix[int(a * SR):int(b * SR)] ** 2)), 1e-9))      # noqa: E731
print(f"звуки: до салавата {rms(0, q0 - 0.3):.0f} дБ, под салаватом и хадисом {rms(q0 + 0.15, q1 - 0.15):.0f} дБ, чай {rms(tea0 + 0.15, tea1):.0f} дБ")
