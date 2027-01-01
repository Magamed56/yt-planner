"""Календарь (3D) + «платят»: на пустую доску, где были три месяца, влетает монета со знаком $ и держится за доску, пока едет камера."""
from lsf_kit import *

BOARD = (-0.86, 0.47, -0.54)                                  # центр доски календаря в сцене scene-store


def coin(r=150):
    k, s = 3, 2 * r + 60
    c = s * k / 2
    Y, X = np.mgrid[0:s * k, 0:s * k].astype(np.float32)
    d = np.hypot(X - c, Y - c) / (r * k)
    a = np.zeros((s * k, s * k, 4), np.float32)
    shine = 0.5 - 0.5 * ((X - c) * 0.6 + (Y - c) * 0.8) / (r * k)
    for rad, lo, hi in ((1.0, (150, 92, 14), (226, 160, 36)), (0.95, (232, 166, 30), (255, 226, 104)), (0.80, (176, 112, 18), (206, 140, 28)), (0.77, (226, 158, 26), (255, 206, 62))):
        m = np.clip((rad - d) * r * k / 2, 0, 1)[..., None]
        a[..., :3] += ((np.array(lo, np.float32) + (np.array(hi, np.float32) - np.array(lo, np.float32)) * shine[..., None]) - a[..., :3]) * m
    a[..., 3] = np.clip((1 - d) * r * k / 2, 0, 1)
    im = Image.new("L", (s * k, s * k), 0)
    f = ImageFont.truetype(FONT, int(r * 1.25 * k))
    d2 = ImageDraw.Draw(im)
    d2.text((c, c), "$", font=f, fill=255, anchor="mm")
    t = np.asarray(im).astype(np.float32)[..., None] / 255
    a[..., :3] += (np.array([120, 70, 8], np.float32) - a[..., :3]) * np.roll(t, (k * 3, k * 2), (0, 1)) * 0.8
    a[..., :3] += (np.array([255, 246, 206], np.float32) - a[..., :3]) * t
    pre = np.dstack([a[..., :3] * a[..., 3:], a[..., 3:] * 255])
    sm = np.asarray(Image.fromarray(to8(pre), "RGBA").resize((s, s), Image.Resampling.LANCZOS)).astype(np.float32)
    al = sm[..., 3:] / 255
    return np.dstack([sm[..., :3] / np.maximum(al, 1e-3), al[..., 0]])


def months(S):
    src = Clip(S.out.parent / f"store-{S.lang}-3d.mp4")
    tl = json.loads((EP / f"scene-store/timeline-{S.lang}.json").read_text(encoding="utf-8"))
    L, pay = coin(), S.t("pays-0.02")
    ios = lambda k: 0.5 - 0.5 * math.cos(math.pi * k)

    def screen(t):
        """Та же камера, что в сцене: где сейчас центр доски и сколько точек в единице длины."""
        a, b = ios(ramp(0, tl["m3"], t)), ios(ramp(tl["m3"], tl["sale"], t))
        pos = np.array([mix(mix(-0.75, -0.1, a), 0.85, b), mix(0.62, 0.72, a), mix(mix(2.35, 3.05, a), 3.5, b) - 0.57 * (1 - a)])
        at = np.array([mix(mix(-0.62, -0.28, a), 0.75, b), mix(0.36, 0.3, a), -0.3])
        z = (pos - at) / np.linalg.norm(pos - at)
        x = np.cross([0, 1, 0], z); x /= np.linalg.norm(x)
        v = np.array(BOARD) - pos
        f = H / 2 / math.tan(math.radians(33 / 2)) / -(v @ z)
        return W / 2 + (v @ x) * f, H / 2 - (v @ np.cross(z, x)) * f, f

    def frame(t, n):
        f = src.get(n)
        q = t - pay
        if q > 0:
            x, y, k = screen(t)
            e = ramp(0, 0.42, q)
            flip = math.cos(math.pi * 3 * (1 - (1 - (1 - e) ** 2.4)))                              # переворачивается и ложится
            s = k * 0.27 / 150 * mix(2.0, 1.0, 1 - (1 - e) ** 3)
            stick(f, L[..., :] * np.array([0, 0, 0, 0.45], np.float32), L.shape[1] / 2, L.shape[0] / 2, x + 10 + 40 * (1 - e), y + 14 + 60 * (1 - e), 0, s * max(abs(flip), 0.06), s)
            stick(f, L, L.shape[1] / 2, L.shape[0] / 2, x, y - 130 * (1 - e) ** 2, 3 * wob(t, 0.5), s * max(abs(flip), 0.06) * (1 - 0.05 * (1 + math.sin(2.4 * t)) * (e >= 1)), s)
            for i, c in enumerate((0.42, 1.35)):
                glint(f, x + k * 0.15, y - k * 0.16, 90, math.exp(-3.5 * (q - c)) if q > c else 0, (255, 250, 220), 0.3)
        return f
    return frame


CLIPS = {"store-{l}-months": months}
