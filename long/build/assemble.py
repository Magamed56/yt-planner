#!/usr/bin/env python3
"""Сборка фрагмента или ролика 16:9: немое видео + голоса + шумы + субтитры → MP4.

    python3 -I long/build/assemble.py <config.json>

Настройки (пути — от папки файла настроек):
  "video"     немое видео (рендер сцены)
  "out"       готовый MP4
  "voice"     [{"file", "at", "from"?, "to"?, "gain"?, "pan"?, "room"?}]   — голоса; from/to вырезают кусок дубля
  "sfx"       [{"file", "at", "to"?, "gain"?, "pan"?, "fade"?: [нарастание, спад], "loop"?: true, "duck"?: true}]
              loop — повторять до "to"; duck — приглушать под голосом (фоны)
  "captions"  [[начало, конец, "текст *жёлтым*"], ...]
  "style"     {"size", "bottom", "outline", "shadow", "maxw"}
  "lufs"      целевая громкость (по умолчанию −14)

Голос не ускоряется и не меняется по высоте; фоны уходят под голос сами (duck).
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import ImageFont

SR = 48000
W, H = 1920, 1080
YEL = "&H0000D7FF&"
FONT_FILE = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"

cfg_path = Path(sys.argv[1]).resolve()
CFG = json.loads(cfg_path.read_text(encoding="utf-8"))
BASE = cfg_path.parent
S = {"size": 80, "bottom": 80, "outline": 7, "shadow": 3, "maxw": 1560, **CFG.get("style", {})}


def path(p):
    p = Path(p)
    return p if p.is_absolute() else (BASE / p).resolve()


def run(cmd, **kw):
    try:
        return subprocess.run(cmd, check=True, capture_output=True, **kw)
    except subprocess.CalledProcessError as e:
        err = e.stderr if isinstance(e.stderr, str) else e.stderr.decode("utf-8", "replace")
        sys.exit("ffmpeg не справился:\n" + " ".join(map(str, cmd))[:600] + "\n" + err[-1500:])


def probe(p):
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
               "stream=nb_read_frames,r_frame_rate", "-of", "json", str(p)], text=True).stdout
    st = json.loads(out)["streams"][0]
    a, b = st["r_frame_rate"].split("/")
    return int(st["nb_read_frames"]), int(a) / int(b)


def load(item):
    """Файл → стерео float 48 кГц (numpy, n×2)."""
    cmd = ["ffmpeg", "-hide_banner", "-v", "error"]
    if "from" in item:
        cmd += ["-ss", str(item["from"])]
    if "to_src" in item:
        cmd += ["-to", str(item["to_src"])]
    af = ["aresample=48000"]
    if item.get("room"):
        af.append("apad=pad_dur=0.4,aecho=0.85:0.7:23|47|71:0.22|0.14|0.08")
    cmd += ["-i", str(path(item["file"])), "-af", ",".join(af), "-ac", "2", "-f", "f32le", "-"]
    return np.frombuffer(run(cmd).stdout, dtype="<f4").reshape(-1, 2).astype(np.float64)


def place(bus, y, item, total):
    g = 10 ** (item.get("gain", 0) / 20)
    pan = item.get("pan", 0.0)                                   # −1 слева … +1 справа, 0 — по центру без потери
    gl, gr = np.cos((pan + 1) * np.pi / 4) * np.sqrt(2), np.sin((pan + 1) * np.pi / 4) * np.sqrt(2)
    at = item.get("at", 0.0)
    if item.get("loop"):
        need = int((item.get("to", total) - at) * SR)
        y = np.tile(y, (need // len(y) + 1, 1))[:need]
    elif "to" in item:
        y = y[:max(int((item["to"] - at) * SR), 0)]
    y = y * g * np.array([gl, gr])
    fin, fout = item.get("fade", [0.0, 0.0])
    for n, ramp in ((int(fin * SR), np.linspace(0, 1, max(int(fin * SR), 1))), (int(fout * SR), np.linspace(1, 0, max(int(fout * SR), 1)))):
        if n and len(y) >= n:
            sl = slice(0, n) if ramp[0] == 0 else slice(len(y) - n, len(y))
            y[sl] *= ramp[:, None]
    i = int(at * SR)
    j = min(len(bus), i + len(y))
    if j > max(i, 0):
        bus[max(i, 0):j] += y[max(-i, 0):j - i]


def follower(voice, depth_db=9.0, thr=0.05):
    """Огибающая голоса → множитель для фонов: под речью тише на depth_db, отпускает ~0,35 с."""
    block = 480
    n = len(voice) // block
    rms = np.sqrt((voice[:n * block] ** 2).reshape(n, block, 2).mean(axis=(1, 2)))
    env = np.zeros(n)
    e = 0.0
    for k in range(n):
        target = min(rms[k] / thr, 1.0)
        e = target if target > e else e + (target - e) * (1 - np.exp(-0.01 / 0.35))
        env[k] = e
    gain = 10 ** (-depth_db * env / 20)
    return np.interp(np.arange(len(voice)), (np.arange(n) + 0.5) * block, gain)[:, None]


def loudness(p):
    err = run(["ffmpeg", "-hide_banner", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"], text=True).stderr
    tail = err.rsplit("Summary:", 1)[1]
    return float(tail.split("I:")[1].split("LUFS")[0]), float(tail.split("Peak:")[1].split("dBFS")[0])


def paint(text):
    out, on = "", False
    for piece in text.split("*"):
        out += (f"{{\\c{YEL}}}" if on else "{\\c&H00FFFFFF&}") + piece if piece else ""
        on = not on
    return out


def fit(text, size, maxw):
    font = ImageFont.truetype(FONT_FILE, size)
    widest = max(font.getlength(line) for line in text.replace("*", "").split("\\N"))
    return size if widest <= maxw else int(size * maxw / widest)


def ts(t):
    t = max(t, 0)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


video = path(CFG["video"])
out = path(CFG["out"])
out.parent.mkdir(parents=True, exist_ok=True)
tmp = out.parent / (out.stem + "_tmp")
tmp.mkdir(exist_ok=True)
frames, fps = probe(video)
total = frames / fps
n = int(total * SR)

# ---------- звук ----------
voice = np.zeros((n, 2))
for v in CFG.get("voice", []):
    place(voice, load(v), v, total)
duck = follower(voice) if CFG.get("voice") else 1.0
under, over = np.zeros((n, 2)), np.zeros((n, 2))
for fx in CFG.get("sfx", []):
    place(under if fx.get("duck") else over, load(fx), fx, total)
mix = voice + under * duck + over
k = int(0.25 * SR)
mix[-k:] *= np.linspace(1, 0, k)[:, None]                        # мягкий выход в конце
peak = float(np.abs(mix).max())
if peak > 0.95:
    mix *= 0.95 / peak
raw = tmp / "mix_raw.wav"
with wave.open(str(raw), "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())
lufs, _ = loudness(raw)
gain = CFG.get("lufs", -14) - lufs
final_wav = tmp / "mix.wav"
run(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-i", str(raw), "-af",
     f"volume={gain:.2f}dB,alimiter=limit=0.84:level=false:attack=4:release=60", "-ar", "48000", str(final_wav)])

# ---------- субтитры ----------
head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Inter ExtraBold,{S['size']},&H00FFFFFF,&H00FFFFFF,&H00141210,&H96000000,0,0,0,0,100,100,0,0,1,{S['outline']},{S['shadow']},2,80,80,{S['bottom']},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
pop = "{\\fad(40,0)\\fscx92\\fscy92\\t(0,90,\\fscx100\\fscy100)}"
caps = CFG.get("captions", [])
events = []
for i, (t0, t1, text) in enumerate(caps):
    t1 = min(t1, caps[i + 1][0] if i + 1 < len(caps) else total)
    events.append(f"Dialogue: 0,{ts(t0)},{ts(t1)},Sub,,0,0,0,,{pop}{{\\fs{fit(text, S['size'], S['maxw'])}}}{paint(text)}")
ass = tmp / "subs.ass"
ass.write_text(head + "\n".join(events) + "\n", encoding="utf-8")

# ---------- склейка ----------
vf = f"subtitles={ass}:fontsdir={Path(FONT_FILE).parent}" if caps else "null"
run(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-i", str(video), "-i", str(final_wav), "-vf", vf,
     "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(round(fps)),
     "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", "-movflags", "+faststart", str(out)])
lufs, peak = loudness(out)
print(f"{out.name}: {frames} кадров, {total:.2f} с, {lufs:.1f} LUFS, пик {peak:.1f} дБ")
