"""Серия 7 «Тфү-тфү», полная история: синий велосипед Арди → внутри колет → колесо спустило → признание → баракат всем, даже самсе."""
import numpy as np

import kit as K
import tools
from kit import bump, ramp, sway

TAIL = 1.3
TITLE = None
O, D = "../../08-koz/frames/", "../../10-duba/frames/"
CAPS = {
    1: ["*Тим!*", "Чоң атам *эски*\\Nвелосипедин", "*оңдоп берди!*"],
    2: ["Арди,", "*велосипедиң*\\Nкандай сонун!", "*Тфү-тфү-тфү!*"],
    3: ["Мен *өзүм* Ардиге\\Nтилегем…", "Анан *эмнеге*", "*ичим күйүп*\\Nжатат?"],
    4: ["*Ой!*", "*Дөңгөлөктүн* жели\\Nчыгып кетти!"],
    5: ["*Менден улам*\\Nболдубу?.."],
    6: ["*Арди…*", "мен сага *ичи*\\N*тардык* кылдым."],
    7: ["Мына, *себеби*\\Nмында.", "*Мык!*"],
    8: ["Пайгамбарыбыз\\NМухаммад,", "саллаллаху алейхи\\Nва саллам, үйрөткөн:", "бир *тууганыңдан*", "өзүңө *жаккан*\\Nнерсени көрсөң,", "ага *береке тиле.*"],
    9: ["Мисалы:", "«Аллах *береке*\\Nберсин!»"],
    10: ["Аллах *береке*\\Nберсин!"],
    11: ["*Өзүм* оңдойм!"],
    12: ["Аллах *береке*\\Nберсин!", "*Велосипедиңе* да!", "*Мышыкка* да!", "*Самсаңа* да…"],
    13: ["Мэ, ал.", "*Жарымы сага.*"],
    14: ["Аллах *береке*\\Nберсин!"],
}
PLATE = [(8, 5, 8, None)]
LEAVES = [(dict(boxes=[(220, 0, 1080, 430)], blur=70), 2.8, 66, 1.7)]
GRASS = (dict(boxes=[(0, 1700, 1080, 1920)], blur=60), 2.0, 46, 2.1)
TFU = [2.97, 3.34, 3.72]                                  # три «тфү» по огибающей голоса: секунды от начала файла реплики + 0.12


# сцена gift
def beam(pic, alt, ep):
    """Арди у велосипеда: закрытая улыбка — с крыльца."""
    return tools.adopt(pic, K.load(ep.parent / "10-duba/frames/du1-porch.png"), (729, 876), (884, 904), 29, 22, 0.62, 2, blur=4)


GIFT = dict(name="gift", at=0, pic="tf1-ata", alt="tf2-sting", paint=beam, use=dict(ellipses=[(884, 904, 31, 24)], blur=4), path=[(0, (760, 940, 1.46)), (lambda s: s.ev(1, 1, -0.1), (740, 950, 1.42)), (lambda s: s.ev(1, 3), (560, 1020, 1.10)), (lambda s: s.sec, (545, 1010, 1.03))],
            faces=[dict(who="main", head=(890, 790, 130, 160), neck=(905, 940), body=(930, 1100, 110, 120), live=1.1, nod=lambda s: [(s.ev(1, 0, 0.05), 1.0), (s.ev(1, 5, 0.1), 0.9)],
                        mouth=dict(open="pic", soft=3, a=[(860, 894), (911, 892), (884, 898), (884, 900), (884, 906), (894, 937)], b=[(859, 891), (909, 890), (884, 896), (884, 912), (886, 918), (895, 939)])),
                   dict(who=None, head=(320, 740, 120, 130), neck=(310, 870), body=(260, 1080, 150, 170), lean=lambda t, s: 2.4 * ramp(t, s.ev(1, 1), s.ev(1, 2, 0.3)), nod=lambda s: [(s.ev(1, 6, 0.1), 0.7)])],
            bones={"pat": (dict(polys=[[(330, 1000), (450, 1040), (600, 1130), (590, 1210), (470, 1200), (340, 1100)]], blur=34), (390, 1010), lambda t, s: dict(dy=-7 * bump(t, s.ev(1, 4, 0.1), 0.12, 0.25) - 7 * bump(t, s.ev(1, 5, 0.1), 0.12, 0.25)))},
            wind=[(dict(boxes=[(0, 0, 1080, 560)], blur=70), 2.8, 66, 1.7), GRASS])


