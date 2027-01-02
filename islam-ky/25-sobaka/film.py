"""Серия 6 «Собака», полная история: последний глоток → собака легла → хадис → вода из ботинка → «даже спасибо не сказала» → лай ведёт к роднику."""
import importlib.util
from pathlib import Path

import numpy as np

import kit as K
import tools
from kit import bump, ramp, sway

_s = importlib.util.spec_from_file_location("boot", Path(__file__).with_name("boot.py"))
boot = importlib.util.module_from_spec(_s)
_s.loader.exec_module(boot)

TAIL = 0.9
TITLE = None
O = "../../12-it/frames/"
CAPS = {
    1: ["*Бир ууртам*\\Nсуу калды.", "*Өзүмө да аз.*"],
    2: ["Карачы,", "ал да *суусап* турат."],
    3: ["Биз *шашып*\\Nжатабыз…"],
    4: ["*Тим!*", "Ал *турбай калды.*"],
    5: ["Пайгамбарыбыз\\NМухаммад,", "саллаллаху алейхи\\Nва саллам, айткан:", "бир *аял*", "*суусап* өлүп\\Nбараткан", "*итти* көргөн.", "*Бут кийимин*\\Nжоолугуна байлап,", "*кудуктан*\\Nсуу алып берген."],
    6: ["*Ошол үчүн*", "Аллах анын *күнөөсүн*\\N*кечирген.*"],
    7: ["*Мэ!*", "Менин *бут\\Nкийимимден* ич!"],
    8: ["*Рахмат да*\\Nайтпады…"],
    9: ["Арди, *жол кана?*"],
    10: ["*Уктуңбу?*", "*Үрүп жатат!*"],
    11: ["*Суу!*", "*Булак!*"],
    12: ["*Рахмат* айтканы\\Nушул окшойт."],
    13: ["Жүр, *үйгө кеттик!*"],
}
PLATE = [(5, 5, 5, None)]
HAZE = (dict(boxes=[(520, 540, 1080, 860), (0, 560, 90, 760)], blur=60), 1.9, 24, 5.0)        # дрожит раскалённый воздух
DUST = dict(dust=(100, 900, 1000, 1750, 26, 0.20))
BARK = [0.15, 0.62, 1.42, 1.88]                           # лай в сцене rock


def pant(t, rate=3.6):
    return tools.pant(t, rate)


# сцена walk
def front(pic, alt, ep):
    """Идут навстречу: открытый рот Арди — из машины («Кошка»), у Тима рот на картинке уже приоткрыт."""
    return tools.adopt(pic, K.load(ep.parent / "27-koshka/frames/ks2b-talk.png"), (553, 783), (676, 718), 28, 17, 0.58)


def stride(t, k=1.0):
    return np.sin(2 * np.pi * 1.25 * t) * k


TIM1 = dict(who="second", head=(285, 610, 165, 165), neck=(285, 770), body=(290, 920, 150, 150),
            mouth=dict(open="solo", soft=3, b=[(264, 727), (305, 727), (284, 722), (284, 730), (284, 735), (286, 760)]))
ARDI1 = dict(grab=1.0, who="main", head=(675, 610, 150, 170), neck=(675, 765), body=(680, 920, 150, 150),
             mouth=dict(open="alt", soft=3, a=[(655, 717), (696, 716), (676, 711), (676, 714), (676, 721), (677, 752)], b=[(656, 715), (697, 716), (676, 711), (676, 720), (676, 726), (676, 755)]))
WALKERS = {"tim": (dict(boxes=[(0, 380, 485, 1780)], blur=4), (290, 1700), lambda t, s: dict(dy=-9 * abs(stride(t)), rot=0.9 * stride(t))),
           "ardi": (dict(boxes=[(481, 380, 890, 1780)], blur=4), (680, 1700), lambda t, s: dict(dy=-9 * abs(stride(t + 0.13)), rot=-0.8 * stride(t + 0.13))),
           "legT": (dict(polys=[[(300, 1400), (440, 1400), (430, 1660), (300, 1660)]], blur=30), (360, 1300), lambda t, s: dict(dy=-7 * stride(t), rot=1.2 * stride(t))),
           "legA": (dict(polys=[[(580, 1400), (680, 1400), (680, 1640), (560, 1640)]], blur=30), (620, 1300), lambda t, s: dict(dy=7 * stride(t), rot=-1.2 * stride(t))),
           "bottle": (dict(ellipses=[(112, 1262, 52, 122)], blur=12), (120, 1130), lambda t, s: dict(rot=2.0 * stride(t + 0.1)))}
