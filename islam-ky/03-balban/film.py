"""«Силач»: кто настоящий силач? Сок на рисунке — и самая трудная борьба: с самим собой."""
import numpy as np
from PIL import Image, ImageFilter

import kit as K
from kit import FPS, bump, ramp, sway, zone

import tools as U

TAIL = 1.2
TITLE = None
CAPS = {
    1: ["Арди, чыныгы\\N*балбан ким?*", "*Мен!*"],
    2: ["Ой… Тим,", "*кечирчи…*"],
    3: ["Менин…", "*сүрөтүм!*", "*Үч күн* тарткам!"],
    4: ["Тим, чыныгы *күрөш*", "азыр *башталды.*"],
    5: ["Пайгамбарыбыз\\NМухаммад,", "саллаллаху алейхи\\Nва саллам, айткан:", "*күчтүү* адам", "башкаларды *жыккан*\\Nэмес,", "*ачууланганда*", "*өзүн кармай*\\Nалган адам."],
    6: ["Дагы үйрөткөн:", "ачууң келсе *отур,*", "өтпөсө *жат.*"],
    7: ["*Эмне* кылып\\Nжатасың?"],
    8: ["*Күрөшүп* жатам."],
    9: ["*Ким менен?*"],
    10: ["*Өзүм* менен.", "*Жеңип* калдым\\Nокшойт."],
}
PLATE = [(5, 5, 6, None)]


# сцена strong
def lift(t, s):
    return bump(t, s.ev(1, 2, 0.1), 0.2, 0.5) + 1.4 * bump(t, s.ev(1, 4, 0.06), 0.14, 0.7)


STRONG = dict(name="strong", at=0, pic="ba1-melons", cam=[(520, 930, 1.04), (470, 830, 1.20)],
              faces=[dict(who="second", head=(410, 620, 185, 165), neck=(410, 815), body=(440, 950, 150, 110), nod=lambda s: [(s.ev(1, 2, 0.1), 0.6), (s.ev(1, 4, 0.05), -1.4)],
                          mouth=dict(open="solo", b=[(410, 739), (497, 733), (452, 735), (455, 762), (456, 772), (455, 806)])),
                     dict(who=None, head=(895, 950, 115, 125), neck=(895, 1070), body=(900, 1180, 110, 90))],
              bones={"left": (dict(polys=[[(0, 560), (230, 560), (230, 800), (160, 960), (60, 960), (0, 800)]], blur=34), (200, 940), lambda t, s: dict(rot=3.2 * sway(t, 4, 1.2) + 4 * lift(t, s), dy=-24 * lift(t, s))),
                     "right": (dict(polys=[[(620, 540), (850, 540), (850, 760), (780, 940), (660, 940), (620, 780)]], blur=34), (690, 930), lambda t, s: dict(rot=3.2 * sway(t, 7, 1.1) - 4 * lift(t, s), dy=-24 * lift(t, s)))},
              wind=[(dict(polys=[[(740, 450), (880, 450), (880, 860), (740, 860)]], blur=34), 3.0, 80, 1.3)], dust=(500, 400, 1060, 1500, 20, 0.18))


# сцена spill
def splash(f, t, c, s):
    r = np.random.default_rng(21)
    grow = ramp(t, 0.25, 1.9)                                  # лужа сока расползается по рисунку
    for x, y, rx, ry, d in ((420, 1455, 150, 52, 0.0), (300, 1490, 120, 40, 0.15), (520, 1500, 110, 36, 0.3)):
        g = ramp(t, 0.2 + d, 1.9)
        if g > 0:
            sx, sy = (float(v) for v in c.to(x, y))
            f = U.dab(f, sx, sy, rx * c.z * (0.35 + 0.65 * g), ry * c.z * (0.35 + 0.65 * g), (206, 62, 74), 0.42 * grow)
    for _ in range(22):
        vx, vy, t0, size = r.uniform(-330, 120), r.uniform(-620, -160), r.uniform(-0.05, 0.25), r.uniform(4, 9)
        u = t - t0
        y = 1090 + vy * u + 1500 * u * u
        if 0 < u and y < 1480:
            sx, sy = (float(v) for v in c.to(255 + vx * u, y))
            f = U.dab(f, sx, sy, size * c.z, size * 1.2 * c.z, (216, 66, 80), 0.9)
    return f


