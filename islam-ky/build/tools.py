"""Мелочи для сцен: капли, частое дыхание, слой из разницы двух картинок, плавающий лист, прыжок."""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

import kit as K
from kit import H, W, ease

HERE = Path(__file__).resolve().parents[1]


def pant(t, rate=3.4):
    """Частое дыхание собаки: −1…1, язык вниз — чуть дольше."""
    p = (t * rate) % 1.0
    return math.sin(math.pi * p / 0.6) if p < 0.6 else -0.5 * math.sin(math.pi * (p - 0.6) / 0.4)


def hop(t, at, height, dur=0.36):
    """Подскок по дуге с высотой height px."""
    u = (t - at) / dur
    return -4 * height * u * (1 - u) if 0 < u < 1 else 0.0


def dab(f, x, y, rx, ry, color, a):
    """Маленькое мягкое пятно цвета color поверх кадра (экранные точки)."""
    px, py = int(rx * 2.2 + 2), int(ry * 2.2 + 2)
    xa, xb, ya, yb = max(int(x) - px, 0), min(int(x) + px + 1, W), max(int(y) - py, 0), min(int(y) + py + 1, H)
    if xa >= xb or ya >= yb or a <= 0.01:
        return f
    X, Y = np.arange(xa, xb, dtype=np.float32) - x, (np.arange(ya, yb, dtype=np.float32) - y)[:, None]
    g = np.clip(1.5 - np.hypot(X / rx, Y / ry) * 1.25, 0, 1)[..., None] * a
    f[ya:yb, xa:xb] += (np.asarray(color, np.float32) - f[ya:yb, xa:xb]) * g
    return f


def drop(f, cam, t, x, y0, y1, period=1.4, grow=0.55, r=5.0, color=(228, 240, 250)):
    """Капля в точке картинки (x, y0) набухает, падает до y1, там — маленький всплеск. Повторяется раз в period."""
    u = t % period
    sx, sy = (float(v) for v in cam.to(x, y0))
    r *= cam.z
    if u < grow:
        return dab(f, sx, sy + r * 0.6 * u / grow, r * (0.35 + 0.65 * u / grow), r * (0.35 + 0.8 * u / grow), color, 0.75)
    d = 0.5 * 2600 * (u - grow) ** 2
    if y0 + d < y1:
        sx, sy = (float(v) for v in cam.to(x, y0 + d))
        return dab(f, sx, sy, r * 0.8, r * (1.3 + d / 260), color, 0.8)
    v = u - grow - math.sqrt(2 * (y1 - y0) / 2600)
    if v < 0.22:
        sx, sy = (float(q) for q in cam.to(x, y1))
        for k in (-1.0, -0.35, 0.4, 1.0):
            f = dab(f, sx + k * 210 * v * cam.z, sy - (190 * v - 900 * v * v) * cam.z * (1.2 - abs(k) * 0.4), r * 0.42, r * 0.42, color, 0.7 * (1 - v / 0.22))
    return f


def layer(new, old, area, thr=9, blur=1.6):
    """Что появилось на картинке new по сравнению с old внутри маски area (0…1) → RGBa вдвое крупнее."""
    a, b = np.asarray(new, np.float32), np.asarray(old, np.float32)
    d = np.asarray(Image.fromarray(K.u8(np.abs(a - b).max(2))).filter(ImageFilter.GaussianBlur(2.5)), np.float32)
    m = Image.fromarray(K.u8((d > thr) * 255.0)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MedianFilter(7)).filter(ImageFilter.GaussianBlur(blur))
    al = np.asarray(m, np.float32) * area
    im = Image.fromarray(np.dstack([K.u8(a), K.u8(al)]), "RGBA").resize((W * 2, H * 2), Image.LANCZOS)
    return im.convert("RGBa")


def cut(pic, mask, blur=1.1):
    """Герой, вырезанный по готовой маске (белое — герой) → RGBa вдвое крупнее."""
    m = Image.open(mask).convert("L").filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(blur))
    im = pic.convert("RGBA")
    im.putalpha(m)
    return im.resize((W * 2, H * 2), Image.LANCZOS).convert("RGBa")


def put(im, lay, dx=0.0, dy=0.0):
    """Кладёт слой RGBa (2160×3840) на исходник со сдвигом dx, dy (px картинки)."""
    a = lay.transform(lay.size, Image.AFFINE, (1, 0, -dx * 2, 0, 1, -dy * 2), Image.BILINEAR) if dx or dy else lay
    box = a.getbbox()
    if box:
        c = a.crop(box).convert("RGBA")
        im.paste(c.convert("RGB"), box[:2], c.getchannel("A"))
    return im