WALK = dict(name="walk", at=0, pic="sb1-walk", paint=front, path=[(0, (500, 960, 1.04)), (lambda s: s.ev(1, 2), (430, 900, 1.16)), (lambda s: s.sec, (400, 940, 1.24))], shake=2.6,
            faces=[dict(TIM1, nod=lambda s: [(s.ev(1, 0, 0.1), 0.7)]), dict(ARDI1, who=None)],
            bones={**WALKERS, "dog": (dict(boxes=[(880, 960, 1080, 1380)], blur=8, on="geroy"), (960, 1330), lambda t, s: dict(dy=-7 * abs(np.sin(2 * np.pi * 1.9 * t)), rot=2.0 * np.sin(2 * np.pi * 1.9 * t)))}, wind=[HAZE], **DUST)


# сцена hide
def mutter(pic, alt, ep):
    """Тим прячет бутылку: открытый рот — с кадра «даже спасибо не сказала»."""
    return tools.adopt(pic, K.load(ep / "frames/sb4-thanks.png"), (452, 637), (421, 652), 36, 22, 0.92, 7.5)


SITDOG = {"dog": (dict(head=(725, 1075, 135, 115)), (770, 1230), lambda t, s: dict(dy=3.5 * pant(t), rot=2.0 * sway(t, 5, 1.7))),
          "tongue": (dict(ellipses=[(648, 1135, 46, 50)], blur=12), (680, 1100), lambda t, s: dict(dy=6.0 * pant(t))),
          "chest": (dict(ellipses=[(740, 1380, 120, 150)], blur=40), (760, 1560), lambda t, s: dict(dx=-2.6 * pant(t)))}
HIDE = dict(name="hide", at=(1, 4, -0.22), pic="sb2-hide", paint=mutter, cam=[(480, 940, 1.10), (440, 880, 1.24)],
            faces=[dict(who="second", head=(385, 500, 205, 210), neck=(400, 720), body=(350, 940, 170, 190), lean=lambda t, s: 2.4 * ramp(t, 0.1, 0.5),
                        mouth=dict(open="alt", soft=3, a=[(395, 651), (446, 656), (422, 650), (422, 652), (422, 660), (412, 697)], b=[(395, 651), (446, 656), (422, 645), (421, 655), (420, 661), (412, 698)]))],
            bones={**SITDOG, "stash": (dict(polys=[[(40, 1060), (262, 1060), (262, 1300), (40, 1300)]], blur=14, on="fon"), (250, 1090), lambda t, s: dict(rot=12 * (1 - ramp(t, 0.0, 0.35)), dx=-18 * (1 - ramp(t, 0.0, 0.35))))}, wind=[HAZE], **DUST)


# сцена dog
DOG = dict(name="dog", at=(2, 0, -0.16), pic=O + "it2-dog", cam=[(560, 830, 1.06), (530, 770, 1.17)],
           bones={"head": (dict(head=(615, 650, 270, 320)), (680, 1060), lambda t, s: dict(dy=5.5 * pant(t), rot=2.2 * ramp(t, 0.1, 0.8) + 0.9 * sway(t, 3, 2.0))),
                  "tongue": (dict(polys=[[(380, 850), (560, 880), (560, 1050), (380, 1050)]], blur=18), (470, 860), lambda t, s: dict(dy=11 * pant(t), rot=1.6 * pant(t))),
                  "earL": (dict(ellipses=[(275, 540, 62, 130)], blur=20), (330, 430), lambda t, s: dict(rot=3.5 * bump(t, 0.55, 0.08, 0.2) + 0.9 * sway(t, 4, 1.3))),
                  "earR": (dict(ellipses=[(880, 590, 75, 160)], blur=22), (790, 440), lambda t, s: dict(rot=-3.5 * bump(t, 1.2, 0.08, 0.2) - 0.9 * sway(t, 7, 1.4))),
                  "chest": (dict(ellipses=[(620, 1230, 250, 160)], blur=60), (620, 1500), lambda t, s: dict(dy=-3.0 * pant(t)))},
           wind=[(dict(boxes=[(0, 0, 1080, 360)], blur=70), 2.2, 60, 1.9)], dust=(100, 500, 1000, 1600, 22, 0.18))


# сцена hurry
HURRY = dict(HIDE, name="hurry", at=(3, 0, -0.24), cam=[(420, 820, 1.42), (415, 790, 1.54)], bones=SITDOG,
             faces=[dict(HIDE["faces"][0], lean=lambda t, s: -2.6 * ramp(t, s.ev(3, 1), s.ev(3, "end")), nod=lambda s: [(s.ev(3, 1, 0.1), 0.7)])])


