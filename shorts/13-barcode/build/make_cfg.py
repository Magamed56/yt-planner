#!/usr/bin/env python3
"""Настройки ролика из времён слов: build/<язык>.json и build/<язык>-q.json (с вопросом голосом).

    python3 -I shorts/13-barcode/build/make_cfg.py <ru|en> <папка с голосом>

W[язык] — начала слов в рассказе (секунды дубля <имя>-story-main.wav, сняты распознаванием и по огибающей).
Дальше всё само: события картинки (_draw), звуки, подписи. Потом: draw.py <язык> → story.py <язык>-q.
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

LANG, VOICE = sys.argv[1], Path(sys.argv[2])
HERE = Path(__file__).resolve().parent
EP = HERE.parent
DRAFT_SECOND = sys.argv[3] if len(sys.argv) > 3 else None          # черновик: чужая реплика вместо ещё не готовой

W = {
    "en": dict(q_see=1.04, start=0.10, scanner_end=1.69, beep=2.09, beep_end=2.22, so=3.02, see=4.22, lets=4.75, beam=5.66, white=7.02, bounces=7.48, back=8.20,
               black=8.91, swallows=9.37, swallows_end=9.90, steps=[10.45, 10.82, 11.20, 11.56], dark_end=11.88, and_=12.82, stripes=13.12, turn=13.62, numbers=14.0, numbers_end=14.37,
               count=14.96, count_end=15.58, no1=16.40, choc=16.52, no2=17.04, nuts=17.22, no3=17.70, price0=18.10, price0_end=18.45, just=18.81, number=19.5,
               number_end=19.81, the=20.56, uses=21.10, look=21.66, price=22.16, memory=22.66, a_end=23.05, split=24.58, item=24.70, speech_end=25.5,
               found=22.14, hops=(20.72, 22.14)),
    # RU: слова — распознавание, границы — по огибающей; choc/nuts/back/swallows сдвинуты так, чтобы «пуф», «тинь» и глоток легли в паузы
    "ru": dict(q_see=0.38, start=0.10, scanner=0.96, scanner_end=1.39, beep=1.67, beep_end=1.92, so=2.48, see=2.96, see_end=3.22, lets=4.43, beam=5.20, beam_end=5.46,
               white=6.20, bounces=6.52, back=6.95, back_end=7.22, black=7.53, swallows=7.90, swallows_end=8.36, steps=[8.89, 9.38, 9.76, 10.16], dark_end=10.40,
               and_=11.04, stripes=11.20, turn=11.72, numbers=12.56, numbers_end=12.82, count=13.48, count_end=14.32, no1=15.39, choc=15.92, no2=16.46, nuts=16.84,
               no3=17.24, price0=17.92, price0_end=18.18, just=18.88, number=19.40, number_end=19.67, the=20.50, uses=21.56, look=22.00, price=20.80, memory=23.02,
               a_end=23.37, split=24.28, item=24.40, speech_end=25.02, found=22.40, hops=(20.84, 22.40)),
}[LANG]
CUTS = {
    "en": [[1.76, 1.94], [6.22, 6.72], [12.04, 12.30], [14.48, 14.72], [15.72, 16.12], [19.94, 20.36]],
    "ru": [[3.56, 4.14], [12.98, 13.24], [14.55, 15.20], [18.40, 18.68], [19.90, 20.22]],
}[LANG]
TITLE = {"en": ("What does the\\Nscanner *see*?", "What does the scanner see when you buy a candy bar?"),
         "ru": ("Что *видит*\\Nсканер?", "Что видит сканер, когда ты покупаешь шоколадку?")}[LANG]
PRICE = {"en": "$1.99", "ru": "89 ₽"}[LANG]
ND = {"en": 12, "ru": 13}[LANG]
S = lambda t, d=0.0: {"src": round(t, 3), "d": round(d, 3)} if d else {"src": round(t, 3)}      # noqa: E731
A = lambda a, d=0.0: {"at": a, "d": round(d, 3)}                                                  # noqa: E731
w = W

CAPTIONS = {
    "en": lambda: [
        [S(w["start"], -0.03), "I hold the *candy bar*"], [S(1.04, 0.02), "up to the *scanner*", {"end": S(w["scanner_end"], 0.22)}],
        [S(w["beep"], -0.04), "*Beep!*", {"size": 124, "end": S(w["beep_end"], 0.5)}],
        [S(w["so"], -0.05), "So what did it *see?*", {"end": S(4.48, 0.15)}],
        [S(w["lets"], -0.05), "Let’s ride the *beam!*", {"end": S(5.94, 0.25)}],
        [S(w["white"], -0.05), "*White* bounces"], [S(7.84, -0.02), "the light *back*", {"end": S(8.48, 0.2)}],
        [S(w["black"], -0.05), "*Black* swallows it", {"end": S(9.9, 0.2)}],
        *[[S(t, -0.05), x] for t, x in zip(w["steps"], ("*Bright*", "Bright, *dark*", "Bright, dark,\\N*bright*", "Bright, dark,\\Nbright, *dark*"))],
        [S(w["and_"], -0.05), "And the *stripes*"], [S(w["turn"], -0.03), "turn into *numbers!*", {"end": S(w["numbers_end"], 0.25)}],
        [S(w["count"], -0.05), "*Twelve* digits", {"end": S(w["count_end"], 0.3)}],
        [S(w["no1"], -0.05), "No *chocolate*"], [S(w["no2"], -0.03), "no *nuts*"], [S(w["no3"], -0.05), "not even a *price*", {"end": S(w["price0_end"], 0.15)}],
        [S(w["just"], -0.05), "Just a *number!*", {"end": S(w["number_end"], 0.3)}],
        [S(w["the"], -0.05), "The register *uses it*"], [S(w["look"], -0.14), "to look up the *price*"], [S(w["memory"], -0.14), "in its *memory*", {"end": S(w["a_end"], 0.3)}],
        [A("puck", -0.02), "Okay, now *scan me!*", {"tag": "{\\frz4}", "size": 104, "end": A("puck_end", 0.25)}],
        [S(w["item"], -0.05), "Item *not found*", {"end": A("end", -0.62)}],
    ],
    "ru": lambda: [
        [S(w["start"], -0.03), "Подношу *шоколадку*", {"size": 86}], [S(w["scanner"], -0.03), "к *сканеру*", {"end": S(w["scanner_end"], 0.2)}],
        [S(w["beep"], -0.04), "*Пик!*", {"size": 124, "end": S(w["beep_end"], 0.5)}],
        [S(w["so"], -0.05), "Что он *увидел?*", {"end": S(w["see_end"], 0.3)}],
        [S(w["lets"], -0.05), "Летим вместе\\Nс *лучом!*", {"end": S(w["beam_end"], 0.3)}],
        [S(w["white"], -0.05), "*Белое*\\Nотражает свет", {"end": S(w["back_end"], 0.22)}],
        [S(w["black"], -0.05), "*Чёрное* глотает", {"end": S(w["swallows_end"], 0.25)}],
        *[[S(t, -0.05), x] for t, x in zip(w["steps"], ("*Светло*", "Светло, *темно*", "Светло, темно,\\N*светло*", "Светло, темно,\\Nсветло, *темно*"))],
        [S(w["and_"], -0.05), "И *полоски*"], [S(w["turn"], -0.03), "превращаются\\Nв *цифры!*", {"end": S(w["numbers_end"], 0.25)}],
        [S(w["count"], -0.05), "*Тринадцать* цифр", {"end": S(w["count_end"], 0.3)}],
        [S(w["no1"], -0.05), "Ни *шоколада*"], [S(w["no2"], -0.03), "ни *орехов*"], [S(w["no3"], -0.05), "ни даже *цены*", {"end": S(w["price0_end"], 0.15)}],
        [S(w["just"], -0.05), "Только *номер!*", {"end": S(w["number_end"], 0.3)}],
        [S(w["the"], -0.05), "А цену касса"], [S(w["uses"], -0.05), "находит *по номеру*"], [S(w["memory"], -0.45), "у себя *в памяти*", {"end": S(w["a_end"], 0.3)}],
        [A("puck", -0.02), "А ну-ка,\\N*просканируй меня!*", {"tag": "{\\frz4}", "size": 100, "end": A("puck_end", 0.25)}],
        [S(w["item"], -0.05), "Товар *не найден*", {"end": A("end", -0.62)}],
    ],
}[LANG]()

DRAW = {
    "hook": {"at": 0.0, "see": w["q_see"]},
    "beep": {"at": S(0.0), "beep": S(w["beep"]), "pik": S(w["beep_end"], 0.06), "rush": S(w["so"], -0.06), "see": S(w["see"])},
    "ride": {"at": S(w["lets"], -0.12), "burst": S(w["lets"], 0.0)},
    "bounce": {"at": S(w["white"], -0.13), "white": S(w["white"]), "black": S(w["black"]), "gulp": S(w["swallows_end"], -0.33)},
    "signal": {"at": S(w["steps"][0], -0.1), "steps": [S(t) for t in w["steps"]], "out": S(w["dark_end"], 0.02), "done": S(w["and_"], -0.02)},
    "digits": {"at": S(w["and_"]), "fall": S(w["stripes"]), "last": S(w["numbers_end"]), "count": S(w["count"])},
    "void": {"at": S(w["no1"], -0.3), "items": [[S(w["no1"], -0.02), S(w["choc"], 0.36)], [S(w["no2"]), S(w["nuts"], 0.24)], [S(w["no3"], 0.02), S(w["price0"], 0.2)]],
             "number": S(w["just"], 0.06)},
    "memory": {"at": S(w["the"], -0.26), "go": S(w["hops"][0]), "found": S(w["hops"][1]), "tag": S(w["hops"][1], 0.12), "raw": {"price": PRICE}},
    "friend": {"at": A("a_end", 0.12), "arrive": A("puck", -0.02), "scan": A("puck_end", -0.3), "deny": A("puck_end", 0.5), "go": A("speech_end", 0.1), "wipe": A("end", -0.76)},
}


def fx(n, at, g, **k):
    return {"file": f"audio/sfx/bar-{n}.wav", "at": at, "gain": g, **k}


n_hops = max(4, min(10, int(round((w["hops"][1] - w["hops"][0]) * 24)) // 3))
tl = w["numbers_end"] - (9 + (7 if ND == 13 else 0)) / 24
own = [w["stripes"] + (tl - w["stripes"]) * i / 11 for i in range(12)]
ticks = own + ([w["numbers_end"] - 8 / 24] if ND == 13 else [])
SFX = [
    fx("hum", 0.0, -30), fx("laser", 0.06, -24), fx("vision", w["q_see"] - 0.08, -22), *([fx("vision", 2.12, -26)] if LANG == "ru" else []),
    fx("beep", S(w["beep_end"], 0.06), -5),
    fx("rush", S(w["so"], -0.1), -20), fx("eye", S(4.48, -0.02) if LANG == "en" else S(w["see_end"], 0.04), -20),
    fx("burst", S(w["lets"], 0.02), -22), fx("fly", S(w["white"], -1.55), -14), fx("dive", S(w["white"], -0.44), -14),
    fx("tink", S(w["bounces"], -0.12), -22), fx("tink", S(w["back"], 0.3), -13, rate=1.12), fx("tink", S(w["back"], 0.47), -15, rate=1.26),
    fx("gulp", S(w["swallows_end"], 0.01), -6),
    *[fx(("hi", "lo")[i % 2], S(t, 0.0), -28) for i, t in enumerate(w["steps"])],
    fx(f"code-{LANG}", S(w["dark_end"], {"en": 0.22, "ru": 0.03}[LANG]), {"en": -13, "ru": -15}[LANG]),
    *[fx("tick", S(t, 7 / 24), -19, rate=round(0.84 + 0.035 * i, 3)) for i, t in enumerate(ticks)],
    fx("run", S(w["count_end"], 0.03), -17),
    fx("shut", S(w["no1"], -0.32), -17),
    fx("puff", S(w["choc"], 0.36), -19), fx("puff", S(w["nuts"], 0.24), -17, rate=1.15), fx("puff", S(w["price0"], 0.24), -20, rate=0.92),
    fx("number", S(w["number_end"], -0.28), -19),
    *[fx("hop", S(w["hops"][0] + (w["hops"][1] - w["hops"][0]) * i / n_hops), -21, rate=round(0.9 + 0.05 * (i * 3 % 5), 3)) for i in range(n_hops)],
    fx("ding", S(w["hops"][1], 0.02), -22),
    fx("motor", A("puck", -0.72), -15), fx("stop", A("puck", -0.04), -11),
    fx("scan", A("puck_end", -0.08), -24), fx("deny", A("puck_end", 0.5), -7),
    fx("motor", A("speech_end", 0.08), -14, rate=1.2), fx("wipe", A("end", -0.78), -12),
]

vdir = EP / "audio/voice"
vdir.mkdir(parents=True, exist_ok=True)
story = vdir / f"barcode-{LANG}-main.wav"
shutil.copy(VOICE / f"barcode-{LANG}-story-main.wav", story)
second = Path(DRAFT_SECOND) if DRAFT_SECOND else VOICE / f"barcode-{LANG}-second.wav"
if not DRAFT_SECOND:
    shutil.copy(second, vdir / second.name)
    second = vdir / second.name


def speech(p):
    """Границы речи в файле второго голоса: (начало, длина)."""
    import wave
    import numpy as np
    with wave.open(str(p)) as f:
        sr = f.getframerate()
        x = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(float)
    n = sr // 100
    e = np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1))
    on = np.flatnonzero(e > e.max() * 10 ** (-34 / 20))
    a, b = max(on[0] / 100 - 0.03, 0), on[-1] / 100 + 0.05
    return round(a, 2), round(b - a, 2)


p0, plen = speech(second)
cfg = {
    "file": f"barcode-{LANG}.mp4", "narrator": str(story.relative_to(EP)), "narrator_sha1": hashlib.sha1(story.read_bytes()).hexdigest(),
    "puck": str(second.relative_to(EP)) if EP in second.parents else str(second), "cuts": CUTS, "a_end": w["a_end"], "split": w["split"], "speech_end": w["speech_end"],
    "puck_from": p0, "puck_len": plen, "puck_gap": 0.66, "b_gap": 1.02, "tail": 1.02,
    "segments": [], "overlays": [], "sfx": SFX,
    "style": {"font": "Inter ExtraBold", "size": 110, "outline": 6, "shadow": 2, "top": 250, "title_size": 116, "title_top": 215},
    "title": {"text": TITLE[0], "until": S(0.05)}, "first_line": {"from": 0.0, "to": S(0.05), "text": TITLE[1]},
    "captions": CAPTIONS, "_draw": DRAW,
    "_notes": ["Собрано make_cfg.py по временам слов; видеоряд целиком из клипов draw.py (overlays/*-<язык>.mp4), времена событий — блок _draw (times.py)."],
}
p = HERE / f"{LANG}.json"
p.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
py = [sys.executable, "-I"]
subprocess.run([*py, str(HERE / "times.py"), LANG], check=True, stdout=subprocess.DEVNULL)
subprocess.run([*py, str(EP.parent / "build/lead_in.py"), str(EP), LANG, str(VOICE / f"barcode-{LANG}-q-main.wav"), "--first", "[]"], check=True)
q = HERE / f"{LANG}-q.json"
c = json.loads(q.read_text(encoding="utf-8"))
c["first_line"]["text"] = TITLE[1]
q.write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
subprocess.run([*py, str(HERE / "times.py"), f"{LANG}-q"], check=True)
(HERE / f"times-{LANG}.json").unlink(missing_ok=True)
