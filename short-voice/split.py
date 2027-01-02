#!/usr/bin/env python3
"""Общие дубли (short-voice/batches.json) → отдельные файлы реплик, как будто их записали по одной.

    python3 -I short-voice/split.py <папка с WAV> <папка распознавателя> [имя дубля …]

Один запрос Gemini озвучивает сразу несколько реплик (бесплатный лимит — 10 запросов в день на ключ).
Границы ищем по распознанным словам и самой длинной тишине между абзацами; голос не меняется.
Для каждой части печатается распознанный текст — сверить со сценарием.
"""
import importlib.util
import json
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("chapter", ROOT / "long/build/chapter.py")
ch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ch)

src, asr = Path(sys.argv[1]), Path(sys.argv[2])
batches = json.loads((ROOT / "short-voice/batches.json").read_text(encoding="utf-8"))
texts = {e["id"]: e for e in json.loads((ROOT / "short-voice/texts.json").read_text(encoding="utf-8"))}
only = sys.argv[3:]

def cut(path, out, a, b):
    with wave.open(str(path)) as w:
        p = w.getparams()
        w.setpos(max(int(a * p.framerate), 0))
        data = w.readframes(int((b - a) * p.framerate))
    with wave.open(str(out), "wb") as w:
        w.setparams(p)
        w.writeframes(data)

for name, parts in batches.items():
    f = src / f"{name}.wav"
    if (only and name not in only) or not f.exists():
        continue
    ep, who = name.rsplit("-", 1)
    lang = texts[ep]["language"][:2]
    words = src / f"{name}.words.json"
    tool = ["islam-ky/build/asr_ky.py", str(asr.parent / "asr-ky")] if lang == "ky" else ["shorts/build/asr_words.py", lang, str(asr)]
    words.write_text(subprocess.run([str(asr / "venv/bin/python"), "-I", str(ROOT / tool[0]), *tool[1:], str(f)],
                                    capture_output=True, text=True, check=True).stdout, encoding="utf-8")
    v = ch.Voice(f, words)
    scenes = [s["text"].split() for s in texts[ep]["scenes"] if s.get("speaker", "main") == who]
    flat = [w for s in scenes for w in s if ch.norm(w)]
    got = ch.align([ch.norm(w) for w in flat], v.heard)
    known = [i for i, t in enumerate(got) if t is not None]
    print(f"{name}: {v.dur:.1f} с, узнано слов {len(known)} из {len(flat)}")
    times = [float(x) for x in ch.np.interp(range(len(flat)), known, [got[i] for i in known])]
    bounds, k, n = [0.0], 0, 0
    for out, count in parts:
        n += sum(1 for s in scenes[k:k + count] for w in s if ch.norm(w))
        k += count
        if n < len(flat):
            a, b = v.silence(times[n - 1] + 0.1, times[n] + 0.12)
            if b - a < 0.25:
                print(f"  ! короткая пауза {b - a:.2f} с после «{flat[n - 1]}» — проверить границу")
            bounds.append((a + b) / 2)
    bounds.append(v.dur)
    for (out, _), a, b in zip(parts, bounds, bounds[1:]):

        loud = ch.np.nonzero(v.loud[int(a * 100):int(b * 100)])[0]
        a2, b2 = max(a, a + loud[0] / 100 - 0.12), min(b, a + loud[-1] / 100 + 0.25)
        cut(f, src / f"{out}.wav", a2, b2)
        print(f"  {out}: {a2:.2f}–{b2:.2f} ({b2 - a2:.2f} с) «{' '.join(w for t, w in v.heard if a <= t < b)}»")