# сцена lie
AWAY = {"backT": (dict(boxes=[(310, 330, 530, 1060)], blur=34), (410, 1050), lambda t, s: dict(dy=-5 * abs(stride(t)) * (1 - ramp(t, s.ev(4, 0), s.ev(4, 0, 0.3))), rot=0.8 * stride(t) * (1 - ramp(t, s.ev(4, 0), s.ev(4, 0, 0.3))))),
        "backA": (dict(boxes=[(570, 320, 790, 1060)], blur=34), (690, 1050), lambda t, s: dict(dy=-5 * abs(stride(t + 0.2)) * (1 - ramp(t, s.ev(4, 0), s.ev(4, 0, 0.3))), rot=-0.8 * stride(t + 0.2) * (1 - ramp(t, s.ev(4, 0), s.ev(4, 0, 0.3)))))}
FAINT = {"side": (dict(ellipses=[(640, 1350, 260, 140)], blur=56), (640, 1540), lambda t, s: dict(dy=-5.5 * K.breath(t, 1.5))),
         "muzzle": (dict(ellipses=[(370, 1540, 140, 130)], blur=40), (480, 1560), lambda t, s: dict(dy=-3 * K.breath(t, 1.5), rot=0.8 * sway(t, 3, 2.3))),
         "paw": (dict(ellipses=[(760, 1660, 110, 60)], blur=26), (640, 1600), lambda t, s: dict(rot=-3 * bump(t, 0.5, 0.12, 0.4)))}
LIE = dict(name="lie", at=(3, "end", 0.26), pic="sb3-lie", path=[(0, (540, 1340, 1.34)), (0.55, (540, 1320, 1.34)), (lambda s: s.ev(4, 0, -0.1), (540, 940, 1.06)), (lambda s: s.sec, (520, 1180, 1.30))], bones={**AWAY, **FAINT}, wind=[HAZE], **DUST)


# сцена tell
TELL = dict(name="tell", at=(5, 0, -0.30), pic="sb1-walk", alt="sb2-hide", paint=front, cam=[(625, 690, 2.0), (620, 680, 2.10)], shake=0.8,
            faces=[dict(ARDI1, lean=lambda t, s: 1.2 * sway(t, 9, 2.4), nod=lambda s: [(s.ev(5, 0, 0.2), 0.6), (s.ev(5, 6, 0.1), 0.7)]), dict(TIM1, who=None, mouth=None)], wind=[HAZE])


# сцена well
BUSH = [(dict(ellipses=[(120, 680, 130, 170), (1010, 650, 90, 130), (60, 1640, 130, 210), (1030, 1660, 90, 170), (1000, 880, 90, 90)], blur=36), 3.4, 46, 2.2), (dict(boxes=[(0, 480, 1080, 640)], blur=50), 1.5, 24, 5.0)]
WELL = dict(name="well", at=(5, 7, -0.12), pic=O + "it3-well", into=8, cam=[(640, 1480, 1.52), (470, 1180, 1.24)], shake=1.2, wind=BUSH, dust=(50, 900, 1050, 1850, 34, 0.24))


# сцена shoe
def wet(f, t, c, s):
    f = tools.drop(f, c, t + 0.3, 752, 1392, 1668, period=1.15, r=6)
    return tools.drop(f, c, t + 0.95, 706, 1400, 1560, period=1.55, r=4.5)


SHOE = dict(name="shoe", at=(5, 14, -0.14), pic=O + "it4-shoe", into=6, cam=[(560, 1010, 1.05), (640, 1000, 1.20)], shake=0.8, post=wet,
            wind=[(dict(ellipses=[(745, 862, 95, 46)], blur=14), 3.2, 30, 4.2), (dict(boxes=[(0, 0, 1080, 260)], blur=60), 2.0, 60, 1.6)],
            bones={"rope": (dict(polys=[[(930, 690), (1080, 660), (1080, 960), (980, 920)]], blur=26), (900, 690), lambda t, s: dict(rot=2.2 * sway(t, 3, 1.5)))}, dust=(100, 200, 1000, 1400, 20, 0.20))


# сцена light
LIGHT = dict(name="light", at=(6, 0, -0.30), pic=O + "it3-well", into=9, cam=[(555, 1080, 1.20), (560, 810, 1.20)], shake=0.6, wind=BUSH, dust=(50, 300, 1050, 1500, 40, 0.26),
             rays=(K.Rays((560, -260), angle=90, spread=46, length=1900, seed=11), 0.16), lamp=[(560, 120, 900, 620, 0.10, (1.0, 0.86, 0.58))])


