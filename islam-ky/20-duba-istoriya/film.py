"""Серия 1 «Дуа», полная история: витрина → «Мне!» вечер за вечером, двор пуст → Тим слышит просьбу Арди → «и Арди обрадуй» → лавка-велосипед."""
import numpy as np
from PIL import Image

import kit as K
import tools
from kit import bump, ramp, sway

TAIL = 0.9
TITLE = None
O = "../../10-duba/frames/"
CAPS = {
    1: ["*Кызыл…*"],
    2: ["*Аллахым!*", "*Велосипед!*", "*Кызыл!*", "*Өзүмө!*"],
    3: ["*Жок…*"],
    4: ["*Кызыл!*", "*Коңгуроосу*\\Nменен!"],
    5: ["Дагы *жок…*"],
    6: ["Арди, *сен* эмне\\Nтилейсиң?"],
    7: ["Менин *бир*\\Nтилегим бар."],
    8: ["*Велосипедби?*"],
    9: ["*Айтпайм.*"],
    10: ["*Аллахым,*", "*Тимдин* жүрөгүн\\Nкубант."],
    11: ["*Мага?..*", "Мен аны *бир да*\\N*жолу*", "эстеген *жокмун…*"],
    12: ["Эмнеге *өзүңө* эмес,", "*мага* тиледиң?"],
    13: ["Пайгамбарыбыз\\NМухаммад,", "саллаллаху алейхи\\Nва саллам, айткан:", "бир *тууганыңа*", "*сыртынан* дуба\\Nкылсаң,", "*периште:*", "«Оомийин,", "*сага да* ошондой\\Nболсун», — дейт."],
    14: ["*Аллахым…*", "*Ардинин* жүрөгүн да\\Nкубант."],
    15: ["Дагы… мүмкүн\\Nболсо…", "*велосипед.*", "*Кызыл.*"],
    16: ["Мага *эмнеге?*"],
    17: ["Сен *айдайсың,*", "мен *артына*\\Nотурам!"],
    18: ["*Кармандыңбы?*"],
    19: ["*Кармандым!*", "*Айда!*"],
}
PLATE = [(13, 7, 13, None)]
NIGHT = (455, 430, 330, 380, 0.10)


def borrow(pic, alt, ep):
    """Крыльцо: к открытому рту Тима добавлен открытый рот Арди из «Банкрота» — тот же поворот головы."""
    return tools.adopt(alt, K.load(ep.parent / "23-bankrot/frames/bn4b-talk.png"), (788, 898), (731, 866), 58, 40, 0.69, 4.5)


def tim(**kw):
    return dict(who="second", head=(285, 775, 215, 205), neck=(300, 985), body=(300, 1060, 170, 90),
                mouth=dict(open="alt", a=[(350, 928), (402, 918), (378, 918), (378, 922), (378, 935), (355, 977)], b=[(340, 924), (405, 910), (376, 914), (374, 934), (374, 945), (356, 980)]), **kw)


def ardi(**kw):
    return dict(who="main", head=(800, 690, 185, 210), neck=(795, 925), body=(795, 1030, 190, 110), lids=[(686, 772, 27, 26), (778, 772, 40, 28)], lids_soft=4,
                mouth=dict(open="alt", soft=4, a=[(690, 862), (772, 856), (728, 868), (728, 870), (728, 878), (737, 921)], b=[(699, 860), (763, 855), (732, 859), (730, 871), (730, 879), (738, 922)]), **kw)


def palms(x, y, k=1.0, beat=None):
    return (dict(ellipses=[(x, y, 130 * k, 90 * k)], blur=34 * k), (x, y + 60), lambda t, s: dict(dy=-3.5 * K.breath(t, 3.3) * k - (beat(t, s) if beat else 0), dx=1.2 * sway(t, 4, 2.7)))


def porch(name, at, cam, tm=None, ar=None, **kw):
    """План на крыльце: одна картинка, разные камеры."""
    return {**dict(name=name, at=at, pic=O + "du1-porch", alt=O + "du1b-talk", paint=borrow, cam=cam, faces=[tim(**(tm or {})), ardi(**(ar or {}))],
                   bones={"palms": palms(315, 1130)}, lamp=[(435, 430, 330, 380, 0.10)], dust=(150, 300, 1000, 1400, 26, 0.16)), **kw}


