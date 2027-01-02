"""Серия 8 «Кошка», полная история: «Ничего не забыл!» → клубок в рюкзаке → хадис → бегом домой → кошка едет с ними и съела самсу."""
import numpy as np

import kit as K
import tools
from kit import FPS, bump, ramp, sway

TAIL = 0.9
TITLE = None
O, D = "../../09-myshyk/frames/", "../../12-it/frames/"
CAPS = {
    1: ["*Итти* чоң ата\\Nбагат.", "*Самса* бар.", "*Эч нерсе*\\Nунуткан жокмун!"],
    2: ["*Самсам* кана?..", "*Бул эмне?*"],
    3: ["*Мышыгыңдын*\\Nжиби.", "Ага *ким*\\Nтамак берет?"],
    4: ["Ал…", "*өзү* бир нерсе\\Nтабат да!"],
    5: ["Эшик *жабык.*", "Терезе *жабык.*", "*Кайдан табат?*"],
    6: ["Пайгамбарыбыз\\NМухаммад,", "саллаллаху алейхи\\Nва саллам, айткан:", "бир *аял*", "мышыкты *камап*\\Nкойгон.", "*Тамак* да, *суу* да\\Nберген эмес,", "*коё да* берген эмес.", "Мышык\\N*өлүп калган.*", "Ошол үчүн аял\\N*жазаланган.*"],
    7: ["*Бөтөн* итке\\Nсуу бердим…", "*Өз* мышыгымды", "*унутуп калдым.*"],
    8: ["*Токтоткула!*", "Машинаны\\N*токтоткула!*"],
    9: ["*Кечирчи…*", "Мен *келдим.*"],
    10: ["*Арди,*", "*самса,*", "*мышык…*", "*Бир,* *эки,* *үч!*"],
    11: ["*Самса жок.*", "Мышык *жеп койду.*"],
}
PLATE = [(6, 5, 6, None)]


# сцена pack
def jaw(s, t):
    """Тим говорит с набитым ртом: насколько сейчас двигать щёку и подбородок."""
    return float(s.T.mouth["second"][s.f0 + int(round(t * FPS))])


def munch(t):
    return 0.35 * max(0.0, np.sin(2 * np.pi * 2.3 * t)) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.31 * t + 1))


def chew(s, t):
    return max(jaw(s, t), munch(t))


PACK = dict(name="pack", at=0, pic=O + "my2-pack", path=[(0, (540, 960, 1.0)), (1.3, (470, 900, 1.20)), (lambda s: s.sec, (420, 850, 1.46))],
            faces=[dict(who=None, head=(315, 680, 165, 155), neck=(325, 860), body=(310, 1000, 140, 100), nod=lambda s: [(s.ev(1, 0, 0.15), 0.7), (s.ev(1, 1, 0.1), 0.7), (s.ev(1, 4, 0.15), 0.9)], lean=lambda t, s: 2.0 * ramp(t, s.ev(1, 4), s.ev(1, 4, 0.3))),
                   dict(who=None, head=(815, 570, 180, 205), neck=(810, 765), body=(820, 900, 140, 90), live=0.8)],
            bones={"jaw": (dict(ellipses=[(345, 825, 80, 48)], blur=26), (330, 770), lambda t, s: dict(dy=5 * chew(s, t), dx=-1.0 * chew(s, t))),
                   "cheek": (dict(ellipses=[(300, 790, 46, 34)], blur=16), (300, 790), lambda t, s: dict(dx=-4 * chew(s, t + 0.0), dy=-2 * chew(s, t))),
                   "samsa": (dict(ellipses=[(340, 1010, 90, 70)], blur=26), (280, 1080), lambda t, s: dict(rot=1.6 * sway(t, 5, 1.7) - 3 * bump(t, s.ev(1, 4, 0.1), 0.15, 0.6), dy=-8 * bump(t, s.ev(1, 4, 0.1), 0.15, 0.6))),
                   "palm": (dict(ellipses=[(560, 1060, 80, 50)], blur=22), (460, 1050), lambda t, s: dict(rot=-7 * bump(t, s.ev(1, 0, 0.2), 0.18, 0.9)))},
            wind=[(dict(ellipses=[(860, 250, 60, 220), (990, 260, 70, 220), (1040, 900, 50, 130)], blur=40), 2.2, 60, 1.6)])


