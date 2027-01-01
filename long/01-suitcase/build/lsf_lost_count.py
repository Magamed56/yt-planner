"""3D-схема «сколько теряется»: цифры поверх клипа — 5 / 1000, 3 / 4, 1 / 5000. Без слов."""
from lsf_kit import *

CORAL, GREEN = (255, 122, 92), (92, 226, 150)


def pair(img, t, big, small, color, t_big, t_small, t_out, x=0):
    """Крупная цифра и «/ сколько всего» в верхнем углу (x — сдвиг вправо): каждая встаёт на своём слове."""
    gone = 1 - smooth(t_out - 0.18, t_out, t)
    if t_big <= t < t_out:
        k = ramp(t_big, t_big + 0.26, t)
        label(img, big, 260, x + 210, 190, scale=back(k, 2.4) * (1 + 0.02 * math.sin(5 * t)), fill=color, opacity=gone, outline=14)
    if t_small <= t < t_out:
        k = ramp(t_small, t_small + 0.24, t)
        m = smooth(t_big - 0.14, t_big + 0.12, t)                                            # сначала «сколько всего», потом отъезжает вправо под дробь
        label(img, small, 130, x + mix(110, 410, m), mix(205, 232, m), scale=mix(1.35, 1.0, m) * back(k, 1.6), opacity=gone, anchor="l", outline=10)
        label(img, "/", 130, x + 345, 232, opacity=gone * m, outline=10)
    return img


def count(S):
    src = Clip(S.out.parent / f"lost-{S.lang}-count-raw.mp4")
    T = {k: S.t(k) for k in ("thousand", "five", "three", "four", "late", "arrive", "forever", "one", "of5000", "search")}
    thousand = "1000" if S.lang == "ru" else "1,000"
    five_k = "5000" if S.lang == "ru" else "5,000"
    shade = np.clip(1 - np.hypot(np.mgrid[0:H, 0:W][1] / 900, np.mgrid[0:H, 0:W][0] / 480), 0, 1)[..., None].astype(np.float32)

    def frame(t, n):
        f = src.get(n)
        side = smooth(T["three"] - 0.1, T["three"] + 0.1, t) * (1 - smooth(T["forever"] + 0.1, T["forever"] + 0.4, t))
        f = f * (1 - 0.45 * (shade * (1 - side) + shade[:, ::-1] * side))
        pair(f, t, "5", thousand, CORAL, T["five"], T["thousand"] + 0.15, T["three"] - 0.12)
        pair(f, t, "3", "4", GREEN, T["three"] + 0.05, T["four"], T["forever"] + 0.1, x=1330)                       # справа: слева спускаются парашюты
        pair(f, t, "1", five_k, CORAL, T["one"], T["of5000"], T["search"] + 2)
        return f
    return frame


CLIPS = {"lost-{l}-count": count}
