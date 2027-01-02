"""Общие детали для живых картинок глав tag / plane / transfer (numpy + PIL, без сторонних сервисов).

times()      времена главы из chapters/<глава>-<язык>-times.json, выражения вида "fix-0.2"
Film         кадры numpy/PIL → mp4 через ffmpeg
matte()      вырезать предмет по контуру: край дотягивается до настоящего (направленный фильтр)
inpaint()    дорисовать то, что было за предметом, кусочками соседнего фона (PatchMatch); результат кладётся в layers/
spin(), cut(), paste(), crop()  повороты, вырезы, склейка слоёв, камера
"""
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FRAMES, LAYERS = ROOT / "frames", ROOT / "layers"
W, H, FPS = 1920, 1080, 30
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"


# ------------------------------ время ------------------------------
class Times:
    """T("fix+0.3") → секунда главы. Якоря — из разметки; неизвестное имя — ошибка."""

    def __init__(self, chapter, lang="ru", path=None):
        p = Path(path) if path else ROOT / "chapters" / f"{chapter}-{lang}-times.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        self.a, self.total, self.lang = d["anchors"], d["total"], lang

    def __call__(self, x):
        if isinstance(x, (int, float)):
            return float(x)
        m = re.fullmatch(r"([A-Za-z_]\w*)([+-][\d.]+)?", x)
        if not m or m[1] not in self.a:
            sys.exit(f"нет якоря «{x}»")
        return self.a[m[1]] + float(m[2] or 0)


def clamp(x, a=0.0, b=1.0):
    return min(max(x, a), b)


def ramp(t, a, b):
    return clamp((t - a) / (b - a)) if b > a else float(t >= b)


def smooth(x):
    x = clamp(x) if np.isscalar(x) else np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def lerp(a, b, k):
    return a + (b - a) * k


def back(x, s=1.9):
    """Выезд с лёгким перелётом."""
    x = clamp(x) - 1
    return x * x * ((s + 1) * x + s) + 1


def bump(t, at, rise=0.03, fall=0.35):
    """Вспышка: быстро вверх, плавно вниз."""
    if t < at - rise:
        return 0.0
    return ramp(t, at - rise, at) if t < at else math.exp(-(t - at) / fall * 3)


def noise1(t, seed=0):
    """Плавный шум −1…1."""
    s = seed * 12.9898
    return (math.sin(t * 1.7 + s) + 0.6 * math.sin(t * 3.1 + s * 2.3) + 0.35 * math.sin(t * 5.9 + s * 4.1)) / 1.95


# ------------------------------ видео ------------------------------
class Film:
    """with Film(out, seconds) as f: for t in f.times(): f.add(image)"""

    def __init__(self, out, seconds, fps=FPS, extra=0.3, size=(W, H)):
        self.n, self.fps = math.ceil((seconds + extra) * fps), fps
        self.out = Path(out)
        self.out.parent.mkdir(parents=True, exist_ok=True)
        self.p = subprocess.Popen(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}",
                                   "-r", str(fps), "-i", "-", "-vf", "scale=1920:1080:flags=lanczos", "-c:v", "libx264", "-crf", "14", "-preset", "fast",
                                   "-threads", "2", "-pix_fmt", "yuv420p", str(self.out)], stdin=subprocess.PIPE)

    def __enter__(self):
        return self

    def times(self):
        for i in range(self.n):
            yield i / self.fps

    def add(self, im):
        if isinstance(im, np.ndarray):
            im = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))
        self.p.stdin.write(im.convert("RGB").tobytes())

    def __exit__(self, *e):
        self.p.stdin.close()
        if self.p.wait():
            sys.exit(f"ffmpeg не собрал {self.out.name}")
        if not e[0]:
            print(f"{self.out.name}: {self.n} кадров")


