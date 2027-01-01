"""Переставить субтитры готового ролика: берёт чистое видео без подписей и его .ass, звук — из готового ролика без пересжатия.

recap.py <чистое.mp4> <подписи.ass> <готовый.mp4> <куда.mp4> [--y 1480] [--x 485] [--w 820] [--text "слово|word=1040" …] [--sheet лист.jpg]
--y — центр подписи по высоте; --text — другая высота для подписей с этими словами (выше 1500 — в одну строку); --w — наибольшая ширина строки (шире — кегль меньше).
--sheet — только лист: по одному кадру на подпись, ролик не собирается.
"""
import argparse, os, re, subprocess, tempfile
from PIL import ImageFont

p = argparse.ArgumentParser()
p.add_argument("clean"); p.add_argument("ass"); p.add_argument("done"); p.add_argument("out")
p.add_argument("--y", type=int, default=1480); p.add_argument("--x", type=int, default=485); p.add_argument("--w", type=int, default=820)
p.add_argument("--text", nargs="*", default=[]); p.add_argument("--sheet")
a = p.parse_args()
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
rules = [(re.compile(s.rsplit("=", 1)[0], re.I), int(s.rsplit("=", 1)[1])) for s in a.text]
sec = lambda s: sum(float(x) * k for x, k in zip(s.split(":"), (3600, 60, 1)))      # noqa: E731

out, mids = [], []
for line in open(a.ass, encoding="utf-8").read().split("\n"):
    if line.startswith("Dialogue:"):
        f = line.split(",", 9); t0, t1, text = sec(f[1]), sec(f[2]), f[9]
        size = int(re.search(r"\\fs(\d+)", text)[1])
        plain = re.sub(r"\{[^}]*\}", "", text)
        y = next((v for r, v in rules if r.search(plain.replace("\\N", " "))), a.y)
        if y > 1500:
            text, plain = text.replace("\\N", " "), plain.replace("\\N", " ")
        wide = max(ImageFont.truetype(FONT, size / 1.21).getlength(s) for s in plain.split("\\N"))
        if wide > a.w:
            size2 = int(size * a.w / wide); text = text.replace(f"\\fs{size}", f"\\fs{size2}")
        f[9] = f"{{\\an5\\pos({a.x},{y})}}" + text; line = ",".join(f); mids.append((t0 + t1) / 2)
    out.append(line)
tmp = tempfile.mkdtemp(); ass = os.path.join(tmp, "s.ass"); open(ass, "w", encoding="utf-8").write("\n".join(out))
ff = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
if a.sheet:
    pick = "+".join(f"eq(n\\,{round(t * 24)})" for t in mids); cols = 9; rows = -(-len(mids) // cols)
    subprocess.run(ff + ["-threads", "1", "-i", a.clean, "-vf", f"ass={ass},select='{pick}',scale=216:-2,tile={cols}x{rows}:padding=4", "-frames:v", "1", "-vsync", "0", a.sheet], check=True)
    print(a.sheet, len(mids), "подписей:", " ".join(f"{t:.1f}" for t in mids))
else:
    subprocess.run(ff + ["-i", a.clean, "-i", a.done, "-map", "0:v:0", "-map", "1:a:0", "-vf", f"ass={ass}", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
                         "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", a.out], check=True)
    print(a.out)
