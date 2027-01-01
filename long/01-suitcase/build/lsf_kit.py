"""Общие приёмы «живой картинки» для глав lost / store / final (1920×1080, 30 к/с). Только numpy и PIL.

Кадр — массив float32 H×W×3 (0…255) в координатах картинки; камера применяется последней (cam).
Слой — float32 h×w×4 (цвет, непрозрачность 0…1) и его место на картинке.
Времена — только якоря: S.t("имя+0.2") возвращает секунду от начала плана.
"""
import json
import math
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1920, 1080, 30
EP = Path(__file__).resolve().parents[1]
FRAMES = EP / "frames"
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
YEL, WHITE, INK = (255, 215, 0), (255, 255, 255), (16, 18, 20)


# ------------------------------------------------------------------ время
def clamp(x, a=0.0, b=1.0):
    return min(max(x, a), b)


def ramp(a, b, t):
    return clamp((t - a) / (b - a)) if b > a else float(t >= a)


def smooth(a, b, t):
    k = ramp(a, b, t)
    return k * k * (3 - 2 * k)


def mix(a, b, k):
    return a + (b - a) * k


def back(k, s=1.9):
    """Вылет с перехлёстом: 0 → 1 (на полпути чуть больше 1)."""
    k = clamp(k) - 1
    return k * k * ((s + 1) * k + s) + 1


def ring(t, freq=3.0, damp=4.0):
    """Затухающее качание после толчка в t=0."""
    return math.exp(-damp * t) * math.sin(2 * math.pi * freq * t) if t > 0 else 0.0


def wob(t, f=0.3, seed=0.0):
    """Живое, не строго периодичное покачивание −1…1."""
    return 0.6 * math.sin(2 * math.pi * f * t + seed * 1.7) + 0.4 * math.sin(2 * math.pi * f * 1.618 * t + seed * 4.1)


class Shot:
    """План главы: начало, длина, якоря. Берётся из <глава>.json и <глава>-times.json."""

    def __init__(self, chapter_json, clip, outdir):
        p = Path(chapter_json)
        self.C = json.loads(p.read_text(encoding="utf-8"))
        self.A = json.loads((p.parent / f"{self.C['id']}-{self.C['lang']}-times.json").read_text(encoding="utf-8"))["anchors"]
        self.lang, self.name = self.C["lang"], clip
        shots = self.C["shots"]
        i = next(k for k, s in enumerate(shots) if Path(s.get("clip", "")).stem == clip)
        marks = [round(self.when(s["at"]) * FPS) for s in shots] + [round(self.A["END"] * FPS)]
        self.t0, self.n = marks[i] / FPS, marks[i + 1] - marks[i]
        self.dur = self.n / FPS
        self.out = Path(outdir) / f"{clip}.mp4"

    def when(self, x):
        if isinstance(x, (int, float)):
            return float(x)
        m = re.fullmatch(r"([A-Za-z_]\w*)([+-][\d.]+)?", x)
        return self.A[m[1]] + float(m[2] or 0)

    def t(self, x):
        return self.when(x) - self.t0

    def write(self, frame, spare=4):
        """frame(t, n) → кадр H×W×3; пара лишних кадров в конце — на округление."""
        self.out.parent.mkdir(parents=True, exist_ok=True)
        ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", "-threads", "2", str(self.out)], stdin=subprocess.PIPE)
        for n in range(self.n + spare):
            f = frame(min(n, self.n + spare) / FPS, n)
            ff.stdin.write(to8(f).tobytes())
        ff.stdin.close()
        if ff.wait():
            raise SystemExit(f"{self.name}: ffmpeg не собрал клип")
        print(f"{self.out.name}: {self.n} кадров, {self.dur:.2f} с", flush=True)

    def still(self, frame, times, folder):
        Path(folder).mkdir(parents=True, exist_ok=True)
        for t in times:
            Image.fromarray(to8(frame(t, round(t * FPS)))).save(Path(folder) / f"{self.name}_{t:06.2f}.jpg", quality=90)