class Clip:
    """Кадры готового mp4 по времени клипа: подряд — потоком, вразнобой — с перемоткой."""

    def __init__(self, path, size=(W, H)):
        self.path, self.size, self.p, self.i, self.im = Path(path), size, None, -1, None
        if not self.path.exists():
            sys.exit(f"нет клипа {self.path}")

    def __call__(self, t):
        n = max(int(round(t * FPS)), 0)
        if self.p is None or n < self.i or n > self.i + 45:
            if self.p:
                self.p.kill(); self.p.wait()
            self.p = subprocess.Popen(["ffmpeg", "-hide_banner", "-v", "quiet", "-ss", f"{max(n / FPS - .001, 0):.4f}", "-i", str(self.path), "-vf", f"fps={FPS},scale={self.size[0]}:{self.size[1]}:flags=bicubic",
                                       "-f", "rawvideo", "-pix_fmt", "rgb24", "-threads", "1", "-"], stdout=subprocess.PIPE)
            self.i = n - 1
        while self.i < n:
            b = self.p.stdout.read(self.size[0] * self.size[1] * 3)
            if len(b) < self.size[0] * self.size[1] * 3:           # клип кончился — держим последний кадр
                self.i = n
                break
            self.im = Image.frombytes("RGB", self.size, b); self.i += 1
        return self.im.copy()


def cli(modes, chapter):
    """Общий запуск: файл.py <что> <выход.mp4> [--times f.json] [--stills "1.2,3" (секунды главы) → папка вместо mp4]"""
    a = sys.argv[1:]
    opt = {k: a[a.index(k) + 1] for k in ("--times", "--stills", "--lang", "--render") if k in a}
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or not a[i - 1].startswith("--"))]
    if len(pos) < 2 or pos[0] not in modes:
        sys.exit(f"Использование: {Path(sys.argv[0]).name} <{'|'.join(modes)}> <выход.mp4> [--times файл] [--stills \"сек,сек\"]")
    T = Times(chapter, opt.get("--lang", "ru"), opt.get("--times"))
    T.render = Path(opt.get("--render") or Path(pos[1]).parent)        # где лежат готовые 3D-клипы
    a0, a1, make = modes[pos[0]]
    t0, t1 = T(a0), T(a1)
    draw = make(T)
    if "--stills" in opt:
        out = Path(pos[1]); out.mkdir(parents=True, exist_ok=True)
        for s in opt["--stills"].split(","):
            t = float(s) if re.fullmatch(r"[\d.]+", s) else T(s)
            im = draw(t)
            (im if isinstance(im, Image.Image) else Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))).convert("RGB").save(out / f"{pos[0]}_{t:06.2f}.jpg", quality=93)
        return
    with Film(pos[1], t1 - t0) as f:
        for t in f.times():
            f.add(draw(t0 + t))


# ------------------------------ вырезание ------------------------------
def load(name):
    return Image.open(FRAMES / name).convert("RGB")


def arr(im):
    return np.asarray(im, dtype=np.float32)


def poly(points, size=(W, H), ss=2, blur=0.0):
    """Маска многоугольника(ов) 0…1."""
    im = Image.new("L", (size[0] * ss, size[1] * ss), 0)
    d = ImageDraw.Draw(im)
    for p in points if isinstance(points[0][0], (tuple, list)) else [points]:
        d.polygon([(x * ss, y * ss) for x, y in p], fill=255)
    im = im.resize(size, Image.Resampling.BOX)
    return arr(im.filter(ImageFilter.GaussianBlur(blur)) if blur else im) / 255


def box(y, r):
    """Среднее в окне (2r+1)² через накопленные суммы."""
    p = np.pad(y, [(r + 1, r), (r + 1, r)] + [(0, 0)] * (y.ndim - 2), mode="edge").astype(np.float64)
    c = p.cumsum(0).cumsum(1)
    k = 2 * r + 1
    return ((c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)).astype(np.float32)


def hblur(y, r):
    """Размыть только по горизонтали (окно 2r+1)."""
    c = np.pad(y, ((0, 0), (r + 1, r), (0, 0)), mode="edge").astype(np.float64).cumsum(1)
    return ((c[:, 2 * r + 1:] - c[:, :-2 * r - 1]) / (2 * r + 1)).astype(np.float32)


