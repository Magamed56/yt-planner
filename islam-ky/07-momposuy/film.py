"""«Конфета»: Тим зовёт сестру пустым кулаком. Хадис о финике — и последняя конфета пополам."""
import numpy as np

import kit as K
from kit import bump, ramp, sway

import tools as U

TAIL = 1.2
TITLE = None
CAPS = {
    1: ["Кел, *момпосуй*\\Nберем!"],
    2: ["*Кана* момпосуй?"],
    3: ["Тим,", "бул да *калп*\\Nболуп калбайбы?"],
    4: ["*Жөн эле* айттым да!", "Келсин деп."],
    5: ["Бир *эне* баласын", "ушинтип *чакырган.*", "Пайгамбарыбыз\\NМухаммад,", "саллаллаху алейхи\\Nва саллам, андан:", "«*Эмне* бермек\\Nэлең?» деп сураган."],
    6: ["Эне:", "«*Курма*», деген.", "Ошондо ага:", "«Эч нерсе\\N*бербесең,*", "сага бир *калп*\\Nжазылмак», деген."],
    7: ["*Мэ,* ал…", "*Акыркысы.*"],
    8: ["*Тим!*", "Кел, *момпосуй*\\Nберем!"],
}
PLATE = [(5, 9, 6, None)]
CURTAIN = [(dict(polys=[[(720, 400), (880, 400), (880, 960), (720, 800)]], blur=34), 3.0, 80, 1.3), (dict(ellipses=[(70, 760, 80, 90)], blur=24), 2.2, 44, 1.5)]
MOTES = (500, 400, 1060, 1400, 20, 0.18)


# сцена fist
FIST = dict(name="fist", at=0, pic="mo1-fist", alt="mo1b-sly", cam=[(540, 980, 1.05), (540, 1000, 1.16)],
            use=dict(polys=[[(282, 1006), (384, 1004), (384, 1032), (356, 1062), (318, 1060), (288, 1040)]], blur=6),
            faces=[dict(who="second", head=(275, 925, 170, 165), neck=(300, 1090), body=(270, 1230, 130, 110), nod=lambda s: [(s.ev(1, 0, 0.1), 0.8), (s.ev(1, 1, 0.15), 1.0)], lean=lambda t, s: 2.0 * ramp(t, 0.0, 0.5),
                        mouth=dict(open="pic", a=[(295, 1019), (376, 1018), (340, 1030), (340, 1032), (340, 1041), (340, 1083)], b=[(292, 1023), (372, 1024), (335, 1024), (336, 1047), (336, 1057), (336, 1090)])),
                   dict(who=None, head=(830, 885, 130, 135), neck=(850, 1000), nod=[], live=1.4)],
            bones={"hand": (dict(polys=[[(430, 1090), (560, 950), (660, 940), (670, 1080), (520, 1200)]], blur=34), (390, 1160), lambda t, s: dict(rot=5.0 * np.sin(2 * np.pi * 2.3 * t) * (1 - ramp(t, 1.0, 1.3)))),
                   "run": (dict(polys=[[(620, 740), (1070, 740), (1070, 1560), (680, 1560), (620, 1160)]], blur=44), (820, 1500), lambda t, s: dict(dy=-13 * abs(np.sin(2 * np.pi * 2.1 * t)) * (1 - ramp(t, 1.0, 1.35)), rot=-1.8 * (1 - ramp(t, 0.0, 1.2)) + 1.2 * np.sin(2 * np.pi * 2.1 * t) * (1 - ramp(t, 1.0, 1.35)))),
                   "skirt": (dict(polys=[[(740, 1260), (1020, 1260), (1030, 1450), (740, 1450)]], blur=30), (840, 1180), lambda t, s: dict(rot=3.5 * np.sin(2 * np.pi * 2.1 * t + 0.8) * (1 - ramp(t, 1.0, 1.5))))},
            wind=CURTAIN, dust=MOTES)


# сцена empty
TIM2 = dict(who="second", head=(245, 950, 165, 165), neck=(260, 1110), body=(250, 1250, 130, 110))
SIS2 = dict(who="sister", head=(605, 870, 130, 145), neck=(610, 1000), body=(620, 1120, 110, 100),
            mouth=dict(open="alt", a=[(562, 956), (592, 954), (574, 951), (574, 954), (574, 961), (574, 982)], b=[(558, 949), (601, 944), (576, 946), (578, 960), (578, 967), (576, 985)]))