WIDE = dict(head=(535, 740, 385, 375), neck=(540, 1080), body=(540, 1180, 300, 120), live=0.8)
GRIN = dict(a=[(442, 945), (652, 943), (548, 962), (548, 964), (548, 975), (545, 1060)], b=[(430, 942), (662, 942), (548, 945), (548, 1005), (548, 1022), (545, 1066)])


def big_palms(words):
    return {"palms": (dict(ellipses=[(540, 1380, 290, 190)], blur=60), (540, 1560), lambda t, s: dict(dy=-10 * sum(bump(t, s.ev(n, i, 0.1), 0.14, 0.3) for n, i in words) - 3 * K.breath(t, 2.9)))}


def petals(f, t, cam, seeds, top=300):
    """Белые лепестки яблони падают через весь кадр."""
    for k, (x, t0, v) in enumerate(seeds):
        f = tools.leaf(f, cam, t, t0, x, top, color=(252, 240, 240), size=8.5, fall=v, seed=k * 1.7 + 1)
    return f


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


YY, XX = np.mgrid[0:1920, 0:1080].astype(np.float32)


# сцена shop
def quiet(pic, alt, ep):
    """Витрина: закрытый рот взят из второго утра."""
    return tools.adopt(pic, alt, (537, 750), (535, 777), 62, 36, 1.2)


def breath_on_glass(f, t, cam, s):
    """Тим шепчет — стекло перед ртом запотевает и медленно отходит."""
    a = 0.46 * ramp(t, s.ev(1, 0, 0.02), s.ev(1, "end", 0.1)) * (1 - 0.75 * ramp(t, s.ev(1, "end", 0.3), s.ev(1, "end", 1.8)))
    if a <= 0.01:
        return f
    x, y = (float(v) for v in cam.to(540, 812))
    m = K.halo(x, y, 150 * cam.z, 112 * cam.z) * (0.72 + 0.28 * K.noise(XX / 5, YY / 5, 12))
    return f + (np.array((214, 218, 232), np.float32) - f) * (np.clip(m * 1.35, 0, 1) * a)[..., None]


SHOP = dict(name="shop", at=0, pic="du0-shop", alt="du0c-yard2", paint=quiet, use=dict(ellipses=[(535, 777, 64, 38)], blur=5), path=[(0.0, (560, 930, 1.03)), (2.3, (535, 850, 1.17))], shake=0.8,
            faces=[dict(who="second", head=(480, 560, 285, 275), neck=(520, 850), body=(450, 1050, 190, 130), live=0.55, lean=lambda t, s: 1.5 * ramp(t, 0.1, 1.2),
                        mouth=dict(open="pic", soft=4, a=[(501, 782), (571, 782), (538, 773), (538, 775), (538, 787), (527, 842)], b=[(499, 778), (571, 778), (536, 763), (537, 781), (537, 794), (525, 846)]))],
            bones={"bike": (dict(polys=[[(700, 1060), (1080, 1100), (1080, 1920), (190, 1920), (330, 1640), (560, 1540), (780, 1400)]], blur=34), (800, 1920), lambda t, s: dict(dx=16 - 15 * t, dy=5 - 4 * t))},
            lamp=[(870, 60, 420, 330, 0.16), (990, 1180, 260, 200, 0.06)], dust=(150, 200, 1000, 1500, 18, 0.14), post=breath_on_glass)


# сцена beg
BEG = porch("beg", (2, 0, -0.34), [(470, 900, 1.06), (430, 880, 1.16)], tm=dict(lean=lambda t, s: -2.0 * ramp(t, 0.1, 0.5)),
            ar=dict(blink=[1.1], nod=lambda s: [(s.ev(2, 0, 0.3), 0.6)]))


