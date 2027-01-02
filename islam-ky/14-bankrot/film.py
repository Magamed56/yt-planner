"""«Банкрот»: кто настоящий банкрот? Добрые дела уходят к тем, кого обидел. И чужая ручка в руке."""
import numpy as np
from PIL import Image

import kit as K
from kit import bump, ramp, sway, zone

import tools as U

TAIL = 1.1
TITLE = None
CAPS = {
    1: ["Арди, чыныгы\\N*банкрот ким?*", "*Акчасы жок* адамбы?"],
    2: ["Пайгамбарыбыз\\NМухаммад,", "саллаллаху алейхи\\Nва саллам, айткан:", "*банкрот* кыяматка", "*намазы, орозосу,*", "*зекети* менен\\Nкелген адам."],
    3: ["Бирок бирөөнү\\N*сөккөн,*", "бирөөгө *жалаа*\\Nжапкан,", "бирөөнүн *акысын*\\Nжеген.", "Анын *соопторун*", "*ошолорго* бөлүп\\Nберишет."],
    4: ["*Токто!*", "*Азаматтын калеми*\\Nменде калыптыр!"],
    5: ["Азамат «*меники*\\N*эмес*» дейт.", "Анда *кимдики?*"],
    6: ["*Меники.*"],
    7: ["*Кечирип кой!*"],
}
PLATE = [(2, 5, 3, None)]
CURT = [(dict(polys=[[(280, 120), (440, 120), (440, 720), (300, 720)]], blur=34), 3.0, 80, 1.3)]


# сцена purse
def coin(s):
    """Пуговицу, нарисованную в воздухе, убираем с картинки — она падает из копилки сама."""
    a = s.src.copy()
    m = Image.fromarray(K.u8(np.asarray(zone(ellipses=[(554, 1239, 25, 27)], blur=3), np.float32) * 255)).resize(a.size, Image.BILINEAR)
    side = Image.composite(a.transform(a.size, Image.AFFINE, (1, 0, 110, 0, 1, -6)), a, m)
    s.src = side
    box = (2 * 524, 2 * 1206, 2 * 584, 2 * 1272)
    cut = a.crop(box).convert("RGBA")
    w, h = cut.size
    Y, X = np.mgrid[0:h, 0:w]
    cut.putalpha(Image.fromarray(K.u8(255 * np.clip((1 - np.hypot((X - w / 2) / 42, (Y - h / 2) / 46)) * 14, 0, 1))))
    s.coin = cut


def fall(im, t, s):
    t0 = s.ev(1, 2, -0.15)                                     # выпадает на слове «банкрот», дважды подпрыгивает и ложится
    u = t - t0
    if u <= 0:
        return im
    g, y0, y1, e = 3000.0, 1150.0, 1296.0, 0.42
    d = np.sqrt(2 * (y1 - y0) / g)
    if u < d:
        y, lie = y0 + 0.5 * g * u * u, 0.0
    else:
        v, q, y = g * d * e, u - d, y1
        while v > 60:
            p = 2 * v / g
            if q < p:
                y = y1 - v * q + 0.5 * g * q * q
                break
            q, v = q - p, v * e
        lie = ramp(t, t0 + d, t0 + d + 0.35)
    w, h = s.coin.size
    flip = abs(np.cos(2 * np.pi * 3.2 * u)) * (1 - lie) + 0.30 * lie
    c = s.coin.resize((w, max(int(h * max(flip, 0.2)), 6)), Image.LANCZOS)
    im.paste(c.convert("RGB"), (int(2 * 556 - w / 2), int(2 * y - c.height / 2)), c.getchannel("A"))
    return im


PURSE = dict(name="purse", at=0, pic="bk1-purse", alt="bk1b-ask", init=coin, pre=fall, cam=[(560, 1020, 1.06), (480, 1000, 1.20)],
             faces=[dict(who="second", head=(240, 820, 190, 170), neck=(235, 990), body=(200, 1130, 130, 120), nod=lambda s: [(s.ev(1, 1, 0.1), 0.7), (s.ev(1, 4, 0.1), 0.7)], lean=lambda t, s: 2.0 * ramp(t, s.ev(1, 0), s.ev(1, 1)),
                         mouth=dict(open="alt", a=[(275, 974), (317, 974), (297, 970), (297, 974), (297, 982), (295, 1016)], b=[(264, 967), (319, 967), (293, 966), (294, 981), (294, 989), (294, 1019)])),
                    dict(who=None, head=(865, 830, 170, 190), neck=(865, 1020), body=(880, 1170, 130, 110), lean=lambda t, s: -2.0 * bump(t, s.ev(1, 2, 0.1), 0.2, 0.8))],
             bones={"pot": (dict(polys=[[(380, 930), (640, 930), (640, 1180), (400, 1200)]], blur=30), (300, 1090), lambda t, s: dict(rot=2.6 * np.sin(2 * np.pi * 5 * t) * (ramp(t, 0.15, 0.3) * (1 - ramp(t, 1.2, 1.5)))))},
             wind=CURT, dust=(50, 300, 700, 1300, 20, 0.18))