ARDI2 = dict(who="main", head=(925, 980, 120, 150), neck=(925, 1110), body=(925, 1230, 110, 90))
ALTEYES = dict(polys=[[(160, 940), (360, 940), (360, 1030), (160, 1030)]], blur=8)
EMPTY = dict(name="empty", at=(2, 0, -0.20), pic="mo2-empty", alt="mo2b-ask", cam=[(420, 1040, 1.34), (470, 1060, 1.24)],
             faces=[dict(TIM2, who=None, lean=lambda t, s: 1.6 * ramp(t, 0.6, 1.2)), dict(SIS2, nod=lambda s: [(s.ev(2, 0, 0.15), 0.9), (s.ev(2, 1, 0.2), 0.6)], lean=lambda t, s: -2.0 * ramp(t, s.ev(2, 1), s.ev(2, 1, 0.4))), dict(ARDI2, who=None)],
             bones={"palm": (dict(ellipses=[(505, 1235, 80, 50)], blur=24), (390, 1260), lambda t, s: dict(rot=-3 * bump(t, 0.3, 0.2, 0.5) + 1.0 * sway(t, 4, 1.8)))}, wind=CURTAIN, dust=MOTES)


# сцена lie
MUM = (dict(ellipses=[(908, 1068, 46, 24)], blur=11), (908, 1040))
LIE = dict(name="lie", at=(3, 0, -0.20), pic="mo2-empty", alt="mo2b-ask", cam=[(700, 1060, 1.20), (745, 1040, 1.46)],
           faces=[dict(TIM2, who=None, nod=[]), dict(SIS2, who=None, nod=[]), dict(ARDI2, nod=lambda s: [(s.ev(3, 0, 0.1), 0.7), (s.ev(3, 3, 0.1), 1.0)], lean=lambda t, s: -2.2 * ramp(t, s.ev(3, 1), s.ev(3, 3)),
                                                                              mouth=dict(open="solo", b=[(889, 1053), (929, 1053), (908, 1051), (908, 1055), (908, 1062), (908, 1087)]), loud=0.0)],
           bones={"chin": (*MUM, lambda t, s: dict(dy=4.5 * float(s.T.mouth["main"][s.f0 + int(round(t * K.FPS))])))}, wind=CURTAIN, dust=MOTES)


# сцена excuse
EXCUSE = dict(name="excuse", at=(4, 0, -0.18), pic="mo1-fist", alt="mo1b-sly", use=FIST["use"], cam=[(330, 1010, 1.64), (335, 990, 1.74)],
              faces=[dict(FIST["faces"][0], nod=lambda s: [(s.ev(4, 1, 0.1), 0.9), (s.ev(4, 3, 0.05), 0.9), (s.ev(4, 4, 0.05), 0.8)], lean=lambda t, s: -3.0 * ramp(t, 0.0, 0.3) + 3.4 * ramp(t, s.ev(4, 4, -0.1), s.ev(4, 5)))],
              bones={"hand": (dict(polys=[[(430, 1090), (560, 950), (660, 940), (670, 1080), (520, 1200)]], blur=34), (390, 1160), lambda t, s: dict(rot=6 * bump(t, s.ev(4, 1, 0.1), 0.15, 0.4) + 6 * bump(t, s.ev(4, 3, 0.05), 0.15, 0.4)))}, wind=CURTAIN)


# сцена doorstep
STEP = dict(pic="mo3-doorstep", dust=(60, 300, 1050, 1750, 40, 0.26), rays=(K.Rays((-80, 180), angle=38, spread=26, length=1700, seed=6), 0.10), shake=0.6,
            bones={"door": (dict(polys=[[(320, 250), (740, 280), (740, 1540), (330, 1570)]], blur=12), (330, 900), lambda t, s: dict(dx=3.0 * sway(t, 3, 3.1)))},
            wind=[(dict(ellipses=[(1040, 1790, 60, 70)], blur=18), 3.2, 30, 2.2), (dict(polys=[[(0, 330), (190, 430), (190, 560), (0, 560)], [(0, 1230), (140, 1270), (120, 1330), (0, 1310)]], blur=40), 5.0, 90, 1.2)])
DOORSTEP = dict(STEP, name="doorstep", at=(5, 0, -0.34), into=9, cam=[(560, 1000, 1.03), (570, 1060, 1.13)])


# сцена shoes
SHOES = dict(STEP, name="shoes", at=(5, 5, -0.34), into=8, cam=[(620, 1390, 1.34), (600, 1290, 1.22)])


# сцена date
DATES = dict(pic="mo4-date", shake=0.7, lamp=[(560, 900, 380, 300, 0.16, (1.0, 0.86, 0.58)), (330, 1420, 500, 300, 0.10, (1.0, 0.88, 0.62))], dust=(60, 300, 1050, 1500, 34, 0.26),
             wind=[(dict(polys=[[(0, 560), (1080, 640), (1080, 720), (0, 680)], [(0, 1480), (1080, 1560), (1080, 1640), (0, 1560)]], blur=50), 3.0, 120, 1.1)])
DATE = dict(DATES, name="date", at=(5, 9, -0.14), into=8, cam=[(560, 940, 1.04), (560, 960, 1.20)])


