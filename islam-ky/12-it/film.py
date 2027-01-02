"""«Собака»: последний глоток воды — себе или собаке? Вода из башмака, хадис про женщину у колодца."""
import kit as K
from kit import bump, ramp, sway

import tools as U

TAIL = 1.0
TITLE = None
CAPS = {
    1: ["*Бир ууртам*\\Nсуу калды.", "*Өзүм* ичейинби", "же *итке*\\Nберейинби?"],
    2: ["Карачы,", "ал да *суусап* турат."],
    3: ["Пайгамбарыбыз\\NМухаммад,", "саллаллаху алейхи\\Nва саллам, айткан:", "бир *аял*", "*суусап* өлүп\\Nбараткан", "*итти* көргөн.", "*Бут кийимин*\\Nжоолугуна байлап,", "*кудуктан*\\Nсуу алып берген."],
    4: ["*Ошол үчүн*", "Аллах анын *күнөөсүн*\\N*кечирген.*"],
    5: ["*Мэ!*", "Менин *бут\\Nкийимимден* ич!"],
    6: ["*Тим…*", "*Идиш* бар.", "*Суу* да бар."],
}
PLATE = [(3, 5, 3, None)]
HAZE = (dict(boxes=[(520, 540, 1080, 860), (0, 560, 90, 760)], blur=60), 1.9, 24, 5.0)        # дрожит раскалённый воздух
pulse = lambda f, t, a, d=0.2, e=0.45: f * bump(t, a, d, e)      # noqa: E731


# сцена heat
HEAT = dict(name="heat", at=0, pic="it1-heat", alt="it1b-ask", cam=[(430, 900, 1.05), (520, 900, 1.16)],
            faces=[dict(who="second", head=(355, 600, 250, 245), neck=(330, 830), body=(260, 1000, 170, 120), lean=lambda t, s: 2.4 * ramp(t, s.ev(1, 6, -0.25), s.ev(1, 6, 0.25)) - 1.4 * bump(t, s.ev(1, 4, 0.1), 0.25, 0.6),
                        mouth=dict(open="alt", a=[(379, 786), (438, 789), (410, 784), (410, 787), (410, 797), (396, 834)], b=[(368, 772), (443, 784), (408, 777), (410, 796), (411, 805), (395, 837)]))],
            swap=[dict(zone=dict(ellipses=[(372, 682, 58, 52), (474, 692, 52, 52)], blur=5), at=lambda s: s.ev(1, 6, -0.20), len=0.08)],
            bones={"bottle": (dict(polys=[[(430, 870), (600, 860), (600, 1230), (390, 1240)]], blur=30), (490, 1110), lambda t, s: dict(rot=3.0 * sway(t, 5, 1.1) * bump(t, s.ev(1, 2, 0.1), 0.3, 0.9) + 1.0 * sway(t, 6, 2.4))),
                   "dog": (dict(ellipses=[(880, 1185, 185, 125)], blur=34), (890, 1340), lambda t, s: dict(dy=3.5 * U.pant(t), rot=1.4 * sway(t, 8, 2.1))),
                   "tongue": (dict(ellipses=[(728, 1290, 50, 50)], blur=12), (760, 1262), lambda t, s: dict(dy=5.0 * U.pant(t, 3.4))),
                   "chest": (dict(ellipses=[(860, 1470, 130, 120)], blur=40), (880, 1600), lambda t, s: dict(dx=-2.6 * U.pant(t)))},
            wind=[HAZE], dust=(300, 900, 1000, 1700, 18, 0.16))


