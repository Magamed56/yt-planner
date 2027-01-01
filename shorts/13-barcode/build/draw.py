#!/usr/bin/env python3
"""Всё, что в выпуске «Что видит сканер, когда ты покупаешь шоколадку?» рисуется кодом. Локально и бесплатно.

    python3 -I shorts/13-barcode/build/draw.py <ru|en>                    # все клипы → overlays/*-<язык>.mp4
    …/draw.py ru hook void                                                # только названные
    …/draw.py ru peek:<лист.jpg> ride 0 6 12 …                            # кадры одного клипа листом, без записи
    …/draw.py ru peek:<лист.jpg> ride step:6                              # каждый шестой кадр
    …/draw.py sounds                                                      # звуки → audio/sfx/bar-*.wav

Времена — build/times-<язык>-q.json (делает times.py из слов голоса); нет файла — черновые P ниже.
Картинки — c01 … c06b. Клипы 1080×1920, 24 к/с, без звука и без слов: в кадре только цифры и знаки. Отличие языков —
номер (RU — 13 цифр, EN — 12), монета и ценник, времена.

  hook    c01          вопрос: рука ведёт шоколадку к сканеру, луч ищет наклейку; на «видит» — «глаза сканера»
  beep    c01 → c01b   подносит; «пик» — вспышка, кольцо; рывок в окошко сканера → c02, красный зрачок озирается
  ride    c02 → c03    верхом на луче: полёт к наклейке и внутрь первой полоски
  bounce  c04          свет отскакивает от белого; чёрное глотает — полоска сглатывает, как горло
  signal  c04 → c03    «светло, темно» — по первым полоскам кода, под ними строится график яркости; потом весь код
  digits  c03          группы полосок падают и становятся цифрами
  void    темнота      глазами сканера: шоколад, орехи и монета рассыпаются на красной линии, остаётся номер
  memory  c05 → c05b   номер прыгает по полочкам, нужная загорается, выпрыгивает ценник
  friend  c06 → c06b   друг въезжает на ленте; линия по свитеру; отказ; лента увозит его; шоколадка-шторка → первый кадр
"""
import json
import math
import sys
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import barcode  # noqa: E402
from fx import core  # noqa: E402

W, H, FPS = core.W, core.H, core.FPS
EP = HERE.parent
SPARE = 8                            # запас кадров в конце клипа
RED = np.array([255, 46, 30], np.float32)
HOT = np.array([255, 190, 160], np.float32)
GOLD = core.YELLOW

# ---------- времена по умолчанию: секунды от начала своего клипа (настоящие — из times.py) ----------
P = {
    "hook": {"sec": 3.1, "see": 1.04},
    "beep": {"sec": 4.3, "beep": 2.0, "pik": 2.5, "rush": 2.95, "see": 3.75},
    "ride": {"sec": 2.0, "burst": 0.05},
    "bounce": {"sec": 3.4, "white": 0.1, "black": 2.0},
    "signal": {"sec": 2.4, "steps": [0.05, 0.5, 0.9, 1.3], "out": 1.65, "done": 2.3},
    "digits": {"sec": 3.4, "fall": 0.45, "last": 1.7, "count": 2.1},
    "void": {"sec": 3.9, "items": [[0.0, 0.55], [0.75, 1.15], [1.45, 2.0]], "number": 2.7},
    "memory": {"sec": 3.3, "go": 0.35, "found": 1.85, "tag": 2.05, "price": "$1.99"},
    "friend": {"sec": 5.5, "arrive": 0.55, "scan": 1.75, "deny": 2.6, "go": 4.4, "wipe": 4.75},
}
ORDER = list(P)
SIGN = {"ru": "₽", "en": "$"}


def fr(sec):
    return int(round(sec * FPS))


def e_io(x):
    return float(core.ease(x))


def e_out(x):
    return float(core.ease_out(x))


def e_in(x):
    return float(np.clip(x, 0, 1)) ** 2


def pop(x):
    return float(core.overshoot(x))


def span(f, a, b):
    """Доля пути кадра f между a и b, 0…1."""
    return float(np.clip((f - a) / max(b - a, 1e-6), 0, 1))


def pulse(f, at, up, hold, down):
    """0 → 1 за up кадров, держит hold, гаснет за down."""
    return e_io(span(f, at, at + up)) * (1 - e_io(span(f, at + up + hold, at + up + hold + down)))


# ---------- мелкие кисти; кадр — float32 H×W×3 (0…255) ----------
def done(a):
    return np.clip(a + 0.5, 0, 255).astype(np.uint8)


def box_of(x0, y0, x1, y1):
    x0, y0, x1, y1 = max(int(math.floor(x0)), 0), max(int(math.floor(y0)), 0), min(int(math.ceil(x1)), W), min(int(math.ceil(y1)), H)
    return (x0, y0, x1, y1) if x0 < x1 and y0 < y1 else None


def screen(a, mask, color, xy=(0, 0)):
    """Прибавляет свет «экраном» (не пересвечивает): mask float 0…1 по прямоугольнику с углом xy."""
    h, w = mask.shape
    part = a[xy[1]:xy[1] + h, xy[0]:xy[0] + w]
    m = mask[..., None]
    part += (1 - part / 255) * (np.asarray(color, np.float32) * m)
    return a


def paint(a, mask, color, xy=(0, 0)):
    """Обычная краска по прозрачности mask."""
    h, w = mask.shape
    part = a[xy[1]:xy[1] + h, xy[0]:xy[0] + w]
    part += (np.asarray(color, np.float32) - part) * mask[..., None]
    return a


def glow(a, x, y, r, color=RED, k=1.0, ry=None, paint_mode=False):
    """Мягкое пятно света: гаусс радиуса r (по вертикали ry)."""
    ry = ry or r
    b = box_of(x - 3 * r, y - 3 * ry, x + 3 * r, y + 3 * ry)
    if b is None or k <= 0.003:
        return a
    gx = np.exp(-((np.arange(b[0], b[2], dtype=np.float32) + 0.5 - x) ** 2) / (2 * r * r))
    gy = np.exp(-((np.arange(b[1], b[3], dtype=np.float32) + 0.5 - y) ** 2) / (2 * ry * ry))[:, None]
    return (paint if paint_mode else screen)(a, np.minimum(gy * gx * k, 1), color, b[:2])


def glow_on(a, x, y, r, color, k, ry, paper):
    """Пятно света, которое видно там, где есть чему отражать: paper — маска белой бумаги 0…1."""
    b = box_of(x - 3 * r, y - 3 * ry, x + 3 * r, y + 3 * ry)
    if b is None or k <= 0.003:
        return a
    gx = np.exp(-((np.arange(b[0], b[2], dtype=np.float32) + 0.5 - x) ** 2) / (2 * r * r))
    gy = np.exp(-((np.arange(b[1], b[3], dtype=np.float32) + 0.5 - y) ** 2) / (2 * ry * ry))[:, None]
    return screen(a, np.minimum(gy * gx * k, 1) * (0.14 + 0.86 * paper[b[1]:b[3], b[0]:b[2]]), color, b[:2])


def ring(a, x, y, r, w, color, k):
    """Кольцо со свечением."""
    if k <= 0.01 or r < 1:
        return a
    b = box_of(x - r - 5 * w, y - r - 5 * w, x + r + 5 * w, y + r + 5 * w)
    if b is None:
        return a
    d = np.abs(np.hypot(np.arange(b[0], b[2], dtype=np.float32) - x, (np.arange(b[1], b[3], dtype=np.float32) - y)[:, None]) - r)
    return screen(a, np.minimum(np.clip(w / 2 + 1 - d, 0, 1) + 0.55 * np.exp(-d / (1.6 * w)), 1) * k, color, b[:2])


def line(a, p, q, w, color, k=1.0, halo=3.0, core_color=(255, 235, 225)):
    """Луч: яркая нитка толщиной w с ореолом."""
    pad = w * halo * 5
    b = box_of(min(p[0], q[0]) - pad, min(p[1], q[1]) - pad, max(p[0], q[0]) + pad, max(p[1], q[1]) + pad)
    if b is None or k <= 0.01:
        return a
    xs = np.arange(b[0], b[2], dtype=np.float32) - p[0]
    ys = (np.arange(b[1], b[3], dtype=np.float32) - p[1])[:, None]
    dx, dy = q[0] - p[0], q[1] - p[1]
    t = np.clip((xs * dx + ys * dy) / max(dx * dx + dy * dy, 1e-6), 0, 1)
    d = np.hypot(xs - t * dx, ys - t * dy)
    screen(a, np.exp(-d / (w * halo)) * 0.85 * k, color, b[:2])
    return paint(a, np.clip(w / 2 + 0.7 - d, 0, 1) * k, core_color, b[:2])


def poly_mask(points, blur=0.0, box=(0, 0, W, H), s=2):
    """Маска многоугольника 0…1 по прямоугольнику box (внутри кадра)."""
    box = tuple(int(v) for v in box)
    w, h = box[2] - box[0], box[3] - box[1]
    im = Image.new("L", (w * s, h * s), 0)
    ImageDraw.Draw(im).polygon([((x - box[0]) * s, (y - box[1]) * s) for x, y in points], fill=255)
    im = im.resize((w, h), Image.BOX)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(im, np.float32) / 255


def put(a, layer, x, y, k=1.0, scale=1.0, angle=0.0):
    """Слой RGBA (uint8) центром в (x, y): поворот, масштаб, непрозрачность k."""
    im = layer if isinstance(layer, Image.Image) else Image.fromarray(layer, "RGBA")
    if scale != 1.0:
        im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.BICUBIC if scale > 1 else Image.LANCZOS)
    if angle:
        im = im.rotate(angle, Image.BICUBIC, expand=True)
    x0, y0 = x - im.width / 2, y - im.height / 2
    b = box_of(round(x0), round(y0), round(x0) + im.width, round(y0) + im.height)
    if b is None or k <= 0.003:
        return a
    p = np.asarray(im, np.float32)[b[1] - round(y0):b[3] - round(y0), b[0] - round(x0):b[2] - round(x0)]
    m = p[..., 3:] / 255 * k
    part = a[b[1]:b[3], b[0]:b[2]]
    part += (p[..., :3] - part) * m
    return a


def hblur(a, n):
    """Смаз вдоль горизонтали на n пикселей (float32, любое число каналов)."""
    n = int(n)
    if n < 2:
        return a
    l, r = n // 2, n - n // 2
    p = np.pad(a, ((0, 0), (l + 1, r), (0, 0)), mode="edge")
    c = np.cumsum(p, axis=1, dtype=np.float64)
    return ((c[:, n:] - c[:, :-n])[:, :a.shape[1]] / n).astype(np.float32)


def fblur(a, sigma):
    """Гаусс для float-массива H×W: три прохода средним окном (PIL размывает только 8 бит)."""
    n = max(2, int(round(sigma * 1.9)))
    b = a[..., None].astype(np.float32)
    for _ in range(3):
        b = hblur(b, n)
    b = b.transpose(1, 0, 2)
    for _ in range(3):
        b = hblur(b, n)
    return b.transpose(1, 0, 2)[..., 0]


def view(img, cx, cy, z, size=(W, H)):
    """Окно камеры из картинки PIL: центр (cx, cy), увеличение z ≥ 1; за край не выходит → float32."""
    w, h = size[0] / z, size[1] / z
    x0, y0 = min(max(cx - w / 2, 0), img.width - w), min(max(cy - h / 2, 0), img.height - h)
    return np.asarray(img.resize(size, Image.BICUBIC, box=(x0, y0, x0 + w, y0 + h)), np.float32).copy()


