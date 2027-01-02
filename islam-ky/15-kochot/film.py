"""«Саженец»: плоды только через пять лет — стоит ли сажать? И Тим ложится ждать яблоко."""
import numpy as np

import kit as K
from kit import bump, ramp, sway

import tools as U

TAIL = 1.3
TITLE = None
CAPS = {
    1: ["Арди, бул *көчөт*", "*беш жылдан* кийин\\Nгана мөмө берет.", "*Отургуздук* эмне,", "*отургузбадык* эмне?"],
    2: ["Пайгамбарыбыз\\NМухаммад,", "саллаллаху алейхи\\Nва саллам, айткан:", "*кыямат* болоюн\\Nдеп калса да,", "колуңда *көчөт* болсо,", "үлгүрсөң *отургуз.*"],
    3: ["*Ошондо да?!*", "Мөмөсүн *ким жейт?*"],
    4: ["Сен *отургуз.*", "Калганы *Аллахтан.*"],
    5: ["*Отургуздум!*", "*Алма* качан чыгат?"],
    6: ["*Беш жылдан* кийин."],
    7: ["Анда…", "*күтөм.*"],
}
PLATE = [(2, 5, 2, None)]


# сцена doubt
TIM1 = dict(who="second", head=(315, 640, 195, 190), neck=(300, 820), body=(310, 980, 140, 110),
            mouth=dict(open="alt", a=[(323, 760), (376, 750), (352, 747), (352, 751), (352, 760), (350, 799)], b=[(319, 756), (379, 747), (350, 742), (352, 761), (352, 770), (350, 801)]))
ARDI1 = dict(who=None, head=(870, 540, 170, 215), neck=(865, 740), body=(870, 900, 140, 100))
YARD = [(dict(ellipses=[(560, 660, 120, 90), (1040, 900, 60, 120)], blur=40), 2.4, 50, 1.8), (dict(boxes=[(440, 1080, 1080, 1260)], blur=40), 2.2, 44, 2.1)]
PLANT = dict(polys=[[(0, 620), (230, 620), (230, 960), (210, 1380), (60, 1380), (0, 960)]], blur=34)
DOUBT = dict(name="doubt", at=0, pic="kc1-doubt", alt="kc1b-talk", cam=[(500, 900, 1.03), (440, 860, 1.17)],
             faces=[dict(TIM1, lean=lambda t, s: -1.8 * bump(t, s.ev(1, 3, 0.1), 0.25, 0.9) + 2.2 * ramp(t, s.ev(1, 9), s.ev(1, 9, 0.4)), nod=lambda s: [(s.ev(1, 1, 0.1), 0.7)]), dict(ARDI1, nod=lambda s: [(s.ev(1, 7, 0.1), 0.6)])],
             bones={"plant": (PLANT, (140, 1060), lambda t, s: dict(rot=5.0 * bump(t, s.ev(1, 2, 0.08), 0.14, 0.4) - 3.0 * bump(t, s.ev(1, 2, 0.4), 0.14, 0.4) + 1.3 * sway(t, 4, 1.6))),
                    "palm": (dict(ellipses=[(570, 975, 95, 75)], blur=30), (450, 1000), lambda t, s: dict(dy=-16 * bump(t, s.ev(1, 10, 0.1), 0.15, 0.4) - 16 * bump(t, s.ev(1, 12, 0.1), 0.15, 0.4), rot=1.4 * sway(t, 9, 1.8)))},
             wind=YARD)


# сцена sky
def storm(t, s):
    return 0.5 + 1.1 * ramp(t, s.ev(2, 6), s.ev(2, 8))


SKY = dict(name="sky", at=(2, 0, -0.34), pic="kc2-sky", into=9, cam=[(540, 960, 1.03), (548, 1060, 1.22)], shake=0.8,
           bones={"tree": (dict(polys=[[(380, 1080), (720, 1080), (720, 1440), (590, 1600), (520, 1600), (380, 1440)]], blur=34), (550, 1600), lambda t, s: dict(rot=4.2 * storm(t, s) * sway(t, 4, 1.1))),
                  "cloudA": (dict(ellipses=[(300, 300, 520, 300)], blur=160), (300, 300), lambda t, s: dict(dx=5.0 * t)),
                  "cloudB": (dict(ellipses=[(880, 520, 420, 320)], blur=160), (880, 520), lambda t, s: dict(dx=-4.0 * t))},
           wind=[(dict(boxes=[(0, 1280, 1080, 1560), (0, 1740, 1080, 1920)], blur=50), 5.5, 52, 3.4), (dict(boxes=[(0, 1100, 1080, 1290)], blur=40), 2.4, 40, 3.0)],
           rays=(K.Rays((330, 330), angle=72, spread=40, length=1500, seed=7), 0.20), lamp=[(330, 420, 520, 520, 0.12, (1.0, 0.90, 0.70))], dust=(50, 900, 1050, 1750, 36, 0.24))