def matte(im, mask, r=8, eps=40.0, band=10, hard=0.0):
    """Черновой контур → мягкая маска, прилипшая к настоящему краю. band — где край разрешено двигать (px)."""
    g = arr(im) if not isinstance(im, np.ndarray) else im
    ys, xs = np.nonzero(mask > 0.02)
    y0, y1, x0, x1 = max(ys.min() - 40, 0), min(ys.max() + 40, g.shape[0]), max(xs.min() - 40, 0), min(xs.max() + 40, g.shape[1])
    I, p = g[y0:y1, x0:x1], mask[y0:y1, x0:x1].astype(np.float32)
    mI, mp = box(I, r), box(p, r)
    cov = box(I * p[..., None], r) - mI * mp[..., None]
    S = np.empty(I.shape[:2] + (3, 3), np.float32)
    for a in range(3):
        for b in range(a, 3):
            S[..., a, b] = S[..., b, a] = box(I[..., a] * I[..., b], r) - mI[..., a] * mI[..., b]
    S += np.eye(3, dtype=np.float32) * eps
    k = np.linalg.solve(S.astype(np.float64), cov[..., None].astype(np.float64))[..., 0].astype(np.float32)
    b = mp - (k * mI).sum(-1)
    q = (box(k, r) * I).sum(-1) + box(b, r)
    inner, outer = box(p, band) > 0.995, box(p, band) < 0.005
    q = np.clip((q - 0.5) * (1.6 + hard) + 0.5, 0, 1)
    q[inner] = 1; q[outer] = 0
    out = np.zeros_like(mask, dtype=np.float32)
    out[y0:y1, x0:x1] = q
    return out


def cut(im, mask):
    """Вырезанный предмет RGBA (весь кадр)."""
    im = im.convert("RGB").copy()
    im.putalpha(Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8)))
    return im


def bbox(rgba, pad=2):
    b = rgba.getchannel("A").getbbox()
    b = (max(b[0] - pad, 0), max(b[1] - pad, 0), min(b[2] + pad, rgba.width), min(b[3] + pad, rgba.height))
    return rgba.crop(b), b[:2]


# ------------------------------ слои ------------------------------
def premul(im):
    a = np.asarray(im, dtype=np.float32).copy()
    a[..., :3] *= a[..., 3:] / 255
    return Image.fromarray(a.round().astype(np.uint8), "RGBA")


def affine(im, M, size=(W, H), resample=Image.Resampling.BICUBIC):
    """Слой → холст. M — прямая матрица 2×3 (точка слоя → точка холста)."""
    A = np.vstack([np.asarray(M, float), [0, 0, 1]])
    I = np.linalg.inv(A)
    return im.transform(size, Image.Transform.AFFINE, tuple(I[:2].ravel()), resample)


def pose(pivot, to=None, deg=0.0, sx=1.0, sy=None):
    """Матрица: повернуть/растянуть вокруг точки слоя pivot и поставить её в to."""
    to, sy = to or pivot, sx if sy is None else sy
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    M = np.array([[c * sx, -s * sy, 0], [s * sx, c * sy, 0]], float)
    M[:, 2] = np.array(to, float) - M[:, :2] @ np.array(pivot, float)
    return M


