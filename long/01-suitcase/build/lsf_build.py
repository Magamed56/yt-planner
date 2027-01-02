#!/usr/bin/env python3
"""Сборка глав lost / store / final: времена → 3D → живые картинки → звук и субтитры.

    python3 -I long/01-suitcase/build/lsf_build.py <lost|store|final> [--draft <папка>] [--step times,3d,live,join] [--only имя,имя] [--lang ru|en]

Без --draft: настоящий голос, 3D 1080p30, клипы в long/01-suitcase/render/, глава в out/chapters/.
С --draft:   всё складывается в <папку>, 3D 960×540@15, вместо голоса при его отсутствии — заглушка.
--only — только названные живые клипы (например lost-ru-rows).
Сцены count/store/arrive сами не читают ?tl=…, поэтому рендер идёт из временной папки-зеркала, где timeline.json = timeline-ru.json.
"""
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
EP, LONG = HERE.parent, HERE.parents[1]
sys.path.insert(0, str(HERE))
SCENES = {"lost": ("scene-count", "lost-{l}-count-raw"), "store": ("scene-store", "store-{l}-3d"), "final": ("scene-arrive", "final-{l}-3d")}
LIVE = {"lost": ["lost_count", "lost_hall", "lost_desk", "lost_rows", "lost_photo", "lost_note"], "store": ["store_hall", "store_look", "store_pay"], "final": ["final_hall", "final_count", "final_bye"]}


def render3d(ch, lang, out, draft):
    scene, name = SCENES[ch]
    src, dst = EP / scene, out / f"{name.format(l=lang)}.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        mirror, fr = Path(tmp) / "scene", Path(tmp) / "frames"
        mirror.mkdir(); fr.mkdir()
        for f in src.iterdir():
            if f.is_file() and not f.name.startswith("timeline"):
                os.symlink(f, mirror / f.name)
        shutil.copy(src / f"timeline-{lang}.json", mirror / "timeline.json")
        raw = Path(tmp) / "raw.mp4"
        size = ["--width", "960", "--height", "540", "--fps", "15"] if draft else ["--fps", "30"]
        subprocess.run(["node", "render.mjs", str(mirror), "--shared", str(EP / "scene"), "--out", str(raw), "--workers", "1", "--tmp", str(fr), *size], check=True, cwd=LONG / "render")
        subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-i", str(raw), "-vf", "scale=1920:1080:flags=lanczos,tpad=stop_mode=clone:stop_duration=0.3,fps=30",
                        "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", "-threads", "2", str(dst)], check=True)


def main():
    a = sys.argv[1:]
    ch = a[0]
    opt = {a[i]: a[i + 1] for i in range(1, len(a), 2)}
    steps = opt.get("--step", "times,3d,live,join").split(",")
    src = EP / "chapters" / f"{ch}-{opt.get('--lang', 'ru')}.json"
    C = json.loads(src.read_text(encoding="utf-8"))
    draft = "--draft" in opt
    render = EP / "render"
    if draft:
        work = Path(opt["--draft"]).resolve()
        render = work / "render"
        full = lambda q: str((src.parent / q).resolve())
        mine = lambda q: str(render / Path(q).name) if q.startswith("../render/") else full(q)
        C["voice"] = {k: full(v) for k, v in C["voice"].items()}
        C["words"] = {k: full(v) for k, v in C["words"].items()}
        C["timelines"] = {full(k): v for k, v in C["timelines"].items()}
        for s in C["shots"]:
            s["clip"] = mine(s["clip"])
        for x in C["sfx"]:
            x["file"] = full(x["file"])
        C["out"] = str(work / f"{ch}-{C['lang']}.mp4")
        src = work / f"{ch}-{C['lang']}.json"
        render.mkdir(parents=True, exist_ok=True)
        src.write_text(json.dumps(C, ensure_ascii=False, indent=1), encoding="utf-8")
    run = [sys.executable, "-I", str(LONG / "build/chapter.py"), str(src)] + (["--draft"] if draft else [])
    if "times" in steps:
        subprocess.run(run + ["--times"], check=True)
    if "3d" in steps:
        render3d(ch, C["lang"], render, draft)
    if "live" in steps:
        from lsf_kit import Shot
        only = opt.get("--only", "").split(",") if "--only" in opt else None
        for m in LIVE[ch]:
            if only and not (HERE / f"lsf_{m}.py").exists():
                continue
            for clip, make in importlib.import_module(f"lsf_{m}").CLIPS.items():
                clip = clip.format(l=C["lang"])
                if only and clip not in only:
                    continue
                S = Shot(src, clip, render)
                frame = make(S)
                if "--stills" in opt:
                    S.still(frame, [float(x) if x[0].isdigit() else S.t(x) for x in opt["--stills"].split(",")], render / "stills")
                else:
                    S.write(frame)
    if "join" in steps:
        subprocess.run(run, check=True)


main()