# ------------------------------------------------------------------ картинка
def to8(f):
    return f if isinstance(f, np.ndarray) and f.dtype == np.uint8 else np.clip(f + 0.5, 0, 255).astype(np.uint8)


def load(name):
    return np.asarray(Image.open(FRAMES / name).convert("RGB")).astype(np.float32)


def cam(img, cx, cy, zoom, rot=0.0):
    """Окно камеры: центр (cx, cy) на картинке, увеличение, поворот в градусах. За края не выходит (кроме поворота)."""
    w, h = W / zoom, H / zoom
    x0, y0 = clamp(cx - w / 2, 0, W - w), clamp(cy - h / 2, 0, H - h)
    im = Image.fromarray(to8(img))
    if zoom == 1.0 and not rot:
        return np.asarray(im)
    c, s = math.cos(math.radians(rot)) / zoom, math.sin(math.radians(rot)) / zoom
    mx, my = x0 + w / 2, y0 + h / 2
    return np.asarray(im.transform((W, H), Image.Transform.AFFINE, (c, s, mx - c * W / 2 - s * H / 2, -s, c, my + s * W / 2 - c * H / 2), Image.Resampling.BICUBIC))


def view(cx, cy, zoom):
    """Перевод точки картинки в точку кадра для той же камеры, что в cam."""
    w, h = W / zoom, H / zoom
    x0, y0 = clamp(cx - w / 2, 0, W - w), clamp(cy - h / 2, 0, H - h)
    return lambda x, y: ((x - x0) * zoom, (y - y0) * zoom)


def blur(a, r):
    """Гауссово размытие: маска H×W (0…1) или картинка."""
    if r <= 0:
        return a
    if a.ndim == 2:
        return np.asarray(Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255
    return np.asarray(Image.fromarray(to8(a)).filter(ImageFilter.GaussianBlur(r))).astype(np.float32)


def poly(points, feather=1.5, size=(W, H)):
    """Маска-многоугольник 0…1 с мягким краем."""
    im = Image.new("L", size, 0)
    ImageDraw.Draw(im).polygon([tuple(p) for p in points], fill=255)
    return blur(np.asarray(im).astype(np.float32) / 255, feather)


def ellipse(cx, cy, rx, ry, feather=2.0, size=(W, H)):
    im = Image.new("L", size, 0)
    ImageDraw.Draw(im).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
    return blur(np.asarray(im).astype(np.float32) / 255, feather)


def differ(img, plate, lo=14, hi=34, grow=0, smooth_r=0.8):
    """Маска «что на img нового против чистого фона plate»."""
    d = np.abs(blur(img, 0.6) - blur(plate, 0.6)).max(2)
    m = np.clip((d - lo) / (hi - lo), 0, 1)
    im = Image.fromarray((m * 255).astype(np.uint8))
    if grow > 0:
        im = im.filter(ImageFilter.MaxFilter(2 * grow + 1)).filter(ImageFilter.MinFilter(2 * grow + 1))
    return blur(np.asarray(im).astype(np.float32) / 255, smooth_r)


def sample(src, x, y):
    """Билинейная выборка src (h×w×c) в точках x, y; за краем — крайние точки."""
    h, w = src.shape[:2]
    x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001)
    xi, yi = x.astype(np.int32), y.astype(np.int32)
    fx, fy = (x - xi)[..., None].astype(np.float32), (y - yi)[..., None].astype(np.float32)
    f = src.reshape(h * w, -1)
    i = yi * w + xi
    return (f[i] * (1 - fx) + f[i + 1] * fx) * (1 - fy) + (f[i + w] * (1 - fx) + f[i + w + 1] * fx) * fy