def paste(dst, sprite, M=None, at=None, alpha=1.0):
    """Положить слой RGBA (непремультиплицированный) на RGB-картинку dst; рисуется только нужный прямоугольник."""
    if M is None:
        M = np.array([[1, 0, (at or (0, 0))[0]], [0, 1, (at or (0, 0))[1]]], float)
    M = np.asarray(M, float)
    c = np.array([[0, sprite.width, 0, sprite.width], [0, 0, sprite.height, sprite.height], [1, 1, 1, 1]], float)
    q = M @ c
    x0, y0 = math.floor(max(q[0].min() - 1, 0)), math.floor(max(q[1].min() - 1, 0))
    x1, y1 = math.ceil(min(q[0].max() + 1, dst.width)), math.ceil(min(q[1].max() + 1, dst.height))
    if x1 <= x0 or y1 <= y0:
        return dst
    M = M.copy(); M[:, 2] -= (x0, y0)
    lay = affine(premul(sprite), M, (x1 - x0, y1 - y0))
    a = np.asarray(lay, dtype=np.float32)
    bg = np.asarray(dst.crop((x0, y0, x1, y1)), dtype=np.float32)
    out = bg * (1 - a[..., 3:] * (alpha / 255)) + a[..., :3] * alpha
    dst.paste(Image.fromarray(np.clip(out, 0, 255).round().astype(np.uint8)), (x0, y0))
    return dst


def shadow(sprite, blur=14, color=(20, 10, 6), pad=60, power=1.0):
    """Мягкая тень предмета: слой того же размера + поля pad."""
    a = Image.new("L", (sprite.width + 2 * pad, sprite.height + 2 * pad), 0)
    a.paste(sprite.getchannel("A"), (pad, pad))
    a = a.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(min(v * power, 255)))
    s = Image.new("RGB", a.size, color); s.putalpha(a)
    return s


def crop(im, cx, cy, zoom, size=(W, H)):
    """Камера: окно с центром (cx, cy) и увеличением zoom, не выходит за картинку."""
    w, h = im.width / zoom, im.height / zoom
    x0, y0 = min(max(cx - w / 2, 0), im.width - w), min(max(cy - h / 2, 0), im.height - h)
    if zoom == 1 and im.size == size:
        return im
    return im.transform(size, Image.Transform.AFFINE, (w / size[0], 0, x0, 0, h / size[1], y0), Image.Resampling.BICUBIC)


def warp(im, fx, fy, rect):
    """Сдвиг точек в прямоугольнике rect: картинка(x+fx, y+fy). fx, fy — массивы размера rect. Билинейно."""
    x0, y0, x1, y1 = rect
    g = np.asarray(im, dtype=np.float32)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    return bilinear(g, xx + fx, yy + fy)


def bilinear(g, x, y):
    x = np.clip(x, 0, g.shape[1] - 1.001); y = np.clip(y, 0, g.shape[0] - 1.001)
    xi, yi = x.astype(np.int32), y.astype(np.int32)
    u, v = (x - xi), (y - yi)
    if g.ndim == 3:
        u, v = u[..., None], v[..., None]
    a, b = g[yi, xi], g[yi, xi + 1]
    c, d = g[yi + 1, xi], g[yi + 1, xi + 1]
    return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v


def glow(size, c, r, color, power=1.0, squash=1.0):
    """Световое пятно для сложения: float-массив (h, w, 3)."""
    yy, xx = np.mgrid[0:size[1], 0:size[0]].astype(np.float32)
    d = ((xx - c[0]) ** 2 + ((yy - c[1]) / squash) ** 2) / (r * r)
    return np.exp(-d * 2.2)[..., None] * np.array(color, np.float32) * power


def screen(base, light):
    """Сложение света «экраном»: светлое не выгорает."""
    b = base if isinstance(base, np.ndarray) else arr(base)
    return 255 - (255 - b) * (1 - np.clip(light, 0, 255) / 255)


# ------------------------------ дорисовка фона ------------------------------
def _shrink(a, s):
    h, w = a.shape[0] // s, a.shape[1] // s
    a = a[:h * s, :w * s]
    return a.reshape(h, s, w, s, *a.shape[2:]).mean((1, 3))


