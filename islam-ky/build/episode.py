#!/usr/bin/env python3
"""Проверка сценария кыргызского выпуска по правилам канала и постановка реплик в очередь озвучки.

    python3 -I islam-ky/build/episode.py islam-ky/01-nan-sadaka            # только проверить
    python3 -I islam-ky/build/episode.py islam-ky/01-nan-sadaka --queue    # проверить и поставить в очередь (первыми)
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROFILE = json.loads((ROOT / "islam-ky/profile.json").read_text(encoding="utf-8"))
KY = "абвгдеёжзийклмнңоөпрстуүфхцчшщъыьэюя"
PROPHETS = ("Адам алей", "Нух", "Ибрахим", "Исмаил", "Исхак", "Якуб", "Юсуф", "Муса", "Харун", "Давуд", "Сулайман",
            "Айюб", "Юнус", "Закария", "Яхья", "Иса")


def squash(t):
    return " ".join(re.findall(r"[а-яёөүңa-z0-9]+", t.lower()))


def check(ep):
    bad = []
    sources = ep.get("sources", {})
    for n, s in enumerate(ep["scenes"] + ep.get("variants", []), 1):
        full = PROFILE["salawat"] if "for" not in s else PROFILE["salawat"][:-2] + "[ая]м"    # вариант — проба написания для выбора
        for field in ("text", "caption"):
            t = s.get(field)
            if t is None:
                continue
            where = f"реплика {n} ({field})"
            if re.search(r"ﷺ|с\.\s*а\.\s*в|а\.\s*с\.|\bсав\b", t, re.I):
                bad.append(f"{where}: салават сокращён — нужен полностью")
            if alien := sorted(set(re.findall(r"[^\W\d_]", t)) - set(KY + KY.upper())):    # «Мә» голос читает как «ма», нужно «Мэ»
                bad.append(f"{where}: нет в кыргызском алфавите: {' '.join(alien)}")
            for m in re.finditer(r"Мухаммад\w*", t):
                if not re.match(r"[\s,(]*" + full, t[m.end():]):
                    bad.append(f"{where}: после «{m.group()}» нет полного салавата")
            for p in PROPHETS:
                for m in re.finditer(rf"\b{p}\b", t):
                    if not re.match(rf"[\s,(]*{PROFILE['prophets_formula']}", t[m.end():]):
                        bad.append(f"{where}: после «{p}» нет «{PROFILE['prophets_formula']}» (если это имя пророка)")
        if re.search(r"Аллах|Пайгамбар|хадис|аят|сүрө(?!т)|сооп|садака|күнөө|бейиш|тозок", s["text"], re.I) and "kind" not in s:
            bad.append(f"реплика {n}: религиозные слова без пометки kind (question | retelling | quote | author)")
        if s.get("kind") in ("retelling", "quote") and s.get("source") not in sources:
            bad.append(f"реплика {n}: нет источника")
        if "caption" in s and squash(s["caption"]) != squash(s["text"]):
            bad.append(f"реплика {n}: субтитр отличается от речи")
        if s["speaker"] not in PROFILE["characters"]:
            bad.append(f"реплика {n}: неизвестный персонаж")
    for k, v in sources.items():
        if not all(v.get(f) for f in ("ref", "grade", "url")):
            bad.append(f"источник {k}: нужны ref, grade и url")
    return bad


def main():
    ep = json.loads((Path(sys.argv[1]) / "script.json").read_text(encoding="utf-8"))
    bad = check(ep)
    print("\n".join("✗ " + b for b in bad) or "✓ сценарий соответствует правилам канала")
    if bad:
        sys.exit(1)
    if "--queue" not in sys.argv:
        return
    path = ROOT / PROFILE["voice_queue"]
    texts = [t for t in json.loads(path.read_text(encoding="utf-8")) if t["id"] != ep["id"]]
    lines = ep["scenes"] + ep.get("variants", [])
    entry = {"id": ep["id"], "language": PROFILE["language"],
             "styles": {w: PROFILE["characters"][w]["style"] for w in dict.fromkeys(s["speaker"] for s in lines)},
             "scenes": [{k: s[k] for k in ("speaker", "emotion", "text") if k in s} for s in lines]}
    at = next((i for i, t in enumerate(texts) if t["id"] == ep.get("queue_before")), len(texts))
    texts.insert(at, entry)
    path.write_text(json.dumps(texts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("в очереди озвучки:", ", ".join(f"{ep['id']}-{w} ({PROFILE['characters'][w]['voice']})" for w in entry["styles"]))


if __name__ == "__main__":
    main()
