#!/usr/bin/env python3
"""Разговор полной истории «Дуа»: новые дубли ky-dt/ky-da и три утверждённые реплики из 10-duba. Паузы — под действие в кадре.

    python3 -I islam-ky/20-duba-istoriya/golos.py <куда>      → dialog.json рядом и <куда>/ky-dubai.wav
"""
import json, sys, wave
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; G = HERE.parent / "golos"; SR = 24000
# сцена: (дубль, примерное начало по распознаванию) — конец берём у следующей реплики дубля
NEW = {"ky-dt-second": {1: .04, 2: 1.52, 3: 6.82, 4: 7.82, 5: 10.28, 6: 11.72, 8: 13.96, 11: 15.22, 12: 18.7, 15: 21.02, 17: 25.02, 19: 27.26},
       "ky-da-main": {7: .06, 9: 1.68, 16: 3.16, 18: 4.3}}
OLD = {10: 6, 13: 4, 14: 7}
GAP = {1: .5, 2: 1.1, 3: 2.2, 4: 1.3, 5: 2.0, 6: 1.5, 7: .35, 8: .25, 9: .3, 10: 2.8, 11: 1.6, 12: 1.6, 13: .8, 14: 1.7, 15: .9, 16: .35, 17: .35, 18: 1.0, 19: .3}
TAIL, LEVEL = 2.2, -19.0


def read(f):
    w = wave.open(str(G / f)); assert w.getframerate() == SR and w.getnchannels() == 1
    return np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768


def db(y, n=240):
    k = len(y) // n
    return 20 * np.log10(np.sqrt((y[:k * n] ** 2).reshape(k, n).mean(1)) + 1e-7)


def edges(y, a, b):
    d = db(y[int(a * SR):int(b * SR)]); on = np.flatnonzero(d > max(d.max() - 40, -52))
    return max(0, a + on[0] * .01 - .06), min(len(y) / SR, a + (on[-1] + 1) * .01 + .14)


ep = json.loads((HERE / "script.json").read_text()); old = {l["scene"]: l for l in json.loads((HERE.parent / "10-duba/dialog.json").read_text())["lines"]}
at, span = 0.0, {}
for f, st in NEW.items():
    y = read(f + ".wav"); ks = list(st); d = db(y)
    cut = [0.0]
    for k in ks[1:]:
        i, j = int((st[k] - .7) * 100), int((st[k] + .04) * 100); i = max(i, int(cut[-1] * 100) + 20)
        q = np.convolve(d[i:j], np.ones(7) / 7, "same")[3:-3]; cut.append((i + 3 + int(q.argmin())) / 100)
    cut.append(len(y) / SR)
    for n, k in enumerate(ks):
        span[k] = (f + ".wav", *edges(y, cut[n], cut[n + 1]))
for k, o in OLD.items():
    span[k] = (old[o]["file"], old[o]["from"], old[o]["to"])
lines, mix = [], []
for s in ep["scenes"]:
    f, a, b = span[s["scene"]]; y = read(f)[int(a * SR):int(b * SR)]; d = db(y); loud = d[d > d.max() - 25]
    g = min(10 ** ((LEVEL - 10 * np.log10(np.mean(10 ** (loud / 10)))) / 20), .89 / np.abs(y).max())
    n = int(.008 * SR); y = y.copy() * g; y[:n] *= np.linspace(0, 1, n); y[-n:] *= np.linspace(1, 0, n)
    at += GAP[s["scene"]]; lines.append({"scene": s["scene"], "speaker": s["speaker"], "text": s["text"], "ru": s["ru"], "file": f, "from": round(a, 3), "to": round(b, 3), "at": round(at, 2), "gain": round(float(g), 3)})
    mix.append((at, y)); at += b - a
total = round(at + TAIL, 2); w = np.zeros(int(total * SR) + SR)
for t, y in mix:
    i = int(t * SR); w[i:i + len(y)] += y
(HERE / "dialog.json").write_text(json.dumps({"id": ep["id"], "total": total, "lines": lines}, ensure_ascii=False, indent=1) + "\n")
o = Path(sys.argv[1]); o.mkdir(parents=True, exist_ok=True)
with wave.open(str(o / "ky-dubai.wav"), "wb") as q:
    q.setnchannels(1); q.setsampwidth(2); q.setframerate(SR); q.writeframes((np.clip(w[:int(total * SR)], -1, 1) * 32767).astype("<i2").tobytes())
for l in lines:
    print(l["scene"], l["speaker"][:4], f"{l['at']:6.2f} {l['to'] - l['from']:5.2f} ×{l['gain']}", l["text"][:60])
print("всего", total)