# сцена roots
def crumbs(f, t, c, s):
    """Крошки земли сыплются с корней."""
    r = np.random.default_rng(3)
    for k in range(13):
        t0, x, y = r.uniform(-0.2, s.sec - 0.3), r.uniform(430, 720), r.uniform(960, 1150)
        u = t - t0
        if 0 < u < 0.75:
            a, b = (float(v) for v in c.to(x + 20 * u * r.choice([-1, 1]), y + 60 * u + 620 * u * u))
            f = U.dab(f, a, b, 5.5 * c.z * (0.6 + 0.6 * (k % 3) / 2), 4.6 * c.z, (58, 38, 26), 0.95 * (1 - max(u - 0.55, 0) / 0.2))
    return f


ROOTS = dict(name="roots", at=(2, 10, -0.12), pic="kc3-roots", into=6, cam=[(560, 880, 1.05), (560, 980, 1.20)], shake=0.8, post=crumbs,
             bones={"stem": (dict(polys=[[(230, 0), (760, 0), (640, 520), (640, 1000), (480, 1000), (480, 520)]], blur=40), (560, 1000), lambda t, s: dict(rot=1.1 * sway(t, 3, 1.5))),
                    "left": (dict(ellipses=[(250, 1180, 300, 200)], blur=70), (-100, 1150), lambda t, s: dict(dx=22 * ramp(t, s.ev(2, 12, -0.1), s.ev(2, 13, 0.3)) + 3 * sway(t, 5, 1.7))),
                    "right": (dict(ellipses=[(860, 1120, 300, 210)], blur=70), (1180, 1100), lambda t, s: dict(dx=-22 * ramp(t, s.ev(2, 12, -0.1), s.ev(2, 13, 0.3)) + 3 * sway(t, 8, 1.9)))},
             wind=[(dict(ellipses=[(880, 1715, 150, 60)], blur=14), 7.0, 26, 4.5)])


# сцена really
REALLY = dict(name="really", at=(3, 0, -0.24), pic="kc1-doubt", alt="kc1b-talk", cam=[(400, 800, 1.50), (360, 745, 1.62)],
              faces=[dict(TIM1, lean=lambda t, s: 2.6 * ramp(t, s.ev(3, 1, -0.1), s.ev(3, 1, 0.1)) - 3.0 * ramp(t, s.ev(3, 2, -0.1), s.ev(3, 2, 0.3)), nod=lambda s: [(s.ev(3, 1, 0.02), -1.2), (s.ev(3, 3, 0.05), 0.8)]), dict(ARDI1, nod=[])],
              bones={"plant": (PLANT, (140, 1060), lambda t, s: dict(rot=-5.0 * bump(t, s.ev(3, 1, 0.05), 0.1, 0.4) + 1.3 * sway(t, 4, 1.6))),
                     "palm": (dict(ellipses=[(570, 975, 95, 75)], blur=30), (450, 1000), lambda t, s: dict(dy=-20 * bump(t, s.ev(3, 3, 0.05), 0.15, 0.5)))}, wind=YARD)


# сцена press
def push(t, s):
    return bump(t, s.ev(4, 1, 0.10), 0.16, 0.42) + bump(t, s.ev(4, 2, 0.15), 0.16, 0.42) + 0.7 * bump(t, s.ev(4, 3, 0.20), 0.16, 0.5)


PRESS = dict(name="press", at=(4, 0, -0.20), pic="kc4-press", into=5, cam=[(560, 900, 1.05), (555, 820, 1.20)], shake=0.8,
             bones={"tree": (dict(polys=[[(330, 360), (820, 360), (820, 880), (620, 1060), (520, 1060), (330, 880)]], blur=34), (560, 1060), lambda t, s: dict(rot=2.6 * sway(t, 4, 0.9) * (0.4 + 0.9 * push(t, s)), dy=5 * push(t, s))),
                    "hands1": (dict(ellipses=[(350, 930, 190, 170), (770, 930, 190, 170)], blur=40), (560, 700), lambda t, s: dict(dy=15 * push(t - 0.05, s))),
                    "hands2": (dict(ellipses=[(280, 1230, 240, 180), (820, 1230, 240, 180)], blur=46), (560, 1000), lambda t, s: dict(dy=17 * push(t, s)))},
             wind=[(dict(boxes=[(0, 0, 1080, 170)], blur=50), 2.6, 50, 2.0)], lamp=[(900, 200, 700, 800, 0.10, (1.0, 0.90, 0.66))])