# сцена bike
def spray(f, t, c, s):
    r = np.random.default_rng(8)
    for a in s.tfu:
        for _ in range(7):
            vx, vy, size = r.uniform(260, 620), r.uniform(-150, 60), r.uniform(2.2, 4.0)
            u = t - a - 0.05 - r.uniform(0, 0.05)
            if 0 < u < 0.42:
                x, y = (float(v) for v in c.to(372 + vx * u, 956 + vy * u + 420 * u * u))
                f = tools.dab(f, x, y, size * c.z, size * c.z, (240, 246, 252), 0.85 * (1 - u / 0.42))
    return f


def tfu(s, i):
    return s.ev(2, 0, -0.07) - 0.12 + TFU[i]


def when(s):
    s.tfu = [tfu(s, i) for i in range(3)]


def grin(pic, ep):
    """Тим у велосипеда: закрытая улыбка — от миски мышонка («Мышык»)."""
    return tools.adopt(pic, K.load(ep.parent / "09-myshyk/frames/my6-feed.png"), (498, 966), (352, 944), 60, 32, 0.84, -5.0, blur=5)


FACE1 = dict(polys=[[(262, 836), (425, 836), (430, 920), (404, 984), (340, 996), (286, 960), (262, 900)]], blur=10)
BIKE = dict(name="bike", at=(2, 0, -0.34), pic=O + "ko1-bike", alt=O + "ko1b-tfu", shut=grin, cam=[(520, 950, 1.03), (440, 920, 1.24)], init=when, post=spray,
            faces=[dict(who="second", head=(320, 780, 185, 175), neck=(330, 985), body=(240, 1110, 130, 140), nod=lambda s: [(s.ev(2, 1, 0.1), 0.8), (s.ev(2, 3, 0.05), 0.8), *[(tfu(s, i) + 0.02, 1.5) for i in range(3)]],
                        mouth=dict(open="pic", soft=4, a=[(312, 928), (386, 945), (354, 949), (354, 950), (352, 957), (346, 989)], b=[(313, 930), (391, 939), (354, 936), (350, 957), (348, 966), (346, 993)])),
                   dict(who=None, head=(820, 560, 180, 215), neck=(820, 765), body=(815, 900, 120, 90), lean=lambda t, s: -2.6 * ramp(t, tfu(s, 0) + 0.1, tfu(s, 0) + 0.45))],
            swap=[*[dict(zone=FACE1, at=lambda s, i=i: tfu(s, i) - 0.04, back=lambda s, i=i: tfu(s, i) + 0.17, len=0.05, over=True) for i in range(3)],
                  dict(zone=dict(polys=[[(696, 590), (900, 590), (900, 700), (850, 768), (760, 768), (712, 700)]], blur=12), at=lambda s: tfu(s, 0) + 0.12, len=0.10, over=True)],
            bones={"bell": (dict(ellipses=[(760, 1060, 40, 34)], blur=12), (760, 1090), lambda t, s: dict(rot=3 * bump(t, tfu(s, 1), 0.05, 0.2)))}, wind=LEAVES)


# сцена alone
def burn(f, t, c, s):
    """«Внутри колет»: под жилетом вспыхивает и сжимается тёплое пятно, в такт сердцу."""
    x, y = (float(v) for v in c.to(385, 1170))
    k = s.hot * (0.5 + 0.7 * (bump(t % 0.92, 0.10, 0.07, 0.10) + 0.7 * bump(t % 0.92, 0.34, 0.07, 0.14))) * ramp(t, 0.0, 0.5)
    return K.warm(f, K.halo(x, y, 135 * c.z, 150 * c.z), 0.75 * k, (1.0, 0.44, 0.22))


