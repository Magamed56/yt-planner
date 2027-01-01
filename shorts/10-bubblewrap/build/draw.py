#!/usr/bin/env python3
"""Видеоряд выпуска «Пузырчатую плёнку изобрели как обои?». Локально и бесплатно: numpy, Pillow, ffmpeg.

    python3 -I shorts/10-bubblewrap/build/times.py ru-q                        # времена событий → times-ru-q.json и segments
    python3 -I shorts/10-bubblewrap/build/draw.py --times times-ru-q.json      # все клипы → overlays/*.mp4
    …/draw.py --times times-en-q.json --suffix=-en                             # другой язык: тот же ряд, свои времена
    …/draw.py --times … egg flop                                               # только названные
    …/draw.py --times … --peek <лист.jpg> egg:0,10,20 flop:5,9                 # отдельные кадры на лист, без клипов
    …/draw.py sounds                                                           # звуки → audio/sfx/wrap-*.wav

Каждый клип — функция, которая отдаёт (кадр(i), число кадров): любой кадр рисуется отдельно, соседние не нужны.

  wall    w02 → w01   пузырьки лопаются один за другим, камера вылетает из узора: это плёнка на стене; герой разглаживает её
  clap    w01         ладонь крупно — «хлоп»; подмигивает; на плёнке проступает узор обоев
  shop    w03 → w02   барабан года → 1957, тёплый свет волной; валики крутятся, плёнка ползёт; крупно шторки; пузырьки надуваются
  flop    w04 → w04b  плёнка отстаёт от карниза и падает на друга
  egg     w06         яйцо падает на пузырёк замедленно, воздух расходится, яйцо целое
  pack    w05         рулон катится по шкафу и оставляет плёнку; лампочки перемигиваются
  vase    w07 → w02   плёнка поднимается по вазе; палец давит пузырьки; лопается всё подряд, счётчик
  oops    w07b        гора лопнувшей плёнки, герой всё равно давит (друга в дверях ещё нет)
  caught  w07b        друг входит в кадр; крупно друг с коробкой
  final   w07c → w02  моргает, блик на последнем пузырьке, пролёт в него — первый кадр ролика (петля)
"""
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kit import (F32, FPS, H, W, Film, Pops, add, blink, blink_at, blur, burst, core, ease, film, grid, lerp, mix, nudge,  # noqa: E402
                 patch_pop, pic, poly, ramp, rings_from, sample, shake, star, u8, warp)

HERE = Path(__file__).resolve().parent
SPARE = 8                                # запас кадров в конце каждого клипа
ORDER = ["wall", "clap", "shop", "flop", "egg", "pack", "vase", "oops", "caught", "final"]
P = {                                    # времена — секунды от начала клипа; обычно берутся из times-<язык>.json
    "wall": {"sec": 5.17, "beats": [0.58, 0.87, 1.08, 1.29, 1.54], "pull": [1.5, 2.5], "smooth": [3.37, 5.04]},
    "clap": {"sec": 2.75, "pop": 0.29, "yes": 0.71, "want": 1.46, "deco": [1.96, 2.62]},
    "shop": {"sec": 5.04, "land": 0.75, "run": 1.0, "close": 2.54, "air": 3.71},
    "flop": {"sec": 1.21, "peel": 0.42, "land": 0.75},
    "egg": {"sec": 2.54, "hit": 1.62, "flow": 1.71},
    "pack": {"sec": 2.37, "roll": [0.25, 1.42], "thud": 1.79},
    "vase": {"sec": 3.67, "up": [0.37, 1.58], "close": 2.04, "press": [2.17, 2.62], "rush": 2.92},
    "oops": {"sec": 1.87, "press": [1.0, 1.25, 1.54, 1.71]},
    "caught": {"sec": 2.12, "come": 0.04, "close": 0.71},
    "final": {"sec": 3.42, "blink": 0.25, "near": 1.33, "glint": 1.58, "dive": 2.5},
}


def fr(s):
    return int(round(s * FPS))


def cam(frame, cx, cy, z):
    return core.shot(frame, cx, cy, z)


def cam_xy(cx, cy, z):
    """Где окажется точка картинки на экране при такой камере: возвращает функцию (x, y) → (X, Y)."""
    w, h = W / z, H / z
    x0, y0 = min(max(cx - w / 2, 0), W - w), min(max(cy - h / 2, 0), H - h)
    return lambda x, y: ((x - x0) * z, (y - y0) * z)


# ---------- wall: узор → стена ----------
HUB = (2, 5)                             # пузырёк, с которого ролик начинается и которым заканчивается
HUB_AT = (540, 1010)                     # где он стоит на экране в первом кадре
HUB_ZOOM = 3.0
WALL_AT = (800, 1250)                    # точка плёнки на w01, куда «улетает» узор
WALL_STEP = 34.0                         # шаг пузырьков на w01 в этом месте
WALL_CAM = (500, 835, 1.15)              # конечный план: макушка героя ниже заголовка
HERO1 = [(0, 540), (380, 545), (505, 690), (500, 760), (480, 830), (455, 900), (415, 935), (470, 948), (530, 982), (600, 991), (700, 966),
         (766, 946), (774, 905), (790, 866), (798, 832), (808, 822), (819, 830), (824, 842), (832, 812), (842, 804), (849, 812), (858, 800),
         (868, 806), (868, 822), (880, 822), (886, 834), (878, 856), (862, 888), (852, 918), (864, 930), (892, 915), (903, 925), (896, 942),
         (862, 964), (830, 982), (790, 986), (740, 1008), (680, 1040), (610, 1066), (548, 1068), (522, 1104), (470, 1106), (448, 1450),
         (392, 1920), (0, 1920)]
SHEET1 = [(455, 752), (640, 735), (860, 705), (1090, 668), (1090, 1934), (604, 1840), (610, 1372), (590, 1356), (450, 1356)]
EYES1 = [(295, 814, 32, 9, 7, -14, 10), (391, 781, 31, 11, 8, -23, 13)]   # низ — по настоящей линии нижнего века


def first_film(i, pops, z=HUB_ZOOM, at=HUB_AT):
    """Плёнка вокруг главного пузырька: масштаб z, он сам стоит в точке at; сверху — свежие хлопки."""
    f = film()
    cx, cy = Film.centre(*HUB)
    frame = f.view(cx, cy, z, at, pops.popped(i))
    for c, r, age in pops.fresh(i):
        x, y = Film.centre(c, r)
        burst(frame, at[0] + (x - cx) * z, at[1] + (y - cy) * z, Film.R * z, age, c * 7 + r, power=0.9 if z > 0.6 else 0.6)
    return frame


def start_pops():
    """Состояние плёнки на первом кадре: соседи главного пузырька уже лопнули, он один цел («один оставил»)."""
    pops = Pops()
    for c, r, d, _ in rings_from(*HUB, 1.3):
        if d > 0.5:
            pops.set(c, r, -99)
    return pops


def waves(frame, front, t, amp=15.0):
    """w01: плёнка ниже ладони ещё висит свободно — по ней идут складки; выше front она уже прижата."""
    box = (440, 940, W, H)
    gx, gy = grid(box)
    loose = ramp(gy, front, front + 210) * ramp(gx, 470, 560)
    roll = (gy > 1350) & (gx < 606)
    loose = np.where(roll, 0, loose * np.where(gy > 1340, ramp(gx, 606, 700), 1))
    ph = gx / 74 + gy / 210 - t * 7.0
    k = loose * (0.75 + 0.25 * np.sin(gy / 130 + t * 3))
    out = warp(frame, box, amp * np.sin(ph) * k, amp * 0.45 * np.cos(ph * 0.8) * k, 1 + 0.15 * np.cos(ph + 0.5) * k)
    if front < H:                                                       # прижатая линия: блик бежит вниз за ладонью
        line = np.exp(-((gy - front - 40) / 46) ** 2) * ramp(gx, 470, 620) * np.where(roll, 0, 1) * _sheet_only()[940:, 440:]
        part = out[940:, 440:].astype(F32)
        part += (255 - part) * (line * 0.30)[..., None]
        out[940:, 440:] = u8(part)
    return out


_SHEET = []


def _sheet_only():
    """Маска: плёнка на w01 без героя и его руки."""
    if not _SHEET:
        _SHEET.append(poly(SHEET1, 2) * (1 - poly(HERO1, 1.6)))
    return _SHEET[0]


def clip_wall():
    p = P["wall"]
    n = fr(p["sec"])
    pops = start_pops()
    pops.set(*HUB, 1)
    out_ring = [v for v in rings_from(*HUB, 16) if v[2] > 1.2]
    beats = [fr(b) for b in p["beats"]]
    near = [v for v in out_ring if v[2] < 2.3]
    order = [near[(j * 5) % len(near)] for j in range(len(near))]        # не по кругу, а вразнобой
    for j, b in enumerate(beats):
        for c, r, *_ in order[2 * j:2 * j + 2]:
            pops.set(c, r, b)
    p0, p1 = fr(p["pull"][0]), fr(p["pull"][1])
    rng = np.random.default_rng(5)
    for c, r, d, a in out_ring:                                         # на вылете лопается волной, всё гуще
        if pops.get(c, r) > 1e8 and d > 1.2 and rng.random() < 0.72:
            pops.set(c, r, round(p0 - 4 + d * 1.5 + rng.uniform(-1.5, 1.5)))
    img = pic("w01")
    near_z = WALL_STEP / Film.DX                                        # плёнка w01 в масштабе узора
    end_xy = cam_xy(*WALL_CAM)(*WALL_AT)
    s_keys = [(0, math.log(HUB_ZOOM)), (1, math.log(HUB_ZOOM)), (15, math.log(1.22), "out"), (p0, math.log(1.02), "linear"),
              (p1, math.log(near_z * WALL_CAM[2]), "in_out")]
    tone = img[1100:1500, 700:950].reshape(-1, 3).mean(0) / film().tone
    s0, s1 = fr(p["smooth"][0]), fr(p["smooth"][1])

    def frame(i):
        t = i / FPS
        s = math.exp(core.track(s_keys, i))
        if i < p0:
            return u8(first_film(i, pops, s))
        front = core.track([(s0, 980), (s1, 1990, "in_out")], i)
        hand = 7 * math.sin(2 * math.pi * (i - s0) / 11) * (ease((i - s0) / 5) * ease((s1 - i) / 5)) if s0 <= i <= s1 else 0.0
        room = waves(img, front, t) if i < s1 + 2 else img
        room = blink(room, EYES1, blink_at(i, p1 + 9))                  # веко — до сдвига головы, иначе промахнётся мимо глаза
        room = nudge(room, [(845, 885, 75, 105, hand * 0.5, hand), (330, 740, 190, 190, 1.5 * math.sin(t * 2.1), 3.0 * math.sin(t * 2.9))])
        if i >= p1:
            cx, cy, z = WALL_CAM
            return cam(room, cx, cy, z)
        q = (i - p0) / max(p1 - p0, 1)
        z = s / near_z                                                  # w01 в том же масштабе, что и узор
        tau = (1 / z - near_z / 1.02) / (1 / WALL_CAM[2] - near_z / 1.02)
        at = (lerp(HUB_AT[0], end_xy[0], tau), lerp(HUB_AT[1], end_xy[1], tau))
        box = (WALL_AT[0] - at[0] / z, WALL_AT[1] - at[1] / z)
        box = (min(max(box[0], 0), W - W / z), min(max(box[1], 0), H - H / z))
        back = np.asarray(Image.fromarray(room).resize((W, H), Image.LANCZOS, box=(*box, box[0] + W / z, box[1] + H / z)))
        rad = core.track([(0.30, 1700), (0.86, 60, "linear")], q)
        if rad <= 61:
            return back
        front_film = first_film(i, pops, s, at) * lerp(1, tone, ease(q * 1.6))
        gx, gy = grid((0, 0, W, H))
        m = (1 - ramp(np.hypot(gx - at[0], gy - at[1]), rad * 0.55, rad * 1.15)) * (1 - ramp(q, 0.66, 0.88))
        return mix(back, u8(front_film), m)

    return frame, n


