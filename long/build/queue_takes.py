#!/usr/bin/env python3
"""Дубли длинного ролика (voice.takes в script.json) → очередь short-voice/texts.json. Один дубль = один запрос.

    python3 -I long/build/queue_takes.py long/02-snow [ru en]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
film = json.loads((ROOT / sys.argv[1] / "script.json").read_text(encoding="utf-8"))
queue = ROOT / "short-voice/texts.json"
texts = json.loads(queue.read_text(encoding="utf-8"))
chapters, have = {c["id"]: c for c in film["chapters"]}, {e["id"] for e in texts}
said = {}
for lang in sys.argv[2:] or ("ru", "en"):
    for t in film["voice"]["takes"]:
        who, name = t["speaker"], f"{t['id']}-{lang}"
        scenes = [s for c in t["chapters"] for s in chapters[c][lang] if s["speaker"] == who]
        said[lang] = said.get(lang, 0) + len(scenes)
        if name in have:
            print("=", name, "уже в очереди")
            continue
        texts.append({"id": name, "language": {"ru": "ru", "en": "en-US"}[lang], "styles": {who: film["voice"]["styles"][who]}, "scenes": scenes})
        print("+", name, who, len(scenes), "абз.,", sum(len(s["text"]) for s in scenes), "зн.")
    assert said[lang] == sum(len(c[lang]) for c in film["chapters"]), f"{lang}: не все реплики попали в дубли"
queue.write_text(json.dumps(texts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
