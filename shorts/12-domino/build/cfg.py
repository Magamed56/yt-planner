#!/usr/bin/env python3
"""Настройки и голос выпуска «Домино» по записям: всё считается от слов.

    python3 -I cfg.py <папка выпуска> <ru|en> --q вопрос.wav --story рассказ.wav --second друг.wav --words слова.json

слова.json — {"q": [[время, слово], …], "story": [[время, слово], …]} (так печатает shorts/build/asr_words.py).
Что делает:
1. сопоставляет распознанные слова со сценарием (script.json), начала и концы фраз уточняет по громкости;
2. клеит вопрос и рассказ в один дубль audio/voice/domino-<язык>-main-q.wav. Голос не ускоряется и не меняется:
   только тишина подгоняется: паузы между фразами — по GAPS (под «бум» тишина добавляется), внутри фраз — не длиннее 0,42 с;
3. считает времена событий каждого клипа → build/times-<язык>-q.json (их читает draw.py);
4. пишет build/<язык>-q.json для story.py: сегменты, подписи, заголовок, звуки.
"""
import argparse
import array
import hashlib
import json
import math
import re
import subprocess
import wave
from difflib import SequenceMatcher
from pathlib import Path

FPS = 24
ap = argparse.ArgumentParser()
ap.add_argument("ep")
ap.add_argument("lang", choices=["ru", "en"])
for k in ("q", "story", "second", "words"):
    ap.add_argument("--" + k, required=True)
a = ap.parse_args()
EP, L = Path(a.ep).resolve(), a.lang
RU = L == "ru"
NAME = f"domino-{L}"

# ---------- сценарий: предложения по номерам слов ----------
STORY = {
    "ru": ["Толкаю пальцем костяшку домино меньше ногтя", "Тук", "Следующая в полтора раза больше", "И следующая", "И следующая",
           "Стоячая костяшка уже хранит энергию её ведь подняли", "Падая она отдаёт её соседке", "И чем больше костяшка тем сильнее удар",
           "Двадцать девятая была бы ростом с небоскрёб", "А толкал я только первую", "Тот кто спросил"],
    "en": ["I tap a domino smaller than my fingernail", "Tick", "The next one is one and a half times bigger", "And the next", "And the next",
           "A standing domino already holds energy somebody lifted it", "Falling it passes that on", "The bigger the domino the bigger the hit",
           "Number twenty nine would be as tall as the Empire State Building", "And I only tapped the first one", "Whoever asked"],
}[L]
QUESTION = {"ru": "Как маленькая костяшка домино может повалить огромную", "en": "How can a tiny domino knock down a giant one"}[L]
GAPS = [None, (0.30, 0.45), (0.34, 0.50), (0.40, 0.56), (0.40, 0.56), (0.46, 0.66), (0.34, 0.52), (0.30, 0.46), (1.42, 1.50), (0.45, 0.62), None]   # пауза перед фразой, с
#              тук            следующая      и след.       и след.       стоячая       падая         чем больше    после «бум»     а толкал


# ---------- звук ----------
def read(p):
    with wave.open(str(p)) as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2, f"{p}: нужен моно WAV 16 бит"
        return w.getframerate(), array.array("h", w.readframes(w.getnframes()))


