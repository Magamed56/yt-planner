"""k15: утка машет крылом, рядом плюхается её собственный чемоданчик, лента увозит обоих за шторки. Последний кадр — композиция первого кадра ролика (s01)."""
from lsf_kit import *

# ленты шторок: строки (y, левый край, правый край) сверху вниз — обведены по k15
STRIPS = [
    [(142, 1342, 1380), (300, 1341, 1374), (400, 1341, 1362), (480, 1333, 1354), (520, 1323, 1346), (604, 1322, 1344)],
    [(137, 1380, 1421), (300, 1380, 1416), (400, 1379, 1409), (520, 1378, 1402), (596, 1377, 1396)],
    [(132, 1421, 1462), (300, 1413, 1454), (400, 1410, 1446), (480, 1408, 1441), (520, 1403, 1435), (601, 1391, 1417)],
    [(127, 1462, 1504), (300, 1459, 1499), (400, 1457, 1492), (520, 1453, 1482), (600, 1445, 1474)],
    [(122, 1504, 1548), (300, 1499, 1541), (400, 1492, 1531), (520, 1483, 1513), (604, 1474, 1502)],
]
DUCK = [(1093, 486), (1098, 476), (1108, 471), (1116, 462), (1130, 451), (1148, 447.5), (1168, 450), (1186, 460), (1199, 474), (1207, 490), (1209, 510), (1204, 530), (1192, 545), (1178, 555), (1190, 562), (1201, 566), (1212, 566), (1213, 576), (1218, 584), (1216, 596), (1208, 606), (1200, 618), (1188, 630), (1174, 638), (1174, 654), (1186, 662), (1186, 671), (1136, 671), (1136, 663), (1160, 652), (1160, 641), (1140, 641), (1134, 642), (1134, 652), (1142, 660), (1140, 666), (1086, 666), (1086, 658), (1112, 654), (1120, 650), (1120, 638), (1100, 625), (1086, 606), (1079, 586), (1079, 566), (1086, 552), (1098, 543), (1108, 538), (1104, 522), (1098, 510)]
WING = [(1080, 566), (1066, 554), (1060, 546), (1048, 543), (1045, 531), (1052, 527), (1041, 517), (1041, 508), (1050, 506), (1045, 497), (1050, 491), (1060, 497), (1061, 485), (1068, 483), (1076, 494), (1084, 508), (1092, 516), (1100, 528), (1109, 540), (1104, 560)]
CASE = [(1244, 582), (1245, 556), (1250, 550), (1278, 550), (1284, 556), (1283, 578), (1296, 583), (1303, 592), (1305, 660), (1302, 672), (1228, 674), (1228, 600), (1232, 588)]
PATH = [(1070, 669), (1130, 669), (1290, 664), (1400, 622), (1452, 602), (1560, 588), (1700, 580)]          # путь ступней по ленте, последнее — уже за шторками


class Curtain:
    """Пять левых лент шторки: каждая гнётся отдельно, за ними — темнота."""

    def __init__(self, a, clean_dark=(7, 7, 9)):
        self.x0, self.y0, self.x1, self.y1 = 1322, 112, 1660, 612
        self.Y, self.X = np.mgrid[self.y0:self.y1, self.x0:self.x1].astype(np.float32)
        self.a, self.rest = a, a[self.y0:self.y1, self.x0:self.x1].copy()
        poly_all = np.maximum.reduce([poly([(l, y) for y, l, r in s] + [(r, y) for y, l, r in s[::-1]], 0.6) for s in STRIPS])
        zone = poly([(1326, 145), (1548, 121), (1546, 300), (1536, 450), (1534, 604), (1326, 604)], 1.0)
        self.zone = zone[self.y0:self.y1, self.x0:self.x1, None]
        g = np.clip((self.Y - 560) / 44, 0, 1)[..., None]
        self.dark = np.zeros((*self.X.shape, 3), np.float32) + np.array(clean_dark, np.float32) * (1 + 1.6 * g)
        self.tex = []
        for s in STRIPS:                                                                              # развернуть ленту в прямоугольник 48×(низ−верх)
            ys = np.array([p[0] for p in s], np.float32)
            v = np.arange(ys[0], ys[-1], dtype=np.float32)
            l, r = np.interp(v, ys, [p[1] for p in s]), np.interp(v, ys, [p[2] for p in s])
            u = np.linspace(0.03, 0.97, 48, dtype=np.float32)[None]
            self.tex.append((sample(a, l[:, None] + (r - l)[:, None] * u, np.repeat(v[:, None], 48, 1)), ys[0], ys[-1], l, r))

    def back(self, img, k=1.0):
        """Темнота за лентами."""
        r = img[self.y0:self.y1, self.x0:self.x1]
        img[self.y0:self.y1, self.x0:self.x1] = r + (self.dark - r) * self.zone * k
        return img

    def strips(self, img, push):
        """push[i] — сдвиг низа ленты i вправо (+) / влево (−) в точках; поднимается при сильном отклонении."""
        box = img[self.y0:self.y1, self.x0:self.x1]
        for (tex, y0, y1, l, r), p in zip(self.tex, push):
            n = len(l)
            short = 1 - 0.00085 * abs(p) - 0.0000055 * p * p                                         # отклонилась — низ поднялся
            v = (self.Y - y0) / short
            k = np.clip(v / (y1 - y0), 0, 1)
            shift = p * k ** 1.7
            vi = np.clip(v, 0, n - 1)
            L, R = np.interp(vi, np.arange(n), l), np.interp(vi, np.arange(n), r)
            u = (self.X - L - shift) / np.maximum(R - L, 1)
            m = np.clip(np.minimum(u, 1 - u) * (R - L) + 0.5, 0, 1) * np.clip((y1 - y0) - v + 0.5, 0, 1) * (v >= 0)
            c = sample(tex, np.clip(u, 0, 1) * 47, vi)
            lit = 1 + 0.5 * np.clip(abs(p) / 90, 0, 1) * k * (1 if p < 0 else -0.35)                 # наружу — светлее, внутрь — темнее
            box += (c * lit[..., None] - box) * m[..., None]
        return img