# сцена wish
WISH = dict(name="wish", at=(2, 1, -0.10), pic=O + "du2-wish", alt=O + "du2b-sly", use=dict(polys=[[(390, 900), (690, 900), (690, 1000), (640, 1045), (440, 1045), (390, 1000)]], blur=8),
            path=[(0, (540, 960, 1.0)), (lambda s: s.ev(2, 2, 0.05), (540, 935, 1.07)), (lambda s: s.ev(2, 3, 0.02), (540, 900, 1.17)), (lambda s: s.sec, (540, 890, 1.21))],
            faces=[dict(who="second", lean=lambda t, s: 2.0 * bump(t, s.ev(2, 2, 0.1), 0.2, 0.5) - 1.8 * bump(t, s.ev(2, 3, 0.1), 0.2, 0.5), mouth=dict(open="pic", **GRIN), **WIDE)],
            bones=big_palms([(2, 1), (2, 2), (2, 3)]), lamp=[(545, 190, 420, 420, 0.10)], dust=(100, 200, 1000, 1500, 22, 0.16))


# сцена dawn
def sunrise(f, t, cam, s):
    """Ночь уходит за секунду: звёзды тонут в светлеющем небе, у земли теплеет."""
    k = ramp(t, 0.12, s.sec + 0.05)
    low = np.clip((YY - 100) / 1000, 0, 1)[..., None]
    sky = np.array((104, 128, 176), np.float32) * (1 - low) + np.array((140, 92, 62), np.float32) * low
    f = f * (1 - 0.25 * k) + np.clip(f - 60, 0, 90) * 0.35 * k                     # звёзды и фонарь бледнеют, контраст остаётся
    return 255 - (255 - f) * (1 - sky * 0.72 * k / 255)


DAWN = dict(name="dawn", at=(2, "end", 0.50), pic=O + "du3-stars", into=8, cam=[(540, 880, 1.06), (540, 840, 1.14)], shake=0.5, init=stars, pre=twinkle, post=sunrise, lamp=[(455, 950, 330, 420, 0.10)])


# сцена yard
TREE = (dict(ellipses=[(980, 800, 150, 190), (790, 930, 60, 60)], blur=40), 3.4, 70, 1.7)
GRASS = (dict(boxes=[(640, 1360, 1080, 1640), (700, 1700, 1080, 1920)], blur=50), 1.8, 46, 2.2)
DEW = dict(wind=[TREE, GRASS], dust=(500, 300, 1080, 1500, 22, 0.22), lamp=[(760, 420, 520, 420, 0.07, (1.0, 0.80, 0.50))])
def hush(pic, alt, ep):
    """Первое утро: закрытый рот из второго."""
    return tools.adopt(pic, alt, (539, 748), (541, 737), 56, 33)


YARD = dict(name="yard", at=(3, 0, -0.92), pic="du0b-yard", alt="du0c-yard2", paint=hush, use=dict(ellipses=[(541, 737, 58, 35)], blur=5), into=6, path=[(0, (560, 980, 1.0)), (0.30, (560, 980, 1.0)), (lambda s: s.ev(3, 0, 0.05), (520, 790, 1.42)), (lambda s: s.sec, (520, 780, 1.47))],
            faces=[dict(who="second", head=(470, 620, 185, 190), neck=(480, 815), body=(500, 960, 150, 110), live=0.8, lean=lambda t, s: 1.6 * sway(t * 1.6, 2, 1.7) * (1 - ramp(t, s.ev(3), s.ev(3, 0, 0.2))) - 2.4 * ramp(t, s.ev(3, "end"), s.ev(3, "end", 0.7)),
                        mouth=dict(open="pic", soft=4, a=[(510, 741), (569, 741), (542, 734), (542, 736), (542, 746), (544, 787)], b=[(515, 738), (567, 738), (541, 726), (541, 740), (541, 751), (545, 790)]))], **DEW)


# сцена again
AGAIN = dict(name="again", at=(4, 0, -0.45), pic=O + "du2b-sly", alt=O + "du2-wish", path=[(0, (545, 850, 1.14)), (lambda s: s.ev(4, 1, 0.1), (560, 830, 1.22)), (lambda s: s.sec, (565, 815, 1.27))],
             faces=[dict(who="second", lean=lambda t, s: 1.6 * ramp(t, 0.1, 0.5) - 2.2 * bump(t, s.ev(4, 1, 0.15), 0.25, 0.7), mouth=dict(open="alt", **GRIN), **WIDE)],
             bones=big_palms([(4, 0), (4, 1), (4, 2)]), lamp=[(545, 190, 420, 420, 0.10)], dust=(100, 200, 1000, 1500, 22, 0.16))


