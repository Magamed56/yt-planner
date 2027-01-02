#!/usr/bin/env python3
"""Сборка глав tag / plane / transfer: времена → 3D → живые картинки → звуки → глава.

    python3 -I long/01-suitcase/build/road_build.py <tag|plane|transfer> [--draft <папка>] [--step times,3d,live,cut,sfx,join] [--only имя,имя] [--lang ru|en]

Без --draft: настоящий голос, 3D 1080p30, клипы в long/01-suitcase/render/, глава в out/chapters/.
С --draft:   всё складывается в <папку>, 3D 960×540@15, вместо записи голоса при её отсутствии — заглушка.
--only — только названные живые клипы и вставки (например desk,joke).
Сцены читают только timeline.json, поэтому 3D рендерится из временной папки-зеркала, где он = timeline-ru.json.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
EP, LONG = HERE.parent, HERE.parents[1]
LANG = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "ru"
SCENE = {"frag": "scene", "hotel": "scene-hotel", "tag": "scene-noread", "plane": "scene-load", "transfer": "scene-transfer"}
# живые клипы: файл приёма, режим → render/<глава>-ru-<режим>.mp4
LIVE = {"frag": [], "hotel": [], "tag": [("tag_closeup", "crumple"), ("tag_closeup", "smooth"), ("tag_operator", "desk"), ("tag_operator", "hero"), ("tag_closeup", "joke")],
        "plane": [("plane_cart", "cart"), ("plane_hold", "stack"), ("plane_hold", "tetris"), ("plane_window", "window"), ("plane_cart", "wave"), ("plane_window", "bye")],
        "transfer": [("transfer_run", "alarm"), ("transfer_run", "burst"), ("transfer_split", "split"), ("transfer_ten", "ten"), ("transfer_gate", "gate")]}
# вставки из уже готовых 3D-клипов: имя → (файл, секунда, с, по)
CUT = {"tag": {"lasers": ("fragment", 13.75, "around-0.1", "robots-0.08"), "robots": ("hotel", "crane+1.1", "robots-0.08", "ct-0.08"), "ct": ("fragment", 20.9, "ct-0.08", "hero-0.05")}}
FF = ["ffmpeg", "-hide_banner", "-v", "error", "-y"]
X264 = ["-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", "-threads", "2"]


def render3d(ch, out, draft):
    src, dst = EP / SCENE[ch], out / (f"{ch}-{LANG}-3d.mp4" if ch != "hotel" else f"hotel-{LANG}.mp4")
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        mirror, fr, raw = Path(tmp) / "scene", Path(tmp) / "frames", Path(tmp) / "raw.mp4"
        mirror.mkdir(); fr.mkdir()
        for f in src.iterdir():
            if not f.name.startswith("timeline"):
                os.symlink(f, mirror / f.name)
        shutil.copy(src / f"timeline-{LANG}.json", mirror / "timeline.json")
        size = ["--width", "960", "--height", "540", "--fps", "15"] if draft else ["--fps", "30"]
        subprocess.run(["node", "render.mjs", str(mirror), "--shared", str(EP / "scene"), "--out", str(raw), "--workers", "2", "--tmp", str(fr), *size], check=True, cwd=LONG / "render")
        subprocess.run([*FF, "-i", str(raw), "-vf", "scale=1920:1080:flags=lanczos,tpad=stop_mode=clone:stop_duration=0.3,fps=30", *X264, str(dst)], check=True)


def main():
    a = sys.argv[1:]
    ch = a[0]
    opt = {a[i]: a[i + 1] for i in range(1, len(a), 2)}
    steps = opt.get("--step", "times,3d,live,cut,sfx,join").split(",")
    only = opt["--only"].split(",") if "--only" in opt else None
    src = EP / "chapters" / f"{ch}-{LANG}.json"
    C = json.loads(src.read_text(encoding="utf-8"))
    draft, render, conf = "--draft" in opt, EP / "render", src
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
        for s in C["sfx"]:
            s["file"] = str(work / "sfx" / Path(s["file"]).name) if Path(s["file"]).name.startswith(f"{ch}_") else full(s["file"])
        C["out"] = str(work / f"{ch}-{LANG}.mp4")
        conf = work / f"{ch}-{LANG}.json"
        render.mkdir(parents=True, exist_ok=True)
        conf.write_text(json.dumps(C, ensure_ascii=False, indent=1), encoding="utf-8")
    render.mkdir(parents=True, exist_ok=True)
    extra = ["--draft"] if draft else []
    times = conf.with_name(f"{ch}-{LANG}-times.json")
    sys.path.insert(0, str(HERE))
    import road_kit as K
    if "times" in steps:
        subprocess.run([sys.executable, "-I", str(LONG / "build" / "chapter.py"), str(conf), "--times", *extra], check=True)
    if "3d" in steps:
        render3d(ch, render, draft)
    if "live" in steps:
        for mod, mode in LIVE[ch]:
            if only is None or mode in only:
                subprocess.run([sys.executable, "-I", str(HERE / f"{mod}.py"), mode, str(render / f"{ch}-{LANG}-{mode}.mp4"), "--times", str(times), "--lang", LANG], check=True)
    if "cut" in steps:
        T = K.Times(ch, path=times)
        for name, (film, at, t0, t1) in CUT.get(ch, {}).items():
            if only is not None and name not in only:
                continue
            f, tl = EP / "render" / f"{film}.mp4", EP / "scene-hotel" / "timeline-ru.json"
            if film == "hotel":
                f = EP / "render" / "hotel-ru.mp4"
                if not f.exists():
                    if not draft:
                        sys.exit("нет render/hotel-ru.mp4 — сначала глава hotel")
                    f, tl = work.parents[1] / "hotel" / "draft_hotel.mp4", EP / "scene-hotel" / "timeline.json"
                at = json.loads(tl.read_text())["crane"] + float(at.split("+")[1])
            n = round(T(t1) * 30) - round(T(t0) * 30) + 2
            subprocess.run([*FF, "-ss", f"{at:.3f}", "-i", str(f), "-vf", "fps=30,scale=1920:1080:flags=lanczos", "-an", "-frames:v", str(n), *X264, str(render / f"{ch}-{LANG}-{name}.mp4")], check=True)
    if "sfx" in steps and (HERE / f"sfx_{ch}.py").exists():
        subprocess.run([sys.executable, "-I", str(HERE / f"sfx_{ch}.py"), str(work / "sfx" if draft else EP / "audio" / "sfx" / ("" if LANG == "ru" else LANG)), "--times", str(times)], check=True)
    if "join" in steps:
        subprocess.run([sys.executable, "-I", str(LONG / "build" / "chapter.py"), str(conf), *extra], check=True)


if __name__ == "__main__":
    main()