# сцена choice
CHOICE = dict(name="choice", at=(6, "end", 0.16), pic=O + "it1-heat", alt=O + "it1b-ask", into=6, cam=[(470, 880, 1.16), (480, 880, 1.28)],
              faces=[dict(who=None, head=(355, 600, 250, 245), neck=(330, 830), body=(260, 1000, 170, 120), lean=lambda t, s: 2.6 * ramp(t, 0.45, 0.85))],
              swap=[dict(zone=dict(ellipses=[(372, 682, 58, 52), (474, 692, 52, 52)], blur=5), at=0.50, len=0.08)],
              bones={"bottle": (dict(polys=[[(430, 870), (600, 860), (600, 1230), (390, 1240)]], blur=30), (490, 1110), lambda t, s: dict(rot=3.0 * sway(t, 6, 1.1))),
                     "dog": (dict(head=(865, 1185, 150, 110)), (890, 1340), lambda t, s: dict(dy=3.5 * pant(t), rot=-2.4 * ramp(t, 0.6, 1.0))),
                     "tongue": (dict(ellipses=[(728, 1290, 50, 50)], blur=12), (760, 1262), lambda t, s: dict(dy=5.0 * pant(t, 3.4)))}, wind=[HAZE], **DUST)


# сцена pour
def grin(pic, ep):
    """Тим поит собаку: закрытая улыбка — от миски мышонка («Мышык»)."""
    return tools.adopt(pic, K.load(ep.parent / "09-myshyk/frames/my6-feed.png"), (498, 966), (428, 824), 80, 34, 1.1, -7.2, blur=4)


POUR = dict(name="pour", at=(7, 0, -0.20), pic=O + "it5-pour", alt=O + "it5b-nose", shut=grin, cam=[(480, 900, 1.08), (580, 1000, 1.26)],
            faces=[dict(who="second", head=(385, 640, 250, 250), neck=(350, 870), body=(300, 1040, 180, 120), lean=lambda t, s: 1.8 * ramp(t, s.ev(7, 1), s.ev(7, 1, 0.4)), nod=lambda s: [(s.ev(7, 0, 0.1), 0.8), (s.ev(7, 4, 0.05), 1.0)],
                        mouth=dict(open="pic", soft=4, a=[(374, 803), (472, 824), (431, 831), (431, 832), (431, 841), (424, 884)], b=[(372, 798), (474, 821), (426, 812), (430, 838), (432, 848), (425, 890)]))],
            bones={"shoe": (dict(polys=[[(330, 1170), (420, 1090), (590, 1130), (750, 1285), (720, 1380), (400, 1340)]], blur=18), (330, 1260),
                            lambda t, s: dict(rot=-3.0 * bump(t, s.ev(7, 0, 0.12), 0.18, 0.5) - 3.5 * bump(t, s.ev(7, 4, 0.05), 0.15, 0.8), dx=14 * ramp(t, s.ev(7, 1), s.ev(7, 1, 0.4)))),
                   "dog": (dict(head=(865, 1150, 165, 115)), (930, 1330), lambda t, s: dict(rot=-4.0 * bump(t, s.ev(7, 1, 0.1), 0.3, 0.7) + 4.5 * ramp(t, s.ev(7, 4, 0.10), s.ev(7, 4, 0.5)) + 1.8 * np.sin(2 * np.pi * 3.0 * t) * ramp(t, s.ev(7, 4, 0.4), s.ev(7, 4, 0.6)),
                                                                                                          dx=-16 * bump(t, s.ev(7, 1, 0.1), 0.3, 0.7) + 12 * ramp(t, s.ev(7, 4, 0.10), s.ev(7, 4, 0.5))))},
            swap=[dict(zone=dict(polys=[[(672, 1010), (1080, 1010), (1080, 1420), (790, 1420), (760, 1290), (672, 1230)]], blur=12), at=lambda s: s.ev(7, 4, 0.14), len=0.13)], wind=[HAZE], dust=(300, 900, 1000, 1700, 18, 0.16))


# сцена thanks
def numb(pic, alt, ep):
    """«Даже спасибо не сказала»: закрытый рот — с кадра, где Тим прячет бутылку."""
    return tools.adopt(pic, alt, (421, 653), (453, 640), 47, 29, 1.09, -7.5, blur=5)


