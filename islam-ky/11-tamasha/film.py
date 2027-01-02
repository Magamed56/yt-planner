"""«Шутка»: Тим висит на яблоне, но сегодня он уже три раза обманул. В конце за спиной правда телёнок."""
import math

import kit as K
import numpy as np
from kit import bump, ramp, sway, zone

import tools as U

TAIL = 1.1
TITLE = None
CAPS = {
    1: ["*Жардам* бергиле!", "Бул *тамаша эмес!*"],
    2: ["Бүгүн Тим *үч жолу*\\Nалдады.", "Эми ага\\N*ким ишенет?*"],
    3: ["Пайгамбарыбыз\\NМухаммад,", "саллаллаху алейхи\\Nва саллам, айткан:", "элди *күлдүрүш* үчүн", "*калп* сүйлөгөн\\Nадамга", "*кайгы болсун.*", "Муну *үч жолу*\\Nкайталаган."],
    4: ["Анда *такыр*\\Nтамашалабайлыбы?"],
    5: ["*Тамашала.*", "Бирок *калп кошпой.*"],
    6: ["Тим, артыңда\\N*музоо* турат."],
    7: ["Ха-ха!", "*Жакшы тамаша!*"],
    8: ["Мен *чын* айттым."],
}
PLATE = [(3, 5, 3, None)]
swing = lambda t: math.sin(2 * math.pi * t / 2.3)      # noqa: E731
LEAVES = [(dict(boxes=[(0, 0, 1080, 300)], blur=60), 2.6, 70, 1.7)]


# сцена tree
TREE = dict(name="tree", at=0, pic="ta1-tree", alt="ta1b-wait", cam=[(540, 1020, 1.02), (540, 1120, 1.16)], shake=1.6,
            faces=[dict(who="second", head=(540, 1370, 245, 250), neck=(540, 1120), live=0.9, lean=lambda t, s: 1.6 * swing(t - 0.25),
                        mouth=dict(open="pic", a=[(498, 1221), (586, 1221), (542, 1231), (542, 1229), (542, 1213), (540, 1134)], b=[(485, 1200), (601, 1200), (543, 1238), (543, 1178), (543, 1164), (540, 1119)],
                                   area=[(462, 1252), (624, 1252), (626, 1190), (596, 1118), (486, 1118), (458, 1190)], soft=6))],
            use=dict(polys=[[(462, 1252), (624, 1252), (626, 1190), (596, 1118), (486, 1118), (458, 1190)]], blur=6),
            swap=[dict(zone=dict(ellipses=[(481, 1326, 46, 44), (602, 1322, 46, 44)], blur=4), at=lambda s: s.ev(1, 2, -0.35), back=lambda s: s.ev(1, 2, -0.02), len=0.07),
                  dict(zone=dict(ellipses=[(481, 1326, 46, 44), (602, 1322, 46, 44)], blur=4), at=lambda s: s.ev(1, "end", 0.04), len=0.07)],
            bones={"hang": (dict(polys=[[(330, 430), (720, 430), (760, 1000), (900, 1480), (930, 1720), (150, 1720), (180, 1480), (320, 1000)]], blur=60), (500, 330), lambda t, s: dict(rot=1.5 * swing(t))),
                   "foot": (dict(ellipses=[(650, 130, 75, 130)], blur=22), (640, 300), lambda t, s: dict(rot=3.0 * sway(t, 3, 0.9))),
                   "armL": (dict(polys=[[(170, 1250), (330, 1250), (330, 1720), (150, 1720)]], blur=26), (290, 1100), lambda t, s: dict(rot=4.0 * sway(t, 4, 0.8))),
                   "armR": (dict(polys=[[(770, 1250), (920, 1250), (940, 1720), (770, 1720)]], blur=26), (800, 1100), lambda t, s: dict(rot=4.0 * sway(t, 9, 0.85)))},
            wind=LEAVES, post=lambda f, t, c, s: U.leaf(U.leaf(f, c, t, 0.3, 260, 380, seed=2), c, t, 1.5, 820, 330, seed=5))


# сцена ladder
ARDI = dict(who="main", head=(745, 590, 210, 268), neck=(745, 875), body=(760, 1020, 200, 110), live=0.8,
            mouth=dict(open="alt", a=[(652, 774), (768, 757), (706, 779), (706, 780), (706, 791), (700, 850)], b=[(660, 782), (764, 767), (712, 775), (715, 796), (715, 804), (700, 852)]))
