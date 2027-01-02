"""«Кошка»: уезжают на три дня, а кошку никто не кормит. Хадис — и «Токтоткула!»"""
import numpy as np

import kit as K
from kit import FPS, bump, ramp, sway

import tools as U

TAIL = 1.5
TITLE = None
CAPS = {
    1: ["Тим, *үч күнгө*\\Nкетип жатабыз.", "*Мышыгыңа* ким\\Nтамак берет?"],
    2: ["Ал…", "*өзү* бир нерсе\\Nтабат да!"],
    3: ["Эшик *жабык.*", "Терезе *жабык.*", "*Кайдан табат?*"],
    4: ["Пайгамбарыбыз\\NМухаммад,", "саллаллаху алейхи\\Nва саллам, айткан:", "бир *аял*", "мышыкты *камап*\\Nкойгон.", "*Тамак* да, *суу* да\\Nберген эмес,", "*коё да* берген эмес.", "Мышык\\N*өлүп калган.*", "Ошол үчүн аял\\N*жазаланган.*"],
    5: ["*Токтоткула!*", "Машинаны\\N*токтоткула!*"],
    6: ["Мышык *айта албайт.*", "Ал сени *күтөт.*"],
    7: ["Кел, *сен да*\\Nбарасың!", "*Ой…*", "*Самсам* кана?"],
}
PLATE = [(4, 5, 4, None)]


def jaw(s, t):
    """Тим говорит с набитым ртом: насколько сейчас двигать щёку и подбородок."""
    return float(s.T.mouth["second"][s.f0 + int(round(t * FPS))])


# сцена yard
def munch(t):
    return 0.35 * max(0.0, np.sin(2 * np.pi * 2.3 * t)) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.31 * t + 1))


ARDI2 = dict(who="main", head=(815, 570, 180, 205), neck=(810, 765), body=(820, 900, 140, 90),
             mouth=dict(open="alt", a=[(733, 702), (799, 707), (764, 711), (764, 713), (764, 722), (775, 754)], b=[(736, 704), (793, 712), (768, 706), (768, 721), (768, 729), (776, 757)]))
TIM2 = dict(who=None, head=(315, 680, 165, 155), neck=(325, 860), body=(310, 1000, 140, 100))
TREES = [(dict(ellipses=[(860, 250, 60, 220), (990, 260, 70, 220), (1040, 900, 50, 130)], blur=40), 2.2, 60, 1.6)]


def mouthful(s, t, k=1.0):
    u = k * max(jaw(s, t), munch(t))
    return dict(dy=7 * u, dx=-1.5 * u)


CHEW = {"jaw": (dict(ellipses=[(345, 815, 75, 48)], blur=18), (330, 770), lambda t, s: mouthful(s, t)),
        "cheek": (dict(ellipses=[(300, 790, 46, 34)], blur=16), (300, 790), lambda t, s: dict(dx=-4 * max(jaw(s, t), munch(t + 0.1)), dy=-2 * max(jaw(s, t), munch(t + 0.1)))),
        "bread": (dict(ellipses=[(340, 1010, 90, 70)], blur=26), (280, 1080), lambda t, s: dict(rot=1.6 * sway(t, 5, 1.7)))}
PACK = dict(name="yard", at=0, pic="my2-pack", alt="my2b-ask", cam=[(560, 860, 1.04), (600, 830, 1.16)],
            faces=[dict(ARDI2, nod=lambda s: [(s.ev(1, 0, 0.1), 0.7), (s.ev(1, 4, 0.1), 0.6)]), TIM2], bones=CHEW, wind=TREES)


# сцена cat
def purr(s):
    return {"head": (dict(ellipses=[(720, 1050, 85, 100)], blur=24), (720, 1150), lambda t, s: dict(rot=2.6 * sway(t, 3, 1.9), dy=-1.5 * K.breath(t, 2.2))),
            "earL": (dict(ellipses=[(662, 985, 26, 34)], blur=9), (672, 1018), lambda t, s: dict(rot=-9 * bump(t, 0.55, 0.05, 0.14))),
            "earR": (dict(ellipses=[(790, 985, 26, 34)], blur=9), (778, 1018), lambda t, s: dict(rot=9 * bump(t, 1.05, 0.05, 0.14))),
            "body": (dict(ellipses=[(720, 1270, 110, 130)], blur=34), (720, 1420), lambda t, s: dict(dy=-3.2 * K.breath(t, 2.2)))}


