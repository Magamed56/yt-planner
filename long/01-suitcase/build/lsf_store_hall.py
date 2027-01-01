"""k13 / k13b: магазин потерянного багажа. Качаются гитара и лампы, по стеклу витрины бежит блик, часы в руках поблёскивают и «стоят» $64 000, ноги друга болтаются в куче одежды."""
from lsf_kit import *

WATCH = (1426.5, 367.5, 20.5, 23.0, 9.0)                      # циферблат: центр, полуоси, наклон
CASE = [(1412, 538), (1470, 522), (1920, 560), (1920, 770), (1412, 690)]


def room(a):
    """Общая жизнь зала (для k13 и k13b фон один): лампы, лианы, блик по стеклу, пыль в свете окон."""
    lampL = Limb(poly([(812, 0), (878, 0), (890, 30), (896, 88), (800, 88), (806, 30)], 2), (845, -40), (845, 60), (0.0, 0.5), 30)
    lampR = Limb(poly([(930, 0), (990, 0), (1000, 40), (1008, 100), (914, 100), (922, 40)], 2), (960, -40), (960, 70), (0.0, 0.5), 26)
    brass = Limb(poly([(1690, 236), (1740, 226), (1800, 240), (1828, 330), (1800, 372), (1680, 372), (1660, 330)], 3), (1744, 180), (1744, 330), (0.0, 0.6), 24)
    leaves = Warp((1010, 0, 1240, 190), poly([(1020, 0), (1200, 0), (1190, 120), (1150, 170), (1060, 150), (1030, 70)], 12))
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
    glass = poly(CASE, 2)
    winds = np.clip((a.mean(2) - 205) / 40, 0, 1) * (Y < 470) * (X > 850) * (X < 1560)
    warm = np.exp(-(((X - 1744) / 250) ** 2 + ((Y - 330) / 190) ** 2))

    def draw(f, t):
        lampL.draw(f, 2.0 * wob(t, 0.33, 1))
        lampR.draw(f, 1.8 * wob(t, 0.29, 4))
        brass.draw(f, 1.5 * wob(t, 0.3, 7))
        leaves.apply(f, lambda X_, Y_, w: (3.2 * w * np.clip(Y_ / 120, 0, 1) * math.sin(2 * math.pi * 0.4 * t), 0 * X_))
        p = (t * 0.34 + 0.15) % 1.5                                                              # блик едет по стеклу витрины
        band = np.exp(-(((X - 0.55 * (Y - 620)) - mix(1380, 2060, p)) / 26) ** 2) + 0.55 * np.exp(-(((X - 0.55 * (Y - 620)) - mix(1380, 2060, p) + 74) / 11) ** 2)
        light(f, (255, 250, 235), np.clip(glass * band * 0.42, 0, 1))
        light(f, (255, 255, 255), winds * (0.05 + 0.05 * math.sin(0.9 * t)))
        light(f, (255, 205, 120), warm * (0.05 + 0.02 * math.sin(7.3 * t) * math.sin(3.1 * t)))
        dust(f, t, (700, 60, 1500, 620), 46, 5, (255, 244, 214), (1.3, 3.2), 0.5)
        return f
    return draw


def guitar(a):
    m = poly([(276, 205), (330, 205), (318, 300), (300, 400), (318, 470), (322, 560), (290, 618), (190, 620), (158, 560), (170, 480), (210, 425), (252, 320)], 3)
    return Limb(m, (305, 196), (240, 560), (0.0, 0.35), 34)


def watch_life(f, t, strong=0.0):
    """Секундная стрелка и блик по ободу: циферблат чуть наклонён, стрелка ложится по эллипсу."""
    cx, cy, rx, ry, tilt = WATCH
    k = 6
    im = Image.new("L", (64 * k, 64 * k), 0)
    ang = math.radians((math.floor(t * 4) / 4 * 6 + 200) % 360)
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    u, v = rx * math.sin(ang), -ry * math.cos(ang)
    x, y = c * u - s * v, s * u + c * v
    ImageDraw.Draw(im).line([(32 * k - 0.25 * x * k, 32 * k - 0.25 * y * k), (32 * k + 0.82 * x * k, 32 * k + 0.82 * y * k)], fill=255, width=int(1.1 * k))
    over(f, (196, 44, 36), np.asarray(im.resize((64, 64), Image.Resampling.LANCZOS)).astype(np.float32) / 255, cx - 32, cy - 32)
    return f


def head(a):
    """Голова мальчика: лёгкий наклон к часам."""
    w = poly([(1150, 120), (1230, 90), (1390, 100), (1420, 210), (1400, 300), (1350, 372), (1290, 372), (1230, 330), (1180, 300)], 26)
    return Warp((1090, 50, 1480, 470), w)


