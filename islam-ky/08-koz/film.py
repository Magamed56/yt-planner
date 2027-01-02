"""«Тфү-тфү»: как радоваться чужому велосипеду без суеверий — и что бывает, если пожелать береке самсе."""
import numpy as np

import kit as K
from kit import bump, ramp, sway

import tools as U

TAIL = 1.0
TITLE = None
CAPS = {
    1: ["Арди,", "*велосипедиң*\\Nкандай сонун!", "*Тфү-тфү-тфү!*"],
    2: ["*Көз тийбесин* деп\\Nжатасыңбы?"],
    3: ["*Ооба!*", "Башкача *кантип*\\Nайтам?"],
    4: ["Пайгамбарыбыз\\NМухаммад,", "саллаллаху алейхи\\Nва саллам, үйрөткөн:", "бир *тууганыңдан*", "өзүңө *жаккан*\\Nнерсени көрсөң,", "ага *береке тиле.*"],
    5: ["Мисалы:", "«Аллах *береке*\\Nберсин!»"],
    6: ["Аллах *береке*\\Nберсин!", "*Велосипедиңе* да!", "*Мышыкка* да!", "*Самсаңа* да…"],
    7: ["Мэ, ал.", "*Жарымы сага.*"],
    8: ["Аллах *береке*\\Nберсин!"],
}
PLATE = [(4, 5, 4, None)]
LEAVES = [(dict(boxes=[(220, 0, 1080, 430)], blur=70), 2.8, 66, 1.7)]
TFU = [2.97, 3.34, 3.72]                                  # три «тфү» по огибающей голоса


# сцена bike
def spray(f, t, c, s):
    r = np.random.default_rng(8)
    for a in TFU:
        for _ in range(7):
            vx, vy, size = r.uniform(260, 620), r.uniform(-150, 60), r.uniform(2.2, 4.0)
            u = t - a - 0.05 - r.uniform(0, 0.05)
            if 0 < u < 0.42:
                x, y = (float(v) for v in c.to(372 + vx * u, 956 + vy * u + 420 * u * u))
                f = U.dab(f, x, y, size * c.z, size * c.z, (240, 246, 252), 0.85 * (1 - u / 0.42))
    return f


FACE1 = dict(polys=[[(262, 836), (425, 836), (430, 920), (404, 984), (340, 996), (286, 960), (262, 900)]], blur=10)
BIKE = dict(name="bike", at=0, pic="ko1-bike", alt="ko1b-tfu", cam=[(520, 950, 1.03), (460, 920, 1.17)], post=spray,
            faces=[dict(who="second", head=(320, 780, 185, 175), neck=(330, 985), body=(240, 1110, 130, 140), nod=lambda s: [(s.ev(1, 1, 0.1), 0.8), (s.ev(1, 3, 0.05), 0.8), *[(a + 0.02, 1.5) for a in TFU]],
                        mouth=dict(open="solo", b=[(313, 931), (391, 940), (354, 936), (350, 957), (348, 966), (346, 993)])),
                   dict(who=None, head=(820, 560, 180, 215), neck=(820, 765), body=(815, 900, 120, 90), lean=lambda t, s: -2.6 * ramp(t, TFU[0] + 0.1, TFU[0] + 0.45))],
            swap=[*[dict(zone=FACE1, at=a - 0.04, back=a + 0.17, len=0.05, over=True) for a in TFU],
                  dict(zone=dict(polys=[[(696, 590), (900, 590), (900, 700), (850, 768), (760, 768), (712, 700)]], blur=12), at=TFU[0] + 0.12, len=0.10, over=True)],
            bones={"bell": (dict(ellipses=[(760, 1060, 40, 34)], blur=12), (760, 1090), lambda t, s: dict(rot=3 * bump(t, TFU[1], 0.05, 0.2)))}, wind=LEAVES)


# сцена bell
BELL = dict(name="bell", at=(2, 0, -0.16), pic="ko2-bell", cam=[(600, 860, 1.05), (640, 800, 1.22)],
            post=lambda f, t, c, s: U.drop(U.drop(f, c, t + 0.15, 628, 1008, 1420, period=1.25, r=9), c, t + 0.8, 700, 690, 905, period=1.6, r=7),
            lamp=[(610, 585, 130, 90, 0.30, (1.0, 1.0, 0.96)), (820, 1500, 120, 120, 0.16, (1.0, 1.0, 0.96))],
            wind=[(dict(ellipses=[(640, 780, 220, 150)], blur=30), 2.6, 60, 1.4), (dict(boxes=[(0, 0, 1080, 420)], blur=60), 3.0, 60, 1.8)])