def push(img, cams):
    """Средний кадр по нескольким положениям камеры — смаз на быстром наезде.

    Чем длиннее путь точек на краю кадра, тем больше выборок: при редких на лице и ткани видна рябь."""
    if len(cams) < 2:
        return view(img, *cams[0])
    path = abs(cams[-1][2] / cams[0][2] - 1) * 1100
    n = int(min(max(path / 5, len(cams)), 56))
    half = n > 14                                                 # кадр всё равно размыт — хватает половинного размера
    size = (W // 2, H // 2) if half else (W, H)
    src = img.resize((img.width // 2, img.height // 2), Image.BOX) if half and max(c[2] for c in cams) < 2.2 else img
    at = np.linspace(0, len(cams) - 1, n)
    acc = np.zeros((size[1], size[0], 3), np.float32)
    for t in at:
        i = min(int(t), len(cams) - 2)
        cx, cy, z = (p + (q - p) * (t - i) for p, q in zip(cams[i], cams[i + 1]))
        w, h = W / z, H / z
        x0, y0 = min(max(cx - w / 2, 0), img.width - w), min(max(cy - h / 2, 0), img.height - h)
        k = src.width / img.width
        acc += np.asarray(src.resize(size, Image.BILINEAR, box=(x0 * k, y0 * k, (x0 + w) * k, (y0 + h) * k)), np.float32)
    acc /= n
    if not half:
        return acc
    return np.asarray(Image.fromarray(done(acc)).resize((W, H), Image.BICUBIC), np.float32).copy()


def cam_path(f, keys):
    return core.camera_at(keys, f)


class Dust:
    """Пылинки в тёплом воздухе магазина: положение — функция времени, поэтому клипы стыкуются без скачка."""

    def __init__(self, n=46, seed=5, box=(0, 560, W, 1500), color=(255, 205, 140)):
        r = np.random.default_rng(seed)
        self.p = [(r.uniform(box[0], box[2]), r.uniform(box[1], box[3]), r.uniform(-16, 16), r.uniform(-26, -8), r.uniform(1.6, 4.2),
                   r.uniform(0.12, 0.4), r.uniform(0, 6.28), r.uniform(0.5, 1.3)) for _ in range(n)]
        self.box, self.color = box, color

    def draw(self, a, t, k=1.0):
        x0, y0, x1, y1 = self.box
        for x, y, vx, vy, r, op, ph, sp in self.p:
            px = x0 + (x + vx * t + 9 * math.sin(sp * t + ph) - x0) % (x1 - x0)
            py = y0 + (y + vy * t - y0) % (y1 - y0)
            edge = min((py - y0) / 60, (y1 - py) / 60, 1)
            glow(a, px, py, r, self.color, op * k * max(edge, 0) * (0.6 + 0.4 * math.sin(1.7 * sp * t + ph)))
        return a


DUST = Dust()


# ---------- картинки ----------
def pic(name):
    return Image.open(EP / "frames" / f"{name}.png").convert("RGB")


PAD = 130                            # на столько опущен кадр с героем: волосы не лезут под заголовок
LABEL1, LABEL2 = (619, 1121, 711, 1191, 0.0), (724, 1121, 790, 1194, -3.0)     # наклейка на c01 и c01b: прямоугольник и перекос
SCAN = (836, 1142 + PAD)             # окошко сканера на c01/c01b (уже со сдвигом)


def lower(im, pad=PAD, strip=230):
    """Опускает картинку на pad: верхняя полоса пустой стены растягивается, низ уходит за кадр."""
    out = Image.new("RGB", im.size)
    out.paste(im.crop((0, 0, im.width, strip)).resize((im.width, strip + pad), Image.BICUBIC), (0, 0))
    out.paste(im.crop((0, strip, im.width, im.height - pad)), (0, strip + pad))
    return out


def stamp(im, rect, mods):
    """Настоящие полоски вместо нарисованных нейросетью: маленькая наклейка на шоколадке в руке."""
    a = np.asarray(im, np.float32).copy()
    x0, y0, x1, y1, skew = rect
    w, h = x1 - x0, y1 - y0
    s = 8                                                        # рисуем крупно и усредняем — честный мелкий код
    big = np.full((h * s, w * s), 0.0, np.float32)
    q = 6 / barcode.N                                            # светлые поля по краям
    u = (np.arange(w * s) + 0.5) / (w * s) * (1 + 2 * q) - q
    idx = np.floor(u * barcode.N).astype(int)
    row = np.where((idx >= 0) & (idx < barcode.N), mods[np.clip(idx, 0, barcode.N - 1)], 0)
    big[int(h * s * 0.1):int(h * s * 0.9)] = row
    small = np.asarray(Image.fromarray((big * 255).astype(np.uint8)).resize((w, h), Image.BOX), np.float32) / 255
    paper = np.array([232, 214, 200], np.float32)
    lab = paper + (np.array([38, 28, 34], np.float32) - paper) * np.clip(small[..., None] * 1.25 - 0.1, 0, 1)
    for i in range(w):                                           # лёгкий перекос по высоте — как лежит обёртка
        dy = round(skew * i / w)
        a[y0 + dy:y1 + dy, x0 + i] = lab[:, i]
    edge = np.asarray(Image.fromarray(done(a)).crop((x0 - 4, y0 - 6, x1 + 4, y1 + 6)).filter(ImageFilter.GaussianBlur(0.5)))
    out = Image.fromarray(done(a))
    out.paste(Image.fromarray(edge), (x0 - 4, y0 - 6))
    return out


class Pics:
    def __init__(self, lang):
        self.lang = lang
        self.code = barcode.CODES[lang]
        self.mods = barcode.modules(self.code)

    @property
    @lru_cache(None)
    def hold(self):
        return lower(stamp(pic("c01-hold"), LABEL1, self.mods))

    @property
    @lru_cache(None)
    def beep(self):
        return lower(stamp(pic("c01b-beep"), LABEL2, self.mods))

    @property
    @lru_cache(None)
    def window(self):
        """c02: всё, кроме окошка, в полутьме; низ (кисти и рукава) уходит в темноту."""
        a = np.asarray(pic("c02-window"), np.float32).copy()
        xs, ys = np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32)[:, None]
        d = (np.abs((xs - 541) / 448) ** 3 + np.abs((ys - 812) / 262) ** 3) ** (1 / 3)
        k = 0.3 + 0.7 * core.ease((1.12 - d) / 0.2)
        a *= 1 - 0.9 * np.exp(-((xs - 541) / 150) ** 2 - ((ys - 855) / 120) ** 2)[..., None]       # свой огонёк нарисуем сами
        k = k * (1 - 0.72 * core.ease((ys - 1060) / 260))
        return Image.fromarray(done(a * np.broadcast_to(k, (H, W))[..., None]))

    @property
    @lru_cache(None)
    def wrapper(self):
        """c03 без наклейки: синяя бумага затянута на её место (верх и низ сшиты, сверху — родная фактура)."""
        a = np.asarray(pic("c03-label"), np.float32).copy()
        x0, x1, y0, y1 = 36, 1044, 890, 1452
        top, bot = a[y0 - 26:y0, x0:x1].mean(0), a[y1:y1 + 26, x0:x1].mean(0)
        t = core.ease((np.arange(y1 - y0, dtype=np.float32) + 0.5) / (y1 - y0))[:, None, None]
        fill = top + (bot - top) * t
        ref = pic("c03-label").crop((x0, 320, x1, 320 + y1 - y0))
        tex = np.asarray(ref, np.float32) - np.asarray(ref.filter(ImageFilter.GaussianBlur(14)), np.float32)
        m = np.ones((y1 - y0, x1 - x0), np.float32)
        m[:, :14] *= np.linspace(0, 1, 14)
        m[:, -14:] *= np.linspace(1, 0, 14)
        a[y0:y1, x0:x1] += (fill + tex - a[y0:y1, x0:x1]) * m[..., None]
        return Image.fromarray(done(a))

    @property
    @lru_cache(None)
    def ground(self):
        """Обёртка с наклейкой на новом месте (LY0…LY1), полосок ещё нет."""
        a = np.asarray(self.wrapper, np.float32).copy()
        sh = poly_mask([(LX0 - 2, LY0 + 4), (LX1 + 4, LY0 + 4), (LX1 + 4, LY1 + 10), (LX0 - 2, LY1 + 10)], 7)
        a *= 1 - 0.38 * sh[..., None]
        lab = np.asarray(pic("c03-label").crop((58, 912, 1022, 1426)).resize((LX1 - LX0, LY1 - LY0), Image.LANCZOS), np.float32)
        a[LY0:LY1, LX0:LX1] = lab
        return Image.fromarray(done(a))

    @property
    @lru_cache(None)
    def stripes(self):
        return pic("c04-stripes")

    @property
    @lru_cache(None)
    def paper(self):
        """Плитка фактуры бумаги с c04 (отклонение от средней яркости) и такая же — чёрной краски."""
        a = np.asarray(self.stripes, np.float32).mean(2)
        out = []
        for x0, x1 in ((6, 294), (330, 746)):
            t = a[200:900, x0:x1]
            t = t - fblur(t, 40)
            t = np.hstack([t, t[:, ::-1]])
            out.append(Image.fromarray(np.vstack([t, t[::-1]])))
        return out

    @property
    @lru_cache(None)
    def memory(self):
        return pic("c05-memory")

    @property
    @lru_cache(None)
    def found(self):
        return pic("c05b-found")


# ---------- мир наклейки: камера от целой обёртки (z = 1) до одной полоски (z = 57) ----------
LX0, LX1, LY0, LY1 = 56, 1024, 640, 1110         # наклейка в «мире» обёртки
MX, MW = 160.0, 8.0                              # первый модуль кода и ширина модуля, px мира
BY0, BY1 = LY0 + 46, LY1 - 46                    # полоски по высоте
MACRO = (MX + MW / 2, 875.0, 57.5)               # камера, при которой первая полоска — в точности c04
PANEL = (48, 1150, 1032, 1486)                   # стекло с графиком яркости
HI, LO = 1206, 1430                              # «светло» и «темно» на графике


def label_view(pics, cx, cy, z, fade=None, bars=1.0):
    """Кадр мира наклейки. Полоски считаются заново под каждое увеличение — край всегда чёткий.
    fade — прозрачность каждого из 95 модулей (полоски, ставшие цифрами, выцветают)."""
    ground = pics.ground
    w, h = W / z, H / z
    x0, y0 = cx - w / 2, cy - h / 2
    if z > 1.001 and (x0 < 0 or y0 < 0 or x0 + w > W or y0 + h > H):
        x0, y0 = min(max(x0, 0), W - w), min(max(y0, 0), H - h)
    elif z <= 1.001:
        x0 = y0 = 0
        z = 1.0
    a = np.asarray(ground if z == 1.0 else ground.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + w, y0 + h)), np.float32).copy()
    # покрытие полосками по x: доля чёрного в каждом столбце экрана
    edges = x0 + np.arange(W + 1, dtype=np.float64) / z
    f = pics.mods if fade is None else pics.mods * fade
    cum = np.concatenate([[0], np.cumsum(f)]) * MW
    at = np.interp(edges, MX + MW * np.arange(barcode.N + 1), cum)
    row = (np.diff(at) * z).astype(np.float32)
    ys = y0 + (np.arange(H, dtype=np.float32) + 0.5) / z
    col = np.clip((ys - BY0) * z + 0.5, 0, 1) * np.clip((BY1 - ys) * z + 0.5, 0, 1)
    ink = row[None, :] * col[:, None] * bars
    k = min(max((z - 5) / 14, 0), 1)
    if k > 0:                                                    # вблизи видны волокна бумаги и краски (с c04)
        for tile, where, gain in ((pics.paper[0], 1 - ink, 1.0), (pics.paper[1], ink, 1.0)):
            s = z / MACRO[2]
            tw, th = max(8, round(tile.width * s)), max(8, round(tile.height * s))
            t = np.asarray(tile.resize((tw, th), Image.BICUBIC), np.float32)
            xi, yi = (np.arange(W) + int(x0 * z)) % tw, (np.arange(H) + int(y0 * z)) % th
            if gain and where is ink:
                fib_b = t[np.ix_(yi, xi)]
            else:
                fib_w = t[np.ix_(yi, xi)]
        a += (fib_w * k)[..., None] * (1 - ink)[..., None]
        dark = 16 + fib_b * k
    else:
        dark = np.full((H, W), 20, np.float32)
    a += (dark[..., None] - a) * ink[..., None]
    return a, (x0, y0, z)


