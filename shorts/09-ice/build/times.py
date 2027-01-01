#!/usr/bin/env python3
"""Времена событий для draw.py — из настроек ролика, по словам голоса.

    python3 -I shorts/09-ice/build/times.py <ru-q|en-q> [--suffix=-en]

В build/<язык>.json есть блок "_draw": {клип: {"at": начало клипа, событие: время, …}}; времена записаны так же, как
в остальных настройках ({"src": …, "d": …}, {"at": якорь}, число — секунды ролика), строки («−18») идут как есть.
Скрипт считает их по тем же правилам, что story.py, кладёт build/times-<язык>.json (секунды от начала каждого клипа,
по целым кадрам) и вписывает в настройки segments: клип держится до начала следующего.
"""
import json
import sys
from pathlib import Path

FPS = 24
LANG = sys.argv[1]
SUFFIX = next((a.split("=", 1)[1] for a in sys.argv[2:] if a.startswith("--suffix=")), "")
HERE = Path(__file__).resolve().parent
path = HERE / f"{LANG}.json"
C = json.loads(path.read_text(encoding="utf-8"))
cuts = sorted(C["cuts"])


def T(t):
    return t - sum(min(max(t - a, 0), b - a) for a, b in cuts)


A_END, SPLIT = T(C["a_end"]), T(C["split"])
PUCK = A_END + C.get("puck_gap", 0.22)
B = PUCK + C["puck_len"] + C.get("b_gap", 0.45)
END = B + T(C["speech_end"]) - SPLIT + C.get("tail", 0.85)
ANCHOR = {"start": 0.0, "a_end": A_END, "puck": PUCK, "puck_end": PUCK + C["puck_len"], "b": B, "speech_end": B + T(C["speech_end"]) - SPLIT, "end": END}


def when(v):
    if isinstance(v, dict):
        base = (T(v["src"]) if v["src"] < C["split"] else B + T(v["src"]) - SPLIT) if "src" in v else ANCHOR[v["at"]]
        return base + v.get("d", 0.0)
    return ANCHOR[v] if isinstance(v, str) else float(v)


clips = [(n, e) for n, e in C["_draw"].items() if n != "hook" or LANG.endswith("-q")]
starts = [round(when(e["at"]) * FPS) for _, e in clips] + [round(END * FPS)]
starts[0] = 0
times, segs = {}, []
for (name, ev), f0, f1 in zip(clips, starts, starts[1:]):
    def rel(v):
        if isinstance(v, str) and v not in ANCHOR:
            return v
        return [rel(x) for x in v] if isinstance(v, list) else round((round(when(v) * FPS) - f0) / FPS, 4)

    times[name] = {"sec": round((f1 - f0) / FPS, 4), **{k: rel(v) for k, v in ev.items() if k not in ("at", "raw")}, **ev.get("raw", {})}
    segs.append({"clip": f"overlays/{name}{SUFFIX}.mp4", "frames": [0, None], "until": round(f1 / FPS, 4)})
    print(f"{name:8s} {f0 / FPS:6.2f}–{f1 / FPS:6.2f}  {times[name]}")
segs[-1] = {"clip": segs[-1]["clip"], "frames": [0, "end"]}
C["segments"] = segs
path.write_text(json.dumps(C, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
(HERE / f"times-{LANG}.json").write_text(json.dumps(times, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"ролик {END:.2f} с; готово: times-{LANG}.json, segments в {path.name}")
