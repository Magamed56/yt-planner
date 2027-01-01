"""Движок выпуска «Домино»: камера по «миру» больше кадра, вырезанные костяшки, честное падение, пыль, мягкий изгиб.

Мир — координаты картинок выпуска (1 единица = 1 пиксель кадра 1080×1920), но полотно бывает шире кадра.
Камера — (cx, cy, z): что в центре экрана и во сколько раз крупнее. Экран — всегда «1080×1920», SC — масштаб рендера
(0.5 для примерки). Всё детерминировано: одинаковый вызов — одинаковый кадр.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS = 1080, 1920, 24
SC = 1.0                                   # масштаб рендера: draw.py ставит 0.5 для примерки


def size():
    return round(W * SC), round(H * SC)


def clamp01(x):
    return min(max(x, 0.0), 1.0)


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def smoother(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def out(x, p=3):
    return 1 - (1 - np.clip(x, 0.0, 1.0)) ** p


def span(t, a, b):
    """Доля пути от a до b."""
    return clamp01((t - a) / max(b - a, 1e-6))


# ---------- полотно фона ----------
class Plate:
    """Картинка мира; (ox, oy) — мировые координаты её левого верхнего угла, u — пикселей картинки на единицу мира."""

    def __init__(self, arr, ox=0.0, oy=0.0, u=1.0):
        self.im = arr if isinstance(arr, Image.Image) else Image.fromarray(arr)
        self.ox, self.oy, self.u = ox, oy, u

    def view(self, cam):
        cx, cy, z = cam
        w, h = W / z * self.u, H / z * self.u
        x0, y0 = (cx - self.ox) * self.u - w / 2, (cy - self.oy) * self.u - h / 2
        x0 = min(max(x0, 0), self.im.width - w)
        y0 = min(max(y0, 0), self.im.height - h)
        if x0 < -1 or y0 < -1:
            raise ValueError(f"камера {cam} шире полотна {self.im.size}")
        box = (max(x0, 0), max(y0, 0), min(x0 + w, self.im.width), min(y0 + h, self.im.height))
        return np.array(self.im.resize(size(), Image.LANCZOS, box=box))


def to_screen(cam, x, y):
    cx, cy, z = cam
    return ((x - cx) * z + W / 2) * SC, ((y - cy) * z + H / 2) * SC


# ---------- слои ----------
class Sprite:
    """Вырезанный предмет RGBA с уменьшенными копиями: в любом масштабе рисуется без ряби."""

    def __init__(self, rgba):
        im = rgba if isinstance(rgba, Image.Image) else Image.fromarray(rgba, "RGBA")
        self.mips = [im]
        while min(self.mips[-1].size) > 8:
            m = self.mips[-1]
            self.mips.append(m.resize((max(1, m.width // 2), max(1, m.height // 2)), Image.BOX))
        self.w, self.h = im.size


def put(frame, sp, m, cam, alpha=1.0, gain=None, add=False):
    """Кладёт спрайт в кадр на месте. m = (a, b, c, d, e, f): мир x = a·u + b·v + c, y = d·u + e·v + f (u, v — пиксели спрайта)."""
    if alpha <= 0.003:
        return frame
    cx, cy, z = cam
    k = z * SC
    a, b, c, d, e, f = m
    a, b, d, e = a * k, b * k, d * k, e * k
    c, f = (c - cx) * k + W * SC / 2, (f - cy) * k + H * SC / 2
    sc = math.sqrt(abs(a * e - b * d))
    lvl = 0 if sc <= 0 else int(min(max(math.floor(math.log2(1 / sc) + 0.35), 0), len(sp.mips) - 1)) if sc < 1 else 0
    im = sp.mips[lvl]
    kx, ky = sp.w / im.width, sp.h / im.height
    a, d, b, e = a * kx, d * kx, b * ky, e * ky
    xs = [c, c + a * im.width, c + b * im.height, c + a * im.width + b * im.height]
    ys = [f, f + d * im.width, f + e * im.height, f + d * im.width + e * im.height]
    x0, y0 = max(int(math.floor(min(xs))), 0), max(int(math.floor(min(ys))), 0)
    x1, y1 = min(int(math.ceil(max(xs))) + 1, frame.shape[1]), min(int(math.ceil(max(ys))) + 1, frame.shape[0])
    det = a * e - b * d
    if x0 >= x1 or y0 >= y1 or abs(det) < 1e-9:
        return frame
    ia, ib, id_, ie = e / det, -b / det, -d / det, a / det
    c0, f0 = c - x0, f - y0
    lay = im.transform((x1 - x0, y1 - y0), Image.AFFINE, (ia, ib, -(ia * c0 + ib * f0), id_, ie, -(id_ * c0 + ie * f0)), Image.BICUBIC)
    arr = np.asarray(lay, dtype=np.float32)
    al = arr[..., 3:4] * (alpha / 255.0)
    rgb = arr[..., :3]
    if gain is not None:
        rgb = np.minimum(rgb * np.asarray(gain, dtype=np.float32), 255)
    part = frame[y0:y1, x0:x1].astype(np.float32)
    part = part + rgb * al if add else part + (rgb - part) * al
    frame[y0:y1, x0:x1] = np.clip(part + 0.5, 0, 255).astype(np.uint8)
    return frame


def at(x, y, w, h, sp):
    """Матрица: спрайт прямоугольником (x, y, w, h) в мире, без поворота."""
    return (w / sp.w, 0, x, 0, h / sp.h, y)


def centered(x, y, s, sp, rot=0.0):
    """Матрица: спрайт центром в (x, y), высотой s единиц мира, поворот rot радиан."""
    k = s / sp.h
    co, si = math.cos(rot) * k, math.sin(rot) * k
    return (co, -si, x - co * sp.w / 2 + si * sp.h / 2, si, co, y - si * sp.w / 2 - co * sp.h / 2)


def blob(px=256, power=2.0):
    """Мягкое круглое пятно — тени, вспышки."""
    g = (np.arange(px) + 0.5) / px * 2 - 1
    r = np.sqrt(g[None, :] ** 2 + g[:, None] ** 2)
    a = np.clip(1 - r, 0, 1) ** power
    return a


def tint(alpha, color):
    arr = np.empty((*alpha.shape, 4), np.uint8)
    arr[..., :3] = color
    arr[..., 3] = np.clip(alpha * 255, 0, 255).astype(np.uint8)
    return Sprite(arr)


SHADOW = tint(blob(power=1.6), (8, 8, 14))
WARM = tint(blob(power=2.2), (255, 190, 80))
WHITE_HOT = tint(blob(power=3.0), (255, 240, 205))


def rounded(w, h, r, ss=4, pad=2):
    """Альфа скруглённого прямоугольника w×h с полями pad."""
    im = Image.new("L", ((w + 2 * pad) * ss, (h + 2 * pad) * ss), 0)
    ImageDraw.Draw(im).rounded_rectangle([pad * ss, pad * ss, (pad + w) * ss - 1, (pad + h) * ss - 1], r * ss, fill=255)
    return np.asarray(im.resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS))


# ---------- костяшка: падает вокруг нижнего правого ребра ----------
def quad(xr, yb, w, h, th):
    """Углы костяшки, наклонённой вправо на th радиан вокруг нижнего правого ребра (xr, yb); порядок: низ-право, низ-лево, верх-лево, верх-право."""
    co, si = math.cos(th), math.sin(th)
    return np.array([(xr + u * co + v * si, yb - (v * co - u * si)) for u, v in ((0, 0), (-w, 0), (-w, h), (0, h))])


def _gap(p, q):
    """Зазор двух выпуклых четырёхугольников по разделяющей оси (> 0 — не касаются, < 0 — насколько влезли)."""
    best = -1e9
    for a in (p, q):
        for i in range(4):
            e = a[(i + 1) % 4] - a[i]
            n = np.array([e[1], -e[0]]) / (math.hypot(*e) + 1e-12)
            pa, qa = p @ n, q @ n
            best = max(best, qa.min() - pa.max(), pa.min() - qa.max())
    return best


class Row:
    """Ряд костяшек: bricks — [(xl, xr, yb, h), …] слева направо. Угол каждой ограничен соседкой справа: проникновения нет."""

    GRID = np.radians(np.arange(0, 90.01, 1.0))

    def __init__(self, bricks):
        self.b = [(float(xr), float(yb), float(xr - xl), float(h)) for xl, xr, yb, h in bricks]
        self.n = len(self.b)
        self.lim = [self._limits(i) for i in range(self.n - 1)]

    def _limits(self, i):
        a, b = self.b[i], self.b[i + 1]
        res = []
        for tb in self.GRID:
            q = quad(*b, tb)
            lo, hi = 0.0, math.pi / 2
            if _gap(quad(*a, hi), q) >= 0:
                res.append(hi)
                continue
            # первый угол, где касание: шагаем, потом уточняем
            th = 0.0
            while th < hi and _gap(quad(*a, th), q) >= 0:
                lo, th = th, th + math.radians(3)
            hi = min(th, hi)
            for _ in range(14):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if _gap(quad(*a, mid), q) >= 0 else (lo, mid)
            res.append(lo)
        return np.array(res)

    def limit(self, i, t_next):
        return np.interp(t_next, self.GRID, self.lim[i])

    def angles(self, t, hits, end, kappa=2.0, kappa_last=2.9, bounce=1.0):
        """Углы на моменты t. hits[i] — когда костяшка i получает удар (hits[0] — толчок); end — когда последняя ложится.
        Каждая падает с разгоном и касается соседки ровно в её hits[i + 1]; дальше её держит соседка."""
        t = np.atleast_1d(np.asarray(t, dtype=np.float64))
        th = [None] * self.n
        for i in range(self.n - 1, -1, -1):
            last = i == self.n - 1
            goal = math.pi / 2 if last else self.lim[i][0]
            T = max((end if last else hits[i + 1]) - hits[i], 1e-3)
            k = kappa_last if last else kappa
            tau = np.clip((t - hits[i]) / T, 0, None)
            free = goal * np.sinh(np.minimum(k * tau, 12)) / math.sinh(k)
            if last:
                over = np.clip((tau - 1) * T, 0, None)          # лёг: один короткий подскок
                hop = math.radians(2.6) * bounce * np.exp(-over * 9) * np.abs(np.sin(over * 21))
                th[i] = np.minimum(free, math.pi / 2) - np.where(tau >= 1, hop, 0)
            else:
                th[i] = np.minimum(free, self.limit(i, th[i + 1]))
        return np.stack(th, 1)

    def matrix(self, i, th, sp, pad):
        """Матрица спрайта костяшки i (поля pad пикселей спрайта) под углом th."""
        xr, yb, w, h = self.b[i]
        kx, ky = w / (sp.w - 2 * pad), h / (sp.h - 2 * pad)
        co, si = math.cos(th), math.sin(th)
        # u_мир = (px − pad)·kx − w; v_мир (вверх) = h − (py − pad)·ky
        u0, v0 = -pad * kx - w, h + pad * ky
        return (kx * co, -ky * si, xr + u0 * co + v0 * si, kx * si, ky * co, yb - (v0 * co - u0 * si))

    def corners(self, i, th):
        return quad(*self.b[i], th)


# ---------- пыль ----------
def cloud(seed, px=192):
    """Клуб пыли: (прозрачность, освещённость 0…1) — рваное пятно из шума, сверху светлее, снизу темнее."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((px, px), np.float32)
    for n, amp in ((4, 1.0), (7, 0.7), (13, 0.32)):
        g = Image.fromarray((rng.random((n, n)) * 255).astype(np.uint8)).resize((px, px), Image.BICUBIC)
        acc += amp * np.asarray(g, dtype=np.float32) / 255
    acc = (acc - acc.min()) / (acc.max() - acc.min())
    b = blob(px, 0.75)
    a = np.clip(b * 1.5 * (0.25 + acc) - 0.12, 0, 1)
    f = acc * 0.6 + b * 0.8
    lit = np.clip(0.52 + 4.2 * (f - np.roll(f, (9, 5), (0, 1))) + 0.30 * (0.5 - np.arange(px) / px)[:, None], 0, 1)
    bl = lambda m, r: np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), dtype=np.float32) / 255  # noqa: E731
    return bl(a, 3), bl(lit, 5)


