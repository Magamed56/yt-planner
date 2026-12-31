#!/usr/bin/env python3
"""Черновик настроек выпуска по записи голоса — для сборщика story.py.

    python3 -I shorts/build/prep.py <папка выпуска> <ru|en> <папка с WAV> --asr <папка распознавания>

Берёт <id>-<язык>-main.wav (рассказчик: часть А, пауза, часть Б одним дублем) и <id>-<язык>-second.wav,
кладёт их копии в <выпуск>/audio/voice/ и пишет <выпуск>/build/<язык>.json:
  cuts      — резы внутри мёртвой тишины (≤ −55 дБ дольше 0,12 с): каждая пауза ужимается до короткой;
              слова, дыхание и пауза перед частью Б не трогаются, голос не ускоряется;
  split     — где дубль делится на части А и Б (по словам части Б, запасной путь — самая длинная пауза
              в последней трети);
  captions  — текст из script.json (не из распознавания), по 2–4 слова, время — по распознанным словам,
              начала фраз поправлены по огибающей громкости. Жёлтые слова и разбивка берутся из
              «Заготовки субтитров» в plan.md, если её слова совпадают с script.json;
  segments  — картинки по сценам plan.md (черновая раскладка, её правит человек).
Все времена — в секундах исходного дубля, как в настройках «Мандарина». Что проверить глазами — в "_notes".
"""
import argparse
import difflib
import hashlib
import itertools
import json
import math
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STEP = 0.01                    # шаг огибающей, с
DEAD_DB, DEAD_MIN = -55.0, 0.12  # мёртвая тишина: не громче и не короче
EDGE = 0.04                    # столько тишины остаётся с каждого края реза
BREATH_DB = -50.0              # громче — вдох или вздох (тише речи), его не режем
FONT_FILE = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
STYLE = {"font": "Inter ExtraBold", "size": 88, "outline": 5, "shadow": 2, "top": 166, "title_size": 98, "title_top": 112}
STARTERS = set("of in on at to for with by from into over under after before without and or but that which who why how when where "
               "в во на за по с со к ко у о об от до из для под над при про без через и а но что чтобы как зачем когда где "
               "который которая которое которые".split())
WEAK = STARTERS | set("a an the this its it's is are was were be am i you he she we they it my your his her their our each every all "
                      "some any no not don't can will would could should have has had do does did just very too then than as if so "
                      "не ни же ли бы это я ты он она мы вы они мой твой его её их".split())   # на этих словах подпись не обрывается
ADJ = re.compile(r"(ый|ий|ой|ая|яя|ое|ее|ую|юю|ые|ие|ых|их|ого|его)$")     # похоже на прилагательное перед существительным
SENT_END = ".!?…"


def runs(mask, least=1):
    """Отрезки подряд идущих True: [(первый, последний + 1)]."""
    edges = np.flatnonzero(np.diff(np.concatenate(([0], mask.astype(np.int8), [0]))))
    return [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2]) if b - a >= least]