# сцена dog
DOG = dict(name="dog", at=(2, 0, -0.14), pic="it2-dog", cam=[(560, 830, 1.06), (530, 770, 1.17)],
           bones={"head": (dict(ellipses=[(620, 660, 330, 350)], blur=60), (680, 1060), lambda t, s: dict(dy=5.5 * U.pant(t), rot=2.2 * ramp(t, 0.1, 0.8) + 0.9 * sway(t, 3, 2.0))),
                  "tongue": (dict(polys=[[(380, 850), (560, 880), (560, 1050), (380, 1050)]], blur=18), (470, 860), lambda t, s: dict(dy=11 * U.pant(t), rot=1.6 * U.pant(t))),
                  "earL": (dict(ellipses=[(275, 540, 62, 130)], blur=20), (330, 430), lambda t, s: dict(rot=5 * bump(t, 0.55, 0.08, 0.2) + 1.2 * sway(t, 4, 1.3))),
                  "earR": (dict(ellipses=[(880, 590, 75, 160)], blur=22), (790, 440), lambda t, s: dict(rot=-5 * bump(t, 1.2, 0.08, 0.2) - 1.2 * sway(t, 7, 1.4))),
                  "chest": (dict(ellipses=[(620, 1230, 250, 160)], blur=60), (620, 1500), lambda t, s: dict(dy=-3.0 * U.pant(t)))},
           wind=[(dict(boxes=[(0, 0, 1080, 360)], blur=70), 2.2, 60, 1.9)], dust=(100, 500, 1000, 1600, 22, 0.18))


# сцена well
BUSH = [(dict(ellipses=[(120, 680, 130, 170), (1010, 650, 90, 130), (60, 1640, 130, 210), (1030, 1660, 90, 170), (1000, 880, 90, 90)], blur=36), 3.4, 46, 2.2), (dict(boxes=[(0, 480, 1080, 640)], blur=50), 1.5, 24, 5.0)]
WELL = dict(name="well", at=(3, 0, -0.34), pic="it3-well", into=9, cam=[(550, 980, 1.04), (555, 1020, 1.16)], shake=0.6, wind=BUSH, dust=(50, 700, 1050, 1750, 34, 0.24))


# сцена steps
STEPS = dict(name="steps", at=(3, 7, -0.12), pic="it3-well", into=8, cam=[(640, 1480, 1.52), (470, 1180, 1.24)], shake=1.6, wind=BUSH, dust=(50, 900, 1050, 1850, 34, 0.24))


# сцена shoe
def wet(f, t, c, s):
    f = U.drop(f, c, t + 0.3, 752, 1392, 1668, period=1.15, r=6)
    return U.drop(f, c, t + 0.95, 706, 1400, 1560, period=1.55, r=4.5)


SHOE = dict(name="shoe", at=(3, 12, -0.14), pic="it4-shoe", into=6, cam=[(560, 1010, 1.05), (640, 1000, 1.20)], shake=0.8, post=wet,
            wind=[(dict(ellipses=[(745, 862, 95, 46)], blur=14), 3.2, 30, 4.2), (dict(boxes=[(0, 0, 1080, 260)], blur=60), 2.0, 60, 1.6)],
            bones={"rope": (dict(polys=[[(930, 690), (1080, 660), (1080, 960), (980, 920)]], blur=26), (900, 690), lambda t, s: dict(rot=2.2 * sway(t, 3, 1.5)))}, dust=(100, 200, 1000, 1400, 20, 0.20))


# сцена light
LIGHT = dict(name="light", at=(4, 0, -0.32), pic="it3-well", into=9, cam=[(555, 1080, 1.20), (560, 810, 1.20)], shake=0.6, wind=BUSH, dust=(50, 300, 1050, 1500, 40, 0.26),
             rays=(K.Rays((560, -260), angle=90, spread=46, length=1900, seed=11), 0.16), lamp=[(560, 120, 900, 620, 0.10, (1.0, 0.86, 0.58))])