def write(p, sr, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(x.tobytes())


def loudness(p):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(p), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    return float(err.rsplit("I:", 1)[1].split("LUFS")[0])


def voiced(x, sr, drop=40):
    """Куски с голосом [(от, до)], с: окно 10 мс, порог — drop дБ ниже пика; дырки короче 60 мс не считаются."""
    win = sr // 100
    env = [max(abs(v) for v in x[i:i + win]) for i in range(0, len(x) - win, win)]
    thr = max(env) * 10 ** (-drop / 20)
    res = []
    for i, e in enumerate(env):
        if e > thr:
            if res and i - res[-1][1] <= 6:
                res[-1][1] = i + 1
            else:
                res.append([i, i + 1])
    return [(p / 100, q / 100) for p, q in res if q - p >= 3]


def fade(x, sr, head=True, tail=True, d=0.008):
    n = min(int(d * sr), len(x) // 2)
    for i in range(n):
        if head:
            x[i] = round(x[i] * i / n)
        if tail:
            x[-1 - i] = round(x[-1 - i] * i / n)
    return x


# ---------- слова ----------
norm = lambda s: re.sub(r"[^a-zа-я0-9]", "", s.lower().replace("ё", "е"))  # noqa: E731


def align(script, heard):
    """Каждому слову сценария — время из распознавания; пропущенные — по соседям."""
    sc = [norm(w) for w in script]
    hw = [(t, norm(w)) for t, w in heard if norm(w)]
    n, m = len(sc), len(hw)
    sim = lambda i, j: SequenceMatcher(None, sc[i], hw[j][1]).ratio()  # noqa: E731
    D = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = sim(i - 1, j - 1)
            D[i][j] = max(D[i - 1][j], D[i][j - 1], D[i - 1][j - 1] + (s if s > 0.55 else 0))
    i, j, got = n, m, [None] * n
    while i and j:
        s = sim(i - 1, j - 1)
        if s > 0.55 and abs(D[i][j] - D[i - 1][j - 1] - s) < 1e-9:
            got[i - 1] = hw[j - 1][0]
            i, j = i - 1, j - 1
        elif D[i][j] == D[i - 1][j]:
            i -= 1
        else:
            j -= 1
    miss = [script[i] for i in range(n) if got[i] is None]
    for i in range(n):
        if got[i] is None:
            p = max((k for k in range(i) if got[k] is not None), default=None)
            q = min((k for k in range(i + 1, n) if got[k] is not None), default=None)
            if p is None:
                got[i] = max(got[q] - 0.3 * (q - i), 0.0)
            elif q is None:
                got[i] = got[p] + 0.3 * (i - p)
            else:
                got[i] = got[p] + (got[q] - got[p]) * (i - p) / (q - p)
    if miss:
        print("не расслышано (время по соседям):", ", ".join(miss))
    return got


words = json.loads(Path(a.words).read_text(encoding="utf-8"))
sr, q = read(a.q)
sr2, st = read(a.story)
assert sr == sr2, f"разная частота: {sr} и {sr2}"

# вопрос: края без тишины, громкость — как у рассказа
vq = voiced(q, sr)
q0 = max(vq[0][0] - 0.03, 0)
q = q[int(q0 * sr):int((vq[-1][1] + 0.09) * sr)]
g = 10 ** (max(min(loudness(a.story) - loudness(a.q), 8), -8) / 20)
q = fade(array.array("h", (max(min(round(v * g), 32767), -32768) for v in q)), sr)
Q = [max(t - q0, 0) for t in align(QUESTION.split(), words["q"])]
Q_END = vq[-1][1] - q0

# рассказ: начала и концы фраз — по громкости
script = [w for s in STORY for w in s.split()]
W = align(script, words["story"])
first = [sum(len(s.split()) for s in STORY[:k]) for k in range(len(STORY))]
vs = voiced(st, sr)
sil = [(p[1], n[0]) for p, n in zip(vs, vs[1:]) if n[0] - p[1] >= 0.09]           # паузы
B, E = [vs[0][0]], []                                    # начало и конец каждой фразы
for k in range(1, len(STORY)):
    t = W[first[k]]
    near = [s for s in sil if s[1] - 0.45 < t < s[1] + 0.35 and s[1] > B[-1] + 0.1]
    s = min(near, key=lambda s: abs(s[1] - t) - 0.6 * min(s[1] - s[0], 0.5)) if near else (t - 0.02, t)
    if not near:
        print(f"ВНИМАНИЕ: перед «{STORY[k]}» паузы не нашлось ({t:.2f} с)")
    E.append(s[0])
    B.append(s[1])
E.append(vs[-1][1])

# длинные паузы ВНУТРИ фраз (запятая, тире) — до IN_KEEP
IN_MAX, IN_KEEP = 0.42, 0.32
inner = [(p + IN_KEEP / 2, n - IN_KEEP / 2) for p, n in sil if n - p > IN_MAX and not any(abs(p - x) < 0.02 for x in E) and vs[0][0] < p < vs[-1][1]]
if inner:
    parts, pos = array.array("h"), 0
    for c0_, c1_ in inner:
        parts += fade(st[int(pos * sr):int(c0_ * sr)], sr, head=pos > 0)
        pos = c1_
    st = parts + fade(st[int(pos * sr):], sr, tail=False)
    cutmap = lambda t: t - sum(min(max(t - c, 0), d - c) for c, d in inner)  # noqa: E731
    W, B, E = [cutmap(t) for t in W], [cutmap(t) for t in B], [cutmap(t) for t in E]

# сборка: паузы между фразами — по GAPS
LEAD = round(len(q) / sr + 0.28, 3)
out = array.array("h", q) + array.array("h", [0] * int(round((LEAD - len(q) / sr) * sr)))
shift, note = [], [f"внутри фраз вырезано {sum(d - c for c, d in inner):.2f} с ({len(inner)} пауз)"] if inner else []
for k in range(len(STORY)):
    pre = 0.05 if k else 0.03                             # сколько тишины перед фразой берём вместе с ней (вдох не режем)
    lo = max(B[k] - pre, (E[k - 1] + B[k]) / 2 if k else 0)
    hi = min(E[k] + 0.12, (E[k] + B[k + 1]) / 2 if k + 1 < len(STORY) else len(st) / sr)
    if k:
        was = B[k] - E[k - 1]
        want = was if GAPS[k] is None else min(max(was, GAPS[k][0]), GAPS[k][1])
        if k == len(STORY) - 1:
            want = max(was, 0.5)
        now = len(out) / sr                               # конец прошлого куска = E' + хвост
        pad = (E_out + want) - (B[k] - lo) - now
        if pad > 0:
            out += array.array("h", [0] * int(round(pad * sr)))
        if abs(want - was) > 0.02:
            note.append(f"перед «{STORY[k].split()[0]}» {was:.2f}→{want:.2f}")
    shift.append(len(out) / sr - lo)
    out += fade(st[int(lo * sr):int(hi * sr)], sr)
    E_out = E[k] + shift[-1]
main_wav = EP / "audio" / "voice" / f"{NAME}-main-q.wav"
write(main_wav, sr, out)
sec_wav = EP / "audio" / "voice" / f"{NAME}-second.wav"
if Path(a.second).resolve() != sec_wav:
    sec_wav.write_bytes(Path(a.second).read_bytes())
ss, sx = read(sec_wav)
v2 = voiced(sx, ss)
P_FROM, P_LEN = round(max(v2[0][0] - 0.03, 0), 3), round(v2[-1][1] - max(v2[0][0] - 0.03, 0) + 0.05, 3)

BK = [B[k] + shift[k] for k in range(len(STORY))]
EK = [E[k] + shift[k] for k in range(len(STORY))]


def raw(k, j=0):
    """Начало слова j фразы k в новом дубле."""
    t = W[first[k] + j] + shift[k]
    return BK[k] if j == 0 else min(max(t, BK[k] + 0.02), EK[k] - 0.05)


# ---------- раскладка story.py: А → друг → Б → хвост ----------
A_END, SPLIT, SPEECH_END = round(EK[-2], 3), round(BK[-1] - 0.06, 3), round(EK[-1], 3)
PUCK_GAP, B_GAP, TAIL = 0.62, 0.38, 1.30
PUCK = A_END + PUCK_GAP
B_AT = PUCK + P_LEN + B_GAP
END = B_AT + SPEECH_END - SPLIT + TAIL
T = lambda t: t if t < SPLIT else B_AT + t - SPLIT  # noqa: E731
S = lambda k, j=0: T(raw(k, j))                     # начало слова  # noqa: E731
Z = lambda k: T(EK[k])                              # конец фразы  # noqa: E731
mid = lambda k: (Z(k - 1) + S(k)) / 2               # середина паузы перед фразой  # noqa: E731
BEST = EP / "build" / f"tune-{L}.json"              # ручные поправки: {"клип.событие": сдвиг, с}
TUNE = json.loads(BEST.read_text(encoding="utf-8")) if BEST.exists() else {}

# номера слов, на которых всё держится (язык меняется — правила те же)
I = {"ru": dict(go=5, land=6, macro=4, nail=5, tag=2, holds=3, lift=5, passes=2, num=1, roof=6, first=4),
     "en": dict(go=5, land=8, macro=4, nail=7, tag=4, holds=4, lift=6, passes=2, num=2, roof=9, first=5)}[L]

ev = {}
go = Q[I["go"]] - 0.12
ev["hook"] = {"at": 0.0, "go": go, "land": min(max(Q[I["land"]] + 0.12, go + 0.85), LEAD - 0.35)}
hit = S(1) - 0.06
macro = S(0, I["macro"]) - 0.12
nail = max(S(0, I["nail"]) - 0.15, macro + 0.18)
ev["tap"] = {"at": S(0) - 0.08, "macro": macro, "nail": nail, "push": hit - 0.28, "hit": hit}
c0 = S(2) - 0.10
tag = S(2, I["tag"]) - 0.05
h3 = max(tag + 0.15, c0 + 0.45)
h4 = max(mid(3) - 0.04, h3 + 0.5)
h5 = max(mid(4) - 0.04, h4 + 0.5)
h6 = max(mid(5) - 0.08, h5 + 0.45)
fall = mid(6) + 0.05
glow = S(5, I["holds"]) - 0.05
lift = max(S(5, I["lift"]) - 0.10, glow + 0.7)
up = min(max(Z(5) - 0.05, lift + 0.55), fall - 0.15)
h7 = max(S(6, I["passes"]) + 0.12, fall + 0.65)
ev["chain"] = {"at": c0, "h1": hit, "h2": min(hit + 0.26, c0 + 0.25), "tag": tag, "h3": h3, "h4": h4, "h5": h5, "h6": h6, "glow": glow, "lift": lift, "up": up, "fall": fall, "h7": h7}
b0 = max(S(7) - 0.06, h7 + 0.75)
boom = Z(7) + 0.05
t3 = boom - 0.73                                         # последняя толкает гиганта; сам он падает 0,73 с
k = min((t3 - b0 - 0.25) / 0.82, 1.45)
hits = [t3 - 0.50 * k, t3 - 0.22 * k, t3]
ev["boom"] = {"at": b0, "a": t3 - 0.82 * k, "hits": hits, "boom": boom, "push": boom + 0.38}
ct = S(8) - 0.25
last = max(S(8, I["num"]) + 0.06, ct + 0.95)
ev["city"] = {"at": ct, "first": ct + 0.10, "last": last, "line": max(S(8, I["roof"]) - 0.20, last + 0.30)}
ot = S(9) - 0.12
tap = max(S(9, I["first"]) - 0.06, ot + 0.55)
ev["only"] = {"at": ot, "tap": tap}
ev["friend"] = {"at": PUCK - 0.10, "acc": [PUCK + 0.06, PUCK + P_LEN * 0.45, PUCK + P_LEN * 0.80]}
ft = B_AT - 0.14
ev["final"] = {"at": ft, "heave": [ft + 0.12, ft + 0.80], "dive": T(SPEECH_END) + 0.06}
for key, d in TUNE.items():                               # поправки вручную
    c, e = key.split(".")
    v = ev[c][e]
    ev[c][e] = [x + d for x in v] if isinstance(v, list) else v + d

names = list(ev)
f0 = [round(ev[n]["at"] * FPS) for n in names] + [round(END * FPS)]
times, segs = {}, []
for n, p, e in zip(names, f0, f0[1:]):
    assert e - p >= 12, f"клип {n} вышел короче полсекунды"
    rel = lambda v: [rel(x) for x in v] if isinstance(v, list) else round(v - p / FPS, 4)  # noqa: E731, B023
    times[n] = {"sec": round((e - p) / FPS, 4), **{k: rel(v) for k, v in ev[n].items() if k != "at"}}
    segs.append({"clip": f"overlays/{n}{'' if RU else '-en'}.mp4", "frames": [0, None], "until": round(e / FPS, 4)})
    print(f"{n:7s} {p / FPS:6.2f}–{e / FPS:6.2f}  {times[n]}")
segs[-1] = {"clip": segs[-1]["clip"], "frames": [0, "end"]}

# ---------- подписи ----------
w = lambda k, j, text, **o: [round(S(k, j) - 0.05, 3), text, o] if o else [round(S(k, j) - 0.05, 3), text]  # noqa: E731
p = lambda d, text, **o: [round(PUCK + d, 3), text, {"tag": "{\\frz4}", "size": 130, **o}]  # noqa: E731
e = lambda k, d=0.12: round(Z(k) + d, 3)  # noqa: E731
if RU:
    title, qtext = "Как *маленькая*\\Nкостяшка повалит\\N*огромную*?", "Как маленькая костяшка домино может повалить огромную?"
    caps = [w(0, 0, "Толкаю *пальцем*"), w(0, 2, "костяшку домино"), w(0, 4, "*меньше* ногтя", end=e(0)), w(1, 0, "*Тук!*", size=160, end=e(1)),
            w(2, 0, "Следующая"), w(2, 1, "в *полтора* раза больше", end=e(2)), w(3, 0, "И *следующая*", end=e(3)), w(4, 0, "И *следующая!*", end=e(4)),
            w(5, 0, "Стоячая костяшка"), w(5, 2, "уже хранит *энергию*"), w(5, 5, "её ведь *подняли*", end=e(5)),
            w(6, 0, "Падая, она"), w(6, 2, "*отдаёт* её соседке", end=e(6)), w(7, 0, "И чем *больше* костяшка"), w(7, 4, "тем *сильнее* удар!", end=e(7, 0.05)),
            w(8, 0, "*Двадцать девятая*"), w(8, 2, "была бы ростом"), w(8, 5, "с *небоскрёб*", end=e(8)),
            w(9, 0, "А толкал я"), w(9, 3, "только *первую*", end=e(9)),
            p(-0.02, "А *обратно*"), p(P_LEN * 0.48, "кто *поставит?*", end=round(PUCK + P_LEN + 0.2, 3)),
            w(10, 0, "Тот, кто *спросил*", end=e(10, 0.4))]
else:
    title, qtext = "How can a *tiny*\\Ndomino knock down\\Na *giant* one?", "How can a tiny domino knock down a giant one?"
    caps = [w(0, 0, "I tap a *domino*"), w(0, 4, "*smaller* than"), w(0, 6, "my *fingernail*", end=e(0)), w(1, 0, "*Tick!*", size=160, end=e(1)),
            w(2, 0, "The next one is"), w(2, 4, "*one and a half* times bigger", end=e(2)), w(3, 0, "And the *next*", end=e(3)), w(4, 0, "And the *next!*", end=e(4)),
            w(5, 0, "A standing domino"), w(5, 3, "already holds *energy*"), w(5, 6, "somebody *lifted* it", end=e(5)),
            w(6, 0, "*Falling,*"), w(6, 1, "it *passes* that on", end=e(6)), w(7, 0, "The *bigger* the domino"), w(7, 4, "the *bigger* the hit!", end=e(7, 0.05)),
            w(8, 0, "Number *twenty-nine*"), w(8, 3, "would be as tall as"), w(8, 8, "the *Empire State* Building", end=e(8)),
            w(9, 0, "And I only tapped"), w(9, 4, "the *first* one", end=e(9)),
            p(-0.02, "Who's gonna set"), p(P_LEN * 0.48, "them back *up?*", end=round(PUCK + P_LEN + 0.2, 3)),
            w(10, 0, "*Whoever* asked", end=e(10, 0.4))]
for c, n in zip(caps, caps[1:]):                          # подпись не залезает на следующую
    if len(c) > 2 and c[2].get("end", 0) > n[0]:
        del c[2]["end"]

# ---------- звуки: каждый «тук» ниже предыдущего; всё главное — в паузах ----------
sfx = []


def fx(name, at, gain, **o):
    if at >= -0.001:
        sfx.append({"file": f"audio/sfx/domino-{name}.wav", "at": round(at, 3), "gain": round(gain, 1), **o})


H = ev["hook"]
fx("tok00", 0.66, -19)                                    # палец примеряется к крохе
fx("pull", H["land"] - 1.0, -16)
fx("land", H["land"] - 0.02, -11)
fx("ping", nail, -19)
fx("tok00", hit, -3)
C = ev["chain"]
fx("tok01", C["h2"], -7)
fx("tok02", h3, -9)
for name, at, gn in (("tok03", h4, -4), ("tok04", h5, -3), ("tok05", h6, -3)):
    fx(name, at, gn)
fx("glow", glow, -26, len=round(min(max(fall - glow, 0.8), 2.6), 2))
fx("rise", lift, -27, rate=round(min(max(0.9 / max(up - lift, 0.3), 0.7), 1.5), 3))
fx("tok06", h7, -8)
fx("spark", h7, -17)
step, x = 0.075, ev["boom"]["a"]                          # кроха → крупные: те же времена, что рисует draw.py
small = []
for _ in range(9):
    x -= step
    small.append(x)
    step *= 1.1
for j, at in enumerate(small[::-1]):
    if at > b0 - 0.05:
        fx(f"tok{max(j, 1):02d}", at, -19 + 0.7 * j)
fx("tok09", ev["boom"]["a"], -12)
for j, at in enumerate(hits):
    fx(f"tok{10 + j}", at, -10 + 2.0 * j)
fx("boom", boom - 0.01, 1.5)
fx("wind", boom + 0.12, -12)
cf, cl = ev["city"]["first"], last
for j in range(7):                                        # счётчик 22…28 — тем же рядом костяшек
    fx(f"tok{3 + j:02d}", cf + (cl - cf) * (1 - (1 - j / 7) ** 1.0), -21 + 0.4 * j)
fx("slab", last, -9)
fx("city", ct, -25, len=round(min(ot - ct, 3.9), 2))
fx("tok00", tap, -5)
for j in range(7):                                        # толчок убежал по ряду
    fx(f"tok{j + 1:02d}", tap + 0.15 + 0.06 * j, -22 - 1.4 * j)
fx("tok04", PUCK - 0.27, -15, pan=[1.0, 0.25])            # запоздалый «тук» где-то за кадром
fx("strain", B_AT - 0.02, -19, pan=[0.7, 1.0])
fx("strain", T(SPEECH_END) + 0.02, -15, pan=[0.7, 1.0], len=0.5)
fx("dive", END - 1.02, -19)

cfg = {"file": f"{NAME}-q.mp4", "narrator": str(main_wav.relative_to(EP)), "narrator_sha1": hashlib.sha1(main_wav.read_bytes()).hexdigest(),
       "puck": str(sec_wav.relative_to(EP)), "cuts": [], "a_end": A_END, "split": SPLIT, "speech_end": SPEECH_END,
       "puck_from": P_FROM, "puck_len": P_LEN, "puck_gap": PUCK_GAP, "b_gap": B_GAP, "tail": TAIL, "segments": segs, "overlays": [], "sfx": sfx,
       "style": {"font": "Inter ExtraBold", "size": 110, "outline": 6, "shadow": 2, "top": 250, "title_size": 116, "title_top": 215},
       "title": {"text": title, "until": round(LEAD - 0.07, 3)}, "first_line": {"from": 0.0, "to": round(Q_END, 3), "text": qtext}, "captions": caps,
       "_notes": ["Файл пишет build/cfg.py по словам дубля — руками не править: поправки времён — в build/tune-<язык>.json.",
                  "Видеоряд целиком из клипов build/draw.py (overlays/*.mp4), времена событий — times-<язык>-q.json.",
                  f"Паузы дубля: {'; '.join(note) or 'не менялись'}. Голос не ускорен."]}
(EP / "build" / f"{L}-q.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
(EP / "build" / f"times-{L}-q.json").write_text(json.dumps(times, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("паузы:", "; ".join(note) or "как в записи")
print(f"ролик {END:.2f} с, {round(END * FPS)} кадров, звуков {len(sfx)}")