# сцена close
CLOSE = dict(DATES, name="close", at=(6, 2, -0.16), into=8, cam=[(560, 1000, 1.50), (620, 930, 1.34)])


# сцена last
LAST = dict(name="last", at=(7, 0, -0.18), pic="mo5-last", alt="mo5b-talk", cam=[(560, 980, 1.05), (560, 1000, 1.18)],
            use=dict(polys=[[(692, 912), (818, 908), (818, 950), (780, 978), (730, 976), (696, 952)]], blur=7),
            faces=[dict(who="second", head=(340, 760, 210, 215), neck=(330, 990), body=(310, 1160, 170, 120), live=0.8, lean=lambda t, s: 1.8 * ramp(t, s.ev(7, 2, -0.1), s.ev(7, 2, 0.4)), nod=lambda s: [(s.ev(7, 0, 0.1), 0.9), (s.ev(7, 2, 0.15), 0.8)],
                        mouth=dict(open="alt", a=[(314, 896), (430, 912), (385, 920), (385, 922), (385, 932), (378, 984)], b=[(325, 909), (424, 916), (382, 917), (382, 932), (382, 942), (378, 986)])),
                   dict(who=None, head=(800, 810, 185, 210), neck=(800, 1010), body=(800, 1230, 160, 130), nod=lambda s: [(s.ev(7, 1, 0.1), 0.9)])],
            bones={"gift": (dict(polys=[[(380, 1240), (660, 1240), (660, 1370), (400, 1390)]], blur=30), (300, 1330), lambda t, s: dict(rot=-3.0 * bump(t, s.ev(7, 0, 0.1), 0.15, 0.5), dx=12 * ramp(t, s.ev(7, 1), s.ev(7, 2)))),
                   "hands": (dict(ellipses=[(800, 1120, 110, 80)], blur=30), (800, 1260), lambda t, s: dict(dy=-7 * bump(t, s.ev(7, 1, 0.05), 0.12, 0.3) - 7 * bump(t, s.ev(7, 1, 0.35), 0.12, 0.3)))}, wind=CURTAIN, dust=MOTES)


# сцена half
def bite(t, s):
    return ramp(t, s.ev(8, "end", 0.15), s.ev(8, "end", 0.4))


HALF = dict(name="half", at=(8, 0, -0.18), pic="mo6-half", alt="mo6b-laugh", cam=[(540, 960, 1.04), (540, 980, 1.16)],
            use=dict(polys=[[(702, 868), (828, 860), (832, 896), (796, 932), (748, 938), (706, 906)]], blur=7),
            faces=[dict(who="sister", head=(790, 760, 225, 250), neck=(770, 985), body=(810, 1140, 170, 120), nod=lambda s: [(s.ev(8, 0, 0.1), 1.0), (s.ev(8, 2, 0.15), 0.8)], lean=lambda t, s: -1.8 * ramp(t, s.ev(8, 1), s.ev(8, 2)),
                        mouth=dict(open="pic", a=[(706, 891), (822, 875), (757, 896), (757, 899), (757, 911), (765, 963)], b=[(711, 893), (822, 876), (760, 888), (764, 914), (764, 930), (766, 970)])),
                   dict(who=None, head=(270, 740, 235, 250), neck=(270, 985), body=(230, 1200, 180, 130), lean=lambda t, s: 2.0 * bite(t, s), nod=lambda s: [(s.ev(8, "end", 0.25), 0.9)])],
            swap=[dict(zone=dict(polys=[[(216, 850), (420, 850), (426, 900), (370, 946), (310, 946), (240, 906)]], blur=10), at=lambda s: s.ev(8, "end", 0.10), len=0.10)],
            bones={"offer": (dict(polys=[[(360, 1230), (560, 1230), (620, 1330), (560, 1400), (380, 1390)]], blur=30), (700, 1280), lambda t, s: dict(rot=2.6 * bump(t, s.ev(8, 2, 0.1), 0.15, 0.5), dx=-10 * ramp(t, s.ev(8, 1), s.ev(8, 2))))}, wind=CURTAIN, dust=MOTES)


# сцена конец
SHOTS = [FIST, EMPTY, LIE, EXCUSE, DOORSTEP, SHOES, DATE, CLOSE, LAST, HALF]


def SOUND(s):
    s.bed("room", ["fist", "excuse"], 2)
    s.bed("yard", ["doorstep", "close"], -2)
    s.bed("room", ["last", "half"], 2)
    for k in range(4):
        s.put(0.12 + 0.24 * k, s.thud(120, 0.04), -29)
    s.put(s.at("doorstep", 0.1), s.creak(0.7, 200), -35)
    s.put(s.w(7, 0, -0.05), s.rustle(0.35, 2600, 9500), -28)
    s.put(s.w(7, 2, 0.1), s.rustle(0.3, 2600, 9500), -32)
    s.put(s.w(8, 0, -0.1), s.rustle(0.25, 2600, 9500), -31)