TIM2 = dict(who="second", head=(415, 660, 275, 270), neck=(420, 950), body=(390, 1180, 260, 190))
SAD = dict(open="alt", soft=5, a=[(401, 944), (484, 943), (445, 937), (445, 939), (445, 952), (440, 1003)], b=[(396, 939), (481, 940), (440, 922), (438, 940), (438, 950), (436, 998)])
LAUGH = {"far": (dict(head=(925, 800, 72, 95)), (925, 920), lambda t, s: dict(rot=3.0 * np.sin(2 * np.pi * 1.5 * t), dy=-5 * abs(np.sin(2 * np.pi * 1.5 * t)))),
         "arm": (dict(polys=[[(690, 1060), (840, 1000), (860, 1060), (720, 1150)]], blur=24), (860, 1020), lambda t, s: dict(dy=-7 * bump(t % 1.3, 0.4, 0.1, 0.2)))}
YARD = [(dict(boxes=[(100, 0, 1080, 380)], blur=70), 2.8, 66, 1.7), GRASS]


def sting(name, at, cam, hot, **kw):
    return dict(name=name, at=at, pic="tf2-sting", alt="tf2b-talk", bones=LAUGH, wind=YARD, init=lambda s: setattr(s, "hot", hot), post=burn, **(dict(cam=cam) if len(cam[0]) == 3 else dict(path=cam)), **kw)


ALONE = sting("alone", (2, "end", 0.12), [(560, 940, 1.06), (520, 880, 1.16)], 0.45, faces=[dict(TIM2, lean=lambda t, s: -2.2 * ramp(t, 0.1, 0.9))])


# сцена asked
def memory(f, t, cam, s):
    """Воспоминание: края светлеют, как в тёплой дымке."""
    return f + (np.array((255, 226, 190), np.float32) - f) * s.edge


def edge(s):
    Y, X = np.mgrid[0:1920, 0:1080].astype(np.float32)
    s.edge = (0.62 * np.clip(np.hypot((X - 540) / 640, (Y - 900) / 1080) - 0.62, 0, 1) ** 1.2 * 1.6).clip(0, 0.7)[..., None]


ASKED = dict(name="asked", at=(3, 0, -0.16), pic=D + "du6-tim", into=8, cam=[(520, 940, 1.04), (520, 890, 1.15)], shake=0.8, init=edge, post=memory,
             faces=[dict(who=None, head=(510, 660, 395, 385), neck=(510, 1030), body=(510, 1160, 300, 120), live=0.6, lean=lambda t, s: 1.6 * sway(t, 3, 2.0))],
             bones={"palms": (dict(ellipses=[(520, 1340, 290, 180)], blur=60), (520, 1520), lambda t, s: dict(dy=-7 * K.breath(t, 2.2)))}, dust=(150, 300, 1050, 1700, 30, 0.24))


# сцена burns
BURNS = sting("burns", (3, 4, -0.18), [(0, (500, 900, 1.24)), (lambda s: s.ev(3, 6), (470, 900, 1.36)), (lambda s: s.sec, (455, 930, 1.48))], 1.0, into=8,
              faces=[dict(TIM2, mouth=SAD, lean=lambda t, s: -2.0 * ramp(t, s.ev(3, 4), s.ev(3, 5)) + 2.6 * ramp(t, s.ev(3, 7), s.ev(3, 8)), nod=lambda s: [(s.ev(3, 6, 0.1), 0.7)])])


# сцена flat
def hiss(f, t, c, s):
    """Из шины бьёт воздух: пыль летит от места прокола."""
    r = np.random.default_rng(5)
    for _ in range(46):
        a, sp, size, lag = r.uniform(-0.55, 0.12), r.uniform(240, 620), r.uniform(5, 15), r.uniform(0, 1.5)
        u = t - 0.12 - lag
        if 0 < u < 0.55:
            x, y = (float(v) for v in c.to(760 + sp * u * np.cos(a), 1560 + sp * u * np.sin(a)))
            f = tools.dab(f, x, y, size * c.z * (1 + 2.2 * u), size * c.z * (1 + 2.0 * u), (226, 206, 178), 0.30 * (1 - u / 0.55))
    return f


def sink(t, s):
    return ramp(t, 0.15, 1.35)


FLAT = dict(name="flat", at=(3, "end", 0.26), pic="tf3-flat", cam=[(560, 1000, 1.05), (560, 1250, 1.30)], post=hiss, shake=1.2,
            bones={"bike": (dict(polys=[[(60, 0), (1080, 0), (1080, 1100), (960, 1400), (820, 1560), (560, 1560), (200, 1450), (100, 1000), (160, 420)]], blur=80), (540, 900), lambda t, s: dict(dy=-26 * (1 - sink(t, s)))),
                   "apple": (dict(ellipses=[(905, 1685, 125, 120)], blur=18), (905, 1790), lambda t, s: dict(rot=5.0 * bump(t, 1.15, 0.12, 0.5)))}, wind=[GRASS, (dict(boxes=[(280, 130, 780, 300)], blur=50), 2.4, 60, 1.7)])