# сцена forgot
PURR = {"head": (dict(ellipses=[(720, 1050, 85, 100)], blur=24), (720, 1150), lambda t, s: dict(rot=2.6 * sway(t, 3, 1.9), dy=-1.5 * K.breath(t, 2.2))),
        "earL": (dict(ellipses=[(662, 985, 26, 34)], blur=9), (672, 1018), lambda t, s: dict(rot=-9 * bump(t, 0.55, 0.05, 0.14))),
        "earR": (dict(ellipses=[(790, 985, 26, 34)], blur=9), (778, 1018), lambda t, s: dict(rot=9 * bump(t, 1.05, 0.05, 0.14))),
        "body": (dict(ellipses=[(720, 1270, 110, 130)], blur=34), (720, 1420), lambda t, s: dict(dy=-3.2 * K.breath(t, 2.2)))}


def window(name, at, blink, **kw):
    return dict(name=name, at=at, pic=O + "my1-window", alt=O + "my1b-blink", bones=PURR,
                faces=[dict(who=None, head=(720, 1050, 10, 10), neck=(720, 1100), live=0, lids=[(690, 1062, 27, 22), (757, 1062, 27, 22)], lids_soft=5, blink=blink)],
                wind=[(dict(polys=[[(310, 760), (480, 760), (440, 1400), (330, 1400)]], blur=30), 2.6, 70, 1.3)], **kw)


FORGOT = window("forgot", (1, 6, -0.16), lambda s: [s.ev(1, 8, 0.1), s.ev(1, "end", 0.55)], path=[(0, (690, 1040, 1.72)), (lambda s: s.ev(1, "end", 0.1), (690, 1030, 1.60)), (lambda s: s.sec, (560, 960, 1.04))])


# сцена yarn
def drive(*zones):
    """Машина едет: вид за стеклом плывёт и подрагивает."""
    return {"road": (dict(polys=list(zones), blur=26, on="fon"), (540, 620), lambda t, s: dict(dy=2.6 * sway(t, 3, 0.35), dx=-5 * t + 1.5 * sway(t, 13, 0.4)))}


BACK = [(430, 300), (1080, 260), (1080, 700), (700, 690), (660, 560), (560, 400)]
TIM = dict(who="second", head=(460, 620, 235, 245), neck=(470, 850), body=(450, 1010, 180, 120))
ASK = dict(open="alt", soft=4, a=[(454, 806), (515, 806), (485, 796), (485, 804), (485, 815), (485, 857)], b=[(453, 816), (515, 816), (485, 807), (485, 818), (485, 828), (485, 866)])
CLEW = {"clew": (dict(ellipses=[(545, 1030, 110, 130)], blur=36), (640, 1190), lambda t, s: dict(rot=2.2 * sway(t, 4, 1.1) - 4 * bump(t, s.ev(2, 2, 0.05), 0.2, 1.0), dy=-11 * bump(t, s.ev(2, 2, 0.05), 0.2, 1.0))),
        "thread": (dict(ellipses=[(508, 1160, 26, 60)], blur=14), (508, 1100), lambda t, s: dict(rot=9 * sway(t, 6, 0.9))),
        "dig": (dict(ellipses=[(225, 1060, 90, 70)], blur=30), (300, 1140), lambda t, s: dict(dx=9 * np.sin(2 * np.pi * 2.6 * t) * (1 - ramp(t, s.ev(2, 1), s.ev(2, 2))), dy=5 * np.sin(2 * np.pi * 3.7 * t) * (1 - ramp(t, s.ev(2, 1), s.ev(2, 2)))))}
YARN = dict(name="yarn", at=(2, 0, -1.25), pic="ks1-yarn", alt="ks1b-talk", into=6, path=[(0, (400, 1020, 1.32)), (lambda s: s.ev(2, 0, -0.1), (460, 860, 1.36)), (lambda s: s.ev(2, 2, -0.1), (470, 850, 1.40)), (lambda s: s.sec, (510, 900, 1.58))], shake=3.0,
            faces=[dict(TIM, mouth=ASK, lean=lambda t, s: -1.6 * ramp(t, s.ev(2, 0), s.ev(2, 1)) + 2.8 * ramp(t, s.ev(2, 2), s.ev(2, 2, 0.35)), nod=lambda s: [(s.ev(2, 3, 0.1), 0.6)])],
            bones={**CLEW, **drive(BACK)})


