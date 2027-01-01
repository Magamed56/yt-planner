"""Готовые главы → один ролик: видео пережимается один раз, звук склеивается без щелчков, пик ≤ −1 dBTP, ≈ −14 LUFS.
join.py <куда.mp4> <глава1.mp4> <глава2.mp4> …   — рядом кладёт <куда>.chapters.txt с началом глав."""
import subprocess
import sys
from pathlib import Path


def probe(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=nb_frames", "-of", "csv=p=0", f], capture_output=True, text=True, check=True)
    return int(r.stdout.strip().strip(","))


out, files = Path(sys.argv[1]), sys.argv[2:]
n = [probe(f) for f in files]
t, marks = 0, []
for f, k in zip(files, n):
    marks.append(f"{int(t // 30 // 60)}:{int(t // 30 % 60):02d} {Path(f).stem}")
    t += k
Path(str(out) + ".chapters.txt").write_text("\n".join(marks) + f"\nвсего {t} кадров, {t / 30:.2f} с\n", encoding="utf-8")
fc = []
for i, k in enumerate(n):
    d = k / 30
    fc.append(f"[{i}:v]trim=end_frame={k},setpts=PTS-STARTPTS,setsar=1,format=yuv420p,setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709[v{i}]")
    fc.append(f"[{i}:a]aresample=48000,apad,atrim=end={d:.6f},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st={d - .02:.4f}:d=0.02[a{i}]")
fc.append("".join(f"[v{i}][a{i}]" for i in range(len(n))) + f"concat=n={len(n)}:v=1:a=1[v][m]")
fc.append("[m]aresample=192000,alimiter=limit=0.80:level=false:attack=3:release=70,aresample=48000[a]")
cmd = ["ffmpeg", "-hide_banner", "-v", "error", "-stats", "-y"]
for f in files:
    cmd += ["-i", f]
subprocess.run(cmd + ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", "30",
                      "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(out)], check=True)