class Warp:
    """Мягкая деформация участка картинки: weight (0…1) — насколько точка слушается движения.

    apply(img, move) меняет img на месте; move(X, Y, weight) → (dx, dy) — откуда брать точку (обратный сдвиг).
    """

    def __init__(self, box, weight=None):
        self.x0, self.y0, self.x1, self.y1 = box
        self.Y, self.X = np.mgrid[self.y0:self.y1, self.x0:self.x1].astype(np.float32)
        self.w = np.ones(self.X.shape, np.float32) if weight is None else weight[self.y0:self.y1, self.x0:self.x1]

    def grab(self, img, move):
        dx, dy = move(self.X, self.Y, self.w)
        return sample(img, self.X + dx, self.Y + dy)

    def apply(self, img, move, src=None):
        img[self.y0:self.y1, self.x0:self.x1] = self.grab(img.copy() if src is None else src, move)
        return img


def turn(px, py, deg, sx=0.0, sy=0.0):
    """Поворот вокруг (px, py) на deg градусов (по часовой) с учётом веса точки, плюс сдвиг."""
    a = math.radians(deg)

    def move(X, Y, w):
        th = a * w
        c, s = np.cos(th), np.sin(th)
        rx, ry = X - px - sx * w, Y - py - sy * w
        return px + c * rx + s * ry - X, py - s * rx + c * ry - Y
    return move


def along(p0, p1, a=0.0, b=1.0):
    """Вес вдоль конечности: 0 у p0 (после доли a), 1 к доле b на пути к p1."""
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    k = ((X - p0[0]) * dx + (Y - p0[1]) * dy) / (dx * dx + dy * dy)
    k = np.clip((k - a) / (b - a), 0, 1)
    return k * k * (3 - 2 * k)


def over(img, rgb, alpha, x=0, y=0):
    """Наложить rgb (h×w×3 или цвет) с маской alpha (h×w) в точку (x, y) картинки, на месте."""
    h, w = alpha.shape
    x, y = int(round(x)), int(round(y))
    X0, Y0, X1, Y1 = max(x, 0), max(y, 0), min(x + w, img.shape[1]), min(y + h, img.shape[0])
    if X1 <= X0 or Y1 <= Y0:
        return img
    a = alpha[Y0 - y:Y1 - y, X0 - x:X1 - x, None]
    c = rgb[Y0 - y:Y1 - y, X0 - x:X1 - x] if isinstance(rgb, np.ndarray) and rgb.ndim == 3 else np.asarray(rgb, np.float32)
    r = img[Y0:Y1, X0:X1]
    img[Y0:Y1, X0:X1] = r + (c - r) * a
    return img


def light(img, color, alpha, x=0, y=0):
    """Добавить свет (экран) цветом color по маске alpha."""
    h, w = alpha.shape
    X0, Y0, X1, Y1 = max(x, 0), max(y, 0), min(x + w, img.shape[1]), min(y + h, img.shape[0])
    if X1 <= X0 or Y1 <= Y0:
        return img
    a = alpha[Y0 - y:Y1 - y, X0 - x:X1 - x, None]
    r = img[Y0:Y1, X0:X1]
    img[Y0:Y1, X0:X1] = r + (255 - np.minimum(r, 255)) * a * (np.asarray(color, np.float32) / 255)
    return img


def soft(r, power=2.0):
    """Мягкое круглое пятно радиуса r: маска (2r × 2r)."""
    r = int(r)
    Y, X = np.mgrid[-r:r, -r:r].astype(np.float32) / r
    return np.clip(1 - np.sqrt(X * X + Y * Y), 0, 1) ** power


def place(layer, size, px, py, x, y, rot=0.0, sx=1.0, sy=1.0, shear=0.0):
    """Слой h×w×4 → слой размера size: точка (px, py) слоя встаёт в (x, y), поворот по часовой, масштаб."""
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    sx, sy = (sx if abs(sx) > 1e-3 else 1e-3), (sy if abs(sy) > 1e-3 else 1e-3)
    m = (c / sx, s / sx, px - (c * x + s * y) / sx, -s / sy, c / sy, py - (-s * x + c * y) / sy)
    if shear:
        m = (m[0] + shear * m[3], m[1] + shear * m[4], m[2] + shear * (m[5] - py), *m[3:])
    pre = layer.copy()
    pre[..., :3] *= layer[..., 3:]
    im = np.dstack([pre[..., :3], layer[..., 3:] * 255])
    im = np.asarray(Image.fromarray(to8(im), "RGBA" if False else None).transform(size, Image.Transform.AFFINE, m, Image.Resampling.BICUBIC)).astype(np.float32)
    al = im[..., 3:] / 255
    return np.dstack([im[..., :3] / np.maximum(al, 1e-3), al[..., 0]])


