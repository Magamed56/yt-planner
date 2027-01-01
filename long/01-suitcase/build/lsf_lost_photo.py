"""k12: «сфотографируй». Друг водит лампой, вспышка — и снимок чемодана застывает карточкой и проявляется. Цифра 1 — первая из двух вещей."""
from lsf_kit import *


def badge(img, t, t0, digit, x=168, y=170, size=230):
    """Жёлтая цифра «1» / «2» — счёт двух вещей."""
    if t >= t0:
        k = ramp(t0, t0 + 0.28, t)
        label(img, digit, size, x, y, scale=back(k, 2.4), fill=YEL, rot=-6 + 10 * (1 - back(k)) + 1.5 * wob(t, 0.4), outline=14)
    return img


def polaroid(a):
    """Снимок: вырез из той же картинки, белая рамка. Слой h×w×4 и маска самого изображения."""
    shot = Image.fromarray(to8(a)).crop((728, 362, 1242, 922)).resize((514, 560), Image.Resampling.LANCZOS)
    w, h = 514 + 56, 560 + 28 + 92
    card = Image.new("RGB", (w, h), (250, 248, 242))
    d = ImageDraw.Draw(card)
    d.rectangle([0, 0, w - 1, h - 1], outline=(226, 222, 212), width=2)
    d.rectangle([26, 26, 28 + 515, 28 + 561], fill=(210, 206, 198))
    card.paste(shot, (28, 28))
    pad = 40
    out = np.zeros((h + 2 * pad, w + 2 * pad, 4), np.float32)
    sh = np.zeros(out.shape[:2], np.float32)
    sh[pad + 10:pad + h + 10, pad + 2:pad + w + 2] = 0.5
    out[..., 3] = blur(sh, 12)
    out[pad:pad + h, pad:pad + w] = np.dstack([np.asarray(card).astype(np.float32), np.ones((h, w), np.float32)])
    pic = np.zeros(out.shape[:2], np.float32)
    pic[pad + 28:pad + 28 + 560, pad + 28:pad + 28 + 514] = 1
    return out, pic[..., None]


def photo(S):
    a = load("k12-photo.png")
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
    lamp = Limb(poly([(1020, 200), (1040, 160), (1105, 110), (1125, 70), (1180, 70), (1200, 130), (1188, 200), (1180, 270), (1110, 262)], 3), (1196, 146), (1100, 200), (0.0, 0.5), 60)
    vine = Limb(poly([(130, 220), (190, 230), (215, 400), (200, 560), (190, 730), (140, 720), (135, 480)], 6), (150, 240), (170, 700), (0.0, 1.0), 40)
    plant = Limb(poly([(1700, 110), (1920, 90), (1920, 540), (1850, 545), (1700, 420)], 6), (1880, 560), (1800, 200), (0.1, 1.0), 40)
    boy = Warp((190, 150, 720, 620), np.maximum(poly([(330, 180), (580, 180), (600, 420), (480, 560), (260, 560), (320, 320)], 40), 0))
    friend = Warp((1280, 10, 1680, 560), poly([(1330, 20), (1560, 20), (1640, 300), (1640, 460), (1470, 460), (1330, 240)], 36))
    pool = np.clip(1 - np.hypot((X - 985) / 470, (Y - 880) / 110), 0, 1) ** 1.2
    top = np.clip(1 - np.hypot((X - 1000) / 210, (Y - 470) / 160), 0, 1) ** 1.3 * (Y > 440)
    beam = poly([(1040, 205), (1180, 262), (1260, 900), (700, 900)], 30) * np.clip((Y - 190) / 90, 0, 1) * np.clip(1.25 - Y / 860, 0, 1)
    card, pic = polaroid(a)
    gray = card.copy()
    gray[..., :3] += (np.array([238, 236, 228], np.float32) - gray[..., :3]) * pic
    T = {k: S.t(k) for k in ("things", "photo", "before")}
    end, ch, cw = S.dur, card.shape[0], card.shape[1]

    def frame(t, n):
        f = a.copy()
        aim = 1 - smooth(T["photo"] - 0.35, T["photo"] - 0.1, t)                                 # прицелился — замер
        sway = (4.0 * math.sin(2 * math.pi * 0.62 * t) + 1.5 * math.sin(2 * math.pi * 1.3 * t)) * aim
        lamp.draw(f, sway)
        vine.draw(f, 1.5 * wob(t, 0.3, 2))
        plant.draw(f, 1.1 * wob(t, 0.27, 6))
        up = smooth(T["photo"] - 0.3, T["photo"] - 0.08, t) - smooth(T["photo"] + 0.25, T["photo"] + 0.6, t)
        boy.apply(f, lambda X_, Y_, w: (-3.0 * up * w, (1.5 * math.sin(2 * math.pi * 0.3 * t) + 4.5 * up) * np.clip((600 - Y_) / 300, 0, 1) * w))
        friend.apply(f, turn(1480, 480, 1.1 * wob(t, 0.45, 3) + 0.25 * sway))
        d = int(round(-sway * 5))                                                                # пятно света ходит за лампой
        p = np.roll(pool, d, 1)
        f += ((p - pool) * 46)[..., None] * np.array([1.0, 0.8, 0.45], np.float32)
        light(f, (255, 226, 160), np.clip(np.roll(beam, d, 1) * (0.10 + 0.015 * math.sin(9 * t)) + np.roll(top, d, 1) * 0.10, 0, 1))
        dust(f, t, (820, 250, 1230, 700), 34, 8, (255, 236, 190), (1.4, 3.0), 0.6)
        q = t - T["photo"]
        if 0 <= q < 1.2:
            glint(f, 672, 424, 520, math.exp(-7 * q), rot=0.3)
        g = cam(f, 960 + 4 * wob(t, 0.08), 512, 1.045).astype(np.float32)
        if q >= 0:
            g += (255 - g) * (0.96 * math.exp(-8.5 * q))
            k = ramp(0.06, 0.42, q)
            if k > 0:
                e = back(k, 1.5)
                dev = smooth(0.35, 1.0, q)
                L = gray + (card - gray) * dev
                L[..., :3] = np.where(pic > 0, L[..., :3] * (1 + 0.25 * (1 - dev)), L[..., :3])
                out = smooth(end - 0.2, end, t)
                x0, y0 = view(960, 512, 1.045)(690, 430)
                stick(g, L, cw / 2, ch / 2, mix(x0, 975, e), mix(y0, 425, e) + 900 * out ** 2, mix(-40, -5, e) + 1.1 * wob(t, 0.35) + 20 * out, mix(0.12, 1.0, e))
            badge(g, t, T["photo"] + 0.1, "1")
        return g
    return frame


CLIPS = {"lost-{l}-photo": photo}