# сцена oh
OH = dict(name="oh", at=(4, 0, -0.20), pic=O + "ko1b-tfu", cam=[(782, 760, 1.70), (782, 730, 1.82)],
          faces=[dict(who="main", head=(820, 560, 180, 215), neck=(820, 765), body=(815, 900, 120, 90), live=1.2, nod=lambda s: [(s.ev(4, 0, 0.05), 1.3)], lean=lambda t, s: -3.0 * ramp(t, s.ev(4, 0), s.ev(4, 0, 0.35)),
                      mouth=dict(open="solo", soft=4, b=[(781, 728), (822, 725), (800, 717), (801, 731), (801, 738), (800, 764)]))], wind=LEAVES)


# сцена tire
TIRE = dict(name="tire", at=(4, 1, 0.34), pic="tf3-flat", cam=[(560, 1280, 1.34), (600, 1400, 1.62)], shake=1.2,
            bones={"bike": (dict(polys=[[(60, 0), (1080, 0), (1080, 1100), (960, 1400), (820, 1560), (560, 1560), (200, 1450), (100, 1000), (160, 420)]], blur=80), (540, 900), lambda t, s: dict(dy=5 * bump(t, 0.5, 0.15, 0.3) + 5 * bump(t, 1.1, 0.15, 0.3)))}, wind=[GRASS])


# сцена hide
def pout(pic, ep):
    """Тим за яблоней: закрытый грустный рот — с порезанным пальцем."""
    return tools.adopt(pic, K.load(ep / "frames/tf2-sting.png"), (442, 940), (607, 944), 70, 34, 1.20, -12.0, blur=6)


HIDE = dict(name="hide", at=(4, "end", 0.20), pic="tf4-hide", shut=pout, path=[(0, (640, 940, 1.10)), (lambda s: s.ev(5, 0, -0.1), (600, 900, 1.22)), (lambda s: s.sec, (580, 870, 1.36))],
            faces=[dict(who="second", head=(510, 660, 255, 270), neck=(620, 950), body=(600, 1150, 150, 150), lean=lambda t, s: 3.0 * (1 - ramp(t, 0.1, 0.7)) - 2.2 * ramp(t, s.ev(5, "end", 0.2), s.ev(5, "end", 0.9)), nod=lambda s: [(s.ev(5, 2, 0.1), 0.6)],
                        mouth=dict(open="pic", soft=5, a=[(559, 959), (657, 935), (607, 940), (607, 941), (609, 952), (621, 1002)], b=[(557, 956), (656, 931), (606, 932), (608, 944), (610, 954), (622, 1006)]))],
            bones={"fingers": (dict(ellipses=[(745, 1230, 90, 110)], blur=24), (690, 1330), lambda t, s: dict(rot=-2.6 * bump(t, s.ev(5, 0, 0.1), 0.15, 0.5)))},
            wind=[(dict(boxes=[(0, 0, 420, 420)], blur=60), 3.0, 60, 1.7), GRASS])


# сцена confess
CONFESS = sting("confess", (6, 0, -0.50), [(0, (462, 800, 1.86)), (lambda s: s.sec, (455, 790, 2.02))], 0.0, into=7,
                faces=[dict(TIM2, mouth=SAD, lean=lambda t, s: 2.4 * ramp(t, s.ev(6, 0), s.ev(6, 1)) - 1.4 * ramp(t, s.ev(6, 5), s.ev(6, "end")), nod=lambda s: [(s.ev(6, 3, 0.1), 0.6), (s.ev(6, 5, 0.1), 0.8)])])


# сцена nail
def lips(pic, alt, ep):
    """У Тима рот закрыт (со второй картинки), у Арди — открыт только на второй."""
    a = pic.copy()
    a.paste(alt.crop((250, 560, 560, 960)), (250, 560))
    return tools.adopt(a, alt, (752, 967), (752, 962), 40, 24)


