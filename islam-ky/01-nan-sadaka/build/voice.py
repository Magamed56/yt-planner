#!/usr/bin/env python3
"""Голос → времена сцен, рта, подписей и настройки для shorts/build/story.py. Секунд здесь нет — всё от слов записи.

    python3 -I build/voice.py <папка с WAV> <words.json> <папка сборки> [--question 1|2] [--salawat 1|2]

Берёт ky-nan-sadaka-main.wav (Арди) и ky-nan-sadaka-second.wav (Тим), находит в них реплики script.json, раскладывает их в
порядке сценария в один диалог. Голос не ускоряется и не меняется: подгоняется только тишина между словами; внутри салавата
не трогается ничего. По умолчанию берутся вторые варианты вопроса и салавата (variants в script.json). Слова «Хадистин мааниси
мындай» в ролик не идут: пометка о пересказе стоит на плашке источника.
Пишет в папку сборки: ep/audio/voice/dialog.wav, ep/build/ky.json, ep/build/times.json, ep/overlays/shade-NN.png (тени подписей).
"""
import argparse
import json
import re
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.dont_write_bytecode = True
EP = Path(__file__).resolve().parents[1]
ROOT = EP.parents[1]
sys.path.insert(0, str(ROOT / "shorts/build"))
import prep  # noqa: E402

FPS = 24
SCRIPT = json.loads((EP / "script.json").read_text(encoding="utf-8"))
FINAL = json.loads((EP / "final/script.json").read_text(encoding="utf-8"))["scenes"]      # концовка: реплики приклеены к записи (join_final.py)
ZONE = json.loads((ROOT / "islam-ky/profile.json").read_text(encoding="utf-8"))["frame"]
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
ap = argparse.ArgumentParser()
ap.add_argument("voice"), ap.add_argument("words"), ap.add_argument("out")
ap.add_argument("--question", type=int, default=2), ap.add_argument("--salawat", type=int, default=2)
a = ap.parse_args()
OUT = Path(a.out) / "ep"
for d in ("audio/voice", "build", "overlays"):
    (OUT / d).mkdir(parents=True, exist_ok=True)
HEARD = json.loads(Path(a.words).read_text(encoding="utf-8"))

# ---------- паузы между репликами и внутри них, с ----------
GAP = {"q": 0.60, "yes": 0.45, "what": 0.80, "prophet": 0.60, "hadith": 1.70, "home": 1.10, "aim": 1.75, "tim": 0.70}      # после реплики
TAIL = 1.90                                      # тишина в конце: Тим улыбается
INNER = {"q": 0.40, "yes": 0.66, "what": 0.3, "prophet": None, "hadith": 0.90, "home": 0.7, "aim": 0.7, "tim": 0.3, "bless": 0.4}     # длиннее — ужать; None — не трогать
PLATE = 0.90                                     # сколько плашка источника стоит после последнего слова хадиса


# ---------- слова сценария во времени записи ----------
def soft(w):
    w = re.sub(r"[^\w]", "", w.lower())
    return w.translate(str.maketrans("өүңёъьйһқғ", "оунеъьиххг")).replace("ъ", "").replace("ь", "")


def align(words, heard):
    """Буквенное выравнивание: времена начала слов сценария, даже если распознавание ошиблось в буквах или склеило слова."""
    sc, own = [], []
    for i, w in enumerate(words):
        for c in soft(w):
            sc.append(c), own.append(i)
    hc, ht = [], []
    for k, (t, w) in enumerate(heard):
        s = soft(w)
        t1 = heard[k + 1][0] if k + 1 < len(heard) else t + 0.075 * len(s)
        step = min((t1 - t) / max(len(s), 1), 0.11)
        for j, c in enumerate(s):
            hc.append(c), ht.append(t + j * step)
    n, m = len(sc), len(hc)
    D = np.zeros((n + 1, m + 1), np.float32)
    D[1:, 0], D[0, 1:] = np.arange(1, n + 1), np.arange(1, m + 1) * 0.9
    for i in range(1, n + 1):
        sub = D[i - 1, :-1] + np.array([0.0 if sc[i - 1] == c else 1.15 for c in hc], np.float32)
        best = np.minimum(sub, D[i - 1, 1:] + 1)
        row = D[i]
        for j in range(1, m + 1):
            row[j] = min(best[j - 1], row[j - 1] + 0.9)
    at, i, j, hit = {}, n, m, 0
    while i > 0 and j > 0:
        cost = 0.0 if sc[i - 1] == hc[j - 1] else 1.15
        if abs(D[i, j] - D[i - 1, j - 1] - cost) < 1e-3:
            if cost == 0:
                hit += 1
            at.setdefault(own[i - 1], []).append((i - 1, ht[j - 1]))
            i, j = i - 1, j - 1
        elif abs(D[i, j] - D[i - 1, j] - 1) < 1e-3:
            i -= 1
        else:
            j -= 1
    first = {}
    for k, v in enumerate(own):
        first.setdefault(v, k)
    times = [None] * len(words)
    for w, pts in at.items():
        k, t = min(pts)
        times[w] = t - 0.07 * (k - first[w])
    return times, hit / max(n, 1)