# сцена tell
TELL = dict(name="tell", at=(2, 0, -0.24), pic="bk7-tell", alt="bk7b-blink", cam=[(560, 940, 1.04), (590, 900, 1.16)], shake=0.8,
            use=dict(polys=[[(526, 730), (692, 722), (696, 770), (650, 806), (596, 812), (540, 790)]], blur=8),
            faces=[dict(who="main", head=(600, 530, 290, 330), neck=(600, 855), body=(640, 1060, 220, 130), live=0.7, nod=lambda s: [(s.ev(2, 0, 0.1), 0.6), (s.ev(2, 6, 0.1), 0.6)],
                        mouth=dict(open="pic", a=[(545, 757), (673, 741), (602, 760), (602, 763), (602, 777), (592, 842)], b=[(549, 761), (669, 745), (603, 753), (605, 778), (605, 793), (594, 848)]),
                        lids=[(506, 626, 62, 50), (680, 606, 60, 50)], blink=[0.9, 2.7])],
            bones={"hand": (dict(polys=[[(40, 930), (230, 930), (260, 1180), (150, 1240), (40, 1120)]], blur=34), (260, 1230), lambda t, s: dict(rot=3.0 * sway(t, 4, 1.9) + 3.0 * bump(t, s.ev(2, 6, 0.1), 0.25, 0.7)))}, wind=[(dict(boxes=[(170, 0, 380, 800)], blur=40), 2.6, 90, 1.2)], dust=(50, 300, 700, 1300, 20, 0.18))


# сцена jar
NIGHT = [(dict(ellipses=[(130, 1060, 130, 110)], blur=40), 1.6, 30, 1.2)]


def glow(words):
    def go(f, t, c, s):
        k = 0.06 + 0.30 * sum(bump(t, s.ev(2, w, 0.12), 0.18, 0.5) for w in words) + 0.03 * np.sin(2 * np.pi * 0.7 * t)
        gx, gy = (float(v) for v in c.to(540, 1290))
        return K.warm(f, K.halo(gx, gy, 400 * c.z, 400 * c.z), k, (1.0, 0.74, 0.34))
    return go


JAR = dict(name="jar", at=(2, 7, -0.14), pic="bk2-full", into=8, cam=[(540, 1080, 1.10), (545, 1180, 1.34)], shake=0.6, post=glow((9, 10, 11)), wind=NIGHT, dust=(250, 600, 900, 1500, 26, 0.26))


# сцена loss
def level(steps):
    """Бусины убывают: граница между «было» и «стало» опускается на каждом слове."""
    def init(s):
        s.low = s.alt.resize((2160, 3840), Image.LANCZOS)
        r = np.random.default_rng(31)
        s.fly = [(s.ev(*w) + r.uniform(-0.05, 0.50), r.uniform(-1, 1), r.uniform(0.75, 1.15), r.uniform(11, 17), r.uniform(0, 6)) for w, _, _ in steps for _ in range(11)]

    def pre(im, t, s):
        y = steps[0][1]
        for w, y0, y1 in steps:
            y += (y1 - y0) * ramp(t, s.ev(*w), s.ev(*w) + 0.65)
        edge = np.clip((2 * y - np.arange(1900, 3200)) / 46 + 0.5, 0, 1)
        m = np.repeat((edge * 255).astype(np.uint8)[:, None], 1240, 1)
        fade = np.clip(np.minimum(np.arange(1240), np.arange(1240)[::-1]) / 60, 0, 1)
        box = (460, 1900, 1700, 3200)
        im.paste(s.low.crop(box), box[:2], Image.fromarray((m * fade[None]).astype(np.uint8)))
        return im

    def post(f, t, c, s):
        for t0, side, v, size, ph in s.fly:                    # бусины вылетают из горлышка и улетают за кадр
            u = (t - t0) / 1.05
            if 0 < u < 1:
                x = 540 + side * (60 + 620 * u ** 1.6) + 30 * np.sin(5 * u + ph)
                y = 1180 - 470 * min(u / 0.28, 1) * v - 620 * max(u - 0.22, 0) * v
                gx, gy = (float(q) for q in c.to(x, y))
                r = size * c.z * (1 + 0.5 * u)
                a = min(u / 0.1, 1) * (1 - max(u - 0.7, 0) / 0.3)
                f = K.warm(f, K.halo(gx, gy, r * 4.2, r * 4.2), 0.34 * a, (1.0, 0.72, 0.30)) if 0 < gx < 1080 and 0 < gy < 1920 else f
                f = U.dab(f, gx, gy, r, r, (246, 158, 42), 0.95 * a)
                f = U.dab(f, gx - r * 0.3, gy - r * 0.35, r * 0.28, r * 0.24, (255, 244, 214), 0.9 * a)
        return f
    return dict(init=init, pre=pre, post=post)


