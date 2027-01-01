#!/usr/bin/env python3
"""Мандарин, версия 2: один сборщик для русской и английской версий.

Те же три оживлённых клипа и те же звуки. Голос не ускоряется: из дубля вырезается только
мёртвая тишина внутри пауз (cuts), стоп-кадры клипов подгоняются под речь языка.
Запуск: python3 -I make.py <ru|en> <папка клипов> <папка звуков> <папка выпуска>
"""
import json
import os
import subprocess
import sys
import wave
from pathlib import Path

LANG = sys.argv[1]
CLIPS, SFX, OUT = Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
CFG = json.loads((Path(__file__).resolve().parent / f"{LANG}.json").read_text())
for key in ("narrator", "puck"):          # пути в настройках — от папки build
    CFG[key] = str((Path(__file__).resolve().parent / CFG[key]).resolve())
W, H, FPS = 1080, 1920, 24
TMP = OUT / "tmp" / LANG
FAST = os.environ.get("FAST") == "1"
for d in ("master", LANG.upper(), "subs", "audio", "tmp/" + LANG):
    (OUT / d).mkdir(parents=True, exist_ok=True)


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def loudness(path):
    err = run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"]).stderr
    return float(err.rsplit("I:", 1)[1].split("LUFS")[0])


def mean_db(path):
    err = run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"]).stderr
    return float(err.split("mean_volume:")[1].split("dB")[0])


# ---------- 1. Рассказчик: вырезаем мёртвую тишину, слова и дыхание не трогаем ----------
src = Path(CFG["narrator"])
cuts = sorted(CFG["cuts"])
with wave.open(str(src)) as w:
    sr, raw = w.getframerate(), w.readframes(w.getnframes())
assert sr == 24000
fade = int(sr * 0.006) * 2          # 6 мс затухание/нарастание по краям реза
out, pos = bytearray(), 0
for a, b in cuts:
    out += raw[pos:int(a * sr) * 2]
    pos = int(b * sr) * 2
out += raw[pos:]
narr = TMP / "narrator.wav"
with wave.open(str(narr), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(bytes(out))


def T(t):
    """Время исходного дубля → время в поджатом дубле."""
    return t - sum(min(max(t - a, 0), b - a) for a, b in cuts)


SPLIT = T(CFG["split"])                    # здесь дубль делится: перед вздохом и последней фразой
A_END = T(CFG["a_end"])                    # конец последнего слова первой части
SPEECH_END = CFG["speech_end"]             # конец последнего слова (в исходном дубле, после split)
PUCK_AT = A_END + CFG.get("puck_gap", 0.22)
PUCK_LEN = CFG["puck_len"]
STEPS_AT = PUCK_AT + PUCK_LEN - 0.03
STEP_GAP, N_STEPS = 0.11, 7
GRAB_AT = STEPS_AT + N_STEPS * STEP_GAP - 0.07
B_AT = GRAB_AT + 0.32
END = B_AT + (SPEECH_END - CFG["split"]) + CFG.get("tail", 0.85)
POP_AT = T(CFG["pop_at"])


def TT(t):
    """Время исходного дубля → время готового ролика."""
    return T(t) if t < CFG["split"] else B_AT + (t - CFG["split"])


# ---------- 2. Сведение: те же цепочки и уровни, что в утверждённом черновике ----------
gain_a = -15.0 - loudness(src)
puck_fx = TMP / "puck_fx.wav"
run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", CFG["puck"], "-af",
     "aresample=48000,apad=pad_dur=0.45,highpass=f=170,lowpass=f=3100,aecho=0.9:0.8:19|41|67:0.34|0.24|0.15", str(puck_fx)])
gain_p = -15.5 - mean_db(puck_fx) - 3.0 + CFG.get("puck_trim_db", 0.0)