@lru_cache(None)
def glyph(ch, size, color=(255, 255, 255)):
    return Image.fromarray(core.text(ch, size, fill=color, stroke=size * 0.05), "RGBA")


def digit_at(a, ch, x, y, size, color=(255, 255, 255), k=1.0, glowing=0.5, scale=1.0, gcolor=RED):
    if glowing:
        glow(a, x, y, size * 0.5 * scale, gcolor, glowing * k)
    return put(a, glyph(ch, size, color), x, y, k, scale)


def panel(a, k=1.0):
    """Тёмное стекло под кодом — на нём рисуется сигнал датчика."""
    x0, y0, x1, y1 = PANEL
    m = Image.new("L", ((x1 - x0) * 2, (y1 - y0) * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, m.width - 1, m.height - 1], 56, fill=255)
    m = np.asarray(m.resize((x1 - x0, y1 - y0), Image.BOX), np.float32) / 255
    paint(a, m * 0.86 * k, (12, 12, 24), (x0, y0))
    for y in (HI, LO):                                           # две бледные линейки: светло и темно
        a[y:y + 2, x0 + 30:x1 - 30] += (np.array([90, 90, 120], np.float32) - a[y:y + 2, x0 + 30:x1 - 30]) * 0.45 * k
    return a


def wide_row(code, even=0.0, y=1318.0):
    """Места цифр: even = 0 — под своими полосками, 1 — ровной строкой на всю ширину. [(знак, x, y, кегль)]"""
    n = len(code)
    out = []
    step = 940 / n
    for i, (c, a, b) in enumerate(barcode.groups(code)):
        x = MX - 44 if a is None else MX + MW * (a + b) / 2
        out.append((c, x + (540 + (i - (n - 1) / 2) * step - x) * even, y, 84 + (min(112, step * 1.5) - 84) * even))
    return out


# ---------- 1. Вопрос ----------
ARM = (226, 1066 + PAD, 764, 1262 + PAD)         # рука с шоколадкой на c01 (жёстко), вокруг — мягкий край


@lru_cache(None)
def arm_field():
    """Поле сдвига: 1 на кисти и шоколадке, плавно к нулю на рукаве и куртке."""
    x0, y0, x1, y1 = ARM
    xs, ys = np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32)
    fx = core.ease((xs - (x0 - 150)) / 150) * core.ease(((x1 + 66) - xs) / 66)
    fy = core.ease((ys - (y0 - 100)) / 100) * core.ease(((y1 + 110) - ys) / 110)
    return fx.astype(np.float32), fy.astype(np.float32)


@lru_cache(None)
def head_field():
    """Мягкая маска головы c01: герой чуть наклоняется к сканеру."""
    return core.soft_mask((H, W), ellipses=[(522, 590 + PAD, 250, 250)], blur=46)


def warp(src, box, sx, sy):
    """Берёт из src пиксели по координатам (sx, sy) для прямоугольника box (линейно)."""
    x = np.clip(sx, 0, W - 1.001)
    y = np.clip(sy, 0, H - 1.001)
    xi, yi = x.astype(np.int32), y.astype(np.int32)
    fx, fy = (x - xi)[..., None], (y - yi)[..., None]
    p = src[yi, xi] * (1 - fx) + src[yi, xi + 1] * fx
    q = src[yi + 1, xi] * (1 - fx) + src[yi + 1, xi + 1] * fx
    return p * (1 - fy) + q * fy


def hold_pose(pics, dx, lean):
    """c01: рука с шоколадкой сдвинута к сканеру на dx, голова наклонена на lean градусов."""
    src = pics_float(pics, "hold")
    a = src.copy()
    if abs(lean) > 0.01:
        x0, y0, x1, y1 = 190, 250 + PAD, 840, 900 + PAD
        m = head_field()[y0:y1, x0:x1]
        xs, ys = np.meshgrid(np.arange(x0, x1, dtype=np.float32), np.arange(y0, y1, dtype=np.float32))
        an = math.radians(-lean) * m
        px, py = 560.0, 850.0 + PAD                               # ось — шея
        co, si = np.cos(an), np.sin(an)
        a[y0:y1, x0:x1] = warp(src, None, px + (xs - px) * co - (ys - py) * si, py + (xs - px) * si + (ys - py) * co)
    if abs(dx) > 0.01:
        fx, fy = arm_field()
        x0, y0, x1, y1 = ARM[0] - 160, ARM[1] - 104, ARM[2] + 70, ARM[3] + 114
        d = fy[y0:y1, None] * fx[None, x0:x1] * dx
        xs, ys = np.meshgrid(np.arange(x0, x1, dtype=np.float32), np.arange(y0, y1, dtype=np.float32))
        a[y0:y1, x0:x1] = warp(a.copy(), None, xs - d, ys)
    return a


_FLOATS = {}


def pics_float(pics, name):
    key = (pics.lang, name)
    if key not in _FLOATS:
        _FLOATS[key] = np.asarray(getattr(pics, name), np.float32)
    return _FLOATS[key]


def beam(a, rect, t, k, left, right, sweep=1.0):
    """Луч из окошка сканера: красный веер до шоколадки и яркая черта, бегущая по наклейке вверх-вниз."""
    if k <= 0:
        return a
    x0, y0, x1, y1 = rect
    cy, amp = (y0 + y1) / 2, (y1 - y0) * 0.36 * sweep
    y = cy + amp * math.sin(t * 9.0)
    b = tuple(int(v) for v in (left - 20, y0 - 60, SCAN[0] + 20, y1 + 60))
    fan = poly_mask([(SCAN[0], SCAN[1] - 7), (SCAN[0], SCAN[1] + 7), (left, y + 26), (left, y - 26)], 5, b, 1)
    fall = np.clip((np.arange(b[0], b[2], dtype=np.float32) - left) / (SCAN[0] - left), 0, 1) * 0.5 + 0.22
    screen(a, fan * fall * k, RED, b[:2])
    flick = 0.9 + 0.1 * math.sin(t * 61)
    line(a, (right, SCAN[1] + (y - SCAN[1]) * 0.55), (SCAN[0] - 4, SCAN[1]), 2, RED, 0.5 * k * flick, 4)
    line(a, (left, y), (right, y), 2.5, RED, 0.45 * k * flick, 3, (255, 120, 100))                 # по синей обёртке — тускло
    line(a, (x0, y), (x1, y), 4, RED, k * flick, 4)                                                # по наклейке — ярко
    glow(a, SCAN[0], SCAN[1], 26, RED, 0.9 * k * flick, 34)
    return a


def hook(pics, p):
    n = fr(p["sec"])
    see = fr(p["see"])
    bars = pics_float(pics, "hold")

    def draw(f):
        t = f / FPS
        rest = n - 4 - see
        dx = core.track([(0, 0.0), (see, 34.0), (see + rest * 0.38, 2.0, "in_out"), (see + rest * 0.72, 44.0, "in_out"), (n - 4, 14.0, "in_out")], f)
        lean = core.track([(0, 0.0), (see, 1.5), (see + rest * 0.38, -0.6, "in_out"), (see + rest * 0.72, 1.8, "in_out"), (n - 4, 0.5, "in_out")], f)
        a = hold_pose(pics, dx, lean)
        DUST.draw(a, t)
        k = e_io(span(f, 2, 8)) * (1 if f > 9 or f % 2 else 0.4)
        rect = (LABEL1[0] + dx, LABEL1[1] + PAD, LABEL1[2] + dx, LABEL1[3] + PAD)
        v = pulse(f, see - 2, 3, 9, 6)                            # «глаза сканера»: мир гаснет, видны только полоски
        if rest > 50:
            v = max(v, pulse(f, int(see + rest * 0.72) - 2, 3, 6, 6))
        if v > 0:
            a *= 1 - 0.86 * v
            a[..., 0] += 9 * v
            x0, y0, x1, y1 = (int(round(c)) for c in rect)
            lab = bars[LABEL1[1] + PAD:LABEL1[3] + PAD, LABEL1[0]:LABEL1[2]]
            lum = np.clip((lab.mean(2) - 60) / 130, 0, 1)
            a[y0:y1, x0:x1] += (lum[..., None] * np.array([255, 70, 48], np.float32) - a[y0:y1, x0:x1]) * v
            glow(a, (x0 + x1) / 2, (y0 + y1) / 2, 120, RED, 0.55 * v, 95)
        beam(a, rect, t, k, 505 + dx, 750 + dx)
        return done(a)
    return n, draw


# ---------- 2. Пик! ----------
def beep(pics, p):
    n = fr(p["sec"])
    hit, pik, rush, see = (fr(p[k]) for k in ("beep", "pik", "rush", "see"))
    land = rush + 9                                               # кадр, где окошко сканера уже во весь экран
    window = pics.window

    def draw(f):
        t = f / FPS
        if f < land:
            if f < hit:
                dx = core.track([(0, 14.0), (hit, 58.0, "in_out")], f)
                a = hold_pose(pics, dx, core.track([(0, 0.5), (hit, 1.8)], f))
                rect, left, right = (LABEL1[0] + dx, LABEL1[1] + PAD, LABEL1[2] + dx, LABEL1[3] + PAD), 505 + dx, 750 + dx
            else:
                a = pics_float(pics, "beep").copy()
                rect, left, right = (LABEL2[0], LABEL2[1] + PAD, LABEL2[2], LABEL2[3] + PAD), 640, 812
            DUST.draw(a, 3.0 + min(t, hit / FPS) + max(t - hit / FPS, 0) * 0.15)       # после «пик» время почти стоит
            fast = 1 + 0.9 * span(f, 0, hit)
            beam(a, rect, 3.0 + t * fast, 1.0 if f < hit + 14 else 0.55, left, right, 1.0 if f < hit else 0.12)
            cx, cy = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
            for at, big in ((hit, 1.0), (pik, 0.75)):
                age = f - at
                if 0 <= age < 16:
                    glow(a, cx, cy, 90 + 260 * big * e_out(age / 9), HOT if age < 3 else RED, big * (1 - age / 16))
                    ring(a, cx, cy, 30 + 330 * big * e_out(age / 15), 9 * (1 - age / 20), (255, 120, 90), big * (1 - age / 16))
            if hit - 1 <= f <= hit + 1:                           # смена позы спрятана во вспышке
                a += (255 - a) * (0.35, 0.62, 0.3)[f - hit + 1] * np.array([1, 0.62, 0.55], np.float32)
            im = Image.fromarray(done(a))
            keys = [(0, 540, 960, 1.0), (hit, 590, 1010, 1.1, "in_out"), (rush, 600, 1030, 1.14, "linear"), (land, SCAN[0] + 4, SCAN[1] - 4, 11.0, "in")]
            cams = [cam_path(f + d, keys) for d in ((0,) if f < rush + 1 else np.linspace(0, 0.7, 9))]
            a = push(im, cams)
            dark = 0.8 * e_io(span(f, rush + 4, land))
            return done(a * (1 - dark))
        q = f - land
        z = 1.24 + 0.16 * e_out(q / 12) + 0.06 * q / max(n - land, 1)
        a = np.asarray(window.resize((W, H), Image.BICUBIC, box=(540 - 540 / z, 855 - 985 / z, 540 + 540 / z, 855 + 935 / z)), np.float32).copy()
        a *= 0.25 + 0.75 * e_io(q / 5)
        eye(a, f, see, land, z)
        return done(a)
    return n, draw


def eye(a, f, see, land, z, burst=0.0):
    """Красный огонёк в глубине стекла: озирается, как зрачок, и смотрит прямо на нас."""
    gx = core.track([(land + 3, 0.0), (land + 8, -150.0, "in_out"), (land + 13, -150.0), (land + 18, 140.0, "in_out"), (max(see, land + 20), 140.0),
                     (max(see, land + 20) + 5, 0.0, "overshoot")], f)
    x, y = 540 + gx * z / 1.3, 985
    b = 0.75 + 0.25 * math.sin(f * 0.8)
    glow(a, x, y, 210 + 60 * burst, RED, 0.35 * b + 0.3 * burst, 90)
    glow(a, x, y, 62, RED, 0.9 * b)
    glow(a, x, y, 24, HOT, 0.95)
    for k in (-1, 1):                                             # отражения внутри стекла
        glow(a, x + k * 96 - gx * 0.35, y, 20, RED, 0.28 * b, 34)
    return a