# сцена empty
def sad(pic, alt, ep):
    """Тот же грустный Тим, но рот открыт: рот из первого утра."""
    return tools.adopt(pic, K.load(ep / "frames/du0b-yard.png"), (541, 736), (539, 748), 56, 34)


EMPTY = dict(name="empty", at=(4, "end", 0.42), pic="du0c-yard2", paint=sad, into=6, path=[(0, (800, 1260, 1.36)), (0.35, (790, 1250, 1.36)), (lambda s: s.ev(5, 0, -0.15), (530, 800, 1.36)), (lambda s: s.sec, (520, 770, 1.46))],
             faces=[dict(who="second", head=(492, 620, 185, 190), neck=(500, 815), body=(505, 960, 150, 110), live=0.8, lean=lambda t, s: -1.8 * ramp(t, s.ev(5, "end", -0.1), s.sec),
                         mouth=dict(open="alt", soft=4, a=[(508, 752), (567, 752), (540, 745), (540, 747), (540, 757), (538, 796)], b=[(512, 750), (563, 749), (538, 739), (538, 752), (538, 761), (540, 796)]))], **DEW)


# сцена ask
ASK = porch("ask", (6, 0, -0.75), [(540, 930, 1.02), (510, 900, 1.12)], tm=dict(lean=lambda t, s: 2.2 * ramp(t, s.ev(6, 1), s.ev(6, 2, 0.2))), ar=dict(blink=[1.0], nod=lambda s: [(s.ev(6, 3, 0.2), 0.5)]))


# сцена secret
SECRET = porch("secret", (7, 0, -0.14), [(765, 880, 1.52), (760, 865, 1.60)], ar=dict(blink=[0.05, 1.25], lean=lambda t, s: -1.6 * ramp(t, 0.1, 0.9)))


# сцена guess
GUESS = porch("guess", (8, 0, -0.12), [(345, 930, 1.50), (345, 915, 1.60)], tm=dict(lean=lambda t, s: 2.6 * ramp(t, 0.0, 0.35), nod=lambda s: [(s.ev(8, 0, 0.35), 0.8)]))


# сцена noway
NOWAY = porch("noway", (9, 0, -0.16), [(700, 900, 1.34), (690, 890, 1.40)], ar=dict(blink=[0.72, 1.5], lean=lambda t, s: 2.4 * bump(t, s.ev(9, 0, 0.35), 0.3, 0.5) - 1.0 * ramp(t, 1.1, 1.8)))


# сцена night
NIGHTFALL = dict(name="night", at=(10, 0, -2.26), pic=O + "du3-stars", into=9, cam=[(520, 1080, 1.10), (500, 1180, 1.24)], shake=0.6, init=stars, pre=twinkle,
                 lamp=[(455, 950, 330, 420, 0.13)], wind=[(dict(boxes=[(0, 1620, 200, 1800), (940, 1560, 1080, 1780)], blur=40), 3.0, 60, 1.6)], dust=(250, 700, 800, 1500, 18, 0.20))


# сцена creep
HEAD = dict(head=(480, 590, 215, 195), neck=(490, 800), body=(480, 930, 180, 110))
CREEP = dict(name="creep", at=(10, 0, -1.12), pic=O + "du4b-listen", alt=O + "du4-hall", into=8, cam=[(600, 960, 1.04), (590, 900, 1.14)], shake=1.8,
             faces=[dict(who=None, lean=lambda t, s: 2.4 * ramp(t, 0.1, 0.9), **HEAD)], lamp=[(850, 900, 150, 900, 0.12)], dust=(300, 500, 1000, 1700, 20, 0.20))


# сцена plea
PLEA = dict(name="plea", at=(10, 0, -0.16), pic=O + "du5-ardi", into=6, cam=[(600, 920, 1.10), (575, 860, 1.24)], shake=0.8,
            faces=[dict(who="main", head=(640, 610, 225, 235), neck=(650, 880), body=(680, 1040, 170, 130), live=0.6, loud=0.8,
                        mouth=dict(open="solo", b=[(512, 838), (566, 832), (538, 832), (538, 842), (534, 860), (552, 896)], soft=4))],
            bones={"palms": (dict(ellipses=[(430, 1030, 170, 110)], blur=40), (600, 1120), lambda t, s: dict(dy=-4 * K.breath(t, 3.6), rot=0.5 * sway(t, 3, 3.1)))},
            lamp=[(190, 1180, 360, 380, 0.10)], dust=(150, 500, 900, 1600, 30, 0.22))