LOSS = dict(name="loss", at=(3, 0, -0.20), pic="bk2-full", alt="bk2b-third", into=6, cam=[(540, 1120, 1.22), (540, 1060, 1.12)], shake=0.6, wind=NIGHT, **level([((3, 2, 0.05), 1020, 1120), ((3, 5, 0.05), 1120, 1230), ((3, 8, 0.05), 1230, 1400)]))


# сцена gone
GONE = dict(name="gone", at=(3, 9, -0.14), pic="bk2b-third", alt="bk3-empty", cam=[(540, 1060, 1.12), (540, 1150, 1.26)], shake=0.6, wind=NIGHT, **level([((3, 11, 0.0), 1270, 1420), ((3, 13, -0.05), 1420, 1580)]))


# сцена pen
PEN = dict(name="pen", at=(4, 0, -0.20), pic="bk4-pen", alt="bk4b-look", cam=[(550, 940, 1.05), (520, 880, 1.18)],
           use=dict(polys=[[(466, 812), (600, 812), (606, 856), (572, 886), (530, 892), (488, 886), (460, 856)]], blur=7),
           faces=[dict(who="second", head=(580, 610, 320, 300), neck=(570, 915), body=(570, 1100, 220, 120), nod=lambda s: [(s.ev(4, 0, 0.08), 1.4), (s.ev(4, 4, 0.1), 0.8)], lean=lambda t, s: -2.6 * ramp(t, s.ev(4, 1, -0.1), s.ev(4, 2)),
                       mouth=dict(open="pic", a=[(482, 839), (581, 842), (530, 834), (530, 838), (530, 850), (530, 924)], b=[(487, 849), (580, 851), (531, 830), (531, 852), (531, 869), (530, 930)]))],
           bones={"pen": (dict(polys=[[(120, 620), (310, 620), (330, 1140), (130, 1160)]], blur=36), (200, 1240), lambda t, s: dict(rot=4.5 * bump(t, s.ev(4, 2, 0.05), 0.18, 0.6) + 1.2 * sway(t, 5, 1.4), dy=-20 * ramp(t, 0.0, 0.25)))}, wind=[(dict(boxes=[(380, 0, 700, 300)], blur=40), 2.6, 90, 1.2)], dust=(50, 200, 900, 1300, 20, 0.18))


# сцена gate
GATE = dict(name="gate", at=(5, 0, -0.20), pic="bk5-gate", alt="bk5b-closed", cam=[(560, 940, 1.05), (520, 900, 1.17)],
            use=dict(polys=[[(290, 822), (394, 822), (396, 852), (370, 872), (316, 872), (290, 854)]], blur=6),
            faces=[dict(who="second", head=(290, 660, 250, 240), neck=(280, 905), body=(280, 1060, 180, 120), loud=1.25, nod=lambda s: [(s.ev(5, 1, 0.1), 0.8), (s.ev(5, 3, 0.05), 0.7)], lean=lambda t, s: 1.8 * ramp(t, 0.1, 0.9),
                        mouth=dict(open="pic", a=[(307, 843), (378, 842), (342, 834), (342, 842), (342, 852), (336, 903)], b=[(305, 847), (379, 847), (342, 833), (342, 850), (342, 862), (335, 907)])),
                   dict(who=None, head=(960, 730, 160, 230), neck=(970, 960), body=(980, 1150, 170, 140), nod=[], lean=lambda t, s: 2.6 * np.sin(2 * np.pi * 1.7 * t) * bump(t, s.ev(5, 1, 0.25), 0.3, 0.8))],
            bones={"no": (dict(polys=[[(680, 980), (800, 980), (840, 1180), (700, 1200)]], blur=24), (800, 1230), lambda t, s: dict(rot=8 * np.sin(2 * np.pi * 2.4 * t) * bump(t, s.ev(5, 1, 0.2), 0.3, 0.9) + 1.0 * sway(t, 3, 1.6))),
                   "pen": (dict(polys=[[(360, 960), (580, 940), (580, 1230), (380, 1270)]], blur=32), (300, 1200), lambda t, s: dict(rot=-3.0 * bump(t, s.ev(5, 1, 0.1), 0.2, 0.5) + 1.0 * sway(t, 5, 1.7)))},
            wind=[(dict(polys=[[(300, 60), (1080, 200), (1080, 300), (300, 160)]], blur=40), 3.0, 80, 1.3)], dust=(300, 800, 1000, 1800, 18, 0.16))