THANKS = dict(name="thanks", at=(7, "end", 0.55), pic="sb4-thanks", alt="sb2-hide", paint=numb, use=dict(ellipses=[(453, 640, 50, 32)], blur=4), into=6,
              path=[(0, (660, 900, 1.12)), (lambda s: s.ev(8, 0, -0.5), (640, 880, 1.16)), (lambda s: s.ev(8, 0), (500, 790, 1.34)), (lambda s: s.sec, (480, 760, 1.46))],
              faces=[dict(who="second", head=(390, 480, 210, 205), neck=(390, 695), body=(380, 900, 150, 170), lean=lambda t, s: 2.6 * ramp(t, 0.2, 0.8) - 2.0 * ramp(t, s.ev(8, 2), s.ev(8, "end", 0.3)), nod=lambda s: [(s.ev(8, 2, 0.1), 0.6)],
                          mouth=dict(open="pic", soft=3, a=[(424, 643), (480, 638), (453, 635), (453, 637), (453, 646), (455, 690)], b=[(426, 641), (480, 638), (452, 630), (452, 641), (452, 647), (455, 690)]))],
              bones={"dog": (dict(boxes=[(726, 840, 1080, 1290)], blur=8, on="geroy"), (900, 1200), lambda t, s: dict(dx=15 * t, dy=-9 * t - 6 * abs(np.sin(2 * np.pi * 1.9 * t)), rot=1.6 * np.sin(2 * np.pi * 1.9 * t))),
                     "tail": (dict(ellipses=[(1010, 920, 46, 80)], blur=16, on="geroy"), (985, 1000), lambda t, s: dict(rot=12 * np.sin(2 * np.pi * 2.4 * t))),
                     "shoe": (dict(polys=[[(90, 1220), (238, 1220), (226, 1540), (80, 1540)]], blur=12), (190, 1200), lambda t, s: dict(rot=1.2 * sway(t, 4, 1.4))),
                     "bottle": (dict(ellipses=[(640, 970, 80, 150)], blur=26), (590, 1000), lambda t, s: dict(rot=-5 * ramp(t, s.ev(8, 0), s.ev(8, 1)) + 1.4 * sway(t, 6, 1.9)))}, wind=[HAZE], **DUST)


# сцена lost
YY, XX = np.mgrid[0:1920, 0:1080].astype(np.float32)


def storm(f, t, c, s):
    """Ветер несёт пыль, тропы не видно."""
    n = K.noise((XX + 420 * t) / 260, (YY - 40 * t) / 150, 3) * 0.6 + K.noise((XX + 620 * t) / 110, (YY - 30 * t) / 80, 9) * 0.4
    m = np.clip(0.30 + 0.55 * n, 0, 0.8) * np.clip(0.55 + np.abs(YY - 820) / 1100, 0, 1)
    return f + (np.array((222, 190, 150), np.float32) - f) * (m * 0.85)[..., None]


LOST = dict(name="lost", at=(9, 0, -0.95), pic="sb1-walk", paint=front, into=9, cam=[(470, 690, 1.50), (430, 680, 1.62)], shake=2.6, post=storm,
            faces=[dict(TIM1, live=1.1, lean=lambda t, s: -3.0 * bump(t, 0.5, 0.25, 0.5) + 3.0 * ramp(t, s.ev(9, 1), s.ev(9, 2, 0.1)), nod=lambda s: [(s.ev(9, 2, 0.1), 0.8)]), dict(ARDI1, who=None, lean=lambda t, s: 2.4 * sway(t, 5, 1.4))],
            bones={k: WALKERS[k] for k in ("tim", "ardi")})


# сцена hear
HEAR = dict(LOST, name="hear", at=(10, 0, -0.50), into=0, cam=[(625, 690, 1.96), (635, 680, 2.10)], bones={"ardi": WALKERS["ardi"]},
            faces=[dict(ARDI1, lean=lambda t, s: 4.2 * ramp(t, 0.05, 0.35), nod=lambda s: [(s.ev(10, 1, 0.1), 1.0)]), dict(TIM1, who=None, mouth=None, lean=lambda t, s: 3.0 * ramp(t, s.ev(10, 0), s.ev(10, 1)))])


# сцена rock
def woof(t):
    return max(bump(t, a, 0.06, 0.14) for a in BARK)


def sparkle(f, t, c, s):
    """Внизу у камня бежит вода: бегут блики."""
    return tools.drop(f, c, t + 0.2, 640, 1560, 1640, period=0.5, r=6)