LADDER = dict(name="ladder", at=(2, 0, -0.16), pic="ta2-ladder", alt="ta2b-talk", cam=[(520, 850, 1.10), (560, 820, 1.18)],
              faces=[dict(ARDI, nod=lambda s: [(s.ev(2, 2, 0.1), 0.6), (s.ev(2, 7, 0.1), 0.8)], lean=lambda t, s: 1.6 * ramp(t, s.ev(2, 5), s.ev(2, 7)))],
              bones={"hang": (dict(polys=[[(90, 330), (400, 330), (420, 900), (90, 900)]], blur=40), (250, 320), lambda t, s: dict(rot=2.6 * swing(t + 0.4)))},
              wind=LEAVES)


# сцена orchard
ORCH = [(dict(boxes=[(0, 0, 1080, 420)], blur=70), 3.0, 80, 1.5), (dict(ellipses=[(170, 690, 190, 140), (1000, 700, 110, 120)], blur=40), 3.0, 60, 1.7), (dict(boxes=[(0, 1620, 1080, 1920)], blur=60), 2.6, 55, 1.9)]
GLOW = [(1000, 820, 620, 420, 0.09, (1.0, 0.80, 0.48))]
ORCHARD = dict(name="orchard", at=(3, 0, -0.34), pic="ta3-orchard", into=9, cam=[(540, 1000, 1.05), (540, 900, 1.13)], shake=0.6, wind=ORCH, lamp=GLOW,
               rays=(K.Rays((1180, 360), angle=146, spread=26, length=1700, seed=5), 0.10), dust=(100, 500, 1050, 1750, 40, 0.24))


# сцена apples
APPLES = dict(name="apples", at=(3, 6, -0.10), pic="ta3-orchard", into=8, cam=[(600, 690, 1.34), (540, 610, 1.30)], shake=0.6, wind=ORCH, lamp=GLOW,
              rays=(K.Rays((1180, 360), angle=146, spread=26, length=1700, seed=5), 0.10), dust=(100, 300, 1050, 1300, 34, 0.24),
              post=lambda f, t, c, s: U.leaf(f, c, t, 1.2, 620, 260, seed=3, color=(120, 140, 60)))


# сцена thrice
THRICE = dict(name="thrice", at=(3, 11, -0.12), pic="ta3-orchard", into=8, cam=[(430, 1150, 1.30), (520, 1060, 1.20)], shake=0.6, wind=ORCH, lamp=GLOW,
              rays=(K.Rays((1180, 360), angle=146, spread=26, length=1700, seed=5), 0.10), dust=(100, 500, 1050, 1750, 40, 0.24))


# сцена leaves
TIM = dict(who="second", head=(510, 560, 345, 345), neck=(530, 890), body=(530, 1060, 270, 120), live=0.8)
LEAF = dict(name="leaves", at=(4, 0, -0.34), pic="ta4-leaves", alt="ta5-calf", cam=[(520, 900, 1.06), (520, 860, 1.14)],
            faces=[dict(TIM, mouth=dict(open="solo", b=[(510, 779), (613, 770), (560, 757), (564, 780), (560, 796), (555, 861)]), lids=[(467, 612, 54, 46), (632, 603, 52, 46)], blink=[0.35, 1.55],
                        lean=lambda t, s: 2.4 * ramp(t, 0.3, 1.3))], wind=LEAVES,
            post=lambda f, t, c, s: U.leaf(f, c, t, 0.15, 640, 330, seed=4))


# сцена advice
ADVICE = dict(name="advice", at=(5, 0, -0.14), pic="ta2-ladder", alt="ta2b-talk", cam=[(745, 745, 1.60), (745, 730, 1.68)],
              faces=[dict(ARDI, nod=lambda s: [(s.ev(5, 0, 0.15), 1.0), (s.ev(5, 3, 0.1), 0.6)], lean=lambda t, s: -1.6 * ramp(t, s.ev(5, 1), s.ev(5, 3)))], wind=LEAVES)


