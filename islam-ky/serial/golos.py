#!/usr/bin/env python3
"""Разговоры серий 2–10: новые дубли (golos/ky-e*.wav + .words.json от split.py) и уже утверждённые реплики из старых dialog.json.

    python3 -I islam-ky/serial/golos.py <куда WAV> [<выпуск>-<голос>#<сцена>=2 …]     =2 — взять второе написание трудного слова

Пишет dialog.json в папку каждой серии. Паузы (GAP) — под действие в кадре. Голос не ускоряется и не меняется.
"""
import importlib.util, json, sys, wave
from difflib import SequenceMatcher
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parents[1]; G = R / "golos"; SR, LEVEL, BASE, TAIL = 24000, -19.0, .35, 2.2
spec = importlib.util.spec_from_file_location("chapter", R.parent / "long/build/chapter.py"); ch = importlib.util.module_from_spec(spec); spec.loader.exec_module(ch)
# пауза перед репликой, если она больше обычной
GAP = {2: {1: .5, 6: 2.6, 7: .8, 8: .5, 9: 1.3, 10: .8, 11: 1.0, 12: 1.6, 13: 3.0, 15: .7, 16: 2.4},
       3: {1: .4, 2: .8, 3: .5, 4: 1.8, 5: 2.2, 6: .7, 7: 1.0, 8: .5, 9: 1.8, 10: .9, 11: 1.3, 12: 1.6, 13: .6, 14: .6},
       4: {1: 1.3, 2: .8, 3: .5, 5: .6, 6: .5, 7: 1.4, 8: 2.2, 9: 1.7, 10: 1.7, 11: .9, 12: .7, 13: 1.3, 14: .6, 15: 1.5, 16: .5},
       5: {1: .5, 3: .8, 4: 1.3, 5: .8, 6: 1.2, 7: .8, 8: .5, 9: 2.4, 13: 1.6, 14: 1.3, 15: .6, 16: 2.0},
       6: {1: .7, 2: .5, 3: .8, 4: 1.8, 5: .9, 6: .5, 7: 1.5, 8: 2.0, 9: 1.8, 10: 1.0, 11: 1.3, 12: 2.0, 13: .7},
       7: {1: .4, 2: .7, 3: 1.3, 4: 1.9, 5: .8, 6: 1.8, 7: 1.0, 8: .8, 9: .5, 10: .6, 11: .6, 12: 2.2, 13: .9, 14: .6},
       8: {1: .5, 2: 2.4, 3: .8, 6: .9, 7: 1.3, 8: .7, 9: 3.0, 10: 2.4, 11: .7},
       9: {1: .3, 2: .5, 3: 1.6, 4: .8, 6: 1.5, 7: 3.2, 8: 2.4, 9: 1.8, 10: .6, 11: 1.3, 12: .8, 14: 1.8, 15: 1.8, 16: .5, 17: 1.1},
       10: {1: 1.0, 2: 1.3, 3: 1.2, 5: 1.3, 6: 2.6, 7: 1.4, 8: .9, 9: .5, 10: 2.6, 11: .7, 12: 2.8, 13: .6, 15: 1.8, 16: 1.0, 17: 1.2, 18: .3}}
batches = json.loads((R.parent / "short-voice/batches.json").read_text()); texts = {e["id"]: e for e in json.loads((R.parent / "short-voice/texts.json").read_text())}
pick = {"ky-s05-second#13": "2", **dict(a.split("=") for a in sys.argv[2:])}    # выбрано по живости и замеру гласной


