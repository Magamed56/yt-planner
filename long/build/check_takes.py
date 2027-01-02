#!/usr/bin/env python3
"""Проверка дублей длинного ролика: распознанный текст против сценария, длина, паузы между абзацами, громкость.

    python3 -I long/build/check_takes.py long/02-snow <папка с WAV> <папка распознавателя> <дубль-язык> …

Слова кладёт рядом: <папка с WAV>/<дубль-язык>-<персонаж>.words.json
"""
import difflib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("chapter", ROOT / "long/build/chapter.py")
ch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ch)
film = json.loads((ROOT / sys.argv[1] / "script.json").read_text(encoding="utf-8"))
src, asr = Path(sys.argv[2]), Path(sys.argv[3])
for name in sys.argv[4:]:
    tid, lang = name.rsplit("-", 1)
    t = next(x for x in film["voice"]["takes"] if x["id"] == tid)
    f = src / f"{name}-{t['speaker']}.wav"
    words = f.with_suffix(".words.json")
    if not words.exists():
        words.write_text(subprocess.run([str(asr / "venv/bin/python"), "-I", str(ROOT / "shorts/build/asr_words.py"), lang, str(asr), str(f)],
                                        capture_output=True, text=True, check=True).stdout, encoding="utf-8")
    v = ch.Voice(f, words)
    pars = [(c["id"], s["text"]) for c in film["chapters"] if c["id"] in t["chapters"] for s in c[lang] if s["speaker"] == t["speaker"]]
    flat = [w for _, p in pars for w in p.split() if ch.norm(w)]
    got = ch.align([ch.norm(w) for w in flat], v.heard)
    known = [i for i, x in enumerate(got) if x is not None]
    times = [float(x) for x in ch.np.interp(range(len(flat)), known, [got[i] for i in known])]
    print(f"\n## {name}: {v.dur:.1f} с, узнано {len(known)} из {len(flat)} слов, {len(flat) / v.dur:.2f} сл/с")
    n = 0
    for k, (cid, p) in enumerate(pars):
        m = n + sum(1 for w in p.split() if ch.norm(w))
        gap = ""
        if m < len(flat):
            a, b = v.silence(times[m - 1] + 0.1, times[m] + 0.12)
            gap = f"пауза после {b - a:.2f} с"
        print(f"  {cid}[{k}] {times[n]:.1f}–{times[m - 1]:.1f} {gap}")
        n = m
    a, b = [ch.norm(w) for w in flat], [ch.norm(w) for _, w in v.heard]
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal":
            at = v.heard[min(j1, len(b) - 1)][0]
            print(f"    {at:6.2f} «{' '.join(a[i1:i2])}» → «{' '.join(b[j1:j2])}»")
