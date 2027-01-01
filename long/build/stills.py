"""Живой кадр из неподвижной картинки для длинных роликов (16:9).

python3 -I long/build/stills.py <картинка> <выход.mp4> <секунд> '<ключи>' [--fps 30] [--swap <картинка2> <сек> <кадров>]

Ключи камеры: JSON [[t, cx, cy, zoom], ...] — время в секундах, центр окна в пикселях картинки, увеличение
(1.0 = вся картинка). Между ключами движение сглажено, окно не выходит за края картинки.
--swap: в указанную секунду картинка за N кадров переходит во вторую (та же сцена, другая поза) — действие в кадре.
Лёгкое дыхание камеры добавляется всегда, чтобы кадр не стоял.
"""
import json
import math
import subprocess
import sys

from PIL import Image

W, H = 1920, 1080


def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def at(keys, t):
    if t <= keys[0][0]:
        return keys[0][1:]
    for a, b in zip(keys, keys[1:]):
        if t <= b[0]:
            k = smooth((t - a[0]) / (b[0] - a[0]))
            return [a[i] + (b[i] - a[i]) * k for i in (1, 2, 3)]
    return keys[-1][1:]


def main():
    args = sys.argv[1:]
    fps, swap = 30, None
    if "--fps" in args:
        i = args.index("--fps"); fps = int(args[i + 1]); del args[i:i + 2]
    if "--swap" in args:
        i = args.index("--swap"); swap = (args[i + 1], float(args[i + 2]), int(args[i + 3])); del args[i:i + 4]
    src, out, seconds, keys = args[0], args[1], float(args[2]), json.loads(args[3])
    first = Image.open(src).convert("RGB")
    second = Image.open(swap[0]).convert("RGB") if swap else None
    iw, ih = first.size
    total = round(seconds * fps)
    ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "14",
                           "-preset", "medium", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for n in range(total):
        t = n / fps
        cx, cy, zoom = at(keys, t)
        cx += 5 * math.sin(t * 1.3) / zoom          # дыхание камеры: несколько пикселей, без рывков
        cy += 3 * math.sin(t * 0.9 + 1.0) / zoom
        w, h = iw / zoom, ih / zoom
        x0 = min(max(cx - w / 2, 0), iw - w)
        y0 = min(max(cy - h / 2, 0), ih - h)
        img = first
        if swap:
            k = (t - swap[1]) * fps / max(swap[2], 1)
            if k >= 1:
                img = second
            elif k > 0:
                img = Image.blend(first, second, smooth(k))
        frame = img.transform((W, H), Image.Transform.AFFINE, (w / W, 0, x0, 0, h / H, y0), Image.Resampling.BICUBIC)
        ff.stdin.write(frame.tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg не собрал кадр")
    print(f"{out}: {total} кадров, {fps} к/с")


if __name__ == "__main__":
    main()
