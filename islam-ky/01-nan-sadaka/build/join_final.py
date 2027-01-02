#!/usr/bin/env python3
"""Голос выпуска + реплики новой концовки → одна папка для make.py.

    python3 -I build/join_final.py <папка с голосом v2> <папка с ky-nan-final-*.wav и words.json> <новая папка>

Берёт у Тима второй дубль, у Арди первый (после него во втором дубле лишний вдох). Голос не меняется, только громкость
реплик подводится к громкости выпуска. Времена слов переносятся из words.json обеих папок."""
import json
import sys
import wave
from pathlib import Path

import numpy as np

A, B, OUT = map(Path, sys.argv[1:4])
OUT.mkdir(parents=True, exist_ok=True)
TAKE = {"main": (0.0, 2.1), "second": (2.0, 99.0)}


def read(p):
    with wave.open(str(p)) as w:
        return w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32)


def level(x, sr):
    b = sr // 50
    e = (x[:len(x) // b * b].reshape(-1, b) ** 2).mean(1)
    return 10 * np.log10(e[e > e.max() * 0.01].mean())


old, new = (json.loads((d / "words.json").read_text(encoding="utf-8")) for d in (A, B))
for who, (t0, t1) in TAKE.items():
    sr, x = read(A / f"ky-nan-sadaka-{who}.wav")
    sr2, y = read(B / f"ky-nan-final-{who}.wav")
    if sr != sr2:
        sys.exit(f"{who}: частота {sr} и {sr2}")
    y = y[int(t0 * sr):int(t1 * sr)]
    g = float(np.clip(level(x, sr) - level(y, sr), -6, 6))
    at = len(x) / sr + 0.7
    z = np.concatenate([x, np.zeros(int(0.7 * sr), np.float32), y * 10 ** (g / 20), np.zeros(int(0.3 * sr), np.float32)])
    with wave.open(str(OUT / f"ky-nan-sadaka-{who}.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes(np.clip(z, -32767, 32767).astype("<i2").tobytes())
    old[who]["words"] += [[round(t - t0 + at, 3), x_] for t, x_ in new[who]["words"] if t0 <= t < t1]
    old[who]["seconds"] = round(len(z) / sr, 2)
    print(f"{who}: реплика концовки с {at:.2f} с, громкость {g:+.1f} дБ")
(OUT / "words.json").write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
