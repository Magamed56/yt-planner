"""«Верблюд»: уповай, но сначала привяжи. У Тима на велосипеде семь цепей — и ни одного ключа."""
import numpy as np

import kit as K
from kit import bump, ramp, sway

import tools as U

TAIL = 1.3
TITLE = None
CAPS = {
    1: ["Тим, *велосипедиңди*", "эмнеге\\N*байлаган жоксуң?*"],
    2: ["Мен Аллахка\\N*тобокел кылдым!*"],
    3: ["*Ой!*", "*Велосипедим!*", "*Токто!*"],
    4: ["Пайгамбарыбыз\\NМухаммаддан,", "саллаллаху алейхи\\Nва саллам,", "бир киши *сураган:*", "«Төөмдү *байлап*\\Nтобокел кылайынбы", "же *бош* коюппу?»"],
    5: ["Жооп мындай болгон:", "«*Байла,*", "*анан* тобокел кыл»."],
    6: ["*Байладым!*", "*Жети чынжыр* менен!"],
    7: ["*Ачкычы* кайда?"],
}
PLATE = [(4, 4, 5, None)]
TREES = [(dict(ellipses=[(1010, 200, 90, 300), (450, 480, 70, 120), (820, 480, 60, 120)], blur=40), 2.4, 64, 1.6), (dict(boxes=[(60, 560, 380, 660)], blur=24), 2.2, 50, 2.0)]


# сцена hill
TIM1 = dict(who="second", head=(275, 830, 165, 155), neck=(300, 985), body=(260, 1130, 120, 120),
            mouth=dict(open="pic", a=[(265, 905), (351, 901), (305, 915), (305, 917), (305, 926), (305, 961)], b=[(272, 909), (348, 910), (307, 912), (307, 926), (307, 934), (306, 963)]))
ARDI1 = dict(who="main", head=(860, 790, 150, 150), neck=(855, 940), body=(860, 1070, 120, 100),
             mouth=dict(open="alt", a=[(815, 897), (847, 898), (831, 892), (831, 896), (831, 903), (835, 929)], b=[(813, 891), (857, 889), (832, 888), (833, 905), (833, 912), (836, 931)]))
SMILE = dict(polys=[[(252, 888), (362, 886), (364, 916), (340, 940), (306, 944), (272, 938), (252, 914)]], blur=6)
HILL = dict(name="hill", at=0, pic="to1-hill", alt="to1b-talk", use=SMILE, cam=[(540, 960, 1.04), (600, 960, 1.18)],
            faces=[dict(TIM1, nod=lambda s: [(s.ev(1, 0, 0.15), 0.5)]), dict(ARDI1, nod=lambda s: [(s.ev(1, 1, 0.1), 0.7), (s.ev(1, 4, 0.05), 0.9)], lean=lambda t, s: -2.0 * ramp(t, s.ev(1, 2), s.ev(1, 3)))],
            bones={"point": (dict(polys=[[(560, 1100), (700, 1100), (720, 1190), (560, 1190)]], blur=22), (760, 1160), lambda t, s: dict(rot=5 * bump(t, s.ev(1, 1, 0.1), 0.2, 0.7) + 5 * bump(t, s.ev(1, 4, 0.1), 0.2, 0.5))),
                   "bike": (dict(polys=[[(380, 1060), (760, 1060), (760, 1540), (380, 1540)]], blur=40), (560, 1540), lambda t, s: dict(rot=-1.4 * ramp(t, 0.8, 2.6)))}, wind=TREES)


# сцена trust
TRUST = dict(name="trust", at=(2, 0, -0.18), pic="to1-hill", alt="to1b-talk", use=SMILE, cam=[(400, 900, 1.38), (360, 880, 1.50)],
             faces=[dict(TIM1, nod=lambda s: [(s.ev(2, 1, 0.1), 1.0), (s.ev(2, 3, 0.1), 1.0)], lean=lambda t, s: -2.6 * ramp(t, 0.0, 0.3)), dict(ARDI1, who=None, nod=[])],
             bones={"finger": (dict(ellipses=[(485, 960, 60, 110)], blur=20), (470, 1070), lambda t, s: dict(rot=6 * bump(t, s.ev(2, 1, 0.1), 0.14, 0.3) + 6 * bump(t, s.ev(2, 2, 0.1), 0.14, 0.3) + 6 * bump(t, s.ev(2, 3, 0.15), 0.14, 0.3))),
                    "bike": (dict(polys=[[(390, 1180), (780, 1060), (780, 1540), (390, 1540)]], blur=40), (560, 1540), lambda t, s: dict(dx=26 * ramp(t, s.ev(2, 3), s.sec + 0.3), rot=1.0 * ramp(t, s.ev(2, 3), s.sec)))}, wind=TREES)


# сцена roll
def puff(f, t, c, s):
    """Пыль из-под колёс."""
    r = np.random.default_rng(12)
    for k in range(20):
        t0 = -0.5 + 0.17 * k
        u = (t - t0) / 0.95
        if 0 < u < 1:
            x, y = (float(v) for v in c.to(640 + 70 * r.uniform(0, 1) + 120 * u, 1490 - 70 * u + r.uniform(-40, 30)))
            f = U.dab(f, x, y, (34 + 74 * u) * c.z, (22 + 46 * u) * c.z, (206, 184, 154), 0.26 * (1 - u) ** 1.3)
    return f