class Take:
    """Огибающая дубля: фразы (речь без пауз длиннее 0,12 с), паузы между ними, мёртвая тишина."""

    def __init__(self, path):
        with wave.open(str(path)) as w:
            if w.getnchannels() != 1 or w.getsampwidth() != 2:
                sys.exit(f"{path}: нужен моно WAV 16 бит")
            self.sr = w.getframerate()
            a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
        self.seconds = len(a) / self.sr
        n = int(self.sr * STEP)
        k = len(a) // n
        rms = np.sqrt((a[:k * n].reshape(k, n) ** 2).mean(axis=1))
        self.db = 20 * np.log10(np.maximum(rms, 1e-7))
        self.thr = float(self.db.max()) - 30.0             # громче — речь; дыхание и щелчки тише
        self.dead = runs(self.db <= DEAD_DB, round(DEAD_MIN / STEP))
        spans = runs(self.db >= self.thr, 3)
        if not spans:
            sys.exit(f"{path}: в записи нет речи")
        self.phrases = []                                  # [начало, конец звука] в секундах
        for a0, b0 in spans:
            if self.phrases and a0 * STEP - self.phrases[-1][2] < DEAD_MIN:
                self.phrases[-1][1:] = [self.sound_end(b0), b0 * STEP]
            else:
                self.phrases.append([a0 * STEP, self.sound_end(b0), b0 * STEP])
        self.phrases = [(round(a0, 2), round(min(e, nxt[0]) if nxt else e, 2))
                        for (a0, e, _), nxt in zip(self.phrases, self.phrases[1:] + [None])]
        self.pauses = [(a[1], b[0]) for a, b in zip(self.phrases, self.phrases[1:])]

    def sound_end(self, frame):
        """Конец слова с хвостом: до первой мёртвой тишины, но не дальше 0,25 с."""
        for i in range(frame, min(frame + 25, len(self.db))):
            if self.db[i] <= DEAD_DB:
                return i * STEP
        return min(frame * STEP + 0.03, self.seconds)

    def is_dead(self, a, b):
        return bool((self.db[int(round(a / STEP)):int(round(b / STEP))] <= DEAD_DB).all())

    def cuts_for(self, p0, p1, keep):
        """Резы, которые ужимают паузу p0–p1 до keep секунд; режется только середина мёртвой тишины."""
        extra = (p1 - p0) - keep
        if extra < 0.06:
            return []
        dead = [(max(a * STEP, p0), min(b * STEP, p1)) for a, b in self.dead if a * STEP < p1 and b * STEP > p0]
        room = [max(b - a - 2 * EDGE, 0.0) for a, b in dead]
        if sum(room) <= 0:
            return []
        take, out = min(extra, sum(room)), []
        for (a, b), r in zip(dead, room):
            part = take * r / sum(room)
            if part >= 0.03:
                mid = (a + b) / 2
                out.append([round(mid - part / 2, 3), round(mid + part / 2, 3)])
        return out

    def breath_before(self, p0, p1):
        """Начало вдоха/вздоха, который примыкает к слову в p1 (иначе None): звук громче −50 дБ, но не речь."""
        f0, f1 = int(round(p0 / STEP)), int(round(p1 / STEP))
        for a, b in reversed(runs(self.db[f0:f1] > BREATH_DB, 8)):
            if (f1 - f0 - b) * STEP < 0.30:
                while a > 0 and self.db[f0 + a - 1] > DEAD_DB:      # вдох целиком, с тихим началом
                    a -= 1
                return round((f0 + a) * STEP, 2)
        return None

    def home(self, t):
        """Номер фразы, к которой относится слово с распознанным временем t (в паузе — следующая фраза)."""
        for k, (_, b) in enumerate(self.phrases):
            if t < b:
                return k
        return len(self.phrases) - 1

    def drop_breaths(self, word_times):
        """Убирает из фраз тихие куски без слов (вдох, вздох, щелчок): это не речь. → что убрано."""
        top, keep, gone = float(self.db.max()), [], []
        for a, b in self.phrases:
            peak = float(self.db[int(round(a / STEP)):int(round(b / STEP)) + 1].max())
            if peak < top - 12 and not any(a - 0.02 <= t < b for t in word_times):
                gone.append((a, b, round(peak)))
            else:
                keep.append((a, b))
        self.phrases = keep
        self.pauses = [(a[1], b[0]) for a, b in zip(keep, keep[1:])]
        return gone


# ---------- текст ----------
def norm(word):
    word = word.lower().replace("ё", "е").replace("’", "'").replace("`", "'")
    return re.sub(r"[^\w']", "", word).strip("'")


def tokens(text):
    """Слова как в тексте; отдельно стоящее тире приклеивается к слову слева."""
    out = []
    for t in text.split():
        if out and not re.search(r"\w", t):
            out[-1] += " " + t
        else:
            out.append(t)
    return out


def parts(word):
    """Слово → что услышит распознавание: «Хо-хо-хо» это три слова."""
    return [p for p in (norm(x) for x in re.split(r"[-–—\s]+", word)) if p]


def ends_sentence(word):
    return word.rstrip(" \"'»”)—–-").endswith(tuple(SENT_END))


def tidy(text):
    """Подпись как в «Мандарине»: без точки, запятой и тире на конце; ! ? … остаются."""
    text = text.strip().replace("...", "…")
    text = re.sub(r"^[—–-]\s*", "", text)
    for _ in range(3):
        text = re.sub(r"\s*[—–-]\s*(\*?)$", r"\1", text)
        text = re.sub(r"[.,;:]+(\*?)$", r"\1", text)
    return text


