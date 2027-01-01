#!/usr/bin/env python3
"""Голос-заглушка: шум в темпе кыргызской речи вместо озвучки — только чтобы проверить сборку.

    python3 -I build/stub.py <папка>

Кладёт туда ky-nan-sadaka-main.wav, ky-nan-sadaka-second.wav (те же абзацы и в том же порядке, что придут из озвучки, вместе
с запасными вариантами) и words.json — «распознанные» слова с ошибками времени до 0,08 с, как у настоящего распознавания.
"""
import json
import re
import sys
import wave
from pathlib import Path

import numpy as np

SR = 24000
EP = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
S = json.loads((EP / "script.json").read_text(encoding="utf-8"))
rng = np.random.default_rng(7)
BASE = {"main": 118.0, "second": 205.0}
SLOW = {"саллаллаху", "алейхи", "ва", "саллям", "саллам"}


def syllable(dur, f0, kind):
    t = np.arange(int(SR * dur)) / SR
    ph = 2 * np.pi * np.cumsum(f0 * (1 + 0.04 * np.sin(2 * np.pi * 2.1 * t))) / SR
    form = {0: (700, 1200), 1: (420, 2000), 2: (480, 900)}[kind]
    y = sum(np.sin(k * ph) / k * sum(np.exp(-((k * f0 - f) / 190) ** 2) for f in form) for k in range(1, 22))
    y = y / max(np.abs(y).max(), 1e-6) + 0.10 * rng.standard_normal(len(t))
    return y * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.7


def take(who):
    y, words, t = [np.zeros(int(SR * 0.35))], [], 0.35
    lines = [s["text"] for s in S["scenes"] + S.get("variants", []) if s["speaker"] == who]
    for text in lines:
        for w in text.split():
            clean = re.sub(r"[^\w-]", "", w.lower())
            n = max(len(re.findall(r"[аеёиоуыэюяөү]", clean)), 1)
            per = (0.235 if clean in SLOW else 0.185 if who == "main" else 0.165) * rng.uniform(0.92, 1.1)
            words.append([round(float(t + rng.uniform(-0.08, 0.08)), 2), clean])
            for i in range(n):
                f0 = BASE[who] * (1.12 - 0.02 * i) * rng.uniform(0.96, 1.05)
                y.append(syllable(per, f0, int(rng.integers(3))) * rng.uniform(0.55, 1.0) * 0.45)
                t += len(y[-1]) / SR
            gap = {",": 0.20, ".": 0.50, "!": 0.45, "?": 0.45}.get(w[-1], 0.012)
            y.append(np.zeros(int(SR * gap)))
            t += len(y[-1]) / SR
        y.append(np.zeros(int(SR * 0.65)))
        t += len(y[-1]) / SR
    y = np.concatenate(y)
    with wave.open(str(OUT / f"ky-nan-sadaka-{who}.wav"), "wb") as f:
        f.setnchannels(1), f.setsampwidth(2), f.setframerate(SR)
        f.writeframes((y * 20000).astype("<i2").tobytes())
    return {"file": f"ky-nan-sadaka-{who}.wav", "seconds": round(len(y) / SR, 2), "words": words}


(OUT / "words.json").write_text(json.dumps({w: take(w) for w in ("main", "second")}, ensure_ascii=False, indent=1), encoding="utf-8")
print("заглушка готова:", OUT)