def variant(speaker, for_):
    return next(v["text"] for v in SCRIPT["variants"] if v["speaker"] == speaker and v["for"] == for_)


lines_all = SCRIPT["scenes"] + SCRIPT["variants"] + FINAL
TAKE, WORDS, TIMES, START = {}, {}, {}, {}
for who in ("main", "second"):
    tk = prep.Take(Path(a.voice) / f"ky-nan-sadaka-{who}.wav")
    ws = [w for s in lines_all if s["speaker"] == who for w in prep.tokens(s["text"])]
    raw, ok = align(ws, HEARD[who]["words"])
    tk.drop_breaths([t for t, _ in HEARD[who]["words"]])
    ts, guess = prep.fill(raw, tk.seconds)
    ts, _ = prep.snap(ts, tk)
    print(f"{who}: {tk.seconds:.1f} с, слов {len(ws)}, букв узнано {ok:.0%}" + (f", на глаз: {', '.join(ws[i] for i in guess)}" if guess else ""))
    if ok < 0.45:
        sys.exit(f"{who}: распознано только {ok:.0%} букв — времена ненадёжны, проверь запись и words.json")
    TAKE[who], WORDS[who], TIMES[who] = tk, ws, ts
    k = 0
    for s in lines_all:
        if s["speaker"] == who:
            START[(who, s["text"])] = k
            k += len(prep.tokens(s["text"]))

T1 = [s["text"] for s in SCRIPT["scenes"]]
hadith_intro = T1[3]
p_text = hadith_intro[:hadith_intro.index("айткан.") + 7]
h_text, c_text = T1[4], T1[5]
home_text = c_text[:c_text.index(".") + 1]
aim_text = c_text[c_text.index(".") + 1:].strip()


def part(who, whole, text):
    """Номер первого слова и число слов куска text внутри реплики whole."""
    ws, sub = prep.tokens(whole), prep.tokens(text)
    i = next(i for i in range(len(ws)) if ws[i:i + len(sub)] == sub)
    return who, START[(who, whole)] + i, len(sub)


PLAN = {                                                     # реплики диалога по порядку
    "q": part("second", *([variant("second", 1)] * 2 if a.question == 2 else [T1[0]] * 2)),
    "yes": part("main", T1[1], T1[1]),
    "what": part("second", T1[2], T1[2]),
    "prophet": part("main", variant("main", 4), variant("main", 4)) if a.salawat == 2 else part("main", hadith_intro, p_text),
    "hadith": part("main", h_text, h_text),
    "home": part("main", c_text, home_text),
    "aim": part("main", c_text, aim_text),
    "tim": part("second", *[FINAL[0]["text"]] * 2),
    "bless": part("main", *[FINAL[1]["text"]] * 2),
}

# ---------- диалог: куски записи + тишина ----------
sr = TAKE["main"].sr


def pcm(who):
    with wave.open(str(Path(a.voice) / f"ky-nan-sadaka-{who}.wav")) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)


PCM = {w: pcm(w) for w in TAKE}
if TAKE["second"].sr != sr:
    sys.exit(f"частота записей разная ({sr} и {TAKE['second'].sr}) — приведи к одной через ffmpeg")