def _level(img, hole, src, off, rng, iters, r=3, em=3, dymax=None):
    """Один уровень: ищем похожие кусочки и голосуем ими внутри дыры."""
    h, w = hole.shape
    dy, dx = [v.ravel() for v in np.mgrid[-r:r + 1, -r:r + 1]]
    bad = (~src | hole).astype(np.float32)
    ok = box(bad, r) < 1e-4
    ok[:r] = ok[-r:] = False; ok[:, :r] = ok[:, -r:] = False
    if not ok.any():
        raise ValueError("не из чего дорисовывать")
    oy, ox = np.nonzero(ok)
    tgt = box(hole.astype(np.float32), r) > 1e-4
    ty, tx = np.nonzero(tgt)
    n = len(ty)
    idx = -np.ones((h, w), np.int64); idx[ty, tx] = np.arange(n)
    near = (lambda g, y: g) if dymax is None else (lambda g, y: g & (np.abs(y - ty) <= dymax))
    if off is None and dymax is not None:                       # сначала — похожее место в той же строке
        sy, sx = ty.copy(), rng.integers(r, w - r, n)
        for _ in range(60):
            f = np.nonzero(~ok[sy, sx])[0]
            if not len(f):
                break
            sy[f] = np.clip(ty[f] + rng.integers(-dymax, dymax + 1, len(f)), 0, h - 1); sx[f] = rng.integers(r, w - r, len(f))
        f = np.nonzero(~ok[sy, sx])[0]; k = rng.integers(len(oy), size=len(f)); sy[f], sx[f] = oy[k], ox[k]
    elif off is None:
        k = rng.integers(len(oy), size=n); sy, sx = oy[k], ox[k]
    else:
        sy, sx = off[0][ty, tx] + ty, off[1][ty, tx] + tx
        sy, sx = np.clip(sy, 0, h - 1), np.clip(sx, 0, w - 1)
        fix = ~ok[sy, sx]
        k = rng.integers(len(oy), size=n); sy[fix], sx[fix] = oy[k][fix], ox[k][fix]
    py, px = np.clip(ty[:, None] + dy, 0, h - 1), np.clip(tx[:, None] + dx, 0, w - 1)

    def cost(ta, yy, xx, sub=slice(None)):
        return ((img[yy[:, None] + dy, xx[:, None] + dx] - ta[sub]) ** 2).sum((1, 2))
    for _ in range(em):
        ta = img[py, px]
        d = cost(ta, sy, sx)
        for it in range(iters):
            for st in (4, 1):
                for ay, ax in ((0, st), (0, -st), (st, 0), (-st, 0)):
                    ny, nx = np.clip(ty + ay, 0, h - 1), np.clip(tx + ax, 0, w - 1)
                    j = idx[ny, nx]
                    cy, cx = np.where(j >= 0, sy[j] - ay, sy), np.where(j >= 0, sx[j] - ax, sx)
                    cy, cx = np.clip(cy, 0, h - 1), np.clip(cx, 0, w - 1)
                    g = np.nonzero(near(ok[cy, cx] & ((cy != sy) | (cx != sx)), cy))[0]
                    c = cost(ta, cy[g], cx[g], g)
                    m = g[c < d[g]]; d[g] = np.minimum(c, d[g]); sy[m], sx[m] = cy[m], cx[m]
            rad = max(h, w) // 2
            while rad >= 1:
                cy, cx = np.clip(sy + rng.integers(-rad, rad + 1, n), 0, h - 1), np.clip(sx + rng.integers(-rad, rad + 1, n), 0, w - 1)
                g = np.nonzero(near(ok[cy, cx], cy))[0]
                c = cost(ta, cy[g], cx[g], g)
                m = g[c < d[g]]; d[g] = np.minimum(c, d[g]); sy[m], sx[m] = cy[m], cx[m]
                rad //= 3
        sg = np.percentile(d, 70) + 1e-3
        wt = np.repeat(np.exp(-d / (2 * sg))[:, None], len(dy), 1).ravel() + 1e-6
        flat = (py * w + px).ravel()
        col = img[sy[:, None] + dy, sx[:, None] + dx].reshape(-1, 3)
        sw = np.bincount(flat, wt, h * w)
        for c in range(3):
            v = np.bincount(flat, wt * col[:, c], h * w)
            ch = img[..., c]; ch[hole] = (v[hole.ravel()] / sw[hole.ravel()])
    F0, F1 = np.zeros((h, w), np.int64), np.zeros((h, w), np.int64)
    F0[ty, tx], F1[ty, tx] = sy - ty, sx - tx
    return F0, F1