# сцена calf
def calf(s):
    s.calf = U.cut(s.alt, U.HERE / "11-tamasha/frames/ta5-mask.png")
    s.end = U.layer(s.alt, s.pic, zone(polys=[[(655, 770), (790, 760), (800, 700), (1080, 690), (1080, 1920), (890, 1920), (870, 1650), (908, 1560), (905, 1450), (870, 1330), (845, 1160), (830, 1060), (790, 985), (760, 900), (655, 885)]], blur=2))


def peek(im, t, s):
    a = s.ev(6, 1, 0.05)
    k = ramp(t, a, a + 0.60)
    if k >= 1:
        return U.settle(im, s.calf, s.end, t, a + 0.60)
    return U.put(im, s.calf, 430 * (1 - k), 7 * math.sin(3 * math.pi * k) * (1 - k)) if k > 0 else im


CALF = dict(name="calf", at=(6, 0, -0.20), pic="ta4-leaves", alt="ta5-calf", init=calf, pre=peek,
            path=[(-0.5, (440, 740, 1.52)), (lambda s: s.ev(6, 1, -0.10), (440, 735, 1.56)), (lambda s: s.ev(6, 1, 0.50), (560, 880, 1.07)), (lambda s: s.sec + 0.4, (565, 885, 1.10))],
            faces=[dict(TIM, who=None, mouth=dict(open="solo", b=[(510, 779), (613, 770), (560, 757), (564, 780), (560, 796), (555, 861)]), lids=[(467, 612, 54, 46), (632, 603, 52, 46)], blink=[0.35])], wind=LEAVES)


# сцена laugh
LAUGH = dict(name="laugh", at=(7, 0, -0.12), pic="ta5-calf", cam=[(550, 890, 1.06), (575, 880, 1.16)],
             faces=[dict(TIM, mouth=dict(open="solo", b=[(482, 746), (637, 733), (560, 741), (562, 785), (560, 799), (555, 864)]), loud=1.1,
                         lean=lambda t, s: -2.5 * ramp(t, 0.0, 0.3) + 1.6 * math.sin(2 * math.pi * 4.2 * t) * (1 - ramp(t, 0.5, 1.1)))],
             bones={"calf": (dict(ellipses=[(925, 930, 150, 215)], blur=34), (1000, 1160), lambda t, s: dict(rot=-3.5 * ramp(t, 0.8, 1.9) + 1.5 * sway(t, 5, 1.7), dx=-12 * ramp(t, 0.8, 1.9))),
                    "ear": (dict(ellipses=[(725, 820, 70, 60)], blur=16), (790, 830), lambda t, s: dict(rot=7 * bump(t, 0.5, 0.08, 0.16) + 7 * bump(t, 1.3, 0.08, 0.16)))}, wind=LEAVES)


# сцена lick
def up_down(t):
    return math.sin(2 * math.pi * (t - 0.05) / 0.62)


LICK = dict(name="lick", at=(8, 0, -0.30), pic="ta6-lick", cam=[(590, 850, 1.14), (600, 830, 1.26)],
            faces=[dict(TIM, who=None, lean=lambda t, s: -2.2 * ramp(t, 0.0, 0.25) - 0.9 * up_down(t))],
            bones={"calf": (dict(ellipses=[(870, 830, 250, 230)], blur=40), (1010, 1000), lambda t, s: dict(rot=2.6 * up_down(t), dy=-9 * up_down(t))),
                   "tongue": (dict(ellipses=[(665, 830, 62, 62)], blur=16), (740, 850), lambda t, s: dict(rot=9 * up_down(t), dy=-10 * up_down(t)))}, wind=LEAVES)


# сцена конец
SHOTS = [TREE, LADDER, ORCHARD, APPLES, THRICE, LEAF, ADVICE, CALF, LAUGH, LICK]


def SOUND(s):
    s.bed("orchard", ["tree", "lick"])
    for k in range(3):
        s.put(0.25 + 1.15 * k, s.creak(0.55, 190 + 30 * (k % 2)), -33)
    s.put(s.at("tree", 0.1), s.rustle(0.5, 1800, 8000), -31)
    s.put(s.at("ladder", 0.1), s.thud(160, 0.04), -32)
    s.put(s.at("leaves", 0.05), s.rustle(0.45, 1800, 8000), -32)
    for k in range(3):
        s.put(s.w(6, 1, 0.1 + 0.17 * k), s.step(0.5), -30)
    for k in range(3):
        s.put(s.at("lick", 0.02 + 0.62 * k), s.lick(), -24)
