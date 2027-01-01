#!/usr/bin/env python3
"""Всё, что в выпуске «Почему зимой всё бьётся током?» рисуется в монтаже. Локально и бесплатно: Pillow, numpy, ffmpeg.

    python3 -I shorts/07-static/build/draw.py ru                 # пять клипов языка и звуки
    python3 -I shorts/07-static/build/draw.py en s2 s4           # только названные сцены (s1…s5, sfx)
    python3 -I shorts/07-static/build/draw.py ru --half <папка>  # проба 540×960 в папку вне репозитория

Что получается (в папке выпуска):
  overlays/s1-sweater-<язык>.mp4   свитер натянут до носа, по шерсти бегут искорки → рывок: свитер стянут, волосы дыбом,
                                   перед словом «треск» — вспышка треска.
  overlays/s2-knob-<язык>.mp4      палец едет к ручке, искра (ломаная дуга), стоп-кадр с кольцом, рука отдёрнута.
  overlays/s3-charged-<язык>.mp4   заряды «−» выскакивают на свитере, шкала растёт, герой моргает; разделённый экран
                                   лето / зима: слева заряды уплывают во влажный воздух (капли), шкала падает; справа
                                   копятся до предела — волосы дыбом; потом заряды бегут по руке в ладонь, камера влетает в руку.
  overlays/s4-finger-<язык>.mp4    палец крупно: заряды бегут к кончику, искра, шкала падает в ноль, рука отдёрнута.
  overlays/s5-highfive-<язык>.mp4  «Дай пять!»: подмена 04 → 05, искра между ладонями, встряска, возврат к первому кадру.
  audio/sfx/*.wav                  треск, щелчок искры, тихий щелчок шкалы, взмах (синтез, чужих записей нет).

Видеоряд без букв и слов — общий для RU и EN; у языков разное только время событий. Оно берётся из
build/<язык>-q.json: границы сегментов и блок "_draw" (времена слов). Порядок: правится build/<язык>.json →
build/question.py (вопрос в начало) → этот скрипт → `python3 -I shorts/build/story.py <язык>-q shorts/07-static <куда>`.

Дополнительные кадры подхватываются сами, если файл лежит в frames/ (без них всё работает на пяти основных):
  01a-sweater-start.png   первое действие: свитер ещё на носу → подмена на 01-sweater на слове «свитер»;
  02b-knob-ouch.png       рука отдёрнулась — вместо сдвига кисти после искры;
  03b-charged-max.png     волосы дыбом, когда шкала дошла до предела;
  03c-blink.png           моргание героя;
  03s-summer.png          летняя половина разделённого экрана (вместо перекраски 03-charged).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.dont_write_bytecode = True                                  # не плодить __pycache__ в репозитории
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))    # папка shorts/ (с -I её нет в путях)
from fx import core, freeze, hud, keyframes, loop, particles, sound, split  # noqa: E402

EP = Path(__file__).resolve().parent.parent
FR = EP / "frames"
W, H, FPS = core.W, core.H, core.FPS

args = sys.argv[1:]
OUT_DIR = EP / "overlays"
HALF = "--half" in args
if HALF:
    OUT_DIR = Path(args[args.index("--half") + 1]).resolve()
    del args[args.index("--half"):args.index("--half") + 2]
if not args or args[0] not in ("ru", "en"):
    sys.exit(__doc__)
LANG, WANT = args[0], set(args[1:])
SIZE = (W // 2, H // 2) if HALF else (W, H)
K = SIZE[0] / W                                                 # все координаты ниже — в пикселях кадра 1080×1920

NEG, POS = (58, 150, 255), (255, 140, 46)                       # «−» синий, «+» оранжевый
ARC = (120, 160, 255)                                           # ореол искры
SPARK = (196, 218, 255)
EXT1, EXT3 = 170, 250                                           # на столько кадры 01 и 03 достроены стеной вверх


# ---------- время: то же, что считает shorts/build/story.py ----------
def timeline(cfg):
    """when(v) — время готового ролика для записи из настроек — и длина ролика."""
    cuts = sorted(cfg["cuts"])

    def T(t):
        return t - sum(min(max(t - a, 0), b - a) for a, b in cuts)

    split_t, a_end = T(cfg["split"]), T(cfg["a_end"])
    puck_at = a_end + cfg.get("puck_gap", 0.22)
    puck_len = cfg["puck_len"] if cfg.get("puck") else 0.0
    b_at = puck_at + puck_len + cfg.get("b_gap", 0.45)
    end = b_at + (T(cfg["speech_end"]) - split_t) + cfg.get("tail", 0.85)
    anchor = {"start": 0.0, "a_end": a_end, "puck": puck_at, "puck_end": puck_at + puck_len, "b": b_at,
              "speech_end": b_at + T(cfg["speech_end"]) - split_t, "end": end}
    cap_at = []

    def TT(t):
        return T(t) if t < cfg["split"] else b_at + (T(t) - split_t)

    def when(v):
        if isinstance(v, dict):
            base = TT(v["src"]) if "src" in v else cap_at[v["cap"] - 1] if "cap" in v else anchor[v["at"]]
            return base + v.get("d", 0.0)
        return anchor[v] if isinstance(v, str) else float(v)

    for cap in cfg["captions"]:
        cap_at.append(when(cap[0]))
    return when, end


def segment_frames(cfg, when, end):
    """Первый кадр и число кадров каждого сегмента — как в сборщике."""
    total, f0, out = round(end * FPS), 0, []
    for s in cfg["segments"]:
        still = "img" in s or "frame" in s
        a, b = (s["frames"] + [None])[:2] if "frames" in s else (s.get("frame"), None)
        if still or b is None:
            n = round(when(s.get("until", "end")) * FPS) - f0
        elif b == "end":
            n = total - f0
        else:
            n = b - a + 1
        n = min(n, total - f0)
        out.append((f0, n))
        f0 += n
    return out


# ---------- мелочи ----------
def pic(name):
    """Картинка выпуска в размере кадра или None, если её (пока) нет."""
    p = FR / name
    return core.load(p, SIZE) if p.exists() else None


def sm(x):
    return float(core.smooth(x))


def mix(a, b, t):
    if t <= 0:
        return a
    if t >= 1:
        return b
    return np.clip(a.astype(np.float32) * (1 - t) + b.astype(np.float32) * t + 0.5, 0, 255).astype(np.uint8)


def gate(src, fn, a=0, b=None):
    """Приём fn(поток) виден только на кадрах a…b−1; номера кадров внутри fn — те же, что у потока."""
    keep = []

    def tap():
        for f in src:
            keep.append(f)
            yield f

    for i, out in enumerate(fn(tap())):
        orig = keep.pop(0)
        yield out if i >= a and (b is None or i < b) else orig


def blit(out, sprite, cx, cy, opacity=1.0):
    """Слой RGBA центром в (cx, cy) настоящих пикселей — прямо в кадр out (без копии)."""
    h, w = sprite.shape[:2]
    x, y = int(round(cx - w / 2)), int(round(cy - h / 2))
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, out.shape[1]), min(y + h, out.shape[0])
    if x0 >= x1 or y0 >= y1 or opacity <= 0:
        return
    part = sprite[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32)
    a = part[..., 3:4] * (min(opacity, 1.0) / 255)
    dst = out[y0:y1, x0:x1].astype(np.float32)
    out[y0:y1, x0:x1] = (dst + (part[..., :3] - dst) * a + 0.5).astype(np.uint8)


def along(pts, u):
    """Точка на ломаной pts на доле пути u (0…1)."""
    seg = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    left = min(max(u, 0.0), 1.0) * sum(seg)
    for j, s in enumerate(seg):
        if left <= s or j == len(seg) - 1:
            t = min(left / max(s, 1e-6), 1.0)
            a, b = pts[j], pts[j + 1]
            return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        left -= s
    return pts[-1]


def extend_up(im, ext):
    """Картинка, достроенная вверх на ext пикселей кадра 1080 зеркальной копией своего верха (там ровная стена):
    камере есть куда подняться, и герой встаёт ниже полосы подписей."""
    e = round(ext * K)
    return np.concatenate([im[:e][::-1], im])


# ---------- значки: «−», «+», капля, солнце, снежинка, молния ----------
_SPR = {}


def _icon(side, paint, color, edge=2.6, halo=0.0, s=4):
    """Значок: paint(d, s) рисует белым по маске (side × side настоящих пикселей, в s раз крупнее) → слой RGBA
    с тёмной каймой; halo — радиус свечения цвета значка."""
    m = Image.new("L", (side * s, side * s), 0)
    paint(ImageDraw.Draw(m), s)
    lay = np.zeros((side * s, side * s, 4), dtype=np.uint8)
    if edge > 0:
        g = max(3, int(edge * K * s) * 2 + 1)
        rim = m.filter(ImageFilter.MaxFilter(g)).filter(ImageFilter.GaussianBlur(0.6 * s))
        lay[..., :3] = core.INK
        lay[..., 3] = (np.asarray(rim, dtype=np.float32) * 0.85).astype(np.uint8)
    top = np.zeros_like(lay)
    top[..., :3] = color
    top[..., 3] = np.asarray(m)
    im = Image.alpha_composite(Image.fromarray(lay, "RGBA"), Image.fromarray(top, "RGBA")).resize((side, side), Image.LANCZOS)
    return core.glow(np.array(im), halo * K, 1.5, color) if halo else np.array(im)


def badge(sign, r=17.0, grow=1.0):
    """Значок заряда: цветной кружок со знаком. r — радиус в пикселях кадра 1080."""
    key = ("badge", sign, round(r * grow * K, 1))
    if key not in _SPR:
        R = key[2]
        side = int(R * 2 + 26 * K + 8) // 2 * 2
        c = side / 2

        def disc(d, s):
            d.ellipse([(c - R) * s, (c - R) * s, (c + R) * s, (c + R) * s], fill=255)

        def glyph(d, s):
            a, t = R * 0.58, R * 0.17
            d.rounded_rectangle([(c - a) * s, (c - t) * s, (c + a) * s, (c + t) * s], radius=t * s, fill=255)
            if sign == "+":
                d.rounded_rectangle([(c - t) * s, (c - a) * s, (c + t) * s, (c + a) * s], radius=t * s, fill=255)

        base = _icon(side, disc, NEG if sign == "-" else POS, edge=2.2, halo=7)
        mark = _icon(side, glyph, core.WHITE, edge=0.0)
        _SPR[key] = np.array(Image.alpha_composite(Image.fromarray(base, "RGBA"), Image.fromarray(mark, "RGBA")))
    return _SPR[key]


def drop_sprite(size=30.0):
    key = ("drop", round(size * K, 1))
    if key not in _SPR:
        hgt = key[1]
        side = int(hgt * 1.5 + 8) // 2 * 2
        c = side / 2
        r = hgt * 0.34

        def shape(d, s):
            cy = c + hgt * 0.16
            d.ellipse([(c - r) * s, (cy - r) * s, (c + r) * s, (cy + r) * s], fill=255)
            d.polygon([((c - r * 0.93) * s, (cy - r * 0.35) * s), (c * s, (cy - hgt * 0.66) * s), ((c + r * 0.93) * s, (cy - r * 0.35) * s)], fill=255)

        def shine(d, s):
            cy = c + hgt * 0.16
            d.ellipse([(c - r * 0.55) * s, (cy - r * 0.45) * s, (c - r * 0.1) * s, (cy + r * 0.15) * s], fill=255)

        base = _icon(side, shape, (150, 208, 255), edge=1.6)
        top = _icon(side, shine, core.WHITE, edge=0.0)
        top[..., 3] = (top[..., 3] * 0.8).astype(np.uint8)
        _SPR[key] = np.array(Image.alpha_composite(Image.fromarray(base, "RGBA"), Image.fromarray(top, "RGBA")))
    return _SPR[key]


def sun_sprite(r=30.0):
    R = r * K
    side = int(R * 4.2) // 2 * 2
    c = side / 2

    def shape(d, s):
        d.ellipse([(c - R) * s, (c - R) * s, (c + R) * s, (c + R) * s], fill=255)
        for j in range(8):
            a = math.pi * j / 4
            p0 = (c + math.cos(a) * R * 1.32, c + math.sin(a) * R * 1.32)
            p1 = (c + math.cos(a) * R * 1.82, c + math.sin(a) * R * 1.82)
            d.line([(p0[0] * s, p0[1] * s), (p1[0] * s, p1[1] * s)], fill=255, width=round(R * 0.26 * s))

    return _icon(side, shape, (255, 206, 64), edge=2.6, halo=8)


def flake_sprite(r=46.0):
    R = r * K
    side = int(R * 2.7) // 2 * 2
    c = side / 2

    def shape(d, s):
        wd = round(R * 0.15 * s)
        for j in range(6):
            a = math.pi * j / 3 + math.pi / 6
            ux, uy = math.cos(a), math.sin(a)
            d.line([(c * s, c * s), ((c + ux * R) * s, (c + uy * R) * s)], fill=255, width=wd)
            for turn in (-1, 1):
                b = a + turn * math.pi / 4
                q = (c + ux * R * 0.58, c + uy * R * 0.58)
                d.line([(q[0] * s, q[1] * s), ((q[0] + math.cos(b) * R * 0.32) * s, (q[1] + math.sin(b) * R * 0.32) * s)], fill=255, width=wd)

    return _icon(side, shape, (214, 236, 255), edge=2.6, halo=6)


def zigzag_sprite(h=58.0):
    """Значок-молния над шкалой: «заряд»."""
    hh = h * K
    side = int(hh * 1.5) // 2 * 2
    c = side / 2
    pts = [(0.16, -0.5), (-0.34, 0.06), (-0.04, 0.06), (-0.18, 0.5), (0.34, -0.1), (0.04, -0.1)]

    def shape(d, s):
        d.polygon([((c + x * hh) * s, (c + y * hh) * s) for x, y in pts], fill=255)

    return _icon(side, shape, core.YELLOW, edge=2.6, halo=5)


def icons(src, items):
    """Значки на экране: items — [(слой, (x, y), кадр появления, кадр ухода или None)]; появляются с подскоком."""
    for i, frame in enumerate(src):
        out = None
        for spr, (x, y), f_in, f_out in items:
            if i < f_in or (f_out is not None and i >= f_out):
                continue
            if out is None:
                out = frame.copy()
            age = i - f_in
            g = (1.45, 1.18, 1.05)[age] if age < 3 else 1.0
            if g != 1.0:
                im = Image.fromarray(spr, "RGBA")
                spr = np.asarray(im.resize((max(2, round(im.width * g)), max(2, round(im.height * g))), Image.LANCZOS))
            blit(out, spr, x * K, y * K, min(1.0, (age + 1) / 2))
        yield frame if out is None else out


# ---------- заряды-значки ----------
class Badge:
    """Один значок заряда: появляется с подскоком на home, дрожит; может уплыть (leave) или пробежать путь (run)."""

    def __init__(self, sign, home, born, ph, r=17.0):
        self.sign, self.home, self.born, self.ph, self.r = sign, home, born, ph, r
        self.leave = None       # (кадр, (dx, dy), длительность): уплывает и тает
        self.run = None         # (кадр, [(x, y), …], длительность): бежит по точкам и исчезает в конце
        self.shift = None       # функция кадра → сдвиг по x (значок «сидит» на движущейся руке)

    def at(self, i, amp):
        if i < self.born:
            return None
        age = i - self.born
        grow = (1.5, 1.22, 1.06)[age] if age < 3 else 1.0
        op = min(1.0, (age + 1) / 2)
        x = self.home[0] + amp * math.sin(2 * math.pi * (i / 7.0 + self.ph))
        y = self.home[1] + amp * math.cos(2 * math.pi * (i / 9.0 + self.ph * 1.7))
        if self.leave and i >= self.leave[0]:
            f0, (dx, dy), dur = self.leave
            t = (i - f0 + 1) / dur
            if t >= 1:
                return None
            e = float(core.ease(t))
            x += dx * e + 16 * math.sin(2 * math.pi * (t * 1.4 + self.ph)) * t
            y += dy * e
            op *= (1 - t) ** 1.1
            grow *= 1 - 0.3 * t
        if self.run and i >= self.run[0]:
            f0, path, dur = self.run
            t = (i - f0 + 1) / dur
            if t >= 1:
                return None
            x, y = along([(x, y)] + list(path), float(core.ease(t)))
            op *= min(1.0, (1 - t) / 0.18)
            grow *= 1 - 0.35 * max(t - 0.6, 0) / 0.4
        if self.shift:
            x += self.shift(i)
        return x, y, op, grow


def badges(src, items, amp=2.2):
    """Значки зарядов поверх кадра (до камеры: они «сидят» на герое). amp — размах дрожи, число или ключи."""
    for i, frame in enumerate(src):
        out = None
        a = float(core.track(amp, i))
        for b in items:
            st = b.at(i, a)
            if st is None:
                continue
            if out is None:
                out = frame.copy()
            blit(out, badge(b.sign, b.r, round(st[3], 2)), st[0] * K, st[1] * K, st[2])
        yield frame if out is None else out


def droplets(src, area, count, f_in, f_out, seed, keep_off=()):
    """Капельки влаги в воздухе: медленно плывут вверх и покачиваются. keep_off — эллипсы (лицо, ладонь), где их нет."""
    rng = np.random.default_rng(seed)
    x0, y0, x1, y1 = area
    ps = [(rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(16, 34), rng.uniform(22, 36), rng.uniform(0, 1),
           rng.uniform(0.55, 0.9)) for _ in range(count)]
    for i, frame in enumerate(src):
        e = min(max((i - f_in + 1) / 8, 0.0), 1.0) * min(max((f_out - i) / 6, 0.0), 1.0)
        if e <= 0:
            yield frame
            continue
        out = frame.copy()
        for px, py, v, size, ph, op in ps:
            y = y0 + (py - y0 - v * i / FPS) % (y1 - y0)
            x = px + 12 * math.sin(2 * math.pi * (i / 52.0 + ph))
            edge = min((y - y0) / 90, (y1 - y) / 90, 1.0)                 # у края области капля проявляется и тает
            for cx, cy, rx, ry in keep_off:
                q = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                edge = min(edge, max(q - 1.0, 0.0) / 0.5)
            if edge > 0:
                blit(out, drop_sprite(size), x * K, y * K, op * e * edge)
        yield out


# ---------- искры: ломаная дуга со свечением ----------
def bolt_path(p0, p1, rng, rough=0.22, depth=4):
    """Ломаная от p0 к p1: середина каждого отрезка сдвигается вбок (случайно), и так depth раз."""
    pts = [np.asarray(p0, dtype=np.float64), np.asarray(p1, dtype=np.float64)]
    for _ in range(depth):
        new = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            seg = b - a
            ln = float(np.hypot(*seg))
            nrm = np.array([-seg[1], seg[0]]) / max(ln, 1e-6)
            new += [(a + b) / 2 + nrm * rng.normal(0, rough * ln), b]
        pts = new
    return pts


def forked(p0, p1, rng, rough=0.24, forks=2, width=5.0):
    """Главный канал искры и ответвления: [(точки, толщина, яркость), …]."""
    main = bolt_path(p0, p1, rng, rough, 4)
    out = [(main, width, 1.0)]
    d = np.asarray(p1, dtype=np.float64) - np.asarray(p0, dtype=np.float64)
    ln, ang0 = float(np.hypot(*d)), math.atan2(d[1], d[0])
    for _ in range(forks):
        a = main[int(rng.integers(3, len(main) - 4))]
        ang = ang0 + float(rng.choice([-1, 1])) * rng.uniform(0.45, 1.1)
        far = a + ln * rng.uniform(0.35, 0.7) * np.array([math.cos(ang), math.sin(ang)])
        out.append((bolt_path(a, far, rng, rough * 1.2, 3), width * 0.5, 0.8))
    return out


def draw_bolts(out, bolts, color=ARC, gain=1.0):
    """Рисует дуги в кадр out (без копии): белая сердцевина и цветной ореол, свет прибавляется к картинке."""
    pad = 52 * K
    xs = [p[0] * K for pts, _, _ in bolts for p in pts]
    ys = [p[1] * K for pts, _, _ in bolts for p in pts]
    x0, y0 = max(int(min(xs) - pad), 0), max(int(min(ys) - pad), 0)
    x1, y1 = min(int(max(xs) + pad) + 1, out.shape[1]), min(int(max(ys) + pad) + 1, out.shape[0])
    if x0 >= x1 or y0 >= y1:
        return
    s = 2
    im = Image.new("L", ((x1 - x0) * s, (y1 - y0) * s), 0)
    d = ImageDraw.Draw(im)
    for pts, wd, a in bolts:
        d.line([((p[0] * K - x0) * s, (p[1] * K - y0) * s) for p in pts], fill=int(255 * min(a * gain, 1.0)),
               width=max(1, round(wd * K * s)), joint="curve")
    im = im.resize((x1 - x0, y1 - y0), Image.LANCZOS)

    def blur(r):
        return np.asarray(im.filter(ImageFilter.GaussianBlur(r * K)), dtype=np.float32) / 255

    white = np.clip(np.asarray(im, dtype=np.float32) / 255 + blur(2.4) * 1.3, 0, 1)[..., None]
    halo = np.clip(blur(8) * 2.4 + blur(20) * 3.6, 0, 1)[..., None]
    reg = out[y0:y1, x0:x1].astype(np.float32)
    reg += np.asarray(color, dtype=np.float32) * halo * 0.85
    reg += (255 - np.minimum(reg, 255)) * white
    out[y0:y1, x0:x1] = np.clip(reg + 0.5, 0, 255).astype(np.uint8)


def crackle(src, regions, rate, seed=1, length=(26, 64), width=2.8):
    """Треск статики: короткие ломаные искорки вспыхивают в случайных местах областей regions — эллипсов
    (cx, cy, rx, ry) на картинке — и гаснут за два кадра. rate — сколько новых за кадр (число или ключи)."""
    prev = []
    for i, frame in enumerate(src):
        rng = np.random.default_rng((seed, i))
        r = float(core.track(rate, i))
        new = []
        for _ in range(int(rng.poisson(r)) if r > 0 else 0):
            cx, cy, rx, ry = regions[int(rng.integers(len(regions)))]
            a, q = rng.uniform(0, 2 * math.pi), math.sqrt(rng.uniform(0, 1))
            p0 = (cx + rx * q * math.cos(a), cy + ry * q * math.sin(a))
            ang, ln = rng.uniform(0, 2 * math.pi), rng.uniform(*length)
            p1 = (p0[0] + ln * math.cos(ang), p0[1] + ln * math.sin(ang))
            one = [(bolt_path(p0, p1, rng, 0.3, 3), width * rng.uniform(0.75, 1.3), 1.0)]
            if rng.random() < 0.45:
                mid = one[0][0][4]
                a2 = ang + float(rng.choice([-1, 1])) * rng.uniform(0.6, 1.2)
                one.append((bolt_path(mid, mid + ln * 0.5 * np.array([math.cos(a2), math.sin(a2)]), rng, 0.3, 2), width * 0.6, 0.8))
            new.append(one)
        if not new and not prev:
            yield frame
        else:
            out = frame.copy()
            for one in prev:
                draw_bolts(out, one, gain=0.42)
            for one in new:
                draw_bolts(out, one)
            yield out
        prev = new


def flash(src, events):
    """Вспышка: events — [(кадр, сила 0…1, (x, y) или None, радиус)]; гаснет за четыре кадра. Точка — на картинке."""
    decay = (1.0, 0.5, 0.22, 0.08)
    maps = {}
    tint = np.array([236, 243, 255], dtype=np.float32)
    for i, frame in enumerate(src):
        out = None
        for j, (f, power, c, rad) in enumerate(events):
            age = i - f
            if not 0 <= age < len(decay):
                continue
            if j not in maps:
                h, w = frame.shape[:2]
                if c is None:
                    maps[j] = np.ones((h, w, 1), dtype=np.float32)
                else:
                    yy, xx = np.ogrid[:h, :w]
                    d2 = (xx - c[0] * K) ** 2 + (yy - c[1] * K) ** 2
                    maps[j] = (0.3 + 0.7 * np.exp(-d2 / (2 * (rad * K) ** 2)))[..., None].astype(np.float32)
            if out is None:
                out = frame.astype(np.float32)
            out += (tint - out) * (maps[j] * (power * decay[age]))
        yield frame if out is None else np.clip(out + 0.5, 0, 255).astype(np.uint8)


def spot(src, center, level, radius, color=SPARK, shift=None):
    """Мягкое свечение в точке картинки (заряд собрался в пальце): level — сила 0…1, число или ключи;
    shift — функция кадра → сдвиг точки по x (палец едет)."""
    field, home = None, center
    for i, frame in enumerate(src):
        lv = float(core.track(level, i))
        if lv <= 0:
            yield frame
            continue
        r = radius * K
        if shift is not None:
            center, field = (home[0] + shift(i), home[1]), None
        x0, y0 = max(int(center[0] * K - 3 * r), 0), max(int(center[1] * K - 3 * r), 0)
        x1, y1 = min(int(center[0] * K + 3 * r) + 1, frame.shape[1]), min(int(center[1] * K + 3 * r) + 1, frame.shape[0])
        if field is None:
            yy, xx = np.ogrid[y0:y1, x0:x1]
            field = np.exp(-((xx - center[0] * K) ** 2 + (yy - center[1] * K) ** 2) / (2 * r * r))[..., None].astype(np.float32)
        out = frame.copy()
        reg = out[y0:y1, x0:x1].astype(np.float32)
        reg += (np.asarray(color, dtype=np.float32) - reg * 0.35) * field * (0.75 * lv)
        out[y0:y1, x0:x1] = np.clip(reg + 0.5, 0, 255).astype(np.uint8)
        yield out


def cam(src, keys, shakes=(), size=None, ext=0.0):
    """Камера по ключам core.camera_at() + встряска: shakes — [(кадр, размах в пикселях экрана, зерно)].
    ext — достроить каждый кадр вверх (см. extend_up); ключи тогда в координатах достроенной картинки."""
    for i, frame in enumerate(src):
        if ext:
            frame = extend_up(frame, ext)
        ih, iw = frame.shape[:2]
        cx, cy, z = core.camera_at(keys, i, (W, W * ih / iw))
        for f, amp, seed in shakes:
            age = i - f
            if 0 <= age < 9:
                rng = np.random.default_rng((seed, age))
                a = amp * math.exp(-age / 2.4) / z
                cx += float(rng.uniform(-1, 1)) * a
                cy += float(rng.uniform(-1, 1)) * a
        yield core.shot(frame, cx, cy, z, size)


# ---------- картинки: сдвиг кисти, лето, холодный тон ----------
def hand_shift(img, delta, a=671.0, b=703.0):
    """Кадр 02-knob с кистью, сдвинутой влево на delta пикселей (кадра 1080).

    Всё левее кончика пальца (x < a) едет целиком, ручка и дверь (x > b) стоят, а размытый фон в щели между ними
    растягивается — пальцы и ручка не искажаются."""
    if delta <= 0.01:
        return img
    w = img.shape[1]
    xs = np.arange(w, dtype=np.float32)
    A, B, D = a * K, b * K, delta * K
    src = np.where(xs <= A - D, xs + D, np.where(xs >= B, xs, A + (xs - (A - D)) * (B - A) / (B - A + D)))
    i0 = np.clip(np.floor(src).astype(np.int32), 0, w - 1)
    i1 = np.clip(i0 + 1, 0, w - 1)
    fr = (src - i0)[None, :, None]
    return np.clip(img[:, i0].astype(np.float32) * (1 - fr) + img[:, i1].astype(np.float32) * fr + 0.5, 0, 255).astype(np.uint8)


def summer_grade(img):
    """Запасной «летний» вид кадра 03 (если нет 03s-summer.png): тёплый дневной тон, за окном вместо снега зелень."""
    f = img.astype(np.float32)
    lum = (f @ np.array([0.299, 0.587, 0.114], dtype=np.float32))[..., None]
    warm = f * np.array([1.10, 1.05, 0.84], dtype=np.float32) + np.array([16, 10, -4], dtype=np.float32)
    win = core.soft_mask(img, boxes=[(0, 545, 150, 1500)], blur=8)
    blue = np.clip((f[..., 2] - f[..., 0] - 4) / 26, 0, 1) * win
    green = lum * np.array([0.92, 1.22, 0.40], dtype=np.float32) + np.array([72, 84, 16], dtype=np.float32)
    return np.clip(warm + (green - warm) * blue[..., None] + 0.5, 0, 255).astype(np.uint8)


def cool_grade(img):
    return np.clip(img.astype(np.float32) * np.array([0.94, 0.985, 1.07], dtype=np.float32) + 0.5, 0, 255).astype(np.uint8)


def tug(src, lift, box, ramp):
    """Герой тянет свитер и подпрыгивает: фигура внутри box = (x0, верх, x1, низ) целиком едет вверх на lift пикселей
    (число или ключи), ровная стена вокруг и низ пижамы тянутся незаметно — лицо и руки не искажаются.
    ramp = (по бокам, сверху, снизу) — на какой ширине сдвиг сходит на нет."""
    field = None
    for i, frame in enumerate(src):
        up = float(core.track(lift, i)) * K
        if abs(up) < 0.05:
            yield frame
            continue
        h, w = frame.shape[:2]
        if field is None:
            xs, ys = np.arange(w) / K, np.arange(h) / K
            x0, y0, x1, y1 = box
            mx = np.clip(np.minimum((xs - x0 + ramp[0]) / ramp[0], (x1 + ramp[0] - xs) / ramp[0]), 0, 1)
            my = np.clip(np.minimum((ys - y0 + ramp[1]) / ramp[1], (y1 + ramp[2] - ys) / ramp[2]), 0, 1)
            field = (my * my * (3 - 2 * my))[:, None] * (mx * mx * (3 - 2 * mx))[None, :]
            rows, cols = np.arange(h, dtype=np.float32)[:, None], np.arange(w)[None, :]
        ys = np.clip(rows + up * field, 0, h - 1.001).astype(np.float32)
        a = ys.astype(np.int32)
        fr = (ys - a)[..., None]
        yield (frame[a, cols] * (1 - fr) + frame[a + 1, cols] * fr + 0.5).astype(np.uint8)


def season_split(a, b, n, pos, top=(600, 668), soft=110):
    """Разделённый экран fx/split.py, но черта начинается под полосой подписей: выше top (пиксели картинки) стены
    половин переходят друг в друга плавно, на ширине ±soft, — белая линия не режет слова."""
    def tap(src, keep):
        for f in src:
            keep.append(f)
            yield f

    la, lb, row = [], [], None
    for i, out in enumerate(split.split_screen(tap(core.as_frames(a, n), la), tap(core.as_frames(b, n), lb), n, line=6, shade=16, pos=pos)):
        fa, fb = la.pop(0), lb.pop(0)
        y0, y1 = round(top[0] * K), round(top[1] * K)
        if row is None:
            row = np.clip((y1 - np.arange(y1, dtype=np.float32)) / (y1 - y0), 0, 1)[:, None, None]      # 1 — над чертой
            xs = np.arange(fa.shape[1], dtype=np.float32) / K
        t = core.smooth(np.clip((xs - core.track(pos, i) + soft) / (2 * soft), 0, 1))[None, :, None]
        ha, hb = fa[:y1].astype(np.float32), fb[:y1].astype(np.float32)
        res = out.copy()
        res[:y1] = (out[:y1] * (1 - row) + (ha + (hb - ha) * t) * row + 0.5).astype(np.uint8)
        yield res


# ---------- сцены ----------
def scene_sweater(n, F):
    """Свитер через голову: герой дёргает застрявший свитер раз в ~1,2 с — на каждый рывок треск. Картинка достроена стеной вверх (EXT1), чтобы заголовок-вопрос (три строки, до ≈ 635 px)
    не лёг на волосы. С кадром 01a: свитер на носу → на слове «свитер» рывок в 01 (волосы дыбом) → треск."""
    img, start = pic("01-sweater.png"), pic("01a-sweater-start.png")
    e = EXT1
    f_cr = F["crackle"]
    hair, wisps = (525, 705 + e, 210, 115), (520, 590 + e, 175, 70)
    wool = [(235, 960 + e, 150, 170), (850, 950 + e, 150, 170), (540, 1185 + e, 290, 105)]
    after = [hair, hair, wisps, wisps] + wool
    if start is not None:
        f_sw = F["swap"]
        frames = keyframes.swap([extend_up(start, e), extend_up(img, e)], n, [(f_sw, 1)], fade=3)
        before = [(540, 1170 + e, 300, 120), (540, 1170 + e, 300, 120), (250, 1270 + e, 120, 130), (830, 1270 + e, 120, 130),
                  (525, 770 + e, 180, 100)]
        lift, rate0 = [(0, 0.0)], [(0, 3.0), (5, 1.0)]
        gaps = max(round((f_sw - 20) / 28), 1)
        for j in range(gaps + 1):                               # рывок вверх за 3 кадра, подёргивание, вниз с подскоком
            f0, top = round(6 + (f_sw - 14 - 6) * j / gaps), 20 + 10 * j / gaps
            lift += [(f0, 0.0), (f0 + 3, top, "out"), (f0 + 5, top - 7), (f0 + 7, top), (f0 + 9, top - 5), (f0 + 12, -5), (f0 + 15, 0.0)]
            rate0 += [(f0, 1.0), (f0 + 2, 3.6, "linear"), (f0 + 10, 1.0)]
        lift = [k for k in lift if k[0] < f_sw - 3] + [(f_sw - 3, -9.0), (f_sw + 1, 26, "out"), (f_sw + 6, -4), (f_sw + 9, 0.0)]
        rate0 = [k for k in rate0 if k[0] < f_sw - 2] + [(f_sw - 2, 1.5), (f_sw, 0.0, "linear")]
        frames = tug(frames, lift, (150, 790, 950, 1560), (55, 240, 480))
        frames = crackle(frames, before, rate0, seed=6, length=(24, 56))
        rate = [(f_sw, 0.0), (f_sw + 2, 3.4, "linear"), (f_cr - 3, 1.6), (f_cr, 6.5, "linear"), (f_cr + 7, 2.4), (n - 1, 1.5)]
        keys = [(0, 540, 1085, 1.0), (F["title_end"], 540, 1090, 1.04, "linear")]
        if "look" in F:                                         # «Смотри» — к глазам; на рывке свитера камера отлетает
            keys += [(F["look"] + 7, 548, 1164, 1.42, "out"), (f_sw - 5, 548, 1164, 1.46, "linear")]
        keys += [(f_sw + 3, 543, 1100, 1.1),
                (f_cr - 1, 545, 1108, 1.17), (f_cr + 3, 545, 1115, 1.27, "out"), (n - 1, 545, 1120, 1.31, "linear")]
        shakes = [(f_sw, 9, 5), (f_cr, 10, 1)]
    else:
        frames = core.as_frames(extend_up(img, e), n)
        rate = [(0, 3.2), (6, 1.1), (f_cr - 3, 1.1), (f_cr, 6.5, "linear"), (f_cr + 6, 2.2), (n - 1, 1.3)]
        keys = [(0, 540, 960, 1.0), (F["title_end"], 540, 980, 1.035, "linear"), (f_cr - 1, 545, 1105, 1.16),
                (f_cr + 3, 545, 1115, 1.27, "out"), (n - 1, 545, 1120, 1.31, "linear")]
        shakes = [(f_cr, 10, 1)]
    frames = crackle(frames, after, rate, seed=7)
    frames = flash(frames, [(f_cr, 0.16, (525, 690 + e), 380)])
    return cam(frames, keys, shakes, SIZE)


TIP = (664, 984)                                                 # кончик пальца на 02-knob
GAP = (688, 989)                                                 # середина щели между пальцем и ручкой


def spark_bolts(rng, power=1.0):
    """Искра палец → ручка: два-три канала в разные точки ручки, с ответвлениями."""
    out = []
    for j in range(3 if power > 1 else 2):
        dy = rng.uniform(-48, 48)
        end = (810 - 102 * math.sqrt(max(1 - (dy / 140) ** 2, 0)) + 3, 996 + dy)
        out += forked(TIP, end, rng, rough=0.26, forks=2 if j == 0 else 1, width=(5.6 if j == 0 else 3.4) * power)
    return out


def knob_base(n, f_sp, f_back, far, back, img, ouch):
    """Кисть подъезжает к ручке (с far пикселей до нуля к кадру f_sp); с кадра f_back она отдёрнута: подмена на
    кадр 02b, а без него — сдвиг кисти назад на back пикселей."""
    for i in range(n):
        if i < f_sp:
            yield hand_shift(img, far * (1 - sm((i + 1) / max(f_sp, 1))))
        elif i < f_back:
            yield img
        elif ouch is not None:
            yield mix(img, ouch, (i - f_back + 1) / 3)
        else:
            yield hand_shift(img, back * float(core.overshoot(min((i - f_back + 1) / 6, 1.0), 1.3)))


def arcs(src, f_sp, f_stop, power=1.0, freeze_from=4):
    """Дуга искры: первые кадры мерцает (каждый кадр новая), дальше стоит как на стоп-кадре, к f_stop гаснет."""
    frozen = None
    for i, frame in enumerate(src):
        age = i - f_sp
        if age < 0 or i >= f_stop + 2:
            yield frame
            continue
        if age < freeze_from:
            bolts = spark_bolts(np.random.default_rng((11, i)), power)
        else:
            frozen = frozen or spark_bolts(np.random.default_rng(99), power)
            bolts = frozen
        out = frame.copy()
        draw_bolts(out, bolts, gain=1.0 if i < f_stop else (0.5, 0.2)[i - f_stop])
        yield out


def scene_knob(n, F):
    """Первая искра: палец едет к ручке, дуга, вспышка, стоп-кадр с кольцом, рука отдёргивается."""
    img, ouch = pic("02-knob.png"), pic("02b-knob-ouch.png")
    f_sp, f_rel = F["spark"], F["release"]
    frames = knob_base(n, f_sp, f_rel, 200, 95, img, ouch)
    frames = arcs(frames, f_sp, f_rel)
    frames = flash(frames, [(f_sp, 0.6, GAP, 240)])
    frames = freeze.dim(frames, None, spots=[(GAP[0], GAP[1], 205, 185)], amount=0.5, at=f_sp + 2, fade=3, until=f_rel - 3, gray=0.4)
    frames = gate(frames, lambda s: freeze.rings(s, None, spots=[(GAP[0], GAP[1], 122, 122)], at=f_sp + 2, pulse=1.0, width=7, glow=0.8),
                  f_sp + 2, f_rel)
    keys = [(0, 570, 1000, 1.2), (f_sp - 1, 620, 996, 1.3, "linear"), (f_sp + 2, 684, 990, 1.72, "out"), (f_rel, 684, 990, 1.8, "linear")]
    keys += [(f_rel + 5, 552, 975, 1.16, "out"), (n - 1, 545, 972, 1.12, "linear")] if ouch is not None else [(n - 1, 640, 994, 1.5)]
    return cam(frames, keys, [(f_sp, 16, 2), (f_rel, 8, 7)])


# Где сидят заряды на свитере (кадр 03-charged): сначала общая россыпь, потом добавка на зимней половине
HOMES_A = [(430, 1330), (700, 1330), (345, 1262), (775, 1268), (500, 1560), (612, 1440), (230, 1600), (850, 1610),
           (470, 1445), (640, 1715), (400, 1610), (760, 1700), (300, 1725), (612, 1268), (500, 1272), (452, 1722)]
HOMES_C = [(690, 1590), (740, 1215), (890, 1545), (600, 1580), (820, 1725), (585, 1345), (705, 1470), (655, 740), (735, 810),
           (580, 1650)]
HAND_PATH = [(835, 1545), (848, 1452), (944, 1368)]              # манжета → ладонь → большой палец (он ближе всех к ручке)
SPLIT_X = 562
GAUGE_L, GAUGE_R = (118, 752, 178, 1240), (902, 752, 962, 1240)


def scene_charged(n, F):
    """Объяснение на одном кадре: заряды появляются, шкала растёт → лето / зима → заряды бегут в руку."""
    img, mx, bl, summer = pic("03-charged.png"), pic("03b-charged-max.png"), pic("03c-blink.png"), pic("03s-summer.png")
    f_ch, f_su, f_dr, f_wi, f_bu, f_out, f_whip = (F[k] for k in ("charge", "summer", "drain", "winter", "build", "out", "whip"))
    f_max, f_close = f_bu + 12, f_out - 2
    if summer is None:
        summer = summer_grade(img)
    cool = cool_grade(img)
    cool_mx = cool_grade(mx) if mx is not None else None
    mask = None
    if bl is not None:
        mask = keyframes.diff_mask(img, bl)
        if float(mask.mean()) > 0.12:                           # картинку перерисовало целиком — моргание выйдет наплывом
            print(f"  03c-blink.png отличается от 03-charged на {mask.mean():.0%} кадра — моргание пропущено")
            bl = None

    def winter():
        """Правая (зимняя) половина и весь кадр вне сравнения: моргание, холодный тон, волосы дыбом на пределе."""
        if bl is not None:
            yield from keyframes.blink(img, bl, f_su, at=[12] + [a for a in (f_su - 16,) if 40 < a < f_su - 8], mask=mask)
        else:
            yield from core.as_frames(img, f_su)
        for i in range(f_su, n):
            cur = mix(img, cool, float(core.ease((i - f_su + 1) / 10)))
            if cool_mx is not None and i >= f_max:
                cur = mix(cool, cool_mx, float(core.ease((i - f_max + 1) / 4)))
            yield cur

    frames = season_split(summer, winter(), n,
                          pos=[(f_su, -124), (f_su + 11, SPLIT_X, "out"), (f_close, SPLIT_X), (f_close + 10, -124, "in_out")])
    frames = droplets(frames, (36, 560, 506, 1760), 17, f_su + 7, f_close + 2, seed=3,
                      keep_off=[(505, 955, 150, 200), (255, 1440, 150, 110)])

    # заряды: появление по одному, слева уплывают «летом», справа копятся «зимой», в конце бегут в руку
    rng = np.random.default_rng(5)
    items, born_a, born_c = [], [], []
    for j, home in enumerate(HOMES_A):
        born = round(5 + (f_ch + 8 - 5) * j / (len(HOMES_A) - 1))
        born_a.append(born)
        items.append(Badge("-", home, born, float(rng.uniform(0, 1))))
    left = [b for b in items if b.home[0] < SPLIT_X]
    for j, b in enumerate(sorted(left, key=lambda b: b.home[1])):
        f0 = round(f_dr - 6 + (f_wi - 14 - (f_dr - 6)) * j / max(len(left) - 1, 1))
        b.leave = (f0, (float(rng.uniform(-150, -70)), float(rng.uniform(-190, -110))), 22)
    for j, home in enumerate(HOMES_C):
        born = round(f_wi + 8 + (f_max - 2 - (f_wi + 8)) * j / (len(HOMES_C) - 1))
        born_c.append(born)
        items.append(Badge("-", home, born, float(rng.uniform(0, 1))))
    right = [b for b in items if b.home[0] >= SPLIT_X]
    last = n - 4                                                 # к этому кадру все заряды уже в ладони
    for j, b in enumerate(sorted(right, key=lambda b: math.dist(b.home, HAND_PATH[0]))):
        dur = 13
        f0 = round(f_out + 1 + (last - dur - (f_out + 1)) * j / max(len(right) - 1, 1))
        b.run = (f0, HAND_PATH if b.home[1] > 1000 else [(770, 1250), (885, 1480)] + HAND_PATH, dur)
    body = [(540, 1500, 250, 260), (250, 1600, 90, 130), (850, 1600, 90, 130)]
    right_body = [(690, 1500, 130, 270), (850, 1600, 90, 130), (690, 790, 110, 130)]
    frames = crackle(frames, body, [(0, 0.0), (6, 0.7), (f_su - 4, 0.7), (f_su, 0.0)], seed=21, length=(22, 50), width=2.4)
    frames = crackle(frames, right_body, [(f_wi, 0.0), (f_wi + 10, 0.8), (f_max, 2.6), (f_out, 2.0), (f_out + 8, 0.0)], seed=22,
                     length=(22, 56), width=2.5)
    if mx is not None:                                           # волосы встали — искорки и в них
        frames = crackle(frames, [(640, 560, 170, 150), (560, 520, 200, 160)], [(f_max, 0.0), (f_max + 2, 2.4), (f_max + 14, 1.0), (f_whip, 0.8)],
                         seed=24, length=(24, 60), width=2.5)
    frames = crackle(frames, [(880, 1420, 80, 70), (944, 1368, 34, 34)], [(f_out + 6, 0.0), (last, 2.6)], seed=23, length=(20, 46),
                     width=2.4)
    frames = badges(frames, items, amp=[(f_wi, 2.0), (f_max, 4.2)])
    frames = spot(frames, HAND_PATH[-1], [(f_out + 10, 0.0), (last, 1.0)], 44)
    frames = flash(frames, [(f_max, 0.16, (640, 900), 520)])
    e = EXT3                                                     # камера: отъезд, стоп на сравнении, подъём за волосами, влёт в руку
    keys = [(0, 540, 1063 + e, 1.12), (f_ch + 4, 540, 960 + e, 1.0), (f_su + 6, 540, 960 + e, 1.0),       # потом — по половинам
            (f_dr, 488, 1000 + e, 1.1), (f_wi - 4, 486, 1004 + e, 1.11), (f_wi + 12, 592, 1000 + e, 1.1),
            (f_bu, 596, 1008 + e, 1.13)]
    if mx is not None:
        keys += [(f_max - 1, 590, 1000 + e, 1.11), (f_max + 7, 540, 1085, 1.0, "out"), (f_whip, 540, 1085, 1.0)]
    else:
        keys += [(f_whip, 540, 960 + e, 1.0)]
    keys += [(n - 1, 800, 1365 + e, 1.9, "in")]
    frames = cam(frames, keys, [(f_max, 9, 9)] if mx is not None else (), SIZE, ext=e)

    # шкалы и значки — на экране, после камеры
    step = 0.45 / len(HOMES_A)
    lv_l = [(2, 0.05)]
    for j, born in enumerate(born_a):
        lv_l += [(born, 0.05 + step * j), (born + 3, 0.05 + step * (j + 1), "out")]
    lv_l += [(f_dr - 4, 0.5), (f_wi - 6, 0.05, "in_out")]
    step = 0.5 / len(HOMES_C)
    lv_r = [(f_wi, 0.5)]
    for j, born in enumerate(born_c):
        lv_r += [(born, 0.5 + step * j), (born + 3, 0.5 + step * (j + 1), "out")]
    for j in range((n - f_max) // 6 + 1):                        # на пределе шкала «бьётся»
        lv_r += [(f_max + 3 + 6 * j, 1.0), (f_max + 6 + 6 * j, 0.93)]
    gone_l = f_close + 6                                         # граница уезжает влево и «стирает» летнюю шкалу
    frames = gate(frames, lambda s: hud.gauge(s, None, box=GAUGE_L, level=lv_l, ticks=4, at=2, rise=5), 0, gone_l)
    frames = gate(frames, lambda s: hud.gauge(s, None, box=GAUGE_R, level=lv_r, ticks=4, at=f_wi, rise=5), 0, f_whip + 2)
    zig = zigzag_sprite()
    return icons(frames, [(zig, (148, 704), 2, gone_l), (sun_sprite(), (148, 610), f_su + 9, gone_l),
                          (zig, (932, 704), f_wi, f_whip + 2), (flake_sprite(), (932, 610), f_wi + 3, f_whip + 2)])


def scene_finger(n, F):
    """Палец крупно: заряды бегут к кончику, искра, шкала падает в ноль, камера отлетает."""
    img, ouch = pic("02-knob.png"), pic("02b-knob-ouch.png")
    f_sp = F["spark"]
    f_in, f_back = f_sp - 2, f_sp + 3

    def delta(i):                                                # тот же подъезд кисти, что в knob_base
        return 110 * (1 - sm((i + 1) / max(f_in, 1))) if i < f_in else 0.0

    frames = knob_base(n, f_in, f_back, 110, 120, img, ouch)
    rng = np.random.default_rng(9)
    items = []
    for f0 in range(-16, max(f_sp - 9, 1), 2):                   # заряды идут по пальцу к кончику (первые уже в пути)
        b = Badge("-", (150 + float(rng.uniform(-30, 30)), 1040 + float(rng.uniform(-20, 20))), f0, float(rng.uniform(0, 1)), r=15)
        b.run = (f0, [(330, 978 + float(rng.uniform(-14, 14))), (520, 978 + float(rng.uniform(-12, 12))), (650, 985)], f_sp - f0)
        b.shift = lambda i: -delta(i)
        items.append(b)
    frames = badges(frames, items, amp=1.5)
    frames = spot(frames, (650, 985), [(2, 0.0), (f_sp - 1, 1.0), (f_sp + 1, 0.0, "linear")], 30, shift=lambda i: -delta(i))
    frames = arcs(frames, f_sp, f_back, power=1.25, freeze_from=99)
    frames = particles.sparks(frames, None, origin=GAP, count=34, speed=0.55, gravity=700, life=(0.25, 0.6), at=f_sp, seed=6, color=SPARK)
    frames = flash(frames, [(f_sp, 0.72, GAP, 260)])
    keys = [(0, 610, 1000, 1.9), (f_sp - 1, 660, 992, 2.0, "linear")]
    keys += [(f_sp + 6, 590, 980, 1.34, "out"), (n - 1, 588, 978, 1.3, "linear")] if ouch is not None else \
            [(f_sp + 5, 600, 1000, 1.35, "out"), (n - 1, 592, 1000, 1.3, "linear")]
    frames = cam(frames, keys, [(f_sp, 20, 3)])
    frames = hud.gauge(frames, None, box=(634, 612, 690, 800), level=[(f_sp, 1.0), (f_sp + 3, 0.03, "out")], ticks=3, at=0, rise=1)
    return icons(frames, [(zigzag_sprite(50), (662, 566), -9, None)])


PALMS = (541, 1104)                                              # где сошлись ладони на 05-zap


def zap_bolts(rng):
    """Искра «пятюни»: дуга вдоль сомкнутых ладоней и короткие ветки во все стороны."""
    out = forked((538, 1012), (546, 1196), rng, rough=0.2, forks=2, width=5.5)
    for _ in range(5):
        a, ln = rng.uniform(0, 2 * math.pi), rng.uniform(80, 165)
        p0 = (PALMS[0] + rng.uniform(-8, 8), PALMS[1] + rng.uniform(-70, 70))
        out += forked(p0, (p0[0] + ln * math.cos(a), p0[1] + ln * math.sin(a)), rng, rough=0.28, forks=1, width=3.4)
    return out


def scene_highfive(n, F, first):
    """«Дай пять!» → ладони сошлись (подмена кадра 04 на 05), искра, встряска; в конце — наплыв на первый кадр ролика."""
    a, b = pic("04-highfive.png"), pic("05-zap.png")
    f_zap, f_you = F["zap"], F["you"]
    frames = keyframes.swap([a, b], n, [(f_zap, 1)], fade=2)
    rng = np.random.default_rng(12)
    items = []
    for j, home in enumerate([(820, 1290), (905, 1440), (760, 1470), (705, 1300), (850, 1560)]):      # герой всё ещё заряжен
        bd = Badge("-", home, -9 + j, float(rng.uniform(0, 1)))
        bd.run = (f_zap - 4, [(640, 1230), PALMS], 5)
        items.append(bd)
    for j, home in enumerate([(300, 1330), (190, 1480), (330, 1520), (150, 800), (300, 760), (230, 640)]):   # заряд перешёл на друга
        items.append(Badge("-", home, f_zap + 2 + 2 * j, float(rng.uniform(0, 1))))
    frames = crackle(frames, [(640, 1125, 36, 70), (640, 1125, 36, 70), (830, 1380, 130, 190)], [(0, 1.5), (f_zap - 2, 2.4), (f_zap - 1, 0.0)],
                     seed=31, length=(20, 48), width=2.4)
    frames = crackle(frames, [(235, 790, 150, 215), (235, 790, 150, 215), (220, 1420, 150, 170)],
                     [(f_zap, 0.0), (f_zap + 1, 5.5), (f_zap + 12, 2.2), (n - 1, 1.0)], seed=32)
    frames = badges(frames, items, amp=3.0)

    def burst(src):
        for i, frame in enumerate(src):
            if 0 <= i - f_zap < 5:
                out = frame.copy()
                draw_bolts(out, zap_bolts(np.random.default_rng((41, i))), gain=(1.0, 1.0, 1.0, 0.7, 0.4)[i - f_zap])
                yield out
            else:
                yield frame

    frames = burst(frames)
    frames = particles.sparks(frames, None, origin=PALMS, count=60, speed=0.8, life=(0.3, 0.8), at=f_zap, seed=8, color=SPARK)
    frames = flash(frames, [(f_zap, 0.75, PALMS, 330)])
    keys = [(0, 700, 1130, 1.22), (f_zap - 2, 500, 1125, 1.22), (f_zap + 2, 540, 1030, 1.06, "out"),
            (f_you - 2, *core.zoom_at((285, 620), 1.13), "linear"), (f_you + 12, 770, 1010, 1.3), (n - 1, 775, 1008, 1.36, "linear")]
    frames = cam(frames, keys, [(f_zap, 22, 4)])
    return loop.to_start(frames, first, blend=9)


# ---------- звуки ----------
def sounds():
    """Треск статики и щелчок искры — синтез; щелчок шкалы и взмах — из библиотеки."""
    out = EP / "audio" / "sfx"
    sr = sound.SR
    rng = np.random.default_rng(2027)

    def hiss(m):                                                 # шум без низов
        return np.diff(rng.standard_normal(m + 1))

    t = np.arange(int(sr * 0.26)) / sr
    late = np.clip(t - 0.03, 0, None)
    zap = hiss(len(t)) * np.exp(-t / 0.006)
    zap += 0.55 * hiss(len(t)) * np.exp(-late / 0.010) * (t >= 0.03)
    zap += 0.09 * hiss(len(t)) * np.exp(-t / 0.07) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 190 * t)))
    zap += 0.32 * np.sin(2 * np.pi * 150 * t) * np.exp(-t / 0.018)
    sound.save_wav(out / "zap.wav", zap)
    cr = np.zeros(int(sr * 0.5))
    for at in np.sort(rng.uniform(0, 0.42, 16) ** 1.4 * 0.9):
        m = int(sr * 0.02)
        i0 = int(at * sr)
        tt = np.arange(m) / sr
        cr[i0:i0 + m] += (hiss(m) * np.exp(-tt / rng.uniform(0.0012, 0.004)) * rng.uniform(0.3, 1.0))[:len(cr) - i0]
    sound.save_wav(out / "crackle.wav", cr)
    sound.save_wav(out / "click.wav", sound.click())
    sound.save_wav(out / "whoosh.wav", sound.whoosh())
    print("audio/sfx: zap, crackle, click, whoosh")


# ---------- запуск ----------
def main():
    cfg = json.loads((EP / "build" / f"{LANG}-q.json").read_text(encoding="utf-8"))
    when, end = timeline(cfg)
    segs = segment_frames(cfg, when, end)
    ev = cfg["_draw"]

    def local(idx, names):
        """Число кадров сегмента idx и кадры его событий."""
        f0, n = segs[idx]
        F = {k: round(when(ev[k]) * FPS) - f0 for k in names}
        bad = {k: v for k, v in F.items() if not 0 < v < n}
        if bad:
            sys.exit(f"сцена {idx + 1}: события вне сегмента из {n} кадров: {bad} — поправь _draw в настройках")
        return n, F

    n1, F1 = local(0, ["swap", "crackle"])
    if "look" in ev:
        F1["look"] = round(when(ev["look"]) * FPS)
    F1["title_end"] = round(when(cfg["title"]["until"]) * FPS)
    first = next(iter(scene_sweater(n1, F1)))
    scenes = {
        "s1": ("s1-sweater", lambda: scene_sweater(n1, F1)),
        "s2": ("s2-knob", lambda: scene_knob(*local(1, ["spark", "release"]))),
        "s3": ("s3-charged", lambda: scene_charged(*local(2, ["charge", "summer", "drain", "winter", "build", "out", "whip"]))),
        "s4": ("s4-finger", lambda: scene_finger(segs[3][1], {"spark": round(when(ev["spark2"]) * FPS) - segs[3][0]})),
        "s5": ("s5-highfive", lambda: scene_highfive(*local(4, ["zap", "you"]), first)),
    }
    if (not WANT or "sfx" in WANT) and not HALF:
        sounds()
    for idx, (key, (name, make)) in enumerate(scenes.items()):
        if WANT and key not in WANT:
            continue
        f0, n = segs[idx]
        path = OUT_DIR / f"{name}-{LANG}.mp4"
        got = core.write_clip(path, make())
        print(f"{path.name}: {got} кадров, в ролике с {f0 / FPS:.2f} по {(f0 + n) / FPS:.2f} с")
        if got != n:
            sys.exit(f"{path.name}: вышло {got} кадров вместо {n}")


if __name__ == "__main__":
    main()