SPILL = dict(name="spill", at=(2, 0, -0.20), pic="ba2-spill", cam=[(560, 980, 1.05), (600, 930, 1.17)], post=splash,
             faces=[dict(who="sister", head=(720, 650, 270, 300), neck=(690, 960), body=(700, 1130, 200, 120), nod=lambda s: [(0.12, -1.2), (s.ev(2, 2, 0.2), 0.9)], lean=lambda t, s: -2.0 * ramp(t, s.ev(2, 1), s.ev(2, 2)),
                         mouth=dict(open="solo", b=[(602, 884), (697, 886), (645, 861), (648, 902), (649, 916), (650, 958)]))],
             bones={"glass": (dict(polys=[[(200, 1040), (480, 1040), (480, 1440), (260, 1440)]], blur=26), (360, 1430), lambda t, s: dict(rot=-5.0 * bump(t, 0.10, 0.14, 0.5) + 1.2 * np.sin(2 * np.pi * 3 * t) * np.exp(-2.2 * t)))},
             wind=[(dict(ellipses=[(385, 1230, 90, 60)], blur=22), 4.0, 40, 6.0), (dict(polys=[[(260, 0), (640, 0), (640, 640), (300, 640)]], blur=40), 2.6, 90, 1.2)])


# сцена angry
def tremble(t, k=1.0):
    return k * np.sin(2 * np.pi * 9.5 * t) * (0.7 + 0.3 * np.sin(2 * np.pi * 1.7 * t))


def red(f, t, c, s):
    gx, gy = (float(v) for v in c.to(550, 740))
    return K.warm(f, K.halo(gx, gy, 330 * c.z, 260 * c.z), 0.16 * ramp(t, 0.1, 2.2), (1.0, 0.30, 0.22))


ANGRY = dict(name="angry", at=(3, 0, -0.18), pic="ba3-angry", alt="ba3b-talk", cam=[(550, 920, 1.0), (550, 840, 1.13)], shake=2.2, post=red,
             faces=[dict(who="second", head=(550, 620, 400, 390), neck=(560, 1010), body=(560, 1180, 260, 130), nod=lambda s: [(s.ev(3, 0, 0.1), 0.6), (s.ev(3, 1, 0.1), 1.2), (s.ev(3, 4, 0.08), 1.0)], lean=lambda t, s: 1.6 * ramp(t, s.ev(3, 1), s.ev(3, 2)),
                         mouth=dict(open="alt", a=[(487, 889), (622, 888), (554, 877), (554, 881), (554, 894), (555, 1018)], b=[(483, 911), (622, 912), (552, 879), (552, 921), (552, 942), (555, 1028)]))],
             bones={"fistL": (dict(ellipses=[(300, 1260, 120, 130)], blur=34), (250, 1440), lambda t, s: dict(dx=tremble(t, 2.6), dy=tremble(t + 0.03, 2.2) - 14 * bump(t, s.ev(3, 1, 0.1), 0.1, 0.3) - 14 * bump(t, s.ev(3, 4, 0.05), 0.1, 0.3))),
                    "fistR": (dict(ellipses=[(800, 1260, 120, 130)], blur=34), (850, 1440), lambda t, s: dict(dx=tremble(t + 0.05, 2.6), dy=tremble(t + 0.08, 2.2) - 14 * bump(t, s.ev(3, 1, 0.1), 0.1, 0.3) - 14 * bump(t, s.ev(3, 4, 0.05), 0.1, 0.3)))})


# сцена fist
def knot(k0, k1=None):
    return {"fist": (dict(ellipses=[(640, 1050, 260, 230)], blur=50), (540, 700), lambda t, s: dict(dx=tremble(t, 2.4) * (k0 if k1 is None else k0 + (k1 - k0) * ramp(t, 0.5, s.sec)), dy=tremble(t + 0.04, 1.8) * (k0 if k1 is None else k0 + (k1 - k0) * ramp(t, 0.5, s.sec)))),
            "arm": (dict(polys=[[(260, 100), (560, 200), (780, 860), (440, 900)]], blur=60), (380, 60), lambda t, s: dict(dy=-3 * K.breath(t, 2.0)))}


