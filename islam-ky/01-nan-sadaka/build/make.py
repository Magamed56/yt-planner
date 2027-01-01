#!/usr/bin/env python3
"""Весь выпуск одной командой: голос → времена → сцены → звуки → подписи → ролик и проверка.

    python3 -I islam-ky/01-nan-sadaka/build/make.py <папка с голосом> <папка сборки> [--asr <python> <папка модели>]
                                                     [--question 2] [--salawat 2] [--stub]

В папке с голосом — ky-nan-sadaka-main.wav и ky-nan-sadaka-second.wav. Времена слов берутся из words.json рядом с ними; нет его —
распознаёт asr_ky.py (нужен --asr). --stub — собрать на заглушке вместо голоса. Повторный запуск перерисовывает только те сцены,
у которых поменялись времена, картинки или код. Готовое: <папка сборки>/KY/ky-nan-sadaka.mp4, лист кадров — <папка сборки>/sheet.jpg.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
EP, ROOT = HERE.parent, HERE.parents[2]
sys.path.insert(0, str(HERE))
PY = [sys.executable, "-I"]
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("voice"), ap.add_argument("out")
ap.add_argument("--asr", nargs=2, metavar=("PYTHON", "MODEL"))
ap.add_argument("--question", default="1"), ap.add_argument("--salawat", default="1"), ap.add_argument("--stub", action="store_true")
ap.add_argument("--check", action="store_true", help="только проверка готового ролика")
a = ap.parse_args()
VOICE, OUT = Path(a.voice).resolve(), Path(a.out).resolve()
WORK = OUT / "ep"
W, H = 1080, 1920


def run(*cmd):
    r = subprocess.run([str(c) for c in cmd])
    if r.returncode:
        sys.exit(f"остановка: {Path(str(cmd[2] if str(cmd[0]) == sys.executable else cmd[0])).name}")


def source_lines():
    """Строка источника: одна и та же плашка, внизу (пересказ хадиса) и между подбородком и кистью (финал)."""
    zone = json.loads((ROOT / "islam-ky/profile.json").read_text(encoding="utf-8"))["frame"]
    text = json.loads((EP / "script.json").read_text(encoding="utf-8"))["source_line"]
    f = ImageFont.truetype(FONT, 42)
    x0, y0, x1, y1 = f.getbbox(text)
    w, h = x1 - x0, y1 - y0
    cx = (60 + W - zone["right_free"]) // 2
    for name, bottom in (("low", zone["source_line_bottom_max"] - 2), ("final", 1258)):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        box = (cx - w // 2 - 22, bottom - h - 14, cx + w // 2 + 22, bottom)
        sh = Image.new("L", (W, H), 0)
        ImageDraw.Draw(sh).rounded_rectangle(box, 20, fill=150)
        im.paste(Image.new("RGBA", (W, H), (22, 20, 34, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(1)))
        im.putalpha(sh.filter(ImageFilter.GaussianBlur(1)))
        ImageDraw.Draw(im).text((cx - w / 2 - x0, box[1] + 7 - y0), text, font=f, fill=(255, 244, 226, 255))
        im.save(WORK / f"overlays/source-{name}.png")
        print(f"источник {name}: y {box[1]}–{box[3]}, x {box[0]}–{box[2]}")


def scenes():
    """Рисует сцены по очереди (один процесс); готовые с тем же отпечатком пропускает. Потом склеивает без пережатия."""
    import draw
    T = json.loads((WORK / "build/times.json").read_text(encoding="utf-8"))
    draw.check_pictures(T["scenes"])
    code = hashlib.sha1((HERE / "draw.py").read_bytes() + (HERE / "kit.py").read_bytes()).hexdigest()
    (WORK / "overlays").mkdir(exist_ok=True)
    for name, s in T["scenes"].items():
        mp4, mark = WORK / f"overlays/{name}.mp4", WORK / f"overlays/{name}.mark"
        pics = [(p, hashlib.sha1((EP / f"frames/{p}.png").read_bytes()).hexdigest()) for p in draw.NEED[name]] + [(c.name, hashlib.sha1(c.read_bytes()).hexdigest()) for c in sorted((HERE / "cut").glob(f"{draw.NEED[name][0][:3]}*.png"))]
        key = hashlib.sha1(json.dumps([code, s, pics, {k: v[s["f0"]:s["f1"]] for k, v in T["mouth"].items()}]).encode()).hexdigest()
        if mp4.exists() and mark.exists() and mark.read_text() == key:
            continue
        run(*PY, HERE / "draw.py", OUT, name)
        mark.write_text(key)
    (WORK / "overlays/all.txt").write_text("".join(f"file '{WORK}/overlays/{n}.mp4'\n" for n in T["scenes"]), encoding="utf-8")
    run("ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", WORK / "overlays/all.txt", "-c", "copy", WORK / "overlays/all.mp4")


def grab(path, frames, size=(W, H)):
    """Кадры ролика по номерам → список массивов."""
    sel = "+".join(f"eq(n\\,{n})" for n in frames)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-vf", f"select='{sel}',scale={size[0]}:{size[1]}", "-vsync", "0", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return list(np.frombuffer(raw, np.uint8).reshape(-1, size[1], size[0], 3))


def check():
    """Техника и зоны: размер, частота, длина, чёрные кадры, громкость, где на самом деле стоят подписи."""
    mp4 = OUT / "KY/ky-nan-sadaka.mp4"
    T = json.loads((WORK / "build/times.json").read_text(encoding="utf-8"))
    cfg = json.loads((WORK / "build/ky.json").read_text(encoding="utf-8"))
    p = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate,nb_frames,duration", "-of", "json", str(mp4)], capture_output=True, text=True, check=True).stdout)["streams"]
    v = next(s for s in p if s["codec_type"] == "video")
    print(f"ролик: {v['width']}×{v['height']}, {v['r_frame_rate']} к/с, {v['nb_frames']} кадров, {float(v['duration']):.2f} с")
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(mp4), "-vf", "blackdetect=d=0.04:pix_th=0.06", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    tail = err.rsplit("Summary:", 1)[1]
    print("чёрные кадры:", "есть!" if "black_start" in err else "нет", "· громкость", tail.split("I:")[1].split("LUFS")[0].strip(), "LUFS · пик", tail.split("Peak:")[1].split("dBFS")[0].strip(), "dBFS")
    shots = [round((cfg["title"]["until"] * 0.5) * FPS_)] + [round((c[0] + 0.15) * FPS_) for c in cfg["captions"]]
    clean, full = grab(OUT / "master/video-ky.mp4", shots), grab(mp4, shots)
    top, low, left, right = H, 0, W, 0
    for m, f in zip(clean, full):
        d = np.abs(m[:700].astype(int) - f[:700].astype(int)).max(2) > 70
        ys, xs = np.where(d)
        if len(ys):
            top, low, left, right = min(top, ys.min()), max(low, ys.max()), min(left, xs.min()), max(right, xs.max())
    print(f"подписи на кадрах: y {top}–{low} (надо 250–422), x {left}–{right} (надо до 888)", "" if top >= 244 and low <= 424 and right <= 892 else "  ! вне зоны")
    f0s = [s["f0"] for s in T["scenes"].values()] + [T["frames"]]
    pick = sorted({min(a_ + round((b_ - a_) * q), T["frames"] - 1) for a_, b_ in zip(f0s, f0s[1:]) for q in (0.12, 0.5, 0.88)})
    tiles = grab(mp4, pick, (270, 480))
    cols = 9
    sheet = Image.new("RGB", (cols * 270, -(-len(tiles) // cols) * 480))
    for i, t in enumerate(tiles):
        sheet.paste(Image.fromarray(t), (i % cols * 270, i // cols * 480))
    sheet.save(OUT / "sheet.jpg", quality=88)
    print("лист кадров:", OUT / "sheet.jpg")


FPS_ = 24
if not a.check:
    OUT.mkdir(parents=True, exist_ok=True)
    if a.stub:
        run(*PY, HERE / "stub.py", VOICE)
    words = VOICE / "words.json"
    wavs = [VOICE / f"ky-nan-sadaka-{w}.wav" for w in ("main", "second")]
    gone = [str(w) for w in wavs if not w.exists()]
    if gone:
        sys.exit("нет голоса:\n  " + "\n  ".join(gone))
    if not words.exists() or any(w.stat().st_mtime > words.stat().st_mtime + 1 for w in wavs):
        if not a.asr:
            sys.exit(f"нет свежего {words}: добавь --asr <python> <папка модели>")
        run(a.asr[0], "-I", HERE / "asr_ky.py", a.asr[1], VOICE, words)
    run(*PY, HERE / "voice.py", VOICE, words, OUT, "--question", a.question, "--salawat", a.salawat)
    scenes()
    source_lines()
    run(*PY, HERE / "sounds.py", OUT)
    run(*PY, "-X", "cpu_count=1", ROOT / "shorts/build/story.py", "ky", WORK, OUT)
check()