def cloud_sprite(seed, color, dark=(0.80, 0.69, 0.60)):
    a, lit = cloud(seed)
    c = np.asarray(color, np.float32)
    lo, hi = c * np.asarray(dark, np.float32), np.minimum(c * 1.1 + 12, 255)
    rgb = lo + (hi - lo) * lit[..., None]
    return Sprite(np.dstack([rgb, a * 255]).clip(0, 255).astype(np.uint8))


class Dust:
    """Пыль от удара: клубы вылетают из-под предмета, тормозят о воздух, растут и тают. Всё — функция времени."""

    def __init__(self, src, n, seed, speed=(150, 900), grow=(60, 230), life=(0.8, 2.0), up=(20, 140), color=(222, 196, 160),
                 dirs=(0.5, 0.5), t_spread=0.08, opacity=0.5, deep=14):
        rng = np.random.default_rng(seed)
        self.sp = [cloud_sprite(seed * 10 + k, color) for k in range(6)]
        x0, x1, y = src
        self.p = []
        for _ in range(n):
            left = rng.random() < dirs[0]
            x = rng.uniform(x0, x1)
            v = rng.uniform(*speed) * (-1 if left else 1)
            self.p.append(dict(x=x, y=y + rng.uniform(-18, deep), vx=v, vy=-rng.uniform(*up), g=rng.uniform(*grow), life=rng.uniform(*life),
                               t0=rng.uniform(0, t_spread), rot=rng.uniform(-0.6, 0.6), w=rng.uniform(-0.5, 0.5), k=int(rng.integers(6)),
                               o=opacity * rng.uniform(0.6, 1.0)))

    def draw(self, frame, cam, t, alpha=1.0, dark=1.0):
        for p in self.p:
            a = t - p["t0"]
            if a <= 0 or a >= p["life"]:
                continue
            q = a / p["life"]
            drag = (1 - math.exp(-3.2 * a)) / 3.2
            x, y = p["x"] + p["vx"] * drag, p["y"] + p["vy"] * drag - 14 * a
            s = p["g"] * (0.35 + 0.65 * (1 - math.exp(-5 * a))) * (1 + 0.5 * q)
            o = p["o"] * min(a / 0.05, 1) * (1 - q) ** 1.5
            put(frame, self.sp[p["k"]], centered(x, y - s * 0.28, s, self.sp[p["k"]], p["rot"] + p["w"] * a), cam, o * alpha,
                gain=None if dark == 1 else (dark, dark, dark))
        return frame


