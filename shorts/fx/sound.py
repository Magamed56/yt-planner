#!/usr/bin/env python3
"""Звуки-синтез: короткие акценты без чужих записей (numpy), WAV 48 кГц моно, пик −6 дБ.

    python3 -I shorts/fx/sound.py <папка>                 # все звуки → <папка>/<имя>.wav
    python3 -I shorts/fx/sound.py <папка> whoosh click    # только названные

Что есть (и откуда формула):
  pop     хлопок-«поп» пузырька                      — 03-grapes (исчезающая ягода)
  bell    мягкий удар колокола                        — 03-grapes (часы)
  thud    глухой стук штемпеля по бумаге              — 05-santa-code
  drip    «кап» — капля                               — 06-nose
  whoosh  лёгкий взмах воздуха (наезд, смена плана)   — новый
  click   тихий щелчок появления схемы или ярлыка     — новый

Функции возвращают сигнал (numpy float, −1…1); save_wav() пишет файл. Громкость в ролике задаёт "gain" в настройках
сборщика (обычно −10…−18 дБ); ставь акценты в паузы между словами, не на речь. На слух эти звуки кодом не проверить —
после вставки ролик надо послушать.
"""
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000


def _peak(y, db=-6.0):
    m = float(np.abs(y).max())
    return y if m == 0 else y / m * 10 ** (db / 20)


