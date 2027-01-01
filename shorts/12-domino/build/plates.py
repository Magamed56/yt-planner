"""Чистые подложки и вырезанные предметы выпуска «Домино» из картинок frames/d*.png.

Всё, чего нет на картинках (пол за костяшками, правая часть зала, небо за костяшкой-небоскрёбом), достраивается
соседними пикселями той же картинки; нейросети и сети нет. Посмотреть глазами: draw.py … plates.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import scene as S

# ---------- геометрия картинок (пиксели 1080×1920) ----------
D03 = [(108, 121, 64), (142, 162, 96), (194, 223, 144), (271, 316, 216), (388, 454, 324), (562, 662, 486), (824, 974, 730)]
D03_FLOOR = 1460
D04 = [(329, 436, 1366, 199), (483, 613, 1366, 329), (657, 798, 1366, 461), (837, 1008, 1367, 620)]     # лево, право, низ, высота
D04_R = [20, 22, 24, 26]                                    # скругление углов
TINY = (78, 1762, 21, 36)                                   # костяшка-кроха на d06b: центр, ширина, высота
D02 = [(698, 732, 976, 1028), (810, 847, 937, 1028), (933, 971, 895, 1028)]        # лево, право, верх, низ
D05 = (482, 878, 672, 1580)                                 # костяшка-небоскрёб: лево, право, верх, низ (за деревьями)


def load(folder, name):
    a = np.array(Image.open(folder / f"{name}.png").convert("RGB"))
    a[:3], a[-3:] = a[3], a[-4]                              # крайние строки и столбцы картинки темнее: на достройке дали бы нитку
    a[:, :3], a[:, -3:] = a[:, 3:4], a[:, -4:-3]
    return a


def soft_rect(h, w, boxes, blur=0, grow=0):
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    for x0, y0, x1, y1 in boxes:
        d.rectangle([x0 - grow, y0 - grow, x1 + grow - 1, y1 + grow - 1], fill=255)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(im, dtype=np.float32) / 255


def match(a, b, bad, r=90):
    """Подгоняет тон картинки b под a: низкочастотная разница там, где сцена одинаковая (bad — где сравнивать нельзя)."""
    ok = 1 - np.clip(bad, 0, 1)
    d = (a.astype(np.float32) - b.astype(np.float32)) * ok[..., None]
    wsum = S.fblur(ok, r)
    off = S.fblur(d, r) / np.maximum(wsum, 0.02)[..., None]
    return np.clip(b.astype(np.float32) + off, 0, 255)


def fill_rows(img, y0, y1, x0, x1, left, right, amp=1.0, calm=()):
    """Закрывает столбец x0…x1 в строках y0…y1 полом: цвет строки — от левого соседа к правому, фактура — из соседей."""
    L, R = img[y0:y1, left[0]:left[1]].astype(np.float32), img[y0:y1, right[0]:right[1]].astype(np.float32)
    ml, mr = L.mean(1, keepdims=True), R.mean(1, keepdims=True)
    n = x1 - x0
    t = S.smooth((np.arange(n) + 0.5) / n)[None, :, None]

    def tile(T, m, flip):
        hf = T - m
        k = hf.shape[1]
        idx = np.arange(n) if not flip else np.arange(n)[::-1]
        idx = idx % (2 * k)
        idx = np.where(idx < k, k - 1 - idx if not flip else idx, idx - k if not flip else 2 * k - 1 - idx)
        return hf[:, np.clip(idx, 0, k - 1)]

    g = np.full((y1 - y0, 1, 1), amp, np.float32)          # calm — строки с разметкой площадки: линия идёт сплошной
    for c0, c1 in calm:
        g[max(c0 - y0, 0):max(c1 - y0, 0)] = 0
    d = np.arange(n, dtype=np.float32)
    gl, gr = np.clip(1.3 - d / 70, amp, 1)[None, :, None], np.clip(1.3 - (n - d) / 70, amp, 1)[None, :, None]
    fill = ml * (1 - t) + mr * t + (tile(L, ml, False) * (1 - t) ** 0.5 * gl + tile(R, mr, True) * t ** 0.5 * gr) * (g > 0)
    img[y0:y1, x0:x1] = np.clip(fill, 0, 255).astype(img.dtype)


def cut(img, box, r):
    """Спрайт костяшки со скруглёнными углами; поля 2 px, цвет под краем продолжен наружу."""
    x0, y0, x1, y1 = box
    a = S.rounded(x1 - x0, y1 - y0, r)
    rgb = np.pad(img[y0:y1, x0:x1], ((2, 2), (2, 2), (0, 0)), mode="edge")
    # углы картинки за скруглением — это фон: заливаем их цветом изнутри, чтобы на краю не было каймы
    m = (a > 250).astype(np.float32)
    inner = S.fblur(rgb.astype(np.float32) * m[..., None], 8) / np.maximum(S.fblur(m, 8), 0.02)[..., None]
    rgb = np.where(a[..., None] > 250, rgb, np.clip(inner, 0, 255).astype(np.uint8))
    return np.dstack([rgb, a]).astype(np.uint8)


# ---------- зал: d04 / d04b ----------
def extend_right(p, width):
    """Зал вправо: стена с окнами повторяет сама себя в перспективе (сходится в точке VP), пол — зеркало."""
    h, w = p.shape[:2]
    vx, vy, s = 313.0, 948.0, 1.139
    X = np.arange(w, width, dtype=np.float32)
    k = np.ceil(np.log((X - vx) / (w - 1 - vx)) / math.log(s))
    sk = s ** k
    Y = np.arange(h, dtype=np.float32)
    sx = np.broadcast_to(vx + (X - vx) / sk, (h, len(X)))
    sy = vy + (Y[:, None] - vy) / sk[None, :]
    f = p.astype(np.float32)
    ix, iy = np.clip(sx, 0, w - 2).astype(int), np.clip(sy, 0, h - 2).astype(int)
    fx, fy = np.clip(sx - ix, 0, 1)[..., None], np.clip(sy - iy, 0, 1)[..., None]
    wall = (f[iy, ix] * (1 - fx) + f[iy, ix + 1] * fx) * (1 - fy) + (f[iy + 1, ix] * (1 - fx) + f[iy + 1, ix + 1] * fx) * fy
    # картинка темнеет к краю: выравниваем, чтобы повторы не легли полосами
    a0, a1 = vx + (w - 1 - vx) / s, w - 1.0
    r = f[120:420, -12:].mean((0, 1)) / f[120:420, int(a0):int(a0) + 12].mean((0, 1))
    wall *= 1 + (r - 1) * (1 - np.clip((sx - a0) / (a1 - a0), 0, 1))[..., None]
    # пол: фактура зеркалом, а тон каждой строки — как у чистой кромки справа
    mir = f[:, (2 * w - 1 - X).astype(int)]
    low = S.fblur(mir, 40)
    n = len(X)
    k = S.smooth(np.arange(n) / 50)[None, :, None]
    tone, hf = grain(f[:, -n - 60:])                          # доски — сдвигом, чтобы наклон фактуры не ломался на стыке
    tone_m, hf_m = tone[:, -n:][:, ::-1], hf[:, -n:][:, ::-1]
    mir = tone_m + hf_m * (1 - k) + hf[:, -n:] * k
    prof = S.fblur(f[:, 1024:1080].mean(1, keepdims=True).repeat(40, 1), 12)[:, :1]
    prof = prof * 0.45 + S.fblur(f[:, 560:1000].mean(1, keepdims=True).repeat(40, 1), 16)[:, :1] * 0.55
    floor = prof + (mir - low) * 0.8 + (low - low.mean(1, keepdims=True)) * 0.25
    base = vy + 27 + 0.045 * (X - 838)                     # плинтус правой стены
    t = S.smooth((Y[:, None] - base[None, :]) / 6 + 0.5)[..., None]
    return np.concatenate([p, np.clip(wall * (1 - t) + floor * t, 0, 255).astype(np.uint8)], 1)


def grain(f, r=14):
    """Фактура (мелкие детали) отдельно от тона: доски не складываются «ёлочкой», когда тон продолжен зеркалом."""
    low = S.fblur(f, r)
    return low, f - low


def grow_down(p, n):
    """Пол вниз: тон — зеркало (стыка нет), доски — сдвигом, наклон фактуры тот же."""
    f = p[-n - 60:].astype(np.float32)
    low, hf = grain(f)
    k = S.smooth(np.arange(n) / 50)[:, None, None]
    g = hf[-n:][::-1] * (1 - k) + hf[-n:] * k * 0.9
    return np.concatenate([p, np.clip(low[-n:][::-1] + g + 0.5, 0, 255).astype(np.uint8)], 0)


def grow_left(p, n, y0, y1, edge=16):
    """Пол влево: ниже y1 тон — зеркало, доски — сдвигом; между y0 и y1 у кромки стоят предметы — там тон строки и полосы из y1. Выше y0 — кромка."""
    f = p[:, :2 * n + 60].astype(np.float32)
    low, hf = grain(f)
    k = S.smooth(np.arange(n) / 50)[None, ::-1, None]
    ext = low[:, :n][:, ::-1] + hf[:, :n][:, ::-1] * (1 - k) + hf[:, :n] * k * 0.9
    row = S.fblur(f[:, :edge].mean(1, keepdims=True).repeat(40, 1), 8)[:, :1]
    bar = low[y1:y1 + 40, :n].mean(0, keepdims=True)[:, ::-1]
    bar = bar / bar[:, -1:]
    k_ = hf[y1:, :n]
    hs = np.concatenate([k_[::-1], k_, k_[::-1], k_])[-len(k_) * 2 - (y1 - y0):][:y1 - y0]
    fade = S.smooth((np.arange(y0, y1) - y0) / (y1 - y0))[:, None, None]
    ext[:y0] = row[:y0]
    ext[y0:y1] = row[y0:y1] * (1 + (bar - 1) * fade) + hs * 0.9
    t = S.smooth((np.arange(y1, y1 + 60) - y1) / 60)[:, None, None]
    ext[y1:y1 + 60] = ext[y1:y1 + 60] * t + (row[y1:y1 + 60] * bar + hf[y1:y1 + 60, :n] * 0.9) * (1 - t)
    return np.concatenate([np.clip(ext + 0.5, 0, 255).astype(np.uint8), p], 1)


class Strip:
    """Горизонтальная полоса фона (плинтус, разметка) за персонажем: персонаж гнётся, а линия за ним остаётся прямой."""

    def __init__(self, img, y0, y1, x0, x1, left, right, span=False, tol=34, box=None):
        self.y0, self.y1, self.x0, self.x1 = y0, y1, x0, x1
        bg = img.copy()
        fill_rows(bg, y0, y1, x0, x1, left, right, amp=0.5)
        self.bg = bg[y0:y1, x0:x1].astype(np.float32)
        f = img[y0:y1, x0:x1].astype(np.float32)
        m = np.abs(f - self.bg).max(2) > tol
        if box:                                              # где персонаж вообще может быть
            m[:, :box[0] - x0] = False
            m[:, box[1] - x0:] = False
        if span:
            for r in m:
                i = np.flatnonzero(r)
                if len(i):
                    r[i[0]:i[-1] + 1] = True
        im = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.6))
        full = np.zeros(img.shape[:2] + (1,), np.float32)
        full[y0:y1, x0:x1, 0] = np.asarray(im, dtype=np.float32) / 255
        full[y0 - 30:y0], full[y1:y1 + 30] = full[y0 + 2], full[y1 - 3]      # персонаж продолжается за полосой
        self.mask = full
        e = np.minimum(np.arange(y1 - y0), np.arange(y1 - y0)[::-1]) / 8
        s = np.minimum(np.arange(x1 - x0), np.arange(x1 - x0)[::-1]) / 12
        self.edge = (np.clip(e, 0, 1)[:, None] * np.clip(s, 0, 1)[None])[..., None]

    def fix(self, img, dx, dy, box):
        """img — уже согнутый кадр; dx, dy — те же поля, что его согнули."""
        m = S.remap(self.mask, dx, dy, box)[self.y0:self.y1, self.x0:self.x1]
        v = img[self.y0:self.y1, self.x0:self.x1].astype(np.float32)
        out = v + (self.bg - v) * (1 - np.clip(m, 0, 1)) * self.edge
        img[self.y0:self.y1, self.x0:self.x1] = np.clip(out + 0.5, 0, 255).astype(np.uint8)
        return img


def pad_world(p, left, top, bottom):
    """Поля слева (зеркало), сверху и снизу — туда камера заглядывает только на отъезде."""
    q = np.pad(p, ((0, 0), (left, 0), (0, 0)), mode="symmetric") if left else p
    edge = S.fblur(q[:40].astype(np.float32), 24)[:1]
    t = np.repeat(edge, top, 0) * np.linspace(0.93, 1, top)[:, None, None]
    rng = np.random.default_rng(5)
    t = t + rng.normal(0, 1.2, t.shape[:2])[..., None]
    k = S.smooth(np.arange(40) / 40)[:, None, None]
    q = q.copy()
    q[:40] = np.clip(edge * (1 - k) + q[:40] * k, 0, 255).astype(np.uint8)
    return np.concatenate([np.clip(t, 0, 255).astype(np.uint8), grow_down(q, bottom)], 0)


HALL = dict(ox=0, oy=-680, right=1740, bottom=420)


class Hall:
    def __init__(self, folder):
        a, b = load(folder, "d04-giant"), load(folder, "d04b-boom")
        h, w = a.shape[:2]
        doms = [(x0, y - dh, x1, y) for x0, x1, y, dh in D04]
        boy = [(0, 700, 320, 1400)]
        bad = soft_rect(h, w, doms, 6, 14) + soft_rect(h, w, boy, 6) + soft_rect(h, w, [(255, 1170, 1080, 1480)], 8) + soft_rect(h, w, [(300, 1360, 1080, 1760)], 20)
        bt = match(a, b, bad)
        p = a.astype(np.float32)
        # 1) где стояли костяшки: выше 1185 — та же стена и пол с d04b, ниже — пол из просветов d04
        up = soft_rect(h, w, [(x0, y0, x1, 1186) for x0, y0, x1, _ in doms], 3, 9)
        up[1192:] = 0
        p += (bt - p) * up[..., None]
        gaps = [(264, 318), (446, 474), (623, 648), (808, 828), (1020, 1078)]
        for i, (x0, _, x1, _) in enumerate(doms):
            fill_rows(p, 1180, 1384, x0 - 9, x1 + 9, gaps[i], gaps[i + 1], amp=0.45, calm=[(1182, 1194)])
        seam = soft_rect(h, w, [(x0 - 9, 1180, x1 + 9, 1384) for x0, _, x1, _ in doms], 0)
        pf = S.fblur(p, 5)
        edge = np.clip(1 - np.abs(S.fblur(seam, 6) - 0.5) * 2, 0, 1)[..., None] * 0.7
        p = p * (1 - edge) + pf * edge
        # 2) пол ниже костяшек без их отражений: d04b, а полоса с её пылью — зеркало пола из-под неё
        low = bt.copy()
        y0, y1 = 1360, 1492
        m = low[y1:y1 + (y1 - y0)][::-1]
        t = S.smooth((np.arange(w) - 470) / 60)[None, :, None] * np.ones((y1 - y0, 1, 1))
        low[y0:y1] = low[y0:y1] * (1 - t) + m * t
        flo = p.copy()
        mk = (soft_rect(h, w, [(322, 1376, 1022, 1930)], 7) * np.clip((1050 - np.arange(w)) / 44, 0, 1))[..., None]
        flo = flo * (1 - mk) + low * mk
        self.clean = np.clip(flo, 0, 255).astype(np.uint8)          # пустой зал (герой A слева)
        self.refl = []                                              # отражение каждой стоячей костяшки: добавка к полу
        ref = (a.astype(np.float32) - flo)
        for x0, x1, yb, _ in D04:
            c = soft_rect(h, w, [(x0 - 12, 1372, x1 + 26, 1920)], 9)
            self.refl.append((ref * c[..., None])[1340:])
        # 3) герой B (волосы ветром): полоса слева с d04b
        mb = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mb).polygon([(0, 690), (300, 690), (300, 1236), (266, 1250), (263, 1400), (0, 1400)], fill=255)
        mb = np.asarray(mb.filter(ImageFilter.GaussianBlur(4)), dtype=np.float32) / 255
        self.boy_b = np.clip(self.clean + (bt - self.clean) * mb[..., None], 0, 255).astype(np.uint8)
        self.sprites = [S.Sprite(cut(a, (x0, yb - dh, x1, yb), r)) for (x0, x1, yb, dh), r in zip(D04, D04_R)]
        g = (1 - np.arange(160) / 160) ** 1.7                       # отблеск на лаке: тёплая полоса, тает книзу
        x = np.clip(np.minimum(np.arange(84), np.arange(84)[::-1]) / 10, 0, 1)
        col = np.array([250, 196, 128], np.float32)
        self.mirror = S.Sprite(np.dstack([np.broadcast_to(col, (160, 84, 3)).astype(np.uint8), (g[:, None] * x[None] * 200).astype(np.uint8)]))
        right = extend_right(self.clean, HALL["right"])
        self.w = w
        self.ext = right[:, w:]

    def world(self, near, refl=(0, 0, 0, 0)):
        """Полотно: near — кадр 1080×1920 (чистый зал с героем A или B), refl — сила отражений четырёх костяшек."""
        q = near
        if any(r > 0.004 for r in refl):
            low = q[1340:].astype(np.float32)
            for r, add in zip(refl, self.refl):
                if r > 0.004:
                    low += add * r
            q = q.copy()
            q[1340:] = np.clip(low + 0.5, 0, 255).astype(np.uint8)
        full = np.concatenate([q, self.ext], 1)
        return S.Plate(pad_world(full, -HALL["ox"], -HALL["oy"], HALL["bottom"]), HALL["ox"], HALL["oy"])


# ---------- профиль: d03 / d03b ----------
PROF = dict(ox=-700, oy=-500, right=2500, bottom=2560)


def profile_plate(folder):
    b = load(folder, "d03b-empty").astype(np.float32)
    h, w = b.shape[:2]
    low = S.fblur(b[:1455], 60)                       # стена — почти ровный синий: размытая, зерно добавим своё
    floor = S.fblur(b[1462:], 26)
    low = np.broadcast_to(low[:, 200:800].mean(1, keepdims=True), low.shape)      # по ширине ровно: виньетку даёт экран
    floor = np.broadcast_to(floor[:, 200:800].mean(1, keepdims=True), floor.shape)
    H2, W2 = PROF["bottom"] - PROF["oy"], PROF["right"] - PROF["ox"]
    xs = np.clip(np.arange(W2) + PROF["ox"], 0, w - 1)
    # картинка темнеет к краям; дальше края держим крайний цвет
    yw = np.clip(np.arange(0, 1458 - PROF["oy"]) + PROF["oy"], 0, low.shape[0] - 1)
    yf = np.clip(np.arange(0, H2 - (1458 - PROF["oy"])), 0, floor.shape[0] - 1)
    out = np.concatenate([low[yw][:, xs], floor[yf][:, xs]], 0)
    rng = np.random.default_rng(3)
    g = rng.normal(0, 1, (H2 // 2 + 1, W2 // 2 + 1)).astype(np.float32)
    g = np.asarray(Image.fromarray(g, "F").resize((W2, H2), Image.BICUBIC)) * 1.1
    y = 1458 - PROF["oy"]
    for k, c in ((-1, 0.9), (0, 0.72), (1, 0.8), (2, 0.9), (3, 0.97)):     # тонкая тень на стыке стены и пола
        out[y + k] *= c
    return S.Plate(np.clip(out + g[..., None], 0, 255).astype(np.uint8), PROF["ox"], PROF["oy"])


def profile_sprite(folder):
    a = load(folder, "d03-profile")
    x0, x1, h = D03[-1]
    im = cut(a, (x0, D03_FLOOR - h, x1, D03_FLOOR), 9)
    return S.Sprite(im)


# ---------- макро: d02 ----------
class Macro:
    """Палец и пол макро: чистая подложка без костяшек и без руки, рука — отдельным слоем."""

    def __init__(self, folder):
        a = load(folder, "d02-macro-finger")
        h, w = a.shape[:2]
        p = a.astype(np.float32)
        cols = [(x0 - 15, x1 + 17) for x0, x1, _, _ in D02]
        gaps = [(674, 680), (752, 792), (868, 914), (992, 1070)]
        for i, (x0, x1) in enumerate(cols):               # костяшки и их отражения
            fill_rows(p, 860, 1560, x0, x1, gaps[i] if i else (752, 792), gaps[i + 1], amp=0.6)
        self.sprite = S.Sprite(cut(a, (933, 895, 971, 1028), 6))
        p2 = p.copy()                                     # рука: стена — строка справа, пол — зеркало правой части
        for y in range(480, 1760):
            row = p[y, 720:1075]
            if y < 985:
                c = row.mean(0)
                p2[y, 0:700] = c
            else:
                idx = np.arange(700)[::-1] % 700
                idx = np.where(idx < 350, idx, 699 - idx)
                p2[y, 0:700] = row[np.clip(idx, 0, 354)]
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).polygon([(-60, 540), (190, 600), (330, 660), (480, 770), (640, 870), (694, 930), (690, 985), (660, 1012), (690, 1030), (690, 1560), (-60, 1560)], fill=255)
        m = np.asarray(m.filter(ImageFilter.GaussianBlur(7)), dtype=np.float32) / 255
        m = m * np.clip((1560 - np.arange(h)) / 260, 0, 1)[:, None]          # низ отражения руки тает
        ty = S.smooth((np.arange(h) - 1018) / 40)[:, None]                  # отражение пальца к костяшкам сходит на нет, без отвесной кромки
        m = m * (1 - ty + ty * S.smooth((696 - np.arange(w)) / 130)[None])
        self.hand_a = m
        self.hand = np.clip(p, 0, 255).astype(np.uint8)
        self.plate = np.clip(p2 * m[..., None] + p * (1 - m[..., None]), 0, 255).astype(np.uint8)
        # мягкий стык подложки: размываем вдоль границы руки
        e = np.clip(1 - np.abs(S.fblur(m, 18) - 0.5) * 2, 0, 1)[..., None]
        self.plate = np.clip(self.plate * (1 - e) + S.fblur(self.plate.astype(np.float32), 14) * e, 0, 255).astype(np.uint8)
        self.hand_sprite = S.Sprite(np.dstack([self.hand, (m * 255).astype(np.uint8)])[520:1570, 0:720])
        self.hand_at = (0, 520, 720, 1050)


# ---------- город: d05 ----------
class City:
    def __init__(self, folder):
        a = load(folder, "d05-skyscraper")
        h, w = a.shape[:2]
        x0, x1, y0, yb = D05
        f = a.astype(np.float32)
        p = f.copy()
        L, R = x0 - 6, x1 + 8                             # края, где уже чистое небо
        n = R - L
        t = S.smooth((np.arange(n) + 0.5) / n)[None, :, None]
        sky = slice(y0 - 14, 1560)
        cl, cr = f[sky, L - 8:L].mean(1, keepdims=True), f[sky, R:R + 8].mean(1, keepdims=True)
        # цвет неба по высоте без облаков: медиана по строкам в окне
        def med(c):
            q = np.pad(c[:, 0], ((100, 100), (0, 0)), mode="edge")
            return np.stack([np.median(q[i:i + 201], 0) for i in range(len(c))])[:, None]
        rows = np.arange(h)[sky]
        k = np.searchsorted(rows, 1270)
        glow = f[sky, 382:389].mean(1, keepdims=True)         # небо у горизонта — просвет между башней и домами
        glow[np.searchsorted(rows, 1342):] = glow[np.searchsorted(rows, 1342)]
        glow = S.fblur(glow.repeat(20, 1), 10)[:, :1]
        ml_, mr_ = cl.copy(), cr.copy()
        ml_[k:], mr_[k:] = glow[k:] + (cl[k - 8:k].mean(0) - glow[k]), glow[k:] + (cr[k - 8:k].mean(0) - glow[k])
        base = med(ml_) * (1 - t) + med(mr_) * t
        p[sky, L:R] = base
        # облака и дома у краёв — зеркалом, к середине тают
        ml = f[sky][:, 2 * L - 1 - np.arange(L, R).clip(0, 2 * L - 1)]
        mr = f[sky][:, (2 * R - np.arange(L, R)).clip(0, w - 1)]
        d = np.arange(n, dtype=np.float32)[None, :]
        low = S.smooth((rows - 1285) / 30)[:, None]
        wl = np.clip(1 - d / 95, 0, 1) ** 0.8 * (1 - low) + low * (d < 92)
        wr = np.clip(1 - (n - d) / np.where(rows < 1000, 70, 34)[:, None], 0, 1) ** 0.8 * (1 - low) + low * ((n - d) < 52)
        p[sky, L:R] += (ml - p[sky, L:R]) * wl[..., None]
        p[sky, L:R] += (mr - p[sky, L:R]) * wr[..., None]
        # середина: полоса дальних домов с левого края, тише и ниже
        src = f[1300:1500, 386:480].copy()
        sky_ref = f[1300:1500, 382:389].mean(1, keepdims=True)
        sky_ref[42:] = sky_ref[42]
        bld = np.clip((sky_ref.mean(2) - src.mean(2) - 30) / 14, 0, 1)
        bld = np.maximum.accumulate(bld, 0)                   # дом сплошной вниз: светлые окна не дырявят его
        for k, (xx, dy, flip, s) in enumerate(((572, 34, True, 0.8), (655, 62, False, 0.8), (735, 26, True, 0.8))):
            A, B = (src[:, ::-1], bld[:, ::-1]) if flip else (src, bld)
            y = 1300 + dy
            n2 = min(1540 - y, len(A))
            m = (B[:n2] * s)[..., None]
            p[y:y + n2, xx:xx + 94] += (A[:n2] * 0.86 + 22 - p[y:y + n2, xx:xx + 94]) * m
        # деревья и скамейки перед костяшкой: всё, что не цвета слоновой кости
        box = (x0 - 10, 1455, x1 + 12, 1660)
        reg = f[box[1]:box[3], box[0]:box[2]]
        ref = np.array([205, 165, 125], np.float32)
        r, g, b = reg[..., 0], reg[..., 1], reg[..., 2]
        ivory = np.clip((r - 128) / 22, 0, 1) * np.clip((b - 78) / 16, 0, 1) * np.clip((g - 96) / 14, 0, 1)
        tree = 1 - ivory
        tree[1588 - box[1]:] = 1
        tree = np.asarray(Image.fromarray((tree * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0)), dtype=np.float32) / 255
        tree = np.clip((tree - 0.45) / 0.4, 0, 1)
        self.front, self.front_box = (tree, box)
        q = p[box[1]:box[3], box[0]:box[2]]
        # за деревьями: дымка домов, ниже — сами деревья
        haze = np.broadcast_to(np.linspace(0, 1, q.shape[0])[:, None, None], q.shape)
        behind = np.array([150, 104, 84], np.float32) * (1 - haze) + np.array([92, 66, 52], np.float32) * haze
        t2 = S.smooth((np.arange(1400, 1560) - 1400) / 160)[:, None, None]
        p[1400:1560, box[0]:box[2]] = p[1400:1560, box[0]:box[2]] * (1 - t2) + np.array([120, 84, 66], np.float32) * t2
        p[1560:box[3], box[0]:box[2]] = behind[1560 - box[1]:]
        q = p[box[1]:box[3], box[0]:box[2]]
        p[box[1]:box[3], box[0]:box[2]] = q * (1 - tree[..., None]) + reg * tree[..., None]
        self.plate = np.clip(p, 0, 255).astype(np.uint8)
        self.full = a
        # сама костяшка: контур — слоновая кость с мягким краем
        im = Image.new("L", (w * 2, h * 2), 0)
        dr = ImageDraw.Draw(im)
        dr.polygon([(486 * 2, 730 * 2), (860 * 2, 730 * 2), (877 * 2, 1610 * 2), (481 * 2, 1610 * 2)], fill=255)
        dr.rounded_rectangle([485 * 2, 672 * 2, 861 * 2, 900 * 2], 52 * 2, fill=255)
        al = np.asarray(im.resize((w, h), Image.LANCZOS))
        rgb = a.copy()
        fy = 1480                                         # нижняя часть закрыта деревьями: продолжаем цвет кости вниз
        col = S.fblur(f[fy - 30:fy, 470:890], 8).mean(0, keepdims=True)
        rgb[fy:1620, 470:890] = np.clip(col * np.linspace(1, 0.72, 140)[:, None, None], 0, 255)
        box2 = (478, 666, 882, 1600)
        self.giant = S.Sprite(np.dstack([rgb, al])[box2[1]:box2[3], box2[0]:box2[2]])
        self.giant_box = box2
