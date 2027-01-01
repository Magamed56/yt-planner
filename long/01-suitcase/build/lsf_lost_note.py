"""k11 и k02b: записка с телефоном (пишется от руки: только цифры, заведомо пустой номер 000-00-00), бирка снаружи отрывается, записка остаётся."""
from lsf_kit import *
from lsf_lost_photo import badge

CARD = np.array([(642, 320), (1181, 273.5), (1226, 592), (677, 644)], np.float32)
HAND = [(1196, 373), (1211, 473), (1222, 463), (1245, 440), (1280, 420), (1318, 410), (1350, 416), (1400, 431), (1425, 437), (1440, 455), (1455, 465), (1470, 483), (1482, 520), (1492, 565), (1502, 613), (1520, 616), (1540, 622), (1558, 640), (1580, 672), (1600, 694), (1625, 697), (1660, 707), (1690, 735), (1712, 770), (1745, 785), (1780, 810), (1810, 855), (1828, 900), (1870, 940), (1920, 975), (1920, 1080), (1575, 1080), (1545, 1040), (1525, 990), (1512, 945), (1480, 900), (1456, 870), (1452, 850), (1456, 830), (1445, 815), (1420, 780), (1397, 745), (1395, 720), (1398, 705), (1385, 688), (1360, 675), (1330, 655), (1310, 635), (1300, 645), (1285, 646), (1272, 635), (1270, 612), (1262, 622), (1250, 618), (1243, 605), (1245, 565), (1225, 555), (1150, 520), (1160, 440)]
INK = (34, 58, 148)
NUMBER = "000-00-00"
K, CW, CH = 2, 540, 326                                       # лист записки: рисуем в 2 раза крупнее


def zero(cx, cy, w, h, seed):
    rng = np.random.default_rng(seed)
    a = np.linspace(-1.75, -1.75 - 2 * math.pi * 1.06, 34)
    w, h, tilt = w * rng.uniform(0.92, 1.08), h * rng.uniform(0.94, 1.06), 0.16 + rng.uniform(-0.04, 0.04)
    x, y = w / 2 * np.cos(a), h / 2 * np.sin(a) * (1 + 0.04 * np.sin(2 * a + seed))
    return np.stack([cx + x - tilt * y + rng.uniform(-2, 2), cy + y + rng.uniform(-3, 3)], 1)


def strokes():
    """Росчерки: сначала трубка телефона, потом цифры. Каждый — (точки, толщина)."""
    out = []
    u = np.linspace(0, 1, 24)[:, None]
    p0, p1, p2 = np.array([42, 128.0]), np.array([42, 216.0]), np.array([122, 222.0])
    out.append(((1 - u) ** 2 * p0 + 2 * u * (1 - u) * p1 + u * u * p2, 15))                     # дуга трубки
    out.append((np.array([[40, 122], [58, 112], [66, 130]], float), 17))                        # верхняя чашка
    out.append((np.array([[124, 226], [132, 208], [114, 198]], float), 17))                     # нижняя чашка
    x = 158
    for i, c in enumerate(NUMBER):
        if c == "-":
            out.append((np.array([[x - 7, 172 + i % 2], [x + 11, 169]], float), 6.0)); x += 24
        else:
            out.append((zero(x + 7, 170, 31, 62, i), 6.0)); x += 39
    return out


class Note:
    def __init__(self, img):
        self.img, self.S = img, strokes()
        n = [max(len(p), 3) for p, _ in self.S]
        self.icon = 3
        self.m = self._coeffs()
        self.cache = {}

    def _coeffs(self):
        o, ux, vx = CARD[0], (CARD[1] - CARD[0]) / (CW * K), (CARD[3] - CARD[0]) / (CH * K)
        M = np.linalg.inv(np.array([[ux[0], vx[0], o[0]], [ux[1], vx[1], o[1]], [0, 0, 1]]))
        return (*M[0], *M[1])

    def draw(self, img, icon, digits, ringing=0.0):
        """icon, digits — доля написанного 0…1; ringing — трубка дрожит, вокруг дужки «звонит»."""
        key = (round(icon, 3), round(digits, 3), round(ringing, 3))
        if icon <= 0:
            return img
        L = Image.new("L", (CW * K, CH * K), 0)
        d = ImageDraw.Draw(L)
        for part, share in ((self.S[:3], icon), (self.S[3:], digits)):
            e = share * len(part)
            for i, (p, w) in enumerate(part):
                g = clamp(e - i)
                if g <= 0:
                    break
                q = p.copy()
                if part[0] is self.S[0] and ringing:
                    c, s = math.cos(ringing), math.sin(ringing)
                    r = q - np.array([84, 172])
                    q = np.stack([84 + c * r[:, 0] - s * r[:, 1], 172 + s * r[:, 0] + c * r[:, 1]], 1)
                m = max(int(g * (len(q) - 1)), 1)
                pts = [tuple(z * K) for z in q[:m + 1]]
                d.line(pts, fill=255, width=int(w * K), joint="curve")
                for z in (pts[0], pts[-1]):
                    d.ellipse([z[0] - w * K / 2, z[1] - w * K / 2, z[0] + w * K / 2, z[1] + w * K / 2], fill=255)
        if ringing:
            for r in (34, 50):
                d.arc([(112 - r) * K, (134 - r) * K, (112 + r) * K, (134 + r) * K], 285, 345, fill=255, width=6 * K)
        ink = np.asarray(L.transform((W, H), Image.Transform.AFFINE, self.m, Image.Resampling.BICUBIC)).astype(np.float32) / 255
        ink = blur(ink, 0.7)[..., None] * 0.9
        y0, y1, x0, x1 = 265, 650, 636, 1232
        c = ink[y0:y1, x0:x1]
        r = img[y0:y1, x0:x1]
        img[y0:y1, x0:x1] = r * (1 - c) + r * np.array(INK, np.float32) / 235 * c
        return img