# сцена forme
CALM = dict(polys=[[(440, 738), (560, 738), (560, 785), (525, 802), (470, 802), (440, 785)]], blur=6)
TALK = dict(open="pic", soft=4, a=[(468, 755), (531, 755), (500, 750), (500, 752), (500, 761), (490, 812)], b=[(472, 761), (526, 762), (500, 751), (500, 763), (500, 774), (490, 815)])
FORME = dict(name="forme", at=(10, "end", 0.50), pic=O + "du4-hall", alt=O + "du4b-listen", use=CALM, into=7, path=[(0, (560, 820, 1.20)), (lambda s: s.ev(11, 0, -0.1), (545, 790, 1.30)), (lambda s: s.ev(11, 1, -0.1), (530, 750, 1.42)), (lambda s: s.sec, (515, 715, 1.60))], shake=1.0,
             faces=[dict(who="second", lean=lambda t, s: 2.0 * bump(t, s.ev(11, 0, 0.15), 0.2, 0.6) - 3.2 * ramp(t, s.ev(11, 4), s.ev(11, "end", 0.3)), mouth=TALK, **HEAD)],
             swap=[dict(zone=dict(ellipses=[(443, 655, 46, 32), (545, 652, 44, 32)], blur=6), at=lambda s: s.ev(11, "end", -0.35), len=0.12)],
             lamp=[(850, 900, 150, 900, 0.10)], dust=(300, 500, 1000, 1700, 20, 0.20))


# сцена why
WHY = porch("why", (12, 0, -0.80), [(520, 910, 1.08), (480, 880, 1.24)], into=8, tm=dict(lean=lambda t, s: 2.2 * ramp(t, s.ev(12, 2), s.ev(12, 3, 0.2))), ar=dict(blink=[1.3]))


# сцена tell
TELL = porch("tell", (13, 0, -0.20), [(740, 880, 1.34), (760, 850, 1.52)], ar=dict(blink=[1.4, 3.1], lean=lambda t, s: 1.2 * sway(t, 9, 2.4)))


# сцена behind
BEHIND = dict(name="behind", at=(13, 7, -0.12), pic=O + "du5-ardi", into=8, cam=[(590, 1000, 1.03), (580, 960, 1.12)], shake=0.8, dust=(150, 500, 900, 1600, 30, 0.22), lamp=[(190, 1180, 360, 380, 0.10)],
              faces=[dict(who=None, head=(640, 610, 225, 235), neck=(650, 880), body=(680, 1040, 170, 130), live=0.6)],
              bones={"palms": (dict(ellipses=[(430, 1030, 170, 110)], blur=40), (600, 1120), lambda t, s: dict(dy=-5 * K.breath(t, 3.0), rot=0.6 * sway(t, 3, 2.6)))})


# сцена amen
AMEN = dict(name="amen", at=(13, 12, -0.10), pic=O + "du3-stars", into=8, cam=[(560, 740, 1.24), (545, 860, 1.10)], shake=0.6, init=stars, pre=twinkle,
            lamp=[(455, 950, 330, 420, 0.13)], dust=(250, 700, 800, 1500, 18, 0.20))


# сцена heart
SOFTLY = dict(head=(510, 660, 395, 385), neck=(510, 1030), body=(510, 1160, 300, 120), live=0.6)
WHIS = dict(open="alt", a=[(435, 902), (648, 896), (545, 922), (545, 924), (545, 936), (540, 1020)], b=[(455, 905), (620, 903), (545, 910), (545, 926), (545, 940), (540, 1022)])


def peep(pic, alt, ep):
    """Шёпот + один открытый глаз из «хитрой» картинки."""
    return tools.adopt(alt, K.load(ep.parent / "10-duba/frames/du2b-sly.png"), (652, 800), (643, 749), 57, 41, blur=6)


def asleep(y):
    return {"palms": (dict(ellipses=[(520, 1340, 290, 180)], blur=60), (520, 1520), lambda t, s: dict(dy=-5 * K.breath(t, 3.2) - y(t, s)))}


