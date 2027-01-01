#!/usr/bin/env python3
"""Сцены выпуска: каждая — чистая функция времени, все события приходят из times.json (его пишет voice.py по словам голоса).

    python3 -I build/draw.py <папка сборки> [сцена …]            # клипы → <папка сборки>/ep/overlays/<сцена>.mp4
    python3 -I build/draw.py <папка сборки> <сцена> 0.5,12f --at  # только кадры (секунды или номера кадров с f) → look/*.png

Нет картинки — честная остановка со списком. Камера в каждой сцене своя; выше CEILING (верх кадра) ничего важного не поднимается.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.dont_write_bytecode = True
EP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(EP / "build"), str(EP.parents[1] / "shorts")]
from fx import core  # noqa: E402
import kit as K  # noqa: E402
from kit import Cam, Mouth, Rays, Rig, Specks, W, H, FPS, blink_at, breath, bump, eyes, flicker, halo, ramp, shoot, steam, sway, u8, up, warm, zone  # noqa: E402

CEILING = 430                                                # ниже подписей (нижний край подписей — 422 px)
NEED = {"hook": ["n01-ask", "n01b-ask"], "oven": ["n02-tandoor"], "crust": ["n03-crust"], "answer": ["n04-ardi", "n04b-ardi"], "friend": ["n05-friend", "n05b-friend"],
        "town": ["n07-morning"], "walk": ["n06-walk", "n06b-walk", "n06c-empty"], "hands": ["n08-hands"], "door": ["n09-door"], "table": ["n10-table", "n10b-table"],
        "tea": ["n11-tea"], "mother": ["n12-mother", "n12b-mother"], "final": ["n13-ardi", "n13b-ardi"]}


def check_pictures(names):
    gone = [f"frames/{p}.png (сцена {n})" for n in names for p in NEED[n] if not (EP / f"frames/{p}.png").exists()]
    if gone:
        sys.exit("нет картинки:\n  " + "\n  ".join(gone))


def pic(name):
    return K.load(EP / f"frames/{name}.png")


def big(im):
    return im.resize((im.width * 2, im.height * 2), Image.LANCZOS)


class Scene:
    """Общие данные сцены: длина, события, рот покадрово. t — секунды от начала сцены."""

    def __init__(self, T, name):
        s = T["scenes"][name]
        self.n, self.f0, self.ev = s["f1"] - s["f0"], s["f0"], s["ev"]
        self.sec = self.n / FPS
        self.T = T

    def mouth(self, who, t):
        i = self.f0 + int(round(t * FPS))
        m = self.T["mouth"][who]
        return m[i] if 0 <= i < len(m) else 0.0

    def talk(self, who, t):
        """Плавная громкость речи (для кивков головы в такт)."""
        i = self.f0 + int(round(t * FPS))
        m = self.T["mouth"][who]
        return sum(m[j] for j in range(i - 4, i + 5) if 0 <= j < len(m)) / 9


class Fire:
    """Живой огонь в настоящем зеве печи: картинка дрожит светом, поверх — языки по форме зева."""

    def __init__(self, src, arch, blur, seed, power):
        xs, ys = [p[0] for p in arch], [p[1] for p in arch]
        x0, y0, x1, y1 = self.box = (min(xs) - 10, min(ys) - 10, max(xs) + 10, max(ys) + 6)
        self.size = ((x1 - x0) * 2, (y1 - y0) * 2)
        self.m = np.asarray(Image.fromarray(zone(polys=[arch], blur=blur)[y0:y1, x0:x1]).resize(self.size, Image.BICUBIC))
        self.under = np.asarray(src.crop((x0 * 2, y0 * 2, x1 * 2, y1 * 2)), np.float32)
        self.seed, self.power = seed, power

    def on(self, im, t):
        fl = flicker(t, self.seed)
        col, _ = K.fire(self.size, t, seed=self.seed + 2)
        im.paste(Image.fromarray(u8(self.under * (1 + (fl - 1) * 2 * self.m[..., None]) + col * (self.m * self.power * fl)[..., None])), (self.box[0] * 2, self.box[1] * 2))
        return fl


class Hook(Scene):
    """n01: Тим поднимает глаза от хлеба и спрашивает; пар, огонь, луч. Камера едет вбок (глубина слоями)."""
    ARCH = [(478, 1148), (478, 1100), (490, 1062), (520, 1036), (558, 1028), (596, 1038), (622, 1064), (634, 1100), (634, 1148)]

    def __init__(self, T, name="hook"):
        super().__init__(T, name)
        a, b = pic("n01-ask"), pic("n01b-ask")
        self.src = big(a)
        self.gaze = eyes(a, b, ellipses=[(284, 1040, 35, 31), (354, 1018, 22, 32)], blur=4)
        self.lids = K.Lids(a, b, ellipses=[(738, 984, 36, 28), (832, 968, 42, 30)], blur=6)
        self.say = Mouth(a, b, [((317, 1118), (307, 1117)), ((363, 1102), (356, 1103)), ((338, 1111), (331, 1110)), ((339, 1114), (333, 1127)), ((338, 1121), (332, 1136)), ((332, 1160), (330, 1165))],
                         polys=[[(294, 1096), (366, 1086), (380, 1100), (372, 1142), (348, 1174), (300, 1170), (286, 1130)]], blur=6)
        tim_head = [(55, 990), (65, 940), (100, 860), (170, 800), (300, 805), (370, 850), (415, 930), (405, 1000), (395, 1070), (370, 1130), (330, 1165), (270, 1160), (200, 1130), (140, 1110), (80, 1050)]
        ardi_head = [(600, 930), (625, 850), (660, 760), (730, 710), (830, 710), (890, 745), (935, 830), (960, 930), (940, 1020), (880, 1070), (800, 1105), (720, 1085), (670, 1040), (610, 980)]
        tim = [(20, 1920), (20, 1600), (50, 1250), (170, 1140), (330, 1160), (400, 1250), (430, 1600), (430, 1920)]
        ardi = [(490, 1500), (560, 1320), (640, 1150), (740, 1100), (870, 1100), (1000, 1160), (1075, 1450), (1060, 1580), (990, 1700), (990, 1920), (570, 1920), (570, 1600)]
        bread = [(530, 1400), (570, 1280), (740, 1225), (890, 1290), (960, 1400), (960, 1500), (850, 1550), (640, 1555), (540, 1490)]
        self.rig = Rig(tim=(zone(polys=[tim, tim_head], grow=16, blur=18), (230, 1500)), ardi=(zone(polys=[ardi, ardi_head], grow=16, blur=18), (780, 1500)),
                       tim_head=(zone(polys=[tim_head], grow=10, blur=16), (235, 1172)), ardi_head=(zone(polys=[ardi_head], grow=10, blur=16), (790, 1122)),
                       bread=(zone(polys=[bread], grow=6, blur=16), (745, 1420)), chest=(zone(ellipses=[(790, 1230, 190, 110), (240, 1260, 190, 120)], blur=46), (790, 1400)),
                       tassel=(zone(polys=[[(868, 755), (900, 770), (930, 815), (905, 850), (880, 820)]], grow=6, blur=9), (868, 764)),
                       oven=(zone(boxes=[(330, 920, 700, 1360)], blur=60), (560, 1100)))
        self.fire = Fire(self.src, self.ARCH, 7, 3, 0.55)
        self.rays = Rays((1120, 560), angle=139, spread=26, length=1500)
        self.dust = Specks(46, (380, 560, 1080, 1300), "dust", seed=4)

    def cam(self, t):
        d = ramp(t, -1.2, max(self.sec, 1.0) + 1.0)
        return Cam(556 - 34 * d, 1000 - 6 * d, 1.055 + 0.03 * d)

    def render(self, t, cam=None, light=True):
        im = self.src.copy()
        look = ramp(t, self.ev["look"] - 0.02, self.ev["look"] + 0.07)
        self.gaze.on(im, look)
        self.lids.on(im, blink_at(t, [0.42, 2.9]))
        self.say.on(im, self.mouth("second", t))
        fl = self.fire.on(im, t)
        c = cam or self.cam(t)
        side = (c.cx - 540) * 0.95
        nod = self.talk("second", t)
        br, br2 = breath(t, 3.2), breath(t, 2.7, 0.4)
        rig = lambda X, Y: self.rig.field(X, Y,                                           # noqa: E731
            oven=dict(dx=side * 0.16), tim=dict(dx=-side * 0.55), ardi=dict(dx=-side * 0.75),
            chest=dict(dy=-2.6 * br), bread=dict(dx=-side * 0.35, dy=-3.5 * br - 5 * ramp(t, 0.1, 1.0), rot=0.5 * sway(t, 8, 2.6)),
            tim_head=dict(rot=-1.5 * look - 1.0 * nod + 0.5 * sway(t, 1, 2.2), dx=3 * look + 2 * nod, dy=-2 * br2 + 3.0 * nod),
            ardi_head=dict(rot=0.9 * sway(t, 5, 3.1) - 0.6, dy=-2.4 * br + 2.0 * sway(t, 6, 2.0)),
            tassel=dict(rot=5.0 * sway(t - 0.2, 5, 1.3)))
        f = np.asarray(shoot(im, c, rig), np.float32)
        if not light:
            return f
        gx, gy = c.to(556, 1090)
        f = warm(f, halo(gx, gy, 230 * c.z, 200 * c.z), 0.085 * (fl - 0.72))
        f = self.rays.draw(f, t, 0.17)
        bx, by = c.to(742, 1250)
        f = steam(f, t, (bx, by, 300), height=430, lean=-0.10, power=0.95, seed=3)
        return self.dust.draw(f, t, 0.24)

    def frame(self, t):
        return self.render(t)


class Oven(Scene):
    """n02: пролёт камеры в печь за спинами друзей, дальше — угли дышат, искры, дрожит воздух; кончается облаком пара."""
    FLY = 0.50

    def __init__(self, T, name="oven"):
        super().__init__(T, name)
        self.hook = Hook(T)
        self.fly = min(self.FLY, self.sec * 0.6)
        im = pic("n02-tandoor")
        self.a = np.asarray(im, np.float32)
        r, g = self.a[..., 0], self.a[..., 1]
        hot = np.clip((r - 150) / 90, 0, 1) * np.clip((g - 50) / 110, 0, 1) * zone(ellipses=[(520, 1420, 270, 200)], blur=14)
        self.hot = np.asarray(Image.fromarray(u8(hot * 255)).filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
        self.near = halo(525, 1400, 430, 470)
        self.depth = Rig(deep=(np.clip(np.hypot((K.FX - 530) / 600, (K.FY - 1390) / np.where(K.FY < 1390, 960, 250)), 0, 1.12).astype(np.float32), (530, 1390)))
        self.sparks = Specks(34, (330, 900, 740, 1500), "spark", seed=9, size=1.25)

    def inside(self, t):
        """Кадр печи без перехода."""
        s = 10
        Y, X = np.mgrid[0:H:s, 0:W:s].astype(np.float32)
        puls = up(K.noise(X * 0.13, Y * 0.13 + t * 9, 61) * 0.6 + K.noise(X * 0.30 + 50, Y * 0.30 + t * 24, 62) * 0.4)
        fl = flicker(t, 11)
        k = self.hot * (0.15 + 1.05 * np.clip((puls - 0.36) * 2.6, 0, 1)) * fl
        a = self.a * (1 - 0.24 * self.hot * np.clip(1.2 - puls * 1.9, 0, 1))[..., None] + k[..., None] * np.array([74, 62, 20], np.float32)
        a = a * (1 + self.near * (0.30 * (fl - 0.97)))[..., None]
        d = ramp(t, -0.6, max(self.sec, 1.0) + 0.5)

        def field(X, Y):
            dx, dy = self.depth.field(X, Y, deep=dict(grow=0.13 * d))
            hz = np.clip((1480 - Y) / 220, 0, 1) * np.clip((Y - 560) / 500, 0, 1) * np.clip(1 - np.abs(X - 530) / 420, 0, 1)
            dx += hz * 5.5 * (K.noise(X * 0.55, Y * 0.42 + t * 150, 71) - 0.5) * 2
            dy += hz * 4.0 * (K.noise(X * 0.5 + 99, Y * 0.42 + t * 150, 72) - 0.5) * 2
            return dx, dy

        z = 1.02 + 0.05 * d
        c = Cam(540, max(960 / z + 2, 922), z, 2.2 * d - 1.1)      # верхние лепёшки — ниже заголовка
        f = np.asarray(shoot(Image.fromarray(u8(a)), c, field), np.float32)
        f = self.sparks.draw(f, t + 2.0, 1.0, color=(255, 150, 52), to=c.to)
        cx, cy = c.to(540, 1230)
        return steam(f, t, (cx, cy, 620), height=900, power=0.34, seed=13, speed=1.2, color=(255, 196, 140))

    def frame(self, t):
        if t >= self.fly:
            return K.veil(self.inside(t), t, 0.80 * ramp(t, self.sec - 0.36, self.sec + 0.04), color=(246, 214, 180))
        v = math.log(self.path(t + 0.5 / FPS).z / self.path(t).z)        # смаз наезда: насколько масштаб растёт, пока открыт затвор
        f = self.flying(t)
        if v < 0.004:
            return f
        n = int(min(5 + v * 120, 16))
        im, acc = Image.fromarray(u8(f)), 0
        for q in range(n):
            s = math.exp(v * (q + 0.5) / n)
            acc = acc + np.asarray(im.transform((W, H), Image.AFFINE, (1 / s, 0, 540 - 540 / s, 0, 1 / s, 960 - 960 / s), Image.BILINEAR), np.float32)
        return acc / n

    def path(self, t):
        """Камера пролёта: плавный разгон, в конце — прямо в зев."""
        u = min(max(t / self.fly, 0.0), 1.0)
        e = u * u * (3 - 2 * u) * 0.45 + u ** 3 * 0.55
        c0 = self.hook.cam(self.hook.sec)
        z = math.exp(math.log(c0.z) + (math.log(7.0) - math.log(c0.z)) * e)
        tau = (1 / z - 1 / c0.z) / (1 / 7.0 - 1 / c0.z)
        return Cam(c0.cx + (557 - c0.cx) * tau, c0.cy + (1092 - c0.cy) * tau, z)

    def flying(self, t):
        u = min(max(t / self.fly, 0.0), 1.0)
        c = self.path(t)
        f = self.hook.render(self.hook.sec + t, cam=c, light=u < 0.35)
        fade = ramp(u, 0.20, 0.55)
        if fade > 0:                                         # в зеве — уже настоящая печь изнутри: угли стоят там же, где огонь
            k = 1 + 4.5 * ramp(u, 0.62, 1.0)
            pts = [c.to(x, y) for x, y in Hook.ARCH]
            mx, my = (float(v) for v in c.to(557, 1092))
            m = Image.new("L", (W // 4, H // 4), 0)
            ImageDraw.Draw(m).polygon([((mx + (float(x) - mx) * k) / 4, (my + (float(y) - my) * k * (1 + 0.6 * ramp(u, 0.6, 1))) / 4) for x, y in pts], fill=255)
            q, s = ramp(u, 0.35, 0.86), 0.36 + 0.64 * ramp(u, 0.15, 0.86)
            ax, ay, sx, sy = 530 + 10 * q, 1330 - 370 * q, mx + (540 - mx) * q, my + (960 - my) * q
            go = (1 / s, 0, ax - sx / s, 0, 1 / s, ay - sy / s)
            sm = Image.fromarray(u8(self.inside(t))).transform((W, H), Image.AFFINE, go, Image.BICUBIC)
            full = Image.new("L", (W, H), 255).transform((W // 4, H // 4), Image.AFFINE, tuple(v * (1 if i % 3 == 2 else 4) for i, v in enumerate(go)))
            m = np.minimum(np.asarray(m.filter(ImageFilter.GaussianBlur(2 + 1.2 * c.z)), np.float32), np.asarray(full.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(3)), np.float32) if s < 0.999 else 255)
            f = f + (np.asarray(sm, np.float32) - f) * (np.clip(up(m / 255), 0, 1) * fade)[..., None]
        return f


class Crust(Scene):
    """n03: макро — камера скользит вдоль стола (ближний край едет быстрее дальнего), резкость идёт от края к середине, свет по корочке."""

    def __init__(self, T, name="crust"):
        super().__init__(T, name)
        im = pic("n03-crust")
        self.lv = [np.asarray(im, np.float32)] + [np.asarray(K.blurred(im, s), np.float32) for s in (3.2, 8.0)]
        lum = self.lv[0].mean(2)
        self.shine = np.clip((lum - 135) / 80, 0, 1) ** 1.3 * zone(ellipses=[(540, 1010, 560, 375)], blur=12)
        self.bread = zone(ellipses=[(540, 1010, 570, 380)], blur=20)
        self.dust = Specks(40, (200, 420, 1080, 1150), "dust", seed=14)
        o = T["scenes"]["oven"]
        self.before = (o["f1"] - o["f0"]) / FPS

    def frame(self, t):
        u = ramp(t, 0.05, max(self.sec - 0.15, 0.6))
        y = np.arange(H, dtype=np.float32)
        plane = 1190 - 330 * u                                    # где сейчас резко (строка картинки)
        far = np.clip((np.abs(y - plane) - 130) / 330, 0, 1) * np.where(y < 620, 0.35, 1.0) * (0.25 + 0.75 * ramp(t, 0.0, 0.3))
        w1, w2 = np.clip(far * 2, 0, 1), np.clip(far * 2 - 1, 0, 1)
        a = self.lv[0] + (self.lv[1] - self.lv[0]) * w1[:, None, None]
        a = a + (self.lv[2] - a) * w2[:, None, None]
        d = K.FX * 0.86 + (K.FY - 1000) * 0.45
        x = 1250 - 1500 * ramp(t, -0.5, self.sec + 0.5)
        band = np.exp(-((d - x) / 210) ** 2)
        a = a * (1 + 0.10 * self.bread * band)[..., None] + (self.shine * band)[..., None] * np.array([92, 78, 48], np.float32)
        s = ramp(t, -0.5, self.sec + 0.6) - 0.5

        def field(X, Y):
            near = np.clip((Y - 560) / 900, 0, 1.25)
            return -s * 92 * (near - 0.35), 10 * s * (near - 0.4)

        c = Cam(540 + 10 * s, 972, 1.085 - 0.02 * s, 1.4 * s)
        f = np.asarray(shoot(Image.fromarray(u8(a)), c, field), np.float32)
        x, y0 = c.to(540, 840)
        f = steam(f, t + 3, (x, y0, 760), height=620, lean=0.12, power=0.80, seed=23, speed=0.9, scale=1.5)
        f = self.dust.draw(f, t, 0.30)
        return K.veil(f, t + self.before, 0.80 * (1 - ramp(t, -0.06, 0.40)), color=(246, 214, 180))


class Answer(Scene):
    """n04: Арди кивает «болот», говорит, моргает, хлеб в руках чуть приподнимается. Камера огибает его дугой."""
    ARCH = [(232, 1158), (236, 1100), (262, 1055), (310, 1030), (360, 1034), (400, 1066), (420, 1110), (424, 1158)]

    def __init__(self, T, name="answer"):
        super().__init__(T, name)
        a, b = pic("n04-ardi"), pic("n04b-ardi")
        self.src = big(a)
        self.lids = K.Lids(a, b, ellipses=[(545, 892, 43, 31), (684, 897, 55, 33)], blur=6)
        self.say = Mouth(a, b, [((556, 994), (558, 997)), ((670, 994), (664, 996)), ((605, 1009), (607, 1007)), ((606, 1012), (607, 1026)), ((607, 1021), (607, 1038)), ((610, 1076), (607, 1082))],
                         polys=[[(535, 980), (690, 980), (700, 1010), (682, 1052), (640, 1088), (582, 1088), (545, 1052), (525, 1010)]], blur=8)
        head = [(415, 830), (390, 790), (425, 700), (500, 610), (600, 556), (700, 552), (800, 575), (872, 700), (885, 860), (860, 1000), (740, 1062), (615, 1082), (560, 1060), (480, 1000), (435, 920)]
        body = [(200, 1920), (200, 1500), (330, 1200), (540, 1100), (720, 1100), (890, 1190), (1030, 1600), (1000, 1920)]
        bread = [(290, 1560), (340, 1440), (400, 1310), (600, 1262), (790, 1320), (880, 1450), (905, 1600), (860, 1680), (700, 1700), (480, 1700), (320, 1650)]
        self.rig = Rig(ardi=(zone(polys=[head, body], grow=18, blur=20), (620, 1500)), head=(zone(polys=[head], grow=10, blur=18), (628, 1118)),
                       bread=(zone(polys=[bread], grow=6, blur=22), (600, 1560)), chest=(zone(ellipses=[(620, 1210, 250, 110)], blur=50), (620, 1400)),
                       tassel=(zone(polys=[[(795, 620), (830, 620), (875, 720), (830, 745), (805, 700)]], grow=8, blur=10), (805, 628)),
                       oven=(zone(boxes=[(-50, 860, 460, 1380)], blur=60), (330, 1100)))
        self.fire = Fire(self.src, self.ARCH, 9, 21, 0.42)
        self.rays = Rays((1150, 480), angle=134, spread=24, length=1600, seed=8)
        self.dust = Specks(44, (120, 480, 1080, 1300), "dust", seed=6)

    def frame(self, t):
        ev = self.ev
        im = self.src.copy()
        self.lids.on(im, blink_at(t, [0.30, ev["here"] - 0.12, ev["done"] - 0.05]))
        self.say.on(im, self.mouth("main", t))
        fl = self.fire.on(im, t)
        s = ramp(t, -0.8, self.sec + 0.8) - 0.5
        c = Cam(560 + 26 * s, 985 + 8 * s, 1.075 - 0.035 * s, 0.5 * s)
        side = 30 * s
        talk, br = self.talk("main", t), breath(t, 3.3)
        nod = bump(t, ev["yes"] + 0.10, 0.18, 0.34) + 0.55 * bump(t, ev["yes"] + 0.55, 0.16, 0.34) + 0.6 * bump(t, ev["aim"] + 0.12, 0.18, 0.42)
        lift = ramp(t, ev["here"] - 0.1, ev["here"] + 0.5)
        rig = lambda X, Y: self.rig.field(X, Y, oven=dict(dx=side * 0.15), ardi=dict(dx=-side * 0.8), chest=dict(dy=-3.4 * br),      # noqa: E731
            bread=dict(dx=-side * 0.45, dy=-3.0 * br - 9 * lift + 2 * sway(t, 3, 2.4), rot=0.45 * sway(t, 4, 3.0)),
            head=dict(dy=9.5 * nod - 2.6 * br + 2.5 * talk, rot=0.9 * sway(t, 2, 3.4) + 0.9 * talk - 0.7 * nod, grow=0.004 * nod),
            tassel=dict(rot=6.0 * sway(t - 0.15, 2, 1.25) - 7 * nod))
        f = np.asarray(shoot(im, c, rig), np.float32)
        gx, gy = c.to(330, 1100)
        f = warm(f, halo(gx, gy, 260, 220), 0.085 * (fl - 0.72))
        f = self.rays.draw(f, t, 0.15)
        bx, by = c.to(600, 1300 - 9 * lift)
        f = steam(f, t, (bx, by, 400), height=560, lean=-0.06, power=0.85, seed=33)
        return self.dust.draw(f, t, 0.22)


class Friend(Scene):
    """n05: Тим слушает, наклоняет голову и спрашивает; блик по очкам, кудри шевелятся. Камера чуть подходит снизу."""

    def __init__(self, T, name="friend"):
        super().__init__(T, name)
        a, b = pic("n05-friend"), pic("n05b-friend")
        self.src = big(a)
        self.lids = K.Lids(a, b, ellipses=[(536, 988, 68, 55), (722, 928, 47, 56)], blur=6)
        self.say = Mouth(a, b, [((638, 1165), (644, 1175)), ((746, 1118), (729, 1127)), ((696, 1145), (692, 1143)), ((697, 1149), (686, 1180)), ((707, 1160), (692, 1196)), ((660, 1256), (668, 1262))],
                         polys=[[(606, 1128), (752, 1092), (806, 1104), (792, 1160), (748, 1228), (690, 1272), (620, 1268), (586, 1200)]], blur=8)
        head = [(20, 810), (55, 700), (185, 560), (295, 436), (480, 426), (655, 495), (765, 535), (875, 660), (855, 800), (845, 960), (805, 1130), (735, 1250), (600, 1266), (450, 1244), (400, 1220), (270, 1195), (145, 1085), (55, 950)]
        body = [(-40, 1940), (-40, 1560), (100, 1440), (330, 1270), (420, 1210), (620, 1250), (800, 1350), (960, 1500), (1000, 1940)]
        self.rig = Rig(tim=(zone(polys=[head, body], grow=18, blur=20), (520, 1500)), head=(zone(polys=[head], grow=12, blur=18), (520, 1300)),
                       curls=(zone(ellipses=[(330, 520, 330, 130), (700, 590, 150, 90), (90, 800, 90, 200)], blur=36), (440, 800)),
                       chest=(zone(ellipses=[(500, 1420, 360, 110)], blur=60), (500, 1600)))
        lens = zone(ellipses=[(529, 1003, 82, 80), (742, 930, 66, 78)], blur=3)
        self.lens = np.asarray(Image.fromarray(u8(lens * 255)).resize((W * 2, H * 2), Image.BICUBIC).crop((840, 1660, 1660, 2200)), np.float32)
        self.dust = Specks(40, (300, 480, 1080, 1400), "dust", seed=16)
        self.rays = Rays((1150, 420), angle=140, spread=22, length=1500, seed=18)
        y, x = np.mgrid[0:540, 0:820].astype(np.float32)
        self.diag = x + 0.75 * y

    def frame(self, t):
        ev = self.ev
        im = self.src.copy()
        self.lids.on(im, blink_at(t, [0.04] + [ev["done"] + 0.10] * (ev["done"] > 1.5)))
        self.say.on(im, self.mouth("second", t))
        g = -150 + 1500 * ramp(t, 0.05, self.sec + 0.1)
        band = np.exp(-((self.diag - g) / 46) ** 2) * 0.34 + np.exp(-((self.diag - g + 120) / 20) ** 2) * 0.22
        im.paste(Image.new("RGB", (820, 540), (255, 250, 240)), (840, 1660), Image.fromarray(u8(self.lens * band)))
        s = ramp(t, -0.5, self.sec + 0.5)
        c = Cam(548 - 10 * s, 948 - 4 * s, 1.03 + 0.03 * s, -0.5 * s)
        talk, br = self.talk("second", t), breath(t, 2.9, 0.2)
        ask = ramp(t, ev["ask"] - 0.12, ev["ask"] + 0.45)
        rig = lambda X, Y: self.rig.field(X, Y, tim=dict(dx=-9 * s), chest=dict(dy=-4 * br),                                      # noqa: E731
            head=dict(rot=1.1 * ask + 0.7 * talk + 0.3 * sway(t, 9, 2.4), dx=3 * ask, dy=6 * ask - 2.5 * br + 3.5 * talk),
            curls=dict(dx=2.6 * sway(t, 3, 1.5), dy=1.4 * sway(t, 4, 1.1)))
        f = np.asarray(shoot(im, c, rig), np.float32)
        f = self.rays.draw(f, t, 0.13)
        return self.dust.draw(f, t, 0.24)


def cut_layer(name):
    """Вырезанный герой (build/cut, делает cut.py) → RGBA вдвое крупнее."""
    return big(Image.open(EP / f"build/cut/{name}.png").convert("RGBA"))


def over(frame, layer):
    """Слой с прозрачностью (RGBa, цвет уже умножен) поверх кадра float32."""
    a = np.asarray(layer, np.float32)
    return frame * (1 - a[..., 3:] / 255) + a[..., :3]


class Town(Scene):
    """n07: салават. Один спокойный кадр без склеек: камера почти стоит, плывут облака и туман, светлеет утро, чуть дышит трава."""

    def __init__(self, T, name="town"):
        super().__init__(T, name)
        im = pic("n07-morning")
        self.src = big(im)
        sky = np.clip((590 - K.FY) / 130, 0, 1).astype(np.float32)
        self.rig = Rig(sky=(sky, (540, 560)), near=(np.clip((K.FY - 1180) / 640, 0, 1).astype(np.float32), (540, 1100)),
                       mid=(np.clip((K.FY - 820) / 340, 0, 1).astype(np.float32), (540, 900)))
        self.grass = np.clip((K.FY - 1440) / 200, 0, 1).astype(np.float32)
        self.trees = zone(boxes=[(20, 700, 210, 1090), (200, 760, 300, 900), (380, 770, 450, 900), (730, 760, 880, 1000), (1000, 790, 1080, 980)], blur=26)
        self.mist = np.clip(1 - np.abs(K.FY - 790) / 62, 0, 1).astype(np.float32) ** 1.3
        self.sun = halo(1008, 648, 330, 260)
        self.low = halo(980, 1250, 760, 560) * np.clip((K.FY - 760) / 200, 0, 1).astype(np.float32)
        self.keep = 1 - zone(boxes=[(405, 735, 625, 1010)], blur=10)      # мечеть туманом не закрываем
        self.g, self.tr = K.coarse(self.grass), K.coarse(self.trees)

    def frame(self, t):
        u = min(max(t / max(self.sec, 1), 0), 1)
        c = Cam(540 + 7 * u, 960, 1.045 + 0.028 * u)

        def field(X, Y):
            dx, dy = self.rig.field(X, Y, sky=dict(dx=3.4 * t, grow=0.004 * u), mid=dict(dx=-3.0 * u, grow=0.006 * u), near=dict(dx=-7.0 * u, grow=0.020 * u))
            gx, gy = np.clip(X / K.G, 0, K.GX.shape[1] - 1).round().astype(int), np.clip(Y / K.G, 0, K.GX.shape[0] - 1).round().astype(int)
            dx += self.g[gy, gx] * 2.6 * np.sin(X / 130 + Y / 210 - t * 1.5) + self.tr[gy, gx] * 1.5 * np.sin(X / 90 - t * 1.25) * np.clip((1060 - Y) / 250, 0, 1)
            return dx, dy

        f = np.asarray(shoot(self.src, c, field), np.float32)
        s = 12
        Y, X = np.mgrid[0:H:s, 0:W:s].astype(np.float32)
        n = up(K.noise(X * 0.055 - t * 1.6, Y * 0.20, 81) * 0.65 + K.noise(X * 0.12 - t * 2.6, Y * 0.32 + 40, 82) * 0.35)
        m = self.mist * self.keep * np.clip((n - 0.30) * 1.9, 0, 1) * 0.42
        f = f + (np.array([255, 232, 212], np.float32) - f) * m[..., None]
        f = warm(f, self.sun, 0.05 + 0.055 * u + 0.008 * sway(t, 5, 4.0), (1.0, 0.80, 0.48))
        return f * (1 + self.low * 0.075 * u)[..., None]


class Walk(Scene):
    """n06: друзья идут. Фон — пустая улица n06c не в фокусе, она уходит назад; шаг, взгляды, Арди говорит."""
    STEP = 0.54

    def __init__(self, T, name="walk"):
        super().__init__(T, name)
        a, b = pic("n06-walk"), pic("n06b-walk")
        self.back = K.blurred(pic("n06c-empty"), 4.2)
        self.ardi, self.tim = cut_layer("n06-ardi"), cut_layer("n06-tim")
        self.a_lids = K.Lids(a, b, ellipses=[(706, 973, 34, 26), (803, 965, 38, 28)], blur=5)
        self.t_lids = K.Lids(a, b, ellipses=[(296, 1037, 27, 26), (362, 1018, 15, 27)], blur=3)
        self.say = Mouth(a, b, [((727, 1045), (733, 1052)), ((802, 1035), (792, 1046)), ((759, 1050), (760, 1049)), ((759, 1052), (762, 1064)), ((760, 1059), (762, 1075)), ((766, 1094), (768, 1099))],
                         polys=[[(716, 1036), (745, 1036), (800, 1022), (816, 1032), (804, 1066), (778, 1100), (748, 1096), (722, 1068)]], blur=6)
        ah = [(600, 930), (620, 860), (650, 790), (720, 730), (830, 720), (900, 750), (950, 830), (955, 940), (940, 1040), (880, 1085), (800, 1108), (740, 1100), (680, 1060), (615, 1000)]
        th = [(55, 1000), (70, 900), (130, 820), (190, 795), (320, 805), (420, 890), (430, 960), (420, 1050), (395, 1100), (360, 1155), (290, 1165), (190, 1145), (130, 1125), (70, 1060)]
        self.arig = Rig(head=(zone(polys=[ah], grow=12, blur=16), (800, 1100)), bread=(zone(ellipses=[(775, 1400, 240, 170)], blur=40), (775, 1420)),
                        tassel=(zone(polys=[[(880, 760), (915, 770), (950, 830), (920, 870), (890, 830)]], grow=8, blur=10), (882, 770)),
                        chest=(zone(ellipses=[(800, 1220, 210, 110)], blur=46), (800, 1400)), low=(np.clip((K.FY - 1500) / 400, 0, 1).astype(np.float32), (790, 1500)))
        self.trig = Rig(head=(zone(polys=[th], grow=12, blur=16), (245, 1165)), curls=(zone(ellipses=[(230, 850, 210, 90)], blur=30), (240, 960)),
                        arm=(zone(boxes=[(380, 1300, 520, 1920)], blur=40), (420, 1230)), low=(np.clip((K.FY - 1500) / 400, 0, 1).astype(np.float32), (240, 1500)))
        self.glow = halo(150, 700, 620, 700)
        self.leaf = Specks(26, (0, 420, 1080, 1500), "dust", seed=44)

    def dapple(self, t):
        """Пятнистая тень деревьев, под которыми они проходят."""
        s = 15
        Y, X = np.mgrid[0:H:s, 0:W:s].astype(np.float32)
        n = K.noise(X * 0.075 + 20, Y * 0.055 - t * 17, 91) * 0.62 + K.noise(X * 0.16, Y * 0.12 - t * 30, 92) * 0.38
        return up(np.clip((n - 0.46) * 3.2, -1, 1))

    def frame(self, t):
        u = ramp(t, -0.6, self.sec + 0.6)
        ph = math.pi * t / self.STEP
        zb = 1.17 - 0.085 * u                                    # улица уходит назад — они идут на нас
        bob_cam = 1.3 * math.sin(2 * ph + 0.6)
        f = np.asarray(shoot(self.back, Cam(540 - 12 * u + 3 * math.sin(ph), 930 + bob_cam, zb)), np.float32)
        shade = self.dapple(t)
        for who in ("tim", "ardi"):
            p = ph if who == "ardi" else ph * 0.97 + 1.35
            up_, side = abs(math.sin(p)), math.cos(p)
            late = abs(math.sin(p - 0.45))
            talk = self.talk("main", t)
            if who == "ardi":
                im = self.ardi.copy()
                self.a_lids.on(im, blink_at(t, [0.50, 2.55, 4.6]))
                self.say.on(im, self.mouth("main", t))
                c = Cam(540, 960, 1.0 + 0.012 * u)
                fld = lambda X, Y: self.arig.field(X, Y, head=dict(dy=4.5 * (late - 0.6) + 2.5 * talk, rot=-0.7 * side + 0.8 * sway(t, 6, 2.9) + 0.9 * talk), chest=dict(dy=1.5 * late),      # noqa: E731
                                                   bread=dict(dy=5 * (late - 0.5), rot=0.7 * side), tassel=dict(rot=9 * math.cos(p - 0.9)), low=dict(dx=7 * side))
            else:
                im = self.tim.copy()
                self.t_lids.on(im, blink_at(t, [1.45, 3.7]))
                c = Cam(540, 960, 1.0 + 0.016 * u)
                fld = lambda X, Y: self.trig.field(X, Y, head=dict(dy=4.5 * (late - 0.6), rot=0.8 * side + 1.5 * ramp(t, 0.1, 0.9) + 0.5 * sway(t, 7, 2.2)), curls=dict(dy=3.5 * (late - up_), dx=1.5 * side),      # noqa: E731
                                                   arm=dict(rot=1.6 * side), low=dict(dx=-7 * side))
            dy, dx, roll = -7.0 * (up_ - 0.62), 4.0 * side, 0.32 * side
            r = math.radians(roll)
            body = lambda X, Y, fld=fld, dx=dx, dy=dy, r=r: (lambda d: (d[0] + dx - r * (Y - 1900), d[1] + dy + r * (X - 540) * 0.5 + 8))(fld(X, Y))      # noqa: E731
            lay = np.asarray(shoot(im.convert("RGBa"), c, body), np.float32)
            k = 1 + shade * (0.085 if who == "ardi" else 0.10)
            lay[..., :3] *= k[..., None]
            f = over(f, lay)
        f = warm(f, self.glow, 0.05 + 0.015 * sway(t, 3, 1.7), (1.0, 0.82, 0.52))
        return self.leaf.draw(f, t * 1.6, 0.20)


class Hands(Scene):
    """n08: тёплый хлеб в руках на ходу: шаг, пятна света сквозь листву, пар, пальцы чуть сжимают пакет."""
    STEP = 0.54

    def __init__(self, T, name="hands"):
        super().__init__(T, name)
        im = pic("n08-hands")
        self.src = big(im)
        bread = [(150, 800), (160, 640), (230, 500), (340, 410), (540, 360), (740, 410), (850, 500), (915, 640), (925, 800), (900, 1000), (840, 1210), (540, 1225), (240, 1210), (170, 1000)]
        lh, rh = [(0, 900), (60, 780), (170, 700), (290, 720), (300, 790), (200, 830), (370, 950), (410, 1020), (350, 1160), (200, 1170), (60, 1120)], [(1080, 900), (1010, 780), (900, 700), (790, 720), (780, 790), (880, 830), (700, 950), (670, 1020), (730, 1160), (880, 1180), (1020, 1120)]
        self.rig = Rig(load=(zone(polys=[bread, lh, rh], grow=12, blur=26), (540, 1000)), lh=(zone(polys=[lh], blur=18), (120, 950)), rh=(zone(polys=[rh], blur=18), (960, 950)),
                       chest=(zone(ellipses=[(540, 180, 420, 260)], blur=70), (540, 400)), low=(np.clip((K.FY - 1250) / 400, 0, 1).astype(np.float32), (540, 1250)))
        self.crust = zone(ellipses=[(540, 640, 380, 285)], blur=14) * np.clip((820 - K.FY) / 20, 0, 1)
        lum = np.asarray(im, np.float32).mean(2)
        self.shine = np.clip((lum - 130) / 85, 0, 1) ** 1.3 * self.crust

    def frame(self, t):
        u = ramp(t, -0.5, self.sec + 0.5)
        ph = math.pi * (t + 0.2) / self.STEP
        bob, side, late = abs(math.sin(ph)), math.cos(ph), abs(math.sin(ph - 0.45))
        z = 1.174 + 0.004 * u
        c = Cam(540 + 30 - 60 * u + 5 * side, 0, z, 0.0)          # верх картинки прижат: хлеб не поднимается выше CEILING
        s = 15
        Y, X = np.mgrid[0:H:s, 0:W:s].astype(np.float32)
        n = K.noise(X * 0.050 + 7, Y * 0.045 - t * 15, 95) * 0.6 + K.noise(X * 0.12, Y * 0.10 - t * 26, 96) * 0.4
        leaf = up(np.clip((n - 0.44) * 3.4, -1, 1))
        grip = bump(t, self.ev["hope"] + 0.05, 0.3, 0.7)
        rig = lambda X, Y: self.rig.field(X, Y, load=dict(dy=5.5 * late, dx=3.5 * math.cos(ph - 0.4), rot=0.75 * math.cos(ph - 0.3), grow=0.006 * u), chest=dict(dy=5 * bob - 3 * breath(t, 3.1), dx=2 * side),      # noqa: E731
                                          lh=dict(rot=-1.0 * grip, dx=3.5 * grip), rh=dict(rot=1.0 * grip, dx=-3.5 * grip), low=dict(dx=9 * side, dy=5 * bob))
        f = np.asarray(shoot(self.src, c, rig), np.float32)
        glint = np.asarray(shoot(Image.fromarray(u8(self.shine * 255)), c, rig), np.float32) / 255
        f = f * (1 + 0.15 * leaf)[..., None]
        f = f + (glint * np.clip(leaf, 0, 1) * 0.9)[..., None] * np.array([62, 50, 28], np.float32)
        x, y = c.to(540, 400)
        return steam(f, t, (x, y + 20, 470), height=430, lean=0.10, power=0.55, seed=53)


class Door(Scene):
    """n09: Арди на пороге, свет из двери ложится внутрь; мама поворачивается к нему. Камера отъезжает от Арди к обоим."""

    def __init__(self, T, name="door"):
        super().__init__(T, name)
        im = pic("n09-door")
        self.src = big(im)
        mom = [(70, 1900), (80, 1600), (130, 1200), (125, 1000), (135, 780), (200, 705), (300, 715), (350, 800), (345, 930), (430, 1150), (430, 1900)]
        mom_h = [(120, 1020), (130, 800), (190, 712), (290, 712), (350, 800), (345, 930), (300, 960), (320, 1010), (290, 1060), (200, 1060)]
        ardi = [(530, 1190), (600, 1010), (690, 950), (770, 950), (860, 1000), (935, 1180), (880, 1260), (880, 1880), (580, 1880), (590, 1280)]
        ardi_h = [(622, 850), (640, 760), (690, 680), (780, 672), (870, 700), (885, 820), (870, 930), (800, 960), (740, 962), (690, 940), (640, 900)]
        load = [(600, 1120), (610, 1060), (700, 1018), (800, 1060), (820, 1130), (860, 1180), (800, 1240), (620, 1235), (570, 1190)]
        self.rig = Rig(mom=(zone(polys=[mom], grow=12, blur=18), (270, 1880)), mom_h=(zone(polys=[mom_h], grow=8, blur=14), (235, 1030)), ardi=(zone(polys=[ardi, ardi_h], grow=12, blur=18), (735, 1880)),
                       ardi_h=(zone(polys=[ardi_h], grow=8, blur=14), (750, 965)), load=(zone(polys=[load], grow=10, blur=20), (700, 1160)),
                       leaves=(zone(ellipses=[(60, 950, 90, 120)], blur=24), (40, 1060)), coat=(zone(boxes=[(340, 800, 490, 1160)], blur=18), (410, 760)), bag=(zone(boxes=[(490, 860, 580, 1010)], blur=14), (530, 760)),
                       tassel=(zone(polys=[[(828, 690), (850, 690), (885, 760), (860, 780), (835, 740)]], grow=6, blur=8), (832, 694)),
                       tree=(zone(boxes=[(880, 620, 985, 1000)], blur=18), (930, 1100)))
        self.lift = np.clip((1000 - K.FX) / 620, 0, 1).astype(np.float32)
        self.floor = zone(polys=[[(560, 1920), (700, 1600), (1000, 1560), (1080, 1700), (1080, 1920)]], blur=46)
        self.gate = halo(930, 1000, 240, 480)
        self.rays = Rays((1030, 620), angle=154, spread=38, length=1500, seed=28)
        self.dust = Specks(60, (330, 560, 1060, 1500), "dust", seed=26)

    def frame(self, t):
        u = ramp(t, -0.35, self.sec + 0.5)
        z = 1.20 - 0.125 * u
        c = Cam(700 - 150 * u, 1400, z)                            # низ прижат: руки мамы выше строки источника
        open_ = ramp(t, -0.1, 0.9)
        br, br2 = breath(t, 3.0), breath(t, 3.4, 0.4)
        give = ramp(t, self.ev["spend"] - 0.15, self.ev["spend"] + 0.55)
        nod = bump(t, self.ev["spend"] + 0.35, 0.28, 0.5)
        side = (c.cx - 600) * 0.055
        rig = lambda X, Y: self.rig.field(X, Y, mom=dict(rot=0.25 * sway(t, 3, 3.8), dx=-side), mom_h=dict(rot=0.8 * give + 1.3 * nod, dy=3.5 * nod - 1.4 * br2, dx=3 * give),      # noqa: E731
                                          ardi=dict(rot=-0.35 * give + 0.2 * sway(t, 4, 3.3), dx=-side * 1.1), ardi_h=dict(rot=-1.1 * give + 0.6 * sway(t, 5, 2.6), dy=-1.6 * br),
                                          load=dict(dx=-9 * give, dy=-10 * give - 2 * br, rot=0.5 * give), leaves=dict(rot=1.3 * sway(t, 6, 1.6)), coat=dict(rot=0.45 * sway(t, 7, 1.9)),
                                          bag=dict(rot=0.9 * sway(t + 0.3, 7, 1.7)), tassel=dict(rot=5 * sway(t, 5, 1.2) - 4 * give), tree=dict(rot=0.9 * sway(t, 8, 1.4)))
        a = np.asarray(shoot(self.src, c, rig), np.float32)
        lit = np.asarray(shoot(Image.fromarray(u8(self.floor * 255)), c), np.float32) / 255
        f = a * (1 + lit * 0.16 * open_)[..., None]
        gx, gy = c.to(930, 980)
        f = warm(f, halo(gx, gy, 300 * z, 560 * z), 0.085 * open_, (1.0, 0.86, 0.62))
        f = self.rays.draw(f, t, 0.24 * open_)
        x, y = c.to(700, 1030 - 10 * give)
        f = steam(f, t, (x, y, 170), height=230, power=0.50, seed=57)
        return self.dust.draw(f, t, 0.36)


class Table(Scene):
    """n10 → n10b: Арди опускает хлеб на скатерть. Крупно — руки несут хлеб вниз (n10), склейка на движении, общий план — хлеб ложится,
    семья смотрит на него (n10b). Хлеб в кадре всегда один; лица родителей меняются только на склейке."""
    LAND = 0.86                                                # сколько длится опускание, с
    CUT = 0.47                                                 # на какой доле пути склейка
    WAY = np.array([-93.0, 175.0])                             # путь хлеба от n10 до n10b

    def __init__(self, T, name="table"):
        super().__init__(T, name)
        a, b = pic("n10-table"), pic("n10b-table")
        self.a, self.b = cut_layer("n10-ardi").convert("RGBa"), cut_layer("n10b-ardi").convert("RGBa")
        self.pot = cut_layer("n10-pot").convert("RGBa")
        plate = Image.open(EP / "build/cut/n10-plate.png").convert("RGB")
        self.pa = big(plate)
        m = np.asarray(self.b.resize((W, H)), np.float32)[..., 3] / 255
        m = np.maximum(np.asarray(Image.fromarray(u8(m * 255)).filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(3)), np.float32) / 255,
                       zone(polys=[[(690, 1330), (845, 1330), (845, 1395), (760, 1445), (690, 1445)]], blur=4))[..., None]      # пальцы за носиком чайника — тоже убрать
        self.done = big(b)
        self.pb = big(Image.fromarray(u8(np.asarray(b, np.float32) * (1 - m) + np.asarray(plate, np.float32) * m)))
        self.arm_a = self.bones([((686 + 114 * math.cos(i * math.pi / 4), 1206 + 49 * math.sin(i * math.pi / 4)), 1.0) for i in range(8)] +
                                [((780, 1245), 1), ((845, 1215), 1), ((557, 1205), 1), ((578, 1250), 1), ((600, 1160), 1), ((860, 1196), .96), ((862, 1243), .96), ((935, 1168), .62), ((935, 1232), .66), ((1000, 1190), .30),
                                 ((690, 1138), .93), ((745, 1108), .66), ((790, 1170), .72), ((790, 1062), .34), ((862, 1288), .62)],
                                [(850, 1130), (835, 1040), (1020, 1070), (1040, 1130), (900, 1045), (890, 1150)], [(865, 1004), (845, 920), (805, 860), (910, 752), (1010, 870), (1010, 940), (965, 990)],
                                [(1075, 1260), (990, 1300), (1000, 1335), (850, 1345), (1079, 1335)])
        self.arm_b = self.bones([((593 + 126 * math.cos(i * math.pi / 4), 1381 + 58 * math.sin(i * math.pi / 4)), 1.0) for i in range(8)] +
                                [((640, 1308), 1), ((610, 1322), 1), ((740, 1388), 1), ((715, 1402), 1), ((790, 1350), 1), ((668, 1265), .95), ((712, 1296), .95), ((722, 1180), .62), ((795, 1203), .58), ((765, 1085), .30),
                                 ((800, 1330), .94), ((842, 1348), .94), ((845, 1262), .68), ((935, 1242), .44), ((900, 1200), .40)],
                                [(842, 1145), (815, 1045), (995, 1085), (1020, 1150), (880, 1055), (880, 1180)], [(853, 1020), (822, 945), (778, 878), (905, 766), (988, 880), (995, 940), (945, 997)],
                                [(1073, 1255), (980, 1302), (1000, 1335), (900, 1335), (1079, 1335)])
        fam = dict(dad_h=(zone(polys=[[(150, 870), (155, 760), (220, 715), (310, 730), (345, 830), (335, 930), (280, 950), (210, 930)]], grow=6, blur=14), (255, 955)),
                   mom_h=(zone(polys=[[(425, 900), (430, 800), (480, 750), (540, 752), (585, 820), (585, 910), (555, 945), (470, 950)]], grow=6, blur=14), (510, 965)),
                   dad=(zone(ellipses=[(250, 1060, 170, 130)], blur=50), (250, 1250)), mom=(zone(ellipses=[(540, 1040, 130, 120)], blur=46), (540, 1250)),
                   girl=(zone(polys=[[(100, 1200), (100, 990), (190, 1000), (215, 1160), (190, 1215)]], grow=8, blur=18), (120, 1230)),
                   shadow=(zone(ellipses=[(620, 1377, 118, 26)], grow=4, blur=12) * np.clip((705 - K.FX) / 30, 0, 1).astype(np.float32), (620, 1377)),
                   ardi_h=(zone(polys=[[(760, 900), (775, 815), (830, 770), (910, 758), (990, 810), (1000, 940), (950, 1000), (865, 1024), (815, 980)]], grow=8, blur=14), (880, 1040)),
                   ardi=(zone(ellipses=[(920, 1110, 130, 130)], blur=46), (980, 1300)), curtain=(zone(boxes=[(770, 560, 930, 880)], blur=30), (850, 560)))
        self.fam = Rig(**fam)
        self.rays = Rays((1120, 640), angle=146, spread=26, length=1500, seed=38)
        self.dust = Specks(44, (120, 520, 1080, 1250), "dust", seed=36)

    @staticmethod
    def bones(load, torso, head, still):
        """Опорные точки: (точка, насколько она едет с хлебом); корпус и голова чуть наклоняются следом."""
        return ([p for p, _ in load] + torso + head + still, np.array([k for _, k in load] + [0.0] * (len(torso) + len(head) + len(still)), float),
                np.array([0.0] * len(load) + [0.55] * len(torso) + [1.0] * len(head) + [0.0] * len(still), float))

    def pose(self, set_, k, sign, lift=(0.0, 0.0), lean=0.0):
        """Поле сдвигов фигуры: k — доля пути хлеба, пройденная от своей картинки (sign=+1 вперёд, −1 назад)."""
        pts, w, tors = set_
        p = np.array(pts, float)
        d = w[:, None] * (self.WAY * k * sign + np.array(lift)) + tors[:, None] * (np.array([-22.0, 17.0]) * k * sign + np.array([lean, 0.35 * lean]))
        new = p + d
        return lambda X, Y: (lambda v: (v[..., 0], v[..., 1]))(K._tps([tuple(q) for q in new], d, X, Y))

    def frame(self, t):
        t0 = self.ev["down"]
        q = min(max((t - t0) / self.LAND, 0), 1)
        k = q * q * q * (q * (q * 6 - 15) + 10)                   # плавно разогнался — плавно положил
        after = t - t0 - self.LAND
        br, br2 = breath(t, 3.1), breath(t, 3.6, 0.5)
        wide = k >= self.CUT
        talk_look = ramp(t, t0 + 0.2, t0 + 1.0)
        fl = dict(dad=dict(dy=-2.0 * br2), mom=dict(dy=-1.8 * br), girl=dict(rot=0.9 * sway(t, 4, 2.3) + 1.0 * talk_look, dy=1.5 * talk_look), curtain=dict(rot=0.35 * sway(t, 9, 2.6)))
        if not wide:
            pre = 1 - ramp(t, -0.4, t0 + 0.15)                     # до начала хлеб ещё чуть подаётся вперёд
            c = Cam(742 - 8 * k / self.CUT, 1072 + 30 * k / self.CUT, 1.52 + 0.03 * ramp(t, -0.3, t0 + 0.5))
            fld = self.pose(self.arm_a, k, 1, lift=(10 * pre, -7 * pre - 2.5 * br * (1 - q)), lean=3.0 * pre + 0.8 * sway(t, 2, 3.0))
            plate, man = self.pa, self.a
            fam = lambda X, Y: self.fam.field(X, Y, mom_h=dict(rot=0.5 * sway(t, 3, 2.8) - 3.0 * k, dx=6 * k, dy=3 * k), shadow=dict(dx=-46 * k, dy=3 * k, grow=-0.10 * k), **fl)      # noqa: E731
        else:
            c = Cam(540 + 4 * ramp(t, t0, self.sec), 1100, 1.125 - 0.022 * ramp(t, t0 + 0.3, self.sec + 0.4))
            fld = self.pose(self.arm_b, 1 - k, -1)
            plate, man = (self.pb, self.b) if q < 1 else (self.done, None)      # хлеб лёг — дальше сама картинка n10b
            nod, live = bump(t, self.ev["done"] - 0.45, 0.3, 0.6), ramp(after, 0.0, 0.4)
            fam = lambda X, Y: self.fam.field(X, Y, mom_h=dict(rot=0.5 * sway(t, 3, 2.8) + 2.0 * (1 - k), dx=-4 * (1 - k), dy=2.0 * nod), dad_h=dict(rot=0.5 * sway(t, 6, 3.3) + 1.6 * nod, dy=3.0 * nod - 4 * (1 - k)),      # noqa: E731
                                              ardi_h=dict(rot=live * (0.8 * sway(t, 2, 3.0)), dy=live * (1.6 * nod - 1.2 * br)), ardi=dict(dy=-1.6 * br * live),
                                              shadow=dict(dx=-40 * k * (q < 1), dy=3 * k * (q < 1), grow=-0.10 * k * (q < 1)), **fl)
        v = 30 * q * q * (1 - q) ** 2 / (self.LAND * FPS)          # доля пути за кадр — для смаза
        f = np.asarray(shoot(plate, c, fam), np.float32)
        n = 5 if v > 0.02 else 1 if man else 0
        acc = 0
        for j in range(n):
            e = (j / (n - 1) - 0.5) * 0.55 * v if n > 1 else 0.0
            g = fld if n == 1 else (self.pose(self.arm_a, k + e, 1, lift=(0, 0)) if not wide else self.pose(self.arm_b, 1 - k - e, -1))
            acc = acc + np.asarray(shoot(man, c, g), np.float32)
        if n:
            f = over(f, acc / n)
            f = over(f, shoot(self.pot, c, fam))
        f = self.rays.draw(f, t, 0.13)
        bx, by = (686, 1180) if not wide else (593, 1350)
        d = self.WAY * (k if not wide else k - 1)
        x, y = c.to(bx + d[0], by + d[1])
        f = steam(f, t, (x, y, 210 * c.z), height=250 * c.z, power=0.55, seed=63)
        return self.dust.draw(f, t, 0.24)


class Tea(Scene):
    """n11: чай льётся в пиалу — струя, круги, уровень растёт; на слове «Нанды» взгляд камеры переходит на хлеб рядом."""

    def __init__(self, T, name="tea"):
        super().__init__(T, name)
        im = pic("n11-tea")
        self.src = big(im)
        self.rig = Rig(pot=(zone(polys=[[(400, 1080), (450, 1000), (470, 880), (560, 740), (680, 730), (760, 640), (900, 610), (1000, 540), (1120, 480), (1120, 920), (960, 830), (860, 930), (840, 1050), (740, 1160), (600, 1150), (500, 1090), (440, 1120), (405, 1108)]],
                                 grow=10, blur=12), (840, 800)), leaves=(zone(ellipses=[(80, 540, 110, 110)], blur=26), (70, 660)), curtain=(zone(boxes=[(760, 200, 930, 640)], blur=30), (850, 180)))
        # поверхность чая: верхняя дуга (дальний край), нижняя — край пиалы; крупный кусок 2× для подъёма уровня
        self.x = np.arange(330, 592, 0.5, dtype=np.float32)
        xs = self.x
        self.top = np.interp(xs, [330, 336, 360, 400, 460, 520, 560, 582, 592], [1325, 1323, 1313, 1303, 1297.5, 1302, 1312, 1322, 1326]).astype(np.float32)
        self.bot = np.interp(xs, [330, 340, 360, 400, 460, 520, 560, 580, 592], [1325, 1325, 1331, 1337.5, 1340, 1337, 1331, 1324, 1326]).astype(np.float32)
        self.cup = np.asarray(self.src.crop((660, 2500, 1184, 2700)), np.float32)      # x 330…592, y 1250…1350
        self.dust = Specks(40, (100, 380, 1080, 1250), "dust", seed=46)
        self.rays = Rays((1130, 300), angle=136, spread=24, length=1700, seed=48)

    def brew(self, t):
        """Пиала с чаем в момент t: уровень поднимается, от струи расходятся круги."""
        rise = 9.0 * ramp(t, 0.1, self.sec + 0.6)
        h, w = self.cup.shape[:2]
        yy = np.arange(h, dtype=np.float32)[:, None] / 2 + 1250
        top, bot = self.top[None], self.bot[None]
        new = top - rise * np.clip((bot - top) / 20, 0, 1)
        wall = 1268.0
        src = np.where(yy < wall, yy, np.where(yy < new, wall + (yy - wall) * (top - wall) / np.maximum(new - wall, 1), np.where(yy < bot, top + (yy - new) * (bot - top) / np.maximum(bot - new, 0.5), yy)))
        mx = np.broadcast_to(np.arange(w, dtype=np.float32)[None], (h, w))
        a = K._pick(self.cup, mx, np.broadcast_to((src - 1250) * 2, (h, w)))
        inside = np.clip((yy - new) / 1.5, 0, 1) * np.clip((bot - yy) / 1.5, 0, 1)
        X = self.x[None] - 405
        r = np.hypot(X, (yy - 1319 + rise * 0.6) * 3.4)
        wave = np.sin(r * 0.34 - t * 17) * np.exp(-r / 62) + 0.5 * np.sin(r * 0.19 - t * 11 + 1) * np.exp(-r / 110)
        shake = np.exp(-(r / 15) ** 2) * (0.75 + 0.25 * math.sin(t * 40))
        a = a + (inside * wave * 30)[..., None] * np.array([1.0, 0.78, 0.35], np.float32) + (inside * shake * 62)[..., None] * np.array([1.0, 0.88, 0.62], np.float32)
        return Image.fromarray(u8(a)), rise

    def stream(self, f, t, c, tilt):
        """Струя из носика в пиалу: сужается книзу, дрожит, просвечивает, по левому краю — блик."""
        s = np.linspace(0, 1, 60)
        px, py = 840, 800
        r = math.radians(tilt)
        x0, y0 = px + math.cos(r) * (424 - px) - math.sin(r) * (1095 - py), py + math.sin(r) * (424 - px) + math.cos(r) * (1095 - py)
        y1 = 1318 - 5 * ramp(t, 0.1, self.sec)
        x = x0 - 19 * np.sqrt(np.clip(s * 1.05, 0, 1)) + 1.1 * np.sin(s * 9 - t * 31) * s
        y = y0 + (y1 - y0) * s ** 1.15
        w = (8.2 - 3.6 * np.sqrt(s) + 0.9 * np.sin(s * 15 - t * 44) * np.clip(s * 2, 0, 1)) * (0.94 + 0.06 * math.sin(t * 9))
        X, Y = c.to(x, y)
        q = 3
        bx0, by0 = int(X.min() - 40), int(Y.min() - 20)
        bw, bh = int(X.max() - X.min() + 80), int(Y.max() - Y.min() + 40)
        layer = np.zeros((bh * q, bw * q), np.float32)
        cols = []
        for a_, b_ in ((-1.0, 1.0), (-0.66, -0.24), (0.42, 0.86)):
            m = Image.new("L", (bw * q, bh * q), 0)
            L = [((X[i] + w[i] * a_ * c.z - bx0) * q, (Y[i] - by0) * q) for i in range(60)] + [((X[i] + w[i] * b_ * c.z - bx0) * q, (Y[i] - by0) * q) for i in range(59, -1, -1)]
            ImageDraw.Draw(m).polygon(L, fill=255)
            cols.append(np.asarray(m.filter(ImageFilter.GaussianBlur(2.2)).resize((bw, bh), Image.BOX), np.float32) / 255)
        body, hi, lo = cols
        del layer
        part = f[by0:by0 + bh, bx0:bx0 + bw]
        under = part * np.array([0.98, 0.66, 0.24], np.float32)
        tea = under * 0.30 + np.array([206, 122, 26], np.float32) * 0.70
        part = part + (tea - part) * (body * 0.94)[..., None]
        part = part + (np.array([255, 232, 176], np.float32) - part) * (hi * 0.62)[..., None]
        part = part + (np.array([132, 62, 8], np.float32) - part) * (lo * 0.42)[..., None]
        f[by0:by0 + bh, bx0:bx0 + bw] = part
        return f

    def frame(self, t):
        im = self.src.copy()
        cup, rise = self.brew(t)
        im.paste(cup, (660, 2500))
        go = ramp(t, self.ev["bread"] - 0.30, self.ev["bread"] + 0.45)
        u = ramp(t, -0.4, self.sec + 0.3)
        z = 1.20 + 0.05 * u + 0.07 * go
        c = Cam(560 - 60 * u - 90 * go, 1085 - 15 * go, z, 0.5 - 1.0 * u)
        tilt = -0.35 * ramp(t, 0.0, self.sec) + 0.12 * sway(t, 4, 1.7)
        rig = lambda X, Y: self.rig.field(X, Y, pot=dict(rot=tilt), leaves=dict(rot=1.2 * sway(t, 6, 1.7)), curtain=dict(rot=0.4 * sway(t, 9, 2.4)))      # noqa: E731
        f = np.asarray(shoot(im, c, rig), np.float32)
        f = self.stream(f.copy(), t, c, tilt)
        f = self.rays.draw(f, t, 0.13)
        x, y = c.to(470, 1290)
        f = steam(f, t, (x, y, 200 * z), height=330 * z, lean=0.10, power=0.95, seed=73)
        x, y = c.to(250, 1030)
        f = steam(f, t, (x, y, 330 * z), height=260 * z, power=0.42, seed=74)
        return self.dust.draw(f, t, 0.24)


class Mother(Scene):
    """n12: мама смотрит, медленно моргает, улыбка теплеет. Из n12b — только глаза и рот по маске, платок и шапочка всегда из n12."""

    def __init__(self, T, name="mother"):
        super().__init__(T, name)
        a, b = pic("n12-mother"), pic("n12b-mother")
        self.src = big(a)
        self.lids = K.Lids(a, b, ellipses=[(458, 856, 92, 60), (660, 790, 53, 52)], blur=6)
        self.smile = Mouth(a, b, [((516, 995), (498, 985)), ((688, 932), (690, 919)), ((600, 997), (600, 993)), ((655, 972), (655, 969)), ((600, 1016), (600, 1014)), ((545, 1001), (545, 995))],
                           polys=[[(478, 962), (550, 968), (640, 938), (682, 896), (708, 906), (704, 962), (664, 1012), (600, 1036), (530, 1022), (476, 1006)]], blur=9, steps=28)
        head = [(160, 800), (190, 640), (270, 530), (400, 468), (500, 476), (620, 540), (700, 640), (735, 800), (735, 920), (700, 1040), (640, 1100), (560, 1110), (420, 1080), (300, 1060), (200, 980)]
        body = [(-40, 1940), (20, 1400), (110, 1260), (200, 1130), (700, 1100), (870, 1220), (1000, 1450), (1040, 1940)]
        self.rig = Rig(mom=(zone(polys=[head, body], grow=16, blur=20), (540, 1600)), head=(zone(polys=[head], grow=10, blur=30), (480, 1180)), chest=(zone(ellipses=[(540, 1380, 330, 160)], blur=70), (540, 1650)),
                       leaves=(zone(ellipses=[(60, 780, 90, 110)], blur=26), (50, 900)), curtain=(zone(boxes=[(740, 460, 900, 1080)], blur=26), (820, 440)))
        self.rays = Rays((1140, 460), angle=142, spread=24, length=1500, seed=58)
        self.dust = Specks(44, (200, 440, 1080, 1400), "dust", seed=56)
        self.cheek = halo(560, 900, 190, 170)

    def frame(self, t):
        ev = self.ev
        im = self.src.copy()
        self.lids.on(im, self.slow_blink(t, ev["see"] + 0.16))
        self.smile.on(im, ramp(t, 0.15, max(ev["done"], 1.0)))
        s = ramp(t, -0.5, self.sec + 0.5) - 0.5
        z = 1.055 - 0.02 * s
        c = Cam(540 - 22 * s, 466 + (960 - 452) / z, z, -0.5 * s)
        br = breath(t, 3.4)
        tilt = ramp(t, 0.1, self.sec + 0.2)
        rig = lambda X, Y: self.rig.field(X, Y, mom=dict(dx=16 * s), head=dict(rot=1.0 * tilt + 0.35 * sway(t, 3, 2.9) - 0.3, dy=3 * tilt - 1.4 * br), chest=dict(dy=-3.5 * br),      # noqa: E731
                                          leaves=dict(rot=1.3 * sway(t, 6, 1.7)), curtain=dict(rot=0.35 * sway(t, 9, 2.2)))
        f = np.asarray(shoot(im, c, rig), np.float32)
        x, y = c.to(580, 900)
        f = warm(f, halo(x, y, 420, 420), 0.045 * ramp(t, 0.2, self.sec), (1.0, 0.72, 0.42))
        f = self.rays.draw(f, t, 0.11 + 0.10 * ramp(t, 0.0, self.sec))
        return self.dust.draw(f, t, 0.26)

    @staticmethod
    def slow_blink(t, a):
        """Тёплое медленное моргание: веки опускаются за 2 кадра, 4 кадра закрыты, 2 кадра открываются."""
        f = round((t - a) * FPS)
        return (0.4, 0.55, 1, 1, 1, 1, 0.55, 0.4)[f] if 0 <= f < 8 else 0.0


class Final(Scene):
    """n13: Арди говорит, рука на груди, спокойный взгляд в камеру; в тишине кивает и улыбается. Между подбородком и кистью — место для источника."""

    def __init__(self, T, name="final"):
        super().__init__(T, name)
        a, b = pic("n13-ardi"), pic("n13b-ardi")
        self.src = big(a)
        self.lids = K.Lids(a, b, ellipses=[(469, 884, 54, 34), (634, 869, 52, 35)], blur=6)
        self.say = Mouth(a, b, [((500, 998), (517, 1008)), ((636, 978), (616, 997)), ((562, 1004), (565, 1003)), ((562, 1006), (565, 1020)), ((565, 1018), (563, 1036)), ((565, 1085), (567, 1091))],
                         polys=[[(484, 984), (540, 984), (630, 962), (652, 976), (640, 1020), (614, 1066), (588, 1093), (544, 1093), (512, 1064), (488, 1020)]], blur=8)
        head = [(275, 860), (285, 760), (340, 620), (440, 510), (550, 488), (650, 505), (760, 620), (800, 780), (805, 900), (770, 1010), (680, 1050), (620, 1085), (560, 1092), (500, 1078), (440, 1040), (330, 1000)]
        body = [(60, 1700), (100, 1480), (250, 1220), (440, 1130), (680, 1130), (840, 1230), (960, 1700), (980, 1940), (230, 1940), (260, 1720)]
        hand = [(330, 1560), (400, 1440), (440, 1380), (520, 1290), (560, 1300), (560, 1350), (700, 1330), (745, 1390), (720, 1470), (560, 1540), (440, 1600)]
        self.rig = Rig(ardi=(zone(polys=[head, body], grow=18, blur=20), (560, 1700)), head=(zone(polys=[head], grow=10, blur=16), (565, 1120)), chest=(zone(ellipses=[(560, 1300, 290, 170)], blur=64), (560, 1600)),
                       hand=(zone(polys=[hand], grow=6, blur=22), (380, 1560)), tassel=(zone(polys=[[(700, 540), (725, 540), (790, 650), (765, 690), (720, 620)]], grow=8, blur=10), (708, 548)),
                       curtain=(zone(boxes=[(790, 480, 920, 960)], blur=26), (850, 460)), leaves=(zone(ellipses=[(90, 760, 90, 90)], blur=26), (90, 870)))
        self.rays = Rays((1140, 470), angle=140, spread=26, length=1600, seed=68)
        self.dust = Specks(50, (120, 440, 1080, 1400), "dust", seed=66)

    def frame(self, t):
        ev = self.ev
        im = self.src.copy()
        self.lids.on(im, blink_at(t, [0.10, ev["done"] + 0.16, ev["done"] + 1.55]))
        self.say.on(im, self.mouth("main", t))
        s = ramp(t, -0.6, self.sec + 0.8)
        z = 1.085 + 0.072 * s
        c = Cam(552 + 6 * s, 484 + (960 - 444) / z, z, 0.35 - 0.7 * s)
        talk, br = self.talk("main", t), breath(t, 3.5)
        press = bump(t, ev["allah"] - 0.05, 0.30, 0.9)
        nod = bump(t, ev["done"] + 0.35, 0.40, 0.75)
        rig = lambda X, Y: self.rig.field(X, Y, ardi=dict(dx=8 * (0.5 - s)), chest=dict(dy=-3.6 * br), hand=dict(dy=-2.8 * br + 2.5 * press, rot=-0.8 * press, grow=0.008 * press),      # noqa: E731
                                          head=dict(rot=0.7 * sway(t, 2, 3.5) + 0.8 * talk, dy=6.5 * nod - 1.5 * br + 2.5 * talk + 2, grow=0.003 * nod), tassel=dict(rot=5 * sway(t - 0.2, 2, 1.3) - 6 * nod),
                                          curtain=dict(rot=0.35 * sway(t, 9, 2.4)), leaves=dict(rot=1.2 * sway(t, 6, 1.8)))
        f = np.asarray(shoot(im, c, rig), np.float32)
        x, y = c.to(565, 900)
        f = warm(f, halo(x, y, 460, 520), 0.04 * ramp(t, ev["done"], self.sec), (1.0, 0.76, 0.46))
        f = self.rays.draw(f, t, 0.12 + 0.07 * ramp(t, ev["knows"], self.sec))
        return self.dust.draw(f, t, 0.24)


SCENES = {"hook": Hook, "oven": Oven, "crust": Crust, "answer": Answer, "friend": Friend, "town": Town, "walk": Walk, "hands": Hands, "door": Door, "table": Table, "tea": Tea, "mother": Mother, "final": Final}


def main():
    out = Path(sys.argv[1])
    args = [x for x in sys.argv[2:] if not x.startswith("--")]
    T = json.loads((out / "ep/build/times.json").read_text(encoding="utf-8"))
    if "--at" in sys.argv:
        name, at = args
        check_pictures([name])
        sc = SCENES[name](T, name)
        (out / "look").mkdir(exist_ok=True)
        for t in at.split(","):
            t = int(t[:-1]) / FPS if t[-1] == "f" else float(t)
            Image.fromarray(u8(sc.frame(t))).save(out / f"look/{name}-{round(t * FPS):03d}.png")
        return
    names = args or list(T["scenes"])
    check_pictures(names)
    for name in names:
        sc = SCENES[name](T, name)
        n = core.write_clip(out / f"ep/overlays/{name}.mp4", (u8(sc.frame(i / FPS)) for i in range(sc.n)), crf=12)
        print(f"{name}: {n} кадров", flush=True)


if __name__ == "__main__":
    main()
