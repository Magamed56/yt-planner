"""Второй ботинок Тима на «дороге домой»: на присланной картинке обе ноги в носках, а мокрый ботинок один."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import kit as K

BOOT = [(202, 1600), (284, 1600), (289, 1640), (288, 1681), (269, 1687), (267, 1705), (262, 1715), (177, 1716), (172, 1704), (177, 1682), (187, 1661), (202, 1641), (199, 1622)]
CUFF = [(150, 1686), (197, 1687), (212, 1692), (240, 1695), (268, 1692), (297, 1681), (330, 1676), (330, 1800), (150, 1800)]


def shod(pic, walk, dx=0, dy=70):
    """pic — кадр в носках, walk — «идут по дороге» (sb1): ботинок с неё той же величины."""
    def mask(pts, sx=0, sy=0):
        m = Image.new("L", (200 * 4, 180 * 4))
        ImageDraw.Draw(m).polygon([((x + sx - 140) * 4, (y + sy - 1640) * 4) for x, y in pts], fill=255)
        return np.asarray(m.resize((200, 180), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255
    m = mask(BOOT, dx, dy) * mask(CUFF, dx, dy - 70)
    a = np.asarray(walk.convert("RGB").crop((140 - dx, 1640 - dy, 340 - dx, 1820 - dy)), np.float32)
    b = np.asarray(pic.convert("RGB").crop((140, 1640, 340, 1820)), np.float32)
    Y = np.arange(1640, 1820, dtype=np.float32)[:, None]
    shade = 1 - 0.42 * np.clip(1 - (Y - 1690 - dy + 70) / 22, 0, 1)                # под отворотом штанины темнее
    a = a * shade[..., None] * np.array((0.90, 0.80, 0.74), np.float32)
    out = pic.copy()
    out.paste(Image.fromarray(K.u8(b + (a - b) * m[..., None])), (140, 1640))
    return out