def dash(t):
    return np.sin(2 * np.pi * 2.9 * t)


ROLL = dict(name="roll", at=(3, 0, -0.16), pic="to2-roll", cam=[(600, 860, 1.20), (520, 1010, 1.04)], shake=6.0, post=puff,
            faces=[dict(who=None, head=(820, 710, 105, 105), neck=(830, 820), live=2.0)],
            bones={"run": (dict(polys=[[(620, 590), (1010, 590), (1030, 1120), (880, 1260), (740, 1250), (760, 1000), (620, 900)]], blur=40), (850, 1240), lambda t, s: dict(dy=-9 * abs(dash(t)), grow=0.055 * ramp(t, 0.0, s.sec), rot=1.6 * dash(t))),
                   "armL": (dict(ellipses=[(690, 840, 70, 50)], blur=20), (760, 860), lambda t, s: dict(rot=9 * dash(t + 0.1))),
                   "armR": (dict(ellipses=[(960, 820, 60, 50)], blur=20), (900, 850), lambda t, s: dict(rot=-9 * dash(t + 0.2))),
                   "foot": (dict(ellipses=[(970, 1040, 70, 80)], blur=22), (890, 1010), lambda t, s: dict(rot=10 * dash(t))),
                   "bike": (dict(polys=[[(180, 860), (620, 860), (720, 1120), (720, 1600), (420, 1790), (200, 1700)]], blur=44), (480, 1600), lambda t, s: dict(dy=5 * sway(t, 5, 0.22) + 26 * ramp(t, 0, s.sec), grow=0.09 * ramp(t, 0.0, s.sec), rot=1.3 * sway(t, 7, 0.5)))},
            wind=TREES[:1])


# сцена camel
CAMELB = {"head": (dict(polys=[[(180, 490), (490, 490), (500, 700), (420, 900), (300, 900), (180, 720)]], blur=46), (460, 980), lambda t, s: dict(rot=1.6 * sway(t, 3, 2.6) + 1.2 * ramp(t, 1.0, 2.0))),
          "chew": (dict(ellipses=[(255, 645, 62, 36)], blur=15), (320, 620), lambda t, s: dict(dx=5 * np.sin(2 * np.pi * 1.15 * t), dy=3 * np.sin(2 * np.pi * 2.3 * t + 0.6))),
          "ear": (dict(ellipses=[(455, 548, 32, 34)], blur=9), (432, 572), lambda t, s: dict(rot=14 * bump(t, 0.9, 0.07, 0.2) + 10 * bump(t, 2.6, 0.07, 0.2))),
          "belly": (dict(ellipses=[(740, 930, 210, 140)], blur=70), (740, 1100), lambda t, s: dict(dy=-4 * K.breath(t, 3.4))),
          "rope": (dict(polys=[[(250, 760), (330, 760), (320, 1560), (240, 1560)]], blur=16), (290, 700), lambda t, s: dict(rot=0.9 * sway(t, 6, 1.7)))}
PALM = [(dict(ellipses=[(985, 480, 110, 110)], blur=34), 4.0, 60, 1.9), (dict(ellipses=[(1000, 1740, 90, 110), (330, 1340, 60, 40)], blur=24), 3.0, 40, 2.2)]
CAMEL = dict(name="camel", at=(4, 0, -0.34), pic="to3-camel", into=9, cam=[(540, 920, 1.03), (530, 900, 1.14)], shake=0.6, bones=CAMELB, wind=PALM, dust=(50, 800, 1050, 1750, 36, 0.24), lamp=[(600, 250, 800, 600, 0.08, (1.0, 0.86, 0.58))])


# сцена loose
LOOSE = dict(name="loose", at=(4, 8, -0.12), pic="to3-camel", into=8, cam=[(470, 1220, 1.36), (410, 1420, 1.30)], shake=0.6, bones=CAMELB, wind=PALM, dust=(50, 800, 1050, 1750, 36, 0.24))


# сцена knot
KNOT = dict(name="knot", at=(5, 0, -0.30), pic="to4-knot", into=8, cam=[(500, 1060, 1.20), (440, 1030, 1.38)], shake=0.6,
            bones={"tail": (dict(polys=[[(290, 1180), (460, 1180), (440, 1680), (280, 1680)]], blur=22), (430, 1130), lambda t, s: dict(rot=2.2 * sway(t, 3, 1.6))),
                   "pull": (dict(polys=[[(560, 1040), (1080, 1180), (1080, 1340), (560, 1120)]], blur=22), (520, 1050), lambda t, s: dict(rot=-2.0 * bump(t, s.ev(5, 3, 0.1), 0.15, 0.5) + 0.6 * sway(t, 5, 1.3))),
                   "tie": (dict(ellipses=[(300, 990, 290, 150)], blur=40), (520, 1000), lambda t, s: dict(dx=-5 * bump(t, s.ev(5, 3, 0.1), 0.12, 0.5))),
                   "camel": (dict(polys=[[(830, 480), (1080, 480), (1080, 760), (900, 860), (820, 700)]], blur=46), (830, 900), lambda t, s: dict(rot=1.8 * sway(t, 7, 2.2)))},
            wind=[(dict(ellipses=[(990, 1680, 110, 110)], blur=30), 3.0, 44, 2.2)], dust=(450, 500, 1050, 1750, 30, 0.24))