# сцена who
ARDI = dict(who="main", head=(575, 590, 215, 225), neck=(590, 850), body=(590, 1030, 190, 130))
WORRY = dict(open="alt", soft=4, a=[(523, 774), (584, 776), (553, 768), (553, 773), (553, 783), (551, 832)], b=[(519, 778), (589, 780), (553, 772), (553, 787), (553, 796), (553, 842)])
SEAT = drive([(0, 260), (420, 300), (420, 690), (0, 700)], [(940, 300), (1080, 260), (1080, 760), (960, 700)])
HANDS = {"palm": (dict(ellipses=[(620, 1390, 110, 70)], blur=30), (520, 1330), lambda t, s: dict(rot=-2.5 * sum(bump(t, s.ev(n, i, 0.1), 0.18, 0.6) for n, i in ((3, 0), (3, 3), (6, 1), (6, 6))), dy=-4 * sum(bump(t, s.ev(n, i, 0.1), 0.18, 0.6) for n, i in ((3, 0), (3, 3), (6, 1), (6, 6)))))}
WHO = dict(name="who", at=(3, 0, -0.42), pic="ks2-ardi", alt="ks2b-talk", cam=[(560, 900, 1.16), (570, 830, 1.34)], shake=3.0,
           faces=[dict(ARDI, mouth=WORRY, lean=lambda t, s: -2.0 * ramp(t, s.ev(3, 2), s.ev(3, 3, 0.2)), nod=lambda s: [(s.ev(3, 0, 0.15), 0.8), (s.ev(3, 3, 0.1), 0.9)])], bones={**SEAT, **HANDS})


# сцена itself
def aside(pic, alt, ep):
    """Тим отводит глаза: рот закрыт кусочком первой картинки."""
    return tools.adopt(pic, alt, (485, 807), (484, 816), 46, 24)


ITSELF = dict(name="itself", at=(4, 0, -0.14), pic="ks1b-talk", alt="ks1-yarn", paint=aside, use=dict(ellipses=[(484, 816, 48, 26)], blur=5), cam=[(470, 840, 1.34), (480, 800, 1.46)], shake=3.0,
              faces=[dict(TIM, lean=lambda t, s: -2.6 * ramp(t, s.ev(4, 0), s.ev(4, 1)) + 1.6 * bump(t, s.ev(4, 4, 0.1), 0.2, 0.5), nod=lambda s: [(s.ev(4, 5, 0.1), 0.6)],
                          mouth=dict(open="pic", soft=4, a=[(454, 815), (514, 815), (484, 805), (484, 813), (484, 824), (485, 866)], b=ASK["b"]))],
              bones={"clew": (CLEW["clew"][0], CLEW["clew"][1], lambda t, s: dict(rot=2.2 * sway(t, 4, 1.1), dy=10 * ramp(t, s.ev(4, 1), s.ev(4, 2, 0.3)))), "thread": CLEW["thread"], **drive(BACK)})


# сцена door
DOORCAT = {"paw": (dict(polys=[[(330, 950), (440, 950), (500, 1090), (440, 1150), (340, 1050)]], blur=22), (510, 1130), lambda t, s: dict(rot=6 * max(0.0, np.sin(2 * np.pi * 2.6 * t)) * ramp(t, 0.1, 0.3), dy=6 * max(0.0, np.sin(2 * np.pi * 2.6 * t)))),
           "head": (dict(ellipses=[(620, 980, 115, 110)], blur=30), (640, 1100), lambda t, s: dict(rot=1.6 * np.sin(2 * np.pi * 2.6 * t + 0.6) + 1.5 * sway(t, 4, 1.7))),
           "tail": (dict(ellipses=[(1000, 1480, 100, 90)], blur=30), (890, 1470), lambda t, s: dict(rot=6 * sway(t, 6, 0.8))),
           "chest": (dict(ellipses=[(720, 1240, 150, 130)], blur=46), (760, 1420), lambda t, s: dict(dy=-3 * K.breath(t, 1.9)))}
INDOOR = dict(pic=O + "my3-door", bones=DOORCAT, lamp=[(300, 1500, 500, 400, 0.10, (1.0, 0.88, 0.62))])
DOOR = dict(INDOOR, name="door", at=(5, 0, -0.18), cam=[(560, 1080, 1.10), (560, 1060, 1.20)], dust=(60, 500, 1000, 1500, 24, 0.22))


# сцена shut
SHUT = window("shut", (5, 2, -0.12), [0.5], cam=[(600, 960, 1.06), (620, 980, 1.20)])


