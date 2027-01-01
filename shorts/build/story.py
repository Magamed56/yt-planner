#!/usr/bin/env python3
"""Сборщик вертикального ролика 1080×1920 из настроек выпуска — общий, по образцу «Мандарина».

    python3 -I shorts/build/story.py <ru|en> <папка выпуска> <папка результата>
    FAST=1 …  — заново только текст и финальная склейка (видеоряд и звук — от прошлого запуска)

Читает <выпуск>/build/<язык>.json (черновик делает prep.py, поля описаны в README.md).
Звук, уровни, вид подписей и экспорт — те же, что в shorts/mandarin/build/make.py: голос не ускоряется,
из дубля вырезается только мёртвая тишина (cuts); порядок — часть А → второй голос → часть Б → хвост.
Длину ролика задаёт голос. Пути в настройках — от папки выпуска.
"""
import hashlib
import json
import os
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if len(sys.argv) != 4:
    sys.exit(__doc__)
LANG = sys.argv[1]
EP, OUT = Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
CFG = json.loads((EP / "build" / f"{LANG}.json").read_text(encoding="utf-8"))
W, H, FPS = 1080, 1920, 24
TMP = OUT / "tmp" / LANG
FAST = os.environ.get("FAST") == "1"
for d in ("master", LANG.upper(), "subs", "audio", "tmp/" + LANG):
    (OUT / d).mkdir(parents=True, exist_ok=True)


def path(p):
    """Путь из настроек: от папки выпуска (или как есть, если полный)."""
    p = Path(p)
    p = p if p.is_absolute() else EP / p
    if not p.exists():
        sys.exit(f"нет файла: {p}")
    return p


def run(cmd):
    try:
        return subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        sys.exit("ffmpeg не справился:\n" + " ".join(map(str, cmd))[:600] + "\n" + e.stderr[-1500:])


def loudness(p):
    err = run(["ffmpeg", "-hide_banner", "-i", str(p), "-af", "ebur128", "-f", "null", "-"]).stderr
    return float(err.rsplit("I:", 1)[1].split("LUFS")[0])


def mean_db(p):
    err = run(["ffmpeg", "-hide_banner", "-i", str(p), "-af", "volumedetect", "-f", "null", "-"]).stderr
    return float(err.split("mean_volume:")[1].split("dB")[0])


# ---------- 1. Рассказчик: вырезаем мёртвую тишину, слова и дыхание не трогаем ----------
src = path(CFG["narrator"])
if CFG.get("narrator_sha1") and hashlib.sha1(src.read_bytes()).hexdigest() != CFG["narrator_sha1"]:
    sys.exit(f"{src.name} — уже другой дубль, а времена в настройках сняты со старого. Запусти prep.py заново (или верни прежний файл).")
cuts = sorted(CFG["cuts"])
with wave.open(str(src)) as w:
    sr, raw = w.getframerate(), w.readframes(w.getnframes())
    assert w.getnchannels() == 1 and w.getsampwidth() == 2, "дубль рассказчика: нужен моно WAV 16 бит"
out, pos = bytearray(), 0
for a, b in cuts:
    assert pos <= int(a * sr) * 2 < int(b * sr) * 2, f"резы пересекаются или перепутаны: {a}–{b}"
    out += raw[pos:int(a * sr) * 2]
    pos = int(b * sr) * 2
out += raw[pos:]
narr = TMP / "narrator.wav"
with wave.open(str(narr), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr)
    w.writeframes(bytes(out))


def T(t):
    """Время исходного дубля → время в поджатом дубле."""
    return t - sum(min(max(t - a, 0), b - a) for a, b in cuts)


# ---------- 2. Раскладка по времени: А → второй голос → Б → хвост ----------
SPLIT = T(CFG["split"])                    # с этого места дубля начинается часть Б (вдох и последняя фраза)
A_END = T(CFG["a_end"])                    # конец последнего слова части А
A_STOP = min(A_END + CFG.get("a_keep", 0.10), SPLIT)   # часть А звучит до сюда; пауза дубля перед Б в ролик не идёт
SPEECH_END = CFG["speech_end"]             # конец последнего слова (в исходном дубле)
PUCK = path(CFG["puck"]) if CFG.get("puck") else None
PUCK_AT = A_END + CFG.get("puck_gap", 0.22)
PUCK_LEN = CFG["puck_len"] if PUCK else 0.0
B_AT = PUCK_AT + PUCK_LEN + CFG.get("b_gap", 0.45)
END = B_AT + (T(SPEECH_END) - SPLIT) + CFG.get("tail", 0.85)
ANCHOR = {"start": 0.0, "a_end": A_END, "puck": PUCK_AT, "puck_end": PUCK_AT + PUCK_LEN, "b": B_AT,
          "speech_end": B_AT + T(SPEECH_END) - SPLIT, "end": END}