# ---------- мягкий изгиб: кисть, руки, волосы ----------
def remap(img, dx, dy, box):
    """Сдвиг пикселей внутри box: новый пиксель (x, y) берётся из (x − dx, y − dy). dx, dy — поля размером с box."""
    x0, y0, x1, y1 = box
    h, w = img.shape[:2]
    gx = np.clip(np.arange(x0, x1, dtype=np.float32)[None, :] - dx, 0, w - 1.001)
    gy = np.clip(np.arange(y0, y1, dtype=np.float32)[:, None] - dy, 0, h - 1.001)
    ix, iy = gx.astype(np.int32), gy.astype(np.int32)
    fx, fy = (gx - ix)[..., None], (gy - iy)[..., None]
    src = img.astype(np.float32) if img.dtype != np.float32 else img
    p = (src[iy, ix] * (1 - fx) + src[iy, ix + 1] * fx) * (1 - fy) + (src[iy + 1, ix] * (1 - fx) + src[iy + 1, ix + 1] * fx) * fy
    out_ = img.copy()
    out_[y0:y1, x0:x1] = np.clip(p + 0.5, 0, 255).astype(np.uint8) if img.dtype == np.uint8 else p
    return out_


def weight(box, poly=None, ellipse=None, blur=30):
    """Вес 0…1 внутри фигуры, мягко спадает наружу; массив размером с box."""
    x0, y0, x1, y1 = box
    im = Image.new("L", (x1 - x0, y1 - y0), 0)
    d = ImageDraw.Draw(im)
    if poly:
        d.polygon([(x - x0, y - y0) for x, y in poly], fill=255)
    if ellipse:
        cx, cy, rx, ry = ellipse
        d.ellipse([cx - rx - x0, cy - ry - y0, cx + rx - x0, cy + ry - y0], fill=255)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(blur)), dtype=np.float32) / 255
    return a


