#!/usr/bin/env python3
"""Общие дубли → диалог выпуска: какая реплика откуда взята и когда звучит.

    python3 -I islam-ky/build/dialog.py <папка с WAV и .words.json дублей> <куда> [<выпуск>-<голос>=<дубль> …] <папка выпуска> …

Если реплики записаны в нескольких дублях, берётся указанный дубль (ky-koz-main=ky-a2-main), иначе — первый по списку.

Реплика в нескольких написаниях (ky-koz-main#7~1, ~2): нужное — ky-koz-main#7=ky-koz-main#7~2.
Одна реплика из другого дубля: ky-tamasha-main#6=ky-b2-main.

Слова узнаёт split.py (он же пишет .words.json). Голос не ускоряется и не меняется, только режется по тишине.
На выходе <куда>/<id>.wav и <id>.json: [{scene, speaker, text, ru, file, from, to, at, gain}], общая длина.
"""
import importlib.util
import json
import sys
import wave
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("chapter", ROOT / "long/build/chapter.py")
ch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ch)
src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
batches = json.loads((ROOT / "short-voice/batches.json").read_text(encoding="utf-8"))
texts = {e["id"]: e for e in json.loads((ROOT / "short-voice/texts.json").read_text(encoding="utf-8"))}
GAP, SR = 0.34, 24000


def take(name):
    """Дубль → [(начало, конец, что услышано)] по репликам, без лишней тишины по краям."""
    ep, who = name.rsplit("-", 1)
    f = src / f"{name}.wav"
    v = ch.Voice(f, src / f"{name}.words.json")
    scenes = [[w for w in s["text"].split() if ch.norm(w)] for s in texts[ep]["scenes"] if s["speaker"] == who]
    flat = [ch.norm(w) for s in scenes for w in s]
    got = ch.align(flat, v.heard)
    known = [i for i, t in enumerate(got) if t is not None]
    times = [float(x) for x in np.interp(range(len(flat)), known, [got[i] for i in known])]
    bounds, n = [0.0], 0
    for s in scenes[:-1]:
        n += len(s)
        a, b = v.silence(times[n - 1] + 0.1, times[n] + 0.12)
        bounds.append((a + b) / 2)
    bounds.append(v.dur)
    res = []
    for a, b in zip(bounds, bounds[1:]):
        loud = np.nonzero(v.loud[int(a * 100):int(b * 100)])[0]
        a2, b2 = max(a, a + loud[0] / 100 - 0.07), min(b, a + loud[-1] / 100 + 0.16)
        level = float(np.sqrt((10 ** (v.db[int(a2 * 100):int(b2 * 100)][v.loud[int(a2 * 100):int(b2 * 100)]] / 10)).mean()))
        res.append((f, round(a2, 3), round(b2, 3), " ".join(w for t, w in v.heard if a <= t < b), level))
    return res


pick = dict(a.split("=") for a in sys.argv[3:] if "=" in a)
lines, every = {}, {}
for name, parts in batches.items():
    if (src / f"{name}.wav").exists():
        rest = take(name)
        for part, k in parts:
            own, rest = rest[:k], rest[k:]
            every[name, part] = own
            if pick.get(part, name) == name:
                lines.setdefault(part, own)
lines.update({k: lines[v] for k, v in pick.items() if "#" in v})      # из нескольких написаний выбрано одно
for k, v in pick.items():
    if "#" in k and "#" not in v:      # одна реплика из другого дубля: <выпуск>-<голос>#<сцена>=<дубль>
        part, n = k.split("#")
        ep = next(e for e in (json.loads((Path(a) / "script.json").read_text(encoding="utf-8")) for a in sys.argv[3:] if "=" not in a) if e["id"] == part.rsplit("-", 1)[0])
        lines[k] = [every[v, part][[s["scene"] for s in ep["scenes"] if s["speaker"] == part.rsplit("-", 1)[1]].index(int(n))]]
for folder in [a for a in sys.argv[3:] if "=" not in a]:
    ep = json.loads((Path(folder) / "script.json").read_text(encoding="utf-8"))
    own = {w: iter(lines[f"{ep['id']}-{w}"]) for w in {s["speaker"] for s in ep["scenes"]}}
    t, rows, y = 0.12, [], np.zeros(SR * 90)
    for s in ep["scenes"]:
        f, a, b, heard, level = next(own[s["speaker"]])
        f, a, b, heard, level = lines.get(f"{ep['id']}-{s['speaker']}#{s['scene']}", [(f, a, b, heard, level)])[0]    # реплику переписали отдельно
        t += s.get("gap", 0 if not rows else GAP)
        gain = float(np.clip(0.1 / level, 0.5, 2.0))
        sr, x = ch.read(f)
        assert sr == SR, sr
        x = x[int(a * SR):int(b * SR)] * gain
        e = int(0.008 * SR)
        x[:e] *= np.linspace(0, 1, e); x[-e:] *= np.linspace(1, 0, e)
        i = int(t * SR)
        y[i:i + len(x)] += x
        like = SequenceMatcher(None, "".join(heard.split()), "".join(ch.norm(w) for w in s["text"].split())).ratio()
        rows.append({"scene": s["scene"], "speaker": s["speaker"], "text": s["text"], "ru": s["ru"], "file": f.name, "from": a, "to": b, "at": round(t, 3), "gain": round(gain, 3)})
        if like < 0.72:
            print(f"  ? {ep['id']} {s['scene']} {like:.2f}: «{s['text']}» → «{heard}»")
        t += b - a
    total = t + 0.5
    y = y[:int(total * SR)] * min(1.0, 0.85 / np.abs(y).max())
    with wave.open(str(out / f"{ep['id']}.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((y * 32767).astype("<i2").tobytes())
    (out / f"{ep['id']}.json").write_text(json.dumps({"id": ep["id"], "total": round(total, 2), "lines": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{ep['id']}: {total:.1f} с, реплик {len(rows)}")