TIM5 = dict(who=None, grab=1.3, head=(820, 800, 190, 195), neck=(830, 990), body=(830, 1120, 150, 110))
ARDI5 = dict(who="main", head=(400, 720, 170, 190), neck=(340, 900), body=(330, 1000, 150, 100),
             mouth=dict(open="alt", soft=4, a=[(336, 806), (419, 832), (378, 827), (378, 830), (380, 843), (384, 880)], b=[(337, 826), (412, 845), (374, 838), (380, 855), (384, 867), (378, 897)]))
NAILB = {"nail": (dict(polys=[[(480, 850), (620, 850), (620, 1100), (480, 1100)]], blur=30), (560, 1100), lambda t, s: dict(rot=3.0 * bump(t, s.ev(7, 0, 0.1), 0.2, 0.7) + 5.0 * bump(t, s.ev(7, 3, 0.05), 0.12, 0.6), dy=-22 * bump(t, s.ev(7, 3, 0.05), 0.14, 0.8))),
         "wheel": (dict(ellipses=[(360, 1440, 300, 320)], blur=20), (360, 1440), lambda t, s: dict(rot=1.2 * sway(t, 4, 1.4)))}
CROUCH = dict(pic="tf5-nail", alt="tf5b-talk", paint=lips, use=dict(ellipses=[(752, 962, 42, 26)], blur=5), wind=[*YARD])
NAIL = dict(CROUCH, name="nail", at=(7, 0, -0.44), path=[(0, (540, 960, 1.02)), (lambda s: s.ev(7, 2), (520, 920, 1.20)), (lambda s: s.ev(7, 3, 0.15), (550, 930, 1.62)), (lambda s: s.sec, (550, 920, 1.70))],
            faces=[dict(ARDI5, nod=lambda s: [(s.ev(7, 0, 0.1), 0.8), (s.ev(7, 3, 0.05), 1.1)]), dict(TIM5, lean=lambda t, s: 2.4 * ramp(t, s.ev(7, 0), s.ev(7, 1)))], bones=NAILB)


# сцена teach
TEACH = dict(CROUCH, name="teach", at=(8, 0, -0.36), into=6, cam=[(470, 900, 1.30), (430, 850, 1.50)],
             faces=[dict(ARDI5, lean=lambda t, s: 1.4 * sway(t, 9, 2.4), nod=lambda s: [(s.ev(8, 0, 0.2), 0.6), (s.ev(8, 6, 0.1), 0.7)]), dict(TIM5, lean=lambda t, s: -1.6 * ramp(t, 0.5, 1.6))], bones={"wheel": NAILB["wheel"]})


# сцена yard
GARDEN = [(dict(boxes=[(0, 0, 1080, 520)], blur=70), 3.0, 76, 1.6), (dict(boxes=[(0, 1640, 1080, 1920)], blur=60), 2.6, 50, 1.9), (dict(ellipses=[(330, 690, 150, 120)], blur=40), 2.2, 50, 1.7)]
SUN = dict(rays=(K.Rays((1180, -120), angle=132, spread=34, length=1900, seed=4), 0.10), dust=(80, 500, 1050, 1750, 36, 0.24), wind=GARDEN, shake=0.6, pic=O + "ko4-yard")
SPOT = dict(SUN, name="yard", at=(8, 7, -0.12), into=8, cam=[(560, 930, 1.03), (690, 1230, 1.36)], post=lambda f, t, c, s: tools.leaf(f, c, t, 0.3, 420, 480, seed=3), lamp=[(722, 975, 60, 40, 0.35, (1.0, 1.0, 0.92))])


# сцена blessing
BLESS = dict(SUN, name="blessing", at=(8, 13, -0.12), into=8, cam=[(600, 1010, 1.24), (580, 790, 1.24)], post=lambda f, t, c, s: tools.leaf(f, c, t, 0.1, 520, 430, seed=6))


# сцена say
SAY = dict(CROUCH, name="say", at=(9, 0, -0.18), into=6, cam=[(440, 860, 1.46), (420, 830, 1.60)],
           faces=[dict(ARDI5, nod=lambda s: [(s.ev(9, 0, 0.1), 0.6), (s.ev(9, 1, 0.15), 1.1)], lean=lambda t, s: 2.0 * ramp(t, s.ev(9, 1, -0.1), s.ev(9, 2))), TIM5], bones={"wheel": NAILB["wheel"]})