def stick(img, layer, px, py, x, y, rot=0.0, sx=1.0, sy=None, shear=0.0, opacity=1.0, shade=1.0):
    """place + over, но считает только нужный прямоугольник."""
    sy = sx if sy is None else sy
    h, w = layer.shape[:2]
    r = int(math.hypot(max(px, w - px) * abs(sx), max(py, h - py) * abs(sy)) + abs(shear) * h + 3)
    bx, by = int(x) - r, int(y) - r
    L = place(layer, (2 * r, 2 * r), px, py, x - bx, y - by, rot, sx, sy, shear)
    return over(img, L[..., :3] * shade, np.clip(L[..., 3] * opacity, 0, 1), bx, by)


def stamp(img, box):
    """Вырезать слой img·mask: cut(img, mask, box) → h×w×4."""
    x0, y0, x1, y1 = box
    return img[y0:y1, x0:x1]


def cut(img, mask, box):
    x0, y0, x1, y1 = box
    return np.dstack([img[y0:y1, x0:x1, :3], mask[y0:y1, x0:x1]])


# ------------------------------------------------------------------ цифры и знаки
def text_layer(s, size, fill=WHITE, outline=10, ink=INK, shadow=8):
    """Крупные цифры с обводкой и мягкой тенью → слой h×w×4 (поля по 60 точек)."""
    f = ImageFont.truetype(FONT, size)
    x0, y0, x1, y1 = f.getbbox(s, stroke_width=outline)
    w, h, pad = x1 - x0, y1 - y0, 60
    im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (*ink, 0))
    sh = Image.new("L", im.size, 0)
    ImageDraw.Draw(sh).text((pad - x0, pad - y0 + shadow), s, font=f, fill=190, stroke_width=outline, stroke_fill=190)
    im.putalpha(sh.filter(ImageFilter.GaussianBlur(shadow)))
    top = Image.new("RGBA", im.size, (*ink, 0))
    ImageDraw.Draw(top).text((pad - x0, pad - y0), s, font=f, fill=(*fill, 255), stroke_width=outline, stroke_fill=(*ink, 255))
    im = Image.alpha_composite(im, top)
    a = np.asarray(im).astype(np.float32)
    a[..., 3] /= 255
    return a


_cache = {}


def label(img, s, size, x, y, scale=1.0, fill=WHITE, rot=0.0, opacity=1.0, anchor="c", outline=10):
    """Поставить цифры s: (x, y) — центр ('c') или левый край ('l') в точках кадра."""
    if scale <= 0.01 or opacity <= 0.01:
        return img
    k = (s, size, fill, outline)
    if k not in _cache:
        _cache[k] = text_layer(s, size, fill, outline)
    L = _cache[k]
    h, w = L.shape[:2]
    return stick(img, L, w / 2 if anchor == "c" else 60, h / 2, x, y, rot, scale, opacity=opacity)