FIST = dict(name="fist", at=(4, 0, -0.20), pic="ba4-fist", cam=[(560, 940, 1.06), (610, 1010, 1.24)], bones=knot(1.0))


# сцена calm
CURT = [(dict(polys=[[(560, 60), (960, 60), (960, 600), (560, 600)]], blur=50), 4.0, 90, 1.2)]
CALM = dict(name="calm", at=(5, 0, -0.32), pic="ba4-fist", into=9, cam=[(655, 760, 1.32), (640, 760, 1.26)], shake=0.6, bones=knot(0.5, 0.25), wind=CURT, dust=(450, 100, 1050, 900, 40, 0.28), lamp=[(980, 200, 420, 500, 0.12, (1.0, 0.90, 0.70))])


# сцена open
OPEN = dict(name="open", at=(5, 7, -0.14), pic="ba4-fist", alt="ba4b-open", into=8, cam=[(600, 960, 1.14), (600, 1010, 1.24)], shake=0.8, bones=knot(0.8, 0.0), wind=CURT,
            swap=[dict(zone=dict(polys=[[(330, 760), (900, 760), (980, 1000), (980, 1400), (330, 1400)]], blur=26), at=lambda s: s.ev(5, 11, 0.02), len=0.34)], dust=(450, 100, 1050, 900, 30, 0.24))


# сцена sit
SIT = dict(name="sit", at=(6, 0, -0.18), pic="ba4b-open", cam=[(600, 1020, 1.26), (560, 940, 1.08)], shake=0.8, wind=CURT, dust=(450, 100, 1050, 900, 30, 0.24),
           bones={"hand": (dict(ellipses=[(650, 1060, 260, 200)], blur=50), (540, 760), lambda t, s: dict(rot=0.9 * sway(t, 3, 2.6), dy=-4 * K.breath(t, 3.2))), "arm": (dict(polys=[[(260, 100), (560, 200), (780, 860), (440, 900)]], blur=60), (380, 60), lambda t, s: dict(dy=-3 * K.breath(t, 3.0)))})


# сцена down
TIM5 = dict(who=None, head=(780, 480, 185, 190), neck=(790, 670), body=(790, 850, 170, 120))
DOWN = dict(name="down", at=(6, 5, -0.12), pic="ba5-lie", cam=[(560, 960, 1.16), (560, 940, 1.05)], shake=0.8, faces=[dict(TIM5)])


# сцена beside
def sister(s):
    s.girl = U.cut(s.alt, U.HERE / "03-balban/frames/ba5b-mask.png")
    s.end = U.layer(s.alt, s.pic, zone(polys=[[(0, 330), (520, 330), (530, 1000), (560, 1560), (440, 1760), (60, 1760), (0, 1500)]], blur=3))
    s.shade = s.girl.getchannel("a").filter(ImageFilter.GaussianBlur(26)).point(lambda v: int(v * 0.42))


def slide(im, t, s):
    a = s.ev(7, 0, -0.25)
    k = ramp(t, a, a + 0.55)
    if k <= 0:
        return im
    if k < 1:
        im.paste((0, 0, 0), (0, 0), s.shade.transform(s.shade.size, Image.AFFINE, (1, 0, 1120 * (1 - k) - 44, 0, 1, -28)))
        return U.put(im, s.girl, -560 * (1 - k), -8 * abs(np.sin(2 * np.pi * k)) * (1 - k))
    return U.settle(im, s.girl, s.end, t, a + 0.55)


def murmur(t, s):
    return float(s.T.mouth["second"][s.f0 + int(round(t * FPS))])


