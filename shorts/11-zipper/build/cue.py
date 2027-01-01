#!/usr/bin/env python3
"""Голос → настройки ролика: находит слова сценария в записи и ставит по ним события, подписи, паузы и звуки.

    python3 -I shorts/11-zipper/build/cue.py <ru|en> <папка с голосами> <папка распознавания>

В папке голосов: zipper-<язык>-q-main.wav (вопрос), -story-main.wav (рассказ с последней репликой), -second.wav (друг).
Порядок: копии в audio/voice/ → build/prep.py (резы, части А/Б) → свои события и подписи → times.py → build/lead_in.py
(вопрос впереди) → times.py для <язык>-q. Дальше: draw.py --times … и build/story.py. Голос не ускоряется.
"""
import array
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
EP, SHORTS = HERE.parent, HERE.parents[1]
sys.path.insert(0, str(SHORTS / "build"))
import prep  # noqa: E402

L, VOICE, ASR = sys.argv[1], Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
SUFFIX = "" if L == "ru" else "-en"

# слова, к которым привязаны события: имя → (слово сценария, которое по счёту)
CUE = {
    "ru": dict(zip_="вжик", back="Ещё", slow="медленно", dive="летим", pair="У", bump="бугорок", other="соседа", dent="ямка", jam="Руками", hit2="соединить", narrow="щели",
               slider="Но", bend="выгибает", gaps="раскрываются", into="ныряет", straight="выпрямился", trap="ловушке", tug="Дёргаю", hold="держит", unzip=("А", 2), down="поведёшь",
               wedge="клин", part="разведёт"),
    "en": dict(zip_="zip", back="Again", slow="slowly", dive="in", pair="Every", bump="bump", other="across", dent="dip", jam="By", hit2="won't", narrow="gaps",
               slider="But", bend="bends", gaps="open", into="slips", straight="straightens", trap="trapped", tug="tug", hold="holds", unzip="Slide", down="back",
               wedge="wedge", part="pushes"),
}[L]
HUNDREDS = {"ru": "сотни", "en": "hundreds"}[L]
TITLE = {"ru": "Как молния\\Nсоединяет *сотни*\\Nзубчиков?", "en": "How does a *zipper*\\Nlock hundreds of\\Nteeth together?"}[L]
# подписи: слова сценария подряд (по числу слов), *жёлтое*; "!" в опциях — держать до конца фразы + столько секунд
CAPS = {
    "ru": [(2, "Застёгиваю *молнию*"), (2, "на куртке"), (1, "*Вжик!*", {"size": 160, "hold": 0.25}), (2, "Ещё раз"), (1, "*медленно…*"), (3, "и летим *внутрь*", {"hold": 0.2}),
           (3, "У каждого зубчика"), (1, "*бугорок*"), (4, "а у соседа напротив"), (1, "*ямка*", {"hold": 0.35}),
           (2, "Руками их"), (2, "*не соединить*"), (1, "щели"), (2, "слишком *узкие!*", {"hold": 0.3}),
           (2, "Но *бегунок*"), (2, "*выгибает* ряд"), (2, "и щели"), (1, "*раскрываются*", {"hold": 0.2}),
           (1, "Зубчик"), (2, "*ныряет* внутрь", {"hold": 0.2}), (2, "Ряд *выпрямился*"), (2, "и зубчик"), (2, "в *ловушке*", {"hold": 0.45}),
           (1, "Дёргаю"), (1, "*держит!*", {"size": 150, "hold": 0.25}), (2, "А поведёшь"), (2, "бегунок *вниз*"), (2, "маленький *клин*"), (2, "всех *разведёт*", {"hold": 0.3})],
    "en": [(3, "I pull up"), (3, "my jacket *zipper*"), (1, "*Zip!*", {"size": 160, "hold": 0.25}), (1, "Again"), (1, "*slowly…*"), (3, "in we *go*", {"hold": 0.2}),
           (3, "Every tooth has"), (2, "a *bump*"), (3, "The one across"), (3, "has a *dip*", {"hold": 0.35}),
           (2, "By hand"), (3, "they *won’t fit*"), (3, "the gaps are"), (2, "too *tight!*", {"hold": 0.3}),
           (3, "But the *slider*"), (3, "*bends* the row"), (3, "and the gaps"), (2, "*open up*", {"hold": 0.2}),
           (2, "A tooth"), (2, "*slips* in", {"hold": 0.2}), (3, "The row *straightens*"), (1, "*trapped!*", {"hold": 0.45}),
           (2, "I tug"), (2, "It *holds!*", {"size": 150, "hold": 0.25}), (3, "Slide back *down*"), (3, "and one little"), (1, "*wedge*"), (3, "pushes them *apart*", {"hold": 0.3})],
}[L]
N_FIRST = 3                                                                     # столько подписей у первой фразы (до «вжик» включительно)
PUCK = {"ru": [(0, "Она *съела*"), (2, "мой *шарф!*")], "en": [(0, "It *ate*"), (2, "my *scarf!*")]}[L]
EAT = {"ru": ["съела", "мой", "шарф"], "en": ["ate", "my", "scarf"]}[L]
B_CAPS = {"ru": [(1, "Ну…"), (4, "зубов-то у неё *сотни*", {"hold": 0.45})], "en": [(1, "Well…"), (3, "it does have"), (3, "*hundreds* of teeth", {"hold": 0.45})]}[L]
KEEP = {"zip_": 0.50, "dent": 0.62, "hold": 0.62, "trap": 0.45, "narrow_end": 0.30}      # сколько паузы оставить после этих слов, если она в дубле есть