# сцена mine
MINE = dict(name="mine", at=(5, 4, -0.16), pic="bk6-mine", alt="bk6b-oh", path=[(-0.4, (480, 960, 1.14)), (lambda s: s.ev(6, 0, -0.30), (470, 950, 1.20)), (lambda s: s.ev(6, 0, 0.0), (700, 930, 1.34)), (lambda s: s.ev(7, 0, -0.30), (705, 925, 1.37)), (lambda s: s.ev(7, 0, 0.05), (540, 950, 1.12)), (lambda s: s.sec + 0.5, (540, 955, 1.06))],
            faces=[dict(who="second", head=(300, 680, 250, 235), neck=(310, 930), body=(250, 1080, 190, 120), nod=lambda s: [(s.ev(5, 5, 0.08), 0.8), (s.ev(7, 0, 0.1), 1.6)], lean=lambda t, s: 2.2 * ramp(t, s.ev(6, "end", 0.05), s.ev(6, "end", 0.3)),
                        mouth=dict(open="alt", a=[(325, 886), (387, 883), (360, 877), (360, 882), (360, 890), (350, 942)], b=[(319, 897), (386, 890), (356, 873), (353, 900), (353, 911), (350, 950)])),
                   dict(who="main", head=(800, 680, 230, 310), neck=(810, 930), body=(840, 1080, 190, 130), nod=lambda s: [(s.ev(6, 0, 0.1), 0.9), (s.ev(7, "end", 0.15), 0.8)], lean=lambda t, s: -2.0 * ramp(t, s.ev(6, 0, -0.4), s.ev(6, 0, -0.1)),
                        mouth=dict(open="alt", a=[(735, 877), (801, 873), (768, 871), (768, 876), (768, 886), (776, 938)], b=[(735, 880), (806, 873), (768, 868), (770, 886), (770, 896), (776, 943)]))],
            swap=[dict(zone=dict(polys=[[(200, 690), (480, 690), (480, 800), (400, 830), (240, 820)]], blur=10), at=lambda s: s.ev(6, 0, 0.16), len=0.10)],
            bones={"pen": (dict(polys=[[(360, 820), (600, 820), (600, 1150), (380, 1180)]], blur=34), (300, 1180), lambda t, s: dict(rot=2.6 * bump(t, s.ev(5, 5, 0.1), 0.2, 0.5) + 5.0 * bump(t, s.ev(7, 0, 0.1), 0.2, 0.7) + 1.0 * sway(t, 6, 1.6)))}, wind=[(dict(boxes=[(160, 0, 440, 400)], blur=40), 2.6, 90, 1.2)], dust=(50, 200, 900, 1300, 20, 0.18))


# сцена конец
SHOTS = [PURSE, TELL, JAR, LOSS, GONE, PEN, GATE, MINE]


def SOUND(s):
    s.bed("room", ["purse", "tell"], 2)
    s.bed("night", ["jar", "gone"], -4)
    s.bed("room", ["pen"], 2)
    s.bed("yard", ["gate"])
    s.bed("room", ["mine"], 2)
    for k in range(3):
        s.put(0.2 + 0.3 * k, s.rattle(0.2, 3, 2900), -35)
    s.put(s.w(1, 2, 0.16), s.rattle(0.55, 6, 3100), -27)
    for w in (9, 10, 11):
        s.put(s.w(2, w, 0.05), s.ping(1500 + 120 * (w - 9)), -35)
    for w, n in ((2, 4), (5, 4), (8, 5), (11, 4), (13, 5)):
        for k in range(n):
            s.put(s.w(3, w, 0.05 + 0.11 * k), s.ping(2100 - 90 * k), -35)
    s.put(s.at("pen", 0.05), s.rustle(0.3, 600, 3200), -32)
    s.put(s.at("gate", 0.02), s.creak(0.5, 190), -33)