def take(name):
    """Дубль → {часть: (файл, начало, конец, услышано)}"""
    ep, who = name.rsplit("-", 1); v = ch.Voice(G / f"{name}.wav", G / f"{name}.words.json")
    sc = [[w for w in s["text"].split() if ch.norm(w)] for s in texts[ep]["scenes"]]; flat = [ch.norm(w) for s in sc for w in s]
    got = ch.align(flat, v.heard); known = [i for i, t in enumerate(got) if t is not None]
    times = [float(x) for x in np.interp(range(len(flat)), known, [got[i] for i in known])]; b, n = [0.0], 0
    for s in sc[:-1]:
        n += len(s); x, y = v.silence(times[n - 1] + .1, times[n] + .12); b.append((x + y) / 2)
    b.append(v.dur); res = {}
    for (part, _), x, y in zip(batches[name], b, b[1:]):
        on = np.nonzero(v.loud[int(x * 100):int(y * 100)])[0]
        res[part] = (f"{name}.wav", round(max(x, x + on[0] / 100 - .07), 3), round(min(y, x + on[-1] / 100 + .16), 3), " ".join(w for t, w in v.heard if x <= t < y))
    return res


def read(f):
    w = wave.open(str(G / f)); assert w.getframerate() == SR and w.getnchannels() == 1
    return np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768


new = {}
for name in batches:
    if name.startswith("ky-e") and (G / f"{name}.wav").exists():
        new.update(take(name))
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); cache = {}
for folder in sorted(R.glob("2[1-9]-*")):
    ep = json.loads((folder / "script.json").read_text()); n = ep["serial"]["episode"]; at, rows, mix = 0.0, [], []
    lack = [s["scene"] for s in ep["scenes"] if "recorded" not in s and not any(k.split("~")[0] == f"{ep['id']}-{s['speaker']}#{s['scene']}" for k in new)]
    if lack:
        print(f"серия {n}: не записаны реплики {lack}"); continue
    for s in ep["scenes"]:
        k = f"{ep['id']}-{s['speaker']}#{s['scene']}"
        if "recorded" in s:
            r = s["recorded"]; o = next(l for l in json.loads((R / r["episode"] / "dialog.json").read_text())["lines"] if l["scene"] == r["scene"]); f, a, b = o["file"], o["from"], o["to"]
        else:
            f, a, b, heard = new.get(k) or new[f"{k}~{pick.get(k, '1')}"]
            like = SequenceMatcher(None, "".join(ch.norm(w) for w in heard.split()), "".join(ch.norm(w) for w in s["text"].split())).ratio()
            if like < .74: print(f"  ? {k} {like:.2f} «{s['text']}» → «{heard}»")
        y = cache.setdefault(f, read(f))[int(a * SR):int(b * SR)].copy(); m = len(y) // 240
        d = 20 * np.log10(np.sqrt((y[:m * 240] ** 2).reshape(m, 240).mean(1)) + 1e-7); d = d[d > d.max() - 25]
        g = min(10 ** ((LEVEL - 10 * np.log10(np.mean(10 ** (d / 10)))) / 20), .89 / np.abs(y).max(), 2.4); e = int(.008 * SR)
        y *= g; y[:e] *= np.linspace(0, 1, e); y[-e:] *= np.linspace(1, 0, e)
        at += GAP[n].get(s["scene"], BASE); mix.append((at, y))
        rows.append({"scene": s["scene"], "speaker": s["speaker"], "text": s["text"], "ru": s["ru"], "file": f, "from": a, "to": b, "at": round(at, 2), "gain": round(float(g), 3)}); at += b - a
    total = round(at + TAIL, 2); w = np.zeros(int(total * SR) + SR)
    for t, y in mix:
        i = int(t * SR); w[i:i + len(y)] += y
    (folder / "dialog.json").write_text(json.dumps({"id": ep["id"], "total": total, "lines": rows}, ensure_ascii=False, indent=1) + "\n")
    with wave.open(str(out / f"{ep['id']}.wav"), "wb") as q:
        q.setnchannels(1); q.setsampwidth(2); q.setframerate(SR); q.writeframes((np.clip(w[:int(total * SR)], -1, 1) * 32767).astype("<i2").tobytes())
    print(f"серия {n}: {total:.1f} с, реплик {len(rows)}")
