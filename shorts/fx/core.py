"""Общие кирпичи библиотеки приёмов: кадры, запись клипа, плавность, слои, свечение, текст, камера.

Кадр — массив numpy uint8 H×W×3 (RGB). Приёмы из соседних модулей — генераторы кадров: их можно вкладывать друг
в друга (снег поверх наезда камеры) и отдавать в write_clip().

Единицы. Все координаты и размеры в библиотеке — в пикселях кадра 1080×1920, «как на картинке выпуска».
Если кадр другого размера (проба 540×960), всё пересчитывается само по ширине кадра: k = ширина / 1080.
Исключение — низкоуровневые over(), place(), divide(): они работают в настоящих пикселях того, что им дали.

Значение во времени. Там, где параметр может меняться, годится либо постоянное значение (число или кортеж),
либо ключи — список [(кадр, значение), (кадр, значение, "плавность"), …]; см. track().
"""
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 24
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
YELLOW, INK, WHITE = (255, 217, 59), (20, 18, 16), (255, 255, 255)      # жёлтый ключевых слов, тёмная обводка — как в подписях


# ---------- плавность ----------
def ease(x):
    """Плавный разгон и торможение (3x² − 2x³) — та самая ease/smooth из скриптов выпусков."""
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def smooth(x):
    """Ещё мягче: в начале и в конце нет ни скорости, ни ускорения (6x⁵ − 15x⁴ + 10x³). Для камеры — без рывков."""
    x = np.clip(x, 0.0, 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def ease_in(x):
    """Медленный старт, быстрый конец."""
    return np.clip(x, 0.0, 1.0) ** 3


def ease_out(x):
    """Быстрый старт, мягкая остановка (подлёт света, пакетика, кольца)."""
    return 1 - (1 - np.clip(x, 0.0, 1.0)) ** 3


def overshoot(x, s=1.7):
    """Доезжает чуть дальше цели и возвращается — для всплывающих карточек и цифр."""
    x = np.clip(x, 0.0, 1.0) - 1
    return 1 + (s + 1) * x ** 3 + s * x * x


EASES = {"linear": lambda x: np.clip(x, 0.0, 1.0), "in": ease_in, "out": ease_out, "in_out": ease, "smooth": smooth,
         "overshoot": overshoot}


def easing(name):
    """Функция плавности по имени ("linear", "in", "out", "in_out", "smooth", "overshoot") или сама функция."""
    if callable(name):
        return name
    if name not in EASES:
        raise ValueError(f"не знаю плавность «{name}»; есть: {', '.join(EASES)}")
    return EASES[name]


def is_keys(v):
    """Ключи — это список, в котором лежат списки/кортежи: [(кадр, значение), …]. Точка (x, y) ключами не считается."""
    return isinstance(v, (list, tuple)) and len(v) > 0 and isinstance(v[0], (list, tuple))


def track(v, f):
    """Значение параметра на кадре f.

    v — постоянное значение или ключи [(кадр, значение[, плавность]), …]. До первого ключа держится первое значение,
    после последнего — последнее; между ключами значение идёт с плавностью ключа, К КОТОРОМУ идёт ("smooth", если не названа).
    Значение — число или кортеж чисел (точка, цвет).
    """
    if not is_keys(v):
        return v
    if f <= v[0][0]:
        return v[0][1]
    for a, b in zip(v, v[1:]):
        if f <= b[0]:
            t = float(easing(b[2] if len(b) > 2 else "smooth")((f - a[0]) / max(b[0] - a[0], 1e-9)))
            va, vb = np.asarray(a[1], dtype=np.float64), np.asarray(b[1], dtype=np.float64)
            out = va + (vb - va) * t
            return float(out) if out.ndim == 0 else tuple(out.tolist())
    return v[-1][1]


# ---------- кадры: загрузка, запись, чтение ----------
def scale_of(frame):
    """Во сколько раз кадр меньше (или больше) эталонного 1080×1920 — на это умножаются все размеры."""
    return frame.shape[1] / W


def load(path, size=(W, H)):
    """Картинка → кадр uint8 RGB размера size: вписывается с запасом и обрезается по центру (как делает сборщик).
    size=None — оставить как есть."""
    im = Image.open(path).convert("RGB")
    if size and im.size != tuple(size):
        s = max(size[0] / im.width, size[1] / im.height)
        im = im.resize((max(size[0], round(im.width * s)), max(size[1], round(im.height * s))), Image.LANCZOS)
        x, y = (im.width - size[0]) // 2, (im.height - size[1]) // 2
        im = im.crop((x, y, x + size[0], y + size[1]))
    return np.array(im)


def load_rgba(path, size=None):
    """Слой с прозрачностью → массив uint8 H×W×4; size — привести к размеру (без обрезки)."""
    im = Image.open(path).convert("RGBA")
    if size and im.size != tuple(size):
        im = im.resize(tuple(size), Image.LANCZOS)
    return np.array(im)


def as_frames(src, n=None):
    """Кадры из чего угодно: одна картинка (массив) повторяется n раз; поток кадров отдаётся как есть, но не длиннее n.
    Кадры не копируются — приёмы не должны портить то, что получили (и не портят: каждый отдаёт новый массив)."""
    if isinstance(src, np.ndarray):
        if n is None:
            raise ValueError("для одной картинки нужно число кадров n")
        for _ in range(n):
            yield src
    else:
        for i, frame in enumerate(src):
            if n is not None and i >= n:
                break
            yield frame


def write_clip(path, frames, fps=FPS, crf=14, preset="medium"):
    """Кадры → mp4 (libx264, yuv420p, 24 к/с). Возвращает число записанных кадров.

    Размер берётся из первого кадра (стороны должны быть чётными). Цвет не размечается — так же пишут клипы скрипты
    выпусков и так же сборщик кодирует картинки, поэтому на склейках цвет не скачет. Одинаковые подряд кадры (один
    и тот же объект) не пересчитываются в байты заново.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    proc, n, last, raw, shape = None, 0, None, b"", None
    try:
        for f in frames:
            if proc is None:
                shape = f.shape
                if f.ndim != 3 or shape[2] != 3 or shape[0] % 2 or shape[1] % 2:
                    raise ValueError(f"кадр должен быть H×W×3 с чётными сторонами, а пришёл {shape}")
                proc = subprocess.Popen(
                    ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                     "-s", f"{shape[1]}x{shape[0]}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", preset,
                     "-crf", str(crf), "-pix_fmt", "yuv420p", "-r", str(fps), str(path)],
                    stdin=subprocess.PIPE, stderr=subprocess.PIPE)
            if f is not last:
                if f.shape != shape or f.dtype != np.uint8:
                    raise ValueError(f"кадр {n}: {f.shape} {f.dtype}, а первый был {shape} uint8")
                raw, last = np.ascontiguousarray(f).tobytes(), f
            proc.stdin.write(raw)
            n += 1
    except BrokenPipeError:
        pass
    finally:
        if proc is not None:
            err = proc.communicate()[1].decode("utf-8", "replace")
            if proc.returncode:
                raise RuntimeError(f"ffmpeg не записал {path}:\n{err[-1500:]}")
    if n == 0:
        raise ValueError(f"{path}: не пришло ни одного кадра")
    return n


def clip_info(path):
    """(ширина, высота, число кадров) готового клипа."""
    out = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,nb_read_packets", "-of", "csv=p=0", str(path)],
                         check=True, capture_output=True, text=True).stdout.strip().strip(",")
    w, h, n = (int(x) for x in out.split(",")[:3])
    return w, h, n


def read_clip(path):
    """Кадры готового клипа (например, чтобы зациклить его через loop.crossfade)."""
    w, h, _ = clip_info(path)
    proc = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path), "-f", "rawvideo",
                             "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size = w * h * 3
    try:
        while True:
            raw = proc.stdout.read(size)
            if len(raw) < size:
                break
            yield np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 3)
    finally:                                            # читатель мог остановиться раньше конца клипа
        if proc.poll() is None:
            proc.kill()
        proc.stdout.close()
        proc.wait()


# ---------- слои с прозрачностью ----------
def over(base, layer, xy=(0, 0), opacity=1.0):
    """Кладёт слой RGBA (массив или картинка PIL) на кадр левым верхним углом в точку xy (настоящие пиксели).
    Возвращает новый кадр; то, что вылезло за край, обрезается."""
    layer = np.asarray(layer)
    out = base.copy()
    x, y = int(round(xy[0])), int(round(xy[1]))
    h, w = layer.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, out.shape[1]), min(y + h, out.shape[0])
    if x0 >= x1 or y0 >= y1 or opacity <= 0:
        return out
    part = layer[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32)
    a = part[..., 3:4] * (min(opacity, 1.0) / 255)
    dst = out[y0:y1, x0:x1].astype(np.float32)
    out[y0:y1, x0:x1] = (dst + (part[..., :3] - dst) * a + 0.5).astype(np.uint8)
    return out


def place(base, layer, center, grow=1.0, opacity=1.0):
    """Кладёт слой RGBA центром в точку center (настоящие пиксели); grow — во сколько раз его увеличить (подскок, всплытие)."""
    if grow != 1.0:
        im = layer if isinstance(layer, Image.Image) else Image.fromarray(np.asarray(layer), "RGBA")
        layer = im.resize((max(1, round(im.width * grow)), max(1, round(im.height * grow))), Image.LANCZOS)
    layer = np.asarray(layer)
    return over(base, layer, (center[0] - layer.shape[1] / 2, center[1] - layer.shape[0] / 2), opacity)


def glow(layer, radius, strength=1.0, color=None):
    """Свечение: под слой RGBA подкладывается его размытая копия (ореол точки на схеме орбиты, контур у ягод).
    Размер слоя не меняется — оставляй вокруг рисунка поля ≈ 3·radius. color — цвет ореола (по умолчанию средний цвет слоя)."""
    arr = np.asarray(layer)
    alpha = arr[..., 3].astype(np.float32)
    if color is None:
        wsum = max(float(alpha.sum()), 1.0)
        color = tuple(float((arr[..., c] * alpha).sum() / wsum) for c in range(3))
    halo_a = np.asarray(Image.fromarray(arr[..., 3]).filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32) * strength
    halo = np.empty(arr.shape, dtype=np.uint8)
    halo[..., :3] = np.asarray(color, dtype=np.float32).round().astype(np.uint8)
    halo[..., 3] = np.clip(halo_a, 0, 255).astype(np.uint8)
    return np.array(Image.alpha_composite(Image.fromarray(halo, "RGBA"), Image.fromarray(arr, "RGBA")))


_FONTS = {}


def font(px, file=FONT):
    """Шрифт нужного размера (Inter ExtraBold — тот же, что в подписях); загруженные запоминаются."""
    key = (file, round(px))
    if key not in _FONTS:
        if not Path(file).exists():
            raise FileNotFoundError(f"нет шрифта {file}")
        _FONTS[key] = ImageFont.truetype(file, key[1])
    return _FONTS[key]


def text(parts, size, fill=WHITE, stroke=None, stroke_fill=INK, shadow=True, file=FONT):
    """Надпись с тёмной обводкой и мягкой тенью → слой RGBA по размеру текста (размер и обводка — в настоящих пикселях).

    parts — строка или куски [(текст, цвет), …]: так жёлтым выделяется ключевое слово («≈ 90 мин»).
    Рисуется вдвое крупнее и уменьшается — края выходят гладкими.
    """
    if isinstance(parts, str):
        parts = [(parts, fill)]
    s = 2
    f = font(size * s, file)
    sw = round((size * 0.066 if stroke is None else stroke) * s)
    full = "".join(t for t, _ in parts)
    left, top, right, bottom = f.getbbox(full, stroke_width=sw)
    pad = round(size * 0.3 * s) + 2
    img = Image.new("RGBA", (right - left + 2 * pad, bottom - top + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    off = round(size * 0.066 * s)
    for lay, dy, flat, alpha in ((sh, off, (0, 0, 0), 150), (img, 0, None, 255)):
        if lay is sh and not shadow:
            continue
        d, cur = ImageDraw.Draw(lay), pad - left
        for part, col in parts:
            d.text((cur + dy // 2, pad - top + dy), part, font=f, fill=(*(flat or col), alpha),
                   stroke_width=sw, stroke_fill=(*(flat or stroke_fill), alpha))
            cur += f.getlength(part)
    out = Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(size * 0.04 * s)), img)
    return np.array(out.resize((max(1, out.width // s), max(1, out.height // s)), Image.LANCZOS))


def soft_mask(shape, ellipses=(), polys=(), boxes=(), blur=26, inside=True):
    """Мягкая маска 0…1 (float32 H×W) из фигур; координаты — в пикселях кадра 1080×1920.

    ellipses — (cx, cy, rx, ry); polys — [(x, y), …]; boxes — (x0, y0, x1, y1); blur — размытие края.
    inside=True — единица внутри фигур (что менять, что подсветить); False — единица снаружи (где идёт снег: не по герою).
    shape — кадр или (высота, ширина).
    """
    h, w = (shape.shape if isinstance(shape, np.ndarray) else tuple(shape))[:2]
    k = w / W
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    for cx, cy, rx, ry in ellipses:
        d.ellipse([(cx - rx) * k, (cy - ry) * k, (cx + rx) * k, (cy + ry) * k], fill=255)
    for poly in polys:
        d.polygon([(x * k, y * k) for x, y in poly], fill=255)
    for x0, y0, x1, y1 in boxes:
        d.rectangle([x0 * k, y0 * k, x1 * k, y1 * k], fill=255)
    if blur > 0:
        im = im.filter(ImageFilter.GaussianBlur(blur * k))
    m = np.asarray(im, dtype=np.float32) / 255
    return m if inside else 1 - m


def overlay_png(path, layer, center, size=(W, H)):
    """Слой RGBA → прозрачный PNG в полный кадр, рисунок центром в точке center. Такой файл сборщик накладывает сам
    (блок "overlays" настроек, точка 0,0) — так делаются подписи, разные для RU и EN, при общем видеоряде."""
    full = Image.new("RGBA", tuple(size), (0, 0, 0, 0))
    im = layer if isinstance(layer, Image.Image) else Image.fromarray(np.asarray(layer), "RGBA")
    x, y = round(center[0] - im.width / 2), round(center[1] - im.height / 2)
    full.alpha_composite(im, (max(x, 0), max(y, 0)), (max(-x, 0), max(-y, 0)))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    full.save(path)
    return (x, y, x + im.width, y + im.height)


def divide(a, b, d, line=6.0, color=WHITE, glow=0.0, shade=0.0, soft=1.5):
    """Два кадра по полю расстояний d (float32 H×W, настоящие пиксели): где d > 0 — кадр b, где d < 0 — кадр a.

    По границе d = 0 идёт линия толщиной line цвета color; glow — радиус её свечения, shade — ширина лёгкой тени
    по обе стороны (как у линии сравнения лето/зима). На этом стоят разделённый экран, рентген-окно и бегущая полоса.
    """
    out = np.where((d > 0)[..., None], b, a)
    lim = max(line / 2 + 1, soft, 4 * glow, shade) + 1
    near = np.abs(d) < lim
    if not near.any():
        return out
    dn = d[near][:, None]
    fa, fb = a[near].astype(np.float32), b[near].astype(np.float32)
    px = fa + (fb - fa) * ease(dn / max(soft, 1e-3) + 0.5)
    ad = np.abs(dn)
    col = np.asarray(color, dtype=np.float32)
    if shade > 0:
        px *= 1 - 0.35 * ease(1 - ad / shade)
    if glow > 0:
        px += (col - px) * (0.8 * np.exp(-ad / glow))
    if line > 0:
        m = ease(line / 2 + 1 - ad)
        px = px * (1 - m) + col * m
    out[near] = np.clip(px + 0.5, 0, 255).astype(np.uint8)
    return out


def line_field(frame, axis="x", tilt=0.0):
    """Поле расстояний до прямой для divide(): возвращает функцию d(pos), pos — где стоит прямая (настоящие пиксели).

    axis="x" — прямая вертикальная и ездит по горизонтали: d > 0 справа от неё; axis="y" — горизонтальная: d > 0 под ней.
    tilt — наклон в градусах (прямая проходит через середину кадра по другой оси).
    """
    h, w = frame.shape[:2]
    co, si = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    xs, ys = np.arange(w, dtype=np.float32)[None, :], np.arange(h, dtype=np.float32)[:, None]
    base = (xs * co + (ys - h / 2) * si) if axis == "x" else (ys * co + (xs - w / 2) * si)
    base = np.ascontiguousarray(np.broadcast_to(base, (h, w)))
    return lambda pos: base - pos * co


# ---------- камера ----------
def shot(img, cx, cy, zoom, size=None):
    """Один кадр камеры: окно картинки с центром (cx, cy) и увеличением zoom.

    Координаты — в единицах кадра 1080 (картинка может быть крупнее кадра — тогда наезд резче). Границы окна дробные,
    пересчёт LANCZOS — движение идёт с точностью до долей пикселя, без дрожания. Окно не выходит за край картинки.
    size — (ширина, высота) результата; по умолчанию размер самой картинки.
    """
    pil = img if isinstance(img, Image.Image) else Image.fromarray(img)
    iw, ih = pil.size
    ow, oh = size or (iw, ih)
    u = iw / W
    w = iw / max(zoom, 1e-6)
    h = w * oh / ow
    if h > ih:                                          # картинка у́же кадра — показываем столько, сколько есть
        w, h = ih * ow / oh, ih
    x0 = min(max(cx * u - w / 2, 0), iw - w)
    y0 = min(max(cy * u - h / 2, 0), ih - h)
    return np.asarray(pil.resize((ow, oh), Image.LANCZOS, box=(x0, y0, x0 + w, y0 + h)))


def zoom_at(point, zoom, size=(W, H)):
    """Положение камеры (cx, cy, zoom), при котором точка point остаётся на своём месте экрана при любом увеличении.
    Два таких ключа дают чистый «наезд в точку» без сдвига картинки: [(0, *zoom_at(p, 1.0)), (47, *zoom_at(p, 1.6))]."""
    return (point[0] + (size[0] / 2 - point[0]) / zoom, point[1] + (size[1] / 2 - point[1]) / zoom, zoom)


def camera_at(keys, f, frame_wh=(W, H)):
    """Где камера на кадре f: (cx, cy, zoom). keys — [(кадр, cx, cy, zoom[, плавность]), …].

    Масштаб между ключами меняется в логарифме (наезд идёт ровно, как у конверта Санты), а центр окна — вслед за
    масштабом, так что любой переход между двумя ключами — точное подобие вокруг одной точки: картинку не «водит».
    Плавность по умолчанию "smooth": камера трогается и останавливается без рывка.
    """
    hw, hh = frame_wh[0] / 2, frame_wh[1] / 2

    def fit(key):                                       # окно ключа не должно вылезать за картинку
        z = max(float(key[3]), 1.0)
        return (min(max(key[1], hw / z), frame_wh[0] - hw / z), min(max(key[2], hh / z), frame_wh[1] - hh / z), z)

    if f <= keys[0][0]:
        return fit(keys[0])
    for a, b in zip(keys, keys[1:]):
        if f <= b[0]:
            t = float(easing(b[4] if len(b) > 4 else "smooth")((f - a[0]) / max(b[0] - a[0], 1e-9)))
            (ax, ay, az), (bx, by, bz) = fit(a), fit(b)
            z = math.exp(math.log(az) + (math.log(bz) - math.log(az)) * t)
            tau = (1 / z - 1 / az) / (1 / bz - 1 / az) if abs(bz - az) > 1e-6 else t
            return (ax + (bx - ax) * tau, ay + (by - ay) * tau, z)
    return fit(keys[-1])


def camera(src, n=None, keys=((0, W / 2, H / 2, 1.0),), size=None):
    """Движение камеры по картинке (или по потоку кадров) через ключи [(кадр, cx, cy, zoom[, плавность]), …].

    (cx, cy) — куда смотрит камера, в пикселях кадра 1080×1920; zoom 1.0 — картинка целиком. Наезд, отъезд, панорама
    и их цепочки: между ключами — плавный разгон и торможение. Постоянная скорость (как наезд у сборщика) — "linear".
    """
    for i, frame in enumerate(as_frames(src, n)):
        ih, iw = frame.shape[:2]
        cx, cy, z = camera_at(keys, i, (W, W * ih / iw))
        yield shot(frame, cx, cy, z, size)


def camera_move(src, n, start, end, ease="smooth", size=None):
    """Один ход камеры за n кадров: от start = (cx, cy, zoom) к end = (cx, cy, zoom)."""
    return camera(src, n, [(0, *start), (n - 1, *end, ease)], size)