# сцена bare
BARE = dict(INDOOR, name="bare", at=(5, 4, -0.12), cam=[(440, 1470, 1.44), (440, 1490, 1.62)], dust=(60, 900, 1000, 1800, 20, 0.22))


# сцена tell
TELL = dict(WHO, name="tell", at=(6, 0, -0.55), cam=[(575, 880, 1.24), (575, 810, 1.46)],
            faces=[dict(ARDI, mouth=WORRY, lean=lambda t, s: 1.2 * sway(t, 9, 2.4), nod=lambda s: [(s.ev(6, 0, 0.2), 0.6), (s.ev(6, 6, 0.1), 0.7)])])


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


BEAM = dict(pic=O + "my4-oldroom", dust=(40, 500, 900, 1650, 46, 0.30), rays=(K.Rays((-60, 470), angle=52, spread=24, length=1700, seed=9), 0.14), shake=0.6)
ROOM = dict(BEAM, name="room", at=(6, 7, -0.12), into=9, cam=[(540, 960, 1.02), (700, 950, 1.24)], post=sunny())


# сцена latch
LATCH = dict(BEAM, name="latch", at=(6, 10, -0.12), into=8, cam=[(740, 960, 1.34), (772, 890, 1.52)], post=sunny(x0=820))


# сцена bowl
BOWL = dict(BEAM, name="bowl", at=(6, 12, -0.14), into=8, cam=[(520, 1400, 1.30), (440, 1500, 1.56)], post=sunny(speed=0.62, x0=560))


# сцена dark
DARK = dict(BEAM, name="dark", at=(6, 22, -0.14), into=9, cam=[(480, 1180, 1.28), (545, 965, 1.04)], post=sunny(dim=0.38))


# сцена grave
GRAVE = dict(WHO, name="grave", at=(6, 25, -0.14), into=7, cam=[(575, 820, 1.42), (575, 790, 1.52)],
             faces=[dict(ARDI, mouth=WORRY, lean=lambda t, s: 2.0 * ramp(t, s.ev(6, 27), s.ev(6, "end")), nod=lambda s: [(s.ev(6, 28, 0.1), 0.6)])])


# сцена dog
def memory(f, t, cam, s):
    """Воспоминание: края светлеют, как в тёплой дымке."""
    return f + (np.array((255, 238, 208), np.float32) - f) * s.edge


def edge(s):
    Y, X = np.mgrid[0:1920, 0:1080].astype(np.float32)
    s.edge = (0.62 * np.clip(np.hypot((X - 540) / 640, (Y - 900) / 1080) - 0.62, 0, 1) ** 1.2 * 1.6).clip(0, 0.8)[..., None]


DOG = dict(name="dog", at=(7, 0, -0.18), pic=D + "it5-pour", alt=D + "it5b-nose", into=8, cam=[(520, 900, 1.10), (600, 970, 1.24)], init=edge, post=memory,
           faces=[dict(who=None, head=(385, 640, 250, 250), neck=(350, 870), body=(300, 1040, 180, 120), lean=lambda t, s: 1.8 * ramp(t, 0.2, 0.9))],
           swap=[dict(zone=dict(polys=[[(672, 1010), (1080, 1010), (1080, 1420), (790, 1420), (760, 1290), (672, 1230)]], blur=12), at=0.75, len=0.13)],
           bones={"shoe": (dict(polys=[[(330, 1170), (420, 1090), (620, 1100), (760, 1290), (720, 1380), (400, 1340)]], blur=30), (330, 1260), lambda t, s: dict(rot=-3.5 * bump(t, 0.5, 0.25, 0.9), dx=14 * ramp(t, 0.1, 0.5))),
                  "dog": (dict(ellipses=[(870, 1160, 190, 130)], blur=36), (930, 1330), lambda t, s: dict(rot=-4.0 * bump(t, 0.3, 0.3, 0.4) + 4.5 * ramp(t, 0.7, 1.1) + 1.4 * np.sin(2 * np.pi * 2.6 * t) * ramp(t, 1.0, 1.2), dx=12 * ramp(t, 0.7, 1.1)))},
           dust=(300, 900, 1000, 1700, 18, 0.16))