CAP_AT = []                                # начала подписей (заполняется ниже)


def TT(t):
    """Время исходного дубля → время готового ролика."""
    return T(t) if t < CFG["split"] else B_AT + (T(t) - SPLIT)


def when(v):
    """Время готового ролика: число (секунды), "end"/"puck"/"b"…, {"src": время дубля}, {"at": якорь},
    {"cap": номер подписи с 1}; в словаре можно сдвиг "d"."""
    if isinstance(v, dict):
        base = TT(v["src"]) if "src" in v else CAP_AT[v["cap"] - 1] if "cap" in v else ANCHOR[v["at"]]
        return base + v.get("d", 0.0)
    return ANCHOR[v] if isinstance(v, str) else float(v)


caps = CFG["captions"]        # [начало, текст, {опции}]; конец = начало следующей, если в опциях нет "end"
for cap in caps:
    CAP_AT.append(when(cap[0]))
    if len(CAP_AT) > 1 and CAP_AT[-1] <= CAP_AT[-2]:
        sys.exit(f"подпись {len(CAP_AT)} «{cap[1]}» начинается в {CAP_AT[-1]:.2f} с — не позже предыдущей ({CAP_AT[-2]:.2f} с). Поправь время.")

# ---------- 3. Сведение: те же цепочки и уровни, что в «Мандарине» ----------
gain_a = -15.0 - loudness(src)
sfx = CFG.get("sfx", [])


def mix(with_voice, target):
    inputs, fc, parts = [], [], []

    def add(p, chain, label):
        inputs.extend(["-i", str(p)])
        fc.append(f"[{len(inputs) // 2 - 1}:a]aresample=48000,{chain}[{label}]")
        parts.append(f"[{label}]")

    left, mid = "pan=stereo|c0=c0|c1=0.55*c0", "pan=stereo|c0=c0|c1=c0"
    if with_voice:
        sigh = CFG.get("sigh_boost")       # [от, до, дБ] относительно начала второй части
        boost = f"volume=volume={sigh[2]}dB:enable='between(t,{sigh[0]},{sigh[1]})'," if sigh else ""
        add(narr, f"atrim=0:{A_STOP},afade=t=out:st={A_STOP - 0.02}:d=0.02,volume={gain_a}dB,{mid}", "a1")
        add(narr, f"atrim=start={SPLIT},asetpts=PTS-STARTPTS,afade=t=in:d=0.02,volume={gain_a}dB,{boost}{mid},"
            f"adelay={round(B_AT * 1000)}:all=1", "a2")
        if PUCK:                           # второй голос — из-за кадра слева, с лёгкой комнатой
            puck_fx = TMP / "puck_fx.wav"
            run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(PUCK), "-af",
                 f"atrim=start={CFG.get('puck_from', 0.0)},asetpts=PTS-STARTPTS,"
                 "aresample=48000,apad=pad_dur=0.45,highpass=f=170,lowpass=f=3100,aecho=0.9:0.8:19|41|67:0.34|0.24|0.15", str(puck_fx)])
            gain_p = -15.5 - mean_db(puck_fx) - 3.0 + CFG.get("puck_trim_db", 0.0)
            add(puck_fx, f"volume={gain_p}dB,{left},adelay={round(PUCK_AT * 1000)}:all=1", "puck")
    for i, fx in enumerate(sfx):           # {"file", "at", "gain" дБ, "rate", "pan": [лево, право], "len"}
        rate, (pl, pr) = fx.get("rate", 1.0), fx.get("pan", [1, 1])
        chain = f"asetrate=48000*{rate},aresample=48000," if rate != 1.0 else ""
        if "len" in fx:
            chain += f"atrim=duration={fx['len']},afade=t=out:st={max(fx['len'] - 0.15, 0)}:d=0.15,"
        add(path(fx["file"]), f"{chain}volume={fx.get('gain', 0)}dB,pan=stereo|c0={pl}*c0|c1={pr}*c0,"
            f"adelay={max(round(when(fx['at']) * 1000), 0)}:all=1", f"fx{i}")
    fc.append(f"{''.join(parts)}amix=inputs={len(parts)}:normalize=0:duration=longest,volume=-1.5dB,alimiter=limit=0.84:level=false,"
              f"apad,atrim=duration={END:.3f},afade=t=out:st={END - 0.12:.3f}:d=0.12[a]")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inputs, "-filter_complex", ";".join(fc),
         "-map", "[a]", "-ar", "48000", str(target)])


audio = OUT / "audio" / f"mix-{LANG}.wav"
master = OUT / "master" / f"video-{LANG}.mp4"
if FAST:
    for need in (audio, master):
        if not need.exists():
            sys.exit(f"FAST=1: нет {need} — сначала нужен обычный запуск")
