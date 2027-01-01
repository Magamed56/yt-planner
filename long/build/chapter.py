#!/usr/bin/env python3
"""Глава длинного ролика: разметка текста + голос → времена, субтитры, настройки для assemble.py.

    python3 -I long/build/chapter.py <глава.json> [--times] [--draft]

--times — только посчитать времена и записать якоря (<папка>/<id>-<язык>-times.json), без сборки видео.
--draft — если записи голоса ещё нет, подставить заглушку (тихий гул с прикидкой времён слов), чтобы собрать и проверить картинку.

Файл главы (пути — от папки файла):
  "id", "lang"
  "voice"   {"main": wav, "second": wav}, "words": {"main": json, "second": json}   — json из shorts/build/asr_words.py
  "lines"   [{"speaker": "main"|"second", "gap"?: пауза перед репликой, "pan"?, "text": "разметка"}, ...]
            разметка: *жёлтое*, | — новая строка субтитров, {@имя} — якорь на следующем слове,
            {+0.8} / {-0.3} — удлинить / укоротить тишину перед следующим словом (голос не растягивается)
  "lead"    тишина до первой реплики, "tail" — после последней
  "timelines" {"../scene-hotel/timeline-ru.json": {"origin"?: "якорь", "stop": "trouble+0.4", "end": "END"}}  — якоря 3D-сцены;
              origin — момент главы, с которого начинается сцена (её ноль)
  "marks"   {"имя": "другой+0.5"} — свои якоря
  "shots"   [{"at": "имя+0.2" | число, "clip": mp4, "origin"?: момент главы, где у клипа ноль (по умолчанию 0) | "from"?: секунда клипа} |
             {"at", "still": png, "keys": [[доля 0..1, cx, cy, zoom], ...], "swap"?: [png2, "якорь", кадров]}]
  "sfx"     как в assemble.py, но "at"/"to" можно писать якорем: "slot-0.1"
  "out"     готовый MP4 главы
"""
import difflib
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FPS = 30


def norm(w):
    return re.sub(r"[^\w]", "", w.lower().replace("ё", "е"))


def read(p):
    with wave.open(str(p)) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        y = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
    return sr, y.reshape(-1, ch).mean(1)


def align(script, heard):
    """Времена слов сценария по распознанным словам (распознаватель ошибается — сверяем порядком и похожестью)."""
    n, m = len(script), len(heard)
    sim = [[difflib.SequenceMatcher(None, a, b[1]).ratio() for b in heard] for a in script]
    best = np.zeros((n + 1, m + 1))
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            s = sim[i][j] if sim[i][j] > 0.45 else -1
            best[i][j] = max(best[i + 1][j + 1] + s, best[i + 1][j], best[i][j + 1])
    times, i, j = [None] * n, 0, 0
    while i < n and j < m:
        s = sim[i][j] if sim[i][j] > 0.45 else -1
        if s > 0 and best[i][j] == best[i + 1][j + 1] + s:
            times[i] = heard[j][0]; i += 1; j += 1
        elif best[i][j] == best[i + 1][j]:
            i += 1
        else:
            j += 1
    return times


def fake(path, toks):
    """Заглушка голоса: гул вместо слов и прикидка их времён (≈2,6 слова/с)."""
    sr, t, words, y = 24000, 0.1, [], []
    y.append(np.zeros(int(0.1 * sr)))
    for i, w in enumerate(toks):
        d = 0.13 + 0.05 * len(norm(w["text"]))
        tail = w["text"].rstrip("*")[-1:]
        gap = {",": 0.22, ":": 0.35, "—": 0.3, ".": 0.5, "!": 0.45, "?": 0.5, "…": 0.7}.get(tail, 0.03) + (0.6 if w.get("last") else 0)
        words.append([round(t, 3), norm(w["text"])])
        y += [np.sin(np.arange(int(d * sr)) * 0.06) * 0.05 * np.hanning(int(d * sr)) ** 0.2, np.zeros(int(gap * sr))]
        t += d + gap
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.concatenate(y) * 32767).astype("<i2").tobytes())
    path.with_suffix(".json").write_text(json.dumps([{"words": words}], ensure_ascii=False))
    return path, path.with_suffix(".json")


class Voice:
    def __init__(self, wav, words):
        self.path = wav
        self.sr, y = read(wav)
        b = int(self.sr * 0.01)
        k = len(y) // b
        self.db = 20 * np.log10(np.sqrt((y[:k * b] ** 2).reshape(k, b).mean(1)) + 1e-6)
        self.loud = self.db > -42
        self.dur = len(y) / self.sr
        self.heard = [[t, norm(w)] for t, w in json.loads(Path(words).read_text(encoding="utf-8"))[0]["words"] if norm(w)]

    def silence(self, t0, t1):
        """Самая длинная тишина между t0 и t1 → (начало, конец); если её нет — самое тихое место."""
        a, b = max(int(t0 * 100), 0), min(int(t1 * 100), len(self.loud))
        run, top = None, None
        for k in range(a, b + 1):
            if k < b and not self.loud[k]:
                run = k if run is None else run
            elif run is not None:
                if top is None or k - run > top[1] - top[0]:
                    top = (run, k)
                run = None
        if top is None:
            k = a + int(np.argmin(self.db[a:b])) if b > a else a
            top = (k, k)
        return top[0] / 100, top[1] / 100