CAT1 = dict(pic="my1-window", alt="my1b-blink", bones=purr(None), faces=[dict(who=None, head=(720, 1050, 10, 10), neck=(720, 1100), live=0, lids=[(690, 1062, 27, 22), (757, 1062, 27, 22)], lids_soft=5, blink=[0.75, 2.1])],
            wind=[(dict(polys=[[(310, 760), (480, 760), (440, 1400), (330, 1400)]], blur=30), 2.6, 70, 1.3)])
CAT = dict(CAT1, name="cat", at=(1, 5, -0.14), cam=[(660, 1090, 1.50), (680, 1060, 1.66)])


# сцена chew
CHEWING = dict(name="chew", at=(2, 0, -0.20), pic="my2-pack", alt="my2b-ask", cam=[(440, 860, 1.44), (430, 820, 1.56)],
               faces=[dict(TIM2, live=0.6, lean=lambda t, s: -0.6 * bump(t, s.ev(2, 0, 0.1), 0.2, 0.7) + 0.7 * ramp(t, s.ev(2, 1), s.ev(2, 2)), nod=lambda s: [(s.ev(2, 5, 0.1), 0.6)]), dict(ARDI2, who=None, nod=[])],
               bones=dict(CHEW, palm=(dict(ellipses=[(560, 1060, 80, 50)], blur=22), (460, 1050), lambda t, s: dict(rot=-5 * bump(t, s.ev(2, 1, 0.1), 0.18, 0.9)))), wind=TREES)


# сцена door
DOORCAT = {"paw": (dict(polys=[[(330, 950), (440, 950), (500, 1090), (440, 1150), (340, 1050)]], blur=22), (510, 1130), lambda t, s: dict(rot=6 * max(0.0, np.sin(2 * np.pi * 2.6 * t)) * ramp(t, 0.1, 0.3), dy=6 * max(0.0, np.sin(2 * np.pi * 2.6 * t)))),
           "head": (dict(ellipses=[(620, 980, 115, 110)], blur=30), (640, 1100), lambda t, s: dict(rot=1.6 * np.sin(2 * np.pi * 2.6 * t + 0.6) + 1.5 * sway(t, 4, 1.7))),
           "tail": (dict(ellipses=[(1000, 1480, 100, 90)], blur=30), (890, 1470), lambda t, s: dict(rot=6 * sway(t, 6, 0.8))),
           "chest": (dict(ellipses=[(720, 1240, 150, 130)], blur=46), (760, 1420), lambda t, s: dict(dy=-3 * K.breath(t, 1.9)))}
DOOR = dict(name="door", at=(3, 0, -0.18), pic="my3-door", cam=[(560, 1080, 1.10), (560, 1060, 1.20)], bones=DOORCAT, dust=(60, 500, 1000, 1500, 24, 0.22), lamp=[(300, 1500, 500, 400, 0.10, (1.0, 0.88, 0.62))])


# сцена window
WINDOW = dict(CAT1, name="window", at=(3, 2, -0.12), cam=[(600, 960, 1.06), (620, 980, 1.20)])


# сцена empty
EMPTY = dict(name="empty", at=(3, 4, -0.12), pic="my3-door", cam=[(440, 1470, 1.44), (440, 1490, 1.62)], bones=DOORCAT, dust=(60, 900, 1000, 1800, 20, 0.22), lamp=[(300, 1500, 500, 400, 0.10, (1.0, 0.88, 0.62))])


# сцена room
def sunny(speed=0.0, x0=760.0, dim=0.0):
    """Пятно солнца на полу идёт по комнате, свет то гаснет, то возвращается — проходят дни."""
    def go(f, t, c, s):
        day = 0.5 - 0.5 * np.cos(2 * np.pi * speed * t) if speed else 1.0
        x = x0 + (560 * ((speed * t) % 1.0) - 280 if speed else 24 * t)
        gx, gy = (float(v) for v in c.to(x, 1660))
        f = f * (1 - (0.10 + 0.34 * (1 - day) if speed else dim * ramp(t, 0.3, s.sec)))
        return K.warm(f, K.halo(gx, gy, 430 * c.z, 190 * c.z), 0.30 * day, (1.0, 0.86, 0.60))
    return go


