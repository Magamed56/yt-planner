"""Выдача: k08b (тихо, лента стоит) → s03 (две наклейки, наш!) → s04 (утка цела, «Подожди») → k14 (утка в отпуск)."""
from lsf_kit import *
from lsf_lost_hall import clock_body, draw_clock, flap_geo, hand_layer, patched


def hop(t, period, height):
    """Прыжки на месте: 0 внизу, height вверху."""
    k = (t / period) % 1.0
    return height * 4 * k * (1 - k)


def quiet(S):
    b = load("k08b-empty-wait.png")
    belt = np.clip(poly([(497, 548), (540, 505), (640, 484), (800, 470), (1000, 462), (1400, 484), (1560, 484), (1835, 458), (1908, 456), (1900, 500), (1800, 556), (1600, 622), (1400, 656), (1250, 663), (1000, 655), (800, 632), (640, 600), (520, 570)], 2)
                   - poly([(800, 450), (1560, 440), (1560, 485), (1400, 494), (1200, 511), (1000, 522), (780, 533), (640, 524), (600, 500)], 2), 0, 1)
    a = load("k08-empty.png")
    kids = np.maximum(differ(b, a, 12, 26, 3) * poly([(700, 300), (1420, 300), (1420, 900), (700, 900)], 1), poly([(1075, 480), (1290, 480), (1310, 660), (1000, 660)], 1))
    spd = lambda s: (lambda X, Y: s * (0.35 + np.clip((Y - 460) / 200, 0, 1)))
    flow = Flow(patched(b, kids, belt, a), belt * (1 - kids), spd(-46), spd(40))
    top, bot, area = flap_geo()
    flaps = Warp((1540, 120, 1850, 500), area)
    boy = Puppet(b, a, poly([(960, 250), (1420, 250), (1420, 800), (960, 800)], 0), [poly([(1040, 260), (1350, 260), (1350, 440), (1290, 560), (1150, 560), (1040, 440)], 22), poly([(960, 440), (1400, 440), (1360, 690), (980, 690)], 50)])
    body, hands = clock_body(), (hand_layer(32, 9, 7, (34, 38, 50)), hand_layer(50, 11, 5, (34, 38, 50)), hand_layer(54, 15, 2, (214, 62, 48)))
    stop, q = S.t("stop"), S.t("quiet")

    def frame(t, n):
        f = b.copy()
        w = min(t, stop) + 0.14 * (1 - math.exp(-max(t - stop, 0) / 0.14)) + 0.03 * ring(t - stop - 0.16, 5, 9)   # лента встала рывком
        flow.draw(f, w)
        calm = math.exp(-max(t - stop, 0) / 0.5)
        kick = 9 * ring(t - stop, 1.5, 2.6)
        flaps.apply(f, strips(top, bot, lambda X: (5.5 * np.sin(2 * np.pi * 0.42 * t - X / 46.0) + 3 * np.sin(2 * np.pi * 0.71 * t + X / 29.0)) * (0.25 + 0.75 * calm) + kick))
        up = smooth(q - 0.1, q + 0.3, t)
        boy.draw(f, [turn(1190, 540, -6.0 * up + 0.5 * wob(t, 0.3), 2 * up, -5 * up), lambda X, Y, k: (0 * X, 1.5 * math.sin(2 * math.pi * 0.3 * t) * k)])   # поднял голову: что-то будет
        draw_clock(f, body, hands, 8 * 60 + 12 + 190, t // 1 + back(ramp(0, 0.16, t % 1), 2.5) - 1, sway=0.5 * wob(t, 0.25))
        return cam(f, 1250 + 5 * t, 440, 1.5)
    return frame


def ours(S):
    a = load("s03-carousel.png")
    case = cut(a, poly([(1000, 318), (1060, 288), (1180, 284), (1236, 320), (1252, 600), (1240, 640), (940, 668), (930, 340)], 2), (880, 240, 1300, 700))
    bagw = Warp((820, 200, 1340, 740), poly([(930, 300), (1240, 290), (1260, 640), (930, 660)], 26))
    hall = clean_hall()
    friend = Puppet(a, hall, poly([(170, 20), (580, 20), (580, 890), (170, 890)], 0), [np.ones((H, W), np.float32)])
    boy = Puppet(a, hall, poly([(640, 20), (1000, 20), (1000, 330), (880, 470), (640, 470)], 0), [poly([(600, 0), (1010, 0), (1000, 230), (900, 300), (700, 300)], 30)])
    dots = [(1140, 424, 30), (1165, 482, 27)]
    R = 46
    stick_l = []
    for x, y, r in dots:
        c = cut(a, ellipse(x, y, r + 1.5, r + 1.5, 1.0), (x - R, y - R, x + R, y + R))
        stick_l.append(c)
    T = {k: S.t(k) for k in ("two", "ours", "open", "quick", "hooray")}
    beats = (T["two"] + 0.05, T["two"] + 0.38)
    wide = T["ours"] - 0.05

    def frame(t, n):
        f = a.copy()
        shake = (ring(t - T["open"], 7, 3.2) * 6 + ring(t - T["quick"], 8, 3.0) * 7)                 # трясёт: открывай!
        up = (hop(t - T["open"], 0.34, 16) if T["open"] <= t < T["open"] + 0.68 else 0) + (hop(t - T["quick"], 0.3, 18) if T["quick"] <= t < T["quick"] + 0.9 else 0)
        friend.draw(f, [lambda X, Y, w: (0 * X, up * np.clip((880 - Y) / 120, 0, 1) + 1.5 * math.sin(2 * math.pi * 0.3 * t) * np.clip((600 - Y) / 300, 0, 1))])
        boy.draw(f, [turn(830, 290, 1.4 * wob(t, 0.4))])
        bagw.apply(f, lambda X, Y, w: (shake * w, (-1.2 * math.sin(2 * math.pi * 0.5 * t)) * w))
        for (x, y, r), L, t0 in zip(dots, stick_l, beats):                                           # наклейка «подпрыгивает» на своём счёте
            q = t - t0
            if 0 < q < 0.7:
                s = 1 + 0.4 * math.exp(-5 * q) * abs(math.cos(2 * math.pi * 1.6 * q))
                stick(f, np.dstack([L[..., :3] * 0, L[..., 3] * 0.4]), R, R, x + 3, y + 6, 0, s * 1.03)
                stick(f, L, R, R, x, y, 14 * ring(q, 3, 5), s)
                glint(f, x + r * 0.5, y - r * 0.6, 44, math.exp(-5 * q))
        if t < wide:
            k = smooth(0, wide, t)
            z = 2.18 + 0.10 * k                                                                  # рука под чемоданом — выше полосы субтитров
            return cam(f, 1092, 660 - 352 / z, z)
        z = 1.42 + 0.10 * math.exp(-9 * (t - wide))
        return cam(f, 800, 440, z)
    return frame


DUCK4 = [(440, 265), (450, 270), (458, 263), (455, 250), (457, 240), (466, 229), (480, 226), (497, 233), (512, 245), (513, 251), (506, 259), (500, 267), (514, 279), (516, 292), (508, 303), (487, 307), (460, 308), (443, 300), (436, 283)]


def safe(S):
    a, clean = load("s04-duck.png"), clean_hall()
    L = cut(a, poly(DUCK4, 0.7), (420, 210, 540, 320))
    hole = np.asarray(Image.fromarray((poly(DUCK4, 0) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))).astype(np.float32) / 255
    Y = np.mgrid[0:H, 0:W][0]
    skin = a[312:322, 452:500].mean((0, 1))
    under = np.clip((Y[..., None] - 292) / 22, 0, 1)
    plate = a + ((skin * (0.78 + 0.22 * under)) - a) * (blur(hole, 1.5) * (Y > 290))[..., None]   # ладонь под уткой
    plate = plate + (clean - plate) * (blur(hole, 1.5) * np.clip((300 - Y) / 6, 0, 1))[..., None]
    palm = (poly([(424, 300), (440, 296), (452, 304), (470, 312), (500, 303), (520, 292), (534, 296), (530, 330), (424, 330)], 1.0) * (1 - poly(DUCK4, 0.7)))[..., None]
    friend = Puppet(np.where(blur(hole, 1)[..., None] > 0.02, plate, a), clean, poly([(170, 20), (540, 20), (540, 890), (170, 890)], 0), [np.ones((H, W), np.float32)])
    boy = Puppet(a, clean, poly([(545, 20), (1120, 20), (1120, 440), (545, 440)], 0),
                 [poly([(540, 240), (712, 250), (722, 330), (770, 400), (700, 440), (540, 440)], 8) * along((740, 400), (600, 300), 0, 0.8),
                  poly([(1130, 220), (1120, 440), (960, 440), (900, 410), (945, 290), (1000, 220)], 8) * along((915, 400), (1060, 285), 0, 0.8),
                  poly([(620, 0), (940, 0), (940, 200), (880, 250), (760, 280), (680, 220)], 18)])
    T = {k: S.t(k) for k in ("hooray", "wait")}
    cut_t = T["wait"] - 0.12
    conf = [np.random.default_rng(i + 7).uniform(-1, 1, 5) for i in range(46)]
    cols = [(255, 215, 0), (255, 110, 90), (80, 200, 190), (255, 255, 255)]

    def frame(t, n):
        q = t - T["hooray"]
        f = plate.copy()
        sq = 1 + (0.17 * math.sin(2 * math.pi * q / 0.42) * math.exp(-1.3 * q) if q > 0 else 0)          # утка пружинит, но с ладоней не слетает: под ней рисовать нечего
        up = hop(q, 0.42, 16) * math.exp(-0.7 * max(q, 0)) if 0 < q < 2.1 else 0
        friend.draw(f, [lambda X, Y, w: (0 * X, up * np.clip((880 - Y) / 120, 0, 1) + 1.4 * math.sin(2 * math.pi * 0.33 * t) * np.clip((600 - Y) / 300, 0, 1))])
        stick(f, L, 58, 97, 478, 307 - up, 6 * math.sin(2 * math.pi * 1.2 * t), max(1.0, 1 / math.sqrt(sq)), sq)
        h = int(round(up))
        f[290 - h:334 - h, 420:540] += (a[290:334, 420:540] - f[290 - h:334 - h, 420:540]) * palm[290:334, 420:540]
        if t >= cut_t:
            p = t - cut_t
            s = 5.0 * back(ramp(0.05, 0.3, p), 2.2) - 2.5 + 1.0 * wob(t, 0.6)                        # развёл руками
            boy.draw(f, [turn(740, 400, s), turn(915, 400, -s), turn(800, 262, 3.0 * smooth(0.0, 0.35, p) - 1.5 + 1.0 * wob(t, 0.4))])
            return cam(f, 826, 330, 1.78 + 0.05 * smooth(0, 1.2, p))
        g = cam(f, 420, 275, 2.35 + 0.06 * smooth(0, 1.5, t)).astype(np.float32)
        if q > 0:                                                                                     # хлопушка: бумажки разлетаются от утки
            for i, (u, v, w, z, r) in enumerate(conf):
                x = 1010 + u * 950 * (1 - math.exp(-2.2 * q)) + 30 * math.sin(5 * q + 9 * z)
                y = 500 + (-620 - 330 * v) * (1 - math.exp(-2.4 * q)) * 0.9 + 260 * q * q
                s = 9 + 7 * abs(w)
                sq2 = np.dstack([np.full((12, 16, 3), cols[i % 4], np.float32), np.ones((12, 16), np.float32)])
                stick(g, sq2, 8, 6, x, y, 260 * z * q + 60 * i, s / 10, s / 10 * (0.15 + abs(math.cos(7 * q + 4 * r))), opacity=clamp(1.9 - q))
        return g
    return frame


DUCK14 = [(862, 540), (866, 505), (885, 470), (908, 459), (930, 464), (955, 482), (985, 496), (970, 475), (956, 445), (952, 432), (930, 433), (912, 420), (909, 400), (925, 375), (946, 362), (938, 345), (938, 320), (955, 290), (990, 270), (1020, 264), (1050, 268), (1075, 290), (1082, 302), (1110, 300), (1138, 310), (1150, 325), (1146, 340), (1132, 352), (1160, 350), (1171, 360), (1170, 385), (1165, 402), (1174, 415), (1170, 430), (1158, 436), (1160, 450), (1150, 462), (1134, 468), (1128, 485), (1140, 500), (1160, 520), (1175, 545), (1178, 580), (1168, 610), (1150, 632), (1110, 655), (1070, 664), (1000, 660), (930, 645), (890, 615), (868, 580)]
FINGERS = [(840, 690), (880, 660), (905, 640), (930, 631), (955, 637), (969, 653), (974, 659), (995, 643), (1012, 641), (1032, 650), (1042, 662), (1060, 659), (1078, 668), (1086, 682), (1096, 664), (1116, 658), (1136, 664), (1142, 650), (1165, 633), (1190, 639), (1212, 656), (1240, 800), (860, 820)]


def vacation(S):
    a = load("k14-duck-vacation.png")
    m = poly(DUCK14, 0.9)
    L = cut(a, m, (820, 230, 1220, 690))
    plate = heal(a, m * (1 - poly(FINGERS, 0.5)), 5)
    hole = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(27))).astype(np.float32) / 255
    sky = np.concatenate([a[:, 272:], a[:, -272:]], 1)                                            # за уткой — то же окно правее
    plate += (sky - plate) * (blur(hole, 5) * np.clip((500 - np.mgrid[0:H, 0:W][0]) / 24, 0, 1) * (np.mgrid[0:H, 0:W][1] > 900))[..., None]
    fing = poly(FINGERS, 1.0)[..., None]
    face = Warp((280, 0, 940, 560), poly([(330, 20), (860, 20), (900, 260), (860, 420), (700, 510), (480, 480), (330, 330)], 40))
    plant = Limb(poly([(1650, 300), (1720, 240), (1850, 270), (1840, 460), (1660, 450)], 8), (1750, 560), (1750, 330), (0.1, 1.0), 30)
    Y, X = np.mgrid[230:690, 820:1220].astype(np.float32)
    lens = [(poly([(1028, 372), (1060, 364), (1092, 364), (1094, 390), (1082, 412), (1056, 418), (1036, 404)], 1.0)[230:690, 820:1220], 0.0), (poly([(1116, 366), (1140, 357), (1168, 356), (1168, 384), (1156, 400), (1134, 398), (1118, 386)], 1.0)[230:690, 820:1220], 0.12)]
    T = {k: S.t(k) for k in ("yours", "vacation", "tired", "onemore")}

    def frame(t, n):
        f = plate.copy()
        plant.draw(f, 1.2 * wob(t, 0.3))
        nod = 2.2 * ring(t - T["onemore"] + 0.05, 1.3, 1.6)
        face.apply(f, turn(640, 540, 1.1 * wob(t, 0.33) + nod))
        lay = L.copy()
        for msk, dl in lens:                                                                          # блик пробегает по тёмным очкам
            for t0 in (T["vacation"] + 0.15, T["onemore"] + 0.5):
                p = (t - t0 - dl) / 0.5
                if 0 < p < 1:
                    b = np.exp(-(((X - 1100) + 0.5 * (Y - 390) - mix(-110, 110, p)) / 12) ** 2) * msk
                    lay[..., :3] += (255 - lay[..., :3]) * (b * 0.85)[..., None]
        tired = smooth(T["tired"] - 0.05, T["tired"] + 0.7, t) * (1 - back(ramp(T["onemore"], T["onemore"] + 0.3, t), 2.2))
        dance = 3.2 * math.sin(2 * math.pi * 0.9 * t) * (1 - abs(tired))                              # пританцовывает; «устала» — сникла набок; «ещё один» — воспряла
        pop = hop(t - T["onemore"], 0.36, 12) if 0 < t - T["onemore"] < 0.36 else 0
        rot, s = dance - 11 * tired, 1 - 0.05 * tired + 0.012 * math.sin(2 * math.pi * 1.8 * t)
        stick(f, lay, 200, 430, 1020 - 14 * tired, 660 - pop, rot, 2 - s, s)
        f = f * (1 - fing) + a * fing
        k = t - T["vacation"] - 0.15
        glint(f, 1150 + 6 * math.sin(t), 366, 90, math.exp(-3.4 * max(k - 0.35, 0)) if k > 0.35 else 0, rot=0.3)
        return cam(f, 960 + 3 * wob(t, 0.15), 505, 1.2)
    return frame


CLIPS = {"final-{l}-quiet": quiet, "final-{l}-ours": ours, "final-{l}-safe": safe, "final-{l}-vacation": vacation}
