"""Кирпичи кыргызского выпуска 1: сетка-деформация, рот и глаза из парных картинок, огонь, угли, пар, пыль, лучи, резкость.

Кадр собирается так: исходник (вдвое крупнее кадра) → в него вклеиваются рот и закрытые глаза из картинки-пары →
сетка 24 px гнёт его по «костям» (голова, плечи, хлеб) и камере → поверх кладутся свет и пар.
Рты и веки кодом не рисуются: всё берётся из пары n..b. Для полуоткрытого рта обе картинки пары гнутся к
промежуточному положению губ, поэтому двойных губ нет.
"""
import math

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS, G = 1080, 1920, 24, 24
GX, GY = np.meshgrid(np.arange(0, W + G, G, dtype=np.float32), np.arange(0, H + G, G, dtype=np.float32))
FY, FX = np.mgrid[0:H, 0:W].astype(np.float32)


# ---------- плавность и случайность ----------
def ease(x):
    x = min(max(float(x), 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def ramp(t, a, b):
    """0 до a, 1 после b, между ними плавно."""
    return ease((t - a) / max(b - a, 1e-6))


def bump(t, at, up=0.16, down=0.34):
    """Одно движение туда и обратно с пиком в at."""
    return ramp(t, at - up, at) * (1 - ramp(t, at, at + down))


def sway(t, seed=0, period=3.0):
    """Медленное живое покачивание −1…1: сумма трёх волн с несоизмеримыми периодами."""
    r = np.random.default_rng(seed)
    p = r.uniform(0, 6.28, 3)
    return float(sum(a * math.sin(6.2832 * t / (period * k) + q) for a, k, q in zip((0.55, 0.3, 0.15), (1, 0.618, 0.37), p)))


def breath(t, period=3.4, phase=0.0):
    """Дыхание 0…1: вдох короче выдоха."""
    x = (t / period + phase) % 1.0
    return ease(x / 0.42) if x < 0.42 else 1 - ease((x - 0.42) / 0.58)


def _tile(seed, n=512, slope=-1.6, lo=2.0, hi=90.0):
    """Бесшовный облачный шум 0…1."""
    r = np.random.default_rng(seed)
    f = np.hypot(*np.meshgrid(np.fft.rfftfreq(n) * n, np.fft.fftfreq(n) * n))
    s = np.fft.rfft2(r.standard_normal((n, n))) * np.where((f >= lo) & (f <= hi), np.maximum(f, 1) ** slope, 0)
    y = np.fft.irfft2(s, (n, n))
    y = (y - y.mean()) / y.std()
    return np.clip(0.5 + y / 4.4, 0, 1).astype(np.float32)


_TILES = {}


def noise(x, y, seed=1, **kw):
    """Шум 0…1 в точках (x, y) — координаты в отсчётах плитки 512, дробные, по кругу."""
    key = (seed, tuple(sorted(kw.items())))
    if key not in _TILES:
        _TILES[key] = _tile(seed, **kw)
    T = _TILES[key]
    x, y = np.asarray(x, np.float32), np.asarray(y, np.float32)
    xf, yf = np.floor(x), np.floor(y)
    fx, fy = x - xf, y - yf
    x0, y0 = xf.astype(np.int32) & 511, yf.astype(np.int32) & 511
    x1, y1 = (x0 + 1) & 511, (y0 + 1) & 511
    return (T[y0, x0] * (1 - fx) + T[y0, x1] * fx) * (1 - fy) + (T[y1, x0] * (1 - fx) + T[y1, x1] * fx) * fy


def flicker(t, seed=0):
    """Дрожание огня около 1."""
    return 1 + 0.10 * sway(t, seed, 0.9) + 0.06 * sway(t, seed + 1, 0.31) + 0.035 * sway(t, seed + 2, 0.13)


# ---------- картинки и маски ----------
def file(p):
    """Картинка: сам PNG, а если его нет (в репозитории лежит WebP) — WebP рядом."""
    p = Path(p)
    return p if p.exists() else p.with_suffix(".webp")


def load(p):
    im = Image.open(file(p)).convert("RGB")
    if im.size != (W, H):
        raise SystemExit(f"{p}: размер {im.size}, нужен {W}×{H}")
    return im


def zone(ellipses=(), polys=(), boxes=(), grow=0, blur=16):
    """Мягкая маска 0…1 на весь кадр (float32): фигуры, расширенные на grow и размытые на blur px."""
    k = 4
    im = Image.new("L", (W // k, H // k), 0)
    d = ImageDraw.Draw(im)
    for cx, cy, rx, ry in ellipses:
        d.ellipse([(cx - rx) / k, (cy - ry) / k, (cx + rx) / k, (cy + ry) / k], fill=255)
    for p in polys:
        d.polygon([(x / k, y / k) for x, y in p], fill=255)
    for b in boxes:
        d.rectangle([v / k for v in b], fill=255)
    for _ in range(round(grow / k)):
        im = im.filter(ImageFilter.MaxFilter(3))
    return np.clip(np.asarray(im.filter(ImageFilter.GaussianBlur(blur / k)).resize((W, H), Image.BICUBIC), np.float32) / 255, 0, 1)


def coarse(mask):
    """Маска кадра → значения в узлах сетки."""
    m = np.pad(mask, ((0, G), (0, G)), mode="edge")
    return m[::G, ::G][:GX.shape[0], :GX.shape[1]].copy()


def blurred(a, sigma):
    return (a if isinstance(a, Image.Image) else Image.fromarray(a)).filter(ImageFilter.GaussianBlur(sigma))


def u8(a):
    return np.clip(a + 0.5, 0, 255).astype(np.uint8)


def up(a, size=(W, H)):
    """Маленькое поле float → размер кадра (бикубически)."""
    return np.asarray(Image.fromarray(np.asarray(a, np.float32)).resize(size, Image.BICUBIC))


# ---------- лицо: рот и глаза из пары картинок ----------
def _tps(pts, vals, X, Y):
    """Гладкое поле (тонкая пластина): в точках pts — значения vals."""
    p = np.asarray(pts, float) / 100
    n = len(p)
    u = lambda a, b: (lambda r2: r2 * np.log(r2 + 1e-12) * 0.5)(((a[:, None] - b[None]) ** 2).sum(2))      # noqa: E731
    Q = np.hstack([np.ones((n, 1)), p])
    A = np.zeros((n + 3, n + 3))
    A[:n, :n], A[:n, n:], A[n:, :n] = u(p, p) + np.eye(n) * 1e-4, Q, Q.T
    c = np.linalg.solve(A, np.vstack([np.asarray(vals, float), np.zeros((3, 2))]))
    g = np.stack([X.ravel(), Y.ravel()], 1) / 100
    return (u(g, p) @ c[:n] + np.hstack([np.ones((len(g), 1)), g]) @ c[n:]).reshape(*X.shape, 2)


def _pick(img, mx, my):
    h, w = img.shape[:2]
    mx, my = np.clip(mx, 0, w - 1.001), np.clip(my, 0, h - 1.001)
    x0, y0 = mx.astype(int), my.astype(int)
    fx, fy = (mx - x0)[..., None], (my - y0)[..., None]
    a = img.astype(np.float32)
    return (a[y0, x0] * (1 - fx) + a[y0, x0 + 1] * fx) * (1 - fy) + (a[y0 + 1, x0] * (1 - fx) + a[y0 + 1, x0 + 1] * fx) * fy


class Patch:
    """Кусок парной картинки, который вклеивается в исходник по мягкой маске."""

    def __init__(self, box, rgb, mask, scale=2):
        x0, y0, x1, y1 = box
        size = ((x1 - x0) * scale, (y1 - y0) * scale)
        self.xy = (x0 * scale, y0 * scale)
        self.rgb = Image.fromarray(u8(rgb)).resize(size, Image.LANCZOS)
        self.mask = Image.fromarray(u8(mask * 255)).resize(size, Image.BICUBIC)

    def on(self, im, k=1.0):
        if k > 0:
            im.paste(self.rgb, self.xy, self.mask if k >= 1 else self.mask.point(lambda v: round(v * k)))


def _box(ellipses, polys, blur):
    xs = [v for e in ellipses for v in (e[0] - e[2], e[0] + e[2])] + [p[0] for q in polys for p in q]
    ys = [v for e in ellipses for v in (e[1] - e[3], e[1] + e[3])] + [p[1] for q in polys for p in q]
    pad = round(blur * 3)
    return max(round(min(xs)) - pad, 0), max(round(min(ys)) - pad, 0), min(round(max(xs)) + pad, W), min(round(max(ys)) + pad, H)


def _tone(a, b, m):
    """Выравнивает общий тон куска b под a (пара перерисована с чуть другим тоном): по ободку маски."""
    ring = (m > 0.03) & (m < 0.5)
    return b.astype(np.float32) + np.clip((a[ring].astype(np.float32) - b[ring].astype(np.float32)).mean(0), -6, 6) if ring.any() else b.astype(np.float32)


def eyes(a, b, ellipses=(), polys=(), blur=7):
    """Другой взгляд из картинки b — только внутри фигур."""
    box = _box(ellipses, polys, blur)
    A, B = (np.asarray(i)[box[1]:box[3], box[0]:box[2]] for i in (a, b))
    m = zone(ellipses, polys, blur=blur)[box[1]:box[3], box[0]:box[2]]
    return Patch(box, _tone(A, B, m), m)


class Lids:
    """Моргание: закрытые глаза из b. Полузакрытый кадр — те же нарисованные веки с ресницами, опущенные до половины,
    ниже ресниц остаётся открытый глаз из a (без полупрозрачного «двойного» глаза)."""
    HALF = (0.35, 0.6)

    def __init__(self, a, b, ellipses, blur=6):
        box = x0, y0, x1, y1 = _box(ellipses, (), blur)
        A, B = (np.asarray(i)[y0:y1, x0:x1] for i in (a, b))
        m = zone(ellipses, blur=blur)[y0:y1, x0:x1]
        Bt = _tone(A, B, m)
        self.full = Patch(box, Bt, m)
        Y, X = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        lum = np.asarray(Image.fromarray(B).convert("L").filter(ImageFilter.GaussianBlur(1.5)), np.float32)
        self.half = []
        for k in self.HALF:
            rgb, mk = A.astype(np.float32).copy(), np.zeros_like(m)
            for ex, ey, rx, ry in ellipses:
                near = zone([(ex, ey, rx, ry)], blur=blur)[y0:y1, x0:x1]
                c0, c1 = max(round(ex - rx * 0.8) - x0, 0), min(round(ex + rx * 0.8) - x0, x1 - x0)
                r0, r1 = max(round(ey - ry * 0.75) - y0, 0), min(round(ey + ry * 0.95) - y0, y1 - y0)
                col = lum[r0:r1, c0:c1]
                xs, ys, dark = np.arange(c0, c1) + x0, col.argmin(0) + r0 + y0, np.median(col, 0) - col.min(0)
                lash = np.polyval(np.polyfit(xs - ex, ys, 2, w=np.maximum(dark, 0.1)), X - ex)          # линия ресниц закрытого глаза
                s = (1 - k) * ry * 0.85                          # на сколько веко ещё не дошло вниз
                moved = _pick(Bt, X - x0, Y - y0 + s)
                w = near * np.clip((lash - s + ry * 0.16 - Y) / 2.5 + 0.5, 0, 1)
                rgb = np.where((w > mk)[..., None], moved, rgb)
                mk = np.maximum(mk, w)
            self.half.append(Patch(box, rgb, mk))

    def on(self, im, k):
        if k >= 0.9:
            self.full.on(im)
        elif k > 0:
            self.half[0 if k < 0.5 else 1].on(im)


class Mouth:
    """Рот из пары: шаги от закрытого (a) до открытого (b). lips — пары точек (на a, на b): углы, губы, подбородок.
    mix — на какой доле пути картинка a сменяется картинкой b: рту — сразу, закрывающимся глазам — в самом конце."""

    def __init__(self, a, b, lips, ellipses=(), polys=(), blur=9, steps=8, mix=(0.02, 0.32)):
        self.N = steps
        box = x0, y0, x1, y1 = _box(ellipses, polys, blur)
        A, B = (np.asarray(i) for i in (a, b))
        m = zone(ellipses, polys, blur=blur)[y0:y1, x0:x1]
        Bt = B.astype(np.float32)
        Bt[y0:y1, x0:x1] = _tone(A[y0:y1, x0:x1], B[y0:y1, x0:x1], m)
        Y, X = np.mgrid[y0:y1, x0:x1].astype(float)
        hold = [(x0, y0), (x1, y0), (x0, y1), (x1, y1), ((x0 + x1) / 2, y0), (x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2), ((x0 + x1) / 2, y1)]
        pa, pb = np.array([p[0] for p in lips], float), np.array([p[1] for p in lips], float)
        self.steps = []
        for k in range(1, self.N + 1):
            u = k / self.N
            mid = pa + (pb - pa) * u
            pts = list(map(tuple, mid)) + hold
            da = _tps(pts, np.vstack([pa - mid, np.zeros((len(hold), 2))]), X, Y)
            db = _tps(pts, np.vstack([pb - mid, np.zeros((len(hold), 2))]), X, Y)
            fa, fb = _pick(A, X + da[..., 0], Y + da[..., 1]), _pick(Bt, X + db[..., 0], Y + db[..., 1])
            w = ease((u - mix[0]) / (mix[1] - mix[0]))                            # рот быстро становится «настоящим открытым», только ниже
            self.steps.append(Patch(box, fa + (fb - fa) * w, m))

    def on(self, im, u):
        k = round(min(max(u, 0.0), 1.0) * self.N)
        if k:
            self.steps[k - 1].on(im)


def blink_at(t, times):
    """Насколько закрыты глаза: полузакрытый кадр, 2 кадра закрыто, полуоткрытый. times — начала морганий, с."""
    for a in times:
        f = round((t - a) * FPS)
        if 0 <= f < 4:
            return (0.55, 1.0, 1.0, 0.4)[f]
    return 0.0


# ---------- кости и камера ----------
class Rig:
    """Кости: имя → (маска, точка поворота). Движение кости: dx, dy (px), rot (градусы), grow (доля)."""

    def __init__(self, **bones):
        self.b = {k: (coarse(m), p) for k, (m, p) in bones.items()}

    def field(self, X, Y, **move):
        """Сдвиг в точках (X, Y) исходника."""
        dx, dy = np.zeros_like(X), np.zeros_like(Y)
        gx, gy = np.clip(X / G, 0, GX.shape[1] - 1.001), np.clip(Y / G, 0, GX.shape[0] - 1.001)
        x0, y0 = gx.astype(int), gy.astype(int)
        fx, fy = gx - x0, gy - y0
        for name, mv in move.items():
            m, (px, py) = self.b[name]
            w = (m[y0, x0] * (1 - fx) + m[y0, x0 + 1] * fx) * (1 - fy) + (m[y0 + 1, x0] * (1 - fx) + m[y0 + 1, x0 + 1] * fx) * fy
            a, s = math.radians(mv.get("rot", 0.0)), 1 + mv.get("grow", 0.0)
            c, d = math.cos(a) * s, math.sin(a) * s
            rx, ry = X - px, Y - py
            dx += w * (c * rx - d * ry - rx + mv.get("dx", 0.0))
            dy += w * (d * rx + c * ry - ry + mv.get("dy", 0.0))
        return dx, dy


class Cam:
    """Камера: центр (cx, cy), увеличение z, наклон roll°. Край картинки в кадр не попадает."""

    def __init__(self, cx=540.0, cy=960.0, z=1.0, roll=0.0):
        r = math.radians(roll)
        ca, sa = abs(math.cos(r)), abs(math.sin(r))
        self.z, self.r = max(z, ca + sa * H / W), r
        mx, my = (W / 2 * ca + H / 2 * sa) / self.z, (H / 2 * ca + W / 2 * sa) / self.z
        self.cx = min(max(cx, min(mx, W / 2)), max(W - mx, W / 2))
        self.cy = min(max(cy, min(my, H / 2)), max(H - my, H / 2))

    def inv(self, X, Y):
        """Экран → картинка."""
        x, y = (X - W / 2) / self.z, (Y - H / 2) / self.z
        c, s = math.cos(-self.r), math.sin(-self.r)
        return self.cx + c * x - s * y, self.cy + s * x + c * y

    def to(self, x, y):
        """Картинка → экран."""
        x, y = (np.asarray(x, float) - self.cx) * self.z, (np.asarray(y, float) - self.cy) * self.z
        c, s = math.cos(self.r), math.sin(self.r)
        return W / 2 + c * x - s * y, H / 2 + s * x + c * y


def shoot(im, cam, field=None):
    """Исходник (любого масштаба, RGB/RGBa/L) → кадр 1080×1920 через сетку. field(X, Y) → сдвиги (dx, dy) в пикселях картинки."""
    k = im.width / W
    X, Y = cam.inv(GX, GY)
    if field is not None:
        dx, dy = field(X, Y)
        X, Y = X - dx, Y - dy
    X, Y = np.clip(X, 0.5, W - 0.5) * k, np.clip(Y, 0.5, H - 0.5) * k
    X, Y = X.tolist(), Y.tolist()
    mesh = []
    for j in range(H // G):
        a, b, c, d = X[j], Y[j], X[j + 1], Y[j + 1]
        y0 = j * G
        for i in range(W // G):
            mesh.append(((i * G, y0, i * G + G, y0 + G), (a[i], b[i], c[i], d[i], c[i + 1], d[i + 1], a[i + 1], b[i + 1])))
    return im.transform((W, H), Image.MESH, mesh, Image.BILINEAR if k > 1.5 else Image.BICUBIC)


# ---------- свет, пар, частицы (на готовом кадре, float32) ----------
def warm(frame, mask, k, color=(1.0, 0.62, 0.26)):
    """Тёплый отсвет: прибавка света по мягкой маске."""
    return frame + (mask * (k * 255))[..., None] * np.asarray(color, np.float32)


def halo(x, y, rx, ry):
    """Мягкое пятно света 0…1 (гауссово)."""
    return np.exp(-(((FX - x) / rx) ** 2 + ((FY - y) / ry) ** 2)).astype(np.float32)


def steam(frame, t, src, height=420, lean=0.0, power=0.5, seed=3, speed=1.0, color=(255, 244, 230), scale=1.0):
    """Пар от горячего хлеба: тонкие завитки. src = (x, y, ширина) — линия, откуда он идёт (экранные точки)."""
    x0, y0, w = src
    s = 6
    top = max(y0 - height * 1.15, 0)
    Y, X = np.mgrid[top:y0 + 40:s, 0:W:s].astype(np.float32)
    if Y.size == 0:
        return frame
    up_ = np.clip((y0 - Y) / height, -0.2, 1.2)                     # 0 у хлеба, 1 на самом верху
    vt = t * speed
    drift = (np.sin(up_ * 5.2 - vt * 1.7 + seed) * 26 + np.sin(up_ * 9.0 - vt * 2.6 + 2 * seed) * 12) * np.clip(up_, 0, 1) * scale
    xx = (X - x0 - lean * np.clip(up_, 0, 1) ** 1.3 * height - drift) / scale
    half = w * (0.42 + 0.30 * np.clip(up_, 0, 1))
    q = (noise(xx * 0.10 + 90, Y * 0.05 / scale + vt * 11, seed + 20) - 0.5) * 34
    a = noise(xx * 0.50 + q, Y * 0.17 / scale + vt * 32, seed)
    b = noise(xx * 0.27 - q * 0.7 + 200, Y * 0.11 / scale + vt * 22, seed + 7)
    wisps = np.clip(1 - np.abs(a - 0.5) * 7.5, 0, 1) ** 1.5 * np.clip((b - 0.40) * 3.2, 0, 1) + 0.35 * np.clip((a * b - 0.22) * 3.5, 0, 1)
    env = np.exp(-(xx * scale / half) ** 2 * 1.6) * np.clip((up_ + 0.06) / 0.20, 0, 1) * np.clip(1 - up_, 0, 1) ** 1.25
    al = np.clip(wisps * env * power, 0, 0.8)
    h0 = int(top)
    h1 = min(h0 + al.shape[0] * s, H)
    al = np.asarray(Image.fromarray(al).resize((W, al.shape[0] * s), Image.BICUBIC))[:h1 - h0, :, None]
    part = frame[h0:h1]
    frame[h0:h1] = part + (np.asarray(color, np.float32) - part) * np.clip(al, 0, 1)
    return frame


def veil(frame, t, k, seed=40, color=(255, 236, 214)):
    """Облако пара на весь кадр (k 0…1) — переход между печью и хлебом."""
    if k <= 0:
        return frame
    s = 12
    Y, X = np.mgrid[0:H:s, 0:W:s].astype(np.float32)
    q = (noise(X * 0.03, Y * 0.03 + t * 20, seed + 1) - 0.5) * 60
    a = noise(X * 0.10 + q, Y * 0.085 + t * 130, seed)
    al = np.clip(k * 1.75 - 0.75 * (1 - k) - 1.15 * (1 - a) * (1 - 0.55 * k), 0, 0.97)
    al = np.clip(up(al), 0, 0.97)[..., None]
    return frame + (np.asarray(color, np.float32) - frame) * al


def fire(size, t, seed=5, speed=1.0):
    """Языки пламени в окне size=(w, h): → (цвет float32 h×w×3, сила 0…1). Низ яркий, верх рвётся."""
    w, h = size
    Y, X = np.mgrid[0:h:2, 0:w:2].astype(np.float32)
    v = Y / h
    q = (noise(X * 0.5 + 11, Y * 0.35 + t * 70 * speed, seed + 1) - 0.5) * 46
    n = 0.62 * noise(X * 1.15 + q, Y * 0.62 + t * 150 * speed, seed) + 0.38 * noise(X * 2.3 - q, Y * 1.2 + t * 230 * speed, seed + 2)
    k = np.clip((n - 0.62 + 0.62 * v ** 1.4) * 2.6, 0, 1) * np.clip(np.sin(np.pi * np.clip((X / w - 0.02) / 0.96, 0, 1)) * 2.2, 0, 1)
    col = np.stack([np.clip(k * 2.2, 0, 1), np.clip(k * 1.45 - 0.28, 0, 1) * 0.82, np.clip(k * 1.6 - 1.0, 0, 1) * 0.42], -1) * 255
    col = np.stack([up(col[..., c], (w, h)) for c in range(3)], -1)
    return np.clip(col, 0, 255), np.clip(up(k, (w, h)), 0, 1)


class Specks:
    """Пылинки в луче (kind="dust") или искры над огнём (kind="spark"). Кадр — чистая функция времени."""

    def __init__(self, n, area, kind="dust", seed=1, size=1.0):
        r = np.random.default_rng(seed)
        self.kind, self.area = kind, area
        x0, y0, x1, y1 = area
        self.x, self.y = r.uniform(x0, x1, n), r.uniform(y0, y1, n)
        self.ph = r.uniform(0, 6.28, (n, 3))
        self.r = (r.uniform(1.0, 2.6, n) if kind == "dust" else r.uniform(1.1, 2.4, n)) * size
        if kind == "dust" and n > 8:
            self.r[: n // 8] *= 3.2                                        # несколько крупных, не в фокусе
        self.v = r.uniform(7, 20, n) if kind == "dust" else r.uniform(260, 560, n)
        self.life, self.born = r.uniform(0.5, 1.15, n), r.uniform(0, 1, n)

    def draw(self, frame, t, power=1.0, color=(255, 226, 170), to=None):
        x0, y0, x1, y1 = self.area
        for i in range(len(self.x)):
            if self.kind == "dust":
                x = self.x[i] + 26 * math.sin(t * 0.55 + self.ph[i, 0]) + 9 * math.sin(t * 1.3 + self.ph[i, 1])
                y = y0 + (self.y[i] - y0 - self.v[i] * t + 12 * math.sin(t * 0.8 + self.ph[i, 2])) % (y1 - y0)
                a = (0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 1.9 + self.ph[i, 1])) ** 2) * min((y - y0) / 120, (y1 - y) / 120, 1.0)
                r, soft, tail = self.r[i], self.r[i] * 0.9, 0.0
                a *= 0.30 if r > 4 else 0.75
            else:
                age = t / self.life[i] + self.born[i]
                u, turn = age % 1.0, int(age)
                x = (self.x[i] - x0 + turn * 197.0) % (x1 - x0) + x0
                x += 46 * u * math.sin(3.1 * u + self.ph[i, 0] + turn) + 10 * math.sin(9 * u + self.ph[i, 1])
                y = y1 - self.v[i] * self.life[i] * u * (1.15 - 0.3 * u) - (self.y[i] - y0) * 0.25
                a = math.sin(math.pi * min(u * 1.1, 1.0)) * (0.65 + 0.35 * math.sin(40 * u + self.ph[i, 2]))
                r, soft, tail = self.r[i] * (1 - 0.45 * u), 1.6, 0.016
            if a <= 0.02:
                continue
            if to is not None:
                x, y = to(x, y)
                x, y = float(x), float(y)
            pad = int(r + soft * 3 + 2 + self.v[i] * tail)
            xa, xb, ya, yb = max(int(x) - pad, 0), min(int(x) + pad + 1, W), max(int(y) - pad, 0), min(int(y) + pad + 1, H)
            if xa >= xb or ya >= yb:
                continue
            X, Y = np.arange(xa, xb, dtype=np.float32) - x, (np.arange(ya, yb, dtype=np.float32) - y)[:, None]
            if tail:
                Y = np.where(Y > 0, np.maximum(Y - self.v[i] * tail, 0), Y)
            g = np.exp(-np.maximum(np.hypot(X, Y) - r * 0.6, 0) ** 2 / (2 * soft * soft)) * (a * power)
            frame[ya:yb, xa:xb] += g[..., None] * np.asarray(color, np.float32) * (1.0 if self.kind == "spark" else 0.72)
        return frame


class Rays:
    """Косые лучи из окна: origin — откуда, angle — куда (градусы, 90 — вниз, 180 — влево), медленно дышат."""

    def __init__(self, origin, angle=142, spread=34, length=1500, seed=2):
        s = 8
        Y, X = np.mgrid[0:H:s, 0:W:s].astype(np.float32)
        self.a = (np.degrees(np.arctan2(Y - origin[1], X - origin[0])) - angle) / spread
        d = np.hypot(X - origin[0], Y - origin[1])
        self.env = np.exp(-self.a ** 2 * 2.2) * np.clip(d / 180, 0, 1) * np.clip(1 - d / length, 0, 1)
        self.seed = seed

    def draw(self, frame, t, power=0.12, color=(255, 208, 138)):
        n = noise(self.a * 60 + t * 2.2, np.full_like(self.a, 30 + t * 3.0), self.seed, slope=-1.1)
        k = up(self.env * np.clip((n - 0.28) * 1.9, 0, 1) * power)[..., None]
        return frame + (255 - frame) * k * (np.asarray(color, np.float32) / 255)


def focus(frame, mask, sigma):
    """Размывает кадр по маске (1 — не в фокусе): перевод резкости."""
    if sigma < 0.35:
        return frame
    b = np.asarray(blurred(u8(frame), sigma), np.float32)
    return frame + (b - frame) * (mask if np.ndim(mask) == 0 else mask[..., None])
