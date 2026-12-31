#!/usr/bin/env python3
"""Падающий снег за героем — бесплатно и офлайн (numpy, Pillow, ffmpeg), ничего не генерируется сервисами.

    python3 -I shorts/06-nose/build/snow.py            # оба клипа → shorts/06-nose/overlays/
    python3 -I shorts/06-nose/build/snow.py 01-hook    # один

Берёт готовую картинку из frames/ и делает из неё клип 1080×1920, 24 к/с: картинка та же, двигаются только
снежинки на фоне. Героя (лицо, волосы, куртку), варежку и платок снег не перекрывает — там маска.
В настройках сборщика такой клип ставится вместо картинки: {"clip": "overlays/01-hook-snow.mp4", "frames": [0, null], …}.
Клип один на оба языка. Снег случайный, но с постоянным зерном: повторный запуск даёт тот же клип.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

EP = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 24

# Где снега НЕТ (доли кадра): эллипсы (cx, cy, rx, ry) и многоугольники. Края маски размыты, снежинки гаснут плавно.
SCENES = {
    "01-hook": {
        "seconds": 5.5, "seed": 11,
        "ellipses": [(0.50, 0.365, 0.345, 0.215)],                        # голова с волосами и ушами
        "polys": [[(0.20, 0.50), (0.02, 0.76), (0.0, 1.0), (1.0, 1.0), (0.98, 0.76), (0.82, 0.50)]],   # капюшон и куртка
    },
    "06-joke": {
        "seconds": 7.0, "seed": 23,
        "ellipses": [(0.515, 0.325, 0.255, 0.170)],                       # голова
        "polys": [[(0.31, 0.43), (0.17, 0.60), (0.12, 0.80), (0.20, 1.0), (0.84, 1.0), (0.93, 0.76), (0.84, 0.52), (0.72, 0.43)],  # куртка
                  [(0.0, 0.60), (0.20, 0.53), (0.46, 0.55), (0.47, 0.76), (0.24, 0.83), (0.0, 0.82)]],                             # варежка и платок
    },
}
# Слои снега: сколько, радиус, размытие края, скорость падения (px/с), непрозрачность
LAYERS = [
    {"n": 200, "r": (1.1, 2.2), "soft": 0.9, "v": (95, 150), "a": (0.45, 0.80)},     # дальний
    {"n": 75, "r": (2.6, 4.4), "soft": 1.7, "v": (170, 250), "a": (0.50, 0.82)},     # средний
    {"n": 9, "r": (6.5, 10.0), "soft": 5.0, "v": (300, 380), "a": (0.16, 0.26)},     # ближний, не в фокусе
]
WIND = -28.0                       # px/с, снег чуть сносит влево
COLOR = np.array([236, 243, 255], dtype=np.float32)


def sprite(r, soft):
    """Мягкий кружок: радиус r, край размыт на soft."""
    k = int(np.ceil(r + 3 * soft)) + 1
    y, x = np.mgrid[-k:k + 1, -k:k + 1]
    d = np.sqrt(x * x + y * y)
    return np.clip((r - d) / max(soft, 0.5) + 0.5, 0, 1).astype(np.float32)


def make(name):
    sc = SCENES[name]
    img = np.asarray(Image.open(EP / "frames" / f"{name}.png").convert("RGB"), dtype=np.float32)
    assert img.shape[:2] == (H, W), f"{name}: нужен кадр {W}×{H}"
    keep = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(keep)
    for cx, cy, rx, ry in sc["ellipses"]:
        d.ellipse([(cx - rx) * W, (cy - ry) * H, (cx + rx) * W, (cy + ry) * H], fill=0)
    for poly in sc["polys"]:
        d.polygon([(x * W, y * H) for x, y in poly], fill=0)
    mask = np.asarray(keep.filter(ImageFilter.GaussianBlur(26)), dtype=np.float32) / 255      # 1 — фон, 0 — герой

    rng = np.random.default_rng(sc["seed"])
    flakes = []
    for L in LAYERS:
        for _ in range(L["n"]):
            r = rng.uniform(*L["r"])
            flakes.append({"s": sprite(r, L["soft"]) * rng.uniform(*L["a"]), "x": rng.uniform(-120, W + 120), "y": rng.uniform(0, H + 120),
                           "v": rng.uniform(*L["v"]), "amp": rng.uniform(5, 14), "per": rng.uniform(1.6, 3.2), "ph": rng.uniform(0, 6.28)})

    out = EP / "overlays" / f"{name}-snow.mp4"
    out.parent.mkdir(exist_ok=True)
    n = round(sc["seconds"] * FPS)
    ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "8", "-pix_fmt", "yuv444p",
                           "-r", str(FPS), str(out)], stdin=subprocess.PIPE)
    for i in range(n):
        t = i / FPS
        a = np.zeros((H, W), dtype=np.float32)
        for f in flakes:
            s = f["s"]
            k = s.shape[0] // 2
            x = int(round((f["x"] + WIND * t + f["amp"] * np.sin(6.2832 * t / f["per"] + f["ph"]) + 120) % (W + 240) - 120))
            y = int(round((f["y"] + f["v"] * t) % (H + 120) - 60))
            x0, x1, y0, y1 = max(x - k, 0), min(x + k + 1, W), max(y - k, 0), min(y + k + 1, H)
            if x0 < x1 and y0 < y1:
                a[y0:y1, x0:x1] = np.maximum(a[y0:y1, x0:x1], s[y0 - (y - k):y1 - (y - k), x0 - (x - k):x1 - (x - k)])
        a = (a * mask)[..., None]
        ff.stdin.write(np.clip(img + (COLOR - img) * a + 0.5, 0, 255).astype(np.uint8).tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit(f"ffmpeg не записал {out}")
    print(f"{out.relative_to(EP)}: {n} кадров, {sc['seconds']} с")


if __name__ == "__main__":
    for name in (sys.argv[1:] or list(SCENES)):
        make(name)