# сцена mine
MINE = dict(YARN, name="mine", at=(7, 4, -0.20), into=8, path=[(0, (475, 830, 1.44)), (lambda s: s.ev(7, 6), (480, 810, 1.52)), (lambda s: s.sec, (515, 900, 1.66))],
            faces=[dict(TIM, mouth=ASK, lean=lambda t, s: 3.0 * ramp(t, s.ev(7, 5), s.ev(7, 7, 0.2)))],
            bones={"clew": (CLEW["clew"][0], CLEW["clew"][1], lambda t, s: dict(rot=1.6 * sway(t, 4, 1.1) - 3 * ramp(t, s.ev(7, 5), s.ev(7, 6, 0.2)), dy=-10 * ramp(t, s.ev(7, 5), s.ev(7, 6, 0.2)))), "thread": CLEW["thread"], **drive(BACK)})


# сцена stop
STOP = dict(name="stop", at=(8, 0, -0.16), pic=O + "my5-stop", alt=O + "my5b-oh", cam=[(560, 860, 1.14), (570, 790, 1.36)], shake=5.0,
            use=dict(polys=[[(446, 812), (572, 812), (578, 880), (552, 926), (508, 936), (462, 924), (440, 880)]], blur=7),
            faces=[dict(who="second", head=(490, 650, 270, 270), neck=(500, 925), body=(480, 1080, 200, 110), live=1.0, nod=lambda s: [(s.ev(8, 0, 0.05), 1.2), (s.ev(8, 2, 0.05), 1.4)], lean=lambda t, s: 2.0 * sway(t, 5, 0.7),
                        mouth=dict(open="pic", a=[(471, 854), (550, 854), (511, 837), (511, 857), (511, 877), (508, 928)], b=[(454, 868), (561, 868), (508, 831), (508, 897), (508, 914), (508, 950)]))],
            bones={"hand": (dict(polys=[[(800, 640), (1078, 620), (1078, 960), (830, 965), (792, 910), (782, 840)]], blur=14), (840, 1010), lambda t, s: dict(rot=4.6 * np.sin(2 * np.pi * 2.7 * t) * (0.35 + bump(t, s.ev(8, 0, 0.1), 0.15, 0.7) + bump(t, s.ev(8, 2, 0.1), 0.15, 0.7)))),
                   "bag": (dict(polys=[[(790, 1020), (1080, 1020), (1080, 1330), (760, 1330)]], blur=40), (940, 1330), lambda t, s: dict(rot=2.2 * sway(t, 9, 0.5), dy=5 * sway(t, 11, 0.4))),
                   "samsa": (dict(ellipses=[(350, 1130, 120, 120)], blur=40), (200, 1150), lambda t, s: dict(rot=3.0 * sway(t, 7, 0.6))),
                   "road": (dict(boxes=[(0, 470, 200, 780), (720, 470, 980, 590)], blur=26, on="fon"), (540, 620), lambda t, s: dict(dy=3.0 * sway(t, 3, 0.35), dx=1.5 * sway(t, 13, 0.4)))})


# сцена run
def step(rot, ph, dx=0.0, dy=0.0):
    return lambda t, s: dict(rot=rot * np.sin(2 * np.pi * 2.6 * t + ph), dx=dx * np.sin(2 * np.pi * 2.6 * t + ph), dy=dy * np.cos(2 * np.pi * 2.6 * t + ph))


RUN = dict(name="run", at=(8, "end", 0.22), pic="ks3-run", into=5, path=[(0, (430, 1120, 1.16)), (lambda s: s.sec, (640, 960, 1.42))], shake=7.0,
           bones={"legL": (dict(polys=[[(200, 1420), (330, 1440), (330, 1560), (230, 1780), (60, 1780), (60, 1580)]], blur=34), (300, 1400), step(5.0, 0, 4, 6)),
                  "legR": (dict(polys=[[(340, 1440), (430, 1440), (500, 1600), (500, 1780), (340, 1780)]], blur=30), (370, 1400), step(-5.0, 0.3, -3, 6)),
                  "armL": (dict(polys=[[(190, 1080), (230, 1180), (150, 1400), (30, 1400), (30, 1280), (110, 1120)]], blur=34), (210, 1090), step(-6.0, 0.2)),
                  "armR": (dict(polys=[[(420, 1080), (560, 1100), (640, 1090), (640, 1220), (520, 1270), (410, 1190)]], blur=34), (420, 1120), step(5.0, 0.2)),
                  "boy": (dict(boxes=[(0, 680, 720, 1900)], blur=8, on="geroy"), (330, 1300), lambda t, s: dict(dy=-16 * abs(np.sin(2 * np.pi * 2.6 * t)) - 26 * t, dx=34 * t, rot=1.4 * np.sin(2 * np.pi * 2.6 * t))),
                  "cat": (dict(ellipses=[(915, 760, 55, 110)], blur=20), (915, 860), lambda t, s: dict(rot=3.0 * sway(t, 3, 0.9), dy=-5 * bump(t, 0.7, 0.15, 0.4))),
                  "bush": (dict(ellipses=[(1000, 1200, 90, 100)], blur=30), (1000, 1300), lambda t, s: dict(rot=2.5 * sway(t, 4, 1.1)))},
           wind=[(dict(ellipses=[(80, 480, 90, 260), (190, 600, 60, 160)], blur=40), 2.4, 60, 1.6)], dust=(60, 1500, 700, 1900, 26, 0.24))