ROCK = dict(name="rock", at=(10, "end", 0.14), pic="sb5-rock", path=[(0, (620, 760, 1.20)), (lambda s: s.ev(11, 0, -0.1), (620, 800, 1.24)), (lambda s: s.ev(11, 0, 0.35), (640, 1400, 1.34)), (lambda s: s.sec, (640, 1440, 1.44))], post=sparkle,
            bones={"head": (dict(head=(712, 480, 145, 140)), (680, 640), lambda t, s: dict(dy=-16 * woof(t), rot=-5 * woof(t) + 1.2 * sway(t, 3, 1.3))),
                   "jaw": (dict(ellipses=[(715, 552, 42, 40)], blur=12), (715, 500), lambda t, s: dict(dy=8 * woof(t) + 2 * pant(t))),
                   "chest": (dict(ellipses=[(640, 720, 150, 170)], blur=50), (620, 940), lambda t, s: dict(dy=-5 * woof(t), dx=3 * woof(t))),
                   "tail": (dict(polys=[[(170, 410), (290, 470), (350, 610), (290, 670), (190, 600)]], blur=26), (350, 630), lambda t, s: dict(rot=8 * np.sin(2 * np.pi * 2.6 * t)))},
            wind=[(dict(boxes=[(0, 1400, 1080, 1720)], blur=40), 2.4, 40, 2.6), (dict(boxes=[(380, 1640, 1080, 1920)], blur=40), 4.2, 34, 3.4), (dict(boxes=[(0, 900, 300, 1200), (900, 1000, 1080, 1300)], blur=40), 2.6, 44, 2.0)])


# сцена spring
def drips(f, t, c, s):
    for k, (x, y0, y1, p) in enumerate(((330, 1010, 1330, 0.52), (390, 1020, 1380, 0.66), (355, 1000, 1290, 0.81), (660, 1010, 1330, 0.55), (705, 1020, 1360, 0.73), (685, 1000, 1290, 0.62))):
        f = tools.drop(f, c, t + 0.19 * k, x, y0, y1, period=p, r=6)
    return f


SPRING = dict(name="spring", at=(11, 1, -0.14), pic="sb6-spring", path=[(0, (540, 980, 1.02)), (lambda s: s.ev(11, "end", 0.5), (540, 960, 1.14)), (lambda s: s.sec, (640, 1220, 1.34))], post=drips,
              faces=[dict(who=None, head=(355, 720, 185, 180), neck=(330, 900), body=(280, 1000, 140, 120), lean=lambda t, s: 2.6 * np.sin(2 * np.pi * 0.7 * t)), dict(who=None, head=(745, 640, 160, 175), neck=(770, 820), body=(800, 930, 140, 110), lean=lambda t, s: -2.6 * np.sin(2 * np.pi * 0.7 * t + 1.2))],
              bones={"lap": (dict(ellipses=[(750, 1590, 140, 150)], blur=36), (880, 1480), lambda t, s: dict(dy=7 * max(0.0, np.sin(2 * np.pi * 3.2 * t)), rot=1.6 * np.sin(2 * np.pi * 3.2 * t))),
                     "handT": (dict(polys=[[(345, 925), (400, 912), (480, 890), (505, 930), (475, 1000), (380, 1010), (330, 985)]], blur=12), (330, 1040), lambda t, s: dict(dy=-4 * max(0.0, np.sin(2 * np.pi * 0.7 * t)))),
                     "handA": (dict(ellipses=[(680, 940, 100, 52)], blur=16), (720, 1030), lambda t, s: dict(dy=-4 * max(0.0, np.sin(2 * np.pi * 0.7 * t + 1.2))))},
              wind=[(dict(polys=[[(480, 850), (620, 850), (660, 1400), (900, 1500), (900, 1900), (100, 1900), (100, 1650), (420, 1450)]], blur=40), 4.6, 36, 3.6), (dict(boxes=[(0, 500, 200, 900), (900, 700, 1080, 1100)], blur=40), 2.4, 44, 2.0)])


# сцена home
def homeward(pic, alt, ep):
    """Домой: на левую ногу Тима вернулся второй ботинок, рты закрыты — у Тима со второй картинки, у Арди с крыльца."""
    walk = K.load(ep / "frames/sb1-walk.png")
    a = alt.copy()                                         # alt: сжатые рты для спокойного лица + открытый рот Арди
    shut = tools.adopt(pic, alt, (340, 738), (338, 755), 52, 29)
    shut = tools.adopt(shut, K.load(ep.parent / "10-duba/frames/du1-porch.png"), (730, 866), (786, 722), 42, 24, 0.80, -5.5)
    a.paste(shut.crop((240, 690, 860, 800)), (240, 690))
    pic.paste(boot.shod(pic, walk), (0, 0))
    return a


