"""Частицы поверх картинки: снег, капли дождя, пар/дыхание, пыль в луче, искры.

Выросло из shorts/06-nose/build/snow.py (снег слоями, маска «не по герою») и лучиков «хлоп» у ягод (03-grapes).
Всё случайное берётся из seed: тот же seed — те же кадры. Картинка под частицами не меняется.

Общие параметры:
  src     картинка (массив) или поток кадров — частицы можно положить поверх наезда камеры;
  n       сколько кадров (для потока можно не задавать);
  count   сколько частиц; speed — множитель скорости; wind — снос вбок, px/с (минус — влево);
  area    (x0, y0, x1, y1) — где они есть (по умолчанию весь кадр); mask — маска 0…1 от core.soft_mask()
          (например inside=False по фигуре героя — снег идёт только за ним);
  seed    зерно случайности.
Координаты и размеры — в пикселях кадра 1080×1920.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .core import FPS, H, W, as_frames, scale_of

SNOW_COLOR, RAIN_COLOR, STEAM_COLOR, DUST_COLOR, SPARK_COLOR = (236, 243, 255), (205, 222, 255), (255, 255, 255), (255, 240, 205), (255, 196, 84)

# Слои снега: доля от count, радиус, размытие края, скорость падения (px/с), непрозрачность — числа из выпуска про нос
SNOW_LAYERS = (
    (0.70, (1.1, 2.2), 0.9, (95, 150), (0.45, 0.80)),       # дальний
    (0.27, (2.6, 4.4), 1.7, (170, 250), (0.50, 0.82)),      # средний
    (0.03, (6.5, 10.0), 5.0, (300, 380), (0.16, 0.26)),     # ближний, не в фокусе
)
RAIN_LAYERS = (
    (0.65, (0.9, 1.4), 0.8, (1000, 1350), (0.22, 0.42)),
    (0.35, (1.4, 2.1), 1.0, (1400, 1800), (0.32, 0.55)),
)


def _splat(buf, x, y, r, soft, alpha, tx=0.0, ty=0.0):
    """Мягкая точка радиуса r (край размыт на soft) в буфер прозрачности — с точностью до долей пикселя.
    (tx, ty) — хвост: точка вытягивается в каплю/штрих, к концу хвоста сужается и гаснет. Частицы не складываются, а
    берутся по максимуму — там, где они перекрылись, нет пересвета."""
    pad = r + soft + 1.0
    x0, x1 = int(math.floor(min(x, x + tx) - pad)), int(math.ceil(max(x, x + tx) + pad)) + 1
    y0, y1 = int(math.floor(min(y, y + ty) - pad)), int(math.ceil(max(y, y + ty) + pad)) + 1
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, buf.shape[1]), min(y1, buf.shape[0])
    if x0 >= x1 or y0 >= y1:
        return
    dx = np.arange(x0, x1, dtype=np.float32) - x
    dy = (np.arange(y0, y1, dtype=np.float32) - y)[:, None]
    soft = max(soft, 0.5)
    if tx == 0.0 and ty == 0.0:
        s = np.clip((r - np.hypot(dx, dy)) / soft + 0.5, 0, 1) * alpha
    else:
        h = np.clip((dx * tx + dy * ty) / (tx * tx + ty * ty), 0, 1)              # доля пути вдоль хвоста
        s = np.clip((r * (1 - 0.6 * h) - np.hypot(dx - h * tx, dy - h * ty)) / soft + 0.5, 0, 1) * (alpha * (1 - 0.75 * h))
    view = buf[y0:y1, x0:x1]
    np.maximum(view, s, out=view)


def _where(frame, area, mask):
    """Масштаб кадра, область в настоящих пикселях и маска видимости (None — видно везде)."""
    k = scale_of(frame)
    h, w = frame.shape[:2]
    box = (0.0, 0.0, float(w), float(h)) if area is None else tuple(v * k for v in area)
    vis = None
    if area is not None:                                       # у края области частицы гаснут плавно
        im = Image.new("L", (w, h), 0)
        ImageDraw.Draw(im).rectangle(box, fill=255)
        vis = np.asarray(im.filter(ImageFilter.GaussianBlur(18 * k)), dtype=np.float32) / 255
    if mask is not None:
        if mask.shape[:2] != (h, w):
            raise ValueError(f"маска {mask.shape[:2]} не по размеру кадра {(h, w)}")
        vis = mask if vis is None else vis * mask
    return k, box, vis


def _paint(frame, buf, vis, color):
    """Кадр, перекрашенный к цвету частиц там, где буфер не пуст."""
    a = buf if vis is None else buf * vis
    img = frame.astype(np.float32)
    img += (np.asarray(color, dtype=np.float32) - img) * a[..., None]
    return np.clip(img + 0.5, 0, 255).astype(np.uint8)


def _falling(src, n, layers, count, speed, wind, area, mask, seed, color, streak=0.0, sway=(5, 14)):
    """Частицы, которые летят через область сверху вниз и появляются снова сверху (снег, дождь)."""
    state = None
    for i, frame in enumerate(as_frames(src, n)):
        if state is None:
            k, box, vis = _where(frame, area, mask)
            rng = np.random.default_rng(seed)
            mx, my = 120 * k, 60 * k                                   # запас за краем: появление и уход не видны
            lx, ly = box[2] - box[0] + 2 * mx, box[3] - box[1] + 2 * my
            share_of_frame = (box[2] - box[0]) * (box[3] - box[1]) / (frame.shape[0] * frame.shape[1])
            parts = []
            for share, rr, soft, vv, aa in layers:
                for _ in range(round(count * share * share_of_frame)):
                    parts.append((rng.uniform(0, lx), rng.uniform(0, ly), rng.uniform(*vv) * speed * k, rng.uniform(*rr) * k, soft * k,
                                  rng.uniform(*aa), rng.uniform(*sway) * k, rng.uniform(1.6, 3.2), rng.uniform(0, 2 * math.pi)))
            state = (k, box, vis, mx, my, lx, ly, parts)
        k, box, vis, mx, my, lx, ly, parts = state
        t = i / FPS
        buf = np.zeros(frame.shape[:2], dtype=np.float32)
        for x0, y0, v, r, soft, alpha, amp, per, ph in parts:
            s = (y0 + v * t) % ly                                      # сколько пролетела с момента появления наверху
            x = (x0 + wind * k * (s / v) + amp * math.sin(2 * math.pi * t / per + ph)) % lx - mx + box[0]
            y = s - my + box[1]
            if streak:                                                 # штрих против движения: путь капли за долю кадра
                _splat(buf, x, y, r, soft, alpha, -wind * k * streak / FPS, -v * streak / FPS)
            else:
                _splat(buf, x, y, r, soft, alpha)
        yield _paint(frame, buf, vis, color)


def snow(src, n=None, count=284, speed=1.0, wind=-28.0, area=None, mask=None, seed=11, color=SNOW_COLOR, layers=SNOW_LAYERS):
    """Падающий снег в три слоя по глубине (мелкий дальний, средний, редкие крупные хлопья не в фокусе).
    Снежинки покачиваются и сносятся ветром. Чтобы снег шёл только за героем — mask от core.soft_mask(…, inside=False)."""
    return _falling(src, n, layers, count, speed, wind, area, mask, seed, color)


def drops(src, n=None, count=130, speed=1.0, wind=-90.0, length=1.0, area=None, mask=None, seed=5, color=RAIN_COLOR,
          layers=RAIN_LAYERS):
    """Капли дождя: быстрые наклонные штрихи. length — длина штриха (1.0 — путь капли за полкадра)."""
    return _falling(src, n, layers, count, speed, wind, area, mask, seed, color, streak=0.5 * length, sway=(0, 0))


def _living(src, n, count, seed, color, mask, make, draw, loop, res=1):
    """Частицы со сроком жизни: родилась, прожила, погасла (пар, пыль, искры).

    make(rng, k) → словарь частицы (всё в настоящих пикселях кадра) с полями born и life в секундах;
    draw(buf, p, age, s) рисует её в буфер, s — во сколько раз буфер мельче кадра (пар мягкий — считается в четверть размера).
    loop=True — срок жизни подгоняется так, чтобы через n кадров всё в точности повторилось (клип замыкается в кольцо).
    """
    state = None
    for i, frame in enumerate(as_frames(src, n)):
        if state is None:
            k, _, vis = _where(frame, None, mask)
            rng = np.random.default_rng(seed)
            parts = [make(rng, k) for _ in range(count)]
            if loop:
                if n is None:
                    raise ValueError("loop=True: нужно число кадров n")
                for p in parts:
                    p["life"] = (n / FPS) / max(1, round((n / FPS) / p["life"]))
            state = (vis, parts)
        vis, parts = state
        t = i / FPS
        h, w = frame.shape[:2]
        buf = np.zeros((math.ceil(h / res), math.ceil(w / res)), dtype=np.float32)
        for p in parts:
            age = t - p["born"]
            if p["again"]:
                age %= p["life"]                                       # погасла — родилась снова на том же месте
            if 0 <= age < p["life"]:
                draw(buf, p, age, 1 / res)
        if res != 1:
            buf = np.asarray(Image.fromarray(buf, "F").resize((w, h), Image.BICUBIC), dtype=np.float32).clip(0, 1)
        yield _paint(frame, buf, vis, color)


def _blob(buf, x, y, r, alpha):
    """Мягкое облачко (гауссово пятно); облачка складываются как слои дыма, без пересвета."""
    sig = max(r / 1.6, 0.6)
    pad = 2.6 * sig
    x0, x1 = max(int(x - pad), 0), min(int(x + pad) + 2, buf.shape[1])
    y0, y1 = max(int(y - pad), 0), min(int(y + pad) + 2, buf.shape[0])
    if x0 >= x1 or y0 >= y1:
        return
    gx = np.exp(-((np.arange(x0, x1, dtype=np.float32) - x) ** 2) / (2 * sig * sig))
    gy = np.exp(-((np.arange(y0, y1, dtype=np.float32) - y) ** 2) / (2 * sig * sig))[:, None]
    view = buf[y0:y1, x0:x1]
    view += (1 - view) * (alpha * gy * gx)


def steam(src, n=None, origin=(W / 2, H / 2), count=26, speed=1.0, wind=0.0, direction=-90.0, spread=24.0, size=1.0,
          life=(1.3, 2.3), opacity=0.42, at=None, mask=None, seed=3, color=STEAM_COLOR, loop=False):
    """Пар или дыхание: мягкие облачка выходят из точки, плывут, растут и тают.

    origin — точка (x, y) или полоска (x0, y0, x1, y1), откуда идёт пар (край чашки, рот);
    direction — куда, в градусах (−90 вверх, 0 вправо, 180 влево); spread — разброс направлений; size — крупность облачков;
    life — сколько секунд живёт облачко (от, до); opacity — плотность;
    at — None: пар идёт всё время; (кадр_от, кадр_до): один выдох — облачка рождаются только в этом промежутке;
    loop=True — клип из n кадров замыкается в кольцо без шва (только при at=None).
    """
    window = None if at is None else (at[0] / FPS, at[1] / FPS)

    def make(rng, k):
        ang = math.radians(direction + rng.uniform(-spread, spread))
        v = rng.uniform(70, 120) * speed * k
        d = rng.uniform(*life)
        ox, oy = origin if len(origin) == 2 else (rng.uniform(origin[0], origin[2]), rng.uniform(origin[1], origin[3]))
        return {"born": rng.uniform(-d, 0) if window is None else rng.uniform(*window), "life": d, "again": window is None,
                "x": ox * k, "y": oy * k, "vx": math.cos(ang) * v + wind * k, "vy": math.sin(ang) * v,
                "nx": -math.sin(ang), "ny": math.cos(ang),            # поперёк хода — туда облачко покачивает
                "r0": rng.uniform(16, 26) * size * k, "grow": rng.uniform(38, 70) * size * k, "a": rng.uniform(0.55, 1.0) * opacity,
                "amp": rng.uniform(6, 18) * k, "per": rng.uniform(1.1, 2.2), "ph": rng.uniform(0, 2 * math.pi)}

    def draw(buf, p, age, s):
        q = age / p["life"]
        fade = min(q / 0.14, 1.0) * (1 - q) ** 1.4                      # быстро проявилось, долго тает
        path = age * (1 - 0.45 * q)                                    # облачко замедляется
        sw = p["amp"] * math.sin(2 * math.pi * age / p["per"] + p["ph"]) * q
        _blob(buf, (p["x"] + p["vx"] * path + p["nx"] * sw) * s, (p["y"] + p["vy"] * path + p["ny"] * sw) * s,
              (p["r0"] + p["grow"] * age) * s, p["a"] * fade)

    return _living(src, n, count, seed, color, mask, make, draw, loop and window is None, res=4)


def dust(src, n=None, count=70, speed=1.0, wind=10.0, size=1.0, area=None, mask=None, seed=8, color=DUST_COLOR, loop=False):
    """Пылинки в луче света: мелкие точки медленно плывут и мерцают. loop=True — клип из n кадров замыкается в кольцо без шва.

    Пылинки светлые и прибавляют свет, поэтому видны на тёмном и среднем фоне; на светлой стене их почти нет — как в жизни.
    size — множитель размера (1.5–2 для крупного плана)."""
    box = (0, 0, W, H) if area is None else area

    def make(rng, k):
        ang = rng.uniform(0, 2 * math.pi)
        v = rng.uniform(6, 26) * speed * k
        d = rng.uniform(2.2, 4.5)
        big = rng.random() < 0.18                                      # редкие крупные — ближе к зрителю и не в фокусе
        return {"born": rng.uniform(-d, 0), "life": d, "again": True,
                "x": rng.uniform(box[0], box[2]) * k, "y": rng.uniform(box[1], box[3]) * k,
                "vx": math.cos(ang) * v + wind * k, "vy": math.sin(ang) * v - 6 * speed * k,
                "r": (rng.uniform(4.5, 8.0) if big else rng.uniform(1.6, 3.2)) * k * size, "soft": (3.5 if big else 1.2) * k * size,
                "a": rng.uniform(0.22, 0.40) if big else rng.uniform(0.55, 0.95), "tw": int(rng.integers(1, 4)), "ph": rng.uniform(0, 2 * math.pi)}

    def draw(buf, p, age, s):
        q = age / p["life"]
        twinkle = 0.72 + 0.28 * math.sin(2 * math.pi * p["tw"] * q + p["ph"])      # целое число мерцаний за жизнь — петля не рвётся
        _splat(buf, p["x"] + p["vx"] * age, p["y"] + p["vy"] * age, p["r"], p["soft"], p["a"] * math.sin(math.pi * q) ** 0.8 * twinkle)

    return _living(src, n, count, seed, color, mask, make, draw, loop)


def sparks(src, n=None, origin=(W / 2, H / 2), count=40, speed=1.0, wind=0.0, direction=-90.0, spread=180.0, gravity=900.0,
           life=(0.35, 0.9), at=0, mask=None, seed=4, color=SPARK_COLOR):
    """Искры из точки: разлетаются, падают под тяжестью и гаснут; у каждой короткий хвост и ореол.

    at — кадр вспышки (все искры разом: «хлоп», салют) или None — искры сыплются всё время;
    direction и spread — куда и как широко летят (spread=180 — во все стороны); gravity — тяжесть, px/с².
    """
    def make(rng, k):
        ang = math.radians(direction + rng.uniform(-spread, spread))
        v = rng.uniform(260, 720) * speed * k
        d = rng.uniform(*life)
        return {"born": at / FPS if at is not None else rng.uniform(-d, 0), "life": d, "again": at is None,
                "x": origin[0] * k, "y": origin[1] * k, "vx": math.cos(ang) * v + wind * k, "vy": math.sin(ang) * v,
                "g": gravity * k, "r": rng.uniform(2.4, 4.4) * k, "soft": 1.2 * k, "a": rng.uniform(0.75, 1.0)}

    def draw(buf, p, age, s):
        q = age / p["life"]
        drag = 1 - 0.35 * q                                            # воздух тормозит
        x = p["x"] + p["vx"] * age * drag
        y = p["y"] + p["vy"] * age * drag + 0.5 * p["g"] * age * age
        vx, vy = p["vx"] * drag, p["vy"] * drag + p["g"] * age
        a = p["a"] * (1 - q) ** 1.3
        _splat(buf, x, y, p["r"] * 2.4, p["r"] * 3.0, a * 0.4)           # ореол
        _splat(buf, x, y, p["r"] * (1 - 0.4 * q), p["soft"], a, -vx * 0.035, -vy * 0.035)

    return _living(src, n, count, seed, color, mask, make, draw, loop=False)