def align(words, heard):
    """Слова сценария ↔ распознанные [время, слово]. → времена (None, если слова нет) и список расхождений."""
    sub, owner = [], []
    for i, w in enumerate(words):
        for k, p in enumerate(parts(w)):
            sub.append(p)
            owner.append((i, k))
    heard = [(t, norm(w)) for t, w in heard if norm(w)]
    ops = difflib.SequenceMatcher(None, sub, [w for _, w in heard], autojunk=False).get_opcodes()
    times, diffs = [None] * len(words), []
    for tag, i1, i2, j1, j2 in ops:
        n, m = i2 - i1, j2 - j1
        if tag in ("equal", "replace"):
            for k in range(n):
                i, t = owner[i1 + k][0], heard[j1 + (k if n == m else min(k * m // n, m - 1))][0]
                if times[i] is None or t < times[i]:     # «Ха-ха-ха»: время слова — самый ранний распознанный кусок
                    times[i] = t
            if tag == "replace":
                diffs.append(f"в тексте «{' '.join(sub[i1:i2])}» — распознано «{' '.join(w for _, w in heard[j1:j2])}»")
        elif tag == "delete":
            diffs.append(f"не распознано: «{' '.join(sub[i1:i2])}»")
        else:
            diffs.append(f"лишнее в записи: «{' '.join(w for _, w in heard[j1:j2])}»")
    return times, diffs


def fill(times, last):
    """Слова без времени — равномерно между соседями; времена строго растут."""
    known = [i for i, t in enumerate(times) if t is not None]
    if not known:
        return [round(last * i / max(len(times), 1), 2) for i in range(len(times))], list(range(len(times)))
    guessed = [i for i, t in enumerate(times) if t is None]
    out = list(times)
    for i in guessed:
        a = max((k for k in known if k < i), default=None)
        b = min((k for k in known if k > i), default=None)
        ta, tb = (times[a] if a is not None else 0.0), (times[b] if b is not None else last)
        ia, ib = (a if a is not None else -1), (b if b is not None else len(times))
        out[i] = round(ta + (tb - ta) * (i - ia) / (ib - ia), 2)
    for i in range(1, len(out)):
        if out[i] <= out[i - 1]:
            out[i] = round(out[i - 1] + 0.05, 2)
            if i not in guessed:
                guessed.append(i)
    return out, guessed


def snap(times, take):
    """Начала фраз — по огибающей: распознавание ставит их с ошибкой до 0,2–0,3 с в обе стороны.

    Первое слово каждой фразы (перед ней пауза от 0,12 с) получает время начала звука этой фразы.
    """
    out, starts, seen = list(times), set(), set()
    for i, t in enumerate(times):
        k = take.home(t)
        if k not in seen and t - take.phrases[k][0] >= -0.4:
            seen.add(k)
            if t - take.phrases[k][0] <= 0.3:
                out[i] = take.phrases[k][0]
                starts.add(i)
    for i in range(1, len(out)):
        if out[i] <= out[i - 1]:
            out[i] = round(out[i - 1] + 0.08, 2)
    return out, starts


def auto_split(words, first):
    """Слова блока → подписи по 2–4 слова: сначала по знакам препинания, длинные куски делятся ровно."""
    clauses, cur = [], []
    for k, w in enumerate(words):
        cur.append(first + k)
        if re.search(r"[.!?…,;:—–]\W*$", w):
            clauses.append((cur, ends_sentence(w)))
            cur = []
    if cur:
        clauses.append((cur, True))
    merged = []
    for idx, whole in clauses:                      # одно слово через запятую — не отдельная подпись
        if merged and len(merged[-1][0]) == 1 and not merged[-1][1]:
            merged[-1] = (merged[-1][0] + idx, whole)
        else:
            merged.append((idx, whole))
    if len(merged) > 1 and len(merged[-1][0]) == 1 and not merged[-2][1] and len(merged[-2][0]) < 4:
        merged[-2:] = [(merged[-2][0] + merged[-1][0], True)]
    caps = []
    for idx, _ in merged:
        n = len(idx)
        if n <= 4:
            caps.append(idx)
            continue
        ws = [words[i - first] for i in idx]
        best = None
        for k in range(math.ceil(n / 4), n // 2 + 1):
            for sizes in itertools.product((2, 3, 4), repeat=k):
                if sum(sizes) != n:
                    continue
                score, pos = 0.0, 0
                for size in sizes:
                    score += {2: 1.5, 3: 0.0, 4: 1.0}[size] + max(len(" ".join(ws[pos:pos + size])) - 20, 0) * 0.5
                    pos += size
                    if pos < n:
                        last, nxt = norm(ws[pos - 1]), norm(ws[pos])
                        score += 10 if last in WEAK else 5 if ADJ.search(last) else 0       # на чём нельзя обрывать подпись
                        score -= 3 if nxt in STARTERS else 0                              # с чего её хорошо начинать
                if best is None or score < best[0]:
                    best = (score, sizes)
        pos = 0
        for size in best[1]:
            caps.append(idx[pos:pos + size])
            pos += size
    return caps


# ---------- plan.md ----------
def plan_captions(text, lang):
    """Строки «- Achird: … | … | …» блока языка → [[подпись, …], …] по порядку реплик."""
    m = re.search(r"^## Заготовка субтитров\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    body = m.group(1) if m else text
    m = re.search(rf"^\*\*{lang.upper()}\*\*[^\n]*\n(.*?)(?=^\*\*[A-Z]{{2}}\*\*|\Z)", body, re.M | re.S)
    if m:
        body = m.group(1)
    rows = []
    for line in body.splitlines():
        mm = re.match(r"\s*-\s*[^:|*]{1,20}:\s*(.+)$", line) or (re.match(r"\s*([^#\s].*\|.*)$", line) if not m else None)
        if mm:
            rows.append([c.strip() for c in mm.group(1).split("|") if c.strip()])
    return rows


def plan_scenes(text, lang):
    """Сцены плана: с каких слов начинается (или с реплики второго голоса) и какие картинки названы."""
    scenes = []
    for block in re.split(r"^### ", text, flags=re.M)[1:]:
        if not block.startswith("Сцена"):
            continue
        block = block.split("\n## ")[0]
        voice = re.search(r"^- Голос:(.*)$", block, re.M)
        pic = re.search(r"^- Картинка:(.*)$", block, re.M)
        line = voice.group(1) if voice else ""
        found = re.search(r'EN\s+"([^"]+)"', line) if lang == "en" else re.search(r"RU\s+«(.+?)»\s*(?:·|→|—|$)", line)
        said = found.group(1) if found else ""
        if not found:
            both = re.search(r"«([^»/]+)/([^»]+)»", line)
            if both:
                said = both.group(2 if lang == "en" else 1)
        pic_line = pic.group(1).strip() if pic else ""
        scenes.append({"title": block.splitlines()[0].strip(), "said": [p for w in said.replace("…", " ").split() for p in parts(w)],
                       "puck": bool(found) and "Puck" in line[:found.start()],
                       "pics": re.findall(r"[\w-]+\.(?:png|jpe?g)", pic_line), "pic_line": pic_line})
    return scenes


def dump(cfg):
    """JSON, который удобно править руками: одна подпись, сцена или рез — одна строка."""
    lines, items = ["{"], list(cfg.items())
    for n, (k, v) in enumerate(items):
        comma = "," if n < len(items) - 1 else ""
        if isinstance(v, list) and v and (k == "_notes" or isinstance(v[0], (list, dict))):
            lines.append(f" {json.dumps(k)}: [")
            lines += [f"  {json.dumps(r, ensure_ascii=False)}{',' if i < len(v) - 1 else ''}" for i, r in enumerate(v)]
            lines.append(f" ]{comma}")
        else:
            lines.append(f" {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}{comma}")
    return "\n".join(lines + ["}"]) + "\n"


def main():
    ap = argparse.ArgumentParser(description="Черновик настроек выпуска по записи голоса")
    ap.add_argument("episode", type=Path, help="папка выпуска (в ней script.json, plan.md, frames.md)")
    ap.add_argument("lang", choices=["ru", "en"])
    ap.add_argument("voice", type=Path, help="папка с <id>-<язык>-main.wav и <id>-<язык>-second.wav")
    ap.add_argument("--asr", type=Path, default=os.environ.get("SHORTS_ASR"), help="папка распознавания (venv + модели); или SHORTS_ASR")
    ap.add_argument("--captions", default="plan", help="файл с разбивкой подписей (*жёлтое* слово, подписи через |); "
                                                       "по умолчанию — plan.md выпуска; none — делить автоматически")
    ap.add_argument("--pics", default="frames", help="подпапка выпуска с картинками (по умолчанию frames)")
    ap.add_argument("--out", type=Path, help="куда писать настройки (по умолчанию <выпуск>/build/<язык>.json)")
    ap.add_argument("--pause", type=float, default=0.28, help="до скольки секунд ужимать паузы в части А")
    ap.add_argument("--force", action="store_true", help="перезаписать уже существующие настройки")
    args = ap.parse_args()
    ep, lang = args.episode.resolve(), args.lang
    out = args.out or ep / "build" / f"{lang}.json"
    if out.exists() and not args.force:
        sys.exit(f"{out} уже есть — в нём могут быть ручные правки. Перезаписать: --force")
    if not args.asr or not (Path(args.asr) / "venv/bin/python").exists():
        sys.exit("Нужна папка распознавания: --asr <папка> (в ней venv с sherpa-onnx и модели), см. README.md")
    script = json.loads((ep / "script.json").read_text(encoding="utf-8"))
    lines = script[lang]
    if [x["speaker"] for x in lines] != ["main", "second", "main"]:
        sys.exit("script.json: жду три реплики — main, second, main")
    notes = []

    # ---------- голос: копии в выпуск ----------
    voice_dir = ep / "audio" / "voice"
    voice_dir.mkdir(parents=True, exist_ok=True)
    wavs = {}
    for kind in ("main", "second"):
        src = args.voice / f"{script['id']}-{lang}-{kind}.wav"
        if not src.exists():
            sys.exit(f"нет записи {src}")
        wavs[kind] = voice_dir / src.name
        if src.resolve() != wavs[kind].resolve():
            shutil.copyfile(src, wavs[kind])
    take, puck = Take(wavs["main"]), Take(wavs["second"])

    # ---------- распознавание и сверка с текстом ----------
    res = subprocess.run([str(Path(args.asr) / "venv/bin/python"), "-I", str(HERE / "asr_words.py"), lang, str(args.asr),
                          str(wavs["main"]), str(wavs["second"])], capture_output=True, text=True)
    if res.returncode:
        sys.exit("распознавание не сработало:\n" + res.stderr[-800:])
    heard_main, heard_puck = json.loads(res.stdout)
    words_a, words_p, words_b = (tokens(x["text"]) for x in lines)
    words, n_a = words_a + words_b, len(words_a)
    raw, diffs = align(words, heard_main["words"])
    notes += [f"рассказчик, сверка с текстом: {d}" for d in diffs]
    times, guessed = fill(raw, take.seconds)
    if guessed:
        notes.append("время этих слов поставлено на глаз (не распознаны): " + ", ".join(words[i] for i in guessed))

    for who, tk, hw in (("рассказчик", take, heard_main), ("второй голос", puck, heard_puck)):
        for a, b, peak in tk.drop_breaths([t for t, _ in hw["words"]]):
            notes.append(f"{who}: в {a:.2f}–{b:.2f} с звук без слов ({peak} дБ — вдох или щелчок), речью не считается")

    # ---------- где кончается часть А и начинается часть Б ----------
    tb, soft = raw[n_a], None                            # распознанное время первого слова части Б
    k = take.home(tb) if tb is not None else 0
    if k and take.phrases[k][0] - take.phrases[k - 1][1] >= 0.3 and -0.4 <= tb - take.phrases[k][0] <= 0.3:
        a_end, b_on = take.phrases[k - 1][1], take.phrases[k][0]
        how = "по словам части Б"
    elif k and tb - take.phrases[k][0] < -0.4 and tb > take.phrases[k - 1][1]:
        a_end, b_on = take.phrases[k - 1][1], take.phrases[k][0]      # слово распознано посреди паузы: Б начинается тихо
        f0 = int(round((a_end + 0.1) / STEP))
        quiet = [f0 + a for a, b in runs(take.db[f0:int(round((tb + 0.15) / STEP))] > BREATH_DB, 5)]
        if quiet:
            b_on = soft = round(quiet[0] * STEP, 2)
            notes.append(f"часть Б начинается тихим звуком в {soft:.2f} с (смешок, вздох?) — он тише речи, послушай и проверь split")
        how = "по словам части Б (тихое начало)"
    else:
        late = [p for p in take.pauses if p[0] >= take.seconds * 2 / 3] or take.pauses
        if not late:
            sys.exit("в дубле нет паузы между частями А и Б")
        a_end, b_on = max(late, key=lambda p: p[1] - p[0])
        how = "по самой длинной паузе в последней трети"
        notes.append("граница частей А и Б найдена не по словам, а по самой длинной паузе — проверь split и a_end")
    longest = max(p[1] - p[0] for p in take.pauses)
    if not soft and (b_on - a_end) < longest - 0.01:
        notes.append(f"пауза перед частью Б ({b_on - a_end:.2f} с) не самая длинная в дубле — проверь split")
    breath = None if soft else take.breath_before(a_end, b_on)
    split = round((breath if breath else b_on) - (0.06 if not breath and not soft else 0.04), 2)
    if breath:
        notes.append(f"перед частью Б слышен вдох/вздох с {breath:.2f} с — он оставлен в части Б (split перед ним)")
    times[n_a] = b_on
    times, starts = snap(times, take)
    times[n_a] = b_on
    starts.add(n_a)
    split_pause = next(p for p in take.pauses if p[0] == a_end)
    speech_end = take.phrases[-1][1]

    # ---------- резы ----------
    cuts = []
    lead = take.phrases[0][0]                            # начало дубля: ролик стартует сразу со слова
    sniff = take.breath_before(0.0, lead)                # вдох прямо перед первым словом остаётся
    head = round((lead if sniff is None else sniff) - 0.06, 2)
    if head >= 0.1:
        cuts.append([0.0, head])
        if not take.is_dead(0.0, head):
            notes.append(f"начало дубля обрезано до {head:.2f} с, там не тишина (вдох или шум до первого слова) — "
                         "если он нужен, убери первый рез")
    for p0, p1 in take.pauses:
        if (p0, p1) != split_pause:
            cuts += take.cuts_for(p0, p1, args.pause if p1 < a_end else 0.5)
    assert all(take.is_dead(a, b) for a, b in cuts if a > 0), "рез вышел за мёртвую тишину"

    def T(t):
        return t - sum(min(max(t - a, 0), b - a) for a, b in cuts)

    # ---------- второй голос ----------
    p_from = round(max(puck.phrases[0][0] - 0.03, 0.0), 2)
    puck_len = round(puck.phrases[-1][1] - p_from, 2)
    p_raw, p_diffs = align(words_p, heard_puck["words"])
    notes += [f"второй голос, сверка с текстом: {d}" for d in p_diffs]
    p_times, _ = fill(p_raw, puck.seconds)
    p_times[0] = puck.phrases[0][0]
    p_times, _ = snap(p_times, puck)
    puck_gap, b_gap, tail = 0.22, 0.45, 0.85
    puck_at = T(a_end) + puck_gap
    b_at = puck_at + puck_len + b_gap
    end = b_at + (T(speech_end) - T(split)) + tail

    def TT(t):
        return T(t) if t < split else b_at + (T(t) - T(split))

    # ---------- заголовок = первая фраза ----------
    n_title = next((i + 1 for i, w in enumerate(words_a) if ends_sentence(w)), len(words_a))
    title_words = [tidy(w) if i == n_title - 1 else w for i, w in enumerate(words_a[:n_title])]
    try:
        from PIL import ImageFont
        fonts = {size: ImageFont.truetype(FONT_FILE, size) for size in (STYLE["title_size"], STYLE["size"], 104)}

        def width(text, size):
            return fonts[size].getlength(text)
    except Exception:                                    # нет шрифта — меряем по числу букв
        def width(text, size):
            return len(text) * size * 0.56
    big = STYLE["title_size"]
    title = " ".join(title_words)
    if width(title, big) > 970 and n_title > 1:
        def two(k):
            return max(width(" ".join(title_words[:k]), big), width(" ".join(title_words[k:]), big))
        k = min(range(1, n_title), key=lambda k: two(k) + (150 if norm(title_words[k - 1]) in WEAK else 0))
        title = " ".join(title_words[:k]) + "\\N" + " ".join(title_words[k:])
        size = int(big * 970 / max(two(k), 970))
        if size < 80:
            notes.append(f"заголовок длинный: в две строки кегль выйдет {size} вместо {big} — "
                         "можно сократить его руками (title.text), как в «Мандарине»")

    # ---------- подписи ----------
    blocks = [("a", words_a[n_title:], n_title), ("p", words_p, 0), ("b", words_b, n_a)]
    draft, src_name = [], None
    if args.captions != "none":
        cap_file = ep / "plan.md" if args.captions == "plan" else Path(args.captions)
        if cap_file.exists():
            draft, src_name = plan_captions(cap_file.read_text(encoding="utf-8"), lang), cap_file.name
        elif args.captions != "plan":
            sys.exit(f"нет файла подписей {cap_file}")
    caps = []                                            # (блок, первое слово, последнее слово, текст)
    for n, (name, block, first) in enumerate(blocks):
        row = draft[n] if len(draft) == 3 else None
        own = [first + i for i, w in enumerate(block) for _ in parts(w)]      # кусок слова → номер слова
        said = [[p for w in tokens(c.replace("*", "")) for p in parts(w)] for c in row or []]
        if row and all(said) and [p for c in said for p in c] == [p for w in block for p in parts(w)]:
            pos = 0
            for c, heard_c in zip(row, said):
                caps.append((name, own[pos], own[pos + len(heard_c) - 1], tidy(c)))
                pos += len(heard_c)
        else:
            if src_name:
                notes.append(f"{src_name}: заготовка подписей для реплики {n + 1} не совпала со script.json — "
                             "подписи поделены автоматически, жёлтых слов нет")
            src_words = words if name != "p" else words_p
            for idx in auto_split(block, first):
                caps.append((name, idx[0], idx[-1], tidy(" ".join(src_words[i] for i in idx))))
    mid = 0.03 if lang == "en" else -0.05                # как в настройках «Мандарина»: середина фразы
    rows, cap_word = [], {}
    for k, (name, i0, i1, text) in enumerate(caps):
        nxt = caps[k + 1] if k + 1 < len(caps) else None
        opt = {}
        if name == "p":
            d = -0.02 if i0 == 0 else round(p_times[i0] - p_from - 0.03, 2)
            start = {"at": "puck", "d": d}
            opt = {"tag": "{\\frz4}", "size": 104}
            if not nxt or nxt[0] != "p":
                opt["end"] = {"at": "puck_end", "d": 0.35}
        else:
            start = {"src": round(times[i0], 2), "d": -0.05 if i0 in starts else mid}
            cap_word[i0] = k + 1
            if name == "a" and (not nxt or nxt[0] != "a"):
                opt["end"] = {"src": a_end, "d": 0.12}
            elif name == "b" and not nxt:
                opt["end"] = {"src": speech_end, "d": 0.45}
            elif nxt and nxt[0] == name and nxt[1] in starts:
                stop = next((p[1] for p in take.phrases if p[0] <= times[i1] < p[1]), None)
                if stop and TT(times[nxt[1]]) - TT(stop) > 0.45:
                    opt["end"] = {"src": stop, "d": 0.2}
        rows.append([start, text] + ([opt] if opt else []))
        size = opt.get("size", STYLE["size"])
        wide = width(text.replace("*", ""), size)
        if wide > 950 / 0.8:
            notes.append(f"подпись {k + 1} «{text}» длинная: кегль сожмётся до {int(size * 950 / wide)} вместо {size} — "
                         "можно разбить на две подписи или строки (\\N)")
        n_words = i1 - i0 + 1
        if n_words > 4 or (n_words == 1 and not ends_sentence((words_p if name == "p" else words)[i1])):
            notes.append(f"подпись {k + 1} «{text}»: {n_words} сл. — правило 2–4 слова")
    first_cap = next((r for r in rows if "src" in r[0]), None)
    title_until = {"src": first_cap[0]["src"], "d": -0.15} if first_cap and n_title < n_a else {"at": "puck", "d": -0.1}

    # ---------- картинки по сценам плана ----------
    def anchor(i):
        """Склейка перед словом i: по подписи, если с него начинается подпись."""
        if i in cap_word:
            return {"cap": cap_word[i], "d": -0.05}
        return {"src": round(times[i], 2), "d": -0.1}

    def at(v):
        if "cap" in v:
            return at(rows[v["cap"] - 1][0]) + v["d"]
        return (TT(v["src"]) if "src" in v else {"puck": puck_at, "b": b_at}[v["at"]]) + v["d"]

    shown = [at(r[0]) for r in rows] + [end]
    for k, r in enumerate(rows):
        if shown[k + 1] - shown[k] < 0.35:
            notes.append(f"подпись {k + 1} «{r[1]}» видна всего {max(shown[k + 1] - shown[k], 0):.2f} с — поправь время или объедини с соседней")

    plan = (ep / "plan.md").read_text(encoding="utf-8") if (ep / "plan.md").exists() else ""
    sub_all = [(i, p) for i, w in enumerate(words) for p in parts(w)]
    marks, pos = [], 0                                   # (начало сцены, сцена)
    for sc in plan_scenes(plan, lang):
        start = None
        if sc["puck"]:
            start = {"at": "puck", "d": -0.1}
        elif not marks:
            start = 0.0
        else:
            for n in (3, 2):
                hit = next((k for k in range(pos, len(sub_all) - n + 1) if [p for _, p in sub_all[k:k + n]] == sc["said"][:n]), None) \
                    if len(sc["said"]) >= n else None
                if hit is not None:
                    pos = hit + 1
                    start = anchor(sub_all[hit][0]) if sub_all[hit][0] else 0.0
                    break
        if start is None:
            notes.append(f"{sc['title']}: не нашёл в тексте, с каких слов она начинается — её картинки не расставлены: {sc['pic_line']}")
            continue
        if marks and (isinstance(start, float) or at(start) < (marks[-1][0] if isinstance(marks[-1][0], float) else at(marks[-1][0])) + 0.3):
            notes.append(f"{sc['title']}: начинается там же, где предыдущая, — её картинки не расставлены: {sc['pic_line']}")
            continue
        marks.append((start, sc))
    if not marks:                                        # плана нет — картинки из frames.md поровну
        frames = (ep / "frames.md").read_text(encoding="utf-8") if (ep / "frames.md").exists() else ""
        pics = list(dict.fromkeys(re.findall(r"^\d+\.\s+`([\w-]+\.(?:png|jpe?g))`", frames, re.M)))
        marks = [(0.0, {"title": "все картинки подряд", "pics": pics, "pic_line": "", "puck": False})]
        notes.append("сцены в plan.md не разобраны — картинки из frames.md расставлены поровну, проверь segments")
    segments, last_pic, used = [], None, 0.0
    cap_starts = [(k + 1, at(r[0])) for k, r in enumerate(rows)]
    for n, (start, sc) in enumerate(marks):
        stop = marks[n + 1][0] if n + 1 < len(marks) else "end"
        t0 = start if isinstance(start, float) else at(start)
        t1 = end if stop == "end" else at(stop)
        pics = sc["pics"] or ([last_pic] if last_pic else [])
        if not sc["pics"]:
            notes.append(f"{sc['title']}: своей картинки нет ({sc['pic_line'] or 'не указана'}) — пока держится предыдущая")
        elif re.sub(r"[\w-]+\.(?:png|jpe?g)|→|\s", "", sc["pic_line"]):
            notes.append(f"{sc['title']}: кроме картинок в плане есть монтаж — {sc['pic_line']}")
        for j, pic in enumerate(pics):
            if j == len(pics) - 1:
                until = stop
            elif sc["puck"] and len(pics) == 2:
                until = {"at": "b", "d": -0.1}
            else:                                        # несколько картинок в сцене — делим по ближайшей подписи
                want = t0 + (t1 - t0) * (j + 1) / len(pics)
                inside = [(c, t) for c, t in cap_starts if max(t0, used) + 0.4 < t < t1 - 0.4]
                hit = min(inside, key=lambda x: abs(x[1] - want)) if inside else None
                until = {"cap": hit[0], "d": -0.05} if hit else round(max(want, used + 0.4), 2)
                used = hit[1] if hit else until
            zoom = [1.0, 1.06] if len(segments) % 2 == 0 else [1.06, 1.0]
            segments.append({"img": f"{args.pics}/{pic}", "until": until, "zoom": zoom, "focus": [0.5, 0.45]})
            last_pic = pic
    if not segments:
        notes.append("картинок нет ни в plan.md, ни в frames.md — впиши segments руками")

    # ---------- запись ----------
    cfg = {
        "file": f"{script['id']}-{lang}.mp4",
        "narrator": str(wavs["main"].relative_to(ep)),
        "narrator_sha1": hashlib.sha1(wavs["main"].read_bytes()).hexdigest(),
        "puck": str(wavs["second"].relative_to(ep)),
        "cuts": sorted(cuts),
        "a_end": a_end, "split": split, "speech_end": speech_end,
        "puck_from": p_from, "puck_len": puck_len, "puck_gap": puck_gap, "b_gap": b_gap, "tail": tail,
        "segments": segments,
        "overlays": [],
        "sfx": [],
        "style": STYLE,
        "title": {"text": title, "until": title_until},
        "first_line": {"from": {"src": take.phrases[0][0]}, "to": {"src": next(p[1] for p in take.phrases if p[1] > times[n_title - 1])},
                       "text": " ".join(words_a[:n_title])},
        "captions": rows,
        "_notes": notes,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(dump(cfg), encoding="utf-8")

    # ---------- отчёт ----------
    print(f"Дубль {wavs['main'].name}: {take.seconds:.2f} с; граница А/Б {how}: А кончается в {a_end:.2f}, Б с {b_on:.2f} (split {split:.2f})")
    print("Резы (пауза была → стала):")
    for p0, p1 in take.pauses:
        cut = sum(b - a for a, b in cuts if p0 <= a and b <= p1)
        mark = "  ← пауза перед частью Б, её задаёт сборщик" if (p0, p1) == split_pause else ""
        if cut or mark:
            print(f"  {p0:6.2f}–{p1:6.2f}  {p1 - p0:.2f} → {p1 - p0 - cut:.2f}{mark}")
    print(f"Вырезано тишины: {sum(b - a for a, b in cuts):.2f} с. Ролик выйдет ≈ {end:.2f} с: второй голос в {puck_at:.2f}, часть Б в {b_at:.2f}")
    print(f"Заголовок до {at(title_until):.2f}: {title}")
    print("Подписи (время в готовом ролике):")
    for k, r in enumerate(rows):
        print(f"  {k + 1:2d}  {at(r[0]):6.2f}  {r[1]}")
    print("Картинки:")
    for s in segments:
        print(f"  {s['img']}  до {json.dumps(s['until'], ensure_ascii=False)}")
    print(f"Проверить глазами ({len(notes)}):" if notes else "Замечаний нет.")
    for n in notes:
        print("  - " + n)
    print(f"Настройки: {out}")


if __name__ == "__main__":
    main()