def mix(with_voice, path):
    inputs, fc, parts = [], [], []

    def add(p, chain, label):
        inputs.extend(["-i", str(p)])
        fc.append(f"[{len(inputs) // 2 - 1}:a]aresample=48000,{chain}[{label}]")
        parts.append(f"[{label}]")

    left, mid = "pan=stereo|c0=c0|c1=0.55*c0", "pan=stereo|c0=c0|c1=c0"
    if with_voice:
        sigh = CFG.get("sigh_boost")       # [от, до, дБ] относительно начала второй части
        boost = f"volume=volume={sigh[2]}dB:enable='between(t,{sigh[0]},{sigh[1]})'," if sigh else ""
        add(narr, f"atrim=0:{SPLIT},afade=t=out:st={SPLIT - 0.02}:d=0.02,volume={gain_a}dB,{mid}", "a1")
        add(narr, f"atrim=start={SPLIT},asetpts=PTS-STARTPTS,afade=t=in:d=0.02,volume={gain_a}dB,{boost}{mid},"
            f"adelay={round(B_AT * 1000)}:all=1", "a2")
        add(puck_fx, f"volume={gain_p}dB,{left},adelay={round(PUCK_AT * 1000)}:all=1", "puck")
    order = ["001", "003", "002", "004", "000", "001", "003"]
    for i in range(N_STEPS):
        t = STEPS_AT + i * STEP_GAP + (0.008 if i % 2 else 0.0)
        vol = -11 + 9 * i / (N_STEPS - 1)
        side = f"pan=stereo|c0=c0|c1={0.5 + 0.5 * i / (N_STEPS - 1):.2f}*c0"
        add(SFX / f"footstep_carpet_{order[i]}.mp3", f"volume={vol:.1f}dB,{side},adelay={round(t * 1000)}:all=1", f"st{i}")
        add(SFX / f"footstep_wood_{order[i]}.mp3", f"volume={vol - 7:.1f}dB,{side},adelay={round(t * 1000)}:all=1", f"sw{i}")
    for i, (name, rate, vol) in enumerate([("swish-soft", 1.0, 4), ("swish-medium", 1.0, 2), ("swish-soft", 1.18, 3)]):
        add(SFX / f"{name}.flac", f"asetrate=48000*{rate},aresample=48000,volume={vol}dB,{mid},"
            f"adelay={round((GRAB_AT + 0.07 * i) * 1000)}:all=1", f"gr{i}")
    for i, (rate, vol, dt) in enumerate([(1.0, -22, 0.0), (1.3, -26, 0.19)]):
        add(SFX / "squish-5.mp3", f"asetrate=48000*{rate},aresample=48000,volume={vol}dB,{mid},"
            f"adelay={round((POP_AT + dt) * 1000)}:all=1", f"pop{i}")
    fc.append(f"{''.join(parts)}amix=inputs={len(parts)}:normalize=0:duration=longest,volume=-1.5dB,alimiter=limit=0.84:level=false,"
              f"apad,atrim=duration={END:.3f},afade=t=out:st={END - 0.12:.3f}:d=0.12[a]")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inputs, "-filter_complex", ";".join(fc),
         "-map", "[a]", "-ar", "48000", str(path)])


audio = OUT / "audio" / f"mix-{LANG}.wav"
if not FAST:
    mix(True, audio)
    mix(False, OUT / "audio" / f"sfx-only-{LANG}.wav")      # одни шумы, без речи — на случай другой озвучки

# ---------- 3. Видео: куски клипов в родной скорости и стоп-кадры с наездом ----------
# строка: [клип, первый кадр, последний | null = стоп-кадр, до какого времени (с), наезд от, до, cx, cy]
# "до" — время готового ролика; строкой можно сослаться на время исходного дубля: {"src": 6.18, "d": -0.1}
def when(v):
    if isinstance(v, dict):
        base = TT(v["src"]) if "src" in v else {"puck": PUCK_AT, "steps": STEPS_AT, "grab": GRAB_AT, "b": B_AT, "end": END}[v["at"]]
        return base + v.get("d", 0.0)
    return END if v == "end" else float(v)