HEART = dict(name="heart", at=(14, 0, -1.25), pic=O + "du6-tim", alt=O + "du6b-whisper", into=9, cam=[(520, 960, 1.0), (520, 900, 1.10)], shake=0.8,
             faces=[dict(who="second", lean=lambda t, s: -1.6 * ramp(t, 0.2, 1.6), mouth=WHIS, **SOFTLY)], bones=asleep(lambda t, s: 8 * ramp(t, 0.1, 1.2)),
             lamp=[(980, 800, 260, 1000, 0.10)], dust=(150, 300, 1050, 1700, 30, 0.24))


# сцена peek
OPEN = dict(zone=dict(ellipses=[(643, 749, 50, 34)], blur=6), len=0.10)
PEEK = dict(name="peek", at=(15, 0, -0.30), pic=O + "du6-tim", alt=O + "du6b-whisper", paint=peep,
            path=[(0, (520, 850, 1.22)), (lambda s: s.ev(15, 3, -0.1), (540, 830, 1.30)), (lambda s: s.ev(16, 0, -0.18), (560, 815, 1.34)), (lambda s: s.ev(16, 0, 0.28), (690, 850, 1.52)), (lambda s: s.sec, (695, 850, 1.55))], shake=0.8,
            faces=[dict(who="second", lean=lambda t, s: 1.8 * ramp(t, s.ev(15, 3, -0.2), s.ev(15, 3, 0.2)) + 2.0 * ramp(t, s.ev(16), s.ev(16, 0, 0.3)), nod=lambda s: [(s.ev(15, 4, 0.2), 0.7)], mouth=WHIS, **SOFTLY)],
            swap=[dict(at=lambda s: s.ev(15, 3, -0.12), **OPEN)], bones=asleep(lambda t, s: 6 * bump(t, s.ev(15, 3, 0.2), 0.2, 0.4) + 6 * bump(t, s.ev(15, 4, 0.2), 0.2, 0.4)),
            lamp=[(980, 800, 260, 1000, 0.14)], dust=(150, 300, 1050, 1700, 30, 0.24))


# сцена plan
PLAN = dict(name="plan", at=(17, 0, -0.10), pic=O + "du6-tim", alt=O + "du6b-whisper", paint=peep, path=[(0, (530, 900, 1.12)), (lambda s: s.ev(17, 3), (530, 880, 1.20)), (lambda s: s.sec, (530, 860, 1.28))], shake=0.8,
            faces=[dict(who="second", loud=1.15, lean=lambda t, s: -2.4 * bump(t, s.ev(17, 0, 0.2), 0.2, 0.5) + 2.6 * bump(t, s.ev(17, 3, 0.2), 0.25, 0.6), nod=lambda s: [(s.ev(17, 1, 0.2), 0.7), (s.ev(17, 4, 0.15), 0.8)], mouth=WHIS, **SOFTLY)],
            swap=[dict(at=-1.0, **OPEN)], bones=asleep(lambda t, s: 9 * bump(t, s.ev(17, 1, 0.1), 0.15, 0.3) + 9 * bump(t, s.ev(17, 4, 0.1), 0.15, 0.3)),
            lamp=[(980, 800, 260, 1000, 0.10)], dust=(150, 300, 1050, 1700, 30, 0.24))


# сцена hold
def jolt(t, a, b=1e9, rate=2.9):
    """Подскоки «велосипеда» на кочках между секундами a и b."""
    return abs(np.sin(np.pi * rate * (t - a))) if a < t < b else 0.0


BLOOM = (dict(polys=[[(0, 0), (620, 0), (560, 260), (420, 420), (260, 560), (0, 480)]], blur=50), 3.0, 80, 1.9)
LAWN = (dict(boxes=[(0, 1230, 300, 1560), (560, 1700, 1080, 1920)], blur=50), 2.0, 46, 2.3)


def smiles(pic, alt, ep):
    """Лавка: закрытые улыбки обоих с последнего кадра."""
    pic = tools.adopt(pic, alt, (362, 896), (366, 914), 60, 42)
    return tools.adopt(pic, alt, (711, 884), (710, 902), 56, 44)


SHUT = dict(ellipses=[(366, 914, 62, 44), (710, 902, 58, 46)], blur=5)


