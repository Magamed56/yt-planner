"""Пересадка: тревога, два ложных ответа и бег (k07).

    python3 -I build/transfer_run.py alarm|burst <выход.mp4> [--times …] [--stills "сек,сек"]

alarm  0 → transfer-0.1           лабиринт лент под красной мигалкой, знак «!»; «Не лента», «Не самолёт» — с красным крестом
burst  transfer-0.1 → you-0.1     герои вылетают на бегу: фон летит, картинка подпрыгивает в такт шагам
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import road_kit as K  # noqa: E402

FRIEND = [(474, 205), (478, 190), (490, 190), (487, 170), (495, 157), (508, 158), (515, 145), (530, 138), (543, 116), (560, 112), (575, 122), (585, 106), (600, 102), (625, 113), (650, 128), (675, 133), (682, 148), (700, 153), (714, 170), (708, 190), (716, 205), (707, 215), (705, 240), (697, 255), (692, 275), (688, 295), (700, 298), (702, 308), (717, 315), (737, 345), (764, 372), (782, 395), (788, 425), (782, 455), (762, 474), (735, 474), (707, 462), (699, 470), (690, 467), (688, 478), (675, 490), (674, 505), (665, 512), (655, 545), (645, 590), (625, 627), (608, 642), (605, 665), (602, 690), (604, 715), (597, 735), (594, 755), (608, 770), (615, 785), (610, 800), (582, 810), (577, 822), (545, 829), (530, 820), (528, 790), (523, 765), (528, 745), (516, 738), (516, 700), (522, 655), (524, 620), (520, 612), (515, 632), (505, 644), (488, 650), (473, 642), (468, 625), (473, 600), (483, 575), (488, 550), (498, 536), (515, 536), (530, 546), (525, 530), (513, 510), (508, 495), (510, 475), (506, 460), (506, 448), (490, 444), (478, 430), (478, 410), (483, 395), (480, 385), (493, 365), (495, 350), (475, 357), (465, 367), (455, 380), (454, 395), (442, 402), (450, 420), (466, 432), (464, 442), (450, 438), (440, 427), (438, 437), (442, 460), (436, 470), (427, 457), (421, 442), (420, 467), (411, 470), (406, 452), (401, 454), (396, 441), (401, 427), (395, 434), (391, 428), (400, 405), (410, 395), (403, 385), (406, 365), (403, 340), (413, 315), (428, 290), (445, 278), (470, 271), (500, 276), (518, 283), (513, 272), (503, 268), (498, 250), (486, 245), (483, 232), (474, 228)]
BOY = [(956, 122), (962, 110), (973, 120), (983, 108), (980, 85), (988, 60), (1005, 48), (1025, 40), (1035, 48), (1045, 43), (1055, 23), (1075, 13), (1100, 10), (1125, 10), (1150, 13), (1172, 25), (1180, 45), (1174, 55), (1195, 50), (1217, 65), (1227, 85), (1242, 95), (1252, 110), (1250, 130), (1257, 165), (1245, 174), (1234, 167), (1232, 195), (1224, 205), (1230, 212), (1218, 224), (1217, 235), (1232, 255), (1238, 275), (1257, 300), (1277, 335), (1302, 370), (1327, 400), (1334, 430), (1327, 470), (1307, 500), (1280, 505), (1250, 497), (1218, 477), (1210, 457), (1190, 450), (1184, 472), (1174, 474), (1174, 490), (1157, 507), (1152, 527), (1142, 532), (1132, 570), (1117, 600), (1122, 640), (1137, 690), (1142, 715), (1154, 745), (1152, 795), (1185, 800), (1207, 815), (1217, 845), (1207, 877), (1177, 907), (1152, 937), (1130, 954), (1095, 958), (1076, 952), (1070, 920), (1068, 872), (1056, 852), (1038, 825), (1036, 790), (1020, 760), (1016, 720), (1013, 677), (995, 674), (970, 657), (950, 642), (942, 667), (920, 682), (900, 680), (883, 662), (880, 635), (893, 605), (908, 590), (913, 555), (923, 533), (945, 526), (965, 538), (956, 510), (953, 490), (953, 470), (953, 447), (938, 442), (923, 430), (918, 400), (923, 370), (928, 345), (943, 332), (920, 337), (915, 357), (905, 372), (890, 382), (887, 390), (892, 405), (895, 425), (890, 445), (875, 454), (865, 463), (845, 452), (826, 440), (822, 420), (830, 400), (841, 385), (834, 370), (838, 350), (834, 320), (848, 290), (878, 260), (908, 238), (933, 213), (965, 201), (993, 195), (973, 185), (968, 170), (958, 155), (968, 140)]
VP = (392, 402)                                               # точка, откуда летит фон
STEP = 3.1                                                    # шагов в секунду


class Runners:
    def __init__(self):
        im = K.load("k07-run.png")
        self.men, hole = [], np.zeros((K.H, K.W), bool)
        for p in (FRIEND, BOY):
            m = K.matte(im, K.poly(p), r=6, band=7, eps=50)
            self.men.append(K.bbox(K.cut(im, m)))
            hole |= K.grow(m > .02, 9)
        g = K.arr(im)
        clean = np.where(hole[..., None], K.diffuse(np.where(hole[..., None], 0, g), hole), g)
        small = K.arr(Image.fromarray(np.clip(clean, 0, 255).astype(np.uint8)).resize((960, 540), Image.Resampling.BOX))
        yy, xx = np.mgrid[0:540, 0:960].astype(np.float32)
        self.dx, self.dy = xx - VP[0] / 2, yy - VP[1] / 2
        acc = 0                                               # смаз вдоль лучей из точки схода
        for k in np.linspace(-.10, .10, 13):
            acc = acc + K.bilinear(small, VP[0] / 2 + self.dx * (1 + k), VP[1] / 2 + self.dy * (1 + k))
        self.blur, self.small = acc / 13, small
        # лучи-чёрточки скорости: светлые, по углу
        rng = np.random.default_rng(3)
        ang = np.arctan2(self.dy, self.dx)
        n = rng.normal(0, 1, 720).astype(np.float32)
        n = np.clip((np.convolve(np.r_[n, n[:6]], np.ones(3) / 3, "same")[:720] - .75) * 2, 0, 1)
        self.ray = n[((ang + math.pi) / (2 * math.pi) * 719).astype(int)]
        self.rad = np.hypot(self.dx, self.dy)

    def bg(self, t, speed=1.0):
        """Бесконечный наезд: два слоя растут из точки схода и сменяют друг друга."""
        acc, L = 0, .42
        for k in (0, .5):
            p = (t * 1.25 * speed + k) % 1
            z = math.exp(L * (p - .5))
            w = math.sin(math.pi * p) ** 2
            acc = acc + w * K.bilinear(self.blur, VP[0] / 2 + self.dx / z, VP[1] / 2 + self.dy / z)
        q = (np.log(np.maximum(self.rad, 4)) * 2.2 - t * 5.5 * speed + self.ray * 7) % 1
        acc += (self.ray * np.exp(-((q - .5) / .16) ** 2) * np.clip((self.rad - 90) / 260, 0, 1))[..., None] * 62
        return Image.fromarray(np.clip(acc, 0, 255).astype(np.uint8)).resize((K.W, K.H), Image.Resampling.BICUBIC)

    def frame(self, t, dx=0.0, dy=0.0, z=1.0, speed=1.0):
        im = self.bg(t, speed)
        for i, (sp, at) in enumerate(self.men):
            ph = t * STEP * math.pi + (0, 1.1)[i]
            hop = abs(math.sin(ph))
            tilt = 1.7 * math.sin(ph)
            foot = ((565, 820), (1120, 945))[i]
            to = ((foot[0] + 5 * math.sin(ph)) * z + dx, foot[1] * z + dy - (30, 34)[i] * z * hop)
            # тень на полу: меньше, когда герой в воздухе
            r = (150 - 50 * hop) * z
            sh = Image.new("RGBA", (int(r * 2.6), int(r * .6)), (0, 0, 0, 0))
            ImageDraw.Draw(sh).ellipse([r * .3, r * .12, r * 2.3, r * .48], fill=(40, 34, 52, int(120 - 50 * hop)))
            K.paste(im, sh.filter(ImageFilter.GaussianBlur(9)), at=(int(foot[0] * z + dx - r * 1.3), int(foot[1] * z + dy - r * .22)))
            squash = 1 - .018 * (1 - hop)
            K.paste(im, sp, K.pose((foot[0] - at[0], foot[1] - at[1]), to, tilt, z * (2 - squash) ** .5, z * squash))
        return im


def triangle(size=520):
    """Знак «внимание»: жёлтый треугольник с восклицательным знаком, без слов."""
    s = 2; n = size * s
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    def tri(k, c):
        pts = [(n / 2 + k * n * math.cos(a), n * .56 + k * n * math.sin(a)) for a in (-math.pi / 2, math.pi / 6, 5 * math.pi / 6)]
        d.polygon(pts, fill=c); d.line(pts + pts[:2], fill=c, width=int(n * .09), joint="curve")
        for p in pts:
            d.ellipse([p[0] - n * .045, p[1] - n * .045, p[0] + n * .045, p[1] + n * .045], fill=c)
    tri(.44, (26, 20, 22, 255)); tri(.385, (255, 204, 40, 255))
    d.rounded_rectangle([n * .462, n * .36, n * .538, n * .61], int(n * .036), fill=(26, 20, 22, 255))
    d.ellipse([n * .458, n * .655, n * .542, n * .739], fill=(26, 20, 22, 255))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def cross(size=560, q=1.0):
    """Красный крест двумя мазками; q 0…1 — сколько уже нарисовано."""
    s = 2; n = size * s
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    a, b = n * .14, n * .86
    for (x0, y0, x1, y1), u in (((a, a, b, b), K.clamp(q * 2)), ((b, a, a, b), K.clamp(q * 2 - 1))):
        if u <= 0:
            continue
        xe, ye = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
        for w, c in ((n * .17, (255, 255, 255, 255)), (n * .12, (232, 42, 46, 255))):
            d.line([(x0, y0), (xe, ye)], fill=c, width=int(w))
            for p in ((x0, y0), (xe, ye)):
                d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=c)
    return im.resize((size, size), Image.Resampling.LANCZOS)


def stamp(im, c, t, t0, size=560):
    q = K.ramp(t, t0, t0 + .22)
    if q > 0:
        z = 1 + .5 * (1 - K.smooth(q)) + .05 * K.bump(t, t0 + .24, .02, .15)
        sp = cross(size, q)
        K.paste(im, sp, K.pose((size / 2, size / 2), c, -4, z), alpha=.96)
    return im


def alarm(T):
    maze = K.Clip(K.ROOT / "render" / "fragment.mp4")
    from plane_cart import Apron
    A = Apron(); sign = triangle()
    t_most, t_belt, t_jet = T("most-0.1"), T("belt-0.1"), T("jet-0.1")
    yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)

    def draw(t):
        if t < t_belt:
            im = maze(31.2 + .55 * t)
            g = K.arr(im)
            g = g.mean(-1, keepdims=True) * .55 + g * .45
            a = t * 2 * math.pi * 1.15                          # луч мигалки обходит зал
            u = (xx - 960) * math.cos(a) + (yy - 330) * 1.4 * math.sin(a)
            r = np.hypot(xx - 960, (yy - 330) * 1.4)
            beam = np.clip((u / (r + 1) - .55) / .45, 0, 1) ** 1.5 * np.clip(r / 200, 0, 1)
            pulse = .5 + .5 * math.sin(a * 1.0)
            k = K.ramp(t, .0, .5)
            g = g * (1 - k + k * np.array([1.25, .62, .66], np.float32)) + k * beam[..., None] * np.array([150, 18, 16], np.float32) + k * np.array([34 + 26 * pulse, 2, 4], np.float32)
            im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))
            q = K.ramp(t, t_most, t_most + .28)
            if q > 0:
                z = K.back(q, 2.4) * (1 + .035 * math.sin((t - t_most) * 2 * math.pi * 2.3))
                K.paste(im, sign, K.pose((260, 290), (960, 440), 4 * math.sin((t - t_most) * 11) * math.exp(-(t - t_most) * 2.2), z), alpha=K.clamp(q * 3))
            return im
        if t < t_jet:
            return stamp(maze(7.4 + (t - t_belt)), (960, 430), t, T("belt+0.22"))
        im = A.frame(t, v=560, drift=34, wave=10, t0=t_jet)
        im = K.crop(im, 1180, 330, 1.5)
        return stamp(im, (900, 330), t, T("jet+0.25"))
    return draw


def burst(T):
    R = Runners(); t0 = T("transfer-0.1")
    def draw(t):
        s = t - t0
        im = R.frame(t, speed=1.15)
        z = 1.05 + .5 * math.exp(-s * 9)
        im = K.crop(im, 870 + 10 * math.sin(t * 23) * math.exp(-s * 3), 500, z)
        w = .85 * math.exp(-s * 16)
        return Image.blend(im, Image.new("RGB", im.size, (255, 246, 236)), w) if w > .02 else im
    return draw


if __name__ == "__main__":
    K.cli({"alarm": (0, "transfer-0.1", alarm), "burst": ("transfer-0.1", "you-0.1", burst)}, "transfer")