# сцена wait
WAIT = window("wait", (9, 0, -1.32), [0.95], into=5, cam=[(700, 1080, 1.52), (712, 1060, 1.80)])


# сцена feed
FEED = dict(name="feed", at=(9, 0, -0.30), pic=O + "my6-feed", alt=O + "my6b-talk", into=6, cam=[(500, 1000, 1.10), (500, 960, 1.24)],
            faces=[dict(who="second", head=(480, 790, 225, 220), neck=(450, 1005), body=(380, 1180, 190, 130), loud=0.8, lean=lambda t, s: 2.4 * ramp(t, s.ev(9, 0), s.ev(9, 0, 0.6)), nod=lambda s: [(s.ev(9, 2, 0.1), 0.7)],
                        mouth=dict(open="alt", a=[(452, 942), (552, 968), (505, 974), (505, 976), (504, 985), (492, 1018)], b=[(461, 957), (533, 975), (500, 969), (498, 984), (497, 993), (490, 1023)]))],
            bones={"cathead": (dict(ellipses=[(620, 1530, 120, 105)], blur=34), (740, 1480), lambda t, s: dict(rot=-2.4 * max(0.0, np.sin(2 * np.pi * 3.0 * t)), dy=4 * max(0.0, np.sin(2 * np.pi * 3.0 * t)))),
                   "tail": (dict(polys=[[(880, 1060), (1060, 1060), (1060, 1340), (940, 1400), (880, 1260)]], blur=26), (970, 1400), lambda t, s: dict(rot=6 * sway(t, 5, 0.9))),
                   "pet": (dict(ellipses=[(780, 1320, 100, 60)], blur=28), (640, 1230), lambda t, s: dict(rot=2.6 * np.sin(2 * np.pi * 0.9 * t), dx=7 * np.sin(2 * np.pi * 0.9 * t))),
                   "belly": (dict(ellipses=[(850, 1440, 120, 90)], blur=36), (850, 1560), lambda t, s: dict(dy=-3 * K.breath(t, 1.8)))},
            lamp=[(380, 420, 420, 520, 0.10, (1.0, 0.92, 0.70))], dust=(200, 300, 1000, 1500, 26, 0.22))


# сцена hug
HUG = dict(name="hug", at=(9, "end", 0.22), pic="ks4-sorry", into=8, cam=[(560, 1000, 1.06), (590, 920, 1.24)], shake=0.8,
           faces=[dict(who=None, head=(530, 640, 290, 260), neck=(520, 900), body=(400, 1150, 190, 180), lean=lambda t, s: 2.2 * sway(t, 3, 2.1))],
           bones={"cathead": (dict(ellipses=[(762, 985, 118, 96)], blur=22), (720, 1090), lambda t, s: dict(rot=-1.0 * np.sin(2 * np.pi * 0.55 * t), dy=-2 * np.sin(2 * np.pi * 0.55 * t))),
                  "ear": (dict(ellipses=[(850, 905, 36, 40)], blur=12), (820, 940), lambda t, s: dict(rot=10 * bump(t, 0.9, 0.05, 0.16))),
                  "belly": (dict(ellipses=[(610, 1430, 150, 130)], blur=46), (610, 1580), lambda t, s: dict(dy=-4 * K.breath(t, 1.2))),
                  "stroke": (dict(ellipses=[(690, 1300, 120, 60)], blur=32), (820, 1240), lambda t, s: dict(rot=2.6 * np.sin(2 * np.pi * 0.7 * t), dx=6 * np.sin(2 * np.pi * 0.7 * t)))},
           lamp=[(250, 380, 420, 520, 0.10, (1.0, 0.92, 0.70))], dust=(150, 250, 1000, 1600, 30, 0.24))