def turn(box, pivot, ang, w):
    """Поле сдвига: поворот на ang радиан (по часовой на экране) вокруг pivot с весом w."""
    x0, y0, x1, y1 = box
    X = np.arange(x0, x1, dtype=np.float32)[None, :] - pivot[0]
    Y = np.arange(y0, y1, dtype=np.float32)[:, None] - pivot[1]
    co, si = math.cos(ang) - 1, math.sin(ang)
    return w * (X * co - Y * si), w * (X * si + Y * co)


def lerp(a, b, t):
    """Смесь двух uint8-кадров; t — число или поле 0…1."""
    if np.isscalar(t):
        if t <= 0:
            return a.copy()
        if t >= 1:
            return b.copy()
    else:
        t = t[..., None] if t.ndim == 2 else t
    af = a.astype(np.float32)
    return np.clip(af + (b.astype(np.float32) - af) * t + 0.5, 0, 255).astype(np.uint8)


def blur(arr, r):
    return np.asarray(Image.fromarray(arr).filter(ImageFilter.GaussianBlur(r)))


def fblur(a, r):
    """Размытие поля float32 (любой знак) большим радиусом через уменьшение."""
    k = max(1, int(r // 6))
    h, w = a.shape[:2]
    chans = [a] if a.ndim == 2 else [a[..., c] for c in range(a.shape[2])]
    res = []
    for c in chans:
        im = Image.fromarray(c.astype(np.float32), "F").resize((max(1, w // k), max(1, h // k)), Image.BOX)
        # GaussianBlur для "F" нет: три прохода box через cumsum
        x = np.asarray(im, dtype=np.float32)
        rr = max(1, int(round(r / k * 0.8)))
        for _ in range(3):
            for ax in (0, 1):
                pad = [(rr + 1, rr), (0, 0)] if ax == 0 else [(0, 0), (rr + 1, rr)]
                s = np.cumsum(np.pad(x, pad, mode="edge"), axis=ax, dtype=np.float64)
                n = x.shape[ax]
                hi = np.take(s, np.arange(2 * rr + 1, 2 * rr + 1 + n), axis=ax)
                lo = np.take(s, np.arange(0, n), axis=ax)
                x = ((hi - lo) / (2 * rr + 1)).astype(np.float32)
        res.append(np.asarray(Image.fromarray(x, "F").resize((w, h), Image.BILINEAR)))
    return res[0] if a.ndim == 2 else np.stack(res, -1)


def shake(t, t0, amp, dur=0.55, seed=1):
    """Дрожь камеры после удара, затухает; плавная между кадрами."""
    a = t - t0
    if a < 0 or a > dur:
        return 0.0, 0.0
    q = (1 - a / dur) ** 2 * amp
    return q * math.sin(a * 71 + seed), q * math.cos(a * 83 + seed * 2)


class CamPath:
    """Путь камеры через ключи [(t, cx, cy, z), …]: плавность каждого отрезка — smoother, масштаб в логарифме."""

    def __init__(self, keys, sigma=0.0):
        self.k = keys
        self.sigma = sigma

    def _raw(self, t):
        k = self.k
        if t <= k[0][0]:
            return k[0][1:4]
        for a, b in zip(k, k[1:]):
            if t <= b[0]:
                e = b[4] if len(b) > 4 else "s"
                q = (t - a[0]) / max(b[0] - a[0], 1e-6)
                q = q if e == "l" else float(out(q)) if e == "o" else float(q ** 2.2) if e == "i" else float(smoother(q))
                z = math.exp(math.log(a[3]) + (math.log(b[3]) - math.log(a[3])) * q)
                tau = (1 / z - 1 / a[3]) / (1 / b[3] - 1 / a[3]) if abs(b[3] - a[3]) > 1e-4 else q
                return (a[1] + (b[1] - a[1]) * tau, a[2] + (b[2] - a[2]) * tau, z)
        return k[-1][1:4]

    def __call__(self, t):
        if not self.sigma:
            return self._raw(t)
        ws = [(d, math.exp(-d * d / 2)) for d in (-2, -1.5, -1, -0.5, 0, 0.5, 1, 1.5, 2)]
        s = sum(w for _, w in ws)
        pts = [(w, self._raw(t + d * self.sigma)) for d, w in ws]
        z = math.exp(sum(w * math.log(p[2]) for w, p in pts) / s)
        return (sum(w * p[0] for w, p in pts) / s, sum(w * p[1] for w, p in pts) / s, z)