# сцена how
HOW = dict(name="how", at=(3, 0, -0.18), pic="ko3-ask", alt="ko3b-blink", cam=[(580, 900, 1.0), (590, 860, 1.10)],
           use=dict(polys=[[(530, 944), (735, 932), (748, 972), (704, 1006), (640, 1022), (566, 1008), (524, 986)]], blur=8),
           faces=[dict(who="second", head=(580, 680, 410, 400), neck=(610, 1090), body=(620, 1300, 300, 140), live=0.9, nod=lambda s: [(s.ev(3, 0, 0.08), 1.2)], lean=lambda t, s: -2.6 * ramp(t, s.ev(3, 1, -0.1), s.ev(3, 2, 0.1)),
                       mouth=dict(open="pic", a=[(550, 965), (714, 955), (636, 958), (636, 962), (636, 980), (648, 1090)], b=[(553, 975), (717, 957), (640, 958), (640, 985), (640, 1000), (648, 1094)]),
                       lids=[(503, 771, 74, 66), (717, 747, 68, 64)], blink=[0.75])], wind=[(dict(boxes=[(560, 0, 1080, 330)], blur=70), 2.8, 66, 1.7)])


# сцена yard
GARDEN = [(dict(boxes=[(0, 0, 1080, 520)], blur=70), 3.0, 76, 1.6), (dict(boxes=[(0, 1640, 1080, 1920)], blur=60), 2.6, 50, 1.9), (dict(ellipses=[(330, 690, 150, 120)], blur=40), 2.2, 50, 1.7)]
SUN = dict(rays=(K.Rays((1180, -120), angle=132, spread=34, length=1900, seed=4), 0.10), dust=(80, 500, 1050, 1750, 36, 0.24), wind=GARDEN, shake=0.6, pic="ko4-yard")
YARD = dict(SUN, name="yard", at=(4, 0, -0.34), into=9, cam=[(560, 930, 1.03), (600, 990, 1.14)], post=lambda f, t, c, s: U.leaf(f, c, t, 0.8, 420, 480, seed=3))


# сцена like
LIKE = dict(SUN, name="like", at=(4, 7, -0.10), into=8, cam=[(740, 1290, 1.42), (690, 1230, 1.30)], lamp=[(722, 975, 60, 40, 0.35, (1.0, 1.0, 0.92))])


# сцена blessing
BLESS = dict(SUN, name="blessing", at=(4, 12, -0.12), into=8, cam=[(600, 1010, 1.24), (580, 790, 1.24)], post=lambda f, t, c, s: U.leaf(f, c, t, 0.1, 520, 430, seed=6))


# сцена say
SAY = dict(name="say", at=(5, 0, -0.18), pic="ko1-bike", alt="ko1b-tfu", cam=[(782, 740, 1.82), (783, 715, 1.88)],
           faces=[dict(who="main", head=(820, 560, 180, 215), neck=(820, 765), body=(815, 900, 120, 90), nod=lambda s: [(s.ev(5, 0, 0.1), 0.6), (s.ev(5, 1, 0.15), 1.1)], lean=lambda t, s: 1.8 * ramp(t, s.ev(5, 1, -0.1), s.ev(5, 2)),
                       mouth=dict(open="alt", a=[(764, 713), (846, 697), (796, 717), (796, 719), (796, 728), (800, 762)], b=[(781, 728), (822, 725), (800, 717), (801, 730), (801, 738), (800, 764)]))], wind=LEAVES)


# сцена wish
def arms(t, s):
    return bump(t, s.ev(6, 0, 0.1), 0.2, 0.8) + bump(t, s.ev(6, 3, 0.15), 0.2, 0.7) + bump(t, s.ev(6, 5, 0.1), 0.2, 0.6)


WISH = dict(name="wish", at=(6, 0, -0.18), pic="ko5-wish", alt="ko5b-smile", cam=[(540, 950, 1.04), (470, 890, 1.16)],
            use=dict(polys=[[(470, 742), (616, 738), (618, 775), (588, 806), (545, 816), (502, 806), (474, 776)]], blur=7),
            faces=[dict(who="second", head=(530, 600, 230, 225), neck=(540, 850), body=(540, 1000, 180, 110), nod=lambda s: [(s.ev(6, 1, 0.1), 0.7), (s.ev(6, 4, 0.05), 1.0), (s.ev(6, 6, 0.05), 1.0)], lean=lambda t, s: 2.6 * bump(t, s.ev(6, 3, 0.1), 0.25, 0.7) - 3.4 * ramp(t, s.ev(6, 5, -0.05), s.ev(6, 5, 0.3)),
                        mouth=dict(open="pic", a=[(488, 752), (604, 745), (544, 762), (544, 765), (544, 776), (545, 831)], b=[(494, 758), (601, 755), (545, 757), (545, 789), (545, 801), (545, 834)]))],
            bones={"armL": (dict(polys=[[(60, 1110), (300, 1040), (330, 1150), (170, 1320), (60, 1330)]], blur=36), (370, 980), lambda t, s: dict(rot=5.0 * arms(t, s))),
                   "armR": (dict(polys=[[(1010, 1110), (770, 1040), (740, 1150), (900, 1320), (1010, 1320)]], blur=36), (700, 980), lambda t, s: dict(rot=-5.0 * arms(t - 0.04, s))),
                   "cat": (dict(ellipses=[(172, 712, 60, 66)], blur=18), (165, 790), lambda t, s: dict(rot=7 * ramp(t, s.ev(6, 5, 0.1), s.ev(6, 5, 0.35)) + 1.5 * sway(t, 4, 1.8), dy=-3 * bump(t, s.ev(6, 5, 0.2), 0.1, 0.3))),
                   "tail": (dict(ellipses=[(110, 900, 50, 50)], blur=16), (150, 880), lambda t, s: dict(rot=8 * sway(t, 6, 0.9)))}, wind=LEAVES)