def base(a):
    duck = Limb(cutmask(), (1462, 312), (1462, 160), (0.0, 0.6), 30)
    return duck


def cutmask():
    m = np.zeros((H, W), np.float32)
    m[110:318, 1350:1560] = duck_layer()[..., 3]
    return m


def note(S):
    a = load("k11-note.png")
    sheet, hand = poly(CARD, 1.3), poly(HAND, 1.3)
    layer_m = np.maximum(sheet, hand)
    layer = cut(a, layer_m, (0, 0, W, H))
    plate = heal(a, np.maximum(hand, 0), 3)                                                     # щели между пальцами, пока рука выше
    dark = np.dstack([np.zeros((H, W, 3), np.float32) + np.array([30, 16, 12], np.float32), blur(layer_m, 18)])
    N, duck = Note(a), base(a)
    T = {k: S.t(k) for k in ("note", "phone", "tag")}
    wrote = (T["phone"] - 0.35, T["phone"] - 0.02, T["tag"] - 0.28)
    breath = Warp((1160, 380, W, H), near(hand, 50) * (1 - poly([(560, 200), (1190, 200), (1236, 660), (560, 700)], 6)))

    def frame(t, n):
        k = ramp(0.0, 0.34, t)
        e = 1 - (1 - k) ** 3
        if k < 1:                                                                                # рука кладёт записку сверху: от камеры на одежду
            f = plate.copy()
            z = 1 + 0.55 * (1 - e)
            stick(f, dark, 1120, 500, 1120 + 90 * (1 - e), 500 + 110 * (1 - e), 0, z * 1.01, opacity=0.5 * (1 - 0.4 * e))
            stick(f, layer, 1120, 500, 1120 + 60 * (1 - e), 500 + 50 * (1 - e), 5 * (1 - e), z)
        else:
            f = a.copy()
            pen = clamp((t - wrote[0]) * 4) * clamp((wrote[2] + 0.1 - t) * 6)
            breath.apply(f, lambda X, Y, w: (-1.6 * math.sin(2 * math.pi * 1.1 * t) * w * pen, (-1.4 * math.sin(2 * math.pi * 0.35 * t)) * w))
        duck.draw(f, 4.0 * smooth(wrote[0], wrote[0] + 0.3, t) * (-1) + 1.5 * wob(t, 0.6))         # утка наклонилась посмотреть
        N.draw(f, ramp(wrote[0], wrote[1], t), ramp(wrote[1], wrote[2], t))
        g = cam(f, 955, 455 + 2 * wob(t, 0.1), 1.5).astype(np.float32)
        badge(g, t, T["note"] + 0.3, "2")
        return g
    return frame


def stays(S):
    a = load("k11-note.png")
    N, duck = Note(a), base(a)
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
    glow = np.clip(1 - np.hypot((X - 930) / 520, (Y - 455) / 330), 0, 1) ** 1.2
    lid = np.clip((Y - 120) / 900, 0, 1)
    T = {k: S.t(k) for k in ("stays", "rest")}
    calls = (T["stays"] + 0.45, T["stays"] + 1.25)                                               # два коротких звонка

    def frame(t, n):
        f = a.copy()
        r = sum(0.16 * math.sin(2 * math.pi * 15 * (t - c)) for c in calls if 0 <= t - c < 0.42)
        duck.draw(f, -4 + 1.5 * wob(t, 0.6) - 5 * (ring(t - calls[0], 2.5, 4) + ring(t - calls[1], 2.5, 4)))
        N.draw(f, 1, 1, r if abs(r) > 0.004 else 0.0)
        s = smooth(S.dur - 0.75, S.dur + 0.1, t)                                                 # крышка закрывается: тень сверху
        f *= (1 - 0.62 * s * np.clip(1.5 - lid * 1.4 + s * 0.4, 0, 1))[..., None]
        light(f, (255, 232, 180), glow * (0.10 + 0.05 * math.sin(3 * t)))
        return cam(f, 905, 445, 1.62 + 0.05 * ramp(0, S.dur, t))
    return frame


