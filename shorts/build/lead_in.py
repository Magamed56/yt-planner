#!/usr/bin/env python3
"""Вопрос-тема голосом в самом начале ролика.

Берёт готовые настройки выпуска (build/<язык>.json) и отдельную короткую запись вопроса тем же голосом,
приклеивает вопрос перед дублем рассказчика и сдвигает все времена настроек на длину вопроса.
Заголовок на экране теперь стоит, пока звучит вопрос, а бывшая первая фраза получает обычные подписи.
Голос не ускоряется и не меняется — только уровень вопроса подгоняется под дубль.

    python3 -I shorts/build/lead_in.py <папка выпуска> <ru|en> <вопрос.wav> --first '<подписи первой фразы>'

--first — JSON: [[время в СТАРОМ дубле, "текст с *жёлтым* словом"], ...] для бывшей первой фразы ([] — подписей не добавлять).
--gap   — пауза между вопросом и рассказом, с (по умолчанию 0.28).
--skip  — вопрос ЗАМЕНЯЕТ начало дубля: первые T секунд старого дубля (его первая фраза) выбрасываются.
          T ставь в паузу перед второй фразой. Подписи и планы первой фразы при этом уберите из --first сами.
Пишет build/<язык>-q.json и audio/voice/<дубль>-q.wav; сборка: story.py <язык>-q <папка выпуска> <куда>.
"""
import argparse
import array
import copy
import hashlib
import json
import subprocess
import sys
import wave
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("ep")
ap.add_argument("lang")
ap.add_argument("question")
ap.add_argument("--first", required=True)
ap.add_argument("--gap", type=float, default=0.28)
ap.add_argument("--skip", type=float, default=0.0)
a = ap.parse_args()
EP = Path(a.ep).resolve()
cfg = json.loads((EP / "build" / f"{a.lang}.json").read_text(encoding="utf-8"))
first_caps = json.loads(a.first)


def read(p):
    with wave.open(str(p)) as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2, f"{p}: нужен моно WAV 16 бит"
        return w.getframerate(), array.array("h", w.readframes(w.getnframes()))


def loudness(p):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(p), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True, check=True).stderr
    return float(err.rsplit("I:", 1)[1].split("LUFS")[0])


narr_path = EP / cfg["narrator"]
sr, narr = read(narr_path)
sq, q = read(a.question)
assert sr == sq, f"разная частота записи: дубль {sr} Гц, вопрос {sq} Гц"

# края вопроса: тишину до первого и после последнего звука убираем (окно 10 мс, порог −45 дБ от пика)
win = sr // 100
peak = max(1, max(abs(x) for x in q))
loud = [i for i in range(0, len(q) - win, win) if max(abs(x) for x in q[i:i + win]) > peak * 10 ** (-45 / 20)]
if not loud:
    sys.exit("в записи вопроса нет звука")
q = q[max(loud[0] - 3 * win, 0):min(loud[-1] + 9 * win, len(q))]

fade = sr // 200
# уровень вопроса — как у дубля (сборка усиливает весь файл одним числом)
gain = 10 ** (max(min(loudness(narr_path) - loudness(a.question), 8.0), -8.0) / 20)
q = array.array("h", (max(min(round(x * gain), 32767), -32768) for x in q))
for i in range(min(fade, len(q))):                       # мягкие края, чтобы не щёлкнуло
    q[i] = round(q[i] * i / fade)
    q[-1 - i] = round(q[-1 - i] * i / fade)

lead = len(q) / sr                                       # сколько длится вопрос
T = a.skip                                               # столько старого дубля выброшено с начала
narr = narr[round(T * sr):]
for i in range(min(fade, len(narr))):
    narr[i] = round(narr[i] * i / fade) if T else narr[i]
X = round(lead + a.gap - T, 3)                           # на столько сдвигается время старого дубля
START = round(lead + a.gap, 3)                           # с этого места нового дубля идёт рассказ
out_wav = narr_path.with_name(narr_path.stem + "-q.wav")
with wave.open(str(out_wav), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr)
    w.writeframes((q + array.array("h", [0] * round(a.gap * sr)) + narr).tobytes())


