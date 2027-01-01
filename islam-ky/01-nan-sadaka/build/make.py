#!/usr/bin/env python3
"""Весь выпуск одной командой: голос → времена → сцены → звуки → подписи → ролик и проверка.

    python3 -I islam-ky/01-nan-sadaka/build/make.py <папка с голосом> <папка сборки> [--asr <python> <папка модели>]
                                                     [--question 1|2] [--salawat 1|2] [--stub]

В папке с голосом — ky-nan-sadaka-main.wav и ky-nan-sadaka-second.wav. Времена слов берутся из words.json рядом с ними; нет его —
распознаёт asr_ky.py (нужен --asr). Вопрос и салават по умолчанию — вторые варианты записи. --stub — собрать на заглушке вместо голоса. Повторный запуск перерисовывает только те сцены,
у которых поменялись времена, картинки или их код. Готовое: <папка сборки>/KY/ky-nan-sadaka.mp4, лист кадров — <папка сборки>/sheet.jpg.
"""
import argparse
import hashlib
import inspect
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
ap.add_argument("--question", default="2"), ap.add_argument("--salawat", default="2"), ap.add_argument("--stub", action="store_true")
ap.add_argument("--check", action="store_true", help="только проверка готового ролика")
a = ap.parse_args()
VOICE, OUT = Path(a.voice).resolve(), Path(a.out).resolve()
WORK = OUT / "ep"
W, H = 1080, 1920


def run(*cmd):
    r = subprocess.run([str(c) for c in cmd])
    if r.returncode:
        sys.exit(f"остановка: {Path(str(cmd[2] if str(cmd[0]) == sys.executable else cmd[0])).name}")


def source_plate():
    """Плашка источника вверху кадра: «Хадистин мааниси» (пометка, что это пересказ) и под ней — откуда хадис."""
    zone = json.loads((ROOT / "islam-ky/profile.json").read_text(encoding="utf-8"))["frame"]
    rows = [("Хадистин мааниси", 36, (255, 222, 150, 255)), (json.loads((EP / "script.json").read_text(encoding="utf-8"))["source_line"], 46, (255, 244, 226, 255))]
    fonts = [ImageFont.truetype(FONT, size) for _, size, _ in rows]
    cx, top = zone["source_center_x"], zone["source_top"]
    half = max(f.getlength(t) for f, (t, _, _) in zip(fonts, rows)) / 2 + 30
    box = (round(cx - half), top, round(cx + half), top + 142)
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).rounded_rectangle(box, 28, fill=158)
    im = Image.new("RGBA", (W, H), (22, 20, 34, 0))
    im.putalpha(sh.filter(ImageFilter.GaussianBlur(1)))
    for f, (text, _, color), y in zip(fonts, rows, (top + 50, top + 111)):
        ImageDraw.Draw(im).text((cx, y), text, font=f, fill=color, anchor="ms")
    im.save(WORK / "overlays/source.png")
    print(f"плашка источника: y {box[1]}–{box[3]}, x {box[0]}–{box[2]}")


def scenes():
    """Рисует сцены по очереди (один процесс); готовые с тем же отпечатком пропускает. Потом склеивает без пережатия."""
    import draw
    T = json.loads((WORK / "build/times.json").read_text(encoding="utf-8"))
    draw.check_pictures(T["scenes"])
    own = {n: inspect.getsource(c) for n, c in draw.SCENES.items()}
    common = (HERE / "draw.py").read_text(encoding="utf-8") + (HERE / "kit.py").read_text(encoding="utf-8")
    for src in own.values():
        common = common.replace(src, "")                     # код самой сцены считается отдельно: правка одной не перерисовывает остальные
    (WORK / "overlays").mkdir(exist_ok=True)
    order = list(T["scenes"])
    for name, s in T["scenes"].items():
        near = [name] + ([order[order.index(name) - 1]] if name in draw.DISSOLVE else [])      # при мягком входе в сцене виден и конец предыдущей
        near += [u for n in near for u in draw.USES.get(n, [])]
        mp4, mark = WORK / f"overlays/{name}.mp4", WORK / f"overlays/{name}.mark"
        pics = [(p, hashlib.sha1((EP / f"frames/{p}.png").read_bytes()).hexdigest()) for n in near for p in draw.NEED[n]]
        pics += [(c.name, hashlib.sha1(c.read_bytes()).hexdigest()) for n in near for c in sorted((HERE / "cut").glob(f"{draw.NEED[n][0][:3]}*.png"))]
        talk = {k: v[min(T["scenes"][n]["f0"] for n in near):s["f1"]] for k, v in T["mouth"].items()}
        key = hashlib.sha1(json.dumps([common, [own[n] for n in near], [T["scenes"][n] for n in near], pics, talk]).encode()).hexdigest()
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
    zone = json.loads((ROOT / "islam-ky/profile.json").read_text(encoding="utf-8"))["frame"]
    top, low, left, right = H, 0, W, 0
    y0, y1 = zone["captions_top"] - 60, zone["captions_bottom_max"] + 60
    for m, f in zip(clean, full):
        ys, xs = np.where(np.abs(m[y0:y1].astype(int) - f[y0:y1].astype(int)).max(2) > 70)
        if len(ys):
            top, low, left, right = min(top, ys.min() + y0), max(low, ys.max() + y0), min(left, xs.min()), max(right, xs.max())
    good = top >= zone["captions_top"] and low <= zone["captions_bottom_max"] + 6 and right <= zone["captions_right_max"]
    print(f"подписи на кадрах: y {top}–{low} (полоса {zone['captions_top']}–{zone['captions_bottom_max']} и обводка 6), x {left}–{right} (надо до {zone['captions_right_max']})", "" if good else "  ! вне зоны")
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
    source_plate()
    run(*PY, HERE / "sounds.py", OUT)
    run(*PY, "-X", "cpu_count=1", ROOT / "shorts/build/story.py", "ky", WORK, OUT)
check()