BEAM = dict(pic="my4-oldroom", dust=(40, 500, 900, 1650, 46, 0.30), rays=(K.Rays((-60, 470), angle=52, spread=24, length=1700, seed=9), 0.14), shake=0.6)
ROOM = dict(BEAM, name="room", at=(4, 0, -0.34), into=9, cam=[(540, 960, 1.02), (590, 980, 1.13)], post=sunny())


# сцена latch
LATCH = dict(BEAM, name="latch", at=(4, 7, -0.12), into=8, cam=[(740, 960, 1.30), (772, 890, 1.52)], post=sunny(x0=820))


# сцена bowl
BOWL = dict(BEAM, name="bowl", at=(4, 12, -0.12), into=8, cam=[(520, 1400, 1.30), (440, 1500, 1.56)], post=sunny(speed=0.62, x0=560))


# сцена dark
DARK = dict(BEAM, name="dark", at=(4, 20, -0.14), into=9, cam=[(480, 1180, 1.28), (545, 965, 1.04)], post=sunny(dim=0.38))


# сцена stop
STOP = dict(name="stop", at=(5, 0, -0.14), pic="my5-stop", alt="my5b-oh", cam=[(540, 920, 1.06), (530, 880, 1.20)], shake=5.0,
            use=dict(polys=[[(446, 812), (572, 812), (578, 880), (552, 926), (508, 936), (462, 924), (440, 880)]], blur=7),
            faces=[dict(who="second", head=(490, 650, 270, 270), neck=(500, 925), body=(480, 1080, 200, 110), live=1.5, nod=lambda s: [(s.ev(5, 0, 0.05), 1.2), (s.ev(5, 2, 0.05), 1.4)], lean=lambda t, s: 2.0 * sway(t, 5, 0.7),
                        mouth=dict(open="pic", a=[(471, 854), (550, 854), (511, 837), (511, 857), (511, 877), (508, 928)], b=[(454, 868), (561, 868), (508, 831), (508, 897), (508, 914), (508, 950)]))],
            bones={"hand": (dict(polys=[[(770, 620), (1070, 620), (1070, 960), (800, 960)]], blur=36), (840, 1010), lambda t, s: dict(rot=6.5 * np.sin(2 * np.pi * 2.7 * t) * (0.35 + bump(t, s.ev(5, 0, 0.1), 0.15, 0.7) + bump(t, s.ev(5, 2, 0.1), 0.15, 0.7)))),
                   "bag": (dict(polys=[[(790, 1020), (1080, 1020), (1080, 1330), (760, 1330)]], blur=40), (940, 1330), lambda t, s: dict(rot=2.2 * sway(t, 9, 0.5), dy=5 * sway(t, 11, 0.4))),
                   "samsa": (dict(ellipses=[(350, 1130, 120, 120)], blur=40), (200, 1150), lambda t, s: dict(rot=3.0 * sway(t, 7, 0.6))),
                   "road": (dict(boxes=[(0, 470, 200, 780), (720, 470, 980, 590)], blur=26), (540, 620), lambda t, s: dict(dy=3.0 * sway(t, 3, 0.35), dx=1.5 * sway(t, 13, 0.4)))})


# сцена wait
WAIT = dict(CAT1, name="wait", at=(6, 0, -0.20), cam=[(690, 1120, 1.46), (712, 1070, 1.84)],
            faces=[dict(CAT1["faces"][0], blink=lambda s: [s.ev(6, 2, -0.05), s.ev(6, 5, 0.25)])], into=6)


# сцена feed
FEED = dict(name="feed", at=(7, 0, -0.16), pic="my6-feed", alt="my6b-talk", cam=[(540, 1020, 1.04), (580, 1060, 1.15)],
            faces=[dict(who="second", head=(480, 790, 225, 220), neck=(450, 1005), body=(380, 1180, 190, 130), nod=lambda s: [(s.ev(7, 0, 0.1), 0.8), (s.ev(7, 3, 0.1), 0.8)],
                        mouth=dict(open="alt", a=[(452, 942), (552, 968), (505, 974), (505, 976), (504, 985), (492, 1018)], b=[(461, 957), (533, 975), (500, 969), (498, 984), (497, 993), (490, 1023)]))],
            bones={"cathead": (dict(ellipses=[(620, 1530, 120, 105)], blur=34), (740, 1480), lambda t, s: dict(rot=-2.4 * max(0.0, np.sin(2 * np.pi * 3.0 * t)), dy=4 * max(0.0, np.sin(2 * np.pi * 3.0 * t)))),
                   "tail": (dict(polys=[[(880, 1060), (1060, 1060), (1060, 1340), (940, 1400), (880, 1260)]], blur=26), (970, 1400), lambda t, s: dict(rot=6 * sway(t, 5, 0.9))),
                   "pet": (dict(ellipses=[(780, 1320, 100, 60)], blur=28), (640, 1230), lambda t, s: dict(rot=2.6 * np.sin(2 * np.pi * 0.9 * t), dx=7 * np.sin(2 * np.pi * 0.9 * t))),
                   "belly": (dict(ellipses=[(850, 1440, 120, 90)], blur=36), (850, 1560), lambda t, s: dict(dy=-3 * K.breath(t, 1.8)))},
            lamp=[(380, 420, 420, 520, 0.10, (1.0, 0.92, 0.70))], dust=(200, 300, 1000, 1500, 26, 0.22))