def shift(v, caps_added):
    """Все {"src": t} → t + X; {"cap": n} → n + число новых подписей."""
    if isinstance(v, dict):
        v = {k: shift(x, caps_added) for k, x in v.items()}
        if "src" in v:
            v["src"] = round(max(v["src"], T) + X, 3) if v["src"] >= T or not T else round(START - 0.12, 3)
        if "cap" in v:
            v["cap"] += caps_added
        return v
    if isinstance(v, list):
        return [shift(x, caps_added) for x in v]
    return v


old = copy.deepcopy(cfg)
n = len(first_caps)
new = shift(cfg, n)
for k in ("a_end", "split", "speech_end"):
    new[k] = round(old[k] + X, 3)
new["cuts"] = [[round(max(s, T) + X, 3), round(e + X, 3)] for s, e in old["cuts"] if e > T + 0.02]
new["narrator"] = str(out_wav.relative_to(EP))
new["narrator_sha1"] = hashlib.sha1(out_wav.read_bytes()).hexdigest()
new["file"] = old["file"].replace(".mp4", "-q.mp4")

# заголовок стоит, пока звучит вопрос; в SRT вопрос идёт как речь
new["title"] = {**old["title"], "until": {"src": round(START - 0.07, 3)}}
new["first_line"] = {"from": {"src": 0.0}, "to": {"src": round(lead, 3)}, "text": old["title"]["text"].replace("\\N", " ").replace("*", "")}

# бывшая первая фраза — обычными подписями; последняя из них гаснет там же, где раньше гас заголовок
caps = [[{"src": round(t + X, 3), "d": -0.05}, text] for t, text in first_caps]
old_title_end = shift(old["title"]["until"], 0)
first_old_cap = new["captions"][0][0]
if caps and not ("src" in old_title_end and "src" in first_old_cap and old_title_end["src"] >= first_old_cap["src"]):
    caps[-1].append({"end": old_title_end})
new["captions"] = caps + new["captions"]

# картинка: на вопросе — тот же первый план, на первой фразе — он же чуть крупнее (смена плана на начале фразы)
s0 = old["segments"][0]
z0, z1 = s0.get("zoom", [1.0, 1.0])
foc = s0.get("focus", [0.5, 0.5])
foc0 = foc[0] if isinstance(foc[0], list) else foc
if T:
    note = "вопрос заменил первую фразу: первый план не менялся, проверь его длину"
elif "img" in s0:
    q_seg = {**s0, "until": {"src": START, "d": -0.06}, "zoom": [z0, round(z0 + 0.05, 3)]}
    rest = {**shift(s0, n), "zoom": [round(z0 + 0.14, 3), round(max(z1, z0 + 0.05) + 0.14, 3)]}
    new["segments"] = [q_seg, rest] + new["segments"][1:]
    note = "первый план разбит на два (вопрос / первая фраза)"
else:
    # клип рассчитан по словам дубля: на вопросе стоит его первый кадр с лёгким отъездом, потом клип идёт как шёл
    a0 = (s0.get("frames") or [s0.get("frame", 0)])[0]
    q_seg = {"clip": s0["clip"], "frame": a0, "until": {"src": START}, "zoom": [round(z0 + 0.06, 3), z0], "focus": foc0}
    new["segments"] = [q_seg] + new["segments"]
    note = "на вопросе — первый кадр клипа с лёгким отъездом; если этот кадр тёмный или пустой, поставь другой"
new["_notes"] = [f"lead_in.py: вопрос {lead:.2f} с + пауза {a.gap} с, выброшено с начала дубля {T} с, времена сдвинуты на {X} с; {note}"] + list(old.get("_notes", []))

dst = EP / "build" / f"{a.lang}-q.json"
dst.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"вопрос {lead:.2f} с, усиление {20 * __import__('math').log10(gain):+.1f} дБ, сдвиг {X} с → {dst.name}, {out_wav.name}; {note}")