BESIDE = dict(name="beside", at=(7, 0, -0.45), pic="ba5-lie", alt="ba5b-together", init=sister, pre=slide, shake=0.8,
              path=[(-0.5, (560, 900, 1.06)), (lambda s: s.ev(8, 0, -0.30), (540, 860, 1.14)), (lambda s: s.ev(8, 0, 0.15), (700, 720, 1.42)), (lambda s: s.ev(9, 0, -0.25), (705, 715, 1.45)), (lambda s: s.ev(9, 0, 0.15), (540, 800, 1.18)), (lambda s: s.sec + 0.3, (540, 790, 1.20))],
              faces=[dict(TIM5, nod=lambda s: [(s.ev(8, 0, 0.1), 0.6)], lean=lambda t, s: -1.8 * ramp(t, s.ev(7, 1), s.ev(7, 2)))],
              swap=[dict(zone=dict(polys=[[(690, 480), (880, 480), (880, 570), (690, 570)]], blur=9), at=lambda s: s.ev(7, 1, -0.1), len=0.08)],
              bones={"lips": (dict(ellipses=[(800, 614, 42, 22)], blur=10), (800, 595), lambda t, s: dict(dy=5.0 * murmur(t, s), rot=5 * murmur(t, s))),
                     "girl": (dict(ellipses=[(310, 560, 180, 170)], blur=40), (330, 740), lambda t, s: dict(rot=1.4 * sway(t, 5, 1.9) + 2.4 * ramp(t, s.ev(9, 0, -0.1), s.ev(9, 0, 0.3)))),
                     "say": (dict(ellipses=[(342, 660, 44, 26)], blur=11), (342, 640), lambda t, s: dict(dy=5.0 * float(s.T.mouth["sister"][s.f0 + int(round(t * FPS))])))})


# сцена won
WON = dict(name="won", at=(10, 0, -0.18), pic="ba6-dry", alt="ba6b-talk", cam=[(560, 960, 1.05), (590, 940, 1.16)],
           use=dict(polys=[[(240, 1246), (352, 1240), (356, 1272), (328, 1300), (290, 1302), (246, 1284)]], blur=6),
           faces=[dict(who="second", head=(820, 1080, 200, 190), neck=(840, 1290), body=(850, 1440, 160, 110), nod=lambda s: [(s.ev(10, 0, 0.1), 0.9), (s.ev(10, 2, 0.1), 1.2)], lean=lambda t, s: -2.2 * ramp(t, s.ev(10, 2), s.ev(10, 3)),
                       mouth=dict(open="alt", a=[(746, 1178), (864, 1180), (800, 1192), (800, 1194), (800, 1205), (800, 1264)], b=[(758, 1188), (856, 1190), (802, 1190), (802, 1213), (802, 1224), (802, 1274)])),
                  dict(who=None, head=(250, 1150, 190, 190), neck=(250, 1340), body=(250, 1500, 150, 110), nod=lambda s: [(s.ev(10, 2, 0.3), 0.9)])],
           swap=[dict(zone=dict(polys=[[(236, 1238), (358, 1232), (362, 1276), (330, 1308), (286, 1310), (242, 1290)]], blur=8), at=-1.0, len=0.1)],
           bones={"picture": (dict(polys=[[(270, 380), (810, 380), (820, 800), (270, 800)]], blur=14), (545, 340), lambda t, s: dict(rot=1.5 * sway(t, 4, 1.5), dy=2 * sway(t, 5, 1.1)))},
           wind=[(dict(polys=[[(270, 620), (810, 620), (820, 810), (270, 810)]], blur=40), 3.0, 90, 1.9), (dict(ellipses=[(520, 1100, 180, 120), (420, 860, 120, 60)], blur=50), 2.0, 60, 1.5)], dust=(300, 400, 900, 1500, 22, 0.20), lamp=[(560, 620, 420, 600, 0.08, (1.0, 0.94, 0.78))])


# сцена конец
SHOTS = [STRONG, SPILL, ANGRY, FIST, CALM, OPEN, SIT, DOWN, BESIDE, WON]


def SOUND(s):
    s.bed("room", ["strong", "won"], 2)
    s.put(s.w(1, 4, 0.0), s.whoosh(0.35), -31)
    s.put(s.at("spill", 0.02), s.clink(1900), -27)
    s.put(s.at("spill", 0.06), s.splash(0.7), -27)
    for k in range(3):
        s.put(s.at("spill", 1.1 + 0.33 * k), s.drip(760 + 60 * k), -33)
    s.put(s.at("fist", 0.1), s.creak(0.5, 130), -38)
    s.put(s.w(5, 11, 0.05), s.rustle(0.4, 500, 2600), -36)
    s.put(s.at("down", 0.05), s.thud(80, 0.08), -28)
    s.put(s.w(7, 0, -0.25), s.rustle(0.55, 500, 3200), -29)
    s.put(s.at("won", 0.05), s.rustle(0.5, 2200, 8500), -36)