# сцена mean
MEAN = dict(name="mean", at=(10, 0, -0.30), pic=O + "ko3-ask", alt=O + "ko3b-blink", cam=[(580, 900, 1.02), (590, 850, 1.16)],
            use=dict(polys=[[(530, 944), (735, 932), (748, 972), (704, 1006), (640, 1022), (566, 1008), (524, 986)]], blur=8),
            faces=[dict(who="second", head=(580, 680, 410, 400), neck=(610, 1090), body=(620, 1300, 300, 140), live=0.9, nod=lambda s: [(s.ev(10, 1, 0.1), 0.9), (s.ev(11, 0, 0.08), 1.3)], lean=lambda t, s: 2.0 * ramp(t, s.ev(10, 0), s.ev(10, 1)) - 3.0 * ramp(t, s.ev(11, 0, -0.1), s.ev(11, 1)),
                        mouth=dict(open="pic", a=[(550, 965), (714, 955), (636, 958), (636, 962), (636, 980), (648, 1090)], b=[(553, 975), (717, 957), (640, 958), (640, 985), (640, 1000), (648, 1094)]),
                        lids=[(503, 771, 74, 66), (717, 747, 68, 64)], blink=lambda s: [s.ev(10, 1, -0.05), s.ev(10, "end", 0.15)])], wind=[(dict(boxes=[(560, 0, 1080, 330)], blur=70), 2.8, 66, 1.7)])


# сцена pump
def push(t):
    """Ход насоса: быстро вниз, медленнее вверх. 1 — внизу."""
    u = (t * 1.55) % 1.0
    return ramp(u, 0.0, 0.34) - ramp(u, 0.42, 0.98)


PUMP = dict(name="pump", at=(11, "end", 0.06), pic="tf6-patch", cam=[(560, 1000, 1.04), (600, 980, 1.16)],
            bones={"trunk": (dict(polys=[[(380, 200), (1080, 200), (1080, 1190), (560, 1190), (420, 1100)]], blur=80), (760, 1300), lambda t, s: dict(dy=-14 + 34 * push(t), rot=-1.6 * push(t))),
                   "head": (dict(head=(660, 620, 165, 165)), (720, 790), lambda t, s: dict(rot=-2.6 * push(t))),
                   "tire": (dict(polys=[[(60, 1120), (540, 1120), (560, 1640), (330, 1640), (120, 1600)]], blur=60), (330, 1760), lambda t, s: dict(dy=-10 * ramp(t, 0.2, s.sec) - 3 * push(t))),
                   "hose": (dict(polys=[[(540, 1400), (620, 1440), (610, 1700), (560, 1700)]], blur=14), (620, 1720), lambda t, s: dict(dx=-5 * push(t)))}, wind=[*YARD])


# сцена wish
def arms(t, s):
    return bump(t, s.ev(12, 0, 0.1), 0.2, 0.8) + bump(t, s.ev(12, 3, 0.15), 0.2, 0.7) + bump(t, s.ev(12, 5, 0.1), 0.2, 0.6)


WISH = dict(name="wish", at=(12, 0, -0.26), pic=O + "ko5-wish", alt=O + "ko5b-smile", cam=[(540, 950, 1.04), (470, 890, 1.16)],
            use=dict(polys=[[(470, 742), (616, 738), (618, 775), (588, 806), (545, 816), (502, 806), (474, 776)]], blur=7),
            faces=[dict(who="second", head=(530, 600, 230, 225), neck=(540, 850), body=(540, 1000, 180, 110), nod=lambda s: [(s.ev(12, 1, 0.1), 0.7), (s.ev(12, 4, 0.05), 1.0), (s.ev(12, 6, 0.05), 1.0)], lean=lambda t, s: 2.6 * bump(t, s.ev(12, 3, 0.1), 0.25, 0.7) - 3.4 * ramp(t, s.ev(12, 5, -0.05), s.ev(12, 5, 0.3)),
                        mouth=dict(open="pic", a=[(488, 752), (604, 745), (544, 762), (544, 765), (544, 776), (545, 831)], b=[(494, 758), (601, 755), (545, 757), (545, 789), (545, 801), (545, 834)]))],
            bones={"armL": (dict(polys=[[(60, 1110), (300, 1040), (330, 1150), (170, 1320), (60, 1330)]], blur=36), (370, 980), lambda t, s: dict(rot=3.6 * arms(t, s))),
                   "armR": (dict(polys=[[(1010, 1110), (770, 1040), (740, 1150), (900, 1320), (1010, 1320)]], blur=36), (700, 980), lambda t, s: dict(rot=-3.6 * arms(t - 0.04, s))),
                   "cat": (dict(ellipses=[(172, 712, 60, 66)], blur=18), (165, 790), lambda t, s: dict(rot=7 * ramp(t, s.ev(12, 5, 0.1), s.ev(12, 5, 0.35)) + 1.5 * sway(t, 4, 1.8), dy=-3 * bump(t, s.ev(12, 5, 0.2), 0.1, 0.3))),
                   "tail": (dict(ellipses=[(110, 900, 50, 50)], blur=16), (150, 880), lambda t, s: dict(rot=8 * sway(t, 6, 0.9)))}, wind=LEAVES)