def hall(S):
    a = load("k13-store.png")
    life, gt, hd = room(a), guitar(a), head(a)

    def frame(t, n):
        f = a.copy()
        gt.draw(f, 2.2 * math.sin(2 * math.pi * 0.42 * t + 0.6))
        hd.apply(f, turn(1310, 372, 1.3 * wob(t, 0.34)))
        life(f, t)
        watch_life(f, t)
        glint(f, 1444, 352, 46, 0.75 * max(0.0, math.sin(2 * math.pi * 0.55 * t - 0.4)) ** 6, rot=0.35)
        for i, (x, y) in enumerate([(1560, 640), (1700, 655), (1830, 690), (600, 560)]):             # золото в витрине и застёжки
            glint(f, x, y, 34, 0.7 * max(0.0, math.sin(2 * math.pi * 0.47 * t + 1.9 * i)) ** 10, (255, 232, 170), 0.5)
        return cam(f, 960 - 10 + 7 * t, 520, 1.05)                                                   # чуть плывём вдоль прилавка
    return frame


def watch(S):
    a = load("k13-store.png")
    life, hd = room(a), head(a)
    box = poly([(1385, 345), (1500, 338), (1502, 430), (1440, 448), (1375, 440)], 40)
    near_w = Warp((1300, 280, 1560, 560), box)
    T = {k: S.t(k) for k in ("watch", "price", "sixty", "priced")}
    fmt = (lambda v: f"${v:,}".replace(",", " ")) if S.lang == "ru" else (lambda v: f"${v:,}")
    t_end = max(T["sixty"] + 0.5, T["priced"] - 0.75)                                                # «дзынь» в звуке — там же
    shade = np.clip(1 - np.hypot((np.mgrid[0:H, 0:W][1] - 470) / 820, (np.mgrid[0:H, 0:W][0] - 300) / 420), 0, 1)[..., None].astype(np.float32)

    def frame(t, n):
        f = a.copy()
        hd.apply(f, turn(1310, 372, 1.8 * smooth(0, 0.9, t) + 0.8 * wob(t, 0.3)))
        near_w.apply(f, lambda X, Y, w: ((1.1 * math.sin(2 * math.pi * 0.33 * t)) * w, (1.3 * math.sin(2 * math.pi * 0.27 * t + 1)) * w))
        life(f, t)
        watch_life(f, t)
        cx, cy, rx, ry, tilt = WATCH
        q = t - T["watch"]
        sw = (t * 0.5) % 1.0                                                                          # полоска света по стеклу часов
        Y, X = np.mgrid[320:420, 1380:1480].astype(np.float32)
        d = ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2 < 1
        light(f, (255, 255, 255), (np.exp(-(((X - cx) + 0.6 * (Y - cy)) - mix(-60, 60, sw)) ** 2 / 60) * d * 0.6).astype(np.float32), 1380, 320)
        base = 0.5 * max(0.0, math.sin(2 * math.pi * 0.6 * t)) ** 6
        glint(f, 1445, 350, 74, clamp(base + (1.0 * math.exp(-3.0 * q) if q > 0 else 0)), rot=0.3 + 0.2 * t)
        glint(f, 1424, 412, 40, 0.7 * max(0.0, math.sin(2 * math.pi * 0.6 * t + 2.4)) ** 8, rot=0.7)
        k = smooth(0.0, 1.5, t)
        g = cam(f, mix(1310, 1296, k), 348, 2.02 + 0.16 * k).astype(np.float32)
        p = T["price"]
        if t >= p:
            g *= 1 - 0.34 * shade * smooth(p, p + 0.3, t)
            u = ramp(T["sixty"], t_end, t)
            v = int(round(64000 * (1 - (1 - u) ** 2.2) / 500) * 500) if u < 1 else 64000
            pop = back(ramp(p, p + 0.28, t), 2.0) * (1 + 0.16 * math.exp(-7 * (t - t_end)) * (t >= t_end))
            label(g, fmt(v) if t >= T["sixty"] else "$", 138, 408, 292, scale=pop, fill=YEL, rot=-3, outline=14)
            if t >= t_end:
                for i, (x, y) in enumerate([(130, 200), (760, 196), (740, 380), (150, 396)]):
                    glint(g, x, y, 70, math.exp(-3.2 * (t - t_end - 0.06 * i)) if t >= t_end + 0.06 * i else 0, (255, 240, 170), 0.4)
        return g
    return frame


VP = (1550.0, 450.0)                                          # точка схода полок: за ногами достраиваем полки вдоль этих лучей


def shelves(a, hole):
    """Чистые полки за ногами: цвет тянется от левого края дыры к правому вдоль луча полки."""
    xs = np.arange(380, 960, dtype=np.float32)
    ms = np.linspace(-0.05, 0.62, 900, dtype=np.float32)
    X, M = np.meshgrid(xs, ms)
    Y = VP[1] - M * (VP[0] - X)
    R, Q = sample(a, X, Y), sample(hole[..., None], X, Y)[..., 0] > 0.02
    for r in range(len(ms)):
        q = Q[r]
        if q.any() and not q.all():
            ok = np.nonzero(~q)[0]
            R[r, q] = np.stack([np.interp(np.nonzero(q)[0], ok, R[r, ok, c]) for c in range(3)], 1)
    Yo, Xo = np.mgrid[100:560, 400:940].astype(np.float32)
    mo = (VP[1] - Yo) / (VP[0] - Xo)
    fill = sample(R, Xo - xs[0], (mo - ms[0]) / (ms[1] - ms[0]))
    out, k = a.copy(), blur(hole, 1.5)[100:560, 400:940, None]
    out[100:560, 400:940] += (fill - out[100:560, 400:940]) * np.clip(k * 1.6, 0, 1)
    return out