def on_path(d):
    """Точка пути на расстоянии d (точек) от начала; масштаб уменьшается с удалением."""
    p = np.array(PATH, np.float32)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    x, y = np.interp(d, s, p[:, 0]), np.interp(d, s, p[:, 1])
    return float(x), float(y), float(np.interp(y, [585, 602, 669], [0.74, 0.80, 1.0]))


def columns(a, mask, box):
    """Закрасить маску по столбцам: от точки над ней к точке под ней (окна с вертикальными рамами)."""
    x0, y0, x1, y1 = box
    f = a.copy()
    for x in range(x0, x1):
        q = np.nonzero(mask[y0:y1, x] > 0.02)[0]
        if len(q):
            t, b = y0 + q[0] - 3, y0 + q[-1] + 3
            k = np.clip((np.arange(t, b + 1) - t) / (b - t), 0, 1)[:, None]
            f[t:b + 1, x] = a[t - 4:t + 1, x].mean(0) * (1 - k) + a[t - 4:t + 1, x].mean(0) * k
    return a + (f - a) * np.clip(blur(mask, 1.2) * 1.5, 0, 1)[..., None]


def bye(S):
    a, s02 = load("k15-duck-suitcase.png"), load("s02-gone.png")
    Yf, Xf = np.mgrid[0:H, 0:W].astype(np.float32)
    # лента без утки и чемоданчика: s02 (та же камера), подогнанный по тону
    zone = poly([(1030, 436), (1230, 436), (1230, 540), (1320, 540), (1322, 682), (1030, 682)], 5)
    zone = np.maximum(zone, np.clip((Xf - 942) / 84, 0, 1) * poly([(940, 552), (1060, 552), (1060, 684), (940, 684)], 4) * (Xf < 1060))   # стык борта — плавно
    plate = a + (s02 - a) * zone[..., None]
    box = (1020, 430, 1330, 690)
    bx, by = box[0], box[1]
    duck, wing, case = (cut(a, poly(p, 0.7), box) for p in (DUCK, WING, CASE))
    # ладони: отдельным слоем за манжетой, окна за ними — по столбцам
    hands = [dict(hand=[(452, 250), (457, 249), (470, 258), (480, 268), (482, 240), (484, 214), (492, 210), (498, 216), (498, 250), (502, 240), (506, 212), (514, 208), (520, 214), (518, 240), (526, 220), (532, 216), (536, 224), (530, 256), (538, 238), (546, 236), (545, 244), (534, 274), (530, 300), (520, 322), (484, 322), (478, 300), (462, 275)], cuff=[(470, 300), (484, 304), (500, 318), (515, 318), (524, 306), (532, 310), (528, 345), (470, 345)], piv=(502, 318), seed=0.0),
             dict(hand=[(827, 219), (838, 219), (846, 228), (850, 238), (852, 230), (856, 186), (864, 181), (872, 188), (870, 222), (878, 190), (886, 180), (894, 186), (888, 222), (896, 196), (906, 190), (908, 200), (898, 232), (908, 216), (916, 212), (919, 220), (904, 250), (898, 272), (886, 296), (850, 292), (848, 276), (838, 256)], cuff=[(840, 282), (850, 276), (856, 288), (884, 294), (888, 284), (890, 290), (884, 320), (836, 312)], piv=(868, 292), seed=1.3)]
    for h in hands:
        m, c = poly(h["hand"], 0.8), poly(h["cuff"], 0.8)
        hx = (min(p[0] for p in h["hand"]) - 14, min(p[1] for p in h["hand"]) - 14, max(p[0] for p in h["hand"]) + 14, max(p[1] for p in h["hand"]) + 20)
        grown = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))).astype(np.float32) / 255
        plate = columns(plate, grown * (1 - c) * (Yf < h["piv"][1] - 8), hx)
        h["layer"], h["box"] = cut(a, m, hx), hx
        h["cuff_m"] = c[..., None]
    belt = np.clip(poly([(660, 660), (700, 604), (1000, 606), (1326, 604), (1534, 604), (1534, 716), (1200, 688), (900, 664)], 2) - poly([(640, 560), (1326, 560), (1326, 606), (1100, 632), (900, 646), (640, 662)], 2), 0, 1)
    belt *= 1 - poly([(560, 400), (925, 400), (935, 760), (560, 760)], 3)
    V = 150.0                                                                                         # скорость ленты у пассажиров, точек/с
    road = plate.copy()
    road[590:740, 1526:1700] = plate[578:728, 1352:1526]                                              # за стойкой лента продолжается
    flow = Flow(road, belt, V, lambda X, Y: -V * (0.03 + 0.34 * np.clip((X - 1250) / 200, 0, 1)), period=0.55)
    cur = Curtain(plate)
    body = [Warp((180, 40, 480, 620), poly([(230, 60), (450, 60), (470, 300), (430, 560), (260, 560)], 40)), Warp((570, 30, 880, 620), poly([(590, 40), (810, 40), (800, 280), (780, 560), (640, 560)], 40))]
    T = {k: S.t(k) for k in ("good", "but", "own", "said")}
    drop = T["own"] - 0.02                                                                            # чемоданчик приземляется на слове «свой»
    go = drop + 0.42
    L0, gap = 60.0, 138.0                                                                             # утка стоит в начале пути, чемоданчик — впереди на gap
    gate = 60 + 160 + 117 + 30.0                                                                      # расстояние по пути до шторок
    END = S.dur

    def dist(t):
        """Сколько проехала лента: плавный старт."""
        q = max(t - go, 0)
        return V * (q - 0.25 * (1 - math.exp(-q / 0.25)))

    need = gate - L0 + 60
    t_in = next(go + i / 30 for i in range(400) if dist(go + i / 30) >= need)                         # утка скрылась
    print(f"bye: чемоданчик {drop:.2f}, лента пошла {go:.2f}, утка за шторками {t_in:.2f}, конец {END:.2f}", flush=True)

    def push(t, i):
        """Отклонение ленты i: чемоданчик и утка проталкивают её вправо-внутрь, потом она возвращается и качается."""
        xm = 0.5 * (STRIPS[i][-1][1] + STRIPS[i][-1][2])
        p = 2.2 * math.sin(2 * math.pi * 0.45 * t + i * 1.1)
        for lead, w, amp in ((gap, 42, 58), (0.0, 82, 92)):
            d = L0 + lead + dist(t)
            x, y, s = on_path(d)
            near_gate = smooth(618, 606, y) if y < 618 else 0.0
            inside = 1 - smooth(gate + 20, gate + 110, d)
            p += amp * near_gate * inside * math.exp(-((xm - x - 10) / (w * 1.1)) ** 2)
            t_out = next((go + j / 30 for j in range(400) if dist(go + j / 30) >= gate + 75 - L0 - lead), 99)
            q = t - t_out - 0.05 * abs(i - 2)
            if q > 0:
                p -= 0.62 * amp * math.exp(-1.9 * q) * math.sin(2 * math.pi * 0.95 * q) * (1 - 0.12 * abs(i - 2))
        return p

    def rider(img, layers, foot, lead, t, sq=1.0, lift=0.0, sway=0.0, part="front"):
        d = L0 + lead + dist(t)
        x, y, s = on_path(d)
        inn = smooth(gate - 14, gate + 22, d)                                                         # 0 — перед шторками, 1 — за ними
        op, sh = (1 - inn, 1.0) if part == "front" else (1.0 if inn > 0 else 0.0, 1 - 0.62 * smooth(gate - 10, gate + 90, d))
        if op <= 0.01 or d > gate + 175:
            return img
        r = int(95 * s) if foot[2] > 60 else int(52 * s)
        over(img, (6, 6, 10), blur(ellipse(r + 10, 14, r, 8, 3, (2 * r + 20, 28)), 2) * 0.55 * op / (1 + lift / 30), x - r - 10, y - 16)
        for L, px, py, rot, dx, dy in layers:
            c, sn = math.cos(math.radians(sway)), math.sin(math.radians(sway))
            ox, oy = (dx * c - dy * sn) * s / math.sqrt(sq), (dx * sn + dy * c) * s * sq
            stick(img, L, px, py, x + ox, y - lift + oy, sway + rot, s / math.sqrt(sq), s * sq, opacity=op, shade=sh)
        return img

    def frame(t, n):
        f = plate.copy()
        flow.draw(f, dist(t) / V)
        calm = smooth(END - 0.75, END - 0.15, t)                                                      # к последнему кадру руки — как на первой картинке
        for i, (h, b) in enumerate(zip(hands, body)):                                                 # машут вразнобой
            b.apply(f, lambda X, Y, w: (0 * X, 1.4 * math.sin(2 * math.pi * 0.3 * t + i) * w))
            an = 15 * math.sin(2 * math.pi * 1.55 * t + h["seed"]) * (1 - calm) * (0.75 + 0.25 * math.sin(0.9 * t + i))
            x0, y0, x1, y1 = h["box"]
            stick(f, h["layer"], h["piv"][0] - x0, h["piv"][1] - y0, h["piv"][0], h["piv"][1], an)
            y0, y1 = h["piv"][1] - 24, h["piv"][1] + 34
            f[y0:y1, x0 - 10:x1 + 10] += (a[y0:y1, x0 - 10:x1 + 10] - f[y0:y1, x0 - 10:x1 + 10]) * h["cuff_m"][y0:y1, x0 - 10:x1 + 10]
        wave = 24 * math.sin(2 * math.pi * 2.1 * t) - 4
        boing = ring(t - drop, 3.4, 5)
        dsq = 1 + 0.012 * math.sin(2 * math.pi * 1.1 * t) + 0.05 * boing
        ducky = [(wing, 1096 - bx, 556 - by, wave, 1096 - 1131, 556 - 669), (duck, 1131 - bx, 669 - by, 0, 0, 0)]
        q = t - drop
        h_case = 620 * (1 - ramp(-0.3, 0, q)) ** 1.0 * (1 + ramp(-0.3, 0, q)) if q < 0 else (26 * abs(math.sin(math.pi * q / 0.24)) * math.exp(-6 * q) if q < 0.5 else 0)
        csq = 1 - 0.34 * math.exp(-9 * q) * math.cos(2 * math.pi * 4.2 * q) if q > 0 else 1.06
        trunk = [(case, 1267 - bx, 672 - by, 0, 0, 0)]
        busy = dist(t) + L0 + gap > gate - 90
        if busy:
            cur.back(f)
            rider(f, ducky, (0, 0, 90), 0.0, t, dsq, sway=2 * math.sin(2 * math.pi * 0.8 * t), part="back")
            rider(f, trunk, (0, 0, 40), gap, t, part="back")
            cur.strips(f, [push(t, i) for i in range(5)])
        else:
            cur.back(f)
            cur.strips(f, [2.2 * math.sin(2 * math.pi * 0.45 * t + i * 1.1) for i in range(5)])
        if q > -0.3:
            rider(f, trunk, (0, 0, 40), gap, t, csq, h_case, sway=5 * boing)
        rider(f, ducky, (0, 0, 90), 0.0, t, dsq, sway=2 * math.sin(2 * math.pi * 0.8 * t) * ramp(go, go + 0.3, t) - 4 * boing)
        f[:, 1514:] = np.where((Xf[:, 1514:] > 1534)[..., None] | ((Yf[:, 1514:] > 444) & (Yf[:, 1514:] < 500))[..., None], plate[:, 1514:], f[:, 1514:])   # стойка — всегда впереди
        u = smooth(go - 0.1, go + 0.75, t)                                                            # отъезд: видно, кто машет
        z = 1 / mix(1 / 2.3, 1.0, u)
        return cam(f, mix(1343, 960, u), mix(528, 540, u), z)
    return frame


CLIPS = {"final-{l}-bye": bye}