def run(*a):
    r = subprocess.run([str(x) for x in a], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{a[2] if len(a) > 2 else a}:\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
    return r.stdout


# ---------- голос и черновик ----------
vdir = EP / "audio" / "voice"
vdir.mkdir(parents=True, exist_ok=True)
for a, b in (("story-main", "main"), ("second", "second"), ("q-main", "question")):
    shutil.copyfile(VOICE / f"zipper-{L}-{a}.wav", vdir / f"zipper-{L}-{b}.wav")
draft = run("python3", "-I", SHORTS / "build" / "prep.py", EP, L, vdir, "--asr", ASR, "--force")
cfg = json.loads((HERE / f"{L}.json").read_text(encoding="utf-8"))
main, second, quest = (vdir / f"zipper-{L}-{k}.wav" for k in ("main", "second", "question"))
heard = json.loads(run(ASR / "venv/bin/python", "-I", SHORTS / "build" / "asr_words.py", L, ASR, main, second, quest))
script = json.loads((EP / "script.json").read_text(encoding="utf-8"))
A, S, B = (prep.tokens(x["text"]) for x in script[L])
words, take, puck = A + B, prep.Take(main), prep.Take(second)
for tk, h in ((take, heard[0]), (puck, heard[1])):
    tk.drop_breaths([t for t, _ in h["words"]])
raw, diffs = prep.align(words, heard[0]["words"])
times, guessed = prep.fill(raw, take.seconds)
b_on = next(p[0] for p in take.phrases if p[0] >= cfg["split"] - 0.02)
times[len(A)] = b_on
times, _ = prep.snap(times, take)
times[len(A)] = b_on


def at(name, nth=1):
    """Номер слова события."""
    want = CUE.get(name, name)
    want, nth = want if isinstance(want, tuple) else (want, nth)
    want, n = prep.norm(want), 0
    for i, w in enumerate(words):
        if prep.parts(w)[0] == want:
            n += 1
            if n == nth:
                return i
    sys.exit(f"нет слова «{CUE.get(name, name)}» ({nth}) в сценарии")


def end_of(i):
    """Конец фразы, где стоит слово i."""
    return next((b for a, b in take.phrases if b > times[i] + 0.05), take.seconds)


def before(i, most, least=0.06):
    """Насколько раньше слова i поставить звук, чтобы он попал в паузу перед ним (а не на чужое слово)."""
    prev = [b for a, b in take.phrases if b <= times[i] + 0.02]
    cut = sum(max(min(b, times[i]) - max(a, prev[-1]), 0) for a, b in cfg["cuts"]) if prev else 0
    gap = times[i] - prev[-1] - cut if prev else 0.0
    return -max(min(most, gap + 0.03), least)


src = lambda i, d=0.0: {"src": round(times[i], 3), "d": round(d, 3)}          # noqa: E731
# ---------- паузы: где картинке надо договорить, тишину дубля не режем до конца ----------
idx = {k: at(k) for k in CUE if k != "narrow_end"}
idx["narrow_end"] = idx["slider"] - 1
for k, keep in KEEP.items():
    i = idx[k]
    p0 = end_of(i)
    p1 = next((a for a, b in take.phrases if a > p0), None)
    if p1 is None or p1 - p0 < 0.06 or p0 >= cfg["a_end"]:
        continue
    cfg["cuts"] = [c for c in cfg["cuts"] if not (p0 - 0.01 <= c[0] and c[1] <= p1 + 0.01)] + take.cuts_for(p0, p1, keep)
cfg["cuts"] = sorted(cfg["cuts"])
cfg.update(puck_gap=0.55, b_gap=1.05, tail=1.45)
t0 = puck.phrases[0][0]
p_raw, p_diff = prep.align(S, heard[1]["words"])
p_times, _ = prep.fill(p_raw, puck.seconds)
p_times[0] = t0
pk = lambda i, d=0.0: {"at": "puck", "d": round(p_times[i] - cfg["puck_from"] + d, 3)}      # noqa: E731
eat = [next(i for i, w in enumerate(S) if prep.norm(w) == e) for e in EAT]

# ---------- вопрос: где в нём «сотни» (края тишины срежет lead_in.py — считаем так же) ----------
with wave.open(str(quest)) as w:
    sr, q = w.getframerate(), array.array("h", w.readframes(w.getnframes()))
win = sr // 100
peak = max(abs(x) for x in q)
loud = [i for i in range(0, len(q) - win, win) if max(abs(x) for x in q[i:i + win]) > peak * 10 ** (-45 / 20)]
q0, q1 = max(loud[0] - 3 * win, 0) / sr, min(loud[-1] + 9 * win, len(q)) / sr
qt, qd = prep.align(prep.tokens(script["question"][L]), heard[2]["words"])
qt, _ = prep.fill(qt, q1)
qi = next(i for i, w in enumerate(prep.tokens(script["question"][L])) if prep.norm(w) == HUNDREDS)
GAP = 0.28
story_at = q1 - q0 + GAP
run_at = round(min(max(qt[qi] - q0 - 0.05, 0.85), story_at - 0.95), 3)

# ---------- события ----------
I = idx
cfg["_draw"] = {
    "hook": {"at": 0.0, "run": run_at, "raw": {"zip": 0.22}},
    "zip": {"at": src(0, -0.06), "zip": src(I["zip_"], before(I["zip_"], 0.30)), "back": src(I["back"], before(I["back"], 0.40)), "slow": src(I["slow"], 0.0), "dive": src(I["dive"], 0.02)},
    "pair": {"at": src(I["pair"], -0.10), "bump": src(I["bump"], -0.02), "other": src(I["other"], -0.25), "dent": src(I["dent"], -0.02)},
    "jam": {"at": src(I["jam"], -0.08), "hits": [src(I["jam"], 0.42), {"src": round(end_of(I["hit2"]), 3), "d": 0.02} if L == "ru" else src(I["narrow"] - 1, before(I["narrow"] - 1, 0.24))], "narrow": src(I["narrow"], -0.02)},
    "slider": {"at": src(I["slider"], -0.12), "bend": src(I["bend"], -0.06), "gaps": src(I["gaps"], -0.04), "dive": src(I["into"], 0.0), "straight": src(I["straight"], 0.25),
               "trap": src(I["trap"], 0.05)},
    "tug": {"at": src(I["tug"] - (L == "en"), -0.08), "pull": src(I["tug"], 0.02), "hold": src(I["hold"] - (L == "en"), before(I["hold"] - (L == "en"), 0.16))},
    "unzip": {"at": src(I["unzip"], -0.10), "down": src(I["down"], 0.0), "wedge": src(I["wedge"], -0.05), "part": src(I["part"], -0.02)},
    "scarf": {"at": {"at": "puck", "d": -0.32}, "eat": [pk(i, 0.02) for i in eat], "gone": {"at": "puck_end", "d": 0.16}},
    "final": {"at": {"at": "b", "d": -0.30}, "slurp": {"at": "speech_end", "d": 0.12}, "open": {"at": "speech_end", "d": 0.55}},
}
cfg["_speech"] = [[{"src": a}, {"src": b}] for a, b in take.phrases] + [[pk(0), {"at": "puck_end"}], [0.0, round(q1 - q0 - 0.06, 3)]]

# ---------- подписи ----------
rows, i, last_end = [], 0, None
for n, text, *opt in CAPS:
    o = dict(opt[0]) if opt else {}
    last = i + n - 1
    hold = o.pop("hold", None)
    if hold is not None:
        o["end"] = {"src": round(end_of(last), 3), "d": hold}
    rows.append([src(i, -0.05), text] + ([o] if o else []))
    i += n
assert i == len(A), f"в подписях {i} слов, в сценарии {len(A)}"
tag = {"tag": "{\\frz4}", "size": 130}
for k, (i0, text) in enumerate(PUCK):
    rows.append([pk(i0, -0.03), text, {**tag, **({"end": {"at": "puck_end", "d": 0.30}} if k == len(PUCK) - 1 else {})}])
i = len(A)
for n, text, *opt in B_CAPS:
    o = dict(opt[0]) if opt else {}
    hold = o.pop("hold", None)
    if hold is not None:
        o["end"] = {"at": "speech_end", "d": min(hold, 0.40)}
    rows.append([src(i, -0.05), text] + ([o] if o else []))
    i += n
first = [[r[0]["src"], r[1]] for r in rows[:N_FIRST]]                                 # первая фраза: в ролике с вопросом — обычные подписи
cfg["captions"] = rows[N_FIRST:]
cfg["title"] = {"text": TITLE, "until": src(I["back"], -0.10)}
cfg["first_line"] = {"from": src(0), "to": {"src": round(end_of(I["zip_"]), 3)}, "text": " ".join(A[:I["zip_"] + 1])}
cfg["style"] = {"font": "Inter ExtraBold", "size": 110, "outline": 6, "shadow": 2, "top": 250, "title_size": 116, "title_top": 215}

# ---------- звуки: дорожка на клип, начинается вместе с ним ----------
GAIN = {"hook": -4, "zip": -3, "pair": -4, "jam": -4, "slider": -4, "tug": -3, "unzip": -3, "scarf": -3, "final": -4}
cfg["sfx"] = [{"file": f"audio/sfx/zipper-{c}{SUFFIX}.wav", "at": cfg["_draw"][c]["at"], "gain": g} for c, g in GAIN.items() if c != "hook"]
cfg["file"] = f"zipper-{L}.mp4"
cfg["_notes"] = ["Всё здесь пересобирает build/cue.py по словам голоса; правки руками — в нём.",
                 *[f"расхождение с текстом: {d}" for d in diffs + p_diff + qd], *([f"время на глаз: {', '.join(words[i] for i in guessed)}"] if guessed else [])]
save = lambda c, n: (HERE / f"{n}.json").write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")      # noqa: E731
save(cfg, L)
run("python3", "-I", HERE / "times.py", L, f"--suffix={SUFFIX}")

# ---------- версия с вопросом ----------
run("python3", "-I", SHORTS / "build" / "lead_in.py", EP, L, quest, "--first", json.dumps(first, ensure_ascii=False), "--gap", GAP)
qc = json.loads((HERE / f"{L}-q.json").read_text(encoding="utf-8"))
k = qc["captions"][N_FIRST - 1]                                                          # «вжик» — крупно и коротко
k[2:] = [{"size": 160, "end": {"src": round(end_of(I["zip_"]) + story_at, 3), "d": 0.25}}]
qc["sfx"] = [{"file": f"audio/sfx/zipper-hook{SUFFIX}.wav", "at": 0.0, "gain": GAIN["hook"]}] + qc["sfx"]
save(qc, f"{L}-q")
print(draft.split("Подписи")[0].strip())
print("расхождения с текстом:", "; ".join(diffs + p_diff + qd) or "нет", "| на глаз:", ", ".join(words[i] for i in guessed) or "нет")
print(f"вопрос {q1 - q0:.2f} с, рассказ с {story_at:.2f} с, «{HUNDREDS}» в {run_at:.2f}")
print(run("python3", "-I", HERE / "times.py", f"{L}-q", f"--suffix={SUFFIX}"))