# ---------- clap: хлоп · да · обои ----------
DECO = ((224, 158, 44), (38, 130, 128), (206, 92, 62))                  # горчица, бирюза, коралл — обои пятидесятых


def ornament(scale=2):
    """Рисунок обоев пятидесятых: звёзды-искры, ромбы и кружки. Слой RGBA, плитка повторяется."""
    tw, th = 300, 340
    im = Image.new("RGBA", (tw * scale, th * scale), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def spark(x, y, r, col):
        for k in range(8):
            a = math.pi * k / 4
            q = r * (1.0 if k % 2 == 0 else 0.55)
            d.line([(x * scale, y * scale), ((x + q * math.cos(a)) * scale, (y + q * math.sin(a)) * scale)], fill=(*col, 255), width=round(5 * scale))
        d.ellipse([(x - 8) * scale, (y - 8) * scale, (x + 8) * scale, (y + 8) * scale], fill=(*col, 255))

    def rhomb(x, y, a, b, col):
        d.polygon([(x * scale, (y - b) * scale), ((x + a) * scale, y * scale), (x * scale, (y + b) * scale), ((x - a) * scale, y * scale)], fill=(*col, 255))

    spark(75, 85, 58, DECO[0])
    spark(225, 255, 58, DECO[2])
    rhomb(225, 85, 26, 62, DECO[1])
    rhomb(75, 255, 26, 62, DECO[1])
    for x, y, c in ((150, 85, 2), (150, 255, 0), (0, 170, 0), (300, 170, 0), (150, 170, 1), (75, 170, 2), (225, 170, 0)):
        d.ellipse([(x - 9) * scale, (y - 9) * scale, (x + 9) * scale, (y + 9) * scale], fill=(*DECO[c], 255))
    return np.asarray(im), tw, th


def clip_clap():
    p = P["clap"]
    n = fr(p["sec"])
    f_pop, f_yes, f_want = fr(p["pop"]), fr(p["yes"]), fr(p["want"])
    d0, d1 = fr(p["deco"][0]), fr(p["deco"][1])
    img = pic("w01")
    bx, by, br = 898.0, 843.0, 12.5                                     # пузырёк под указательным пальцем
    gx, gy = grid((0, 0, W, H))
    tile, tw, th = ornament()
    top, bot = 752 - (gx - 455) * 0.131, 1812 + (gx - 455) * 0.192      # плоскость плёнки: верхний и нижний край
    v = (gy - top) / (bot - top) * 1180
    u = (gx - 455) * (1 + (gx - 455) / 2600)
    lay = sample(tile, np.mod(u * 1.15, tw) * 2, np.mod(v * 1.15, th) * 2)
    lum = img.astype(F32).mean(2)
    base = np.asarray(Image.fromarray(u8(lum)).filter(ImageFilter.GaussianBlur(26)), dtype=F32)
    printed = lay[..., :3] * np.clip((lum / base) ** 1.3, 0.5, 2.2)[..., None] * 1.05      # блики пузырьков остаются поверх рисунка
    a_deco = lay[..., 3] / 255 * _sheet_only() * 0.80

    def frame(i):
        t = i / FPS
        if i < f_yes:                                                   # ладонь крупно: палец прижал пузырёк — «хлоп»
            push = core.track([(0, 0), (f_pop, 1, "in"), (f_pop + 3, 0.35, "out"), (f_pop + 9, 0)], i)
            im = nudge(img, [(840, 890, 70, 100, 11 * push, 4 * push)]).astype(F32)
            age = i - f_pop
            patch_pop(im, bx, by, br, age, seed=3, power=1.0)
            if 0 <= age < 9:                                            # по плёнке расходится волна
                box = (640, 560, W, 1200)
                x, y = grid(box)
                d = np.hypot(x - bx, y - by)
                k = np.exp(-((d - age * 34) / 26) ** 2) * 6 * (1 - age / 9) * _sheet_only()[560:1200, 640:]
                im = warp(u8(im), box, (x - bx) / (d + 1) * k, (y - by) / (d + 1) * k, 1 + 0.05 * k / 6).astype(F32)
            dx, dy = shake(i, f_pop, 5, 7, 3)
            cx, cy, z = 900 + dx, 868 + dy, 3.0
            out = cam(u8(im), cx, cy, z).astype(F32)
            X, Y = cam_xy(cx, cy, z)(bx, by)
            burst(out, X, Y, br * z * 1.9, age, 5, rays=11, power=1.0, life=8)
            return u8(out)
        if i < f_want:                                                  # лицо: «Да!» — кивок и подмигивание
            k = i - f_yes
            im = blink(img, EYES1[1:], blink_at(k, 6, hold=4))
            im = blink(im, EYES1[:1], blink_at(k, 6, hold=4) * 0.25)
            im = nudge(im, [(330, 740, 190, 200, 0, core.track([(0, 0), (4, 9, "out"), (9, -3), (14, 0)], k))])
            return cam(im, 340, 790, 1.9)
        k = i - f_want
        edge = core.track([(d0, 430), (d1, 1180, "in_out")], i)
        m = a_deco * np.clip((edge - gx - (gy - 1200) * 0.12) / 60, 0, 1)
        im = img.astype(F32)
        im += (printed - im) * m[..., None]
        glow = np.exp(-((gx + (gy - 1200) * 0.12 - edge) / 46) ** 2) * _sheet_only() * (0.55 if d0 <= i <= d1 + 2 else 0)
        im += (255 - im) * glow[..., None]
        sh = np.exp(-((gx * 0.8 + gy * 0.6 - 700 - ((i * 26) % 1500)) / 60) ** 2) * _sheet_only() * 0.16
        im += (255 - im) * sh[..., None]
        im = nudge(blink(u8(im), EYES1, blink_at(k, 20)), [(845, 885, 75, 105, 0, 4 * math.sin(k * 0.55)), (330, 740, 190, 190, 2.5 * math.sin(t * 3), 4 * math.sin(t * 5))])
        return cam(im, *WALL_CAM)

    return frame, n


# ---------- shop: 1957 ----------
def drum(digits, offs, size=132):
    """Барабан года: четыре окошка, цифры прокручиваются. digits — позиция каждого барабана (дробная), offs не нужен."""
    s = 2
    w, h = 104, 168
    pad = 20
    im = Image.new("RGBA", ((w * 4 + 14 * 3 + pad * 2) * s, (h + pad * 2) * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=30 * s, fill=(46, 32, 24, 245), outline=(222, 176, 104, 255), width=5 * s)
    f = core.font(size * s)
    for k, pos in enumerate(digits):
        x0, y0 = (pad + k * (w + 14)) * s, pad * s
        cell = Image.new("RGBA", (w * s, h * s), (246, 232, 204, 255))
        cd = ImageDraw.Draw(cell)
        fast = offs[k]
        for j in range(-1, 3):
            num = (math.floor(pos) + j) % 10
            y = (j - (pos - math.floor(pos))) * h * s + h * s / 2
            cd.text((w * s / 2, y), str(num), font=f, fill=(58, 34, 22, 255), anchor="mm")
        if fast > 0.3:
            arr = np.asarray(cell.resize((w * s, max(2, int(h * s / (1 + 14 * min(fast, 1))))), Image.BOX).resize((w * s, h * s), Image.BICUBIC))
            cell = Image.fromarray(arr, "RGBA")
        sh = np.asarray(cell, dtype=F32).copy()
        yy = np.linspace(-1, 1, h * s, dtype=F32)[:, None, None]
        sh[..., :3] *= 1 - 0.55 * np.abs(yy) ** 3                        # круглый бок барабана
        im.paste(Image.fromarray(u8(sh), "RGBA"), (x0, y0))
        d.line([(x0, y0 + h * s // 2), (x0 + w * s, y0 + h * s // 2)], fill=(58, 34, 22, 70), width=s)
    return np.asarray(im.resize((im.width // s, im.height // s), Image.LANCZOS))


YEARS = [(2, 1), (0, 9), (2, 5), (7, 7)]                                 # 2027 → 1957


def drum_pos(q):
    """Положение четырёх барабанов на доле пути q (0…1): правые крутятся дольше и быстрее."""
    out, fast = [], []
    turns = (-1, -11, -27, -40)
    for k, (a, b) in enumerate(YEARS):
        tail = 1 - 0.16 * (3 - k) / 3
        t = min(q / tail, 1.0)
        e = 1 - (1 - t) ** 2.4
        total = turns[k] + ((b - a) - turns[k]) % 10 if turns[k] < -1 else -1
        total = b - a - 10 * round(abs(turns[k]) / 10) if k else -1
        out.append(a + total * e)
        fast.append(abs(total) * 2.4 * (1 - t) ** 1.4 / 24 if t < 1 else 0.0)
    return out, fast


ROLLS = [((270, 1283, 782, 1409), 1), ((268, 1411, 329, 1536), -1), ((735, 1411, 787, 1536), -1)]
FILM3 = [(331, 1412), (727, 1412), (737, 1480), (744, 1535), (757, 1600), (789, 1700), (827, 1800), (884, 1921), (200, 1921), (236, 1800),
         (265, 1700), (295, 1600), (308, 1535), (322, 1470)]
CURT3 = [([(372, 985), (360, 1130), (341, 1283)], [(478, 985), (516, 1110), (522, 1180), (534, 1283)]),      # шторки: левый и правый край каждой
         ([(542, 985), (532, 1120), (520, 1283)], [(640, 985), (690, 1090), (728, 1283)])]


class Machine:
    """w03: плёнка из-под валиков заново собирается из плитки w02 и ползёт к зрителю; валики крутятся, шторки тянутся вниз."""

    def __init__(self):
        self.img = pic("w03")
        self.box = (196, 1410, 890, H)
        gx, gy = grid(self.box)
        ys = [1411, 1480, 1535, 1600, 1700, 1800, 1921]
        xl = np.interp(gy[:, 0], ys, [331, 320, 308, 295, 265, 236, 200]).astype(F32)[:, None]
        xr = np.interp(gy[:, 0], ys, [727, 737, 744, 757, 789, 827, 884]).astype(F32)[:, None]
        self.row = (-32 + np.sqrt(32 ** 2 + 4 * 0.62 * np.maximum(gy - 1418, -12))) / (2 * 0.62)       # ряд пузырьков: 0 у валика, дальше крупнее
        self.u = (gx - (xl + xr) / 2) / (xr - xl) * 7.45
        part = self.img[1410:H, 196:890]
        big = np.asarray(Image.fromarray(part).filter(ImageFilter.MedianFilter(9)).filter(ImageFilter.GaussianBlur(20)), dtype=F32)
        self.base = big
        edge = np.minimum(gx - xl, xr - gx)
        self.m = ramp(edge, 7, 24) * np.clip((gy - 1412) / 4, 0, 1)
        self.shade = 0.55 + 0.45 * ramp(gy, 1411, 1450)                 # тень под верхним валиком
        self.noise = {}
        rng = np.random.default_rng(3)
        for k, (b, _) in enumerate(ROLLS):
            w = b[2] - b[0]
            a = rng.standard_normal((512, w)).astype(F32)
            a = np.asarray(Image.fromarray(u8(a * 40 + 128)).filter(ImageFilter.BoxBlur(1)).resize((w // 12 + 1, 512), Image.BOX).resize((w, 512), Image.BICUBIC), dtype=F32) - 128
            self.noise[k] = a / 128

    def draw(self, i, run, feed=0.0, inflate=True):
        """run — на сколько рядов плёнка уже проползла; feed — на сколько пикселей втянуты шторки."""
        out = self.img.astype(F32)
        f = film()
        X = Film.OX + (self.u + 30) * Film.DX
        Y = Film.OY + (self.row - run + 400) * Film.DY
        first = 400 - run

        def dome(c, r):                                                 # у самых валиков пузырьки ещё плоские: воздух только закрыли
            g = ramp(r - first, 0.1, 1.7)
            return np.where(g > 0.995, 1.0, g * (1 + 0.25 * np.sin(np.pi * g)))

        tex, (_, _, _, _, d) = f.paint(X, Y, 0.30, lambda c, r: np.zeros(c.shape, dtype=bool), dome if inflate else None)
        det = (tex / f.tone) ** 1.25
        x0, y0, x1, y1 = self.box
        part = out[y0:y1, x0:x1]
        new = self.base * det * self.shade[..., None]
        part += (new - part) * self.m[..., None]
        for k, (b, sgn) in enumerate(ROLLS):                            # блики бегут по валикам
            h = b[3] - b[1]
            yy = np.arange(h, dtype=F32)
            ang = np.arcsin(np.clip((yy - h / 2) / (h / 2), -1, 1)) / math.pi + 0.5
            src = np.mod(ang * 190 - sgn * run * 120 * -1, 511).astype(np.int32)
            nz = self.noise[k][src] * np.sin(np.pi * (yy + 0.5) / h)[:, None]
            reg = out[b[1]:b[3], b[0]:b[2]]
            reg *= (1 + 0.42 * nz)[..., None]
        out = u8(out)
        if feed > 0.5:                                                  # шторки уходят между валиков
            box = (330, 930, 740, 1284)                                 # ткань едет вдоль своих краёв, кольца не тянутся
            gx, gy = grid(box)
            m, dx = np.zeros(gx.shape, dtype=F32), np.zeros(gx.shape, dtype=F32)
            for lo, hi in CURT3:
                one = poly(lo + hi[::-1], 5)[box[1]:box[3], box[0]:box[2]]
                a, b = (np.interp(gy[:, 0], [q[1] for q in e], [q[0] for q in e])[:, None] for e in (lo, hi))
                sa, sb = ((e[-1][0] - e[0][0]) / (e[-1][1] - e[0][1]) for e in (lo, hi))
                dx = np.where(one > m, (sa + (sb - sa) * np.clip((gx - a) / (b - a), 0, 1)) * feed, dx).astype(F32)
                m = np.maximum(m, one)
            m = m * ramp(gy, 985, 1060)
            out = warp(out, box, dx * m, m * feed)
        return out


def clip_shop():
    p = P["shop"]
    n = fr(p["sec"])
    land, f_run, f_close, f_air = fr(p["land"]), fr(p["run"]), fr(p["close"]), fr(p["air"])
    mac = Machine()
    gx, gy = grid((0, 0, W, H))
    lamp = np.hypot(gx - 90, gy - 700)
    far = float(lamp.max())
    grey = np.asarray(pic("w03"), dtype=F32).mean(2, keepdims=True)
    cold = np.clip((pic("w03") * 0.35 + grey * 0.65) * np.array([0.30, 0.40, 0.62], dtype=F32), 0, 255)     # до 1957-го: холодный полумрак
    ratio = cold / np.maximum(pic("w03").astype(F32), 1)
    vig = 1 + 0.10 * np.exp(-(lamp / 420) ** 2)

    def run_at(i):
        """Рядов проползло к кадру i: разгон и ровный ход."""
        k = max(i - f_run, 0) / FPS
        return 2.6 * (k - 0.25 * (1 - math.exp(-k / 0.25)))

    f = film()
    hub_r = 5

    def wide(i):
        t = i / FPS
        im = mac.draw(i, run_at(i))
        im = nudge(im, [(325, 850, 150, 165, 2 * math.sin(t * 3.3), 5 * math.sin(t * 5.2)), (775, 905, 150, 155, -2 * math.sin(t * 2.7), 6 * math.sin(t * 6.1 + 1))])
        w = core.track([(2, 0), (land + 2, 1, "in_out")], i)            # свет лампы заливает мастерскую волной
        if w < 1:
            m = np.clip((w * (far + 900) - lamp) / 620, 0, 1)
            m = (m * m * (3 - 2 * m))[..., None]
            im = im.astype(F32) * (ratio + (1 - ratio) * m)
        else:
            flick = 1 + 0.035 * math.sin(t * 9) * math.sin(t * 23)
            im = im.astype(F32) * (1 + (vig - 1) * flick)[..., None]
        im = u8(im)
        q = min(max((i + 1) / (land + 1), 0), 1)
        gone = core.track([(land + 12, 0), (land + 19, 1, "in")], i)
        if gone < 1:
            lay = drum(*drum_pos(q))
            age = i - land
            grow = 1 + (0.10 * (1 - age / 5) if 0 <= age < 5 else 0)
            im = core.place(im, lay, (540, 605 - 30 * gone), grow=grow, opacity=1 - gone)
        return im

    def close(i):
        k = i - f_close
        feed = 2 + 46 * min(k / max(f_air - f_close - 1, 1), 1)
        im = mac.draw(i, run_at(i) + k * 0.02, feed=feed)
        # камера едет вниз вместе с тканью: кольца стоят на экране у y = 195 и 412, строка подписи ложится между ними; лица остаются выше кадра
        return cam(im, 546, 1059.7 + feed + H / 3.25 / 2, 3.25)

    def macro(i):
        k = i - f_air
        z = lerp(1.38, 1.22, ease(k / 34))
        at = (540, 1010)
        cx, cy = Film.centre(2, hub_r)
        line = core.track([(2, -5.2), (19, 5.6, "linear")], k) + hub_r  # какой ряд сейчас под линией

        def dome(c, r):
            g = np.clip((line - r) * 0.55, 0, 1)
            return np.where(g >= 1, 1.0, np.maximum(g, 0.02) * (1 + 0.35 * np.sin(np.pi * g)))

        out = f.view(cx, cy, z, at, lambda c, r: np.zeros(c.shape, dtype=bool), dome)
        yl = at[1] + (Film.OY + Film.DY * line - cy) * z
        yy = np.arange(H, dtype=F32)[:, None]
        gl = np.exp(-((yy - yl) / 44) ** 2) * 0.62
        out += (np.array([214, 240, 255], dtype=F32) - out) * gl[..., None]      # линия склейки
        rng = np.random.default_rng(8)
        for r in range(hub_r - 5, hub_r + 6):                           # воздух, запертый внутри: искры кружат в куполе
            for c in range(-1, 6):
                X, Y = Film.centre(c, r)
                X, Y = at[0] + (X - cx) * z, at[1] + (Y - cy) * z
                phs = rng.uniform(0, 6.28, 4)
                g = float(np.clip((line - r) * 0.55, 0, 1))
                if g <= 0 or not (-130 < X < W + 130 and -130 < Y < H + 130):
                    continue
                age = (line - r) / 0.64
                for j, ph in enumerate(phs):
                    rad = Film.R * z * (0.22 + 0.16 * j) * g
                    a = ph + (0.20 - 0.03 * j) * k * (1 if j % 2 else -1)
                    x, y = X + rad * math.cos(a), Y + rad * math.sin(a)
                    size = 5.0 * z
                    R = int(size * 2) + 2
                    dx, dy = np.arange(-R, R + 1, dtype=F32)[None, :], np.arange(-R, R + 1, dtype=F32)[:, None]
                    spot = np.clip((size - np.hypot(dx, dy)) / 2 + 0.5, 0, 1) * 0.85 + 0.25 * np.exp(-(dx ** 2 + dy ** 2) / (size * size * 1.6))
                    add(out, np.clip(spot, 0, 1) * g, (226, 246, 255), int(x) - R, int(y) - R)
                flash = math.exp(-age / 2.2) * 0.30 if age >= 0 else 0
                if flash > 0.02:
                    R = int(Film.R * z)
                    dx, dy = np.arange(-R, R + 1, dtype=F32)[None, :], np.arange(-R, R + 1, dtype=F32)[:, None]
                    add(out, np.clip((R * g - np.hypot(dx, dy)) / 6, 0, 1) * flash, (200, 236, 255), int(X) - R, int(Y) - R)
        return u8(out)

    return (lambda i: wide(i) if i < f_close else close(i) if i < f_air else macro(i)), n


# ---------- flop: обои провалились ----------
FRIEND4 = [(640, 1030), (645, 980), (700, 962), (728, 962), (745, 1000), (775, 1030), (800, 1020), (780, 965), (800, 905), (850, 862), (905, 855),
           (965, 880), (1010, 935), (1030, 1005), (1000, 1075), (965, 1120), (965, 1300), (945, 1350), (965, 1540), (1000, 1740), (720, 1740),
           (745, 1520), (745, 1330), (700, 1315), (665, 1310), (668, 1290), (712, 1245), (755, 1250), (768, 1150), (725, 1125), (690, 1050)]
HERO4 = [(110, 850), (140, 775), (240, 755), (330, 790), (365, 850), (370, 940), (560, 870), (560, 940), (420, 1010), (420, 1130), (540, 1160), (540, 1210), (410, 1215), (400, 1700),
         (160, 1700), (240, 1230), (220, 1010), (140, 940)]
TONE4 = np.array([172, 140, 130], dtype=F32)                            # цвет плёнки в тёплой гостиной


def clip_flop():
    p = P["flop"]
    n = fr(p["sec"])
    f_peel, f_land = fr(p["peel"]), fr(p["land"])
    a, b = pic("w04"), pic("w04b")
    gx, gy = grid((0, 0, W, H))
    # стена уже голая, но друга ещё не накрыло: справа всё с w04, а стену за другом продолжаем от чистого места
    row, col0 = b[:, 596:626].astype(F32).mean(1), b[780:810].astype(F32).mean(0)
    clean = row[:, None] * (col0 / col0[596:626].mean(0))[None]
    region = ((gx > 592) & (gy > 782) & (gy < 1302) & ~((gx < 760) & (gy > 1090))).astype(F32)
    bare = mix(b, a, ramp(gx, 600, 640) * ramp(gy, 790, 830))
    bare = mix(bare, u8(clean), blur(region, 4) * (1 - poly(FRIEND4, 3)))
    f = film()
    cloak = 850 + 620 * np.minimum(np.abs(gx - 893) / 262, 1.25) ** 1.7
    cover = blur((np.abs(b.astype(np.int16) - bare.astype(np.int16)).max(2) > 10).astype(F32), 9)
    af = a.astype(F32)
    people = np.maximum(poly(FRIEND4, 10), poly(HERO4, 8))
    wall = blur(((np.abs(a.astype(np.int16) - b).max(2) > 12) & (gy > 466) & (gy < 1300)).astype(F32), 7)
    wall = np.clip(wall * 2.2, 0, 1) * (1 - people) * np.clip((gy - 466) / 3, 0, 1)
    wall = wall * (1 - poly([(612, 1182), (764, 1182), (764, 1320), (612, 1320)], 4))      # приёмник на тумбе — не плёнка

    def sheet(frame, tau, alpha):
        """Плёнка отгибается от карниза вперёд и складывается вниз: сгиб опускается, за ним растёт изнанка; левый край стягивается к другу."""
        loc = np.clip(tau * 1.45 - (1 - gx / W) * 0.45, 0, 1)
        top = 468 + (cloak - 468) * loc ** 1.5 + 22 * np.sin(gx / 90 + tau * 7) * math.sin(math.pi * min(tau, 1)) * (loc > 0)
        xl = -60 + 700 * np.clip((tau - 0.35) / 0.65, 0, 1) ** 1.5 + 26 * np.sin(gy / 120 + 4 * tau) * tau
        bot = top + np.maximum(1490 - cloak, 60) * loc ** 1.1 * (1 + 0.5 * math.sin(math.pi * min(tau, 1))) + 30 * np.sin(gx / 62 + tau * 5) * tau
        bot = np.minimum(bot, 1560 + 20 * np.sin(gx / 50))
        # за сгибом стена голая; ниже сгиба плёнка ещё держится, но уже сползает
        hang = (gy - (top + 30 + 1500 * np.clip(tau - 0.45, 0, 1))) / 26
        keep = np.clip(hang, 0, 1)[..., None] * wall[..., None]
        frame += (af - frame) * keep
        m = np.clip((gy - top) / 2.5, 0, 1) * np.clip((gx - xl) / 3, 0, 1) * np.clip((bot - gy) / 3, 0, 1)
        m *= 1 - ramp(600 - gx, 0, 220) * ramp(tau, 0.45, 0.75)          # хвост слева быстро уходит к другу
        if m.max() <= 0:
            return
        y0, y1 = max(int(top.min()) - 40, 0), min(int(bot.max()) + 4, H)
        sl = slice(y0, y1)
        u = (gx[sl] - xl[sl]) / (1110 - xl[sl]) * 19.5
        v = (gy[sl] - top[sl]) / 50.0
        fold = np.sin(u * 1.5 + 6 * tau) * tau
        tex, _ = f.paint(Film.OX + (u + 0.3 * fold + 40) * Film.DX, Film.OY + (v + 40) * Film.DY, 0.26, lambda c, r: np.zeros(c.shape, dtype=bool))
        det = (tex.mean(2, keepdims=True) / f.tone.mean()) ** 2.0
        col = TONE4 * 1.06 * det * (1 + 0.24 * fold)[..., None]
        k = (m[sl] * alpha * (0.80 - 0.22 * tau))[..., None]
        part = frame[sl]
        part += (col - part) * k
        for line, w in ((top, 0.80), (bot - 5, 0.45)):                  # блик на сгибе и по нижнему краю
            rim = np.exp(-((gy[sl] - line[sl] - 5) / 5) ** 2) * (m[sl] > 0) * min(tau * 6, 1) * alpha * w
            part += (np.array([255, 236, 214], dtype=F32) - part) * rim[..., None]
        sh = np.exp(-np.clip(gy[sl] - bot[sl], 0, None) / 24) * (gy[sl] > bot[sl]) * 0.25 * alpha * np.clip((gx[sl] - xl[sl]) / 40, 0, 1) * min(tau * 5, 1)
        part *= (1 - sh)[..., None]

    def frame(i):
        t = i / FPS
        if i < f_peel:                                                  # гордятся обоями; по плёнке бежит блик, угол уже дрожит
            im = nudge(a, [(225, 870, 125, 130, 3 * math.sin(t * 9), 4 * math.sin(t * 11)), (900, 990, 120, 125, 3 * math.sin(t * 10 + 1), 5 * math.sin(t * 12 + 2)),
                           (1010, 540, 60, 60, -3 * abs(math.sin(i * 1.3)), 5 * abs(math.sin(i * 1.3)))])
            out = im.astype(F32)
            sh = np.exp(-((gx + gy * 0.35 - 250 - i * 1250 / max(f_peel, 1)) / 70) ** 2) * wall * 0.30
            out += (255 - out) * sh[..., None]
            return u8(out)
        if i < f_land:
            out = None
            for sub in (0.0, 0.15, 0.3, 0.45, 0.6):                          # подкадры — смаз быстрого падения
                tau = (i + sub - f_peel + 0.4) / (f_land - f_peel)
                one = bare.astype(F32)
                sheet(one, min(tau, 1.0), 1.0)
                out = one if out is None else out + one
            return u8(out / 5)
        k = i - f_land
        sway = 13 * math.exp(-k / 5.5) * math.sin(k * 1.15 + 0.9)
        box = (600, 830, W, 1560)
        bx, by = grid(box)
        down = np.clip((by - 900) / 600, 0, 1) ** 1.4 * ramp(bx, 604, 680) * (1 - ramp(by, 1500, 1556))
        im = warp(b, box, sway * down, 10 * math.exp(-k / 3.0) * math.cos(k * 1.4) * np.exp(-((bx - 890) / 190) ** 2 - ((by - 930) / 230) ** 2))
        im = nudge(im, [(222, 868, 125, 130, 2.5 * ease(k / 6), 2 * math.sin(k * 0.5))])
        out = im.astype(F32)
        if k < 3:                                                       # летящее полотно растворяется в уже лежащем
            one = bare.astype(F32)
            sheet(one, 1.0, 1.0)
            w = (1 - (k + 1) / 4) * cover[..., None]
            out += (one - out) * w
        gl = np.exp(-((bx * 0.9 + by * 0.5 - 1290 - k * 26) / 42) ** 2) * cover[830:1560, 600:] * 0.35
        part = out[830:1560, 600:]
        part += (255 - part) * gl[..., None]
        dx, dy = shake(i, f_land, 9, 7, 2)
        return cam(u8(out), 540 + dx, 960 + dy, 1.02)

    return frame, n


# ---------- egg: воздух гасит удар ----------
AIR = (224, 246, 255)


def arrow(frame, pts, width, color=AIR, a=1.0):
    """Гладкая стрелка по точкам пути (экранные пиксели) с тёмной каймой; острие — в последней точке."""
    if a <= 0.01 or len(pts) < 2:
        return
    s = 2
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    pad = int(width * 4) + 6
    x0, y0 = int(min(xs)) - pad, int(min(ys)) - pad
    size = ((int(max(xs)) + pad - x0) * s, (int(max(ys)) + pad - y0) * s)
    (x1, y1), (x2, y2) = pts[-2], pts[-1]
    ln = math.hypot(x2 - x1, y2 - y1) or 1
    ux, uy = (x2 - x1) / ln, (y2 - y1) / ln
    layers = []
    for grow in (5, 0):
        im = Image.new("L", size, 0)
        d = ImageDraw.Draw(im)
        w = width + grow * 2
        line = [((x - x0) * s, (y - y0) * s) for x, y in pts[:-1]] + [((x2 - ux * width * 1.2 - x0) * s, (y2 - uy * width * 1.2 - y0) * s)]
        d.line(line, fill=255, width=round(w * s), joint="curve")
        d.ellipse([line[0][0] - w * s / 2, line[0][1] - w * s / 2, line[0][0] + w * s / 2, line[0][1] + w * s / 2], fill=255)
        hl, hw = width * 2.5 + grow * 2, width * 1.55 + grow * 1.7
        tx, ty = x2 + ux * grow * 1.2, y2 + uy * grow * 1.2
        d.polygon([((px - x0) * s, (py - y0) * s) for px, py in ((tx, ty), (tx - ux * hl - uy * hw, ty - uy * hl + ux * hw), (tx - ux * hl + uy * hw, ty - uy * hl - ux * hw))], fill=255)
        layers.append(np.asarray(im.resize((size[0] // s, size[1] // s), Image.LANCZOS), dtype=F32) / 255)
    add(frame, layers[0] * 0.55 * a, (24, 58, 92), x0, y0)
    add(frame, layers[1] * a, color, x0, y0)


def clip_egg():
    p = P["egg"]
    n = fr(p["sec"])
    f_hit, f_flow = fr(p["hit"]), fr(p["flow"])
    img = pic("w06")
    clean = img.astype(F32)
    left, right = clean[760:1110, 395:415].mean(1), clean[760:1110, 668:688].mean(1)
    t = np.linspace(0, 1, 260, dtype=F32)[None, :, None]
    clean[760:1110, 412:672] = left[:, None] * (1 - t) + right[:, None] * t      # небо за яйцом
    cleanu = u8(clean)
    dif = np.abs(img[770:1100, 420:662].astype(F32) - clean[770:1100, 420:662]).max(2)
    al = Image.fromarray(((dif > 26) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(7)).filter(ImageFilter.GaussianBlur(1.0))
    egg = Image.fromarray(np.dstack([img[770:1100, 420:662], np.asarray(al)]), "RGBA")      # середина яйца (540, 934) в центре слоя (121, 165)
    touch = 1142 - 143 + 1                                              # середина яйца в миг касания
    drop = [(0, 250), (5, 770, "out"), (f_hit, touch, "linear"), (f_hit + 5, touch + 58, "out"), (f_hit + 8, touch + 54), (f_hit + 17, touch - 46, "in_out"),
            (f_hit + 30, touch - 30, "in_out")]
    gx, gy = grid((300, 1000, 780, 1300))
    dome = 1266 - 125 * np.sqrt(np.clip(1 - ((gx - 540) / 95) ** 2, 0, 1))      # исходная крышка пузырька

    def frame(i):
        ey = core.track(drop, i)
        ex, tilt = 540.0, 5 * math.sin(i / 7.0) * (1 if i < f_hit else 0.5)
        deep = max(ey - touch, 0.0)
        after = i - f_hit
        ring = 9 * math.exp(-max(after - 9, 0) / 5) * math.sin((after - 9) * 1.2) if after > 9 else 0.0      # отпущенный купол дрожит
        im = cleanu
        if deep > 0.3 or abs(ring) > 0.3:
            low = ey + 143 * np.sqrt(np.clip(1 - ((gx - ex) / 104) ** 2, 0, 1)) - 1
            wide = np.abs(gx - ex) < 104
            top = np.where(wide, np.maximum(dome, low), dome) + ring * np.exp(-((gx - 540) / 60) ** 2)
            top = np.minimum(top, 1258)
            sy = np.where(gy < top, gy - (top - dome), 1266 - (1266 - gy) * (1266 - dome) / np.maximum(1266 - top, 4))
            sy = np.where(gy > 1266, gy, sy)
            sy = np.where(np.abs(gx - 540) > 95, gy, sy)
            bulge = deep * 0.26 * np.exp(-((gx - 540) / 120) ** 4 * 0.9) * np.sign(gx - 540) * np.clip(np.abs(gx - 540) / 80, 0, 1) * ramp(gy, 1120, 1200) * (1 - ramp(gy, 1262, 1276))
            im = cleanu.copy()
            im[1000:1300, 300:780] = u8(sample(cleanu, gx - bulge, sy))
        out = im.astype(F32)
        near = max(0.0, 1 - max(touch - ey, 0) / 230)                   # тень яйца на куполах
        add(out, np.exp(-((gx - ex) / 92) ** 2 - ((gy - 1262) / 12) ** 2) * 0.30 * near, (96, 60, 40), 300, 1000)
        sp = np.asarray(egg.rotate(tilt, resample=Image.BICUBIC))
        back = ey - core.track(drop, i - 0.6) if 0 < i < 5 else 0       # первые кадры яйцо влетает быстро — смаз
        if back > 12:
            steps = 9
            tall = np.zeros((sp.shape[0] + int(back) + 2, sp.shape[1], 4), dtype=F32)
            for j in range(steps):
                o = int(back * j / (steps - 1))
                al1 = sp[..., 3:4].astype(F32) / 255 / steps
                tall[o:o + sp.shape[0], :, :3] += sp[..., :3] * al1
                tall[o:o + sp.shape[0], :, 3:] += al1
            rgb = tall[..., :3] / np.maximum(tall[..., 3:], 1e-4)
            out = core.over(u8(out), u8(np.dstack([rgb, tall[..., 3:] * 255])), (ex - 121, ey - back - 165)).astype(F32)
        else:
            out = core.over(u8(out), sp, (ex - 121, ey - 165)).astype(F32)
        z = core.track([(0, 1.3), (f_hit - 14, 1.36, "linear"), (f_hit + 2, 1.95)], i)
        cy = core.track([(0, 1060), (f_hit - 14, 1060), (f_hit + 2, 1110)], i)
        dx, dy = shake(i, f_hit, 6, 7, 6)
        cx, cy = 540 + dx, cy + dy
        out = cam(u8(out), cx, cy, z).astype(F32)
        at = cam_xy(cx, cy, z)
        k = i - f_hit
        if k >= 0:                                                      # мягкий удар: низкое широкое кольцо
            X, Y = at(540, 1150 + deep * 0.6)
            burst(out, X, Y, 78 * z * 0.62, k * 0.7, 3, rays=0, power=0.55)
        k = i - f_flow
        if k >= 0:                                                      # воздух внутри расходится в стороны и держит яйцо
            on = ease(k / 4) * (1 - ease((i - f_hit - 15) / 6))
            pulse = 1 + 0.10 * math.sin(k * 0.9)
            for sx in (-1, 1):
                path = [at(540 + sx * q * pulse, y) for q, y in ((20, 1226), (42, 1232), (62, 1228), (80, 1214), (92, 1196))]
                m = max(2, round(2 + 3 * ease(k / 5)))
                arrow(out, path[:m], 11, a=on)
                path = [at(540 + sx * q, y) for q, y in ((106 + 10 * pulse, 1182), (134 + 12 * pulse, 1160))]
                arrow(out, path, 10, a=on * ease((k - 3) / 4))
        q = (i - f_hit - 15) / 9
        if 0 <= q <= 1:                                                 # яйцо цело: блик
            X, Y = at(ex - 48, ey - 62)
            star(out, X, Y, 90, math.sin(math.pi * q))
        return u8(out)

    return frame, n


# ---------- pack: компьютеры в плёнке ----------
CAB = [(396, 632), (387, 760), (392, 888), (373, 1017), (369, 1180), (367, 1319), (380, 1447), (400, 1472), (437, 1477), (700, 1480), (942, 1474), (968, 1440),
       (977, 1328), (958, 1182), (962, 1010), (973, 815), (975, 668), (942, 606), (813, 596), (685, 600), (529, 596), (428, 606)]
HAND5 = [(330, 868), (408, 872), (447, 848), (456, 815), (466, 797), (474, 796), (482, 803), (498, 777), (508, 775), (520, 780), (527, 792), (515, 815),
         (521, 824), (516, 836), (500, 858), (488, 880), (472, 882), (440, 905), (408, 930), (400, 952), (330, 958)]
LAMPS = [(x, y) for y in (753, 801, 850) for x in (596, 640, 686, 731, 773, 817, 858)]


def bare_cabinet():
    """Шкаф без плёнки и бечёвки: корпус, панель, тумблеры и решётки нарисованы заново в цветах картинки; вокруг корпуса — стена."""
    img = pic("w05")
    s = 2
    x0, y0, x1, y1 = 350, 580, 1000, 1490
    gx, gy = grid((x0, y0, x1, y1))
    steel = np.array([106, 110, 122], dtype=F32) * (1.10 - 0.26 * (gy - 600) / 880)[..., None]
    warm = np.exp(-np.clip(gx - 386, 0, None) / 120)[..., None]         # слева на корпус падает закатный свет
    steel = steel * (1 + warm * np.array([0.52, 0.28, 0.06], dtype=F32))
    rng = np.random.default_rng(2)
    grain = np.asarray(Image.fromarray(u8(rng.standard_normal((92, 66)) * 30 + 128)).resize((650, 910), Image.BICUBIC).filter(ImageFilter.GaussianBlur(4)), dtype=F32) / 128
    steel *= (0.93 + 0.07 * grain)[..., None]
    im = Image.new("RGBA", ((x1 - x0) * s, (y1 - y0) * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def box(a, b, c, e, r, fill=None, line=None, w=2):
        d.rounded_rectangle([(a - x0) * s, (b - y0) * s, (c - x0) * s, (e - y0) * s], radius=r * s, fill=fill, outline=line, width=w * s)

    for a, b, c, e in ((426, 650, 922, 985), (426, 1020, 664, 1440), (684, 1020, 922, 1440)):      # створки
        box(a + 2, b + 2, c + 2, e + 2, 9, line=(214, 196, 188, 110), w=2)
        box(a, b, c, e, 9, line=(34, 34, 42, 210), w=3)
    for x in (640, 708):
        box(x - 5, 1200, x + 5, 1262, 5, fill=(196, 186, 182, 255), line=(40, 38, 44, 255))
    for cx in (545, 803):                                               # решётки
        for k in range(10):
            y = 1085 + k * 17
            box(cx - 62, y, cx + 62, y + 8, 4, fill=(28, 28, 36, 255))
            d.line([(cx - 60 - x0) * s, (y + 10 - y0) * s, (cx + 60 - x0) * s, (y + 10 - y0) * s], fill=(190, 178, 176, 130), width=s)
    box(552, 714, 886, 944, 7, fill=(64, 60, 64, 255), line=(30, 28, 34, 255), w=4)
    box(556, 718, 890, 948, 7, line=(206, 190, 180, 90), w=1)
    for x, y in LAMPS:
        box(x - 12, y - 12, x + 12, y + 12, 12, fill=(150, 142, 138, 255), line=(36, 32, 34, 255))
        box(x - 8, y - 8, x + 8, y + 8, 8, fill=(206, 150, 70, 255) if y != 801 else (190, 66, 50, 255))
    for x in (596, 640, 686, 731, 773, 817, 858):                       # тумблеры
        box(x - 9, 900, x + 9, 918, 9, fill=(120, 116, 118, 255), line=(34, 32, 36, 255))
        box(x - 4, 884, x + 4, 912, 4, fill=(214, 206, 202, 255), line=(40, 38, 42, 255), w=1)
    for x, y in ((436, 636), (914, 636), (436, 1456), (914, 1456)):
        box(x - 6, y - 6, x + 6, y + 6, 6, fill=(150, 146, 148, 255), line=(40, 40, 46, 255))
    art = np.asarray(im.resize((x1 - x0, y1 - y0), Image.LANCZOS), dtype=F32)
    steel += (art[..., :3] - steel) * (art[..., 3:] / 255)
    body = Image.new("L", im.size, 0)
    ImageDraw.Draw(body).rounded_rectangle([(386 - x0) * s, (606 - y0) * s, (962 - x0) * s, (1478 - y0) * s], radius=16 * s, fill=255)
    body = np.asarray(body.resize((x1 - x0, y1 - y0), Image.LANCZOS), dtype=F32) / 255
    edge = np.minimum.reduce([gx - 386, 962 - gx, gy - 606])
    steel *= (1 + 0.45 * np.exp(-((edge - 5) / 4) ** 2))[..., None]
    hull = Image.fromarray(u8(poly(CAB, 0) * 255)).filter(ImageFilter.MaxFilter(15))
    outer = np.asarray(hull.filter(ImageFilter.GaussianBlur(1.5)), dtype=F32)[y0:y1, x0:x1] / 255
    solid = np.asarray(hull)[y0:y1, x0:x1] > 0
    src = img[y0:y1, x0:x1].astype(F32)
    wall = src.copy()                                                   # стена у корпуса: продолжаем цвет соседних точек строки
    for r in range(wall.shape[0]):
        cols = np.flatnonzero(solid[r])
        if len(cols):
            a, b = cols[0], cols[-1]
            lo = np.median(src[max(r - 3, 0):r + 4, max(a - 7, 0):max(a - 1, 1)].reshape(-1, 3), 0)
            hi = np.median(src[max(r - 3, 0):r + 4, b + 2:b + 8].reshape(-1, 3), 0) if b + 3 < wall.shape[1] else lo
            mid = (a + b) // 2
            wall[r, a:mid], wall[r, mid:b + 1] = lo, hi
    wall = np.asarray(Image.fromarray(u8(wall)).filter(ImageFilter.GaussianBlur(5)), dtype=F32)
    look = wall + (steel - wall) * body[..., None]
    m = outer * (1 - poly(HAND5, 1.5)[y0:y1, x0:x1])
    shade = blur(np.roll(poly(HAND5, 1), (12, 9), (0, 1)), 10)[y0:y1, x0:x1]      # тень ладони на корпусе
    look *= (1 - 0.42 * shade)[..., None]
    out = img.copy()
    out[y0:y1, x0:x1] = u8(src + (look - src) * m[..., None])
    return out


def clip_pack():
    p = P["pack"]
    n = fr(p["sec"])
    r0, r1 = fr(p["roll"][0]), fr(p["roll"][1])
    thud = fr(p["thud"])
    img, bare = pic("w05"), bare_cabinet()
    gx, gy = grid((0, 0, W, H))
    cab = np.asarray(Image.fromarray(u8(poly(CAB, 0) * 255)).filter(ImageFilter.MaxFilter(17)).filter(ImageFilter.GaussianBlur(1)), dtype=F32) / 255
    hand = poly(HAND5, 1.5)
    f = film()
    rng = np.random.default_rng(4)
    seq = rng.random((20, len(LAMPS)))

    def lamps(out, i):
        """Лампочки перемигиваются: часть гаснет, часть вспыхивает."""
        step = i // 3
        for j, (x, y) in enumerate(LAMPS):
            on = seq[step % 20, j] > 0.42 or (i >= thud and (i - thud) // 2 % 2 == 0 and i < thud + 9)
            R = 26
            dx, dy = np.arange(-R, R + 1, dtype=F32)[None, :], np.arange(-R, R + 1, dtype=F32)[:, None]
            d = np.hypot(dx, dy)
            if on:
                col = (255, 196, 92) if y != 801 else (255, 92, 70)
                add(out, 0.75 * np.exp(-(d / 11) ** 2) + 0.18 * np.exp(-(d / 20) ** 2), col, x - R, y - R)
                add(out, 0.8 * np.exp(-(d / 4.5) ** 2), (255, 246, 222), x - R, y - R)
            else:
                add(out, 0.62 * np.clip((10.5 - d) / 2, 0, 1), (66, 52, 48), x - R, y - R)

    def frame(i):
        t = i / FPS
        yr = core.track([(r0, 566), (r1, 1512, "in_out")], i)           # середина рулона: сверху вниз, за ним остаётся плёнка
        done = np.clip((yr - gy) / 3, 0, 1)
        im = mix(bare, img, 1 - (1 - done) * cab)
        out = im.astype(F32)
        lamps(out, i)
        out += (im - out) * hand[..., None]
        if i <= r1 + 3:                                                 # сам рулон: катится, пузырьки бегут по нему
            rad = lerp(46, 30, min(max((i - r0) / (r1 - r0), 0), 1))
            x0, x1 = 352, 992
            y0, y1 = int(yr - rad) - 2, int(yr + rad) + 3
            fade = 1 - ease((i - r1 + 1) / 4)
            if y1 > 540:
                rx, ry = grid((x0, max(y0, 0), x1, min(y1, H)))
                q = (ry - yr) / rad
                inr = np.abs(q) < 1
                ang = np.arcsin(np.clip(q, -1, 1))
                turn = (yr - 566) / rad
                tex, _ = f.paint(Film.OX + (rx - 352) / 36 * Film.DX + 30 * Film.DX, Film.OY + ((ang - turn) * rad / 32 + 300) * Film.DY, 0.17, lambda c, r: np.zeros(c.shape, dtype=bool))
                lum = (tex.mean(2, keepdims=True) / f.tone.mean()) ** 1.7
                lit = 0.34 + 0.52 * np.cos(ang + 0.55).clip(0) + 0.30 * np.exp(-((q + 0.5) / 0.16) ** 2) + 0.10 * (q > 0.8)
                ends = 1 - 0.45 * np.exp(-np.minimum(rx - 352, 992 - rx).clip(0) / 7)      # торцы темнее
                body = np.array([222, 208, 206], dtype=F32) * lum * (lit * ends)[..., None]
                a = inr * np.clip((1 - np.abs(q)) * rad / 1.5, 0, 1) * np.clip((rx - 352) / 5, 0, 1) * np.clip((992 - rx) / 5, 0, 1) * 0.96 * fade
                ys = slice(max(y0, 0), min(y1, H))
                a = a * (1 - hand[ys, x0:x1])
                part = out[ys, x0:x1]
                part += (body - part) * a[..., None]
                sh = np.exp(-np.clip(gy[:, x0:x1] - yr - rad, 0, None) / 24) * (gy[:, x0:x1] > yr + rad) * 0.38 * fade * cab[:, x0:x1]
                out[:, x0:x1] *= (1 - sh)[..., None]
        sh = np.exp(-((gx * 0.75 + gy * 0.66 - 820 - (i * 34 - r1 * 20) % 1500) / 52) ** 2) * cab * done * 0.26
        out += (255 - out) * (sh * (1 - hand))[..., None]
        k = i - thud
        out = u8(out)
        pat = core.track([(thud - 5, 0), (thud - 2, -9, "out"), (thud, 3, "in"), (thud + 3, 0)], i)      # хлопает ладонью по шкафу
        out = nudge(out, [(478, 835, 52, 62, pat, pat * 0.4), (262, 720, 120, 125, 2 * math.sin(t * 3.1), 3.5 * math.sin(t * 4.7))])
        if 0 <= k < 16:                                                 # от хлопка — пыль с верха
            fo = out.astype(F32)
            r2 = np.random.default_rng(9)
            for _ in range(26):
                x, y = r2.uniform(400, 960), r2.uniform(590, 612)
                vx, vy, g = r2.uniform(-60, 60), r2.uniform(-190, -50), 260
                tt = k / FPS
                x, y = x + vx * tt, y + vy * tt + g * tt * tt / 2
                R = int(r2.uniform(5, 13))
                dx = np.arange(-R, R + 1, dtype=F32)
                add(fo, np.exp(-(dx[None, :] ** 2 + dx[:, None] ** 2) / (R * R * 0.3)) * 0.55 * (1 - k / 16), (255, 238, 214), int(x) - R, int(y) - R)
            out = u8(fo)
        dx, dy = shake(i, thud, 7, 7, 5)
        z = 1.06
        return cam(out, 540 + 12 * math.sin(t * 0.9) + dx, 905 + dy, z)

    return frame, n


# ---------- vase: ваза моего друга ----------
VASE7B = [(715, 889), (861, 889), (862, 899), (853, 918), (843, 940), (840, 961), (840, 982), (861, 1018), (883, 1053), (893, 1089), (893, 1139), (886, 1210),
          (879, 1267), (870, 1331), (861, 1380), (735, 1380), (719, 1331), (707, 1281), (698, 1210), (691, 1139), (689, 1089), (693, 1053), (719, 1018),
          (737, 982), (737, 961), (734, 940), (724, 918), (715, 899)]     # ваза на w07b
HAND7 = [(560, 1320), (600, 1310), (650, 1318), (676, 1350), (690, 1400), (690, 1480), (560, 1480)]
PAD7 = [(458, 1522, 22, 25), (506, 1524, 22, 24)]                       # два купола под пальцем на w07


def clip_vase():
    p = P["vase"]
    n = fr(p["sec"])
    u0, u1 = fr(p["up"][0]), fr(p["up"][1])
    f_close, f_rush = fr(p["close"]), fr(p["rush"])
    press = [fr(x) for x in p["press"]]
    a, b = pic("w07"), pic("w07b")
    gx, gy = grid((0, 0, W, H))
    # ваза без плёнки: фон у стены продолжаем вбок, сверху кладём вазу с w07b в масштабе этой картинки (там она на 12 % меньше)
    plain = a.astype(F32)
    strip = np.asarray(Image.fromarray(a[:, 938:948]).filter(ImageFilter.GaussianBlur(2)), dtype=F32).mean(1)
    right = poly([(840, 1000), (941, 1000), (941, 1440), (840, 1440)], 1)
    plain += (strip[:, None] - plain) * right[..., None]
    side = a[1120:1180, 664:692].reshape(-1, 3).mean(0)
    left = poly([(655, 1165), (730, 1165), (730, 1400), (655, 1400)], 4)
    plain += (side * (1 - 0.10 * (gy - 1180) / 200)[..., None] - plain) * left[..., None]
    k = 1.123
    part = sample(b, 788 + (gx[1000:1440, 660:960] - 809) / k, 889 + (gy[1000:1440, 660:960] - 886) / k)
    ratio = a[960:1030, 780:850].reshape(-1, 3).mean(0) / b[954:1017, 762:824].reshape(-1, 3).mean(0)
    vm = poly([(809 + (x - 788) * k, 886 + (y - 889) * k) for x, y in VASE7B], 1.2)[1000:1440, 660:960]
    spot = plain[1000:1440, 660:960]
    spot += (part * ratio - spot) * vm[..., None]
    plain = u8(plain)
    zone = poly([(655, 1000), (945, 1000), (945, 1430), (700, 1430), (655, 1385)], 1) * (1 - poly(HAND7, 2)) * ramp(gy, 1008, 1034)
    f = film()
    pops = Pops()
    pops.set(*HUB, -99)
    ringed = rings_from(*HUB, 15)[1:]
    rng = np.random.default_rng(12)
    span = n - f_rush
    for c, r, d, _ in ringed:                                           # всё быстрее и гуще
        pops.set(c, r, span * 0.80 * (min(d / 13.5, 1.0) ** 0.62) * rng.uniform(0.86, 1.08) - 1)
    counts = [3, 5, 9, 16, 28, 47, 81, 140, 230, 399, 612]

    def frame(i):
        t = i / FPS
        if i < f_close:
            lift = core.track([(u0, 195), (u1, 0, "in_out")], i)        # край плёнки ползёт вверх по вазе
            line = 1186 - 0.62 * (gx - 700) + lift + (7 * np.sin(gx / 33 + i * 0.5) * min(lift / 30, 1) if lift > 1 else 0)
            im = a
            if lift > 0.5:
                m = zone * np.clip((line - gy) / 2.5, 0, 1)
                im = mix(a, plain, m).astype(F32)
                rim = np.exp(-((gy - line - 3) / 5) ** 2) * poly([(690, 1030), (931, 1030), (931, 1500), (690, 1500)], 3) * 0.7 * min(lift / 30, 1) * (1 - poly(HAND7, 2))
                im += (np.array([255, 244, 232], dtype=F32) - im) * rim[..., None]
                im = u8(im)
            im = nudge(im, [(395, 920, 190, 175, 2.5 * math.sin(t * 2.6), 4 * math.sin(t * 4.1)), (612, 1420, 70, 90, 0, -6 * math.sin(math.pi * min(max((i - u0) / (u1 - u0), 0), 1) * 3))])
            fo = im.astype(F32)
            sh = np.exp(-((gx * 0.5 + gy - 1750 + (i * 30) % 900) / 40) ** 2) * ramp(gx, 690, 720) * (1 - ramp(gx, 905, 925)) * ramp(gy, 1060, 1120) * np.clip((gy - line) / 20, 0, 1) * 0.35
            fo += (255 - fo) * sh[..., None]
            return cam(u8(fo), 520, 1040, 1.16)
        if i < f_rush:                                                  # палец крупно: нажал — хлоп, нажал — хлоп
            push = sum(core.track([(q - 4, 0), (q, 1, "in"), (q + 2, 0.5, "out"), (q + 5, 0)], i) for q in press)
            im = nudge(a, [(435, 1405, 78, 98, 2 * push, 11 * push)]).astype(F32)
            for j, q in enumerate(press):
                x, y, rx, ry = PAD7[j]
                patch_pop(im, x, y + 2, rx, i - q, seed=4 + j, ry=ry)
            last = max([q for q in press if q <= i], default=-99)
            dx, dy = shake(i, last, 6, 6, 8)
            cx, cy, z = 486 + dx, 1440 + dy, 2.5
            out = cam(u8(im), cx, cy, z).astype(F32)
            for j, q in enumerate(press):
                X, Y = cam_xy(cx, cy, z)(PAD7[j][0], PAD7[j][1])
                burst(out, X, Y, 24 * z * 1.35, i - q, 21 + j, rays=11, life=7)
            return u8(out)
        k = i - f_rush
        q = k / max(span - 1, 1)
        z = math.exp(lerp(math.log(1.05), math.log(0.34), ease(q * 1.05)))
        at = (540, 1010)
        cx, cy = Film.centre(*HUB)
        out = f.view(cx, cy, z, at, pops.popped(k))
        for c, r, age in pops.fresh(k, 5):
            x, y = Film.centre(c, r)
            X, Y = at[0] + (x - cx) * z, at[1] + (y - cy) * z
            if -80 < X < W + 80 and -80 < Y < H + 80:
                burst(out, X, Y, Film.R * z, age, c * 7 + r, rays=9 if z > 0.6 else 0, power=0.9, life=5)
        dx, dy = shake(0, 0, 3.0 * q, 8, 100 + k)
        out = cam(u8(out), 540 + dx, 960 + dy, 1.015)
        j = min(int(q * 1.12 * (len(counts) - 1)), len(counts) - 1)
        since = k - math.ceil(j * (span - 1) / 1.12 / (len(counts) - 1))
        num = core.text(str(counts[j]), 190 + 60 * q, fill=core.YELLOW)
        return core.place(out, num, (540, 400), grow=(1.18, 1.08)[since] if 0 <= since < 2 else 1.0)

    return frame, n


# ---------- oops · caught: друг застал ----------
FRIEND7 = [(796, 794), (806, 772), (845, 752), (862, 730), (858, 640), (900, 596), (1085, 586), (1085, 1356), (922, 1356), (908, 1336), (922, 1120), (914, 1004),
           (900, 988), (868, 977), (853, 932), (850, 893), (858, 880), (828, 852)]
_ROOM = []


def room7():
    """w07b без друга (пустая дверь — с w07, в тон) и друг отдельным слоем."""
    if not _ROOM:
        a, b = pic("w07").astype(F32), pic("w07b").astype(F32)
        gx, gy = grid((0, 0, W, H))
        plate = a * (b[560:760, 700:840].reshape(-1, 3).mean(0) / a[560:760, 700:840].reshape(-1, 3).mean(0))
        strip = np.asarray(Image.fromarray(u8(plate[:, 938:948])).filter(ImageFilter.GaussianBlur(2)), dtype=F32).mean(1)
        slope = (b[600:860, 790:806].mean(1) - strip[600:860]).mean(0) / 145          # стена чуть меняет тон слева направо
        fill = strip[:, None] + slope * (943 - gx).clip(0, 160)[..., None]
        plate += (fill - plate) * np.clip((944 - gx) / 4, 0, 1)[..., None]
        zone = poly(FRIEND7, 9) * (1 - poly(VASE7B, 1.0))
        zone = np.where(gy > 1300, zone * poly([(905, 1290), (945, 1300), (985, 1356), (W + 9, 1356), (W + 9, 1200), (905, 1200)], 3), zone)
        empty = u8(b + (plate - b) * zone[..., None])
        d = np.abs(b - plate).max(2)
        m = Image.fromarray((((d > 20) & (zone > 0.5)) * 255).astype(np.uint8))
        m = m.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.MinFilter(13)).filter(ImageFilter.GaussianBlur(1.1))
        lay = np.dstack([pic("w07b"), np.asarray(m)])[560:1360, 800:]
        _ROOM.extend([empty, lay])
    return _ROOM


_HEAP = {}


def heap(im, i, power=1.0, key="w07b"):
    """Гора лопнувшей плёнки оседает и поблёскивает: блики перебегают по складкам."""
    if key not in _HEAP:
        rng = np.random.default_rng(7)
        big = [np.asarray(Image.fromarray(u8(rng.random((40, 60)) * 255)).resize((W, H - 1200), Image.BICUBIC), dtype=F32) / 255 for _ in range(2)]
        lum = pic(key)[1200:].astype(F32).min(2)
        _HEAP[key] = (big, np.clip((lum - 120) / 60, 0, 1) * ramp(grid((0, 1200, W, H))[1], 1200, 1290))
    (n0, n1), bright = _HEAP[key]
    wave = np.clip(np.sin(n0 * 19 + i * 0.55) * np.sin(n1 * 17 - i * 0.37), 0, 1) ** 1.5 * bright * power
    out = im.astype(F32)
    part = out[1200:]
    part += (255 - part) * (wave * 0.55)[..., None]
    part *= (1 - 0.12 * power * bright * np.clip(np.sin(n1 * 15 + i * 0.5), 0, 1))[..., None]
    return u8(out)


# Испуганные глаза широко открыты и НЕ моргают: нарисованное веко тянуло бы бровь. Живут взглядом, дрожью и дыханием.
GAZE7B = [((434.5, 968.3), [(393, 988), (396, 978), (403, 968), (415, 962), (425, 960), (435, 961), (443, 967), (447, 977), (449, 985), (443, 992), (432, 999), (418, 1004),
                            (408, 1005), (398, 999)]),
          ((511.3, 929.2), [(481, 947), (482, 937), (488, 928), (497, 922), (507, 921), (517, 923), (522, 930), (524, 940), (522, 948), (515, 957), (505, 963), (489, 966),
                            (484, 958)])]
_GAZE = []


def glance(im, g):
    """Взгляд: зрачки уходят на g·(dx, dy) ВНУТРИ глазного яблока; край века, ресницы и брови неподвижны."""
    if abs(g) < 0.02:
        return im
    if not _GAZE:
        for (cx, cy), pts in GAZE7B:
            box = (int(cx) - 48, int(cy) - 30, int(cx) + 30, int(cy) + 50)
            x, y = grid(box)
            inside = poly(pts, 0.6)[box[1]:box[3], box[0]:box[2]]
            deep = np.asarray(Image.fromarray(u8(inside * 255)).filter(ImageFilter.GaussianBlur(3)), dtype=F32) / 255
            m = np.clip((deep - 0.5) / 0.4, 0, 1) * inside
            m *= 1 - core.ease((np.hypot(x - cx, y - cy) / 11 - 1) / 1.3)
            _GAZE.append((box, m))
    for box, m in _GAZE:
        im = warp(im, box, -2.3 * g * m, 1.1 * g * m)            # больше нельзя: в угол глаза затягивает кожу
    return im


def fear(im, i, lift=0.0):
    """Голова дрожит мелко и часто, плечи ходят от частого дыхания."""
    t = i / FPS
    breath = math.sin(t * 2 * math.pi * 1.5)
    return nudge(im, [(430, 1215, 190, 95, 0, 2.6 * breath), (400, 915, 185, 175, 1.5 * math.sin(i * 1.9) + 2 * math.sin(t * 3), lift + 1.0 * math.sin(i * 2.3) + 1.6 * breath)])


def clip_oops():
    p = P["oops"]
    n = fr(p["sec"])
    press = [fr(x) for x in p["press"]]
    empty, _ = room7()
    spots = [(476, 1498), (500, 1516), (455, 1512), (482, 1530)]

    def frame(i):
        push = sum(core.track([(q - 3, 0), (q, 1, "in"), (q + 3, 0, "out")], i) for q in press)
        jump = core.track([(0, -10), (4, 0, "out")], i)                 # «Ой»: вздрогнул
        look = core.track([(8, 0), (11, 1, "out"), (19, 1), (22, 0, "out")], i)      # покосился на пузырёк и обратно
        im = fear(nudge(glance(empty, look), [(440, 1405, 78, 92, 1.5 * push, 10 * push)]), i, jump)
        im = heap(im, i).astype(F32)
        for j, q in enumerate(press):
            burst(im, *spots[j % 4], 30, i - q, 31 + j, rays=9, life=6)
        cx, cy, z = 430, 1050, 1.28
        return cam(u8(im), cx, cy, z)

    return frame, n


def clip_caught():
    p = P["caught"]
    n = fr(p["sec"])
    f_come, f_close = fr(p["come"]), fr(p["close"])
    empty, lay = room7()

    def frame(i):
        t = i / FPS
        k = i - f_come
        dx = core.track([(0, 290), (9, -12, "out"), (13, 0)], k)        # влетел в дверь и встал
        hop = -9 * abs(math.sin(k * 0.75)) * max(1 - k / 12, 0)
        im = core.over(glance(empty, core.track([(0, 1), (3, 1), (6, 0, "out")], i)), lay, (800 + dx, 560 + hop))      # взгляд — на друга
        if k >= 11:
            im = nudge(im, [(955, 700, 100, 105, 2.5 * math.sin(t * 17), 3 * math.sin(t * 9))])      # голова трясётся от возмущения
        turn = core.track([(4, 0), (10, 1)], i)
        im = fear(nudge(im, [(400, 915, 185, 175, 4 * turn, 0)]), i, -3 * turn)
        if i < f_close:
            return cam(heap(im, i), 560, 1000, 1.06)
        q = i - f_close
        box = core.track([(0, 0), (4, 12, "out"), (7, -3), (11, 0)], q)  # коробка чуть не выпала из рук
        im = nudge(im, [(945, 880, 95, 90, 0, box)])
        s = shake(i, f_close, 5, 9, 4)
        return cam(im, 900 + s[0], 748 + s[1], 2.35)                    # лицо друга — ниже подписи

    return frame, n


# ---------- final: один оставил ----------
EYES7C = [(397, 925, 32, 15, 16, 3, 12), (497, 924, 31, 15, 16, -3, 12)]
LAST = (441.5, 1189.5, 28.5)                                            # последний целый пузырёк на w07c


def clip_final():
    p = P["final"]
    n = fr(p["sec"])
    f_blink, f_near, f_glint, f_dive = fr(p["blink"]), fr(p["near"]), fr(p["glint"]), fr(p["dive"])
    img = pic("w07c")
    first = start_pops()
    first.set(*HUB, 1)
    near = (440, 1012, 1.7)
    bx, by, br = LAST
    sx, sy = cam_xy(*near)(bx, by)
    zend = HUB_ZOOM * Film.R / br
    gx, gy = grid((0, 0, W, H))

    def frame(i):
        t = i / FPS
        im = nudge(img, [(950, 700, 95, 100, -3 * ease((i - 4) / 10), 3 * math.sin(t * 2.6) + 3 * ease((i - 4) / 10)),
                         (440, 1190, 75, 60, 0, 2.2 * math.sin(t * 3.4)) if i < f_dive else (0, 0, 1, 1, 0, 0)])
        im = blink(im, EYES7C, core.track([(f_blink, 0), (f_blink + 4, 0.34, "out"), (f_near + 4, 0.34), (f_near + 10, 0, "in_out")], i))      # скептический прищур; полное моргание отрывало ресницы в уголках
        q = (i - f_glint) / 12
        if i < f_near:
            im = nudge(im, [(440, 870, 175, 190, 2.5 * math.sin(t * 2.2), 2.5 * math.sin(t * 3.1)), (945, 880, 95, 90, 0, 8 * ease((i - 6) / 14))])
            out = cam(heap(im, i, 0.8, "w07c"), 540, 960, 1.0).astype(F32)
            at, z = cam_xy(540, 960, 1.0), 1.0
        elif i < f_dive:
            live = ease((f_dive - i) / 6)                               # к пролёту всё успокаивается: дальше кадр обязан совпасть с картинкой
            k = i - f_near
            im = nudge(im, [(440, 870, 175, 190, 4 * live * math.sin(k * 0.21), 3.5 * live * math.sin(k * 0.33)),
                            (440, 1185, 90, 75, 0, live * core.track([(0, 16), (9, -5, "out"), (15, 0)], k))])      # протягивает ладонь с пузырьком
            out = cam(heap(im, i, 0.8 * live, "w07c"), *near).astype(F32)
            at, z = cam_xy(*near), near[2]
        if i < f_dive:
            if 0 <= q <= 1:
                X, Y = at(bx - 8, by - 11)
                star(out, X, Y, 120, math.sin(math.pi * q))
            return u8(out)
        e = min((i - f_dive) / max(n - 1 - f_dive, 1), 1.0)
        e = e * e * (3 - 2 * e) * 0.5 + e ** 1.6 * 0.5
        z = math.exp(lerp(math.log(near[2]), math.log(zend), e))
        tau = (1 / z - 1 / near[2]) / (1 / zend - 1 / near[2])
        X, Y = lerp(sx, HUB_AT[0], tau), lerp(sy, HUB_AT[1], tau)
        s = z * br / Film.R
        full = first_film(0, first, s, (X, Y))
        if e >= 1:
            return u8(full)
        x0, y0 = min(max(bx - X / z, 0), W - W / z), min(max(by - Y / z, 0), H - H / z)
        back = np.asarray(Image.fromarray(im).resize((W, H), Image.LANCZOS, box=(x0, y0, x0 + W / z, y0 + H / z)), dtype=F32)
        d = np.hypot(gx - X, gy - Y) / (br * z)
        tone = back[max(int(Y) - 20, 0):int(Y) + 20, max(int(X) - 20, 0):int(X) + 20].reshape(-1, 3).mean(0) / film().tone
        full *= lerp(tone, 1.0, ease((e - 0.45) / 0.5))
        inner = np.clip((1.02 - d) * br * z / 6, 0, 1) * ease((e - 0.22) / 0.25)
        edge = 1.0 + 4.6 * ease((e - 0.55) / 0.42) ** 1.3               # из пузырька кругом раскрывается вся плёнка; край — стеклянный ободок
        m = inner
        if edge > 1.01:
            m = np.maximum(inner, np.clip((edge - d) * br * z / 8, 0, 1))
        back += (full - back) * m[..., None]
        if edge > 1.01:
            rim = np.exp(-((d - edge) * br * z / 15) ** 2) * 0.75
            back += (255 - back) * rim[..., None]
        return u8(back)

    return frame, n


CLIPS = {"wall": clip_wall, "clap": clip_clap, "shop": clip_shop, "flop": clip_flop, "egg": clip_egg, "pack": clip_pack, "vase": clip_vase,
         "oops": clip_oops, "caught": clip_caught, "final": clip_final}


# ---------- запуск ----------
def load_times(path):
    for name, vals in json.loads(Path(path).read_text(encoding="utf-8")).items():
        P[name].update({k: v for k, v in vals.items() if k in P[name]})


def peek(out, asks, tw=360):
    """Отдельные кадры на лист."""
    ims = []
    for ask in asks:
        name, _, nums = ask.partition(":")
        frame, n = CLIPS[name]()
        nums = [int(x) for x in nums.split(",")] if nums else [round(k * (n - 1) / 7) for k in range(8)]
        for i in nums:
            i = n - 1 + i + 1 if i < 0 else i
            im = Image.fromarray(frame(i)).resize((tw, tw * 16 // 9), Image.LANCZOS)
            ImageDraw.Draw(im).text((6, 4), f"{name} {i}/{n}", fill=(255, 255, 0), stroke_width=2, stroke_fill=(0, 0, 0), font=core.font(18))
            ims.append(im)
    cols = min(len(ims), max(1, 2160 // tw))
    rows = (len(ims) + cols - 1) // cols
    page = Image.new("RGB", (cols * tw, rows * (tw * 16 // 9)))
    for k, im in enumerate(ims):
        page.paste(im, (k % cols * tw, k // cols * (tw * 16 // 9)))
    page.save(out, quality=88)
    print(out, len(ims), "кадров")


def main(argv):
    suffix, names, asks, out, width = "", [], [], None, 360
    rest = list(argv)
    while rest:
        a = rest.pop(0)
        if a == "--times":
            q = Path(rest.pop(0))
            load_times(q if q.exists() else HERE / q.name)
        elif a.startswith("--suffix="):
            suffix = a.split("=", 1)[1]
        elif a == "--peek":
            out = rest.pop(0)
        elif a.startswith("--w="):
            width = int(a[4:])
        elif a == "sounds":
            import sfx
            return print("звуки:", ", ".join(sfx.make(HERE.parent / "audio/sfx")))
        else:
            (asks if out else names).append(a)
    if out:
        return peek(out, asks, width)
    for name in names or ORDER:
        t = time.time()
        frame, n = CLIPS[name]()
        wrote = core.write_clip(HERE.parent / "overlays" / f"{name}{suffix}.mp4", (frame(i) for i in range(n + SPARE)))
        print(f"{name}{suffix}.mp4: {wrote} кадров ({n} + запас {SPARE}), {time.time() - t:.0f} с", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