def rider(who, loud=1.0, **kw):
    a = dict(head=(392, 790, 150, 180), neck=(400, 975), mouth=dict(open="pic", soft=4, a=[(326, 914), (404, 909), (366, 923), (366, 925), (366, 934), (368, 966)], b=[(330, 912), (402, 906), (364, 908), (362, 934), (360, 943), (368, 972)]))
    b = dict(head=(752, 820, 145, 155), neck=(730, 960), mouth=dict(open="pic", soft=4, a=[(676, 888), (744, 906), (706, 907), (706, 909), (704, 918), (713, 950)], b=[(677, 893), (743, 902), (712, 897), (704, 924), (704, 932), (714, 956)]))
    return dict(who={"main": "main", "second": "second"}.get(who), loud=loud, **{**(a if who in ("main", "a") else b), **kw})


def legs(a, b, rate=2.9):
    """Ноги болтаются, кулаки держат невидимый руль, рука Тима машет; амплитуда растёт от a до b."""
    def go(k, rot, ph, dx=0.0, dy=0.0):
        return lambda t, s: (lambda q, w: dict(rot=rot * q * np.sin(w + ph), dx=dx * q * np.sin(w + ph), dy=dy * q * np.cos(w + ph)))(0.25 + 0.75 * ramp(t, a(s), b(s)), np.pi * rate * t)
    return {"foot1": (dict(polys=[[(0, 1440), (120, 1380), (240, 1440), (230, 1560), (150, 1620), (0, 1560)]], blur=22), (230, 1380), go(1, 5.0, 0)),
            "foot2": (dict(polys=[[(320, 1480), (480, 1470), (480, 1640), (420, 1690), (300, 1650)]], blur=18), (440, 1400), go(1, -4.0, 1.2)),
            "foot3": (dict(ellipses=[(622, 1560, 80, 70)], blur=20), (660, 1420), go(1, 4.0, 2.2)),
            "fists": (dict(ellipses=[(150, 1090, 90, 60), (370, 1160, 80, 66)], blur=30), (380, 1100), go(1, 2.6, 0.4, 0, 5)),
            "wave": (dict(ellipses=[(960, 1080, 150, 80)], blur=40), (800, 1040), go(1, 4.5, 0.9))}


HOLD = dict(name="hold", at=(17, "end", 0.34), pic="du7-bench", alt="du7b-smile", paint=smiles, use=SHUT, into=6, cam=[(470, 1000, 1.32), (455, 960, 1.44)], shake=1.6,
            faces=[rider("main", nod=lambda s: [(s.ev(18, 0, 0.3), 0.6)], lean=lambda t, s: 2.0 * ramp(t, s.ev(18), s.ev(18, 0, 0.3))), rider("b", lean=lambda t, s: 2.0 * sway(t, 3, 1.3))],
            bones=legs(lambda s: 0.3, lambda s: 9.0), wind=[BLOOM, LAWN], dust=(100, 500, 1000, 1500, 14, 0.14), lamp=[(700, 300, 600, 500, 0.05, (1.0, 0.84, 0.56))],
            post=lambda f, t, c, s: petals(f, t, c, [(250, -1.5, 190), (560, -2.6, 170), (120, 0.2, 210)]))


# сцена ride
RIDE = dict(name="ride", at=(19, 0, -0.14), pic="du7-bench", alt="du7b-smile", paint=smiles, use=SHUT,
            path=[(0, (560, 1010, 1.16)), (lambda s: s.ev(19, 1, -0.05), (545, 1000, 1.12)), (lambda s: s.ev(19, 1, 0.3), (540, 980, 1.0)), (lambda s: s.sec, (560, 985, 1.08))],
            faces=[rider("a", lean=lambda t, s: 2.2 * np.sin(np.pi * 2.9 * t) * ramp(t, s.ev(19, 1), s.ev(19, 1, 0.5))), rider("second", lean=lambda t, s: -2.4 * np.sin(np.pi * 2.9 * t + 0.7) * (0.3 + 0.7 * ramp(t, s.ev(19, 1), s.ev(19, 1, 0.5))))],
            bones={**legs(lambda s: s.ev(19, 1), lambda s: s.ev(19, 1, 0.5)),
                   "boys": (dict(polys=[[(230, 560), (880, 640), (1000, 1000), (1000, 1160), (800, 1350), (620, 1480), (200, 1480), (60, 1120), (200, 900)]], blur=70), (500, 1500),
                            lambda t, s: dict(dy=-13 * jolt(t, s.ev(19, 1, 0.15)), rot=0.5 * np.sin(np.pi * 2.9 * t) * ramp(t, s.ev(19, 1), s.ev(19, 1, 0.5))))},
            wind=[BLOOM, LAWN], dust=(100, 500, 1000, 1500, 14, 0.14), lamp=[(700, 300, 600, 500, 0.05, (1.0, 0.84, 0.56))],
            post=lambda f, t, c, s: petals(f, t, c, [(250, -1.5, 230), (560, -2.2, 210), (120, -0.4, 240), (420, 0.3, 230), (700, 0.0, 250), (60, 0.9, 240)], 200))