parts, f0, log = [], 0, []
for i, (clip, a, b, until, z0, z1, cx, cy) in enumerate(CFG["segments"]):
    if b is None:
        n = round(when(until) * FPS) - f0
    elif b == "end":                      # кусок клипа до конца ролика
        n = round(END * FPS) - f0
        b = a + n - 1
    else:
        n = b - a + 1
    assert n > 0, (i, clip, a, b, until, f0)
    z = f"{z0}+({z1 - z0})*on/{max(n - 1, 1)}"
    look = (f"scale={W * 2}:{H * 2}:flags=lanczos,zoompan=z='{z}':"
            f"x='min(max({cx}*iw-iw/zoom/2,0),iw-iw/zoom)':y='min(max({cy}*ih-ih/zoom/2,0),ih-ih/zoom)':"
            f"d=1:s={W}x{H}:fps={FPS},unsharp=lx=5:ly=5:la=0.45,setsar=1")
    part = TMP / f"f{i:02d}.mp4"
    enc = ["-frames:v", str(n), "-r", str(FPS), "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p", str(part)]
    srcv = CLIPS / f"{clip}.mp4"
    if FAST:
        pass
    elif b is None:
        still = TMP / f"hold_{clip}_{a}.png"
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(srcv), "-vf", f"select='eq(n\\,{a})'",
             "-vsync", "vfr", "-frames:v", "1", str(still)])
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(still), "-vf", look, *enc])
    else:
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(srcv),
             "-vf", f"select='between(n\\,{a}\\,{b})',setpts=N/({FPS}*TB),{look}", *enc])
    log.append(f"{i:2d} {clip} {f0 / FPS:6.2f}–{(f0 + n) / FPS:6.2f}  {'стоп-кадр ' + str(a) if b is None else f'кадры {a}–{b}'}")
    parts.append(part)
    f0 += n
total = f0
master = OUT / "master" / f"video-{LANG}.mp4"
vin = [x for p in parts for x in ("-i", str(p))]
if not FAST:
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *vin, "-filter_complex",
         "".join(f"[{i}:v]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=0[v]",
         "-map", "[v]", "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", "-r", str(FPS), str(master)])

# ---------- 4. Заголовок и субтитры (ASS для вшивания, SRT — отдельной дорожкой) ----------
YEL = "&H003BD9FF&"     # жёлтый #FFD93B (в ASS порядок BGR)


def ts(t):
    t = max(t, 0)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def paint(text):
    """*слово* → жёлтое слово."""
    out, on = "", False
    for piece in text.split("*"):
        out += (f"{{\\c{YEL}}}" if on else "{\\c&H00FFFFFF&}") + piece if piece else ""
        on = not on
    return out


S = CFG["style"]
from PIL import ImageFont  # noqa: E402
FONT_FILE = S.get("font_file", "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf")


def fit(text, size, maxw):
    """Кегль, при котором самая длинная строка не шире maxw (пикселей кадра)."""
    font = ImageFont.truetype(FONT_FILE, size)
    widest = max(font.getlength(line) for line in text.replace("*", "").split("\\N"))
    return size if widest <= maxw else int(size * maxw / widest)


def wrap(text, size, maxw, floor=None, max_lines=2):
    """Текст не влезает в maxw кеглем floor — делим самую широкую строку пополам, пока строк меньше max_lines.

    Переносы автора сохраняются, кегль не уменьшается; что не влезло и так — ужмёт fit()."""
    floor = size if floor is None else floor
    font = ImageFont.truetype(FONT_FILE, size)
    width = lambda s: font.getlength(s.replace("*", ""))  # noqa: E731
    lines = text.split("\\N")
    while fit("\\N".join(lines), size, maxw) < floor and len(lines) < max_lines:
        k = max(range(len(lines)), key=lambda i: width(lines[i]))
        words = lines[k].split(" ")
        cuts = [i for i in range(1, len(words)) if words[i] not in ("—", "–", "-")]     # строка не начинается с тире
        if not cuts:
            break
        i = min(cuts, key=lambda i: max(width(" ".join(words[:i])), width(" ".join(words[i:]))))
        lines[k:k + 1] = [" ".join(words[:i]), " ".join(words[i:])]
    return "\\N".join(lines)