else:
    mix(True, audio)
    if sfx:
        mix(False, OUT / "audio" / f"sfx-only-{LANG}.wav")      # одни шумы, без речи — на случай другой озвучки

# ---------- 4. Видео: картинки с медленным наездом, куски клипов в родной скорости, стоп-кадры ----------
# {"img": файл}                       картинка любого размера (обрезается под кадр; "crop": [x, y] 0…1 — что оставить)
# {"clip": файл, "frames": [a, b]}    кадры клипа a…b (b = "end" — до конца ролика, null — до "until")
# {"clip": файл, "frame": a}          стоп-кадр клипа
# "until" — до какого времени (см. when; без него — до конца), "zoom": [от, до], "focus": [x, y] или [[x, y], [x, y]] — проезд
TOTAL = round(END * FPS)
jobs, log, f0 = [], [], 0
for i, s in enumerate(CFG["segments"]):
    still = "img" in s or "frame" in s
    a, b = (s["frames"] + [None])[:2] if "frames" in s else (s.get("frame"), None)
    if still or b is None:
        n = round(when(s.get("until", "end")) * FPS) - f0
    elif b == "end":
        n = TOTAL - f0
    else:
        n = b - a + 1
    n = min(n, TOTAL - f0)                 # картинка не длиннее звука
    if n <= 0:
        sys.exit(f"сегмент {i + 1} ({s.get('img') or s.get('clip')}) вышел пустым: кончается в {(f0 + n) / FPS:.2f} с, "
                 f"а предыдущий — в {f0 / FPS:.2f} с. Поправь until.")
    z0, z1 = s.get("zoom", [1.0, 1.0])
    foc = s.get("focus", [0.5, 0.5])
    (x0, y0), (x1, y1) = foc if isinstance(foc[0], list) else (foc, foc)
    k = f"on/{max(n - 1, 1)}"
    fx, fy = s.get("crop", [0.5, 0.5])
    look = (f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase:flags=lanczos,crop={W * 2}:{H * 2}:(iw-ow)*{fx}:(ih-oh)*{fy},"
            f"zoompan=z='{z0}+({z1 - z0})*{k}':x='min(max(({x0}+({x1 - x0})*{k})*iw-iw/zoom/2,0),iw-iw/zoom)':"
            f"y='min(max(({y0}+({y1 - y0})*{k})*ih-ih/zoom/2,0),ih-ih/zoom)':d={n if still else 1}:s={W}x{H}:fps={FPS},"
            "unsharp=lx=5:ly=5:la=0.45,setsar=1")
    part = TMP / f"f{i:02d}.mp4"
    enc = ["-frames:v", str(n), "-r", str(FPS), "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p", str(part)]
    ff = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    cmds = []
    if not FAST:
        srcv = path(s.get("img") or s["clip"])
        if "img" in s:
            cmds.append([*ff, "-i", str(srcv), "-vf", look, *enc])
        elif still:
            hold = TMP / f"hold_{i:02d}.png"
            cmds.append([*ff, "-i", str(srcv), "-vf", f"select='eq(n\\,{a})'", "-vsync", "vfr", "-frames:v", "1", str(hold)])
            cmds.append([*ff, "-i", str(hold), "-vf", look, *enc])
        else:
            cmds.append([*ff, "-i", str(srcv), "-vf", f"select='between(n\\,{a}\\,{a + n - 1})',setpts=N/({FPS}*TB),{look}", *enc])
    jobs.append((part, n, cmds))
    name = Path(s.get("img") or s["clip"]).name
    log.append(f"{i + 1:2d} {f0 / FPS:6.2f}–{(f0 + n) / FPS:6.2f}  {name}"
               + ("" if "img" in s else f"  стоп-кадр {a}" if still else f"  кадры {a}–{a + n - 1}"))
    f0 += n
if f0 < TOTAL:
    sys.exit(f"картинки кончаются в {f0 / FPS:.2f} с, а звук — в {END:.2f} с. Последнему сегменту поставь \"until\": \"end\".")


def render(job):
    part, n, cmds = job
    for cmd in cmds:
        run(cmd)
    got = run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets",
               "-of", "csv=p=0", str(part)]).stdout.strip().strip(",")
    if int(got) != n:
        sys.exit(f"{part.name}: вышло {got} кадров вместо {n} — в клипе не хватает кадров?")


