"""Обложки Shorts 1080×1920: кадр ролика без подписей, крупно предмет, 2–3 слова. Лица на обложке нет.
cover.py <папка с кадрами> <куда> [имя …]  — кадры: barcode.png, zipper.png … (ffmpeg -ss … master/video-ru-q.mp4); orbit рисуется сам.
Секунды кадров в RU-мастерах: barcode 13.6, zipper 17.3, static 6.72, reindeer 14.3, grapes 5.6, santa 15.0, nose 12.4, mandarin 13.0.
Обложку видно на канале и в поиске; в ленте Shorts её нет, там решает первый кадр ролика."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
# zoom — приближение, cx/cy — точка кадра, которая встаёт в (x, y); light — тёмная виньетка вокруг (x, y)
COVERS = {
    "barcode": dict(zoom=1.34, cx=540, cy=880, at=(540, 1060), dark=.55, rad=900, laser=1060,
                    ru=("Видит", "только это"), en=("It only", "sees this")),
    "zipper": dict(zoom=1.42, cx=560, cy=850, at=(540, 1120), dark=.5, rad=820,
                   ru=("Внутри", "молнии"), en=("Inside", "a zipper")),
    "static": dict(zoom=1.42, cx=560, cy=945, at=(540, 1090), dark=.8, rad=620, glow=(150, 180, 255),
                   ru=("Откуда", "искра?"), en=("Why", "the zap?")),
    "orbit": dict(ru=("Рассвет", "×16?"), en=("Sunrise", "×16?")),
    "reindeer": dict(zoom=1.3, cx=531, cy=982, at=(540, 1130), dark=.45, rad=900, ru=("Почему", "синий?"), en=("Why", "blue?")),
    "grapes": dict(ty=255, zoom=1.2, cx=531, cy=973, at=(540, 1168), dark=.35, rad=1000, ring=(688, 1244, 84),
                   ru=("Где", "12-я?"), en=("Where’s", "number 12?")),
    "santa": dict(ty=235, zoom=1.06, cx=540, cy=960, at=(540, 1018), dark=.3, rad=1000,
                  ru=("Что", "за код?"), en=("What’s", "this code?")),
    "nose": dict(zoom=2.2, cx=765, cy=1194, at=(620, 1110), dark=.35, rad=900, ru=("Откуда", "капля?"), en=("Why", "the drip?")),
    "mandarin": dict(zoom=1.12, cx=495, cy=879, at=(540, 980), dark=.25, rad=1000, ru=("Тебя", "выдаст это"), en=("This gives", "you away")),
}


def orbit():
    """Рассвет с орбиты: край Земли, тонкая атмосфера, Солнце на горизонте, звёзды."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rng = np.random.default_rng(16)
    R, ex, ey = 1750, 470, 2950
    d = np.hypot(xx - ex, yy - ey) - R                       # >0 — космос, <0 — Земля
    sx, sy = 640, ey - np.sqrt(R * R - (640 - ex) ** 2) - 4  # Солнце ровно на краю
    rs = np.hypot(xx - sx, yy - sy)
    near = np.exp(-np.abs(np.arctan2(xx - ex, ey - yy) - np.arctan2(sx - ex, ey - sy)) / .2)
    a = np.zeros((H, W, 3), np.float32) + np.array([5, 8, 20])
    st = Image.new("L", (W, H)); sd = ImageDraw.Draw(st)
    for _ in range(260):
        x, y, r = rng.uniform(0, W), rng.uniform(0, H * .7), rng.choice([.8, 1.1, 1.7, 2.4], p=[.5, .3, .15, .05])
        sd.ellipse((x - r, y - r, x + r, y + r), fill=int(rng.uniform(90, 235)))
    a += np.asarray(st).astype(np.float32)[..., None] * (d > 30)[..., None] * np.clip(rs / 700 - .3, 0, 1)[..., None]
    n = sum(np.asarray(Image.fromarray((rng.random((H // k + 2, W // (k * 3) + 2)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)).astype(np.float32) / 255 * w
            for k, w in ((120, .4), (50, .3), (22, .2), (9, .1)))
    cloud = np.clip((n - .5) * 5, 0, 1)
    deep = np.clip(-d / 620, 0, 1)
    day = (.25 + near) * np.exp(-deep * 2.6)
    earth = np.stack([18 + 30 * day, 50 + 90 * day, 105 + 130 * day], -1) * (1 - .65 * deep)[..., None]
    earth += (cloud * day)[..., None] * np.array([235, 200, 165])
    a = np.where((d < 0)[..., None], earth, a)
    for wd, col, p in ((7, (255, 250, 235), 1.0), (20, (140, 205, 255), 1.1), (62, (50, 120, 255), .8)):
        a += (np.exp(-np.abs(d - wd * .35) / wd) * (.28 + near * 1.1) * p)[..., None] * np.array(col)
    for s, col, p in ((46, (255, 255, 245), 2.2), (120, (255, 214, 120), 1.2), (330, (255, 140, 50), .62)):
        a += (np.exp(-(rs / s) ** 1.35) * p)[..., None] * np.array(col)
    th = np.arctan2(yy - sy, xx - sx)
    a += (np.clip(np.cos(th * 8 + .35), 0, 1) ** 24 * np.exp(-rs / 210) * 1.0)[..., None] * np.array([255, 225, 160])
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def base(src, c):
    im = Image.open(src).convert("RGB")
    z, (ax, ay) = c["zoom"], c["at"]
    w, h = W / z, H / z
    x0 = min(max(c["cx"] - ax / z, 0), W - w)
    y0 = min(max(c["cy"] - ay / z, 0), H - h)
    im = im.resize((W, H), Image.LANCZOS, box=(x0, y0, x0 + w, y0 + h)).filter(ImageFilter.UnsharpMask(2, 70, 2))
    px, py = (c["cx"] - x0) * z, (c["cy"] - y0) * z          # где точка оказалась на самом деле
    a = np.asarray(im).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.hypot(xx - px, (yy - py) * .8) / c["rad"]
    k = 1 - c["dark"] * np.clip(r - .45, 0, 1) ** .9
    top = 1 - .55 * np.clip((760 - yy) / 420, 0, 1)          # под надписью темнее
    a *= (k * np.minimum(1, top))[..., None]
    if "glow" in c:                                          # свет от искры — по самой искре
        hot = np.clip((np.asarray(im).astype(np.float32)[..., 2] - 215) / 40, 0, 1) * (np.hypot(xx - px, yy - py) < 190)
        for s, p in ((14, 1.5), (60, 3.2), (170, 5)):
            g = np.asarray(Image.fromarray((hot * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(s))).astype(np.float32) / 255
            a += g[..., None] * np.array(c["glow"], np.float32) * p
    if "laser" in c:
        d = np.abs(yy - py)
        a += (np.exp(-(d / 5) ** 2)[..., None] * np.array([255, 120, 110]) + np.exp(-(d / 34) ** 2)[..., None] * np.array([210, 10, 10])
              + np.exp(-(d / 130) ** 2)[..., None] * np.array([70, 0, 0])).astype(np.float32) - np.exp(-(d / 30) ** 2)[..., None] * np.array([0, 150, 150], np.float32)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    q = lambda x, y: ((x - x0) * z, (y - y0) * z)  # noqa: E731
    mark = Image.new("RGBA", (W, H)); md = ImageDraw.Draw(mark)
    if "ring" in c:
        (x, y), r = q(*c["ring"][:2]), c["ring"][2] * z
        md.ellipse((x - r, y - r, x + r, y + r), outline="#FFD93B", width=14)
    if mark.getbbox():
        im.paste(Image.new("RGB", (W, H), "#14120F"), mask=mark.getchannel("A").filter(ImageFilter.GaussianBlur(7)).point(lambda v: int(v * .6)))
        im.paste(mark, mask=mark)
    return im


def text(im, lines, top=330):
    size = 190
    while max(ImageFont.truetype(FONT, size).getlength(t) for t in lines) > 930:
        size -= 4
    f, d, y = ImageFont.truetype(FONT, size), ImageDraw.Draw(im), top + size // 2
    for t, col in zip(lines, ("#FFFFFF", "#FFD93B")):
        d.text((W // 2, y), t, font=f, fill=col, anchor="mm", stroke_width=12, stroke_fill="#14120F")
        y += int(size * 1.08)
    return im


src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
for name, c in COVERS.items():
    if sys.argv[3:] and name not in sys.argv[3:]:
        continue
    b = orbit() if name == "orbit" else base(src / f"{name}.png", c)
    for lang in ("ru", "en"):
        text(b.copy(), c[lang], c.get("ty", 330)).save(out / f"{name}-{lang}.jpg", quality=95)
