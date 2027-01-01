"""k10: «таких тут — половина зала». Сначала все чемоданы чёрные, по рядам бежит луч проверки; на «А наш» свет гаснет,
на «жёлтый» падает тёплый прожектор — и в нём наш; наклейки шлёпаются по одной; на «с уткой» из-за чемодана выглядывает утка."""
from lsf_kit import *

BOX = (868, 378, 1084, 690)                                                                # наш чемодан на k10


def rows(S):
    a, k11 = load("k10-black.png"), load("k11-note.png")
    lum = a @ np.array([0.3, 0.59, 0.11], np.float32)
    r, g, bl = a[..., 0], a[..., 1], a[..., 2]
    Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
    body = poly([(884, 432), (900, 424), (1056, 424), (1070, 436), (1070, 650), (886, 650)], 1.2)
    stickers = [(1007, 506, 25), (1020, 553, 23)]
    tag = poly([(1000, 418), (1030, 420), (1070, 498), (1066, 508), (1036, 510), (1018, 448)], 1.2)
    tag = np.clip(tag * np.clip((a.min(2) - 120) / 50, 0, 1) * 1.4, 0, 1)
    # без наклеек: те же строки корпуса левее
    bare = a.copy()
    for x, y, rr in stickers:
        m = ellipse(x, y, rr, rr, 1.2)[..., None]
        bare = bare * (1 - m) + np.roll(a, 70, 1) * m
    notag = np.asarray(Image.fromarray((np.clip(tag * 2, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7))).astype(np.float32)[..., None] / 255
    fill = np.where((Y > 432)[..., None], np.roll(bare, 92, 1), np.roll(a, 0, 1))
    bare_notag = bare * (1 - notag) + fill * notag
    # чёрный двойник: передняя стенка соседа (второй слева) на место нашей
    face = Image.fromarray(to8(a)).crop((316, 448, 498, 692)).resize((190, 228), Image.Resampling.LANCZOS)
    dark = a.copy()
    dark[423:651, 883:1073] = np.asarray(face).astype(np.float32)
    # пол без тёплой лужи: строки между чистыми краями
    plain = a.copy()
    for y in range(640, H):
        q = max(y, 752)                                                                       # выше — тени колёс соседей
        l, rr = a[q, 744:764].mean(0), a[q, 1186:1206].mean(0)
        k = np.linspace(0, 1, 430)[:, None]
        plain[y, 760:1190] = l * (1 - k) + rr * k
    plain[640:] = blur(plain[640:], 2)
    puddle = blur(np.clip(1.5 - np.hypot((X - 975) / 190, (Y - 790) / 150), 0, 1) * (Y > 676), 12)
    sides = np.clip((r - bl - 14) / 40, 0, 1) * (Y > 400) * (Y < 760) * (np.abs(X - 975) < 400) * (1 - body)
    gray = lum[..., None] * np.array([0.95, 0.96, 1.04], np.float32)
    off = a + (gray - a) * np.clip(blur(sides, 2), 0, 1)[..., None] * 0.9
    off += (plain - off) * puddle[..., None]
    off = off * (1 - notag) + (a * 0.16 + np.array([8, 8, 10], np.float32)) * notag
    off = off * (1 - body[..., None]) + dark * body[..., None]
    # прожектор
    spot = np.clip(1 - np.hypot((X - 975) / 260, (Y - 540) / 330), 0, 1) ** 0.8
    pool = np.clip(1 - np.hypot((X - 975) / 330, (Y - 690) / 120), 0, 1) ** 1.3
    beam = poly([(930, -40), (1020, -40), (1250, 720), (700, 720)], 26) * np.clip(1.05 - Y / 900, 0, 1) * (Y < 740)
    duck = duck_layer()
    lampmask = np.clip((lum - 205) / 40, 0, 1) * (Y < 150)
    T = {k: S.t(k) for k in ("half", "ours", "yellow", "two", "stickers", "duck", "remember")}
    ours_mask = np.maximum(body, poly([(886, 640), (1076, 640), (1072, 682), (884, 682)], 2))[..., None]
    handle = np.clip(poly([(933, 428), (933, 402), (942, 391), (960, 388), (998, 388), (1013, 392), (1021, 402), (1021, 428)], 0.8)
                     - poly([(944, 428), (944, 406), (950, 401), (1004, 401), (1011, 406), (1011, 428)], 0.8), 0, 1)
    top = poly([(868, 700), (872, 470), (886, 445), (896, 433), (906, 427), (1046, 427), (1060, 434), (1072, 450), (1080, 700)], 0.8)

    def frame(t, n):
        f = off.copy()
        # лампы: одна неисправна
        fl = 0.55 if (math.sin(t * 9.1) + math.sin(t * 23.7)) > 1.25 else 1.0
        f += (lampmask * ((X > 1100) & (X < 1260)) * (fl - 1) * 90)[..., None]
        # проверка ряд за рядом: холодная полоса света бежит из глубины к нам
        u = (t - 0.15) / max(T["ours"] - 0.25, 0.8)
        if 0 < u < 1:
            p = (u * 2) % 1.0
            y0 = 190 + 540 * p * p
            band = np.exp(-((Y - y0) / (10 + 46 * p)) ** 2) * (Y > 175) * clamp(6 * (1 - p)) * clamp(8 * p)
            f += (band * (0.35 + lum / 120))[..., None] * np.array([30, 56, 72], np.float32)
        on = ramp(T["yellow"] - 0.06, T["yellow"] + 0.05, t)
        night = smooth(T["ours"] - 0.05, T["ours"] + 0.18, t)
        f = f * (1 - 0.62 * night)
        if on > 0:
            pulse = 1 + 0.25 * math.exp(-9 * (t - T["yellow"])) if t > T["yellow"] else 1.0
            lit = bare_notag * np.array([1.06, 1.03, 0.95], np.float32)
            m = ours_mask[..., 0]
            f += (lit - f) * (m * on)[..., None]
            warm_floor = a * np.array([1.05, 1.0, 0.9], np.float32)
            f += (np.maximum(warm_floor, f) - f) * (np.maximum(pool, spot * (1 - m) * 0.55) * on)[..., None]
            f += (beam * on * pulse * (0.9 + 0.1 * wob(t, 1.3)))[..., None] * np.array([92, 74, 38], np.float32) * (1 - 0.72 * m)[..., None]
            # бирка висит и качается
            f += (a - f) * (tag * on)[..., None]
            for (x, y, rr), w in zip(stickers, ("two", "stickers")):
                k = ramp(T[w] - 0.02, T[w] + 0.16, t)
                if k > 0:
                    L = cut(a, ellipse(x, y, rr + 1, rr + 1, 1.0), (x - 34, y - 34, x + 34, y + 34))
                    stick(f, L, 34, 34, x, y, 40 * (1 - back(k)), 1 + 2.2 * (1 - back(k, 1.2)), opacity=clamp(k * 3))
                    q = (t - T[w] - 0.12) / 0.45
                    if 0 < q < 1:
                        R = np.hypot(X[y - 120:y + 120, x - 120:x + 120] - x, Y[y - 120:y + 120, x - 120:x + 120] - y)
                        light(f, (255, 255, 255), np.exp(-((R - rr - 46 * q) / 3.5) ** 2) * (1 - q) * 0.8, x - 120, y - 120)
            kd = ramp(T["duck"] + 0.02, T["duck"] + 0.3, t)
            if kd > 0:
                g = f.copy()
                up = back(kd, 2.2)
                stick(g, duck, 107, 190, 926 + 3 * wob(t, 0.5), 560 - 132 * up, -9 + 7 * math.sin(7.5 * t) * math.exp(-1.1 * (t - T["duck"])), 0.66, shade=0.98)
                keep = np.maximum(handle, top)[..., None]
                f = g * (1 - keep) + f * keep
            dust(f, t, (760, 60, 1190, 620), 46, 5, (255, 226, 160), (1.5, 3.4), 0.55 * on)
        z = smooth(T["ours"] + 0.05, T["two"] + 0.5, t)                                       # единственный наезд главы
        return cam(f, mix(960, 975, z), mix(520, 505, z), mix(1.02, 2.05, z))
    return frame


CLIPS = {"lost-{l}-rows": rows}