# сцена chains
def grin(pic, alt, ep):
    """Открытая улыбка для хвастовства — с первой картинки: на паре к этой рот уже испуганный."""
    return U.graft(pic, K.load(ep / "frames/to1-hill.png"), (307, 918), (267, 897), 52, 24, 6)


CHAINS = dict(name="chains", at=(6, 0, -0.18), pic="to5-chains", paint=grin, cam=[(540, 1090, 1.05), (480, 1090, 1.16)],
              faces=[dict(who="second", head=(245, 810, 145, 140), neck=(265, 940), body=(260, 1100, 130, 120), nod=lambda s: [(s.ev(6, 0, 0.1), 1.2), (s.ev(6, 1, 0.1), 0.8)], lean=lambda t, s: -2.4 * ramp(t, 0.0, 0.3),
                          mouth=dict(open="alt", a=[(229, 891), (307, 884), (266, 895), (266, 897), (266, 906), (268, 939)], b=[(232, 888), (308, 889), (267, 891), (267, 905), (267, 913), (267, 942)])),
                     dict(who=None, head=(880, 790, 125, 145), neck=(880, 930), body=(880, 1060, 110, 90), nod=[])],
              bones={"chain": (dict(polys=[[(400, 1290), (760, 1270), (800, 1600), (420, 1620)]], blur=34), (560, 1320), lambda t, s: dict(rot=1.3 * bump(t, s.ev(6, 1, 0.12), 0.08, 0.35) * np.sin(2 * np.pi * 6 * t), dy=4 * bump(t, s.ev(6, 1, 0.12), 0.08, 0.35)))}, wind=TREES[:1])


# сцена key
GASP = dict(polys=[[(20, 660), (420, 660), (440, 1330), (20, 1330)]], blur=14)
KEY = dict(name="key", at=(7, 0, -0.16), pic="to5-chains", alt="to5b-key", path=[(-0.4, (560, 1040, 1.14)), (lambda s: s.ev(7, "end", 0.05), (560, 1030, 1.20)), (lambda s: s.ev(7, "end", 0.45), (385, 985, 1.42)), (lambda s: s.sec + 0.6, (380, 975, 1.50))],
           faces=[dict(who=None, head=(245, 810, 145, 140), neck=(265, 940), body=(260, 1100, 130, 120), nod=lambda s: [(s.ev(7, "end", 0.14), -1.6)], lean=lambda t, s: -2.0 + 3.6 * ramp(t, s.ev(7, "end", 0.10), s.ev(7, "end", 0.3))),
                  dict(who="main", head=(880, 790, 125, 145), neck=(880, 930), body=(880, 1060, 110, 90), nod=lambda s: [(s.ev(7, 0, 0.1), 0.9)],
                       mouth=dict(open="alt", a=[(834, 874), (892, 872), (860, 879), (860, 880), (860, 887), (864, 917)], b=[(842, 879), (888, 880), (862, 878), (862, 892), (862, 899), (864, 921)]))],
           swap=[dict(zone=GASP, at=lambda s: s.ev(7, "end", 0.12), len=0.12)],
           bones={"pat": (dict(ellipses=[(150, 1240, 60, 70), (420, 1240, 60, 70)], blur=22), (280, 1100), lambda t, s: dict(dy=9 * np.sin(2 * np.pi * 3.2 * t) * ramp(t, s.ev(7, "end", 0.35), s.ev(7, "end", 0.5))))}, wind=TREES[:1])


# сцена конец
SHOTS = [HILL, TRUST, ROLL, CAMEL, LOOSE, KNOT, CHAINS, KEY]


def SOUND(s):
    s.bed("yard", ["hill", "roll"])
    s.bed("desert", ["camel", "knot"])
    s.bed("yard", ["chains", "key"])
    s.put(s.w(2, 3, 0.1), s.rustle(0.5, 1500, 6000), -36)
    a, b = s.spans["roll"]
    s.put(a, s.noise(b - a, 250, 2600, -0.4) * s.slow(int((b - a) * 48000), 26, 0.25) * np.minimum(np.linspace(0, 6, int((b - a) * 48000)), 1), -31)
    for k in range(int((b - a) * 5.8)):
        s.put(a + 0.05 + k / 5.8, s.step(0.5), -31)
    s.put(s.at("roll", 1.2), s.bell(), -34)
    s.put(s.w(5, 3, 0.1), s.creak(0.35, 320), -30)
    for k, d in enumerate((0.05, 0.16, 0.24, 0.35, 0.47)):
        s.put(s.w(6, 1, d), s.clink(1500 + 260 * (k % 3)), -30)
    for k in range(4):
        s.put(s.w(7, "end", 0.40 + 0.16 * k), s.thud(150, 0.03), -32)