head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{S['font']},{S['size']},&H00FFFFFF,&H00FFFFFF,&H00141210,&H96000000,0,0,0,0,100,100,0,0,1,{S['outline']},{S['shadow']},8,60,60,{S['top']},1
Style: Title,{S['font']},{S['title_size']},&H00FFFFFF,&H00FFFFFF,&H00141210,&H96000000,0,0,0,0,100,100,0,0,1,{S['outline'] + 1},{S['shadow']},8,50,50,{S['title_top']},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
pop = "{\\fad(40,0)\\fscx90\\fscy90\\t(0,90,\\fscx100\\fscy100)}"
events, srt = [], []
title = CFG["title"]
ttext = wrap(title["text"], S["title_size"], S.get("title_maxw", 970), floor=S["size"], max_lines=3)   # заголовок не мельче подписей
tsize = fit(ttext, S["title_size"], S.get("title_maxw", 970))
events.append(f"Dialogue: 1,{ts(0)},{ts(when(title['until']))},Title,,0,0,0,,{{\\fs{tsize}}}{paint(ttext)}")
caps = CFG["captions"]        # [начало, текст, {опции}] — начало как в segments; конец = начало следующей или "end"
for k, cap in enumerate(caps):
    start = when(cap[0])
    opt = cap[2] if len(cap) > 2 else {}
    if "end" in opt:
        end = when(opt["end"])
    else:
        end = when(caps[k + 1][0])
    end = min(end, total / FPS)
    base = opt.get("size", S["size"])
    text = wrap(cap[1], base, S.get("maxw", 950), floor=round(base * 0.93), max_lines=3 if "\\N" in cap[1] else 2)
    size = fit(text, opt.get("size", S["size"]), S.get("maxw", 950))
    extra = f"{{\\fs{size}}}" + opt.get("tag", "")
    events.append(f"Dialogue: 0,{ts(start)},{ts(end)},Sub,,0,0,{opt.get('top', 0)},,{pop}{extra}{paint(text)}")
    plain = cap[1].replace("*", "").replace("\\N", "\n")
    srt.append((start, end, plain))
ass = OUT / "subs" / f"{LANG}.ass"
ass.write_text(head + "\n".join(events) + "\n", encoding="utf-8")


def srt_ts(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms % 3600000 // 60000:02d}:{ms % 60000 // 1000:02d},{ms % 1000:03d}"


first = CFG["first_line"]      # первая реплика — в ролике она заголовком, в SRT идёт как речь
rows = [(when(first["from"]), when(first["to"]), first["text"])] + srt
(OUT / "subs" / f"{LANG}.srt").write_text(
    "".join(f"{i}\n{srt_ts(a)} --> {srt_ts(b)}\n{t}\n\n" for i, (a, b, t) in enumerate(rows, 1)), encoding="utf-8")

# ---------- 5. Готовый ролик ----------
final = OUT / LANG.upper() / CFG["file"]
esc = str(ass).replace("\\", "/").replace(":", "\\:")
run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(master), "-i", str(audio),
     "-vf", f"ass='{esc}'", "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "19",
     "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
     "-movflags", "+faststart", "-t", f"{total / FPS:.3f}", str(final)])

print("\n".join(log))
print(json.dumps({"кадров": total, "длина": round(total / FPS, 3), "конец_звука": round(END, 3), "вырезано_тишины": round(sum(b - a for a, b in cuts), 2),
                  "крик": round(PUCK_AT, 2), "топот": round(STEPS_AT, 2), "взмахи": round(GRAB_AT, 2), "вздох_и_фраза": round(B_AT, 2),
                  "конец_речи": round(B_AT + SPEECH_END - CFG["split"], 2), "усиление_рассказчика": round(gain_a, 1), "файл": str(final)}, ensure_ascii=False))
