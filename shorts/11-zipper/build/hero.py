"""Герои выпуска 11: перегиб картинки по опорным точкам (без нейросетей), смена поз на скорости, шарф.

Warp(точки откуда, точки куда) — гладкое поле сдвига (тонкая пластина): рука, бегунок и голова едут вместе, фон стоит.
Смена позы: первая картинка гнётся к середине движения, вторая — от середины к своей позе; переключение — на полном
ходу и внутри смаза, поэтому двойников нет."""
import math

import numpy as np
from PIL import Image

W, H = 1080, 1920


def sample(img, mx, my):
    """Картинка uint8 H×W×3 в точках (mx, my): билинейно, края — крайними пикселями."""
    h, w = img.shape[:2]
    mx, my = np.clip(mx, 0, w - 1.001), np.clip(my, 0, h - 1.001)
    x0, y0 = mx.astype(np.int32), my.astype(np.int32)
    fx, fy = (mx - x0)[..., None].astype(np.float32), (my - y0)[..., None].astype(np.float32)
    flat = img.reshape(-1, img.shape[2])
    i = y0 * w + x0
    top = flat[i].astype(np.float32) * (1 - fx) + flat[i + 1] * fx
    bot = flat[i + w].astype(np.float32) * (1 - fx) + flat[i + w + 1] * fx
    return top * (1 - fy) + bot * fy


class Field:
    """Тонкая пластина: значения в опорных точках → поле сдвига на весь кадр (считается на сетке 1/12 и растягивается)."""
    STEP = 12

    def __init__(self, pts, vals, smooth=0.0):
        p = np.asarray(pts, dtype=float) / 1000
        n = len(p)
        K = self.u(p, p) + np.eye(n) * smooth
        Q = np.hstack([np.ones((n, 1)), p])
        A = np.zeros((n + 3, n + 3))
        A[:n, :n], A[:n, n:], A[n:, :n] = K, Q, Q.T
        b = np.zeros((n + 3, 2))
        b[:n] = np.asarray(vals, dtype=float)
        c = np.linalg.solve(A, b)
        gx, gy = np.meshgrid(np.arange(0, W + self.STEP, self.STEP), np.arange(0, H + self.STEP, self.STEP))
        g = np.stack([gx.ravel(), gy.ravel()], 1) / 1000
        v = self.u(g, p) @ c[:n] + np.hstack([np.ones((len(g), 1)), g]) @ c[n:]
        self.small = v.reshape(*gx.shape, 2).astype(np.float32)

    @staticmethod
    def u(a, b):
        r2 = ((a[:, None] - b[None]) ** 2).sum(2)
        return r2 * np.log(r2 + 1e-12) * 0.5

    def full(self):
        h, w = self.small.shape[:2]
        k = self.STEP
        out = []
        for c in range(2):
            im = Image.fromarray(self.small[..., c])
            out.append(np.asarray(im.resize((W, H), Image.BICUBIC, box=(0.5, 0.5, 0.5 + W / k, 0.5 + H / k))))
        return out


GX, GY = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
FRAME = [(0, 0), (540, 0), (1079, 0), (0, 400), (1079, 400), (0, 960), (1079, 960), (0, 1500), (1079, 1500), (0, 1919), (300, 1919), (800, 1919), (1079, 1919)]


def bend(img, at, src, hold=FRAME, smooth=0.0):
    """Гнёт картинку: точка src[i] оказывается в at[i]; точки hold стоят на месте."""
    at, src = list(at) + list(hold), list(src) + list(hold)
    dx, dy = Field(at, np.asarray(src, float) - np.asarray(at, float), smooth).full()
    return sample(img, GX + dx, GY + dy)


class Pose:
    """Переход позы a → b по парам точек [(точка на a, точка на b), …]."""

    def __init__(self, a, b, pairs, hold=FRAME):
        self.a, self.b = a, b
        self.pa, self.pb = np.array([p[0] for p in pairs], float), np.array([p[1] for p in pairs], float)
        self.hold = hold

    def at(self, u, which=None):
        """Кадр на доле пути u; which — "a"/"b" или по положению (до середины — a)."""
        mid = self.pa + (self.pb - self.pa) * u
        first = (u < 0.5) if which is None else which == "a"
        if first:
            return self.a.astype(np.float32) if u == 0 else bend(self.a, mid, self.pa, self.hold)
        return self.b.astype(np.float32) if u == 1 else bend(self.b, mid, self.pb, self.hold)

    def blur(self, u0, u1, n=4):
        """Смаз: среднее по n положениям между u0 и u1 (затвор открыт)."""
        if abs(u1 - u0) < 0.01:
            return self.at(u1)
        return sum(self.at(u0 + (u1 - u0) * (k + 0.5) / n) for k in range(n)) / n


def lower(img, by=80, line=470):
    """Опускает героя на by px: стена над головой растягивается, низ кадра уходит. Нужно, чтобы заголовок не лёг на волосы."""
    top = Image.fromarray(img[:line]).resize((W, line + by), Image.BICUBIC)
    return np.vstack([np.asarray(top), img[line:H - by]])


def u8(a):
    return np.clip(a + 0.5, 0, 255).astype(np.uint8)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def spring(t, freq=5.0, decay=7.0):
    """Затухающее покачивание после остановки: 1 → 0."""
    return math.exp(-decay * t) * math.cos(2 * math.pi * freq * t) if t > 0 else 1.0