# сцена count
def smiles(pic, alt, ep):
    """Закрытые улыбки обоих: у Тима — со старого кадра в машине, у Арди — с крыльца."""
    pic = tools.adopt(pic, alt, (486, 814), (261, 818), 58, 35, 0.84, 13.7)
    return tools.adopt(pic, K.load(ep.parent / "10-duba/frames/du1-porch.png"), (730, 871), (818, 820), 60, 35, 1.15, -8.8)


TIM3 = dict(who="second", head=(245, 640, 200, 205), neck=(250, 870), body=(190, 1010, 150, 110),
            mouth=dict(open="pic", soft=4, a=[(224, 796), (304, 816), (261, 816), (261, 818), (261, 827), (250, 872)], b=[(222, 799), (300, 817), (260, 806), (262, 832), (262, 840), (250, 876)]))
ARDI3 = dict(who="main", head=(850, 640, 190, 215), neck=(880, 880), body=(900, 1020, 150, 120),
             mouth=dict(open="pic", soft=4, a=[(771, 817), (863, 796), (816, 817), (816, 819), (816, 828), (819, 876)], b=[(772, 818), (864, 797), (818, 812), (820, 833), (818, 843), (820, 880)]))


def finger(words):
    return (dict(polys=[[(360, 890), (500, 890), (500, 1060), (420, 1110), (350, 1060)]], blur=24), (400, 1130), lambda t, s: dict(rot=sum(3 * bump(t, s.ev(n, i, 0.1), 0.10, 0.22) for n, i in words), dy=-7 * sum(bump(t, s.ev(n, i, 0.1), 0.10, 0.22) for n, i in words)))


PUSS = {"cathead": (dict(ellipses=[(300, 1235, 140, 120)], blur=22), (360, 1330), lambda t, s: dict(rot=2.6 * sway(t, 4, 1.3), dy=3.0 * max(0.0, np.sin(2 * np.pi * 2.4 * t)))),
        "belly": (dict(ellipses=[(570, 1290, 190, 110)], blur=50), (570, 1430), lambda t, s: dict(dy=-3.6 * K.breath(t, 1.9))),
        "tail": (dict(ellipses=[(815, 1380, 50, 90)], blur=24), (780, 1300), lambda t, s: dict(rot=5 * sway(t, 5, 0.8))),
        "paper": (dict(ellipses=[(665, 1440, 115, 75)], blur=20), (665, 1510), lambda t, s: dict(rot=1.8 * sway(t, 8, 0.5)))}
REAR = drive([(40, 360), (1060, 360), (1060, 620), (640, 640), (420, 640), (40, 560)])
FOUR = dict(pic="ks5-count", alt=O + "my7b-look", paint=smiles, use=dict(ellipses=[(261, 818, 60, 37), (818, 820, 62, 37)], blur=5), shake=3.0)
COUNT = dict(FOUR, name="count", at=(10, 0, -0.42), into=7, path=[(0, (540, 960, 1.0)), (lambda s: s.ev(10, 1, -0.1), (540, 980, 1.06)), (lambda s: s.ev(10, 3, -0.1), (400, 900, 1.24)), (lambda s: s.sec, (390, 890, 1.36))],
             faces=[dict(TIM3, lean=lambda t, s: 3.0 * bump(t, s.ev(10, 0, 0.1), 0.2, 0.5) + 3.4 * bump(t, s.ev(10, 2, 0.1), 0.2, 0.7), nod=lambda s: [(s.ev(10, i, 0.1), 0.9) for i in range(6)]), dict(ARDI3, lean=lambda t, s: -1.6 * sway(t, 5, 1.9))],
             bones={**PUSS, **REAR, "fingers": finger([(10, i) for i in range(6)])})


# сцена eaten
EATEN = dict(FOUR, name="eaten", at=(11, 0, -0.24), path=[(0, (760, 860, 1.40)), (lambda s: s.ev(11, 1, 0.15), (750, 850, 1.46)), (lambda s: s.ev(11, 2, 0.1), (560, 1190, 1.40)), (lambda s: s.sec, (480, 1200, 1.62))],
             faces=[dict(TIM3, lean=lambda t, s: 3.0 * ramp(t, s.ev(11, 1), s.ev(11, 2))), dict(ARDI3, lean=lambda t, s: -2.6 * ramp(t, s.ev(11, 2), s.ev(11, 3)), nod=lambda s: [(s.ev(11, 1, 0.1), 0.8), (s.ev(11, 4, 0.1), 0.8)])],
             bones={**PUSS, **REAR})


