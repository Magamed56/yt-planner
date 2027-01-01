#!/usr/bin/env python3
"""Времена событий для draw.py — из настроек ролика, по словам голоса (правила те же, что у story.py).

    python3 -I shorts/11-zipper/build/times.py <ru-q|en-q|ru|en> [--suffix=-en]

Блок "_draw" настроек: {клип: {"at": начало, событие: время, …}}; время — {"src": …, "d": …}, {"at": якорь, "d": …} или секунды ролика;
"raw" — секунды от начала клипа, как есть. Блок "_speech" — где звучит голос (для приглушения звуков).
Пишет build/times-<язык>.json (секунды от начала каждого клипа) и segments в настройки: клип держится до начала следующего.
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
PUCK = A_END + C["puck_gap"]
B = PUCK + C["puck_len"] + C["b_gap"]
SPEECH_END = B + T(C["speech_end"]) - SPLIT
END = SPEECH_END + C["tail"]
ANCHOR = {"start": 0.0, "a_end": A_END, "puck": PUCK, "puck_end": PUCK + C["puck_len"], "b": B, "speech_end": SPEECH_END, "end": END}


def when(v):
    if isinstance(v, dict):
        base = (T(v["src"]) if v["src"] < C["split"] else B + T(v["src"]) - SPLIT) if "src" in v else ANCHOR[v["at"]]
        return base + v.get("d", 0.0)
    return ANCHOR[v] if isinstance(v, str) else float(v)


clips = [(n, e) for n, e in C["_draw"].items() if n != "hook" or LANG.endswith("-q")]
starts = [round(when(e["at"]) * FPS) for _, e in clips] + [round(END * FPS)]
starts[0] = 0
speech = [(when(a), when(b)) for a, b in C.get("_speech", [])]
times, segs = {}, []
for (name, ev), f0, f1 in zip(clips, starts, starts[1:]):
    t0, t1 = f0 / FPS, f1 / FPS

    def rel(v):
        return [rel(x) for x in v] if isinstance(v, list) else round(round(when(v) * FPS) / FPS - t0, 4)

    times[name] = {"sec": round(t1 - t0, 4), **{k: rel(v) for k, v in ev.items() if k not in ("at", "raw")}, **ev.get("raw", {})}
    print(f"{name:7s} {t0:6.2f}–{t1:6.2f}  {json.dumps(times[name])}")
    times[name]["speech"] = [[round(a - t0, 3), round(b - t0, 3)] for a, b in speech if a < t1 + 0.3 and b > t0]
    segs.append({"clip": f"overlays/{name}{SUFFIX}.mp4", "frames": [0, None], "until": round(t1, 4)})
segs[-1] = {"clip": segs[-1]["clip"], "frames": [0, "end"]}
C["segments"] = segs
path.write_text(json.dumps(C, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
(HERE / f"times-{LANG}.json").write_text(json.dumps(times, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"ролик {END:.2f} с, {round(END * FPS)} кадров; готово: times-{LANG}.json, segments в {path.name}")