# сцена joy
JOY = dict(name="joy", at=(19, "end", 1.10), pic="du7b-smile", into=7, cam=[(530, 940, 1.24), (520, 900, 1.38)], shake=1.6,
           faces=[dict(who=None, head=(400, 770, 155, 185), neck=(400, 965), lean=lambda t, s: 1.8 * np.sin(np.pi * 2.4 * t)), dict(who=None, head=(762, 805, 150, 160), neck=(735, 950), lean=lambda t, s: -2.0 * np.sin(np.pi * 2.4 * t + 0.6))],
           bones={"boys": (dict(polys=[[(230, 560), (880, 640), (1000, 1000), (1000, 1160), (800, 1350), (620, 1480), (200, 1480), (60, 1120), (200, 900)]], blur=70), (500, 1500), lambda t, s: dict(dy=-7 * jolt(t, 0, rate=2.4)))},
           wind=[BLOOM, LAWN], dust=(100, 500, 1000, 1500, 14, 0.14), lamp=[(700, 300, 600, 500, 0.06, (1.0, 0.84, 0.56))],
           post=lambda f, t, c, s: petals(f, t, c, [(300, -1.8, 200), (600, -2.4, 190), (160, -0.9, 220), (480, -0.3, 230), (760, -1.2, 210)], 200))


# сцена конец
SHOTS = [SHOP, BEG, WISH, DAWN, YARD, AGAIN, EMPTY, ASK, SECRET, GUESS, NOWAY, NIGHTFALL, CREEP, PLEA, FORME, WHY, TELL, BEHIND, AMEN, HEART, PEEK, PLAN, HOLD, RIDE, JOY]


def SOUND(s):
    s.bed("yard", ["shop"], -3)
    s.bed("night", ["beg", "dawn"])
    s.bed("yard", ["yard"], 2)
    s.bed("night", ["again"])
    s.bed("yard", ["empty"], 2)
    s.bed("night", ["ask", "night"])
    s.bed("room", ["creep", "forme"], 2)
    s.bed("night", ["creep", "forme"], -9)
    s.bed("night", ["why", "tell"])
    s.bed("room", ["behind"], 2)
    s.bed("night", ["amen"])
    s.bed("room", ["heart", "plan"], 2)
    s.bed("night", ["heart", "plan"], -9)
    s.bed("orchard", ["hold", "joy"], 2)
    s.put(s.at("yard", 0.02), s.creak(0.35, 300), -32)
    s.put(s.at("yard", 0.20), s.step(0.2), -30)
    s.put(s.at("yard", 0.42), s.step(0.2), -32)
    s.put(s.at("empty", 0.02), s.creak(0.4, 270), -34)
    for i in (1, 2, 3):
        s.put(s.w(2, i, 0.02), s.rustle(0.22, 900, 4000), -38)
    s.put(s.at("creep", 0.10), s.creak(0.55, 210), -35)
    s.put(s.at("creep", 0.62), s.step(0.05), -36)
    s.put(s.at("heart", 0.25), s.rustle(0.6, 700, 3200), -38)
    s.put(s.at("hold", 0.10), s.creak(0.3, 240), -31)
    t, k = s.w(19, 1, 0.15), 0
    while t < s.T.total - 0.25:                              # лавка подпрыгивает в такт
        s.put(t, s.thud(105 + 12 * (k % 2), 0.05), -27 - 2 * (k % 2))
        s.put(t + 0.05, s.creak(0.16, 300 + 50 * (k % 3)), -35)
        t, k = t + 1 / 2.9, k + 1