# сцена look
LOOK = dict(name="look", at=(11, "end", 0.40), pic=O + "my7-car", alt=O + "my7b-look", cam=[(500, 900, 1.22), (530, 930, 1.34)], shake=3.0,
            faces=[dict(who=None, head=(480, 690, 240, 235), neck=(480, 900), body=(470, 1060, 180, 120), lean=lambda t, s: -2.0 * ramp(t, 0.0, 0.25) + 3.4 * ramp(t, 0.95, 1.35))],
            swap=[dict(zone=dict(polys=[[(330, 590), (620, 590), (630, 800), (560, 866), (480, 880), (400, 862), (340, 780)]], blur=12), at=0.95, len=0.13, over=True)],
            bones={"cathead": (dict(ellipses=[(550, 1290, 115, 120)], blur=34), (600, 1380), lambda t, s: dict(rot=2.4 * sway(t, 4, 1.3) - 5 * ramp(t, 0.5, 0.8), dy=3.5 * max(0.0, np.sin(2 * np.pi * 2.4 * t)) * (1 - ramp(t, 0.4, 0.6)))),
                   "belly": (dict(ellipses=[(800, 1340, 170, 110)], blur=50), (800, 1480), lambda t, s: dict(dy=-3.4 * K.breath(t, 2.0))),
                   "road": (dict(boxes=[(700, 470, 1050, 660)], blur=28), (860, 560), lambda t, s: dict(dy=2.6 * sway(t, 3, 0.35), dx=-5 * t))})


# сцена конец
SHOTS = [PACK, FORGOT, YARN, WHO, ITSELF, DOOR, SHUT, BARE, TELL, ROOM, LATCH, BOWL, DARK, GRAVE, DOG, MINE, STOP, RUN, WAIT, FEED, HUG, COUNT, EATEN, LOOK]


def SOUND(s):
    s.bed("yard", ["pack"])
    s.bed("yard", ["forgot"], -3)
    s.bed("car", ["yarn", "itself"], 2)
    s.bed("room", ["door", "bare"], 3)
    s.bed("car", ["tell"], 2)
    s.bed("desert", ["room", "dark"], -2)
    s.bed("car", ["grave"], 2)
    s.bed("desert", ["dog"], -2)
    s.bed("car", ["mine"], 2)
    s.bed("car", ["stop"], 5)
    s.bed("yard", ["run"], 2)
    s.bed("room", ["wait", "hug"], 3)
    s.bed("car", ["count", "look"], 2)
    for k in range(4):
        s.put(s.at("yarn", 0.05 + 0.26 * k), s.rustle(0.22, 900, 5200), -33)
        s.put(s.at("door", 0.18 + 0.19 * k), s.rustle(0.12, 1500, 7000), -31)
    s.put(s.w(6, 10, 0.25), s.creak(0.7, 180), -33)
    s.put(s.w(6, 11, 0.25), s.thud(110, 0.05), -30)
    s.put(s.w(8, 2, -0.1), s.whoosh(0.6), -30)
    s.put(s.w(8, "end", 0.02), s.creak(0.3, 420), -30)
    a, b = s.spans["run"]
    for k in range(int((b - a) * 5.2)):
        s.put(a + 0.06 + k / 5.2, s.step(0.5), -25)
    s.put(s.at("feed", -0.18), s.creak(0.35, 260), -30)
    for k in range(6):
        s.put(s.at("feed", 0.35 + 0.31 * k), s.rustle(0.10, 1200, 4800), -33)
    a, b = s.spans["hug"]
    n = int((b - a) * 48000)                                  # кошка мурлычет
    x = np.arange(n) / 48000
    s.put(a, s.noise(b - a, 90, 420, -0.4) * (0.5 + 0.5 * np.sin(2 * np.pi * 25 * x)) ** 2 * (0.35 + 0.65 * np.sin(np.pi * x / 1.15) ** 2) * np.clip(x / 0.2, 0, 1) * np.clip((b - a - x) / 0.2, 0, 1), -27)
    s.put(s.w(11, 2, 0.1), s.rustle(0.4, 2500, 9000), -32)
    s.put(s.at("look", 0.55), s.lick(), -30)