SHUT = dict(ellipses=[(338, 755, 54, 31), (786, 722, 44, 26)], blur=4)
TIM7 = dict(who="second", head=(315, 640, 185, 180), neck=(320, 825), body=(330, 970, 150, 130),
            mouth=dict(open="pic", soft=3, a=[(296, 744), (378, 753), (343, 758), (343, 760), (343, 768), (345, 804)], b=[(299, 746), (377, 752), (340, 752), (345, 769), (345, 776), (345, 807)]))
ARDI7 = dict(who="main", head=(800, 610, 170, 205), neck=(830, 800), body=(840, 950, 160, 150),
             mouth=dict(open="pic", soft=3, a=[(754, 722), (821, 711), (786, 720), (786, 722), (786, 730), (790, 768)], b=[(757, 722), (817, 712), (786, 720), (787, 732), (787, 738), (791, 769)]))
STROLL = {"tim": (dict(polys=[[(0, 380), (560, 380), (560, 1040), (440, 1190), (430, 1260), (430, 1830), (0, 1830)]], blur=10), (290, 1760), lambda t, s: dict(dy=-9 * abs(stride(t)), rot=0.9 * stride(t))),
          "ardi": (dict(polys=[[(605, 330), (1080, 330), (1080, 1830), (655, 1830), (655, 1190), (630, 1090), (605, 800)]], blur=10), (830, 1760), lambda t, s: dict(dy=-9 * abs(stride(t + 0.13)), rot=-0.8 * stride(t + 0.13))),
          "hang": (dict(polys=[[(0, 1060), (120, 1060), (158, 1360), (0, 1360)]], blur=12), (70, 1000), lambda t, s: dict(rot=2.0 * stride(t * 0.8 + 0.2))),
          "dog": (dict(ellipses=[(530, 1240, 140, 112)], blur=22), (590, 1380), lambda t, s: dict(dy=-5 * abs(np.sin(2 * np.pi * 1.9 * t)) + 3 * pant(t), rot=2.0 * sway(t, 5, 1.2))),
          "tongue": (dict(ellipses=[(425, 1262, 40, 40)], blur=10), (450, 1235), lambda t, s: dict(dy=5 * pant(t))),
          "body": (dict(ellipses=[(600, 1480, 140, 150)], blur=40), (600, 1700), lambda t, s: dict(dy=-5 * abs(np.sin(2 * np.pi * 1.9 * t + 0.5))))}


def wetboot(f, t, c, s):
    f = tools.drop(f, c, t + 0.2, 62, 1330, 1745, period=0.9, r=6)
    return tools.drop(f, c, t + 0.7, 108, 1320, 1735, period=1.25, r=5)


EVENING = dict(pic="sb7-home", alt="sb7b-talk", paint=homeward, use=SHUT, bones=STROLL, post=wetboot, shake=2.4, wind=[(dict(ellipses=[(60, 560, 110, 280), (420, 690, 50, 90), (1040, 680, 60, 130)], blur=40), 2.2, 56, 1.7)], lamp=[(540, 420, 700, 420, 0.06, (1.0, 0.80, 0.52))], dust=(100, 900, 1000, 1700, 24, 0.20))
HOME = dict(EVENING, name="home", at=(12, 0, -0.62), into=9, path=[(0, (540, 960, 1.0)), (lambda s: s.ev(12, 0, -0.1), (640, 900, 1.12)), (lambda s: s.ev(12, 3), (720, 860, 1.36)), (lambda s: s.sec, (725, 860, 1.40))],
            faces=[dict(ARDI7, lean=lambda t, s: -2.0 * ramp(t, s.ev(12, 0), s.ev(12, 1)), nod=lambda s: [(s.ev(12, 0, 0.1), 0.8), (s.ev(12, 3, 0.1), 0.7)]), dict(TIM7, lean=lambda t, s: 2.0 * ramp(t, s.ev(12, 1), s.ev(12, 2)))])


# сцена letsgo
LETSGO = dict(EVENING, name="letsgo", at=(13, 0, -0.18), path=[(0, (400, 880, 1.36)), (lambda s: s.ev(13, "end"), (400, 900, 1.30)), (lambda s: s.sec, (510, 1060, 1.12))],
              faces=[dict(TIM7, nod=lambda s: [(s.ev(13, 0, 0.1), 1.0), (s.ev(13, 2, 0.1), 0.9)], lean=lambda t, s: 2.6 * ramp(t, s.ev(13, 1), s.ev(13, 2))), dict(ARDI7, lean=lambda t, s: -2.0 * sway(t, 5, 1.8))])


# сцена stay
def shod2(pic, alt, ep):
    pic.paste(boot.shod(pic, K.load(ep / "frames/sb1-walk.png"), -4, 71), (0, 0))
    return alt