# сцена pour
POUR = dict(name="pour", at=(5, 0, -0.16), pic="it5-pour", alt="it5b-nose", cam=[(480, 900, 1.08), (560, 980, 1.18)],
            faces=[dict(who="second", head=(385, 640, 250, 250), neck=(350, 870), body=(300, 1040, 180, 120), lean=lambda t, s: 1.8 * ramp(t, s.ev(5, 1), s.ev(5, 1, 0.4)), nod=lambda s: [(s.ev(5, 0, 0.1), 0.8), (s.ev(5, 4, 0.05), 1.0)],
                        mouth=dict(open="solo", b=[(372, 798), (487, 815), (425, 812), (430, 838), (432, 848), (425, 890)]))],
            bones={"shoe": (dict(polys=[[(330, 1170), (420, 1090), (620, 1100), (760, 1290), (720, 1380), (400, 1340)]], blur=30), (330, 1260),
                            lambda t, s: dict(rot=-3.0 * bump(t, s.ev(5, 0, 0.12), 0.18, 0.5) - 3.5 * bump(t, s.ev(5, 4, 0.05), 0.15, 0.8), dx=14 * ramp(t, s.ev(5, 1), s.ev(5, 1, 0.4)))),
                   "dog": (dict(ellipses=[(870, 1160, 190, 130)], blur=36), (930, 1330), lambda t, s: dict(rot=-4.0 * bump(t, s.ev(5, 1, 0.1), 0.3, 0.7) + 4.5 * ramp(t, s.ev(5, 4, 0.10), s.ev(5, 4, 0.5)), dx=-16 * bump(t, s.ev(5, 1, 0.1), 0.3, 0.7) + 12 * ramp(t, s.ev(5, 4, 0.10), s.ev(5, 4, 0.5))))},
            swap=[dict(zone=dict(polys=[[(672, 1010), (1080, 1010), (1080, 1420), (790, 1420), (760, 1290), (672, 1230)]], blur=12), at=lambda s: s.ev(5, 4, 0.14), len=0.13)], wind=[HAZE], dust=(300, 900, 1000, 1700, 18, 0.16))


# сцена bowl
BOWL = dict(name="bowl", at=(6, 0, -0.24), pic="it6-bowl", alt="it6b-talk", cam=[(620, 880, 1.06), (600, 850, 1.17)],
            faces=[dict(who="main", head=(650, 420, 275, 350), neck=(650, 760), body=(660, 950, 220, 120), live=0.8, lean=lambda t, s: -2.0 * ramp(t, 0.0, 0.5) + 2.6 * ramp(t, s.ev(6, 1, -0.1), s.ev(6, 1, 0.3)), nod=lambda s: [(s.ev(6, 1, 0.08), 0.8), (s.ev(6, 3, 0.08), 0.8)],
                        mouth=dict(open="alt", a=[(578, 635), (712, 612), (645, 638), (645, 641), (645, 654), (650, 716)], b=[(573, 633), (714, 615), (640, 634), (642, 661), (642, 670), (650, 720)]))],
            bones={"bowl": (dict(polys=[[(490, 1190), (810, 1190), (900, 1260), (880, 1400), (560, 1410)]], blur=34), (900, 1330), lambda t, s: dict(dy=-26 * bump(t, s.ev(6, 1, 0.08), 0.18, 0.7), rot=-1.6 * bump(t, s.ev(6, 1, 0.08), 0.18, 0.7))),
                   "bottle": (dict(polys=[[(270, 850), (430, 850), (500, 1380), (260, 1380)]], blur=34), (380, 1300), lambda t, s: dict(dy=-24 * bump(t, s.ev(6, 3, 0.05), 0.18, 0.7), rot=4.5 * bump(t, s.ev(6, 3, 0.05), 0.18, 0.7) + 0.8 * sway(t, 3, 2)))},
            post=lambda f, t, c, s: U.drop(f, c, t + 0.5, 322, 1660, 1905, period=1.1, r=7), wind=[(dict(boxes=[(0, 600, 1080, 860)], blur=60), 1.5, 24, 5.0)], dust=(300, 900, 1000, 1700, 18, 0.16))


# сцена конец
SHOTS = [HEAT, DOG, WELL, STEPS, SHOE, LIGHT, POUR, BOWL]


def SOUND(s):
    s.bed("desert", ["heat", "bowl"])
    a, b = s.spans["heat"]
    s.put(a, s.pant(b - a + 0.1), -36)
    a, b = s.spans["dog"]
    s.put(a, s.pant(b - a), -28)
    s.put(s.w(1, 2, 0.0), s.splash(0.35), -36)
    s.put(s.w(3, 14, -0.1), s.pour(1.0), -36)
    for k in range(3):
        s.put(s.at("shoe", 0.85 * 0 + 0.75 + 1.15 * k), s.drip(820), -33)
    s.put(s.w(5, 0, -0.05), s.rustle(0.25, 600, 3000), -33)
    s.put(s.w(6, 1, 0.05), s.clink(1150), -31)
    s.put(s.w(6, 3, 0.05), s.splash(0.4), -31)
    for k in range(3):
        s.put(s.at("bowl", 0.35 + 1.1 * k), s.drip(700), -32)
