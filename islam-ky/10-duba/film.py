"""«Дуа»: за кого ты просишь первым? Вечер на крыльце → ночь: Тим слышит, как Арди просит за него."""
import math

import numpy as np
from PIL import Image

import kit as K
from kit import bump, ramp, sway

TAIL = 0.7
TITLE = "Арди, *дуба* кылганда\\Nадегенде *кимге* тилейсиң?"
CAPS = {
    2: ["А *сенчи?*"],
    3: ["*Өзүмө!*", "*Велосипед!*", "*Кызыл!*"],
    4: ["Пайгамбарыбыз\\NМухаммад,", "саллаллаху алейхи\\Nва саллам, айткан:", "бир *тууганыңа*", "*сыртынан* дуба\\Nкылсаң,", "*периште:*", "«Оомийин,", "*сага да* ошондой\\Nболсун», — дейт."],
    5: ["Анда…", "*Ардиге* велосипед!", "*Кызыл!*"],
    6: ["*Аллахым,*", "*Тимдин* жүрөгүн\\Nкубант."],
    7: ["*Аллахым…*", "*Ардинин* жүрөгүн да\\Nкубант."],
}
PLATE = [(4, 5, 4, None)]


# сцена porch
def hands(x, y, k=1.0):
    return (dict(ellipses=[(x, y, 130 * k, 90 * k)], blur=34 * k), (x, y + 60), lambda t, s: dict(dy=-3.5 * K.breath(t, 3.3) * k, dx=1.2 * sway(t, 4, 2.7)))


PORCH = dict(name="porch", at=0, pic="du1-porch", alt="du1b-talk", cam=[(500, 900, 1.10), (455, 850, 1.22)],
             faces=[dict(who="second", head=(285, 775, 215, 205), neck=(300, 985), body=(300, 1060, 170, 90), lean=lambda t, s: 1.2 * ramp(t, 0.0, 0.5),
                         mouth=dict(open="alt", a=[(350, 928), (402, 918), (378, 918), (378, 922), (378, 935), (355, 977)], b=[(340, 924), (405, 910), (376, 914), (374, 934), (374, 945), (356, 980)])),
                    dict(who=None, head=(800, 690, 185, 210), neck=(795, 925), body=(795, 1030, 190, 110), lids=[(686, 772, 27, 26), (778, 772, 40, 28)], lids_soft=4,
                         blink=[1.1], nod=lambda s: [(s.ev(2, 0, 0.12), 1.0), (s.ev(2, 1, 0.2), 0.7)])],
             bones={"palms": hands(315, 1130)}, lamp=[(435, 430, 330, 380, 0.10)], dust=(150, 300, 1000, 1400, 26, 0.16))


# сцена wish
WISH = dict(name="wish", at=(3, 0, -0.14), pic="du2-wish", alt="du2b-sly", use=dict(polys=[[(390, 900), (690, 900), (690, 1000), (640, 1045), (440, 1045), (390, 1000)]], blur=8),
            cam=[(540, 960, 1.0), (540, 930, 1.07)],
            faces=[dict(who="second", head=(535, 740, 385, 375), neck=(540, 1080), body=(540, 1180, 300, 120), live=0.8, lean=lambda t, s: 2.0 * bump(t, s.ev(3, 1, 0.1), 0.2, 0.5) - 1.8 * bump(t, s.ev(3, 2, 0.1), 0.2, 0.5),
                        mouth=dict(open="pic", a=[(442, 945), (652, 943), (548, 962), (548, 964), (548, 975), (545, 1060)], b=[(430, 942), (662, 942), (548, 945), (548, 1005), (548, 1022), (545, 1066)]))],
            bones={"palms": (dict(ellipses=[(540, 1380, 290, 190)], blur=60), (540, 1560), lambda t, s: dict(dy=-10 * sum(bump(t, s.ev(3, i, 0.1), 0.14, 0.3) for i in range(3)) - 3 * K.breath(t, 2.9)))},
            lamp=[(545, 190, 420, 420, 0.10)], dust=(100, 200, 1000, 1500, 22, 0.16))


# сцена stars
def stars(s):
    """Звёзды — яркие точки неба: каждая мерцает сама по себе."""
    a = np.asarray(s.src.crop((0, 0, 2160, 1000)), np.float32)
    lum = a.mean(2)
    near = np.asarray(Image.fromarray(lum).resize((270, 125), Image.BOX).resize((2160, 1000), Image.BICUBIC))
    m = np.clip((lum - near - 10) / 26, 0, 1)
    Y, X = np.mgrid[0:1000, 0:2160].astype(np.float32)
    m *= np.clip((620 + (1000 - X / 2) * 0.33 - Y) / 60, 0, 1)                  # только небо: крыша ниже этой косой линии
    s.star, s.sky, s.ph = m, a, K.noise(X / 9, Y / 9, 77) * 40


def twinkle(im, t, s):
    k = 1 + s.star * (0.55 * np.sin(t * 3.1 + s.ph) + 0.15)
    im.paste(Image.fromarray(K.u8(s.sky * k[..., None])), (0, 0))


STARS = dict(name="stars", at=(4, 0, -0.30), pic="du3-stars", into=8, cam=[(560, 760, 1.22), (540, 900, 1.08)], shake=0.6, init=stars, pre=twinkle,
             lamp=[(455, 950, 330, 420, 0.13)], wind=[(dict(boxes=[(0, 1620, 200, 1800), (940, 1560, 1080, 1780)], blur=40), 3.0, 60, 1.6), (dict(boxes=[(0, 900, 160, 1180)], blur=50), 2.0, 90, 1.1)],
             dust=(250, 700, 800, 1500, 18, 0.20))