# ---------- 3. Верхом на луче ----------
def ride(pics, p):
    n = fr(p["sec"])
    b0 = fr(p["burst"])
    fly, dive = b0 + 7, n - 9                                     # старт полёта · нырок в полоску
    blurred = pics.hold.resize((270, 480), Image.BOX).filter(ImageFilter.GaussianBlur(16)).resize((W, H), Image.BICUBIC)
    back = np.asarray(blurred, np.float32) * np.array([0.34, 0.2, 0.2], np.float32)
    wide, _ = label_view(pics, 540, 960, 1.0)
    sheet = np.dstack([done(wide), np.full((H, W), 255, np.uint8)])
    m = Image.new("L", (W * 2, H * 2), 0)
    ImageDraw.Draw(m).rounded_rectangle([8, 10, W * 2 - 9, H * 2 - 11], 30, fill=255)
    sheet[..., 3] = np.asarray(m.resize((W, H), Image.BOX))
    sheet = Image.fromarray(sheet, "RGBA")
    mips = {1.0: sheet, 0.5: sheet.resize((W // 2, H // 2), Image.LANCZOS), 0.25: sheet.resize((W // 4, H // 4), Image.LANCZOS)}
    rng = np.random.default_rng(3)
    streaks = [(rng.uniform(0, 2 * math.pi), rng.uniform(0, 1), rng.uniform(0.8, 1.5), rng.uniform(2, 5), rng.choice(3)) for _ in range(64)]
    window = pics.window

    def path(f):
        u = span(f, fly, dive)
        s = 1 / (1 + 13 * (1 - u) ** 1.35)                        # как летящая навстречу вещь: сперва точка, потом разом во весь кадр
        sway = (1 - u) * math.sin(u * 7.5)
        return s, 540 + 190 * sway, 900 + 120 * (1 - u) * math.cos(u * 6), -16 * sway * (1 - u * 0.4)

    def draw(f):
        if f < fly:                                               # луч вырывается из стекла и заливает кадр
            z = 1.46 + 0.1 * span(f, 0, fly)
            a = np.asarray(window.resize((W, H), Image.BICUBIC, box=(540 - 540 / z, 855 - 985 / z, 540 + 540 / z, 855 + 935 / z)), np.float32).copy()
            g = span(f, b0, fly - 1)
            eye(a, f, -99, -99, z, g)
            if f >= b0:
                hgt = 5 + 1500 * g ** 2.6
                line(a, (540 - 560 * e_out(g * 2), 985), (540 + 560 * e_out(g * 2), 985), 6 + 10 * g, RED, 1.0, 4)
                glow(a, 540, 985, 900, RED, 1.25 * g, hgt)
                glow(a, 540, 985, 520, HOT, g ** 2, hgt * 0.5)
            return done(a)
        if f >= dive:                                             # внутрь первой полоски
            cams = []
            for d in np.linspace(0, 0.75, 9):
                u = span(f + d, dive, n - 1) ** 1.25
                z = math.exp(math.log(MACRO[2]) * u)
                tau = (1 / z - 1) / (1 / MACRO[2] - 1)
                cams.append((540 + (MACRO[0] - 540) * tau, 960 + (MACRO[1] - 960) * tau, z))
            if f >= n - 1:
                cams = cams[:1]
            a = sum(label_view(pics, *c)[0] for c in cams) / len(cams)
            k = 1 - span(f, dive, n - 2)
            x0, y0, z = cams[0][0] - 540 / cams[0][2], cams[0][1] - 960 / cams[0][2], cams[0][2]
            yl = (875 - y0) * z
            line(a, (-40, yl), (W + 40, yl), 6 + 4 * (1 - k), RED, 0.9 * k + 0.1, 5)
            return done(a * (1 - 0.0 * k))
        s, x, y, ang = path(f)
        u = span(f, fly, dive)
        a = back.copy()
        sp = f - fly
        for th, ph, v, w, c in streaks:                           # штрихи света несутся мимо
            r = ((ph + sp * 0.055 * v) % 1.0)
            r0, r1 = 1500 * r ** 2.1 + 30, 1500 * (r + 0.05 + 0.06 * u) ** 2.1 + 40
            col = ((255, 60, 40), (255, 150, 90), (255, 225, 190))[c]
            co, si = math.cos(th), math.sin(th)
            line(a, (x + r0 * co, y + r0 * si), (x + r1 * co, y + r1 * si), w * (0.5 + r), col, 0.75 * min(r * 3, 1) * (1 - 0.6 * u), 2.2, col)
        # обёртка с кодом
        lev = 1.0 if s > 0.5 else 0.5 if s > 0.25 else 0.25
        # середина наклейки (540, 875) — в точке прицела (x, y)
        co, si = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        offx, offy = 0.0, (960 - 875) * s
        gl = glow(a, x, y, 560 * s + 60, (255, 90, 60), 0.5 * (1 - u))
        gl = put(a, mips[lev], x + offx * co + offy * si, y - offx * si + offy * co, 1.0, s / lev, ang)
        # луч-дорожка под нами: широкая у камеры, сходится на наклейке
        half, far = 330, 300 * s
        yl = y
        box = (0, max(int(yl) - 10, 0), W, H)
        if box[1] < H - 4:
            m1 = poly_mask([(540 - half, H + 40), (540 + half, H + 40), (x + far, yl), (x - far, yl)], 3, box, 1)
            ys = np.arange(box[1], H, dtype=np.float32)
            depth = np.clip((ys - yl) / max(H - yl, 1), 0.001, 1)
            dash = 0.55 + 0.45 * np.sin(2 * math.pi * (1.6 / (depth + 0.12) + sp * 0.34))
            fade = (1 - u) ** 0.9
            screen(a, m1 * ((0.22 + 0.5 * dash) * (0.35 + 0.65 * depth))[:, None] * fade, RED, (0, box[1]))
            for sd in (-1, 1):
                line(a, (540 + sd * half, H + 20), (x + sd * far, yl), 5, RED, 0.95 * fade, 3)
        line(a, (x - 452 * s * co, yl + 452 * s * si), (x + 452 * s * co, yl - 452 * s * si), max(2.5, 6 * s), RED, 0.95, 4)
        fl = 1 - span(f, fly, fly + 5)
        if fl > 0:
            a += (np.array([255, 120, 90], np.float32) - a) * 0.9 * fl ** 1.3
        return done(a)
    return n, draw


# ---------- 4. Белое отражает, чёрное глотает ----------
def bounce(pics, p):
    n = fr(p["sec"])
    white, black = fr(p["white"]), fr(p["black"])
    src = np.asarray(pics.stripes, np.float32)
    hits_w = list(range(white + 7, black - 1, 6)) or [white + 7]
    gulp = fr(p["gulp"]) if "gulp" in p else black + 12
    hits_b = [black + 7, max(gulp, black + 11)]
    gulp, glen = hits_b[1], min(26, max(n - 5 - hits_b[1], 8))
    spots = [(150, 1010), (905, 880), (190, 1240), (900, 1180), (120, 820), (925, 1020), (170, 1120), (890, 1300)]
    items = [(t, *spots[i % len(spots)], True) for i, t in enumerate(hits_w)] + \
            [(t, 540 + 60 * (-1) ** i, (800, 900, 760, 860)[i % 4], False) for i, t in enumerate(hits_b)]
    hw = 230.0

    def draw(f):
        # глоток: вздутие чёрной полоски едет вниз
        amp = np.zeros(H, np.float32)
        ys = np.arange(H, dtype=np.float32)
        for t, x, y, wh in items:
            if not wh and t == gulp and t <= f < t + glen:
                age = (f - t) / glen
                yb = y + 60 + 1250 * age ** 1.5
                amp += 88 * math.sin(math.pi * min(age * 2.2 + 0.12, 1) * 0.5) * (1 - age ** 3) * np.exp(-(ys - yb) ** 2 / (2 * 105 ** 2))
        if amp.max() > 0.5:
            xs = np.arange(W, dtype=np.float32) - 540
            far = np.clip((520 - np.abs(xs)) / (520 - hw - 95), 0, 1)
            k = 1 + (amp[:, None] / hw) * far[None, :]
            sx = np.clip(540 + xs[None, :] / k, 0, W - 1.001)
            xi = sx.astype(np.int32)
            fx = (sx - xi)[..., None]
            rows = np.arange(H)[:, None]
            a = src[rows, xi] * (1 - fx) + src[rows, xi + 1] * fx
            a *= 1 + (0.9 * np.minimum(amp / 88, 1)[:, None] * np.exp(-(xs / 150) ** 2)[None, :])[..., None]        # блик на вздутии
        else:
            a = src.copy()
        wh_on = 1 - e_io(span(f, black - 2, black + 5))           # на «чёрное» белые поля уходят в полутень
        a *= np.array([0.5, 0.37, 0.37], np.float32) + np.array([0.36, 0.27, 0.25], np.float32) * wh_on       # красный полумрак внутри луча
        paper = np.clip((a.mean(2) - 60) / 60, 0, 1)
        lit = np.zeros((H, W), np.float32)
        for t, x, y, wh in items:
            age = f - t
            if wh and 0 <= age < 13:                              # пятно света на бумаге
                r = 120 + 190 * e_out(age / 8)
                lit += np.exp(-((np.arange(W, dtype=np.float32) - x) ** 2) / (2 * r * r)) * np.exp(-((ys - y) ** 2) / (2 * r * r))[:, None] * (1 - age / 13)
        if lit.max() > 0:
            m = np.minimum(lit, 1) * paper
            a += m[..., None] * (np.array([255, 120, 95], np.float32) * 1.05 - a * 0.25)
        for t, x, y, wh in items:
            age = f - t
            side = -1 if x < 540 else 1
            if -8 <= age < 0:                                     # летит от камеры вглубь
                u = (age + 8) / 8
                px, py, s = 540 + side * 330 * (1 - u) + (x - 540) * u, 2050 + (y - 2050) * (1 - (1 - u) ** 1.5), 3.2 * (1 - u) ** 1.4 + 0.5
                photon(a, px, py, s, 1.0, (px - x, py - y))
            elif wh and 0 <= age < 9:                             # отскок к камере
                u = (age + 1) / 9
                px, py, s = x + side * 260 * u ** 1.4, y - 1250 * u ** 1.5, 0.5 + 3.6 * u ** 1.6
                photon(a, px, py, s, 1.0, (x - px, y - py))
                if age < 7:
                    ring(a, x, y, 26 + 150 * e_out(age / 7), 8, (255, 210, 190), 0.9 * (1 - age / 7))
            elif not wh and 0 <= age < 9:                         # тонет в чёрном
                u = (age + 1) / 9
                photon(a, x + (540 - x) * u, y + 40 * u, 0.5 * (1 - u), 1 - u, (0, -1))
                ring(a, 540 + (x - 540) * (1 - u), y + 30 * u, 120 * (1 - u) + 4, 5, (150, 30, 24), 0.8 * u)
        if f < 3:
            a = a + (src - a) * (1 - f / 3)
        end = span(f, n - 5, n - 1)                               # к стыку со следующим клипом свет выравнивается
        if end > 0:
            a += (src - a) * end
        return done(a)
    return n, draw


def photon(a, x, y, s, k, tail):
    """Капля света с хвостом; s — размер (ближе к камере — крупнее)."""
    d = math.hypot(*tail) or 1
    glow(a, x, y, 50 * s, RED, 0.75 * k, paint_mode=True)          # на светлой бумаге красный ореол виден только краской
    for j in range(6, 0, -1):
        q = j * 26 * s
        glow(a, x + tail[0] / d * q, y + tail[1] / d * q, 20 * s * (1 - j * 0.1), RED, 0.5 * k * (1 - j / 7))
    glow(a, x, y, 46 * s, RED, 0.8 * k)
    glow(a, x, y, 20 * s, HOT, k)
    glow(a, x, y, 11 * s, (255, 250, 240), k)
    return a


# ---------- 5. Сигнал ----------
STEPCAM = (MX + MW, 875.0, 31.25)                # на экране четыре модуля: светлое поле, полоска, пробел, полоска


def signal(pics, p):
    n = fr(p["sec"])
    st = [fr(x) for x in p["steps"]]
    out, fin = fr(p["out"]), fr(p["done"])
    xm = [MX + MW * (i - 0.5) for i in range(4)]                  # середины четырёх первых шагов
    keys = [(-1, MX - 2.5)]
    for i, s in enumerate(st):
        keys += [(s - 1, keys[-1][1]), (s + 4, xm[i] - 1.2, "in_out")]
        nxt = st[i + 1] - 1 if i < 3 else out
        keys += [(max(nxt - 1, s + 5), xm[i] + 2.4, "linear")]
    keys += [(out + 3, xm[3] + 2.6, "linear"), (fin, MX + MW * barcode.N + 46, "in_out")]
    cum_mods = np.concatenate([[0] * 20, pics.mods, [0] * 20])

    def cam(f):
        u = e_io(span(f, 0, min(st[1] - 1, 9)))
        z0 = math.exp(math.log(MACRO[2]) + (math.log(STEPCAM[2]) - math.log(MACRO[2])) * u)
        tau = (1 / z0 - 1 / MACRO[2]) / (1 / STEPCAM[2] - 1 / MACRO[2])
        cx = MACRO[0] + (STEPCAM[0] - MACRO[0]) * tau
        v = float(core.smooth(span(f, out, fin - 3)))
        if v <= 0:
            return cx, 875.0, z0
        z = math.exp(math.log(z0) * (1 - v))
        tau = (1 / z - 1 / z0) / (1 - 1 / z0)
        return cx + (540 - cx) * tau, 875 + (960 - 875) * tau, z

    def level(x):
        """Сколько света вернулось в точке x мира: 1 — белое, 0 — чёрное."""
        i = math.floor((x - MX) / MW) + 20
        return 1.0 - cum_mods[int(np.clip(i, 0, len(cum_mods) - 1))]

    def draw(f):
        cx, cy, z = cam(f)
        a, (x0, y0, z) = label_view(pics, cx, cy, z)
        x = core.track(keys, f)
        near = core.ease((z - 6) / 20)
        bright = np.mean([level(core.track(keys, f - d)) for d in (0, 0.5, 1)]) if f < out else 0.7
        k = 1 - near * (0.44 - 0.4 * bright)                      # «светло — темно»: весь кадр дышит в такт словам
        a *= k
        yl = 905
        sx = (x - x0) * z
        line(a, (-20, yl), (W + 20, yl), 4, RED, 0.3, 4, (255, 110, 90))
        # свет возвращается только с белого
        lum = bright if near > 0.5 else 0.8
        paper = np.clip((a.mean(2) / k - 70) / 110, 0, 1)
        if near > 0.3 and lum > 0.5:
            glow_on(a, sx, yl, 330, (255, 130, 100), 0.4 * near * lum, 330, paper)
        r1, r2 = 60 + 130 * near * lum, 46 + 120 * near * lum
        glow(a, sx, yl, r1 * 0.55, RED, 0.5 * lum, r2 * 0.55, paint_mode=True)
        glow_on(a, sx, yl, r1, RED, 0.35 + 0.6 * lum, r2, paper)
        glow(a, sx, yl, 20 + 16 * near, HOT, 0.3 + 0.7 * lum)
        panel(a, e_io(span(f, 0, 6)))
        trace(a, cum_mods, x0, z, sx, 1.0)
        return done(a)
    return n, draw


def trace(a, mods, x0, z, sx, k, hide=()):
    """Ступенчатая линия яркости: ровно под полосками, до точки sx экрана. hide — [(x0, x1, доля)] уже ставшее цифрами."""
    px0, px1 = PANEL[0] + 26, int(min(max(sx, PANEL[0] + 27), PANEL[2] - 26))
    if px1 - px0 < 3:
        return a
    s = 2
    xs = np.arange(px0 * s, px1 * s + 1) / s
    wx = x0 + xs / z
    idx = np.clip(np.floor((wx - MX) / MW).astype(int) + 20, 0, len(mods) - 1)
    lev = 1.0 - mods[idx]
    r = max(int(min(0.09 * MW * z, 9) * s), 1)                    # края чуть скруглены — датчик не мгновенный
    lev = np.convolve(np.pad(lev, r, mode="edge"), np.ones(2 * r + 1) / (2 * r + 1), "same")[r:-r]
    y = LO + (HI - LO) * lev
    b = (px0 - 24, HI - 40, px1 + 24, LO + 40)
    im = Image.new("L", ((b[2] - b[0]) * s, (b[3] - b[1]) * s), 0)
    w = 9 if z > 8 else 3.6 + 1.4 * min(max(z - 1, 0), 1)
    ImageDraw.Draw(im).line([((x - b[0]) * s, (v - b[1]) * s) for x, v in zip(xs, y)], fill=255, width=round(w * s), joint="curve")
    m = np.asarray(im.resize((b[2] - b[0], b[3] - b[1]), Image.BOX), np.float32) / 255
    h = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9 if z > 8 else 5)), np.float32) / 255
    if hide:
        col = np.ones(b[2] - b[0], np.float32)
        for hx0, hx1, q in hide:
            col[max(int(hx0) - b[0], 0):max(int(hx1) - b[0], 0)] *= 1 - q
        m, h = m * col, h * col
    b2 = box_of(*b)
    cut = (slice(b2[1] - b[1], b2[3] - b[1]), slice(b2[0] - b[0], b2[2] - b[0]))
    screen(a, np.minimum(h[cut] * 1.5, 1) * k, RED, b2[:2])
    paint(a, m[cut] * k, (255, 226, 214), b2[:2])
    if k > 0.9 and sx < PANEL[2] - 30:
        glow(a, px1, float(y[-1]), 16, HOT, 1.0)
        glow(a, px1, float(y[-1]), 40, RED, 0.7)
    return a