if not FAST:
    with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        list(pool.map(render, jobs))
    vin = [x for part, _, _ in jobs for x in ("-i", str(part))]
    fc = "".join(f"[{i}:v]" for i in range(len(jobs))) + f"concat=n={len(jobs)}:v=1:a=0[v0]"
    # наложения: PNG с прозрачностью — {"img", "from", "to", "xy": [x, y], "w": ширина, "fade": с}
    overlays = CFG.get("overlays", [])
    for j, ov in enumerate(overlays):
        t0, t1, fade = when(ov["from"]), when(ov.get("to", "end")), ov.get("fade", 0.2)
        assert t1 > t0, f"наложение {ov['img']}: конец раньше начала"
        x, y = ov.get("xy", [0, 0])
        vin += ["-loop", "1", "-framerate", str(FPS), "-t", f"{TOTAL / FPS:.3f}", "-i", str(path(ov["img"]))]
        size = f"scale={ov['w']}:-1:flags=lanczos," if "w" in ov else ""
        fc += (f";[{len(jobs) + j}:v]{size}format=rgba,fade=t=in:st={t0:.3f}:d={fade}:alpha=1,"
               f"fade=t=out:st={t1 - fade:.3f}:d={fade}:alpha=1[o{j}];"
               f"[v{j}][o{j}]overlay={x}:{y}:enable='between(t,{t0:.3f},{t1:.3f})'[v{j + 1}]")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *vin, "-filter_complex", fc,
         "-map", f"[v{len(overlays)}]", "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-frames:v", str(TOTAL), str(master)])

# ---------- 5. Заголовок и субтитры (ASS для вшивания, SRT — отдельной дорожкой) ----------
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


S = {"font": "Inter ExtraBold", "size": 88, "outline": 5, "shadow": 2, "top": 166, "title_size": 98, "title_top": 112, **CFG.get("style", {})}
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
title_end = min(when(title["until"]), CAP_AT[0] if CAP_AT else END)      # заголовок и подпись не стоят вместе
ttext = wrap(title["text"], S["title_size"], S.get("title_maxw", 970), floor=S["size"], max_lines=3)   # заголовок не мельче подписей
tsize = fit(ttext, S["title_size"], S.get("title_maxw", 970))
events.append(f"Dialogue: 1,{ts(0)},{ts(title_end)},Title,,0,0,0,,{{\\fs{tsize}}}{paint(ttext)}")
for k, cap in enumerate(caps):
    start = CAP_AT[k]
    opt = cap[2] if len(cap) > 2 else {}
    nxt = CAP_AT[k + 1] if k + 1 < len(caps) else TOTAL / FPS
    end = min(when(opt["end"]) if "end" in opt else nxt, nxt, TOTAL / FPS)   # две подписи разом не показываются
    base = opt.get("size", S["size"])
    text = wrap(cap[1], base, S.get("maxw", 950), floor=round(base * 0.93), max_lines=3 if "\\N" in cap[1] else 2)
    size = fit(text, opt.get("size", S["size"]), S.get("maxw", 950))
    extra = f"{{\\fs{size}}}" + opt.get("tag", "")
    events.append(f"Dialogue: 0,{ts(start)},{ts(end)},Sub,,0,0,{opt.get('top', 0)},,{pop}{extra}{paint(text)}")
    srt.append((start, end, cap[1].replace("*", "").replace("\\N", "\n")))
ass = OUT / "subs" / f"{LANG}.ass"
ass.write_text(head + "\n".join(events) + "\n", encoding="utf-8")


def srt_ts(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms % 3600000 // 60000:02d}:{ms % 60000 // 1000:02d},{ms % 1000:03d}"


first = CFG["first_line"]      # первая реплика — в ролике она заголовком, в SRT идёт как речь
rows = [(when(first["from"]), min(when(first["to"]), title_end), first["text"])] + srt
(OUT / "subs" / f"{LANG}.srt").write_text(
    "".join(f"{i}\n{srt_ts(a)} --> {srt_ts(b)}\n{t}\n\n" for i, (a, b, t) in enumerate(rows, 1)), encoding="utf-8")

# ---------- 6. Готовый ролик ----------
final = OUT / LANG.upper() / CFG["file"]
esc = str(ass).replace("\\", "/").replace(":", "\\:")
run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(master), "-i", str(audio),
     "-vf", f"ass='{esc}'", "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "19",
     "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
     "-movflags", "+faststart", "-t", f"{TOTAL / FPS:.3f}", str(final)])

print("\n".join(log))
print(json.dumps({"кадров": TOTAL, "длина": round(TOTAL / FPS, 3), "конец_звука": round(END, 3),
                  "вырезано_тишины": round(sum(b - a for a, b in cuts), 2), "второй_голос": round(PUCK_AT, 2), "часть_Б": round(B_AT, 2),
                  "конец_речи": round(ANCHOR["speech_end"], 2), "усиление_рассказчика": round(gain_a, 1),
                  "кегль_заголовка": tsize, "файл": str(final)}, ensure_ascii=False))
