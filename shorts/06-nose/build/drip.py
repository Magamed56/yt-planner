#!/usr/bin/env python3
"""Тихая «кап» — звук капли, синтез без сторонних файлов (numpy): shorts/06-nose/overlays/drip.wav.

    python3 -I shorts/06-nose/build/drip.py

Основной тон поднимается с 620 до 1500 Гц за 70 мс и быстро затухает (так звучит пузырёк воздуха в воде),
через 60 мс — короткий и более тихий второй всплеск. Длина 0,17 с, моно 48 кГц, пик −6 дБ.
В ролик ставится через "sfx" настроек с большим ослаблением ("gain": −16) и только в паузах между словами.
"""
import wave
from pathlib import Path

import numpy as np

EP = Path(__file__).resolve().parent.parent
SR = 48000


def blip(f0, f1, dur, tau, attack=0.003):
    t = np.arange(int(dur * SR)) / SR
    f = f0 * (f1 / f0) ** (t / dur)                      # плавный подъём тона
    ph = 2 * np.pi * np.cumsum(f) / SR
    env = np.minimum(t / attack, 1.0) ** 2 * np.exp(-t / tau)
    env *= np.minimum((dur - t) / 0.008, 1.0)            # без щелчка в конце
    return (np.sin(ph) + 0.08 * np.sin(2 * ph)) * env


out = np.zeros(int(0.17 * SR))
a = blip(620, 1500, 0.085, 0.026)
b = blip(1350, 2250, 0.045, 0.012) * 0.32
out[:len(a)] += a
i = int(0.060 * SR)
out[i:i + len(b)] += b
out *= 10 ** (-6 / 20) / np.abs(out).max()
target = EP / "overlays" / "drip.wav"
target.parent.mkdir(exist_ok=True)
with wave.open(str(target), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((out * 32767).astype("<i2").tobytes())
print(f"{target.relative_to(EP)}: {len(out) / SR:.2f} с, пик {20 * np.log10(np.abs(out).max()):.1f} дБ")
