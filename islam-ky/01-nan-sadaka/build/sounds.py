#!/usr/bin/env python3
"""Естественные звуки выпуска одной дорожкой на всю длину — без музыки и без «эффектов».

    python3 -I build/sounds.py <папка сборки>      # читает ep/build/times.json, пишет ep/audio/sfx/nature.wav

Пекарня (гул печи, потрескивание, корочка), улица после салавата (воздух и шаги в такт картинке), дом (тихий воздух, ткань и посуда).
Под салаватом всё приглушено почти до нуля (HUSH), под хадисом — ровный тихий фон без единого акцента. Времена — от сцен.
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


def clink(t, level, f=2350):
    """Пиалу тихо поставили на скатерть: короткий фарфоровый звон, приглушённый тканью."""
    n = int(0.35 * SR)
    x = np.arange(n) / SR
    y = sum(g * np.sin(2 * np.pi * f * k * x) * np.exp(-x / d) for g, k, d in ((1, 1, .045), (.6, 1.62, .030), (.35, 2.41, .018))) * np.clip(x / 0.002, 0, 1)
    y += 0.5 * band(n, 90, 420) * np.exp(-x / 0.022)
    buf = np.zeros(N)
    put(buf, t, y / np.abs(y).max(), db(level))
    return buf


mix = np.zeros(N)
end = T["frames"] / FPS
oven0, crust0, answer0, town0, walk0, door0, joy0, street0 = (S[k][0] for k in ("oven", "crust", "answer", "town", "walk", "door", "joy", "street"))
(q0, q1), (h0, h1) = T["quiet"], T["hadith"]
# пекарня: тихий воздух и печь, в самой печи чуть громче
bakery = span(0, town0, 0.1, 0.5)
near = span(oven0 + 0.30, crust0, 0.45, 0.25)
mix += band(N, 90, 900, -0.8) * bakery * db(-45)
mix += band(N, 70, 420, -0.5) * slow(N, 9, 0.45) * (bakery * (1 - 0.4 * span(crust0, answer0)) * db(-38) + near * db(-37))
mix += crackle(0, town0, 7, -33) + crackle(oven0 + 0.25, crust0 + 0.05, 26, -27)
mix += crackle(crust0 + 0.1, answer0 - 0.1, 11, -33, 2600, 9000)                       # горячая корочка
mix += rustle(S["answer"][2]["here"] + answer0 - 0.15, 0.55, -34)                       # хлеб в пакете приподняли
# улица: воздух; шаги — ровно когда нога касается земли в draw.Walk, и только до первого слова хадиса
mix += band(N, 120, 1500, -0.9) * slow(N, 1.3, 0.75) * span(town0, door0 + 0.25, 0.8, 0.5) * db(-38)
STEP = 0.54
for k in range(12):
    for at, level in ((k * STEP, -25), ((k * np.pi - 1.35) / (0.97 * np.pi) * STEP, -29)):
        if walk0 + 0.15 < walk0 + at < h0 - 0.12:
            mix += step(walk0 + at, level + rng.uniform(-1.5, 1))
# концовка: та же улица, Тим идёт один — шаги до его слов и в самом конце
mix += band(N, 120, 1500, -0.9) * slow(N, 1.3, 0.75) * span(street0 - 0.1, end, 0.5, 0.7) * db(-38)
for k in range(12):
    at = street0 + 0.12 + k * STEP
    if at < end - 0.35:
        mix += step(at, (-25 if at < street0 + S["street"][2]["say"] - 0.1 else -33) + rng.uniform(-1.5, 1))
# дом: ровный воздух; после хадиса, в тишине до следующей фразы, — ткань, хруст разломанной лепёшки, пиала
mix += band(N, 90, 900, -0.8) * slow(N, 0.9, 0.85) * span(door0 + 0.25, street0 + 0.2, 0.5, 0.5) * db(-38.5)
say = joy0 + S["joy"][2]["bread"]                              # слово «Нанды»
mix += rustle(h1 + 0.22, 0.45, -35, 700, 3500) + crackle(h1 + 0.40, h1 + 0.75, 22, -33, 1800, 7000)
mix += clink(min(h1 + 1.05, say - 0.45), -36)
# под салаватом — почти ноль
t = np.arange(N) / SR
duck = np.clip((t - (q0 - 0.25)) / 0.35, 0, 1) * np.clip((q1 + 0.25 - t) / 0.25, 0, 1)
mix *= 10 ** (HUSH * duck / 20)
e = int(0.05 * SR)
mix[:e] *= np.linspace(0, 1, e)
(OUT / "audio/sfx").mkdir(parents=True, exist_ok=True)
with wave.open(str(OUT / "audio/sfx/nature.wav"), "wb") as w:
    w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
    w.writeframes((np.clip(mix, -0.9, 0.9) * 32767).astype("<i2").tobytes())
rms = lambda a, b: 20 * np.log10(max(np.sqrt(np.mean(mix[int(a * SR):int(b * SR)] ** 2)), 1e-9))      # noqa: E731
print(f"фон, дБ: пекарня {rms(0, q0 - 0.3):.0f}, салават {rms(q0 + 0.15, q1 - 0.05):.0f}, улица с шагами {rms(q1 + 0.3, h0 - 0.05):.0f}, хадис {rms(h0, h1):.0f}, дом {rms(say, end - 0.3):.0f}")
