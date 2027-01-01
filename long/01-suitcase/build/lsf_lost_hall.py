"""k08 → k08b: пустая лента едет, шторки шевелятся, висят часы; на «Паника?» время прыгает — темнеет, стрелки крутятся, дети уже сидят."""
from lsf_kit import *

CX, CY, CR = 1262, 128, 66                                   # часы: центр и радиус на картинке


def clock_body():
    """Двусторонние подвесные часы без цифр (рисуем в 4 раза крупнее и уменьшаем)."""
    k, s = 4, 2 * CR + 40
    im = Image.new("RGBA", (s * k, (s + 120) * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c, top = s * k // 2, 120 * k
    d.rectangle([c - 5 * k, 0, c + 5 * k, top + 24 * k], fill=(150, 152, 160, 255))
    d.rectangle([c - 5 * k, 0, c - 1 * k, top + 24 * k], fill=(196, 198, 205, 255))
    cy = top + s * k // 2
    for r, col in ((CR + 9, (70, 74, 84)), (CR + 7, (168, 171, 180)), (CR + 3, (92, 96, 106)), (CR, (246, 244, 238))):
        d.ellipse([c - r * k, cy - r * k, c + r * k, cy + r * k], fill=(*col, 255))
    for i in range(60):
        a = math.radians(i * 6)
        r0, r1, w = (CR - 15, CR - 5, 5) if i % 5 == 0 else (CR - 8, CR - 5, 2)
        if i % 5 == 0 or True:
            d.line([c + r0 * k * math.sin(a), cy - r0 * k * math.cos(a), c + r1 * k * math.sin(a), cy - r1 * k * math.cos(a)], fill=(44, 50, 62, 255), width=w * k // (1 if i % 5 == 0 else 2))
    sh = Image.new("L", im.size, 0)                           # мягкая тень по верхнему краю циферблата
    ImageDraw.Draw(sh).ellipse([c - CR * k, cy - CR * k, c + CR * k, cy + CR * k], fill=70)
    ImageDraw.Draw(sh).ellipse([c - (CR - 1) * k, cy - (CR - 8) * k, c + (CR - 1) * k, cy + (CR + 6) * k], fill=0)
    im.paste((40, 44, 60), (0, 0), sh.filter(ImageFilter.GaussianBlur(3 * k)))
    im = im.resize((s, s + 120), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(0.7))
    a = np.asarray(im).astype(np.float32)
    a[..., 3] /= 255
    return a


def hand_layer(length, tail, width, color):
    k, h = 4, length + tail + 8
    im = Image.new("RGBA", (24 * k, h * k), (*color, 0))
    ImageDraw.Draw(im).rounded_rectangle([(12 - width / 2) * k, 4 * k, (12 + width / 2) * k, (h - 4) * k], radius=width * k // 2, fill=(*color, 255))
    a = np.asarray(im.resize((24, h), Image.Resampling.LANCZOS)).astype(np.float32)
    a[..., 3] /= 255
    return a, 12, length + 4


def draw_clock(img, body, hands, minutes, sec, smear=0.0, shade=1.0, sway=0.0):
    h, w = body.shape[:2]
    stick(img, body, w / 2, 6, CX, CY - (h - w / 2 - 6), sway, 1.0, shade=shade)
    px, py = CX - math.sin(math.radians(sway)) * (h - w / 2), CY
    for (L, ax, ay), ang in ((hands[0], minutes / 2), (hands[1], minutes * 6), (hands[2], sec * 6)):
        for j in range(6 if smear else 1):                    # при прыжке стрелка смазана веером
            stick(img, L, ax, ay, px, py, ang - j * smear * (0.25 if ang == minutes / 2 else 1.0), 1.0, opacity=1.0 if not smear else 0.34, shade=shade)
    over(img, (44, 50, 62), ellipse(8, 8, 4.5, 4.5, 0.6, (16, 16)), px - 8, py - 8)
    return img


def flap_geo():
    top = lambda X: 168 - (X - 1560) * 0.083                  # верхний край проёма
    bot = lambda X: 478 - (X - 1560) * 0.02
    area = poly([(1560, 166), (1830, 143), (1830, 470), (1562, 482)], 2)
    return top, bot, area


def evening(img, sky, k):
    """Свет к вечеру: стекло теплеет, зал чуть темнее и рыжее."""
    if k <= 0:
        return img
    w = sky[..., None] * k
    warm = img * np.array([1.02, 0.90, 0.80], np.float32) * (1 - 0.1 * k)
    glass = img.mean(2, keepdims=True) * np.array([1.12, 0.80, 0.62], np.float32) + np.array([14, 2, 6], np.float32)
    out = img + (warm - img) * k
    return out + (glass - out) * w * 0.85


def patched(img, kids, belt, ref):
    """Лента без детей: на их месте — участок той же ленты правее (ref), подогнанный по тону."""
    hole = np.clip(blur(near(kids, 14), 8) * 2, 0, 1)
    side = np.concatenate([ref[:, 300:], ref[:, -300:]], 1)
    off = np.concatenate([1 - belt[:, 300:], np.ones((H, 300), np.float32)], 1)
    tone = blur(heal(img, np.maximum(hole, 1 - belt), 2), 24) / np.maximum(blur(heal(side, off, 2), 24), 8)
    return img + (side * np.clip(tone, 0.5, 1.8) - img) * hole[..., None]


def hall(S):
    a, b = load("k08-empty.png"), load("k08b-empty-wait.png")
    belt = poly([(497, 548), (540, 505), (640, 484), (800, 470), (1000, 462), (1400, 484), (1560, 484), (1835, 458), (1908, 456), (1900, 500), (1800, 556), (1600, 622), (1400, 656), (1250, 663), (1000, 655), (800, 632), (640, 600), (520, 570)], 2)
    wall = poly([(800, 450), (1560, 440), (1560, 485), (1400, 494), (1200, 511), (1000, 522), (780, 533), (640, 524), (600, 500)], 2)   # внутренний борт стоит на месте
    belt = np.clip(belt - wall, 0, 1)
    kidsA = np.maximum(differ(a, b, 12, 26, 3) * poly([(560, 30), (850, 30), (850, 900), (560, 900)], 1), poly([(588, 240), (775, 240), (790, 480), (770, 640), (600, 640), (580, 470)], 1))
    kidsB = np.maximum(differ(b, a, 12, 26, 3) * poly([(700, 300), (1420, 300), (1420, 900), (700, 900)], 1), poly([(1075, 480), (1290, 480), (1310, 660), (1000, 660)], 1))
    vx, vy = (lambda X, Y: -46 * (0.35 + np.clip((Y - 460) / 200, 0, 1))), (lambda X, Y: 40 * (0.35 + np.clip((Y - 460) / 200, 0, 1)))
    fa, fb = Flow(a, belt * (1 - kidsA), vx, vy), Flow(b, belt * (1 - kidsB), vx, vy)
    fa.src, fb.src = patched(a, kidsA, belt, a), patched(b, kidsB, belt, a)
    top, bot, area = flap_geo()
    flaps = Warp((1540, 120, 1850, 500), area)
    sky = np.clip((a[..., 2] - a[..., 0] - 12) / 40, 0, 1) * np.clip((a.mean(2) - 110) / 60, 0, 1) * (np.mgrid[0:H, 0:W][0] < 440)
    skyA = blur(sky * (1 - blur(differ(a, b, 12, 26, 2), 1)), 1.2)
    sb = np.clip((b[..., 2] - b[..., 0] - 12) / 40, 0, 1) * np.clip((b.mean(2) - 110) / 60, 0, 1) * (np.mgrid[0:H, 0:W][0] < 440)
    skyB = blur(sb, 1.2)
    body, hands = clock_body(), (hand_layer(32, 9, 7, (34, 38, 50)), hand_layer(50, 11, 5, (34, 38, 50)), hand_layer(54, 15, 2, (214, 62, 48)))
    # дыхание и мелкие движения
    breath = Warp((180, 20, 860, 560), np.maximum(poly([(230, 60), (470, 60), (520, 420), (270, 520)], 40), poly([(600, 40), (830, 40), (800, 480), (580, 480)], 40)))
    toe = Warp((370, 790, 540, 900), blur(poly([(384, 824), (440, 806), (530, 850), (530, 894), (392, 894)], 3), 3) * along((402, 872), (470, 850), 0, 0.5))
    breathB = Warp((740, 300, 1430, 760), np.maximum(poly([(1060, 320), (1290, 320), (1310, 620), (1020, 660)], 40), poly([(770, 560), (930, 540), (880, 720), (740, 760)], 34)))
    feet = Warp((120, 770, 460, 1030), np.maximum(poly([(150, 800), (210, 800), (300, 880), (290, 970), (210, 970)], 10), 0))
    feet2 = Warp((300, 820, 480, 1030), poly([(330, 838), (400, 832), (440, 890), (440, 970), (370, 995), (318, 980)], 10))
    jump, gap = S.t("panic-0.1"), 0.62
    none, mid = S.t("none-0.05"), jump + 0.32

    def frame(t, n):
        late = t >= mid
        base = (b if late else a).copy()
        (fb if late else fa).draw(base, t)
        puff = 1 + 2.2 * math.exp(-((t - none - 0.55) / 0.35) ** 2)                      # «вот сейчас выедет…» — и ничего
        flaps.apply(base, strips(top, bot, lambda X: (5.5 * np.sin(2 * np.pi * 0.42 * t - X / 46.0) + 3 * np.sin(2 * np.pi * 0.71 * t + X / 29.0)) * puff))
        if late:
            breathB.apply(base, lambda X, Y, w: (0 * X, (1.8 * math.sin(2 * math.pi * 0.27 * t) * np.clip((700 - Y) / 300, 0, 1)) * w))
            feet.apply(base, turn(270, 930, 3.2 * wob(t, 0.55, 1)))
            feet2.apply(base, turn(440, 940, 3.0 * wob(t, 0.5, 5)))
        else:
            breath.apply(base, lambda X, Y, w: (0 * X, (1.7 * np.sin(2 * np.pi * 0.3 * t + (X > 540) * 1.4) * np.clip((560 - Y) / 300, 0, 1)) * w))
            toe.apply(base, turn(402, 874, -7.0 * max(0.0, math.sin(2 * math.pi * 2.1 * t)) ** 1.5 * smooth(0.4, 0.7, t)))
        k = smooth(jump, jump + gap, t)
        base = evening(base, skyB if late else skyA, smooth(mid - 0.2, jump + gap, t))
        spin = 0 < k < 1
        draw_clock(base, body, hands, 8 * 60 + 12 + t / 60 + 185 * k, t // 1 + back(ramp(0, 0.16, t % 1), 2.5) - 1 if not spin else 0, smear=9.0 if spin else 0.0, shade=mix(1.0, 0.86, smooth(mid - 0.2, jump + gap, t)), sway=0.7 * wob(t, 0.25))
        if 0 < k < 1:                                                                    # день гаснет и снова светлеет — поза меняется в самой темноте
            d = abs(t - mid)
            dark = math.exp(-(d / 0.13) ** 2)
            base = base * (1 - 0.86 * dark) + np.array([8, 12, 34], np.float32) * dark * 0.55
        if none <= t < jump:
            f = cam(base, 1540, 345 + 4 * wob(t, 0.1), 1.92)
        else:
            f = cam(base, 960 + 4 * wob(t, 0.07), 520, 1.035)
        return f
    return frame


CLIPS = {"lost-{l}-hall": hall}