class Legs:
    """Две ноги из кучи одежды: каждая качается от кучи, ступня отстаёт. Ноги — отдельным слоем, полки за ними стоят."""

    def __init__(self, a):
        legL = poly([(519, 318), (530, 308), (560, 312), (592, 284), (600, 290), (606, 322), (620, 352), (648, 430), (658, 468), (648, 540), (600, 540), (577, 480), (572, 420), (560, 380), (540, 345), (523, 336)], 1.0)
        footL = poly([(497, 262), (506, 244), (530, 214), (566, 186), (596, 175), (618, 173), (628, 186), (628, 204), (612, 224), (600, 240), (588, 270), (588, 290), (576, 308), (548, 316), (532, 314), (520, 296), (512, 285), (500, 274)], 1.0)
        legR = poly([(717, 334), (730, 328), (738, 350), (770, 374), (788, 372), (792, 380), (786, 396), (776, 402), (762, 440), (740, 480), (716, 540), (650, 540), (652, 476), (690, 410), (712, 362)], 1.0)
        footR = poly([(745, 282), (750, 268), (770, 262), (800, 267), (830, 284), (850, 308), (861, 332), (858, 352), (842, 359), (818, 358), (800, 366), (786, 376), (760, 372), (738, 352), (741, 320), (744, 300)], 1.0)
        hole = np.asarray(Image.fromarray((np.clip(legL + footL + legR + footR, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(13))).astype(np.float32) / 255
        pile = poly([(380, 560), (430, 520), (470, 484), (540, 480), (566, 474), (600, 471), (640, 474), (662, 484), (690, 500), (712, 508), (732, 490), (760, 480), (800, 492), (900, 560)], 1.2)
        self.plate = shelves(a, hole * (1 - pile) * (np.mgrid[0:H, 0:W][0] < 500))
        seat = poly([(572, 430), (640, 400), (690, 400), (760, 430), (740, 510), (560, 500)], 5)        # щель у самой кучи — тёмная одежда
        self.plate += (np.array([58, 50, 62], np.float32) - self.plate) * (seat * hole)[..., None]
        box = (440, 130, 920, 580)
        self.box = box
        self.parts = [(cut(a, footL, box), (560, 306), cut(a, legL, box), (616, 520)), (cut(a, footR, box), (766, 362), cut(a, legR, box), (690, 530))]
        self.pile, self.a = pile[..., None], a
        self.cloth = Warp((480, 455, 880, 640), poly([(560, 470), (660, 476), (760, 480), (840, 520), (800, 590), (600, 580), (540, 510)], 26))

    def draw(self, f, angles, heave):
        x0, y0, x1, y1 = self.box
        f[y0:y1, x0:x1] = self.plate[y0:y1, x0:x1]
        for (foot, an, leg, hip), (w, toe) in zip(self.parts, angles):
            c, s = math.cos(math.radians(w)), math.sin(math.radians(w))
            dx, dy = an[0] - hip[0], an[1] - hip[1]
            stick(f, foot, an[0] - x0, an[1] - y0, hip[0] + c * dx - s * dy, hip[1] + s * dx + c * dy, w + toe)
            stick(f, leg, hip[0] - x0, hip[1] - y0, hip[0], hip[1], w)
        b = self.box
        f[b[1]:b[3], b[0]:b[2]] += (self.a[b[1]:b[3], b[0]:b[2]] - f[b[1]:b[3], b[0]:b[2]]) * self.pile[b[1]:b[3], b[0]:b[2]]
        self.cloth.apply(f, lambda X, Y, w: (0.5 * heave * w, heave * w))
        return f


def kick(t, g):
    """Ноги болтаются вразнобой; g — сила."""
    p = 2 * math.pi * 1.7 * t
    return [(9 * g * math.sin(p), 9 * g * math.sin(p - 1.1)), (9 * g * math.sin(p + 2.3), 9 * g * math.sin(p + 1.2))], 3.5 * g * math.sin(p + 1)


def legs(S):
    a = load("k13b-dig.png")
    life, L = room(a), Legs(a)

    def frame(t, n):
        f = a.copy()
        g = 0.55 + 0.45 * math.sin(2 * math.pi * 0.35 * t + 0.4)                                      # то замрёт, то брыкается
        L.draw(f, *kick(t, g))
        life(f, t)
        return cam(f, 700 + 3 * wob(t, 0.5), 365 + 2 * math.sin(2 * math.pi * 1.7 * t) * g, 1.72)
    return frame


CLIPS = {"store-{l}-hall": hall, "store-{l}-watch": watch, "store-{l}-legs": legs}