def settle(im, hero, end, t, t0, sec=0.2):
    """Вырезанный герой встал на место: за sec секунд проявляются его тени с готовой картинки."""
    a, b = put(im.copy(), hero), put(im, end)
    return b if t >= t0 + sec else Image.blend(a, b, max((t - t0) / sec, 0))


def leaf(f, cam, t, t0, x0, y0, color=(96, 140, 52), size=13, fall=150, seed=1):
    """Один падающий листок: качается и кружится."""
    u = t - t0
    if u <= 0:
        return f
    x = x0 + 60 * math.sin(u * 2.1 + seed) + 22 * u
    sx, sy = (float(v) for v in cam.to(x, y0 + fall * u + 14 * math.sin(u * 4.2 + seed)))
    w = abs(math.sin(u * 3.1 + seed)) * 0.8 + 0.2
    return dab(f, sx, sy, size * cam.z * w, size * 0.62 * cam.z, color, 0.92 * ease(u / 0.3))


def graft(pic, donor, src, dst, rx, ry, blur=7):
    """Переносит кусок donor вокруг точки src на pic в точку dst, подгоняя цвет кожи по краю. → новая картинка."""
    k = 2
    w, h = rx + k * blur, ry + k * blur
    a = np.asarray(donor.crop((src[0] - w, src[1] - h, src[0] + w, src[1] + h)), np.float32)
    b = np.asarray(pic.crop((dst[0] - w, dst[1] - h, dst[0] + w, dst[1] + h)), np.float32)
    Y, X = np.mgrid[-h:h, -w:w].astype(np.float32)
    d = np.hypot(X / rx, Y / ry)
    ring = (d > 0.92) & (d < 1.2)
    a = a * (b[ring].mean(0) / a[ring].mean(0))
    m = Image.fromarray(K.u8((d < 1) * 255.0)).filter(ImageFilter.GaussianBlur(blur))
    out = pic.copy()
    out.paste(Image.fromarray(K.u8(a)), (dst[0] - w, dst[1] - h), m)
    return out


def soft(a, sigma):
    """Гауссово размытие массива float."""
    x = np.arange(-int(sigma * 2.5), int(sigma * 2.5) + 1)
    g = np.exp(-(x / sigma) ** 2 / 2)
    g /= g.sum()
    for ax in (0, 1):
        a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, len(x) // 2, mode="edge"), g, "valid"), ax, a)
    return a


def adopt(pic, donor, src, dst, rx, ry, scale=1.0, rot=0.0, blur=7):
    """Как graft, но кусок donor можно уменьшить (scale) и повернуть (rot°, по часовой), а цвет подгоняется плавно по краю,
    поэтому подходит и картинка с другим светом. rx, ry — размер в точках pic. → новая картинка."""
    w, h = rx * 2 + blur * 2, ry * 2 + blur * 2
    c, s = math.cos(math.radians(rot)) / scale, math.sin(math.radians(rot)) / scale
    a = donor.transform((2 * w, 2 * h), Image.AFFINE, (c, s, src[0] - c * w - s * h, -s, c, src[1] + s * w - c * h), Image.BICUBIC)
    a = np.asarray(a.convert("RGB"), np.float32)
    b = np.asarray(pic.crop((dst[0] - w, dst[1] - h, dst[0] + w, dst[1] + h)).convert("RGB"), np.float32)
    Y, X = np.mgrid[-h:h, -w:w].astype(np.float32)
    d = np.hypot(X / rx, Y / ry)
    ring = (d > 0.94) & (d < 1.16)
    k = np.log((b + 6) / (a + 6))
    P = np.dstack([np.ones_like(X), X / rx, Y / ry])
    for i in range(3):                                   # подгонка света плоскостью; ноздря или край щеки, попавшие в кольцо, не тянут её за собой
        A, v, q = P[ring], k[..., i][ring], np.ones(int(ring.sum()), np.float32)
        for _ in range(12):
            z = np.linalg.lstsq(A * q[:, None], v * q, rcond=None)[0]
            q = 1 / np.sqrt(1 + ((v - A @ z) / 0.04) ** 2)
        k[..., i] = P @ z
    a = (a + 6) * np.exp(np.clip(k, -0.7, 0.7)) - 6
    m = Image.fromarray(K.u8((d < 1) * 255.0)).filter(ImageFilter.GaussianBlur(blur))
    out = pic.copy()
    out.paste(Image.fromarray(K.u8(a)), (dst[0] - w, dst[1] - h), m)
    return out
