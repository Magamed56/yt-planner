"""k13 → k13b: «когда потеряем… тебя». Герой разглядывает часы, на «когда» резко поворачивается в камеру; ноги друга замирают."""
from lsf_kit import *
from lsf_store_hall import Legs, kick, room, watch_life

BOX = (1060, 40, 1560, 660)


def look(S):
    a, b = load("k13-store.png"), load("k13b-dig.png")
    x0, y0, x1, y1 = BOX
    me = poly([(1070, 50), (1540, 50), (1540, 470), (1500, 640), (1080, 640)], 14)                    # мальчик целиком: из k13 (смотрит на часы)
    first = b + (a - b) * me[..., None]
    life, L = room(b), Legs(b)
    headw = poly([(1150, 110), (1240, 76), (1400, 90), (1440, 210), (1420, 300), (1360, 372), (1290, 372), (1220, 330), (1170, 290)], 24)
    hd = Warp((1060, 30, 1500, 480), headw)
    when, you = S.t("when-0.05"), S.t("you")
    T = 0.2                                                                                           # поворот головы

    def frame(t, n):
        u = ramp(when, when + T, t)
        late = u >= 0.5
        f = (b if late else first).copy()
        k = 1 - smooth(when - 0.1, when + 0.12, t)                                                    # ноги замерли — услышал
        tw = ring(t - you - 0.12, 4.5, 6)
        (l, r), h = kick(t, k)
        L.draw(f, [(l[0] + 6 * tw, l[1] + 9 * tw), (r[0] - 6 * tw, r[1] - 9 * tw)], h)
        if 0 < u < 1:                                                                                 # смаз поворота: голова сжата и смазана в сторону движения
            v = 1 - abs(2 * u - 1)
            acc, m = 0, 11
            for i in range(m):
                d = (i / (m - 1) - 0.5) * 52 * v
                acc = acc + hd.grab(f, lambda X, Y, w, d=d: (d * w + (X - 1290) * 0.14 * v * w, 0 * X))
            f[hd.y0:hd.y1, hd.x0:hd.x1] = acc / m
        else:
            s = ring(t - when - T, 3.2, 7) * 3.5 if late else 0
            hd.apply(f, turn(1300, 372, (1.2 * wob(t, 0.34) if not late else 0.7 * wob(t, 0.22)) + s, 0, 0))
        life(f, t)
        watch_life(f, t)
        if late:
            glint(f, 1444, 352, 60, math.exp(-4 * max(t - you, 0)) * (t >= you), rot=0.3)
        z = 1.3 + 0.16 * back(ramp(you - 0.05, you + 0.18, t), 1.4)                                   # на «тебя» — короткий рывок к лицу
        return cam(f, mix(1000, 1075, ramp(1.3, 1.46, z)), mix(430, 400, ramp(1.3, 1.46, z)), z)
    return frame


CLIPS = {"store-{l}-look": look}