# сцена samsa
SAMSA = dict(name="samsa", at=(6, 7, -0.14), pic="ko6-samsa", alt="ko6b-gulp", cam=[(520, 1030, 1.10), (480, 1010, 1.20)],
             use=dict(polys=[[(288, 992), (372, 990), (376, 1020), (350, 1040), (310, 1040), (288, 1022)]], blur=6),
             faces=[dict(who="second", head=(310, 830, 245, 235), neck=(330, 1075), body=(260, 1260, 190, 120), live=0.7, lean=lambda t, s: 2.4 * ramp(t, 0.0, 0.4),
                         mouth=dict(open="pic", a=[(300, 1006), (354, 1003), (330, 1003), (330, 1005), (330, 1014), (328, 1066)], b=[(305, 1020), (358, 1009), (335, 1006), (335, 1020), (335, 1031), (330, 1071)])),
                    dict(who=None, head=(885, 760, 220, 300), neck=(880, 1020), body=(880, 1200, 170, 110), nod=[])],
             bones={"gulp": (dict(ellipses=[(300, 1092, 44, 30)], blur=14), (300, 1120), lambda t, s: dict(dy=-9 * bump(t, s.ev(6, "end", 0.10), 0.10, 0.16) + 7 * bump(t, s.ev(6, "end", 0.30), 0.08, 0.2))),
                    "samsa": (dict(polys=[[(560, 980), (800, 980), (850, 1320), (560, 1320)]], blur=34), (900, 1280), lambda t, s: dict(rot=2.0 * ramp(t, 0.3, 1.1) + 0.5 * sway(t, 4, 2)))}, wind=LEAVES)


# сцена half
HALF = dict(name="half", at=(7, 0, -0.18), pic="ko7-half", alt="ko7b-talk", cam=[(540, 1000, 1.05), (520, 980, 1.17)],
            use=dict(polys=[[(216, 962), (366, 962), (366, 1000), (336, 1036), (300, 1046), (256, 1030), (222, 1000)]], blur=7),
            faces=[dict(who="second", head=(300, 820, 240, 235), neck=(300, 1065), body=(260, 1260, 180, 110), nod=lambda s: [(s.ev(7, 3, 0.25), 1.2), (s.ev(8, 1, 0.1), 0.9)], lean=lambda t, s: 2.2 * ramp(t, s.ev(8, 0, -0.1), s.ev(8, 0, 0.3)),
                        mouth=dict(open="pic", a=[(238, 976), (352, 978), (300, 990), (300, 993), (300, 1004), (298, 1056)], b=[(236, 978), (352, 980), (300, 985), (298, 1016), (298, 1028), (298, 1064)])),
                   dict(who="main", head=(850, 760, 220, 300), neck=(850, 1000), body=(860, 1180, 170, 110), nod=lambda s: [(s.ev(7, 0, 0.1), 0.8), (s.ev(7, 3, 0.1), 0.8)], lean=lambda t, s: -1.6 * ramp(t, s.ev(7, 2), s.ev(7, 3)),
                        mouth=dict(open="alt", a=[(736, 922), (838, 897), (782, 925), (782, 928), (782, 938), (790, 988)], b=[(742, 929), (835, 909), (786, 919), (790, 941), (790, 953), (792, 992)]))],
            bones={"give": (dict(polys=[[(400, 1090), (560, 1090), (640, 1230), (600, 1330), (420, 1300)]], blur=32), (690, 1230), lambda t, s: dict(dx=-16 * ramp(t, s.ev(7, 0, 0.05), s.ev(7, 0, 0.5)) + 4 * bump(t, s.ev(7, 3, 0.1), 0.15, 0.4), rot=1.6 * bump(t, s.ev(7, 1, 0.05), 0.15, 0.4))),
                   "own": (dict(polys=[[(680, 1180), (900, 1180), (900, 1400), (680, 1400)]], blur=34), (960, 1330), lambda t, s: dict(rot=0.8 * sway(t, 5, 2.1)))}, wind=LEAVES)


# сцена конец
SHOTS = [BIKE, BELL, HOW, YARD, LIKE, BLESS, SAY, WISH, SAMSA, HALF]


def SOUND(s):
    s.bed("yard", ["bike", "half"])
    s.put(s.at("bell", 0.05), s.bell(), -29)
    s.put(s.at("bell", 0.95), s.drip(950), -33)
    s.put(s.w(4, 7, 0.1), s.rustle(0.6, 1800, 7500), -36)
    s.put(s.w(6, 7, 0.15), s.rustle(0.25, 1200, 5200), -36)
    s.put(s.w(7, 0, 0.0), s.rustle(0.4, 1500, 6500), -31)