def save_wav(path, y, sr=SR, peak_db=-6.0):
    """Сигнал → WAV 16 бит моно с пиком peak_db. Возвращает длину в секундах."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    y = _peak(np.asarray(y, dtype=np.float64), peak_db)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((y * 32767).astype("<i2").tobytes())
    return len(y) / sr


def pop(dur=0.16, low=360.0, drop=620.0, sr=SR):
    """Хлопок: короткий тон, быстро падает по высоте (с low + drop до low Гц) и громкости — «поп» пузырька."""
    t = np.arange(int(sr * dur)) / sr
    f = low + drop * np.exp(-t / 0.016)
    ph = 2 * np.pi * np.cumsum(f) / sr
    y = np.sin(ph) + 0.22 * np.sin(2 * ph)
    y *= (1 - np.exp(-t / 0.0015)) * np.exp(-t / 0.028)
    k = int(sr * 0.03)
    y[-k:] *= np.linspace(1, 0, k)
    return _peak(y)


def bell(dur=0.95, f0=392.0, sr=SR):
    """Колокол: основной тон f0 с призвуками (гул, терция, квинта, октава…), каждый затухает по-своему."""
    t = np.arange(int(sr * dur)) / sr
    parts = ((0.5, 0.50, 0.40), (1.0, 1.00, 0.30), (1.19, 0.42, 0.24), (1.5, 0.26, 0.19), (2.0, 0.50, 0.16),
             (2.51, 0.16, 0.10), (3.01, 0.10, 0.08), (4.07, 0.05, 0.05))      # (кратность частоты, громкость, спад в секундах)
    y = sum(a * np.exp(-t / (tau * dur / 0.95)) * np.sin(2 * np.pi * f0 * r * t) for r, a, tau in parts)
    y *= 1 - np.exp(-t / 0.004)
    k = int(sr * min(0.2, dur / 3))
    y[-k:] *= np.linspace(1, 0, k) ** 2
    return _peak(y)


def thud(dur=0.085, high=175.0, low=95.0, knock=0.5, seed=7, sr=SR):
    """Глухой стук: низкий тон (high → low Гц) с быстрым спадом и щелчок удара — шум только в середине спектра, без шипения."""
    t = np.arange(int(sr * dur)) / sr
    body = np.sin(2 * np.pi * (low * t + (high - low) * 0.02 * (1 - np.exp(-t / 0.02)))) * np.exp(-t / 0.022)
    noise = np.random.default_rng(seed).standard_normal(len(t))
    spec = np.fft.rfft(noise)
    freq = np.fft.rfftfreq(len(t), 1 / sr)
    spec[(freq < 350) | (freq > 1800)] = 0
    noise = np.fft.irfft(spec, len(t)) * np.exp(-t / 0.007)
    y = body + knock * noise / np.abs(noise).max()
    y *= np.minimum(t / 0.0015, 1.0) * np.minimum((dur - t) / 0.012, 1.0)
    return _peak(y)


def _blip(f0, f1, dur, tau, attack=0.003, sr=SR):
    t = np.arange(int(dur * sr)) / sr
    ph = 2 * np.pi * np.cumsum(f0 * (f1 / f0) ** (t / dur)) / sr          # плавный подъём тона
    env = np.minimum(t / attack, 1.0) ** 2 * np.exp(-t / tau) * np.minimum((dur - t) / 0.008, 1.0)
    return (np.sin(ph) + 0.08 * np.sin(2 * ph)) * env


def drip(dur=0.17, f0=620.0, f1=1500.0, sr=SR):
    """Капля: тон поднимается с f0 до f1 Гц за 85 мс и быстро гаснет (пузырёк воздуха в воде), через 60 мс — тихий второй всплеск."""
    y = np.zeros(int(dur * sr))
    a = _blip(f0, f1, 0.085, 0.026, sr=sr)
    b = _blip(f0 * 1350 / 620, f1 * 1.5, 0.045, 0.012, sr=sr) * 0.32
    y[:len(a)] += a[:len(y)]
    i = int(0.060 * sr)
    y[i:i + len(b)] += b[:max(len(y) - i, 0)]
    return _peak(y)


def whoosh(dur=0.32, low=500.0, high=2600.0, rise=0.45, seed=3, sr=SR):
    """Взмах воздуха: шум, пропущенный через полосу, которая плавно поднимается (low → high Гц) и опускается обратно;
    громкость нарастает и спадает горбом. rise — где вершина (доля длины): меньше — резче начало."""
    n = int(sr * dur)
    t = np.arange(n) / n
    noise = np.random.default_rng(seed).standard_normal(n)
    bump = np.where(t < rise, t / rise, (1 - t) / (1 - rise))
    bump = np.clip(bump, 0, 1) ** 1.6
    cut = low * (high / low) ** bump                                   # середина полосы по времени
    f = 2 * np.sin(np.pi * np.minimum(cut, sr / 6.5) / sr)
    q = 0.55                                                           # широкая полоса — мягкий «воздух», без свиста
    lp = bp = 0.0
    out = np.empty(n)
    for i in range(n):                                                 # фильтр с переменной частотой, отсчёт за отсчётом
        lp += f[i] * bp
        hp = noise[i] - lp - q * bp
        bp += f[i] * hp
        out[i] = bp
    env = np.sin(np.pi * np.clip(t, 0, 1)) ** 2 * (0.35 + 0.65 * bump)
    return _peak(out * env)


def click(dur=0.045, freq=1900.0, seed=5, sr=SR):
    """Тихий щелчок: очень короткий мягкий тон freq Гц и крошечный шумовой «тик» в самом начале."""
    t = np.arange(int(sr * dur)) / sr
    tone = np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.007) + 0.35 * np.sin(2 * np.pi * freq * 1.5 * t) * np.exp(-t / 0.004)
    tick = np.random.default_rng(seed).standard_normal(len(t)) * np.exp(-t / 0.0012) * 0.5
    y = (tone + tick) * np.minimum(t / 0.0006, 1.0) * np.minimum((dur - t) / 0.008, 1.0)
    return _peak(y)


SOUNDS = {"pop": pop, "bell": bell, "thud": thud, "drip": drip, "whoosh": whoosh, "click": click}


def main(argv):
    if not argv:
        sys.exit(__doc__)
    folder, names = Path(argv[0]), argv[1:] or list(SOUNDS)
    for name in names:
        if name not in SOUNDS:
            sys.exit(f"не знаю звук «{name}»; есть: {' '.join(SOUNDS)}")
        print(f"{name}.wav: {save_wav(folder / f'{name}.wav', SOUNDS[name]()):.3f} с")


if __name__ == "__main__":
    main(sys.argv[1:])