# сцена car
CAR = dict(name="car", at=(7, 4, -0.22), pic="my7-car", alt="my7b-look", cam=[(520, 920, 1.06), (600, 1060, 1.20)], shake=3.2,
           faces=[dict(who="second", head=(480, 690, 240, 235), neck=(480, 900), body=(470, 1060, 180, 120), lean=lambda t, s: -2.0 * ramp(t, s.ev(7, 4), s.ev(7, 4, 0.3)) + 3.2 * ramp(t, s.ev(7, "end", 0.15), s.ev(7, "end", 0.6)), nod=lambda s: [(s.ev(7, 5, 0.1), 0.8)],
                       mouth=dict(open="solo", b=[(461, 827), (512, 826), (488, 814), (488, 829), (488, 838), (490, 876)]), loud=1.1)],
           swap=[dict(zone=dict(polys=[[(330, 590), (620, 590), (630, 800), (560, 866), (480, 880), (400, 862), (340, 780)]], blur=12), at=lambda s: s.ev(7, "end", 0.22), len=0.13, over=True)],
           bones={"cathead": (dict(ellipses=[(550, 1290, 115, 120)], blur=34), (600, 1380), lambda t, s: dict(rot=2.4 * sway(t, 4, 1.3) - 4 * ramp(t, s.ev(7, "end", 0.5), s.ev(7, "end", 0.9)), dy=3.5 * max(0.0, np.sin(2 * np.pi * 2.4 * t)) * (1 - ramp(t, s.ev(7, 5), s.ev(7, 6))))),
                  "belly": (dict(ellipses=[(800, 1340, 170, 110)], blur=50), (800, 1480), lambda t, s: dict(dy=-3.4 * K.breath(t, 2.0))),
                  "paper": (dict(polys=[[(640, 1440), (900, 1440), (900, 1590), (660, 1590)]], blur=16), (770, 1580), lambda t, s: dict(rot=2.0 * sway(t, 8, 0.5))),
                  "road": (dict(boxes=[(700, 470, 1050, 660)], blur=28), (860, 560), lambda t, s: dict(dy=2.6 * sway(t, 3, 0.35), dx=1.5 * sway(t, 13, 0.4)))})


# сцена конец
SHOTS = [PACK, CAT, CHEWING, DOOR, WINDOW, EMPTY, ROOM, LATCH, BOWL, DARK, STOP, WAIT, FEED, CAR]


def SOUND(s):
    s.bed("yard", ["yard"])
    s.bed("room", ["cat"], 2)
    s.bed("yard", ["chew"])
    s.bed("room", ["door", "empty"], 3)
    s.bed("desert", ["room", "dark"], -2)
    s.bed("car", ["stop"], 5)
    s.bed("room", ["wait", "feed"], 3)
    s.bed("car", ["car"], 2)
    for k in range(4):
        s.put(s.at("door", 0.18 + 0.19 * k), s.rustle(0.12, 1500, 7000), -31)
    s.put(s.w(4, 8, 0.1), s.creak(0.7, 180), -33)
    s.put(s.w(4, 10, 0.3), s.thud(110, 0.05), -30)
    s.put(s.w(5, 2, -0.1), s.whoosh(0.6), -30)
    for k in range(5):
        s.put(s.at("feed", 0.1 + 0.30 * k), s.rustle(0.10, 1200, 4800), -32)
    s.put(s.w(7, 5, -0.35), s.rustle(0.5, 2500, 9000), -30)
    s.put(s.at("car", -0.9), s.rustle(0.3, 2500, 9000), -34)
