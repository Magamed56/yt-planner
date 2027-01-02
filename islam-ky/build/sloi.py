"""Герой отдельно, фон отдельно: голова двигается целиком (лицо, волосы и калпак не тянутся), стены и столбы за ней не гнутся.

Силуэт героя берётся из islam-ky/siluet (считает siluet.py). Фон под краем героя дорисован, герой кладётся сверху.
strain() меряет, насколько поле сдвигов растягивает картинку: 0 — движется как твёрдое целое."""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from kit import G, GX, GY, H, W, coarse

cv2.setNumThreads(1)
DIR = Path(__file__).resolve().parents[1] / "siluet"
# узлы сетки — середины клеток G×G (с запасом в клетку по краям): так cv2.resize растягивает её точно
CX, CY = np.meshgrid((np.arange(-1, W // G + 1, dtype=np.float32) + 0.5) * G, (np.arange(-1, H // G + 1, dtype=np.float32) + 0.5) * G)


def step(x, a, b):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def dense(c):
    """Сетка (162×92×n) → кадр 1920×1080×n."""
    return cv2.resize(c, ((W // G + 2) * G, (H // G + 2) * G), interpolation=cv2.INTER_LINEAR)[G:-G, G:-G]


def silhouette(frames, pic):
    p = (Path(frames) / pic).resolve()
    f = DIR / f"{p.parents[1].name}-{p.name}.webp"
    return np.asarray(Image.open(f).convert("L"), np.float32) / 255 if f.exists() else None


def heads(specs, grab=()):
    """Маски голов: внутри головы ровно 1 — с запасом вокруг кудрей, ушей и калпака, снизу плавный сход по шее.
    grab — насколько каждая голова сильнее соседней на спорной границе (1 — поровну)."""
    ds = [np.hypot((GX - cx) / rx, (GY - cy) / ry) + 1e-6 for cx, cy, rx, ry in specs]
    gs = [d / g for d, g in zip(ds, grab or [1.0] * len(ds))]
    out = []
    for i, (cx, cy, rx, ry) in enumerate(specs):
        d = ds[i]
        s = (GY - cy) / ry / d                                 # −1 — над головой, 0 — сбоку, 1 — под подбородком
        low, up = step(s, 0.30, 0.82), step(-s, 0.15, 0.70)
        a, b = 1.38 - 0.40 * low + 0.45 * up, 1.54 - 0.22 * low + 0.45 * up
        m = 1 - step(d, a, b)
        for j, e in enumerate(gs):
            if j != i:
                m = m * np.clip((e - gs[i]) / 0.10 + 0.5, 0, 1)
        out.append(m.astype(np.float32))
    return out


def hard(m):
    """Кость героя: внутри маски картинка едет целиком, сход — только по краю."""
    return step(m, 0.0, 0.85).astype(np.float32)


class Layers:
    """Кадр из двух слоёв. mat — силуэт 0…1; base — картинка 1080×1920, по ней дорисован фон под героем."""

    def __init__(self, base, mat, faces=()):
        """faces — (cx, cy, rx, ry) голов: посторонние пятна силуэта (лампа, ведро вдалеке) остаются фоном, полупрозрачный калпак — герой."""
        seeds = [f[:2] for f in faces]
        for f in faces:
            m = cv2.resize(heads([f])[0], (W, H), interpolation=cv2.INTER_LINEAR)
            core = mat[(m > 0.99) & (cv2.erode((mat > 0.06).astype(np.uint8), np.ones((31, 31), np.uint8)) > 0)]
            if core.size and (core < 0.72).mean() > 0.01:
                mat = np.maximum(mat, np.clip((mat - 0.06) / 0.16, 0, 1) * (m > 0.9))
        a = np.clip((mat - 0.22) / 0.5, 0, 1).astype(np.float32)
        n, lab, stat, _ = cv2.connectedComponentsWithStats((a > 0.3).astype(np.uint8))
        keep = {int(lab[min(max(int(y), 0), H - 1), min(max(int(x), 0), W - 1)]) for x, y in seeds} - {0}
        keep |= {i for i in range(1, n) if stat[i, cv2.CC_STAT_AREA] > 15000}
        own = cv2.dilate(np.isin(lab, list(keep)).astype(np.uint8), np.ones((9, 9), np.uint8))
        self.a = a * own
        self.mat = mat * own
        d = cv2.dilate((self.a > 0.03).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        pic = np.asarray(base.convert("RGB"))
        rim = cv2.dilate(d, np.ones((3, 3), np.uint8))
        fill = cv2.inpaint(cv2.resize(pic, (W // 2, H // 2), interpolation=cv2.INTER_AREA), cv2.resize(rim, (W // 2, H // 2), interpolation=cv2.INTER_NEAREST), 3, cv2.INPAINT_TELEA)
        self.fill = cv2.resize(fill, (W, H), interpolation=cv2.INTER_CUBIC)
        self.d = cv2.GaussianBlur(d.astype(np.float32), (0, 0), 0.9)
        self.in_ = coarse(self.mat)

    def share(self, mask):
        """Какая доля маски лежит на герое."""
        return float((mask * self.in_).sum() / max(mask.sum(), 1e-6))

    def shoot(self, im, cam, hero, back):
        """im — исходник любого масштаба; hero, back (X, Y) → (dx, dy): сдвиги героя и фона в пикселях картинки."""
        src = np.asarray(im)
        k = src.shape[1] / W
        X, Y = cam.inv(CX, CY)
        fx, fy = hero(X, Y)
        bx, by = back(X, Y)
        q = dense(np.dstack([X - fx, Y - fy, X - bx, Y - by, np.hypot(fx - bx, fy - by)]).astype(np.float32))

        def take(a, i, s):                                     # s — масштаб a к картинке
            m = q[..., i:i + 2] * s - 0.5
            return cv2.remap(a, m, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        plain = take(src, 2, k).astype(np.float32)             # картинка целиком с движением фона
        g = step(q[..., 4], 0.25, 1.25)[..., None]             # где герой сдвинут относительно фона
        if not g.any():
            return plain
        fg, a = take(src, 0, k).astype(np.float32), take(self.a, 0, 1)[..., None]
        d = take(self.d, 2, 1)[..., None]
        bg = plain + (take(self.fill, 2, 1).astype(np.float32) - plain) * d
        return plain + (bg + (fg - bg) * a - plain) * g


def strain(hero, mat):
    """Растяжение героя (доля) в узлах сетки: наибольшее главное значение симметричной части градиента сдвига."""
    dx, dy = hero(GX, GY)
    (xy, xx), (yy, yx) = np.gradient(dx, G), np.gradient(dy, G)
    m, r = (xx + yy) / 2, np.hypot((xx - yy) / 2, (xy + yx) / 2)
    return np.maximum(np.abs(m + r), np.abs(m - r)) * (coarse(mat) > 0.5)