# сцена basket
BASKET = dict(name="basket", at=(5, 0, -0.14), pic="kc5-basket", alt="kc5b-squint", cam=[(580, 900, 1.06), (580, 860, 1.18)],
              use=dict(polys=[[(470, 848), (602, 852), (612, 884), (600, 914), (566, 930), (510, 926), (474, 895)]], blur=7),
              faces=[dict(who="second", head=(585, 670, 265, 265), neck=(560, 935), body=(500, 1080, 170, 110), lean=lambda t, s: 1.8 * ramp(t, s.ev(5, 1, 0.1), s.ev(5, 3)) + 1.8 * ramp(t, s.ev(5, "end"), s.ev(5, "end", 0.3)), nod=lambda s: [(s.ev(5, 0, 0.08), 1.1)],
                          mouth=dict(open="pic", a=[(502, 873), (583, 880), (545, 869), (545, 873), (545, 883), (538, 934)], b=[(483, 860), (597, 868), (543, 868), (538, 895), (538, 905), (536, 940)]))],
              swap=[dict(zone=dict(ellipses=[(548, 764, 80, 76), (672, 770, 76, 76), (600, 690, 150, 40)], blur=7), at=lambda s: s.ev(5, "end", 0.06), len=0.10)],
              bones={"basket": (dict(polys=[[(470, 920), (1000, 920), (1000, 1500), (560, 1500), (470, 1200)]], blur=40), (540, 1300), lambda t, s: dict(rot=-2.6 * bump(t, s.ev(5, 0, 0.1), 0.14, 0.4) + 0.5 * sway(t, 5, 2.0))),
                     "tree": (dict(polys=[[(440, 1320), (660, 1320), (660, 1600), (580, 1760), (520, 1760), (440, 1560)]], blur=20), (555, 1750), lambda t, s: dict(rot=2.4 * sway(t, 4, 1.3)))},
              wind=[(dict(ellipses=[(980, 420, 110, 260)], blur=50), 2.6, 50, 1.7), (dict(boxes=[(640, 1100, 1080, 1260)], blur=40), 2.0, 44, 2.1)])


# сцена pillow
PILLOW = dict(name="pillow", at=(6, "end", 0.20), pic="kc6-pillow", alt="kc6b-talk", into=8, cam=[(620, 1080, 1.10), (560, 980, 1.02)], shake=0.8,
              faces=[dict(who="second", head=(740, 1150, 205, 215), neck=(600, 1330), body=(470, 1330, 230, 110), live=0.5,
                          mouth=dict(open="alt", a=[(626, 1240), (706, 1301), (662, 1276), (659, 1279), (652, 1288), (622, 1320)], b=[(617, 1246), (694, 1301), (662, 1272), (646, 1288), (640, 1296), (618, 1324)], soft=6)),
                     dict(who=None, head=(830, 350, 130, 165), neck=(825, 500), body=(830, 620, 130, 100), nod=lambda s: [(s.ev(7, "end", 0.35), 0.8)], lean=lambda t, s: -3.0 * ramp(t, s.ev(7, "end", 0.1), s.ev(7, "end", 0.6)))],
              bones={"tree": (dict(polys=[[(340, 1300), (540, 1300), (540, 1560), (470, 1680), (410, 1680), (340, 1560)]], blur=18), (440, 1680), lambda t, s: dict(rot=3.0 * sway(t, 4, 1.4)))},
              wind=[(dict(boxes=[(0, 1660, 1080, 1920), (0, 900, 560, 1000)], blur=50), 3.4, 46, 2.0), (dict(ellipses=[(480, 560, 120, 80)], blur=40), 2.2, 46, 1.6)],
              lamp=[(200, 200, 800, 700, 0.10, (1.0, 0.84, 0.54))], dust=(100, 400, 1000, 1500, 36, 0.24))


# сцена конец
SHOTS = [DOUBT, SKY, ROOTS, REALLY, PRESS, BASKET, PILLOW]


def SOUND(s):
    s.bed("yard", ["doubt", "pillow"])
    s.bed("desert", ["sky"], 3)
    s.put(s.w(1, 2, 0.05), s.rustle(0.4, 1800, 8000), -32)
    s.put(s.at("roots", 0.2), s.rustle(0.7, 300, 2600), -33)
    s.put(s.w(2, 13, 0.1), s.rustle(0.7, 250, 2200), -31)
    for i, d in ((1, 0.10), (2, 0.15), (3, 0.20)):
        s.put(s.w(4, i, d), s.thud(75, 0.05), -24)
        s.put(s.w(4, i, d), s.rustle(0.25, 300, 2400), -32)
    s.put(s.w(5, 0, 0.1), s.creak(0.3, 420), -33)
    s.put(s.at("pillow", 0.1), s.rustle(0.5, 400, 2600), -31)