# ---------- 6. Полоски → цифры ----------
def digits(pics, p):
    n = fr(p["sec"])
    gr = barcode.groups(pics.code)
    own = [g for g in gr if g[1] is not None]
    f0, f1, count = fr(p["fall"]), fr(p["last"]), fr(p["count"])
    lead = len(own) < len(gr)                                     # у EAN-13 первая цифра спрятана в рисунке левой половины
    tl = f1 - 9 - (7 if lead else 0)
    start = {i + (1 if lead else 0): f0 + (tl - f0) * i / (len(own) - 1) for i in range(len(own))}
    if lead:
        start[0] = f1 - 8
    DUR = 9
    step = min(0.9, max(0.15, (n - 3 - (count + 2) - 7) / len(gr)))   # волна успевает закончиться до конца клипа
    cum_mods = np.concatenate([[0] * 20, pics.mods, [0] * 20])

    def draw(f):
        fade = np.ones(barcode.N, np.float32)
        hide, chips = [], []
        for i, (c, m0, m1) in enumerate(gr):
            q = span(f, start[i], start[i] + DUR)
            if m0 is None:
                continue
            if q > 0:
                fade[m0:m1] = 0.13
                hide.append((MX + MW * m0, MX + MW * m1, e_io(q * 1.3 - 0.3)))
                if q < 1:
                    chips.append((i, c, m0, m1, q))
        g = e_io(span(f, tl, tl + 8)) * 0.8
        for m0, m1 in ((0, 3), (45, 50), (92, 95)):
            fade[m0:m1] = 1 - g
        a, _ = label_view(pics, 540, 960, 1.0, fade)
        u = span(f, count + 3, n - 1)                             # по обёртке проходит блик: кадр не стоит, пока зритель считает
        if 0 < u < 1:
            ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
            d = (xs + 0.42 * ys - (-260 + 2300 * u)) / 1.08
            a += (np.exp(-(d / 95) ** 2) * 46 + np.exp(-((d + 190) / 34) ** 2) * 22)[..., None] * np.array([0.8, 0.95, 1.1], np.float32)
        panel(a)
        trace(a, cum_mods, 0.0, 1.0, W, 1 - 0.9 * e_io(span(f, tl, tl + 10)), hide)
        kl = 1 - span(f, 0, 8)                                    # линия сканера догорает
        line(a, (LX0, 905), (LX1, 905), 4, RED, 0.5 * kl + 0.12 * (1 - kl), 4)
        for i, c, m0, m1, q in chips:                             # полоски цифры летят вниз и сжимаются
            u = q ** 1.7
            y = (BY0 + BY1) / 2 + (1318 - (BY0 + BY1) / 2) * u
            hh = (BY1 - BY0) * (1 - u) + 66 * u
            x0 = MX + MW * m0
            sq = 1 - 0.1 * math.sin(math.pi * q)
            xs = x0 + 28 + (np.arange(57) - 28) * sq
            top, bot = int(y - hh / 2), int(y + hh / 2)
            kk = 1 - e_io(span(q, 0.72, 1.0))
            glow(a, x0 + 28, y + hh * 0.2, 30, RED, 0.6 * kk, hh * 0.3)
            for j in range(7):
                if pics.mods[m0 + j]:
                    xa, xb = int(round(x0 + 28 + (8 * j - 28) * sq)), int(round(x0 + 28 + (8 * j + 8 - 28) * sq))
                    r = a[top:bot, xa:xb]
                    r += (np.array([20, 16, 20], np.float32) * (1 - u) + np.array([255, 214, 200], np.float32) * u - r) * kk
        if lead:                                                  # левая половина вспыхивает целиком — из неё выходит первая цифра
            v = pulse(f, start[0] - 4, 4, 2, 7)
            if v > 0:
                glow(a, MX + MW * 24, 875, 190, (255, 120, 90), 0.6 * v, 230)
        ev = e_io(span(f, count - 3, count + 6))
        for i, (c, x, y, size) in enumerate(wide_row(pics.code, ev)):
            age = f - start[i] - DUR * 0.78
            if age < 0:
                continue
            sc = (0.55 + 0.45 * pop(age / 7)) * size / 112
            hot = max(0.0, 1 - age / 9)
            wave = f - (count + 2) - i * step                       # волна по готовой строке: посчитай
            w = max(0.0, 1 - abs(wave - 3) / 4) if wave > -2 else 0.0
            col = GOLD if w > 0.35 else (255, 255, 255)
            digit_at(a, c, x, y - 26 * w, 112, col, 1.0, 0.45 + 0.5 * hot + 0.3 * w, sc * (1 + 0.12 * w))
            if 0 <= age < 7:
                ring(a, x, y, 20 + 60 * e_out(age / 7), 5, (255, 150, 120), 0.8 * (1 - age / 7))
        return done(a)
    return n, draw


# ---------- 7. Глазами сканера ----------
def shade(hgt, base, light=(-0.45, -0.6, 0.66), spec=0.5, gloss=26, k=1.0):
    """Раскраска по карте высот: рассеянный свет и блик. hgt — высоты в пикселях, base — цвет H×W×3."""
    gy, gx = np.gradient(hgt * k)
    nz = 1 / np.sqrt(gx * gx + gy * gy + 1)
    l = np.array(light) / np.linalg.norm(light)
    dif = np.clip(-gx * nz * l[0] - gy * nz * l[1] + nz * l[2], 0, 1)
    hv = l + np.array([0, 0, 1])
    hv /= np.linalg.norm(hv)
    sp = np.clip(-gx * nz * hv[0] - gy * nz * hv[1] + nz * hv[2], 0, 1) ** gloss
    return np.clip(base * (0.34 + 0.86 * dif)[..., None] + 255 * spec * sp[..., None], 0, 255)