# сцена samsa
SAMSA = dict(name="samsa", at=(12, 7, -0.14), pic=O + "ko6-samsa", alt=O + "ko6b-gulp", cam=[(520, 1030, 1.10), (480, 1010, 1.20)],
             use=dict(polys=[[(288, 992), (372, 990), (376, 1020), (350, 1040), (310, 1040), (288, 1022)]], blur=6),
             faces=[dict(who="second", head=(310, 830, 245, 235), neck=(330, 1075), body=(260, 1260, 190, 120), grab=0.84, live=0.7, lean=lambda t, s: 2.4 * ramp(t, 0.0, 0.4),
                         mouth=dict(open="pic", a=[(300, 1006), (354, 1003), (330, 1003), (330, 1005), (330, 1014), (328, 1066)], b=[(305, 1020), (358, 1009), (335, 1006), (335, 1020), (335, 1031), (330, 1071)])),
                    dict(who=None, head=(885, 760, 220, 300), neck=(880, 1020), body=(880, 1200, 170, 110), nod=[])],
             bones={"gulp": (dict(ellipses=[(300, 1092, 44, 30)], blur=14), (300, 1120), lambda t, s: dict(dy=-9 * bump(t, s.ev(12, "end", 0.10), 0.10, 0.16) + 7 * bump(t, s.ev(12, "end", 0.30), 0.08, 0.2))),
                    "samsa": (dict(polys=[[(560, 1010), (745, 1010), (800, 1080), (840, 1320), (560, 1320)]], blur=18), (900, 1280), lambda t, s: dict(rot=2.0 * ramp(t, 0.3, 1.1) + 0.5 * sway(t, 4, 2)))}, wind=LEAVES)


# сцена half
HALF = dict(name="half", at=(13, 0, -0.18), pic=O + "ko7-half", alt=O + "ko7b-talk", cam=[(540, 1000, 1.05), (520, 980, 1.17)],
            use=dict(polys=[[(216, 962), (366, 962), (366, 1000), (336, 1036), (300, 1046), (256, 1030), (222, 1000)]], blur=7),
            faces=[dict(who="second", head=(300, 820, 240, 235), neck=(300, 1065), body=(260, 1260, 180, 110), nod=lambda s: [(s.ev(13, 3, 0.25), 1.2), (s.ev(14, 1, 0.1), 0.9)], lean=lambda t, s: 2.2 * ramp(t, s.ev(14, 0, -0.1), s.ev(14, 0, 0.3)),
                        mouth=dict(open="pic", a=[(238, 976), (352, 978), (300, 990), (300, 993), (300, 1004), (298, 1056)], b=[(236, 978), (352, 980), (300, 985), (298, 1016), (298, 1028), (298, 1064)])),
                   dict(who="main", head=(850, 760, 220, 300), neck=(850, 1000), body=(860, 1180, 170, 110), nod=lambda s: [(s.ev(13, 0, 0.1), 0.8), (s.ev(13, 3, 0.1), 0.8)], lean=lambda t, s: -1.6 * ramp(t, s.ev(13, 2), s.ev(13, 3)),
                        mouth=dict(open="alt", a=[(736, 922), (838, 897), (782, 925), (782, 928), (782, 938), (790, 988)], b=[(742, 929), (835, 909), (786, 919), (790, 941), (790, 953), (792, 992)]))],
            bones={"give": (dict(polys=[[(400, 1090), (560, 1090), (640, 1230), (600, 1330), (420, 1300)]], blur=32), (690, 1230), lambda t, s: dict(dx=-16 * ramp(t, s.ev(13, 0, 0.05), s.ev(13, 0, 0.5)) + 4 * bump(t, s.ev(13, 3, 0.1), 0.15, 0.4), rot=1.6 * bump(t, s.ev(13, 1, 0.05), 0.15, 0.4))),
                   "own": (dict(polys=[[(680, 1180), (900, 1180), (900, 1400), (680, 1400)]], blur=34), (960, 1330), lambda t, s: dict(rot=0.8 * sway(t, 5, 2.1)))}, wind=LEAVES)