def dust(img, t, box, n=40, seed=3, color=(255, 236, 200), size=(1.5, 4.0), power=0.5, drift=(7, -5)):
    """Пылинки в луче света: медленно плывут и мерцают."""
    rng = np.random.default_rng(seed)
    x0, y0, x1, y1 = box
    for i in range(n):
        bx, by, ph, r = rng.uniform(0, x1 - x0), rng.uniform(0, y1 - y0), rng.uniform(0, 6.28), rng.uniform(*size)
        x = x0 + (bx + drift[0] * t + 9 * math.sin(0.5 * t + ph)) % (x1 - x0)
        y = y0 + (by + drift[1] * t + 7 * math.sin(0.7 * t + 2 * ph)) % (y1 - y0)
        edge = min(x - x0, x1 - x, y - y0, y1 - y) / 60
        a = power * (0.45 + 0.55 * math.sin(1.1 * t + ph * 3)) * clamp(edge)
        if a > 0.02:
            m = soft(r * 2.2, 1.3) * a
            light(img, color, m, int(x), int(y))
    return img


def glint(img, x, y, r, k, color=(255, 255, 255), rot=0.0):
    """Звёздочка-блик: k 0…1 — яркость и размер."""
    if k <= 0.01:
        return img
    R = int(r * 1.05)
    Y, X = np.mgrid[-R:R, -R:R].astype(np.float32)
    c, s = math.cos(rot), math.sin(rot)
    u, v = np.abs(c * X + s * Y) / r, np.abs(-s * X + c * Y) / r
    star = np.clip(1 - u / k, 0, 1) ** 2 * np.exp(-(v * 34) ** 1.2) + np.clip(1 - v / k, 0, 1) ** 2 * np.exp(-(u * 34) ** 1.2)
    core = np.exp(-(u * u + v * v) * 60)
    return light(img, color, np.clip(star * 0.95 + core * 0.9, 0, 1) * k, int(x) - R, int(y) - R)


# ------------------------------------------------------------------ чужой клип, лента, шторки
class Clip:
    """Кадры готового mp4 по номеру (30 к/с); после конца — последний кадр."""

    def __init__(self, path, size=(W, H), crop=None, hold=2):
        self.path, self.size, self.vf, self.p, self.k, self.last = str(path), size, (crop + "," if crop else "") + f"scale={size[0]}:{size[1]}:flags=lanczos", None, -1, None
        self.keep, self.hold = {}, hold                                                            # последние hold кадров — для хода назад
        if not Path(path).exists():
            raise SystemExit(f"нет клипа {path} — сначала шаг 3d")

    def get(self, n):
        n = max(n, 0)
        if n in self.keep:
            return self.keep[n].astype(np.float32)
        if self.p is None or n < self.k or n > self.k + 90:
            if self.p:
                self.p.stdout.close(); self.p.kill()
            self.p = subprocess.Popen(["ffmpeg", "-hide_banner", "-v", "error", "-ss", f"{max(n - 0.5, 0) / FPS:.4f}", "-i", self.path, "-vf", self.vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-threads", "2", "-"], stdout=subprocess.PIPE)
            self.k = n - 1
        while self.k < n:
            raw = self.p.stdout.read(self.size[0] * self.size[1] * 3)
            self.k += 1
            if len(raw) == self.size[0] * self.size[1] * 3:
                self.last = np.frombuffer(raw, np.uint8).reshape(self.size[1], self.size[0], 3)
                self.keep[self.k] = self.last
                self.keep.pop(self.k - self.hold, None)
        return self.last.astype(np.float32)


class Flow:
    """Едущая лента: рисунок планок ползёт по полю скоростей двумя сменяющимися фазами (без видимого шва)."""

    def __init__(self, src, mask, vx, vy, period=0.9):
        ys, xs = np.nonzero(mask > 0.01)
        self.box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
        x0, y0, x1, y1 = self.box
        self.src, self.m, self.T = src, mask[y0:y1, x0:x1, None], period
        self.Y, self.X = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        self.vx, self.vy = (v(self.X, self.Y) if callable(v) else v for v in (vx, vy))

    def draw(self, img, way):
        """way — пройденный путь в секундах хода ленты (интеграл скорости)."""
        x0, y0, x1, y1 = self.box
        acc = 0
        for p in (0.0, 0.5):
            k = (way / self.T + p) % 1.0
            d = (k - 0.5) * self.T
            acc = acc + sample(self.src, self.X - self.vx * d, self.Y - self.vy * d) * (1 - abs(2 * k - 1))
        r = img[y0:y1, x0:x1]
        img[y0:y1, x0:x1] = r + (acc - r) * self.m
        return img


def strips(y_top, y_bot, amp, power=1.8):
    """Качание шторок: amp(X) — сдвиг нижнего края в точках; верх закреплён."""
    def move(X, Y, w):
        k = np.clip((Y - y_top(X)) / (y_bot(X) - y_top(X)), 0, 1.05) ** power
        return -amp(X) * k * w, 0.10 * np.abs(amp(X)) * k * w
    return move


# ------------------------------------------------------------------ части тела отдельным слоем
def heal(img, mask, grow=6):
    """Закрасить область mask соседними цветами (пирамида «сжать — растянуть»): фон там и так размыт."""
    m = np.asarray(Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * grow + 1))).astype(np.float32) / 255
    ys, xs = np.nonzero(m > 0.01)
    pad = 96
    x0, y0, x1, y1 = max(xs.min() - pad, 0), max(ys.min() - pad, 0), min(xs.max() + pad, img.shape[1]), min(ys.max() + pad, img.shape[0])
    a, k = img[y0:y1, x0:x1, :3], np.clip(1 - m[y0:y1, x0:x1], 0, 1)[..., None]
    size, levels = (x1 - x0, y1 - y0), []
    c, w = a * k, k
    while min(c.shape[:2]) > 3:
        levels.append((c, w))
        h2, w2 = (c.shape[0] + 1) // 2, (c.shape[1] + 1) // 2
        rs = lambda z: np.dstack([np.asarray(Image.fromarray(z[..., i].astype(np.float32)).resize((w2, h2), Image.Resampling.BOX)) for i in range(z.shape[2])])
        c, w = rs(c), rs(w)
    fill = c / np.maximum(w, 1e-4)
    for c, w in reversed(levels):
        up = np.dstack([np.asarray(Image.fromarray(fill[..., i].astype(np.float32)).resize((c.shape[1], c.shape[0]), Image.Resampling.BICUBIC)) for i in range(3)])
        kk = np.clip(w * 1.5, 0, 1)
        fill = np.where(w > 1e-3, c / np.maximum(w, 1e-3), 0) * kk + up * (1 - kk)
    out = img.copy()
    mm = np.clip(blur(m, 2)[y0:y1, x0:x1, None] * 1.6, 0, 1)
    out[y0:y1, x0:x1, :3] = a * (1 - mm) + fill * mm
    return out