def rgba(col, alpha, s):
    out = np.dstack([col, np.clip(alpha, 0, 1) * 255]).astype(np.uint8)
    im = Image.fromarray(out, "RGBA")
    return im.resize((im.width // s, im.height // s), Image.LANCZOS)


@lru_cache(None)
def chocolate():
    """Кусок шоколада: 3 × 2 дольки с фасками."""
    s, c = 2, 124
    w, h = c * 3 * s, c * 2 * s
    pad = 12 * s
    ys, xs = np.mgrid[0:h + 2 * pad, 0:w + 2 * pad].astype(np.float32)
    x, y = xs - pad, ys - pad
    u, v = np.abs((x % (c * s)) - c * s / 2), np.abs((y % (c * s)) - c * s / 2)
    edge = np.minimum(c * s / 2 - u, c * s / 2 - v)
    hgt = np.clip((edge - 5 * s) / (20 * s), 0, 1) * 24 * s + np.clip(edge / (5 * s), 0, 1) * 7 * s
    inner = np.clip((edge - 34 * s) / (4 * s), 0, 1)
    hgt -= inner * 4 * s
    hgt = fblur(hgt, 2.2 * s)
    dx, dy = np.abs(x - w / 2) - (w / 2 - 14 * s), np.abs(y - h / 2) - (h / 2 - 14 * s)
    d = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - 14 * s
    return rgba(shade(hgt, np.broadcast_to(np.array([126, 70, 40], np.float32), (*hgt.shape, 3)), spec=0.34, gloss=40), 0.5 - d / 2, s)


@lru_cache(None)
def hazelnut(seed=1):
    """Лесной орех: глянцевая скорлупа с прожилками, светлое донце, носик."""
    s, r = 2, 78
    n = int(r * 2.5 * s)
    ys, xs = np.mgrid[0:n, 0:n].astype(np.float32)
    x, y = (xs - n / 2) / (r * s), (ys - n / 2 - 8 * s) / (r * s)
    th = np.arctan2(x, -y)
    rad = 1.0 + 0.2 * np.exp(-(th / 0.3) ** 2) - 0.05 * np.cos(2 * th)
    q = np.hypot(x, y) / rad
    hgt = np.sqrt(np.clip(1 - q * q, 0, 1)) * r * s
    strip = 0.5 + 0.5 * np.sin(x / np.sqrt(np.clip(1.06 - y * y, 0.05, 2)) * 21 + seed + 1.3 * np.sin(y * 4))
    base = np.array([176, 104, 48], np.float32) * (0.86 + 0.2 * strip)[..., None]
    cap = np.clip((y - 0.52 + 0.1 * x * x) / 0.05, 0, 1)[..., None]
    rough = np.random.default_rng(seed).normal(0, 7, (n // 4 + 1, n // 4 + 1)).astype(np.float32)
    rough = np.asarray(Image.fromarray(rough).resize((n, n), Image.BICUBIC))
    base = base * (1 - cap) + (np.array([214, 176, 126], np.float32) + rough[..., None]) * cap
    col = shade(hgt, base, spec=0.55, gloss=34)
    return rgba(col, (1 - q) * r * s / 2 + 0.5, s)


@lru_cache(None)
def coin(sign, r=118):
    """Золотая монета со знаком валюты."""
    s = 2
    n = (r * 2 + 16) * s
    ys, xs = np.mgrid[0:n, 0:n].astype(np.float32)
    d = np.hypot(xs - n / 2, ys - n / 2) / s
    hgt = (np.clip((r - d) / 6, 0, 1) - np.clip((r - 20 - d) / 6, 0, 1) * 0.8) * 9 * s
    g = Image.new("L", (n, n), 0)
    ImageDraw.Draw(g).text((n / 2, n / 2), sign, font=core.font(r * 1.25 * s), fill=255, anchor="mm")
    hgt += np.asarray(g.filter(ImageFilter.GaussianBlur(2.2 * s)), np.float32) / 255 * 8 * s
    return rgba(shade(hgt, np.broadcast_to(np.array([250, 188, 52], np.float32), (n, n, 3)), spec=0.5, gloss=18), (r - d) / 1.0 + 0.5, s)


class Crumbs:
    """Вещь рассыпается на линии сканера: крошки её же цвета падают и гаснут."""

    def __init__(self, layer, scale, angle, seed, count=170):
        im = layer.resize((round(layer.width * scale), round(layer.height * scale)), Image.LANCZOS).rotate(angle, Image.BICUBIC, expand=True)
        self.im = im
        a = np.asarray(im)
        rng = np.random.default_rng(seed)
        ys, xs = np.nonzero(a[..., 3] > 200)
        pick = rng.integers(0, len(xs), count)
        self.p = [(xs[i] - im.width / 2, ys[i] / im.height, a[ys[i], xs[i], :3].astype(np.float32) * 1.15 + 18, rng.uniform(-70, 70), rng.uniform(20, 260),
                   rng.uniform(2.5, 7.5), rng.uniform(0.35, 0.8)) for i in pick]


LINE_Y = 1060                        # красная линия в «глазах сканера»


def void(pics, p):
    n = fr(p["sec"])
    number = fr(p["number"])
    things = []
    ch, hz, cn = chocolate(), [hazelnut(1), hazelnut(4), hazelnut(7)], coin(SIGN[pics.lang])
    layers = [[(Crumbs(ch, 1.25, 10, 1, 420), 540, 0)],
              [(Crumbs(hz[0], 1.35, 16, 2, 230), 300, 0), (Crumbs(hz[1], 1.5, -8, 3, 230), 545, 3), (Crumbs(hz[2], 1.3, 32, 4, 230), 785, 6)],
              [(Crumbs(cn, 1.35, -8, 5, 360), 540, 0)]]
    for (on, off), group in zip(p["items"], layers):
        for c, x, lag in group:
            things.append((c, x, max(fr(on), 6) + lag * 0.5, max(fr(off), 12) + lag))
    last = None

    _, prev = digits(pics, P["digits"])
    nd = fr(P["digits"]["sec"])
    last = prev(nd - 1).astype(np.float32)
    row = wide_row(pics.code, 1.0)
    xs, ys = np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32)[:, None]
    dark = np.zeros((H, W, 3), np.float32)
    vig = np.exp(-(((xs - 540) / 620) ** 2 + ((ys - 1000) / 900) ** 2))
    dark[:] = np.array([7, 4, 9], np.float32)
    dark += vig[..., None] * np.array([26, 5, 9], np.float32)
    dark *= (1 - 0.3 * (np.arange(H) % 6 < 2))[:, None, None]     # тонкие строки — «экран» сканера
    ghost = np.repeat(pics.mods, 52)                              # весь мир сканера — полоски: бледный код проплывает фоном
    ghost = np.convolve(np.concatenate([np.zeros(300), ghost, np.zeros(300)]), np.ones(7) / 7, "same").astype(np.float32)

    def draw(f):
        gx = int(260 + 17 * f)
        a = dark + (ghost[gx:gx + W][None, :] * vig * 0.9)[..., None] * np.array([30, 5, 6], np.float32)
        void_bg = a.copy()
        up = e_io(span(f, number, number + 9))
        ys0 = -60 + (LINE_Y + 60) * e_io(span(f, 0, 7))          # линия падает сверху и «выключает» мир
        flick = 0.92 + 0.08 * math.sin(f * 2.1)
        if f < 8:
            k = max(int(ys0), 0)
            a[k:] = last[k:]
            m = 1 - span(f, 5, 8)
            a[k:] = a[k:] * m + void_bg[k:] * (1 - m)
        ly = ys0
        # строка номера ждёт внизу
        nk = 0.34 + 0.66 * up
        dy = -(1318 - 985) * up
        beat = 0.5 + 0.5 * math.sin((f - number) * 0.45)
        for i, (c, x, y, size) in enumerate(row):
            if f < 8:
                nk_i = nk + (1 - nk) * (1 - span(f, 3, 8))
            else:
                nk_i = nk
            lit = up * (0.55 + 0.25 * beat)
            sc = size / 112 * (1 + 0.03 * up * beat)
            x1 = 540 + (x - 540) * (1 + 0.035 * up)
            digit_at(a, c, x1, y + dy, 112, (255, 255, 255), nk_i, 0.2 + lit, sc)
        for c, x, on, off in things:
            if f < on:
                continue
            hh = c.im.height
            y_hang = 735
            if f < off - 3:                                       # висит перед линией: «а это что?»
                q = span(f, on, on + 5)
                y = y_hang + 7 * math.sin((f - on) * 0.5)
                glow(a, x, y, hh * 0.55, (255, 200, 150), 0.16 * q)
                put(a, c.im, x, y, min(q * 2, 1), 0.4 + 0.6 * pop(q))
                continue
            age = f - (off - 3)
            y = y_hang + 26 * age + 9.0 * age * age               # падает сквозь линию; ниже линии его нет
            top = y - hh / 2
            if top < LINE_Y:
                im = np.asarray(c.im)
                keep = int(np.clip(LINE_Y - top, 0, hh))
                if keep > 0:
                    part = Image.fromarray(im[:keep], "RGBA")
                    put(a, part, x, top + keep / 2)
                if keep < hh:
                    line(a, (x - c.im.width * 0.55, LINE_Y), (x + c.im.width * 0.55, LINE_Y), 9, RED, 1.0, 6)
                    glow(a, x, LINE_Y, c.im.width * 0.4, HOT, 0.6, 30)
            for dx, v, col, vx, vy, r, life in c.p:               # крошки рождаются в миг, когда их строка дошла до линии
                need = LINE_Y - (v - 0.5) * hh - y_hang
                born = (-26 + math.sqrt(max(26 * 26 + 36 * need, 0))) / 18
                t = (age - born) / FPS
                if 0 <= t < life:
                    k = 1 - t / life
                    glow(a, x + dx + vx * t, LINE_Y + 8 + vy * t + 330 * t * t, r * (0.5 + 0.5 * k), col, min(1.6 * k, 1))
        lk = (1 - 0.0 * up) * (1 - e_io(span(f, number + 3, number + 9)))
        line(a, (-30, ly), (W + 30, ly), 5, RED, 0.85 * flick * lk, 5)
        if 0 <= f - number < 12:
            glow(a, 540, 1000, 640, RED, 0.5 * (1 - (f - number) / 12), 120)
        return done(a)
    return n, draw


# ---------- 8. Память кассы ----------
COLS, ROWS = (118, 328, 540, 752, 962), (678, 855, 1020, 1188, 1358, 1534)
CELL = (434, 1098, 648, 1276)                    # нужная полочка
HOPS = [(0, 0), (1, 1), (4, 0), (3, 2), (1, 2), (0, 3), (3, 4), (4, 2), (2, 1), (1, 3)]


@lru_cache(None)
def price_tag(text):
    """Ценник: белая бирка с дырочкой."""
    s = 2
    t = Image.fromarray(core.text([(text, (28, 24, 34))], 128 * s, stroke=0, shadow=False), "RGBA")
    t = t.crop(t.getbbox())
    w, h = t.width + 190 * s, 196 * s
    im = Image.new("RGBA", (w + 40 * s, h + 40 * s), (0, 0, 0, 0))
    o = 20 * s
    shape = [(o + 70 * s, o), (o + w, o), (o + w, o + h), (o + 70 * s, o + h), (o, o + h * 0.66), (o, o + h * 0.34)]
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon([(x + 4 * s, y + 9 * s) for x, y in shape], fill=(0, 0, 0, 150))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7 * s)))
    d = ImageDraw.Draw(im)
    d.polygon(shape, fill=(255, 217, 59, 255))
    d.line(shape + [shape[0]], fill=(214, 150, 20, 255), width=5 * s, joint="curve")
    d.ellipse([o + 34 * s, o + h / 2 - 17 * s, o + 68 * s, o + h / 2 + 17 * s], fill=(70, 46, 10, 255))
    im.alpha_composite(t, (o + 104 * s, o + (h - t.height) // 2))
    return im.resize((im.width // s, im.height // s), Image.LANCZOS)


@lru_cache(None)
def strip(code, size=40):
    """Номер маленькой строкой на тёмной плашке — он и прыгает по полочкам."""
    t = Image.fromarray(core.text(code, size, stroke=size * 0.04, shadow=False), "RGBA")
    t = t.crop(t.getbbox())
    im = Image.new("RGBA", (t.width + 44, t.height + 32), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, im.width - 1, im.height - 1], im.height // 2, fill=(150, 20, 16, 235), outline=(255, 110, 80, 255), width=3)
    im.alpha_composite(t, (22, 16))
    return im


def memory(pics, p):
    n = fr(p["sec"])
    go, found, tag = fr(p["go"]), fr(p["found"]), fr(p["tag"])
    dim = np.asarray(pics.memory, np.float32)
    lit = np.asarray(pics.found, np.float32)
    row = wide_row(pics.code, 1.0)
    hops = HOPS[:max(4, min(len(HOPS), (found - go) // 3))]
    ts = [go + (found - go) * (i / len(hops)) ** 1.0 for i in range(len(hops) + 1)]
    chip = strip(pics.code)
    label = price_tag(p["price"])
    x0, y0, x1, y1 = CELL
    cell = np.zeros((H, W), np.float32)
    cell[y0:y1, x0:x1] = 1
    cell = np.asarray(Image.fromarray((cell * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)), np.float32) / 255
    near = core.soft_mask((H, W), boxes=[(x0, y0, x1, y1)], blur=120)
    path = [(540, 985)] + [(COLS[c], ROWS[r] + 52) for c, r in hops] + [(540, 1222)]
    times = [go - 5] + ts

    def draw(f):
        base = 0.16 + 0.34 * e_io(span(f, 2, 12))
        k = np.full((H, W), base, np.float32)
        for i, (c, r) in enumerate(hops):                         # полочка вспыхивает, когда номер на ней
            age = f - ts[i]
            v = 0.0 if age < -1 else max(0.0, 1 - max(age - (ts[i + 1] - ts[i]), 0) / 9) * min((age + 1) / 1.5, 1)
            if v > 0:
                b = (COLS[c] - 99, ROWS[r] - 84, COLS[c] + 99, ROWS[r] + 84)
                k[b[1]:b[3], b[0]:b[2]] += (1.12 - base) * v
        q = e_io(span(f, found, found + 3))
        a = dim * k[..., None]
        if q > 0:
            burst = max(0.0, 1 - (f - found) / 12)
            glow(a, 540, 1188, 170 + 170 * burst, (255, 196, 90), 0.3 * q + 0.5 * burst)
            kk = (near * 0.55 * q)[..., None]
            a = a * (1 - kk) + lit * kk
            a += (lit * (1 + 0.45 * burst) - a) * (cell * q)[..., None]
            ring(a, 540, 1188, 110 + 420 * e_out((f - found) / 12), 10, (255, 214, 120), burst)
        for i, (c, r) in enumerate(hops):
            age = f - ts[i]
            if 0 <= age < ts[i + 1] - ts[i] + 5:
                v = 1 - max(age - (ts[i + 1] - ts[i]), 0) / 5
                frame_box(a, (COLS[c] - 99, ROWS[r] - 84, COLS[c] + 99, ROWS[r] + 84), (150, 210, 255), v)
        # номер: сперва большая строка, потом плашка
        g = e_io(span(f, go - 7, go))
        if g < 1:
            for i, (c, x, y, size) in enumerate(row):
                sz = size / 112 * (1.03 - 0.68 * g)
                digit_at(a, c, 540 + (x - 540) * (1.035 - 0.68 * g), 985, 112, (255, 255, 255), 1 - g ** 3, 0.5 * (1 - g), sz)
        if g > 0.5 and f < found + 8:
            j = max(i for i, t in enumerate(times) if t <= f) if f >= times[0] else 0
            if j + 1 < len(times):
                dt = min(times[j + 1] - times[j], 4)
                u = e_io(span(f, times[j + 1] - dt, times[j + 1]))
                ax, ay = path[j]
                bx, by = path[j + 1]
                px, py = ax + (bx - ax) * u, ay + (by - ay) * u - 46 * math.sin(math.pi * u)
            else:
                px, py = path[-1]
            px = min(max(px, 186), W - 186)
            glow(a, px, py, 120, RED, 0.5, 46)
            put(a, chip, px, py, min((g - 0.5) * 2, 1) * (1 - span(f, found + 2, found + 7)), 0.92)
        ta = f - tag
        if ta >= 0:
            u = pop(ta / 8)
            rise = e_out(ta / 8)
            put(a, label, 540, 1188 - 238 * rise, min(ta / 2, 1) if ta else 0.5, 0.3 + 0.72 * u, -5 + 3.5 * math.sin(ta * 0.35) * math.exp(-ta / 14))
            for j in range(14):                                   # золотые искры
                an, v0 = j * 2.4, 260 + 47 * (j * 7 % 11)
                t = ta / FPS
                if t < 0.75:
                    glow(a, 540 + math.cos(an) * v0 * t * 1.6, 1120 + math.sin(an) * v0 * t * 1.5 + 420 * t * t, 7 * (1 - t), (255, 220, 120), 1 - t / 0.75)
        keys = [(0, 540, 960, 1.0), (go, 540, 980, 1.0), (found, 540, 1000, 1.05, "in_out"), (found + 12, 540, 1060, 1.34, "in_out"), (n + SPARE, 540, 1055, 1.38, "linear")]
        cx, cy, z = cam_path(f, keys)
        a = view(Image.fromarray(done(a)), cx, cy, z)
        return done(a)
    return n, draw


def frame_box(a, b, color, k):
    """Светящаяся рамка вокруг полочки."""
    x0, y0, x1, y1 = b
    for p, q in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        line(a, p, q, 5, color, 0.9 * k, 2.4, (230, 245, 255))
    return a


# ---------- 9. Друг на ленте ----------
BODY = [(137, 1262), (120, 1280), (105, 1305), (88, 1340), (80, 1365), (73, 1390), (78, 1420), (92, 1445), (115, 1463), (150, 1468), (185, 1460),
        (215, 1435), (222, 1415), (245, 1440), (262, 1465), (300, 1480), (345, 1477), (385, 1460), (450, 1453), (560, 1452), (640, 1445), (692, 1434),
        (790, 1431), (850, 1421), (880, 1397), (896, 1370), (913, 1320), (923, 1265), (936, 1245), (946, 1215), (944, 1190), (966, 1182), (1000, 1166),
        (1026, 1146), (1034, 1115), (1023, 1089), (995, 1074), (960, 1071), (919, 1077), (915, 1055), (890, 1047), (840, 1051), (795, 1067), (781, 1082),
        (787, 1105), (791, 1135), (794, 1150), (782, 1180), (781, 1196), (770, 1225), (757, 1266), (738, 1252), (722, 1251), (700, 1243), (690, 1241),
        (672, 1238), (655, 1228), (640, 1217), (620, 1212)]
FRIEND_A = BODY + [(600, 1210), (560, 1212), (520, 1222), (480, 1238), (450, 1235), (410, 1215), (380, 1195), (357, 1187), (362, 1150), (367, 1120),
                   (374, 1085), (372, 1060), (369, 1050), (370, 1022), (360, 1010), (345, 1030), (329, 1010), (330, 993), (310, 1000), (299, 985), (295, 962),
                   (270, 953), (258, 965), (242, 947), (212, 936), (185, 943), (160, 953), (140, 968), (128, 948), (117, 953), (116, 970), (128, 982), (100, 985),
                   (90, 963), (72, 973), (64, 995), (70, 1020), (54, 1032), (50, 1052), (38, 1040), (26, 1048), (26, 1066), (38, 1082), (20, 1106), (26, 1126),
                   (26, 1142), (33, 1158), (54, 1172), (58, 1195), (68, 1214), (90, 1217), (90, 1234), (112, 1241)]
FRIEND_B = BODY + [(606, 1222), (575, 1236), (535, 1243), (500, 1238), (470, 1238), (440, 1228), (405, 1208), (380, 1193), (357, 1187), (356, 1172), (336, 1164), (336, 1130),
                   (342, 1100), (347, 1072), (340, 1052), (341, 1026), (327, 1013), (316, 1022), (309, 999), (291, 999), (280, 985), (277, 963), (252, 952), (236, 957),
                   (222, 946), (200, 943), (170, 952), (145, 963), (116, 952), (104, 963), (106, 982), (84, 990), (86, 965), (65, 983), (58, 1000), (58, 1020),
                   (43, 1035), (38, 1050), (24, 1043), (18, 1070), (28, 1086), (13, 1106), (20, 1130), (28, 1155), (38, 1190), (53, 1216), (80, 1226), (82, 1242),
                   (105, 1252), (120, 1263)]
CHOC = [(866, 1468), (874, 1418), (884, 1420), (892, 1412), (1034, 1411), (1042, 1420), (1050, 1418), (1062, 1464), (1048, 1466), (1036, 1472), (890, 1472), (880, 1464)]
NOZZLE = (566, 1194)                 # раструб сканера на c06
SWEATER = (318, 640, 1232, 1446)     # где по свитеру ходит линия: x от — до, верх, низ


def empty_belt(im, poly):
    """Чистый фон за другом: лента — построчно от края к краю, полки — с c01, куртка героя — с c01 в масштабе."""
    a = np.asarray(im, np.float32).copy()
    c1 = np.asarray(pic("c01-hold"), np.float32)
    fill = np.zeros((H, W, 3), np.float32)
    u = core.ease(np.arange(W, dtype=np.float32) / W)[None, :, None]
    # лента и рельс: слева и справа от друга строки чистые
    left = a[1340:1600, 2:58].mean(1, keepdims=True)
    right = np.where((np.arange(1340, 1600) < 1406)[:, None, None], a[1340:1600, 905:1075].mean(1, keepdims=True), a[1340:1600, 1068:1080].mean(1, keepdims=True))
    fill[1340:1600] = left + (right - left) * u
    # полки слева: чистая полоска c01 (ниже на 62 px), зеркалом вправо
    src = c1[900 - 62:1356 - 62, 0:118]
    tile = np.hstack([src, src[:, ::-1], src, src[:, ::-1], src, src[:, ::-1], src, src[:, ::-1], src, src[:, ::-1]])[:, :W]
    wood = np.asarray(Image.fromarray(done(a[900:1356, 1042:1080])).resize((150, 456), Image.BICUBIC), np.float32)      # правее кед — чистый фон
    tile2 = np.hstack([wood[:, ::-1], wood] * 4)[:, :W]
    tile2 = hblur(tile2[:, ::-1], 190)
    k = core.ease((np.arange(W, dtype=np.float32) - 560) / 260)[None, :, None]
    fill[900:1356] = tile + (tile2 - tile) * k
    soft = np.asarray(Image.fromarray(done(fill)).filter(ImageFilter.GaussianBlur(7)), np.float32)
    fill[900:1352, 70:] = soft[900:1352, 70:]                     # фон за героями не в фокусе
    # низ куртки: чистый кусок c01 под рукой (x 302–676, y 1264–1412); края — зеркалом, футболка к середине героя
    y0, y1 = 1180, 1362
    xs = 515 + (np.arange(300, 800, dtype=np.float32) - 592) / 0.8
    xs = np.where(xs < 302, 604 - xs, np.where(xs > 676, 1352 - xs, xs))
    ys = np.linspace(1264, 1412, y1 - y0, dtype=np.float32)
    gx, gy = np.meshgrid(xs, ys)
    jac = warp(c1, None, gx, gy)
    m = poly_mask([(392, 1100), (382, 1372), (752, 1372), (742, 1100)], 4)[y0:y1, 300:800, None]
    fill[y0:y1, 300:800] += (jac - fill[y0:y1, 300:800]) * m
    mask = np.maximum(poly_mask(poly), poly_mask(CHOC))
    mask = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(3)), np.float32)[..., None] / 255
    # тень друга на ленте тоже убираем
    sh = core.soft_mask((H, W), boxes=[(60, 1400, 1066, 1492)], blur=12)[..., None]
    mask = np.maximum(mask, sh)
    return a + (fill - a) * mask


def rider(im, poly):
    """Друг и шоколадка отдельным слоем (RGBA float: цвет и маска 0…1), с тенью на ленте."""
    a = np.asarray(im, np.float32)
    m = np.maximum(poly_mask(poly, 1.1), poly_mask(CHOC, 0.8))
    sh = poly_mask([(70, 1420), (860, 1420), (905, 1440), (1066, 1452), (1066, 1482), (860, 1480), (700, 1478), (330, 1496), (110, 1484)], 9) * 0.55
    al = m + sh * (1 - m)
    col = a * (m / np.maximum(al, 1e-4))[..., None]
    return np.dstack([col * al[..., None], al])                    # цвет уже умножен на маску


def slide(base, layer, dx, blur):
    """Кладёт слой, сдвинутый на dx по горизонтали, со смазом."""
    dx = int(round(dx))
    lay = layer
    if blur > 2:
        pad = int(blur) // 2 + 2
        lay = hblur(np.pad(layer, ((0, 0), (pad, pad), (0, 0))), blur)
        dx -= pad
    w = lay.shape[1]
    x0, x1 = max(dx, 0), min(dx + w, W)
    if x0 >= x1:
        return base
    part = lay[:, x0 - dx:x1 - dx]
    base[:, x0:x1] = base[:, x0:x1] * (1 - part[..., 3:]) + part[..., :3]
    return base


def friend(pics, p):
    n = fr(p["sec"])
    arrive, scan, deny, go, wipe = (fr(p[k]) for k in ("arrive", "scan", "deny", "go", "wipe"))
    A, B = pic("c06-belt"), pic("c06b-final")
    fa, fb = np.asarray(A, np.float32), np.asarray(B, np.float32)
    top = 900
    plate_a, plate_b = empty_belt(A, FRIEND_A), empty_belt(B, FRIEND_B)
    ride_a, ride_b = rider(A, FRIEND_A)[top:1540], rider(B, FRIEND_B)[top:1540]
    sweater = poly_mask(FRIEND_A, 2) * core.soft_mask((H, W), boxes=[(SWEATER[0], 1180, 668, 1500)], blur=8)
    first = hook(pics, P["hook"])[1](0).astype(np.float32)
    giant = big_bar(pics)
    belt = np.zeros((H, W), np.float32)
    belt[1392:1538] = 1
    off_a = 1 - np.maximum(poly_mask(FRIEND_A, 1), poly_mask(CHOC, 1))
    off_b = 1 - np.maximum(poly_mask(FRIEND_B, 1), poly_mask(CHOC, 1))

    lx0, ly0, lx1, ly1 = 690, 960, W, 1400
    lm = core.soft_mask((H, W), ellipses=[(905, 1115, 150, 100), (850, 1190, 80, 80)], blur=34)[ly0:ly1, lx0:lx1]
    lxs, lys = np.meshgrid(np.arange(lx0, lx1, dtype=np.float32), np.arange(ly0, ly1, dtype=np.float32))

    def legs(src, deg):
        """Друг болтает ногами: кеды качаются вокруг колена."""
        if abs(deg) < 0.02:
            return src.copy()
        a = src.copy()
        an = math.radians(-deg) * lm
        co, si = np.cos(an), np.sin(an)
        kx, ky = 830.0, 1370.0
        a[ly0:ly1, lx0:lx1] = warp(src, None, kx + (lxs - kx) * co - (lys - ky) * si, ky + (lxs - kx) * si + (lys - ky) * co)
        return a

    def swing(f):
        """Угол ног: весело болтает, после отказа — роняет и замирает."""
        merry = 4.2 * math.sin((f - arrive) * 0.52) * e_io(span(f, arrive, arrive + 6))
        if f < deny:
            return merry
        return -2.4 * e_io(span(f, deny + 2, deny + 16)) * (1 - e_io(span(f, go - 6, go)))

    def shift(f):
        """Насколько сдвинута лента: въезд справа, стоп с отскоком, потом уезд влево."""
        if f < arrive:
            u = f / arrive
            return 1120 * (1 - u) ** 1.7 - 22 * math.sin(math.pi * u) * u
        if f < arrive + 7:
            return -15 * math.sin(math.pi * (f - arrive) / 7) * (1 - (f - arrive) / 9)
        if f < go:
            return 0.0
        return -6.5 * (f - go) ** 2

    def belt_marks(a, s, free, k):
        """Швы ленты едут вместе с ней."""
        xs = np.arange(W, dtype=np.float32)
        v = np.zeros((146, W), np.float32)
        ys = (np.arange(146, dtype=np.float32) / 146)[:, None]
        for j in range(-8, 9):
            x = ((540 + j * 190 + s) - 540) * (0.92 + 0.14 * ys) + 540
            v += np.exp(-((xs - x) / 5.0) ** 2)
        a[1392:1538] += (v * free[1392:1538] * k)[..., None] * np.array([46, 34, 30], np.float32)
        return a

    def draw(f):
        s = shift(f)
        vel = abs(shift(f + 0.5) - shift(f - 0.5)) if 0 < f else abs(shift(1) - shift(0))
        mark = 0.9 if f < arrive or f >= go else 0.9
        if f < deny:
            if abs(s) < 0.6:
                a = legs(fa, swing(f) if f >= arrive else 0.0)
                belt_marks(a, s, off_a, mark)
            else:
                a = plate_a.copy()
                belt_marks(a, s, belt, mark)
                a[top:1540] = slide(a[top:1540], ride_a, s, min(vel * 0.5, 90))
            q = f - scan
            if q >= 0:                                            # линия ходит по свитеру туда и обратно
                u = (q / 11.0) % 2
                u = u if u < 1 else 2 - u
                x = SWEATER[0] + 20 + (SWEATER[1] - SWEATER[0] - 30) * e_io(u)
                k = min(q / 3, 1) * (0.9 + 0.1 * math.sin(f * 2.3))
                yb = 1444 - 10 * u
                fan = poly_mask([(NOZZLE[0] - 16, NOZZLE[1]), (NOZZLE[0] + 16, NOZZLE[1]), (x + 9, yb), (x - 9, yb)], 4, (280, 1180, 700, 1460), 1)
                fan2 = poly_mask([(NOZZLE[0] - 10, NOZZLE[1]), (NOZZLE[0] + 10, NOZZLE[1]), (x + 8, 1225), (x + 8, yb), (x - 8, yb), (x - 8, 1225)], 5, (280, 1180, 700, 1460), 1)
                screen(a, np.maximum(fan, fan2) * 0.3 * k, RED, (280, 1180))
                ln = np.zeros((H, W, 3), np.float32)
                line(ln, (x, 1205), (x, yb), 5, RED, 1.0, 4)
                a += (255 - a) * (ln / 255) * sweater[..., None] * k
                glow(a, NOZZLE[0], NOZZLE[1], 30, RED, 0.9 * k, 18)
        else:
            if abs(s) < 0.6:
                a = legs(fb, swing(f))
                belt_marks(a, 0, off_b, mark)
            else:
                a = plate_b.copy()
                belt_marks(a, s, belt, mark)
                a[top:1540] = slide(a[top:1540], ride_b, s, min(vel * 0.5, 110))
        d = f - deny
        DUST.draw(a, f / FPS, 0.9)
        if d >= -1:                                               # отказ: два красных толчка, поза меняется в первом
            beat = max(0.0, 1 - abs(d) / 2.5) * 0.8 if d < 3 else 0.0
            glowk = max(0.0, 1 - d / 7) + (max(0.0, 1 - (d - 8) / 12) if d >= 8 else 0)
            glowk = max(glowk, 0)
            if d >= 0 and glowk > 0.01:
                a *= 1 - 0.28 * min(glowk, 1)
                glow(a, 470, 1330, 470, RED, 0.62 * min(glowk, 1), 330)
            if beat > 0:
                a += (np.array([255, 70, 48], np.float32) - a) * beat * 0.9
        if f >= wipe:                                             # шоколадка во весь экран смахивает кадр → первый кадр
            span_f = n - 1 - wipe
            u = (f - wipe + 1) / (span_f + 1)
            gw = giant.shape[1]
            x = W - (gw + W) * (0.12 * u + 0.88 * u ** 1.15) if u < 1 else -gw - 10
            cut = int(np.clip(x + gw - 30, 0, W))
            if u >= 1:
                return done(first)
            a[:, cut:] = first[:, cut:] if x + gw - 30 > 0 else first[:, cut:]
            return done(slide(a, giant, x, 110))
        return done(a)
    return n, draw


def big_bar(pics):
    """Шоколадка вплотную к камере: обёртка c03 на боку, на ней — та же наклейка с кодом. RGBA, цвет умножен на маску."""
    w = pics.wrapper
    hh = 1990
    ww = 2500
    flat = w.transpose(Image.ROTATE_90)                            # 1920 × 1080, швы слева и справа
    k = hh / 1080
    big = flat.resize((round(1920 * k), hh), Image.BICUBIC)
    half = ww // 2
    im = Image.new("RGB", (ww, hh))
    im.paste(big.crop((0, 0, half, hh)), (0, 0))
    im.paste(big.crop((big.width - (ww - half), 0, big.width, hh)), (half, 0))
    lab = Image.fromarray(done(label_view(pics, 540, 960, 1.0)[0])).crop((LX0, LY0, LX1, LY1))
    lab = lab.resize((1380, 760), Image.BICUBIC)
    im.paste(lab, (ww // 2 - 690, hh // 2 - 400))
    a = np.asarray(im, np.float32)[(hh - H) // 2:(hh - H) // 2 + H]
    al = np.ones((H, ww), np.float32)
    al[:, :26] *= np.linspace(0, 1, 26)
    al[:, -26:] *= np.linspace(1, 0, 26)
    return np.dstack([a * al[..., None], al]).astype(np.float32)


CLIPS = {"hook": hook, "beep": beep, "ride": ride, "bounce": bounce, "signal": signal, "digits": digits, "void": void, "memory": memory, "friend": friend}


# ---------- запуск ----------
def load_times(lang):
    f = HERE / f"times-{lang}-q.json"
    if f.exists():
        for k, v in json.loads(f.read_text(encoding="utf-8")).items():
            P[k].update(v)
        return f.name
    return "черновые времена P"


def peek(pics, out, name, sel):
    """Лист кадров одного клипа без записи видео."""
    n, draw = CLIPS[name](pics, P[name])
    fs = list(range(0, n, int(sel[0][5:]))) if sel and sel[0].startswith("step:") else [int(x) if int(x) >= 0 else n + int(x) for x in sel]
    cols = min(len(fs), 7)
    tw = 300 if len(fs) > 3 else 540
    th = tw * 16 // 9
    sheet = Image.new("RGB", (cols * (tw + 6), ((len(fs) + cols - 1) // cols) * (th + 6)), (30, 30, 34))
    for i, f in enumerate(fs):
        im = Image.fromarray(draw(f)).resize((tw, th), Image.LANCZOS)
        ImageDraw.Draw(im).text((8, th - 30), str(f), font=core.font(22), fill=(255, 255, 0), stroke_width=2, stroke_fill=(0, 0, 0))
        sheet.paste(im, ((i % cols) * (tw + 6), (i // cols) * (th + 6)))
    sheet.save(out, quality=90)
    print(out, name, "кадров в клипе", n, "показаны", fs)


def main():
    args = sys.argv[1:]
    if args and args[0] == "sounds":
        import sounds
        return sounds.main(EP / "audio/sfx", args[1:])
    if not args or args[0] not in ("ru", "en"):
        sys.exit(__doc__)
    lang, rest = args[0], args[1:]
    print("времена:", load_times(lang))
    pics = Pics(lang)
    if rest and rest[0].startswith("peek:"):
        return peek(pics, rest[0][5:], rest[1], rest[2:])
    for name in rest or ORDER:
        t0 = time.time()
        n, draw = CLIPS[name](pics, P[name])
        got = core.write_clip(EP / "overlays" / f"{name}-{lang}.mp4", (draw(f) for f in range(n + SPARE)), crf=13, preset="fast")
        print(f"{name:7s} {got} кадров, {time.time() - t0:.0f} с", flush=True)


if __name__ == "__main__":
    main()