def level(who):
    """Средняя громкость речи (дБ) по фразам — чтобы двое звучали одинаково громко."""
    tk = TAKE[who]
    v = np.concatenate([tk.db[int(p * 100):int(q * 100)] for p, q in tk.phrases])
    v = v[v > v.max() - 25]
    return 10 * np.log10(np.mean(10 ** (v / 10)))


PCM["second"] = PCM["second"] * 10 ** (np.clip(level("main") - level("second"), -9, 9) / 20)
out, pos, LINE = [], 0.0, {}
for name, (who, i0, n) in PLAN.items():
    tk, ts, ws = TAKE[who], TIMES[who], WORDS[who]
    nxt = ts[i0 + n] if i0 + n < len(ts) else tk.seconds
    ph = [p for p in tk.phrases if p[1] > ts[i0] + 0.02 and p[0] < nxt - 0.03]
    s0, s1 = min(ts[i0], max(ph[0][0], ts[i0] - 0.1)), min(ph[-1][1], nxt - 0.02)
    before = max([q for p, q in tk.phrases if q <= s0 + 0.01], default=0.0)
    after = min([p for p, q in tk.phrases if p >= s1 - 0.01], default=tk.seconds)
    lo, hi = max(s0 - 0.07, (before + s0) / 2), min(s1 + 0.16, (s1 + after) / 2 if after > s1 else s1)
    cuts = []
    if INNER[name] is not None:
        for (p, q), (r, _) in zip(ph, ph[1:]):
            cuts += tk.cuts_for(q, r, INNER[name])
    marks, cur = [(lo, pos)], lo                             # (время записи, время диалога)
    buf = []
    for c0, c1 in sorted(cuts):
        buf.append((cur, c0))
        cur = c1
    buf.append((cur, hi))
    segs = []
    for p, q in buf:
        x = PCM[who][int(p * sr):int(q * sr)].copy()
        f = min(int(sr * 0.006), len(x) // 2)
        x[:f] *= np.linspace(0, 1, f)
        x[-f:] *= np.linspace(1, 0, f)
        segs.append((p, q, pos))
        out.append(x)
        pos += len(x) / sr

    def to(t, segs=segs):
        for p, q, d in segs:
            if t <= q:
                return d + max(t - p, 0.0)
        return segs[-1][2] + segs[-1][1] - segs[-1][0]

    LINE[name] = {"who": who, "text": " ".join(ws[i0:i0 + n]), "words": ws[i0:i0 + n], "at": [to(t) for t in ts[i0:i0 + n]], "end": to(s1),
                  "phrases": [[to(max(p, s0)), to(min(q, s1))] for p, q in ph]}
    quiet = np.zeros(int(sr * max((GAP.get(name) or TAIL) - (hi - s1) - 0.07, 0.02)), np.float32)
    out.append(quiet)
    pos += len(quiet) / sr
wav = np.concatenate(out)
peak = np.abs(wav).max()
wav = wav * min(1.0, 30000 / peak)
dialog = OUT / "audio/voice/dialog.wav"
with wave.open(str(dialog), "wb") as w:
    w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
    w.writeframes(np.clip(wav, -32767, 32767).astype("<i2").tobytes())
L = LINE
END = L["bless"]["end"] + TAIL
NF = round(END * FPS)

# ---------- рот: громкость голоса покадрово ----------
win = int(sr * 0.045)
pad = np.concatenate([np.zeros(win), wav, np.zeros(sr * 4)])
env = np.array([np.sqrt(np.mean(pad[int(f / FPS * sr) + win // 2:int(f / FPS * sr) + win // 2 + win * 2] ** 2)) for f in range(NF + 24)])
MOUTH = {"main": np.zeros(NF), "second": np.zeros(NF)}
for d in L.values():
    f0, f1 = max(int(d["at"][0] * FPS) - 1, 0), min(int(d["end"] * FPS) + 2, NF)
    e = env[f0:f1] / max(np.percentile(env[f0:f1], 92), 1e-6)
    near = np.convolve(np.pad(e, 3, mode="edge"), np.ones(7) / 7, "valid")
    u = np.clip(0.50 * e + 1.05 * (e - near) + 0.10, 0, 1) * np.clip((e - 0.10) / 0.12, 0, 1)
    for i in range(3, len(u)):                               # рот не висит открытым: на длинном гласном слегка прикрывается
        if min(u[i - 3:i]) > 0.62:
            u[i] = min(u[i], 0.42)
    u = np.convolve(np.pad(u, 1), (0.18, 0.64, 0.18), "valid")
    for p, q in zip(d["phrases"], d["phrases"][1:]):         # в паузе между фразами рот закрыт
        u[max(int(p[1] * FPS) + 1 - f0, 0):max(int(q[0] * FPS) - f0, 0)] = 0
    MOUTH[d["who"]][f0:f1] = np.clip(u, 0, 1)

# ---------- сцены ----------
w = lambda n, i, d=0.0: L[n]["at"][i] + d                   # начало слова i реплики n  # noqa: E731
find = lambda n, s, k=0: [i for i, x in enumerate(L[n]["words"]) if prep.norm(x) == s][k]      # noqa: E731
i_end = next(i for i, x in enumerate(L["prophet"]["words"]) if prep.norm(x) in ("саллям", "саллам"))
i_bul = i_end + 1
salawat_end = min([q for p, q in L["prophet"]["phrases"] if q > w("prophet", i_end) + 0.1] + [w("prophet", i_bul)])
salawat_end = min(salawat_end, w("prophet", i_bul))
i_by = find("q", "бул")
SC = {
    "hook": 0.0,
    "oven": w("q", find("q", "сатып"), -0.06),
    "crust": w("q", i_by, -0.10),
    "answer": w("yes", 0, -0.20),
    "friend": w("what", 0, -0.18),
    "town": w("prophet", 0, -0.42),
    "walk": max(w("prophet", i_bul, -0.06), min(salawat_end + 0.10, w("prophet", i_bul))),
    "hands": w("hadith", find("hadith", "аллахтан"), -0.12),      # «Эгер адам» Арди говорит ещё на ходу
    "door": w("hadith", find("hadith", "үйбүлөсүнө"), -0.14),
    "table": w("hadith", find("hadith", "бул"), -0.16),
    "joy": L["hadith"]["end"] + 0.20,                          # тот же стол: семья рада хлебу — до конца «Нанды үйдөгүлөр көрөт»
    "mother": w("home", 2, 0.06),
    "final": w("aim", 0, -0.26),
    "street": w("tim", 0, -0.70),                              # концовка: Тим тоже несёт хлеб домой
}
names = list(SC)
if SC["hands"] - SC["walk"] < 1.8:
    sys.exit(f"на ходу всего {SC['hands'] - SC['walk']:.2f} с, надо не меньше 1,8: увеличь паузу GAP['prophet']")
F = [round(SC[n] * FPS) for n in names] + [NF]
for n, f0, f1 in zip(names, F, F[1:]):
    if f1 - f0 < 14:
        print(f"! сцена {n} короткая: {(f1 - f0) / FPS:.2f} с — проверь времена слов")
EV = {
    "hook": {"look": w("q", 0, -0.02), "nan": w("q", 2)},
    "oven": {"out": w("q", i_by, -0.10)},
    "crust": {"sadaka": w("q", find("q", "садака"))},
    "answer": {"yes": w("yes", 1), "here": w("yes", 2, -0.05), "aim": w("yes", 4), "done": L["yes"]["end"]},
    "friend": {"ask": w("what", 0), "aim": w("what", 1), "done": L["what"]["end"]},
    "town": {"salawat": w("prophet", 2), "done": salawat_end},
    "walk": {"hadith": w("hadith", 0)},
    "hands": {"reward": w("hadith", 3), "hope": w("hadith", 4)},
    "door": {"spend": w("hadith", find("hadith", "каражат"))},
    "table": {"down": w("hadith", find("hadith", "садака"), -0.25), "done": L["hadith"]["end"]},
    "joy": {"bread": w("home", 0), "home": w("home", 1)},
    "mother": {"see": w("home", 2), "done": L["home"]["end"]},
    "final": {"allah": w("aim", 1), "knows": w("aim", 2), "done": L["aim"]["end"]},
    "street": {"say": w("tim", 0), "bread": w("tim", 3), "done": L["tim"]["end"], "bless": w("bless", 0), "end": L["bless"]["end"]},
}
source = [w("hadith", 0), L["hadith"]["end"] + PLATE]            # только при хадисе: последняя фраза — вывод автора, под ней ссылки быть не должно
times = {"fps": FPS, "frames": NF, "scenes": {n: {"f0": f0, "f1": f1, "ev": {k: round(v - f0 / FPS, 3) for k, v in EV[n].items()}} for n, f0, f1 in zip(names, F, F[1:])},
         "mouth": {k: [round(float(x), 2) for x in v] for k, v in MOUTH.items()},
         "speech": [[round(p, 3), round(q, 3), d["who"]] for d in L.values() for p, q in d["phrases"]],
         "quiet": [round(w("prophet", 0, -0.45), 3), round(salawat_end, 3)], "hadith": [round(source[0], 3), round(L["hadith"]["end"], 3)], "end": round(END, 3),
         "lines": {k: {"at": [round(x, 3) for x in d["at"]], "end": round(d["end"], 3), "text": d["text"]} for k, d in L.items()}}
(OUT / "build/times.json").write_text(json.dumps(times, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

# ---------- подписи: одна строка крупно или две помельче, всегда на одном месте — в полосе captions_top … captions_bottom_max ----------
TOP, LOW, BIG, MIDX = (ZONE[k] for k in ("captions_top", "captions_bottom_max", "caption_size", "captions_center_x"))
MIDY, ROOM = (TOP + LOW) // 2, 2 * (ZONE["captions_right_max"] - MIDX)
PER_EM = 1.2102                                              # у libass кегль = высота строки; em Inter меньше в 1,21 раза
CAPS = {
    "yes": [(2, "Ооба, *болот!*"), (2, "Бул жерде"), (2, "*ниет* маанилүү")],
    "what": [(2, "Кандай *ниет?*")],
    "prophet": [(2, "Пайгамбарыбыз\\NМухаммад"), (4, "саллаллаху алейхи\\Nва " + prep.norm(L["prophet"]["words"][i_end])), (3, "бул тууралуу\\Nайткан")],
    "hadith": [(2, "Эгер адам"), (2, "Аллахтан *сооп*"), (2, "үмүт кылып"), (1, "*үй-бүлөсүнө*"), (2, "каражат жумшаса"), (3, "бул ага *садака*"), (2, "болуп эсептелет")],
    "home": [(3, "*Нанды* үйдөгүлөр\\Nкөрөт")],
    "aim": [(3, "*Ниетиңди*\\NАллах билет")],
    "tim": [(3, "Мен да *үйгө*"), (3, "*нан* алып баратам!")],
    "bless": [(3, "*Аллах*\\Nкабыл кылсын")],
}
plain = lambda s: re.sub(r"[*\\]N?", " ", s.replace("*", ""))      # noqa: E731
face = ImageFont.truetype(FONT, 200)


def fits(text, want, track=0):
    """Кегль не больше want, при котором строки влезают и по ширине, и в полосу подписей. track — на сколько px сдвинуты буквы."""
    rows = text.replace("*", "").split("\\N")
    return min(want, int((LOW - TOP - 4) / len(rows)), *(int((ROOM - 14 + track * (len(r) - 1)) / (face.getlength(r) / 200 / PER_EM)) for r in rows))


def place(drop=0):
    return f"{{\\an5\\pos({MIDX},{MIDY + drop})}}"


def shade(text, size, t0, t1, drop=0, track=0):
    """Мягкая тень под подпись: размытый силуэт строк. На белой скатерти и на хлебе буквы от неё читаются."""
    rows, px = text.replace("*", "").split("\\N"), size / PER_EM
    f = ImageFont.truetype(FONT, round(px))
    w_, h_ = ZONE["size"][0], 360
    m = Image.new("L", (w_, h_), 0)
    for i, row in enumerate(rows):
        y = h_ / 2 + (i - (len(rows) - 1) / 2) * size + 0.363 * px      # линия строки
        ImageDraw.Draw(m).text((MIDX, y), row, font=f, fill=255, anchor="ms", stroke_width=12)
    m = m.filter(ImageFilter.GaussianBlur(15)).point(lambda v: round(min(v * 1.25, 255) * 0.62))
    im = Image.new("RGBA", (w_, h_), (20, 16, 18, 0))
    im.putalpha(m)
    name = f"overlays/shade-{len(SHADES):02d}.png"
    im.save(OUT / name)
    SHADES.append({"img": name, "from": round(t0, 3), "to": round(t1, 3), "fade": 0.08, "xy": [0, MIDY + drop - h_ // 2]})


SHADES = []


caps = []
missing = {c for s in lines_all for c in s["text"] + SCRIPT["source_line"] if not c.isspace() and face.getmask(c).getbbox() == face.getmask("\uffff").getbbox() and face.getlength(c) == face.getlength("\uffff")}
if missing:
    sys.exit(f"в шрифте нет букв: {missing}")
for name, rows in CAPS.items():
    i = 0
    for k, (n, text) in enumerate(rows):
        want, got = [prep.norm(x) for x in L[name]["words"][i:i + n]], [prep.norm(x) for x in plain(text).split()]
        if want != got:
            sys.exit(f"подпись «{text}» не совпадает с речью: {want}")
        opt = {"tag": place(), "size": fits(text, BIG)}
        if k == len(rows) - 1:
            hold = {"yes": 0.12, "what": 0.34, "prophet": 0.16, "hadith": 0.16, "home": 0.30, "aim": 0.45, "tim": 0.30, "bless": 99}[name]      # последняя стоит до последнего кадра
            opt["end"] = round(min(L[name]["end"] + hold, NF / FPS), 3)
        caps.append([round(w(name, i, -0.05), 3), text, opt])
        i += n
    if i != len(L[name]["words"]):
        sys.exit(f"{name}: подписи кончились раньше речи")

# вопрос стоит весь сразу с нулевого кадра и до конца вопроса; строки длинные — буквы чуть сдвинуты, чтобы кегль был крупнее
Q, TRACK = "Үйгө нан алып келсең,\\Nбул да *садака* болобу?", 2
q_size = fits(Q, ZONE["title_size"], TRACK)
title = {"text": place() + f"{{\\fsp-{TRACK}}}" + Q, "until": round(L["q"]["end"] + 0.14, 3)}
asked = variant("second", 1) if a.question == 2 else T1[0]
shade(Q, q_size, 0.0, title["until"], track=TRACK)
for c, nxt in zip(caps, [c[0] for c in caps[1:]] + [NF / FPS]):
    shade(c[1], c[2]["size"], c[0], min(c[2].get("end", nxt), nxt), drop=int(re.search(r",(\d+)\)", c[2]["tag"]).group(1)) - MIDY)
cut_at = L["yes"]["at"][0] - 0.10
cfg = {
    "file": "ky-nan-sadaka.mp4", "narrator": "audio/voice/dialog.wav", "cuts": [],
    "split": round(cut_at, 3), "a_end": round(cut_at - 0.10, 3), "a_keep": 0.10, "puck_gap": 0.05, "b_gap": 0.05,
    "speech_end": round(L["bless"]["end"], 3), "tail": TAIL,
    "title": title, "first_line": {"from": 0.0, "to": round(L["q"]["end"], 3), "text": asked},
    "captions": caps,
    "style": {"font": "Inter ExtraBold", "size": min(BIG, q_size), "outline": 6, "shadow": 2, "top": TOP, "title_size": q_size, "title_top": TOP, "maxw": 4000, "title_maxw": 9000},
    "segments": [{"clip": "overlays/all.mp4", "frames": [0, "end"]}],
    "sfx": [{"file": "audio/sfx/nature.wav", "at": 0.0, "gain": 0}],
    "overlays": [{"img": "overlays/source.png", "from": round(source[0], 3), "to": round(source[1], 3), "fade": 0.3}, *SHADES],
    "_notes": ["Собирает build/voice.py по словам голоса; правки — в нём."],
}
(OUT / "build/ky.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
for n, f0, f1 in zip(names, F, F[1:]):
    print(f"{n:7s} {f0 / FPS:6.2f}–{f1 / FPS:6.2f}  {(f1 - f0) / FPS:4.2f} с  {json.dumps(times['scenes'][n]['ev'])}")
print("кегль заголовка", q_size, "· подписи", sorted({c[2]["size"] for c in caps}))
print(f"ролик {END:.2f} с, {NF} кадров" + ("" if 25 <= END <= 32 else "  ! вне 25–32 с: поправь GAP/TAIL"))
