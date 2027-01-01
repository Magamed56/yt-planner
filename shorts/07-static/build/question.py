#!/usr/bin/env python3
"""Вопрос-тема в начало выпуска 07-static: build/<язык>.json → build/<язык>-q.json.

    python3 -I shorts/07-static/build/question.py <ru|en> <вопрос.wav>

Запускает общий shorts/build/lead_in.py (он приклеивает запись вопроса к дублю и сдвигает все времена настроек,
в том числе "_draw" и "sfx") с подписями бывшей первой фразы и убирает стоп-кадр, который lead_in ставит на время
вопроса: первый клип выпуска (s1-sweater) нарисован сразу вместе с вопросом. Если запись кончается подводкой
(«Смотри.») — её время и подпись в LEAD ниже. После замены записи вопроса или правки build/<язык>.json — запустить
заново, потом build/draw.py и сборщик.
"""
import json
import subprocess
import sys
from pathlib import Path

EP = Path(__file__).resolve().parent.parent
FIRST = {        # подписи первой фразы рассказа: [время в дубле без вопроса, текст]
    "ru": [[0.0, "Снимаю *свитер*"], [1.3, "*треск*"]],
    "en": [[0.0, "I pull off"], [0.56, "my *sweater*"], [1.46, "*crackle*"]],
}
LEAD = {         # до какого времени стоит заголовок, конец вопроса (для SRT), наезд камеры к глазам, подписи подводки («Смотри.»)
    "ru": {"title": 3.1, "asked": 2.84, "look": 3.19, "captions": [[3.24, "*Смотри*"]]},
    "en": {"title": 2.6, "asked": 2.46, "look": 2.6, "captions": []},        # подводки в записи пока нет: наезд сразу после вопроса
}
if len(sys.argv) != 3 or sys.argv[1] not in FIRST:
    sys.exit(__doc__)
lang, wav = sys.argv[1:]
subprocess.run([sys.executable, "-I", str(EP.parent / "build" / "lead_in.py"), str(EP), lang, wav,
                "--first", json.dumps(FIRST[lang], ensure_ascii=False)], check=True)
p = EP / "build" / f"{lang}-q.json"
cfg = json.loads(p.read_text(encoding="utf-8"))
assert "frame" in cfg["segments"][0], "lead_in.py не поставил стоп-кадр на вопрос — проверь segments"
cfg["segments"] = cfg["segments"][1:]
if lang in LEAD:
    assert '"cap"' not in json.dumps(cfg), "в настройках есть ссылки на номер подписи — с подписью подводки номера сдвинутся"
    cfg["title"]["until"] = {"src": LEAD[lang]["title"]}
    cfg["first_line"]["to"] = {"src": LEAD[lang]["asked"]}
    cfg["captions"] = [[{"src": t, "d": -0.05}, text] for t, text in LEAD[lang]["captions"]] + cfg["captions"]
    cfg["_draw"]["look"] = {"src": LEAD[lang]["look"]}
cfg["_notes"][0] = cfg["_notes"][0].split(";")[0] + "; стоп-кадр вопроса убран: первый клип идёт с нулевой секунды"
p.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"{p.name}: сегментов {len(cfg['segments'])}, первый — {cfg['segments'][0]['clip']}")