STAY = dict(EVENING, name="stay", at=(13, "end", 1.05), pic="sb7b-talk", alt="sb7-home", paint=shod2, use=dict(ellipses=[(20, 20, 4, 4)], blur=1), into=8, cam=[(520, 1130, 1.20), (500, 1180, 1.46)],
            faces=[dict(who=None, head=(315, 640, 185, 180), neck=(320, 825), body=(330, 970, 150, 130)), dict(who=None, head=(800, 600, 170, 205), neck=(830, 800), body=(840, 950, 160, 150))])


# сцена конец
SHOTS = [WALK, HIDE, DOG, HURRY, LIE, TELL, WELL, SHOE, LIGHT, CHOICE, POUR, THANKS, LOST, HEAR, ROCK, SPRING, HOME, LETSGO, STAY]


def woof_sound(s, f0=430, sec=0.20, low=False):
    """«Гав»: звонкий срыв высоты через собачьи форманты, с хрипом."""
    n = int(sec * 48000)
    x = np.arange(n) / 48000
    f = f0 * (0.62 + 0.75 * np.exp(-((x - 0.045) / 0.045) ** 2) - 0.9 * x)
    ph = 2 * np.pi * np.cumsum(f) / 48000 + 0.5 * np.sin(2 * np.pi * 63 * x)
    src = sum(np.sin(k * ph) / k ** 0.7 for k in range(1, 16)) + 0.55 * s.noise(sec, 400, 5000, -0.4)[:n]
    F = np.fft.rfftfreq(n, 1 / 48000)
    shape = np.exp(-((F - 760) / 300) ** 2) + 0.75 * np.exp(-((F - 1500) / 380) ** 2) + 0.25 * np.exp(-((F - 2900) / 700) ** 2)
    if low:
        shape *= 1 / (1 + (F / 1100) ** 4)
    y = np.fft.irfft(np.fft.rfft(src) * shape, n) * np.clip(x / 0.012, 0, 1) * np.clip((sec - x) / 0.10, 0, 1)
    out = np.concatenate([y, np.zeros(24000)])
    for d, g in ((0.11, 0.22), (0.23, 0.12), (0.37, 0.06)):   # степь отвечает эхом
        i = int(d * 48000)
        out[i:i + n] += y * g * (2.0 if low else 1.0)
    return out


def SOUND(s):
    s.bed("desert", ["walk", "tell"])
    s.bed("desert", ["well", "light"], 1)
    s.bed("desert", ["choice", "thanks"])
    s.bed("desert", ["lost", "hear"], 6)
    s.bed("yard", ["rock", "spring"], 2)
    s.bed("orchard", ["home", "stay"], 2)
    for shot in ("walk", "lost", "home", "letsgo"):           # шаги по дороге
        a, b = s.spans[shot]
        for k in range(int((b - a) * 2.5)):
            s.put(a + 0.1 + k / 2.5, s.step(0.6), -32)
            s.put(a + 0.22 + k / 2.5, s.step(0.5), -35)
    s.put(s.at("hide", 0.05), s.rustle(0.25, 1500, 6000), -33)
    s.put(s.at("dog", 0.1), s.pant(1.5), -35)
    s.put(s.at("lie", 0.0), s.thud(80, 0.08), -27)
    s.put(s.w(5, 18, 0.1), s.splash(0.5), -33)
    s.put(s.w(7, 1, -0.3), s.pour(1.0), -30)
    for k in range(7):
        s.put(s.w(7, 4, 0.45 + 0.17 * k), s.lick(), -33)
    for d in (-1.0, -0.62):                                   # далёкий лай до реплики и после неё
        s.put(s.w(10, 0, d + 0.45), woof_sound(s, 420, 0.19, True), -30)
    for a in BARK:
        s.put(s.at("rock", a), woof_sound(s, 440, 0.20), -23)
    a, b = s.spans["rock"][0], s.spans["spring"][1]
    n = int((b - a) * 48000)
    s.put(a, s.noise(b - a, 500, 5200, -0.5)[:n] * s.slow(n, 9, 0.45) * np.clip(np.arange(n) / 24000, 0.25, 1) * np.clip((n - np.arange(n)) / 12000, 0, 1), -24)
    for k in range(9):
        s.put(s.at("spring", 0.15 + 0.31 * k), s.lick(), -33)
        s.put(s.at("spring", 0.05 + 0.27 * k), s.drip(820 + 130 * (k % 4)), -34)
    s.put(s.at("stay", 0.55), woof_sound(s, 450, 0.18), -28)