# сцена shoes
SHOES = dict(name="shoes", at=(4, 6, -0.10), pic="du3-stars", into=8, cam=[(430, 1330, 1.34), (520, 1420, 1.42)], shake=0.6,
             lamp=[(455, 950, 360, 620, 0.13)], wind=[(dict(boxes=[(0, 1620, 200, 1800), (940, 1560, 1080, 1780)], blur=40), 3.0, 60, 1.6)],
             dust=(200, 900, 1000, 1700, 24, 0.24))


# сцена sly
SLY = dict(name="sly", at=(5, 0, -0.42), pic="du2b-sly", alt="du2-wish", cam=[(560, 880, 1.10), (540, 840, 1.17)],
           faces=[dict(who="second", head=(535, 740, 385, 375), neck=(540, 1080), body=(540, 1180, 300, 120), live=0.8, lean=lambda t, s: 1.6 * ramp(t, 0.1, 0.5) - 2.2 * bump(t, s.ev(5, 2, 0.1), 0.25, 0.6),
                       mouth=dict(open="alt", a=[(442, 945), (652, 943), (548, 962), (548, 964), (548, 975), (545, 1060)], b=[(430, 942), (662, 942), (548, 945), (548, 1005), (548, 1022), (545, 1066)]))],
           swap=[dict(zone=dict(ellipses=[(640, 775, 72, 66)], blur=5), at=lambda s: s.ev(5, 2, -0.05), len=0.09)],      # на слове «велосипед» глаз снова зажмурен
           bones={"palms": (dict(ellipses=[(540, 1380, 290, 190)], blur=60), (540, 1560), lambda t, s: dict(dy=-9 * sum(bump(t, s.ev(5, i, 0.1), 0.14, 0.3) for i in (2, 3)) - 3 * K.breath(t, 2.9)))},
           lamp=[(545, 190, 420, 420, 0.10)], dust=(100, 200, 1000, 1500, 22, 0.16))


# сцена hall
HALL = dict(name="hall", at=(5, "end", 0.16), pic="du4-hall", alt="du4b-listen", into=9, cam=[(560, 880, 1.16), (540, 800, 1.26)], shake=1.6,
            faces=[dict(who=None, head=(480, 590, 215, 195), neck=(490, 800), body=(480, 930, 180, 110), lean=lambda t, s: 2.2 * ramp(t, 0.1, 0.9))],
            swap=[dict(zone=dict(polys=[[(385, 600), (610, 600), (610, 720), (560, 790), (440, 790), (385, 720)]], blur=7), at=0.42, len=0.12)],
            lamp=[(850, 900, 150, 900, 0.10)], dust=(300, 500, 1000, 1700, 20, 0.20))


# сцена ardi
ARDI = dict(name="ardi", at=(6, 1, -0.16), pic="du5-ardi", into=6, cam=[(600, 900, 1.12), (570, 860, 1.20)], shake=0.8,
            faces=[dict(who="main", head=(640, 610, 225, 235), neck=(650, 880), body=(680, 1040, 170, 130), live=0.6, loud=0.8,
                        mouth=dict(open="solo", b=[(512, 838), (566, 832), (538, 832), (538, 842), (534, 860), (552, 896)], soft=4))],
            bones={"palms": (dict(ellipses=[(430, 1030, 170, 110)], blur=40), (600, 1120), lambda t, s: dict(dy=-4 * K.breath(t, 3.6), rot=0.5 * sway(t, 3, 3.1)))},
            lamp=[(190, 1180, 360, 380, 0.10)], dust=(150, 500, 900, 1600, 30, 0.22))


# сцена whisper
WHISPER = dict(name="whisper", at=(6, "end", 0.14), pic="du6-tim", alt="du6b-whisper", into=9, cam=[(520, 960, 1.0), (520, 900, 1.09)], shake=0.8,
               faces=[dict(who="second", head=(510, 660, 395, 385), neck=(510, 1030), body=(510, 1160, 300, 120), live=0.6, lean=lambda t, s: -1.6 * ramp(t, 0.2, 1.6) + 1.0 * ramp(t, s.ev(7, "end"), s.sec),
                           mouth=dict(open="alt", a=[(435, 902), (648, 896), (545, 922), (545, 924), (545, 936), (540, 1020)], b=[(455, 905), (620, 903), (545, 910), (545, 926), (545, 940), (540, 1022)]))],
               bones={"palms": (dict(ellipses=[(520, 1340, 290, 180)], blur=60), (520, 1520), lambda t, s: dict(dy=-5 * K.breath(t, 3.2) - 8 * ramp(t, 0.1, 1.2)))},
               lamp=[(980, 800, 260, 1000, 0.10)], dust=(150, 300, 1050, 1700, 30, 0.24))


# сцена конец
SHOTS = [PORCH, WISH, STARS, SHOES, SLY, HALL, ARDI, WHISPER]


def SOUND(s):
    s.bed("night", ["porch", "sly"])
    s.bed("room", ["hall", "whisper"], 2)
    s.bed("night", ["hall", "whisper"], -9)
    for i in range(3):
        s.put(s.w(3, i, 0.02), s.rustle(0.22, 900, 4000), -38)
    s.put(s.at("hall", 0.05), s.creak(0.55, 210), -37)
    s.put(s.at("whisper", 0.25), s.rustle(0.6, 700, 3200), -38)