def parse(text):
    """Разметка → [{слово, строка, yellow, anchors, pause}], строки субтитров."""
    toks, line, yellow, anchors, pause = [], 0, False, [], 0.0
    for m in re.finditer(r"\{([^}]*)\}|(\|)|(\*)|([^\s|*{}]+)", text):
        tag, bar, star, word = m.groups()
        if tag is not None:
            if tag[0] == "@":
                anchors.append(tag[1:])
            else:
                pause += float(tag)
        elif bar:
            line += 1
        elif star:
            yellow = not yellow
        else:
            glue = m.start() > 0 and not text[m.start() - 1].isspace() and text[m.start() - 1] in "*}"
            if not norm(word) and toks:                          # тире и отдельные знаки — к предыдущему слову
                toks[-1]["text"] += ("" if glue else " ") + word
                continue
            toks.append({"text": word, "line": line, "yellow": yellow, "anchors": anchors, "pause": pause})
            anchors, pause = [], 0.0
    return toks, anchors


def main():
    p = Path(sys.argv[1]).resolve()
    C = json.loads(p.read_text(encoding="utf-8"))
    base, name = p.parent, f"{C['id']}-{C['lang']}"
    rel = lambda q: (base / q).resolve()
    lines = [dict(l, toks=parse(l["text"])[0], rest=parse(l["text"])[1]) for l in C["lines"]]
    voices = {}
    for k, v in C["voice"].items():
        wav, words = rel(v), rel(C["words"][k])
        if not (wav.exists() and words.exists()):
            if "--draft" not in sys.argv:
                sys.exit(f"{name}: нет голоса {wav.name} или его слов {words.name} (для черновика — --draft)")
            for l in lines:
                l["toks"][-1]["last"] = True
            wav, words = fake(rel(C["out"]).parent / f"{name}_parts" / f"fake-{k}.wav", [t for l in lines if l["speaker"] == k for t in l["toks"]])
            print(f"{name}/{k}: ГОЛОСА НЕТ — заглушка")
        voices[k] = Voice(wav, words)

    for who, v in voices.items():
        own = [t for l in lines if l["speaker"] == who for t in l["toks"]]
        got = align([norm(t["text"]) for t in own], v.heard)
        known = [i for i, t in enumerate(got) if t is not None]
        miss = [own[i]["text"] for i in range(len(own)) if got[i] is None]
        if miss:
            print(f"{name}/{who}: времена по соседям — {' '.join(miss)}")
        full = np.interp(range(len(own)), known, [got[i] for i in known])
        for t, s in zip(own, full):
            t["src"] = float(s)

    clock, pieces, caps, anchors = C.get("lead", 0.2), [], [], {}
    speakers = {who: [l for l in lines if l["speaker"] == who] for who in voices}
    for li, l in enumerate(lines):
        v, mates, toks = voices[l["speaker"]], speakers[l["speaker"]], l["toks"]
        k = next(i for i, x in enumerate(mates) if x is l)
        start = v.silence(mates[k - 1]["toks"][-1]["src"] + 0.15, toks[0]["src"] + 0.12)[1] if k else v.silence(0, toks[0]["src"] + 0.12)[1]
        stop = v.silence(toks[-1]["src"] + 0.15, mates[k + 1]["toks"][0]["src"] + 0.12)[0] if k + 1 < len(mates) else v.dur
        start = max(start - 0.04, 0)
        stop = min(stop + 0.12, v.dur)
        if k + 1 == len(mates):                                  # хвост тишины в конце файла
            last = np.nonzero(v.loud)[0][-1] / 100
            stop = min(last + 0.2, v.dur)
        clock += l.get("gap", 0.35) if li else 0
        src, at = start, clock
        for i, t in enumerate(toks):
            if t["pause"] and i:
                a, b = v.silence(toks[i - 1]["src"] + 0.12, t["src"] + 0.12)
                d = t["pause"]
                if d < 0:
                    d = -min(-d, max(b - a - 0.12, 0))
                mid = (a + b) / 2
                left, right = (mid, mid) if d >= 0 else (mid + d / 2, mid - d / 2)
                pieces.append({"file": str(v.path), "from": round(src, 3), "to_src": round(left, 3), "at": round(at, 3), "pan": l.get("pan", 0), "gain": l.get("gain", 0)})
                at += left - src + max(d, 0)
                src = right
            t["t"] = at + t["src"] - src
            for a in t["anchors"]:
                anchors[a] = round(t["t"], 3)
        pieces.append({"file": str(v.path), "from": round(src, 3), "to_src": round(stop, 3), "at": round(at, 3), "pan": l.get("pan", 0), "gain": l.get("gain", 0)})
        clock = at + stop - src
        for a in l["rest"]:
            anchors[a] = round(clock, 3)
        for n in sorted({t["line"] for t in toks}):
            ws = [t for t in toks if t["line"] == n]
            s = " ".join(f"*{t['text']}*" if t["yellow"] else t["text"] for t in ws).replace("* *", " ")
            caps.append([round(ws[0]["t"] - 0.05, 3), round(clock + 0.15, 3), s])
    for a, b in zip(caps, caps[1:]):
        a[1] = min(a[1], b[0])
    total = round((clock + C.get("tail", 0.4)) * FPS) / FPS
    anchors["END"] = round(total, 3)
    anchors["VOICE_END"] = round(clock, 3)

    def when(x):
        if isinstance(x, (int, float)):
            return float(x)
        m = re.fullmatch(r"([A-Za-z_]\w*)([+-][\d.]+)?", x)
        if not m or m[1] not in anchors:
            sys.exit(f"{name}: нет якоря «{x}»")
        return anchors[m[1]] + float(m[2] or 0)

    for k, x in C.get("marks", {}).items():
        anchors[k] = round(when(x), 3)
    (base / f"{name}-times.json").write_text(json.dumps({"total": total, "anchors": anchors, "captions": caps}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for f, tl in C.get("timelines", {}).items():
        zero = when(tl.get("origin", 0))
        rel(f).write_text(json.dumps({k: round(when(x) - zero, 3) for k, x in tl.items() if k != "origin"}) + "\n", encoding="utf-8")
    print(f"{name}: {total:.2f} с;", " ".join(f"{k}={v}" for k, v in sorted(anchors.items(), key=lambda z: z[1])))
    if "--times" in sys.argv:
        for a, b, s in caps:
            print(f"  {a:6.2f}–{b:6.2f} {s}")
        return

    # ---------- видеоряд ----------
    work = rel(C["out"]).parent / f"{name}_parts"
    work.mkdir(parents=True, exist_ok=True)
    shots = C["shots"]
    marks = [round(when(s["at"]) * FPS) for s in shots] + [round(total * FPS)]
    files = []
    for i, s in enumerate(shots):
        n = marks[i + 1] - marks[i]
        if n <= 0:
            sys.exit(f"{name}: план {i} пустой ({marks[i]}→{marks[i + 1]})")
        f = work / f"{i:02d}.mp4"
        files.append(f)
        sec = n / FPS
        if "still" in s:
            keys = [[round(k[0] * sec, 3), *k[1:]] for k in s.get("keys", [[0, 960, 540, 1.0], [1, 960, 520, 1.12]])]
            cmd = [sys.executable, "-I", str(HERE / "stills.py"), str(rel(s["still"])), str(f), f"{sec:.4f}", json.dumps(keys)]
            if "swap" in s:
                cmd += ["--swap", str(rel(s["swap"][0])), f"{when(s['swap'][1]) - marks[i] / FPS:.3f}", str(s["swap"][2])]
        else:
            a = round(s["from"] * FPS) if "from" in s else marks[i] - round(when(s.get("origin", 0)) * FPS)
            cmd = ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-i", str(rel(s["clip"])), "-vf",
                   f"trim=start_frame={a}:end_frame={a + n},setpts=PTS-STARTPTS,scale=1920:1080:flags=lanczos,format=yuv420p",
                   "-an", "-r", str(FPS), "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-threads", "2", str(f)]
        subprocess.run(cmd, check=True)
        got = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                                  "stream=nb_read_packets", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout.strip(",\n "))
        if got != n:
            sys.exit(f"{name}: план {i}: {got} кадров вместо {n} — клип короче, чем нужно")
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{f}'\n" for f in files))
    silent = work / "video.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(silent)], check=True)
    sfx = [{**x, "file": str(rel(x["file"])), "at": when(x.get("at", 0)), **({"to": when(x["to"])} if "to" in x else {})} for x in C.get("sfx", [])]
    cfg = {"video": str(silent), "out": str(rel(C["out"])), "voice": pieces, "captions": caps, "sfx": sfx, **{k: C[k] for k in ("style", "lufs") if k in C}}
    f = work / "assemble.json"
    f.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    subprocess.run([sys.executable, "-I", str(HERE / "assemble.py"), str(f)], check=True)


if __name__ == "__main__":
    main()