def diffuse(img, hole, rounds=6):
    """Гладкая заливка дыры с краёв (пирамида + сглаживание): заготовка для inpaint и для ровных мест."""
    a = np.where(hole[..., None], 0, img).astype(np.float32); m = (~hole).astype(np.float32)
    st = []
    while min(m.shape) > 4 and len(st) < 11:
        st.append((a, m))
        h, w = m.shape[0] // 2 * 2, m.shape[1] // 2 * 2
        M = _shrink(m[:h, :w], 2); A = _shrink(a[:h, :w] * m[:h, :w, None], 2) / np.maximum(M, 1e-6)[..., None]
        a, m = A * (M > 0)[..., None], (M > 0).astype(np.float32)
        if m.all():
            break
    low = a
    for A, M in reversed(st):
        up = np.stack([np.asarray(Image.fromarray(low[..., c]).resize((A.shape[1], A.shape[0]), Image.Resampling.BILINEAR)) for c in range(3)], -1)
        low = A * M[..., None] + up * (1 - M[..., None])
        for _ in range(rounds):
            b = box(low, 1); low = A * M[..., None] + b * (1 - M[..., None])
    return low


def inpaint(im, hole, src=None, name=None, full=2, seed=7, margin=260, iters=3, init=None, dymax=None, top=16):
    """Убрать предмет: hole — что закрыть (bool), src — откуда брать (bool). Итог кэшируется в layers/<name>.png."""
    g = arr(im)
    hole = hole.astype(bool)
    key = hashlib.md5(hole.tobytes() + (b"" if src is None else src.tobytes()) + g[::7, ::7].tobytes() + str((full, seed, margin, iters, dymax, top)).encode() + (b"" if init is None else arr(init)[::9, ::9].tobytes())).hexdigest()[:10]
    if name:
        LAYERS.mkdir(exist_ok=True)
        f = LAYERS / f"{name}.png"
        if f.exists() and Image.open(f).info.get("key") == key:
            return Image.open(f).convert("RGB")
    ys, xs = np.nonzero(hole)
    use = np.ones_like(hole) if src is None else src
    y0, y1, x0, x1 = max(ys.min() - margin, 0), min(ys.max() + margin, H), max(xs.min() - margin, 0), min(xs.max() + margin, W)
    I, M, S = g[y0:y1, x0:x1].copy(), hole[y0:y1, x0:x1], use[y0:y1, x0:x1]
    rng = np.random.default_rng(seed)
    thick = 1
    while box(M.astype(np.float32), min(thick * 2, min(M.shape) // 2 - 1)).max() > 0.999 and thick < 128:
        thick *= 2
    s = max(full, min(top, 2 ** int(round(math.log2(max(thick / 4, full))))))
    low = diffuse(I, M) if init is None else arr(init)[y0:y1, x0:x1]
    cur, off = None, None
    while s >= full:
        h, w = I.shape[0] // s, I.shape[1] // s
        a = _shrink(I, s).astype(np.float32) if s > 1 else I.copy()
        m = (_shrink(M.astype(np.float32), s) > 0.02) if s > 1 else M
        u = (_shrink(S.astype(np.float32), s) > 0.98) if s > 1 else S
        if cur is None:
            a[m] = (_shrink(low, s) if s > 1 else low)[m]
        else:
            up = np.stack([np.asarray(Image.fromarray(cur[..., c]).resize((w, h), Image.Resampling.BICUBIC)) for c in range(3)], -1)
            a[m] = up[m]
            k = [np.kron(o, np.ones((2, 2), np.int64)) * 2 for o in off]
            off = [np.pad(o, ((0, max(h - o.shape[0], 0)), (0, max(w - o.shape[1], 0))), mode="edge")[:h, :w] for o in k]
        off = _level(a, m, u, off, rng, iters, em=4 if s > full else 2, dymax=None if dymax is None else max(dymax // s, 1))
        cur = a
        s //= 2
    if full > 1:                                                # детали — прямо из исходника по найденным сдвигам
        yy, xx = np.mgrid[0:I.shape[0], 0:I.shape[1]]
        h, w = cur.shape[:2]
        qy, qx = np.minimum(yy // full, h - 1), np.minimum(xx // full, w - 1)
        sy, sx = np.clip(yy + off[0][qy, qx] * full, 0, I.shape[0] - 1), np.clip(xx + off[1][qy, qx] * full, 0, I.shape[1] - 1)
        sharp = I[sy, sx]
        base = np.stack([np.asarray(Image.fromarray(cur[..., c]).resize((I.shape[1], I.shape[0]), Image.Resampling.BICUBIC)) for c in range(3)], -1)
        res = base + (sharp - box(sharp, 2)) * 0.9
    else:
        res = cur
    k = np.clip(box(M.astype(np.float32), 2) * 2.2 - 0.6, 0, 1)[..., None]
    k = np.where(M[..., None], np.maximum(k, 0.999), 0)
    out = g.copy(); out[y0:y1, x0:x1] = I * (1 - k) + res * k
    res = Image.fromarray(np.clip(out, 0, 255).round().astype(np.uint8))
    if name:
        from PIL.PngImagePlugin import PngInfo
        meta = PngInfo(); meta.add_text("key", key)
        res.save(f, pnginfo=meta)
        print(f"слой {f.name} дорисован")
    return res


def seam(im, hole, fill):
    """Вставить заполнение fill (float-массив) в дыру так, чтобы цвет на границе сошёлся: разница растекается внутрь."""
    g = arr(im) if not isinstance(im, np.ndarray) else im
    d = diffuse(g - fill, hole)
    return Image.fromarray(np.clip(np.where(hole[..., None], fill + d, g), 0, 255).round().astype(np.uint8))


def tri(x, a, b):
    """Отразить координату x внутрь отрезка [a, b] (зеркальная плитка)."""
    L = b - a
    u = np.mod(x - a, 2 * L)
    return a + np.where(u > L, 2 * L - u, u)


def cached(name, key, make):
    """Слой из layers/<name>.png, если он посчитан из тех же данных; иначе посчитать и сохранить."""
    from PIL.PngImagePlugin import PngInfo
    f = LAYERS / f"{name}.png"
    if f.exists():
        im = Image.open(f)
        if im.info.get("key") == str(key):
            im.load()
            return im
    LAYERS.mkdir(exist_ok=True)
    im = make()
    meta = PngInfo(); meta.add_text("key", str(key))
    im.save(f, pnginfo=meta)
    print(f"слой {f.name} посчитан")
    return im


def tps(src, dst):
    """Тонкая пластина: функция (x, y) → (x', y'), переводящая точки src в dst."""
    P, Q = np.array(src, float), np.array(dst, float)
    d = np.sqrt(((P[:, None] - P[None]) ** 2).sum(-1))
    U = np.where(d > 0, d * d * np.log(d + 1e-9), 0)
    n = len(P); B = np.hstack([np.ones((n, 1)), P])
    A = np.block([[U, B], [B.T, np.zeros((3, 3))]])
    w = np.linalg.solve(A, np.vstack([Q, np.zeros((3, 2))]))

    def f(x, y):
        out = [w[n, c] + w[n + 1, c] * x + w[n + 2, c] * y for c in (0, 1)]
        for i in range(n):
            r2 = (x - P[i, 0]) ** 2 + (y - P[i, 1]) ** 2
            u = 0.5 * r2 * np.log(r2 + 1e-9)
            for c in (0, 1):
                out[c] = out[c] + w[i, c] * u
        return out
    return f


def grow(mask, r):
    """Расширить маску на r пикселей (круглой кистью)."""
    return box(mask.astype(np.float32), r) > 1e-4