def tag(S):
    a = load("k02b-tag-smooth.png")
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
    shape = poly([(806, 257.5), (1008, 257.5), (1030, 270), (1082, 322), (1088.5, 340), (1088.5, 818), (1080, 842), (1050, 851.5), (765, 853), (737, 842), (724.5, 815), (726.5, 350), (732, 328), (785, 275)], 0.9)
    rope = poly([(886, 180), (906, 180), (926, 214), (926, 180), (976, 180), (958, 250), (946, 262), (944, 300), (931, 312), (905, 312), (897, 292), (893, 250)], 0.8) * np.clip((a.mean(2) - 88) / 30, 0, 1)
    notch = poly([(889, 240), (892, 288), (899, 309), (908, 322), (914, 312), (922, 327), (931, 314), (939, 322), (946, 300), (952, 240)], 0.8)
    # корпус под биркой: рёбра слева и справа — одни и те же, тянем цвет от края до края вдоль каждого ребра
    X0, X1 = 674, 1122
    yl = np.array([200, 250, 300, 365, 393, 478, 552, 625, 700, 770, 852, 905], np.float32)
    yr = np.array([190, 240, 288, 350, 377, 458, 530, 592, 668, 742, 818, 866], np.float32)
    cl, cr = (blur(np.repeat(a[:, s].mean(1, keepdims=True), 24, 1), 2.5)[:, 12] for s in (slice(X0 - 12, X0), slice(X1, X1 + 12)))
    grain = a - blur(a, 3)
    plate = a.copy()
    for x in range(X0, X1):
        u = (x - X0) / (X1 - X0)
        y = np.arange(250, 870)
        k = np.interp(y, yl * (1 - u) + yr * u, np.arange(len(yl)))
        e = u * u * (3 - 2 * u)
        A, B = np.interp(k, np.arange(len(yl)), yl), np.interp(k, np.arange(len(yr)), yr)
        col = np.stack([np.interp(A, np.arange(H), cl[:, c]) * (1 - e) + np.interp(B, np.arange(H), cr[:, c]) * e for c in range(3)], 1)
        plate[250:870, x] = col + 0.5 * grain[250:870, x - 420] * (y > 400)[:, None]
    edge = np.asarray(Image.fromarray((shape * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(61))).astype(np.float32) / 255
    edge = (blur(edge, 7) * (X >= 674) * (X < 1122) * (Y > 250))[..., None]
    plate = a + (plate - a) * edge
    plate = plate + (a - plate) * rope[..., None]
    lay = cut(a, np.clip(shape - rope * (Y < 257), 0, 1), (700, 230, 1120, 880))
    torn = cut(a, np.clip(shape * (1 - notch), 0, 1), (700, 230, 1120, 880))
    sh = np.dstack([np.zeros((650, 420, 3), np.float32) + np.array([40, 18, 6], np.float32), blur(shape, 9)[230:880, 700:1120]])
    px, py = 220, 76                                                                              # узел: (920, 306) на картинке
    lamps = np.clip((a.mean(2) - 120) / 60, 0, 1) * (Y < 190) * (X > 1180)
    T = S.t("tear")
    scraps = [(np.random.default_rng(i).uniform(-1, 1, 4)) for i in range(9)]

    def frame(t, n):
        jolt = ring(t - 0.18, 5, 5) * 5 + ring(t - T, 6, 6) * 7
        f = plate.copy()
        f += (lamps * (18 * math.sin(5 * t)))[..., None]
        if t < T:
            pull = smooth(0.1, T, t)                                                              # дёргается всё сильнее
            ang = (2.2 + 5.5 * pull) * math.sin(2 * math.pi * (1.3 * t + 0.9 * t * pull))
            stick(f, sh, px, py, 920 + 10, 306 + 12, ang, 1.0, opacity=0.5)
            stick(f, lay, px, py, 920, 306, ang, 1.0)
            f = f * (1 - rope[..., None]) + a * rope[..., None]
        else:
            q = t - T
            x, yy = 920 - 150 * q - 60 * math.sin(3.2 * q), 306 + 60 * q + 1250 * q * q
            rot, flip = 24 * math.sin(4.5 * q) + 42 * q, math.cos(7.0 * q)
            stick(f, sh, px, 325, x + 26, yy + 262, rot, 1.0 * max(abs(flip), 0.08), 1.0, opacity=0.45 * clamp(1 - q * 1.6))
            stick(f, torn, px, 325, x, yy + 249, rot, flip if abs(flip) > 0.08 else 0.08, 1.0, shade=0.72 + 0.28 * abs(flip))
            for i, (u, v, w, z) in enumerate(scraps):                                               # клочки бумаги от разрыва
                sx, sy = 920 + u * 30 + u * 260 * q, 306 + (-190 - 90 * v) * q + 900 * q * q
                s = 4 + 3 * abs(w)
                stick(f, np.dstack([np.full((9, 9, 3), 232, np.float32), np.ones((9, 9), np.float32)]), 4.5, 4.5, sx, sy, 300 * q * z + 40 * i, s / 9, s / 9 * abs(math.cos(9 * q + i)) + 0.05)
        return cam(f, 905 + 3 * wob(t, 0.9), 522 + jolt, 1.035, 0.35 * ring(t - T, 4, 5))
    return frame


CLIPS = {"lost-{l}-note": note, "lost-{l}-tag": tag, "lost-{l}-stays": stays}