# сцена bell
def glint(f, t, c, s):
    """Дзынь: по крышке звонка пробегает блик."""
    x, y = (float(v) for v in c.to(560 + 190 * ramp(t, 0.35, 0.95), 640 + 50 * ramp(t, 0.35, 0.95)))
    k = bump(t, 0.62, 0.2, 0.3)
    return f + (np.array((255, 255, 250), np.float32) - f) * np.clip(K.halo(x, y, 90 * c.z, 120 * c.z) * 0.9 * k, 0, 0.85)[..., None]


BELL = dict(name="bell", at=(14, "end", 0.55), pic=O + "ko2-bell", into=6, cam=[(610, 880, 1.06), (630, 800, 1.26)], post=glint,
            lamp=[(610, 585, 130, 90, 0.30, (1.0, 1.0, 0.96)), (820, 1500, 120, 120, 0.16, (1.0, 1.0, 0.96))],
            bones={"dome": (dict(ellipses=[(640, 740, 270, 260)], blur=40), (600, 1040), lambda t, s: dict(rot=1.2 * np.sin(2 * np.pi * 11 * t) * np.exp(-max(t - 0.35, 0) * 4) * (t > 0.35), dy=2.0 * np.sin(2 * np.pi * 13 * t) * np.exp(-max(t - 0.35, 0) * 4) * (t > 0.35))),
                   "lever": (dict(ellipses=[(985, 800, 90, 60)], blur=18), (900, 830), lambda t, s: dict(rot=-9 * bump(t, 0.33, 0.08, 0.12)))})


# сцена конец
SHOTS = [GIFT, BIKE, ALONE, ASKED, BURNS, FLAT, OH, TIRE, HIDE, CONFESS, NAIL, TEACH, SPOT, BLESS, SAY, MEAN, PUMP, WISH, SAMSA, HALF, BELL]


def SOUND(s):
    s.bed("orchard", ["gift", "alone"])
    s.bed("room", ["asked"], 2)
    s.bed("orchard", ["burns", "bell"])
    a = s.at("flat", 0.10)                                    # шина выдыхает
    n = int(1.5 * 48000)
    x = np.arange(n) / 48000
    s.put(a, s.noise(1.5, 2600, 9500, -0.2) * np.clip(x / 0.02, 0, 1) * np.exp(-x / 0.75) * (0.8 + 0.2 * np.sin(2 * np.pi * 17 * x)), -24)
    for k in (0, 1):                                          # сердце колотится тише речи
        for d in (0.10, 0.34):
            s.put(s.at("alone", 0.92 * k + d), s.thud(58, 0.07), -28)
    s.put(s.at("hide", 0.10), s.rustle(0.4, 1500, 6500), -33)
    s.put(s.w(7, 3, 0.0), s.ping(2600), -33)
    s.put(s.w(8, 9, 0.1), s.rustle(0.6, 1800, 7500), -36)
    t = s.at("pump", 0.0)
    while t < s.spans["pump"][1] - 0.3:
        s.put(t, s.whoosh(0.30), -27)
        s.put(t + 0.24, s.thud(130, 0.04), -29)
        t += 1 / 1.55
    s.put(s.w(12, 7, 0.15), s.rustle(0.25, 1200, 5200), -36)
    s.put(s.w(13, 0, 0.0), s.rustle(0.4, 1500, 6500), -31)
    s.put(s.at("bell", 0.35), s.bell(), -22)