def warm(img, lo=30, hi=52):
    """Ключ по цвету: кожа, красный и бежевый против серо-голубого зала."""
    return np.clip((img[..., 0] - img[..., 2] - lo) / (hi - lo), 0, 1)


def closed(mask, r=4):
    """Заделать мелкие дырки маски."""
    im = Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.MaxFilter(2 * r + 1)).filter(ImageFilter.MinFilter(2 * r + 1))).astype(np.float32) / 255


def near(mask, reach):
    """1 на предмете и рядом с ним, плавно до 0 на расстоянии reach: фон у края тянется за предметом, дыр и ореолов нет."""
    im = Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8)).resize((W // 4, H // 4), Image.Resampling.BOX)
    r = max(int(reach * 0.55 / 4), 1)
    im = im.point(lambda v: 255 if v > 60 else 0).filter(ImageFilter.MaxFilter(2 * r + 1)).filter(ImageFilter.GaussianBlur(reach * 0.25 / 4))
    return np.asarray(im.resize((W, H), Image.Resampling.BICUBIC)).astype(np.float32) / 255


class Limb:
    """Рука, нога, предмет: крутится вокруг сустава целиком, у сустава гнётся мягко, фон рядом подтягивается.

    guard — маска того, что двигать нельзя (лицо).
    """

    def __init__(self, mask, pivot, tip, bend=(0.0, 0.35), reach=56, guard=None):
        w = near(mask, reach) * along(pivot, tip, *bend)
        if guard is not None:
            w = w * (1 - guard)
        ys, xs = np.nonzero(w > 0.004)
        self.warp, self.pivot = Warp((max(xs.min() - 4, 0), max(ys.min() - 4, 0), min(xs.max() + 4, W), min(ys.max() + 4, H)), w), pivot

    def draw(self, out, deg=0.0, dx=0.0, dy=0.0):
        return self.warp.apply(out, turn(*self.pivot, deg, dx, dy))


def duck_layer():
    """Утка, вырезанная с k11 (контур обведён вручную): слой 210×208, середина низа — точка (107, 190)."""
    a = load("k11-note.png")
    m = np.maximum.reduce([ellipse(1465.5, 178.5, 52, 51, 0.9),
                           poly([(1398, 173), (1402, 167), (1412, 166.5), (1432, 166), (1446, 176), (1458, 203), (1452, 209), (1430, 210), (1412, 207), (1403, 198), (1401, 190), (1405, 184), (1399, 180)], 0.9),
                           poly([(1402, 196.5), (1385, 204), (1374, 216), (1369, 230), (1365, 250), (1367, 270), (1373, 285), (1385, 299), (1395, 303), (1425, 297), (1450, 298), (1480, 302), (1510, 308), (1524, 303), (1536, 285), (1545, 260), (1548, 240), (1546, 222), (1540, 214), (1530, 212), (1515, 215), (1500, 216), (1440, 220)], 0.9)])
    return cut(a, m, (1350, 110, 1560, 318))


def clean_hall():
    """Пустой зал выдачи: k08b, а на месте сидящих детей — k08 (картинки совпадают точка в точку)."""
    a, b = load("k08-empty.png"), load("k08b-empty-wait.png")
    kids = np.maximum(differ(b, a, 12, 26, 3) * poly([(700, 300), (1420, 300), (1420, 1000), (700, 1000)], 1), poly([(1075, 480), (1290, 480), (1310, 660), (1000, 660)], 1))
    kids = np.clip(blur(near(kids, 8), 2) * 1.6, 0, 1)
    return b + (a - b) * kids[..., None]


class Puppet:
    """Человек на картинке, у которого есть чистый фон: двигается сам, а окна за ним не гнутся.

    region — где он стоит (многоугольник с запасом); weights — список весов 0…1 для частей тела.
    draw(img, moves) — по движению (как в Warp) на каждую часть; сдвиги складываются.
    """

    def __init__(self, a, clean, region, weights, grow=3):
        m = np.clip(differ(a, clean, 14, 28, 2) * (region > 0.5), 0, 1)
        im = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(7))   # без мелкого мусора окон
        m = np.asarray(im).astype(np.float32) / 255
        m = np.asarray(Image.fromarray((closed(m, 9) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * grow + 1))).astype(np.float32) / 255
        m = blur(m, 1.2)
        ys, xs = np.nonzero(m > 0.01)
        pad = 30
        self.box = x0, y0, x1, y1 = max(xs.min() - pad, 0), max(ys.min() - pad, 0), min(xs.max() + pad, W), min(ys.max() + pad, H)
        self.Y, self.X = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        self.m, self.w = m[y0:y1, x0:x1, None], [w[y0:y1, x0:x1] for w in weights]
        self.clean = clean[y0:y1, x0:x1]
        self.src = np.dstack([a[y0:y1, x0:x1], self.m])

    def draw(self, img, moves):
        x0, y0, x1, y1 = self.box
        dx, dy = np.zeros_like(self.X), np.zeros_like(self.X)
        for mv, w in zip(moves, self.w):
            a, b = mv(self.X, self.Y, w)
            dx, dy = dx + a, dy + b
        L = sample(self.src, self.X - x0 + dx, self.Y - y0 + dy)
        r = img[y0:y1, x0:x1]
        r = r + (self.clean - r) * self.m
        img[y0:y1, x0:x1] = r + (L[..., :3] - r) * L[..., 3:]
        return img
