"""«Счёт» дороги: лазеры → томограф → гостиница → самолёт → ещё самолёт. Каждый план влетает на своём слове, на «всё это» все пять собираются вокруг утки."""
from lsf_kit import *

SCRATCH = Path("/tmp/claude-0/s/890608146494/scratchpad/suitcase")


def first(*paths):
    """Первый готовый клип из списка: сначала чистовой, потом черновой."""
    for p in paths:
        if Path(p).exists():
            return Path(p)
    raise SystemExit("нет ни одного клипа: " + ", ".join(map(str, paths)))


class Plane:
    """k04: самолёт, тележка чуть катится, мигает маячок."""

    def __init__(self):
        self.a = load("k04-apron.png")
        self.sun = np.exp(-(((np.mgrid[0:H, 0:W][1] - 30) / 520) ** 2 + ((np.mgrid[0:H, 0:W][0] - 480) / 330) ** 2)).astype(np.float32)

    def get(self, q):
        f = self.a.copy()
        light(f, (255, 190, 110), self.sun * (0.16 + 0.05 * math.sin(4 * q)))
        glint(f, 1592, 352, 120, 0.9 * max(0.0, math.sin(2 * math.pi * 1.6 * q)) ** 2, (255, 170, 60))
        return cam(f, 1080 + 46 * q, 520, 1.3 + 0.05 * q).astype(np.float32)


def count(S):
    R, l = S.out.parent, S.lang
    frag = first(EP / "render" / ("fragment.mp4" if l == "ru" else f"fragment-{l}.mp4"), EP / "render/fragment.mp4")
    load2 = first(EP / f"render/plane-{l}-3d.mp4", EP / "render/plane-ru-3d.mp4", SCRATCH / "ch/plane/render/plane-ru-3d.mp4", SCRATCH / "road/draft_load.mp4")
    bed = load("k01-duck-bed.png")
    apron = Plane()
    n2 = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(load2)], capture_output=True, text=True).stdout)
    # источник, с какой секунды и сколько играть (дальше — туда-обратно, чтобы план не сменился другим)
    clips = {"laser": (Clip(frag, hold=60), 17.0, 1.9), "ct": (Clip(frag, hold=60), 24.4, 1.8), "plane2": (Clip(load2, hold=120), max(n2 - 4.0, 0), 3.8)}
    order = ["laser", "ct", "hotel", "planes", "plane2"]
    T = {k: S.t(k) for k in order + ["all", "yours"]}
    duck = duck_layer()
    duck = np.dstack([np.asarray(Image.fromarray(to8(duck[..., i] * (255 if i == 3 else 1))).resize((420, 416), Image.Resampling.LANCZOS)).astype(np.float32) / (255 if i == 3 else 1) for i in range(4)])
    # куда плитки собираются: (центр x, центр y, масштаб, наклон)
    grid = {"laser": (350, 232, 0.305, -3), "ct": (960, 200, 0.305, 1.5), "hotel": (1570, 232, 0.305, 3), "planes": (430, 618, 0.305, 2.5), "plane2": (1490, 618, 0.305, -2.5)}
    halo = soft(560, 1.6)

    def source(k, t):
        q = max(t - T[k] + 0.12, 0)
        if k == "planes":
            return apron.get(q)
        if k == "hotel":                                                                              # ночь в гостинице для чемоданов: утка в кровати
            f = bed.copy() * (0.94 + 0.05 * math.sin(1.7 * q))
            return cam(f, 1000 - 10 * q, 470 - 8 * q, 1.3 + 0.06 * q).astype(np.float32)
        c, t0, span = clips[k]
        p = q % (2 * span)
        return c.get(round((t0 + min(p, 2 * span - p)) * FPS))

    def frame(t, n):
        k_all = ramp(T["all"] - 0.12, T["all"] + 0.34, t)
        live = [k for k in order if t >= T[k] - 0.12]
        if k_all <= 0:
            g = None
            for k in live[-2:]:                                                                       # новый план сбивает прежний: влетает сбоку
                p = ramp(T[k] - 0.12, T[k] + 0.06, t)
                f = source(k, t)
                if g is None or k == order[0]:
                    g = f
                    continue
                e = 1 - (1 - p) ** 3
                side = 1 if order.index(k) % 2 else -1
                x = int(round(side * W * (1 - e)))
                out = np.zeros_like(f)
                if side > 0:
                    out[:, :x], out[:, x:] = (g[:, W - x:] if False else np.roll(g, -int(W * 0.35 * e), 1)[:, :x]), f[:, :W - x]
                else:
                    c = W + x
                    out[:, c:], out[:, :c] = np.roll(g, int(W * 0.35 * e), 1)[:, c:], f[:, -x:] if x else f
                if 0 < abs(x) < W:                                                                    # светлая кромка на стыке
                    edge = x if side > 0 else W + x
                    out[:, max(edge - 7, 0):min(edge + 7, W)] = 255
                g = out
            bump = 1 + 0.035 * math.exp(-9 * max(t - T[live[-1]] - 0.06, 0)) if live else 1            # короткий удар камеры
            return cam(g, W / 2, H / 2, bump)
        g = np.zeros((H, W, 3), np.float32) + np.array([24, 42, 74], np.float32)                     # собрались вокруг утки
        light(g, (255, 206, 90), halo * 0.75 * k_all, 960 - 560, 560 - 560)
        for i, k in enumerate(["laser", "ct", "hotel", "planes", "plane2"]):
            e = back(ramp(T["all"] - 0.12 + 0.03 * i, T["all"] + 0.26 + 0.03 * i, t), 1.25)
            gx, gy, gs, gr = grid[k]
            if k == order[-1]:
                x, y, s, r = mix(W / 2, gx, e), mix(H / 2, gy, e), mix(1.0, gs, e), gr * e
            else:
                x, y, s, r = mix(gx + (gx - 960) * 1.6 + (0 if gx != 960 else 0), gx, e), mix(gy - 700, gy, e), gs, gr * e
            y += 6 * math.sin(2 * math.pi * 0.5 * t + i) * k_all
            f = source(k, t)
            sm = np.asarray(Image.fromarray(to8(f)).resize((int(W * max(s, 0.02)), int(H * max(s, 0.02))), Image.Resampling.BILINEAR if s > 0.5 else Image.Resampling.BOX)).astype(np.float32)
            b = 9
            card = np.zeros((sm.shape[0] + 2 * b + 2, sm.shape[1] + 2 * b + 2, 4), np.float32)
            card[1:-1, 1:-1, :3], card[1:-1, 1:-1, 3] = 250, 1
            card[1 + b:1 + b + sm.shape[0], 1 + b:1 + b + sm.shape[1], :3] = sm
            ch, cw = card.shape[:2]
            if k_all > 0.15:
                stick(g, np.dstack([np.zeros((ch, cw, 3), np.float32), np.full((ch, cw), 0.35, np.float32)]), cw / 2, ch / 2, x + 8, y + 14, r)
            stick(g, card, cw / 2, ch / 2, x, y, r)
        d = ramp(T["all"] + 0.12, T["all"] + 0.5, t)
        if d > 0:
            e = back(d, 2.0)
            bob = 10 * abs(math.sin(2 * math.pi * 1.1 * (t - T["all"])))
            over(g, (8, 16, 34), blur(ellipse(200, 30, 150, 16, 8, (400, 60)), 4) * 0.5 * clamp(e), 760, 806)
            stick(g, duck, 214, 380, 960, 836 - bob + 500 * (1 - e), 4 * math.sin(2 * math.pi * 1.1 * (t - T["all"])), 1.0)
        return g
    return frame


CLIPS = {"final-{l}-count": count}
