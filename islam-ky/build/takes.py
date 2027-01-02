#!/usr/bin/env python3
"""Несколько выпусков — одним запросом озвучки: общие дубли в short-voice/texts.json и разметка для split.py.

    python3 -I islam-ky/build/takes.py <дубль>=<голос>:<папка>,<папка>… …
    python3 -I islam-ky/build/takes.py ky-a=main:07-momposuy,08-koz ky-t1=second:07-momposuy,08-koz

Только отдельные реплики (переписать слово или слабое место): ky-p1=second:07-momposuy#7,12-it#5 — номера сцен через «+».

Каждый выпуск сперва проверяется по правилам канала. Дубли встают в начало очереди в порядке аргументов.
После записи: python3 -I short-voice/split.py <папка с WAV> <папка распознавателя> <дубль>-<голос> …
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("episode", ROOT / "islam-ky/build/episode.py")
episode = importlib.util.module_from_spec(spec)
spec.loader.exec_module(episode)
P = episode.PROFILE
queue, batches = ROOT / P["voice_queue"], ROOT / "short-voice/batches.json"
texts, cuts, new = json.loads(queue.read_text(encoding="utf-8")), json.loads(batches.read_text(encoding="utf-8")), []
for arg in sys.argv[1:]:
    name, rest = arg.split("=")
    who, folders = rest.split(":")
    scenes, parts = [], []
    for f in folders.split(","):
        f, _, only = f.partition("#")
        ep = json.loads((ROOT / "islam-ky" / f / "script.json").read_text(encoding="utf-8"))
        if bad := episode.check(ep):
            sys.exit(f"{f}: " + "; ".join(bad))
        own = [{k: s[k] for k in ("speaker", "emotion", "text") if k in s} for s in ep["scenes"]
               if s["speaker"] == who and (not only or str(s["scene"]) in only.split("+"))]
        if only and len(own) != len(only.split("+")):
            sys.exit(f"{f}#{only}: таких реплик у «{who}» нет")
        if own:
            scenes += own
            parts += [[f"{ep['id']}-{who}#{n}", 1] for n in only.split("+")] if only else [[f"{ep['id']}-{who}", len(own)]]
    new.append({"id": name, "language": P["language"], "styles": {who: P["characters"][who]["style"]}, "scenes": scenes})
    cuts[f"{name}-{who}"] = parts
    print(f"{name}-{who}: {len(scenes)} реплик, {sum(len(s['text'].split()) for s in scenes)} слов — {', '.join(p[0] for p in parts)}")
ids = {t["id"] for t in new}
queue.write_text(json.dumps(new + [t for t in texts if t["id"] not in ids], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
batches.write_text("{\n" + ",\n".join(f" {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False)}" for k, v in cuts.items()) + "\n}\n", encoding="utf-8")
