"""Успели (k07b): оба переводят дух, капли пота, облака за окном; на «А чемодан?» — крупнее, на «Вот это…» — лицо героя.

    python3 -I build/transfer_gate.py gate <выход.mp4> [--times …] [--stills "сек,сек"]

gate  phew-0.25 → END
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import road_kit as K  # noqa: E402
from plane_hold import sway  # noqa: E402

GLASS = [[(1332, 0), (1752, 0), (1752, 238), (1380, 268), (1310, 245), (1335, 190), (1335, 110)], [(1815, 0), (1920, 0), (1920, 228), (1815, 236)],
         [(908, 36), (1000, 14), (1010, 60), (985, 100), (965, 140), (908, 152)], [(908, 168), (965, 160), (985, 240), (1020, 290), (908, 300)]]
TOWER = (1477, 182)


def gate(T):
    im0 = K.load("k07b-made-it.png"); g0 = K.arr(im0)
    t0, t_what, t_this, t1 = T("phew-0.25"), T("whatof-0.1"), T("this-0.15"), T("END")
    yy, xx = np.mgrid[0:K.H, 0:K.W].astype(np.float32)
    sky = K.poly(GLASS, blur=2) * np.clip((g0[..., 2] - g0[..., 0] - 35) / 45, 0, 1)      # только голубое: башню и хвост не трогаем
    clear = np.stack([np.interp(yy[:, 0], [0, 150, 300], v) for v in ((92, 128, 176), (164, 192, 216), (232, 240, 244))], -1)[:, None].astype(np.float32)
    rng = np.random.default_rng(12)
    cloud = np.zeros((320, 1500), np.float32)
    cy, cx = np.mgrid[0:320, 0:1500].astype(np.float32)
    for _ in range(46):
        x, y, r = rng.uniform(0, 1500), rng.uniform(20, 290), rng.uniform(18, 46)
        for o in (-1500, 0, 1500):
            cloud += .42 * np.exp(-(((cx - x - o) / (r * 2.1)) ** 2 + ((cy - y) / (r * .55)) ** 2))
    cloud = np.clip(cloud - .15, 0, .85)
    w = sky[:320, 880:, None]
    base = (g0[:320, 880:] * (1 - w) + (.35 * g0[:320, 880:] + .65 * clear[:320]) * w)
    drops = [(560, 190, 42, .0), (592, 176, 30, .5), (548, 352, 46, .8), (1150, 292, 40, .2), (1232, 168, 26, .7), (1160, 318, 50, 1.2)]

    def draw(t):
        s = t - t0
        im = im0.copy()
        c = K.bilinear(cloud[..., None], ((cx[:, :1040] + 880 - 15 * s) % 1499).astype(np.float32), cy[:, :1040])[..., 0]
        a = (c * sky[:320, 880:])[..., None]
        im.paste(Image.fromarray(np.clip(base * (1 - a) + 255 * a, 0, 255).astype(np.uint8)), (880, 0))
        # маячок на башне
        b = K.bump((t * .9) % 1, .1, .05, .3)
        R = np.exp(-((xx[140:230, 1430:1530] - TOWER[0]) ** 2 + (yy[140:230, 1430:1530] - TOWER[1]) ** 2) / 90)[..., None] * np.array([255, 60, 50], np.float32) * b
        p = np.asarray(im.crop((1430, 140, 1530, 230)), np.float32)
        im.paste(Image.fromarray(np.clip(p + R, 0, 255).astype(np.uint8)), (1430, 140))
        # капли пота сбегают по лицу
        for x, y, run, lag in drops:
            u = ((s * .75 + lag) % 1.6) / 1.0
            if u < 1:
                lay = Image.new("RGBA", (80, 112), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
                d.polygon([(40, 14), (57, 58), (23, 58)], fill=(226, 242, 255, 200)); d.ellipse([20, 44, 60, 86], fill=(226, 242, 255, 210))
                d.ellipse([29, 58, 40, 72], fill=(255, 255, 255, 255))
                K.paste(im, lay, K.pose((40, 60), (x, y + run * u * u), 0, .19), alpha=math.sin(math.pi * u) ** .6)
        # тяжёлое дыхание: чаще вначале, потом успокаивается
        f = 2.6 - .9 * K.ramp(s, 0, 4)
        br = math.sin(2 * math.pi * f * s * .62)
        amp = K.lerp(7, 3.2, K.ramp(s, 0, 4.5))
        sway(im, (250, 20, 850, 715), (560, 330), (230, 300), .25 * amp * br, amp * br)
        sway(im, (930, 0, 1600, 715), (1215, 320), (250, 300), 0, .9 * amp * math.sin(2 * math.pi * f * s * .62 + 1.9))
        if t < t_what:
            return K.crop(im, 905, 452, 1.185)
        if t < t_this:
            return K.crop(im, 945, 345, 1.56)
        q = K.ramp(t, t_this, t1)
        return K.crop(im, 1195, 330, 1.85 + .22 * q * q)
    return draw


if __name__ == "__main__":
    K.cli({"gate": ("phew-0.25", "END", gate)}, "transfer")
