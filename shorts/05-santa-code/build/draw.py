#!/usr/bin/env python3
"""Всё, что в выпуске «Письмо с ошибкой» рисуется в монтаже. Локально и бесплатно: Pillow, numpy, ffmpeg.

    python3 -I shorts/05-santa-code/build/draw.py            # оба языка
    python3 -I shorts/05-santa-code/build/draw.py ru         # один язык (общие файлы тоже)

Что получается (в папке выпуска):
  overlays/envelope-<язык>.mp4  кремовый конверт с адресом: наезд на индекс, три красных кольца-штемпеля, отъезд.
                                Картинка у языков одна (адрес настоящий, латиницей); разное только время событий —
                                оно берётся из build/<язык>.json (блок "_draw" и границы сегмента с этим клипом).
  overlays/03-haha-<язык>.png   кадр 03 с надписью на голубом конверте героя: «ХА-ХА-ХА» (ru) и «HA HA HA» (en).
  overlays/02-address.png       конверт с адресом и тремя кольцами — неподвижная картинка для справки.
  audio/sfx/stamp-thud.wav      тихий стук штемпеля (синтез, чужих записей нет).

Сначала правится build/<язык>.json, потом этот скрипт, потом сборщик shorts/build/story.py:
клип конверта рендерится ровно под длину своего сегмента, поэтому после правки времени его надо пересобрать.
"""
import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

EP = Path(__file__).resolve().parent.parent
OV = EP / "overlays"
W, H, FPS = 1080, 1920, 24
MONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-ExtraBold.ttf"   # ноль с точкой внутри — с буквой O не спутать

# ---------- время: то же, что считает shorts/build/story.py ----------


def timeline(cfg):
    """Возвращает when(v) — время готового ролика для записи из настроек — и длину ролика."""
    cuts = sorted(cfg["cuts"])

    def T(t):
        return t - sum(min(max(t - a, 0), b - a) for a, b in cuts)

    split, a_end = T(cfg["split"]), T(cfg["a_end"])
    puck_at = a_end + cfg.get("puck_gap", 0.22)
    puck_len = cfg["puck_len"] if cfg.get("puck") else 0.0
    b_at = puck_at + puck_len + cfg.get("b_gap", 0.45)
    end = b_at + (T(cfg["speech_end"]) - split) + cfg.get("tail", 0.85)
    anchor = {"start": 0.0, "a_end": a_end, "puck": puck_at, "puck_end": puck_at + puck_len, "b": b_at,
              "speech_end": b_at + T(cfg["speech_end"]) - split, "end": end}
    cap_at = []

    def TT(t):
        return T(t) if t < cfg["split"] else b_at + (T(t) - split)

    def when(v):
        if isinstance(v, dict):
            base = TT(v["src"]) if "src" in v else cap_at[v["cap"] - 1] if "cap" in v else anchor[v["at"]]
            return base + v.get("d", 0.0)
        return anchor[v] if isinstance(v, str) else float(v)

    for cap in cfg["captions"]:
        cap_at.append(when(cap[0]))
    return when, end


def segment_frames(cfg, when, end):
    """Первый кадр и число кадров каждого сегмента — как в сборщике."""
    total, f0, out = round(end * FPS), 0, []
    for s in cfg["segments"]:
        still = "img" in s or "frame" in s
        a, b = (s["frames"] + [None])[:2] if "frames" in s else (s.get("frame"), None)
        if still or b is None:
            n = round(when(s.get("until", "end")) * FPS) - f0
        elif b == "end":
            n = total - f0
        else:
            n = b - a + 1
        n = min(n, total - f0)
        out.append((f0, n))
        f0 += n
    return out


# ---------- общее: чернила на бумаге ----------


def grain(size, cell, seed):
    """Неровность краски: плавный шум 0…1 размером size."""
    rng = np.random.default_rng(seed)
    w, h = size
    small = Image.fromarray((rng.random((max(h // cell, 2), max(w // cell, 2))) * 255).astype(np.uint8))
    return np.asarray(small.resize((w, h), Image.BICUBIC), dtype=np.float32) / 255


def ink(base, mask, colour, strength, box=None):
    """Кладёт краску на бумагу умножением: фактура и тени бумаги остаются видны. mask — 'L' того же размера, что box."""
    box = box or (0, 0) + base.size
    paper = np.asarray(base.crop(box), dtype=np.float32)
    a = (np.asarray(mask, dtype=np.float32) / 255 * strength)[..., None]
    tint = np.array(colour, dtype=np.float32) / 255
    out = paper * (1 - a) + paper * tint * a
    base.paste(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)), box[:2])


# ---------- 1. Кремовый конверт: адрес, кольца, движение камеры ----------
K = 3                                   # пластина рисуется втрое крупнее кадра: текст остаётся чётким на наезде
ENVELOPE = (138, 688, 947, 1238)        # конверт на frames/02-envelope.png (лежит ровно, поворот меньше 0,2°)
ADDRESS = ["Santa Claus", "North Pole", "H0H 0H0", "Canada"]
CODE = "H0H 0H0"                        # латинские H, цифры ноль, пробел после третьего знака
SIZE, LINE, CODE_PITCH = 80, 104, 64    # кегль, шаг строк и шаг знаков индекса (он разрежён — кольцам нужно место)
INK, RED = (30, 34, 60), (200, 30, 36)


def address_layout():
    """Где стоят строки и нули — в пикселях исходной картинки. Строки стоят по центру конверта."""
    font = ImageFont.truetype(MONO, SIZE)
    cap = -font.getbbox("H", anchor="ls")[1]                    # высота прописной
    mid = (ENVELOPE[0] + ENVELOPE[2]) / 2
    top = (ENVELOPE[1] + ENVELOPE[3]) / 2 - (LINE * (len(ADDRESS) - 1) + cap) / 2
    base = [top + cap + LINE * i for i in range(len(ADDRESS))]
    code_y = base[ADDRESS.index(CODE)]
    cells = [mid + CODE_PITCH * (i - (len(CODE) - 1) / 2) for i in range(len(CODE))]      # центры знаков индекса
    zb = font.getmask("0").getbbox()                            # ширина самого знака, без полей
    zeros = [(cells[i], code_y - cap / 2) for i, ch in enumerate(CODE) if ch == "0"]
    return {"mid": mid, "base": base, "cap": cap, "cells": cells, "code_y": code_y, "zeros": zeros,
            "zero_w": zb[2] - zb[0], "code_mid": (mid, code_y - cap / 2)}


def address_plate():
    """Картинка 02, увеличенная в K раз, с адресом, написанным тёмными чернилами."""
    lay = address_layout()
    plate = Image.open(EP / "frames/02-envelope.png").convert("RGB").resize((W * K, H * K), Image.LANCZOS)
    font = ImageFont.truetype(MONO, SIZE * K)
    box = tuple(int(v * K) for v in ENVELOPE)
    mask = Image.new("L", (box[2] - box[0], box[3] - box[1]), 0)
    d = ImageDraw.Draw(mask)
    for line, y in zip(ADDRESS, lay["base"]):
        if line == CODE:
            for ch, cx in zip(CODE, lay["cells"]):
                d.text((cx * K - box[0], y * K - box[1]), ch, font=font, fill=255, anchor="ms")
        else:
            d.text((lay["mid"] * K - box[0], y * K - box[1]), line, font=font, fill=255, anchor="ms")
    mask = mask.filter(ImageFilter.GaussianBlur(0.35 * K))      # чернила чуть впитались в бумагу
    uneven = 0.9 + 0.1 * grain(mask.size, 9, 5)
    mask = Image.fromarray((np.asarray(mask, dtype=np.float32) * uneven).astype(np.uint8))
    ink(plate, mask, INK, 0.93, box)
    return plate, lay


def ring_patch(lay, i):
    """Кольцо-штемпель вокруг i-го нуля: маска 'L' и её левый верхний угол на пластине."""
    rng = np.random.default_rng(40 + i)
    cx, cy = lay["zeros"][i]
    rx, ry, sw = lay["zero_w"] / 2 + 11.5, lay["cap"] / 2 + 15.0, 8.0        # полуоси по середине линии и её толщина
    pad = 14
    half_w, half_h = rx + sw / 2 + pad, ry + sw / 2 + pad
    s = K * 2                                                   # рисуем вдвое крупнее — края выйдут гладкими
    size = (int(half_w * 2 * s), int(half_h * 2 * s))
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    c = (size[0] / 2, size[1] / 2)
    d.ellipse([c[0] - (rx + sw / 2) * s, c[1] - (ry + sw / 2) * s, c[0] + (rx + sw / 2) * s, c[1] + (ry + sw / 2) * s], fill=255)
    d.ellipse([c[0] - (rx - sw / 2) * s, c[1] - (ry - sw / 2) * s, c[0] + (rx - sw / 2) * s, c[1] + (ry - sw / 2) * s], fill=0)
    m = m.rotate(float(rng.uniform(-5, 5)), resample=Image.BICUBIC)         # штемпель ставят рукой — чуть криво
    m = m.resize((size[0] // 2, size[1] // 2), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.3 * K))
    uneven = np.clip(0.62 + 0.55 * grain(m.size, 14, 70 + i), 0, 1)         # краска легла неровно
    m = Image.fromarray((np.asarray(m, dtype=np.float32) * uneven).astype(np.uint8))
    return m, (round(cx * K - m.size[0] / 2), round(cy * K - m.size[1] / 2))


def stamp(plate, patch, scale=1.0, strength=0.9):
    """Ставит кольцо на пластину; scale > 1 — кольцо ещё «летит» (первые кадры после удара)."""
    m, (x, y) = patch
    if scale != 1.0:
        w, h = m.size
        m2 = m.resize((round(w * scale), round(h * scale)), Image.BICUBIC)
        x, y, m = x - (m2.size[0] - w) // 2, y - (m2.size[1] - h) // 2, m2
    ink(plate, m, RED, strength, (x, y, x + m.size[0], y + m.size[1]))


def ease_out(t):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    """Между двумя положениями камеры (cx, cy, масштаб); масштаб меняется в логарифме — наезд идёт ровно."""
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * t))


POP = [(1.42, 0.55), (1.16, 0.85), (0.97, 0.9)]     # первые кадры кольца: масштаб и плотность краски (удар штемпеля)
MOVE_IN, MOVE_OUT = 11, 14                           # кадров на резкий наезд к индексу и на отъезд


def envelope_clip(lang, cfg, plate, lay, patches):
    when, end = timeline(cfg)
    name = f"overlays/envelope-{lang}.mp4"
    idx = next(i for i, s in enumerate(cfg["segments"]) if s.get("clip") == name)
    f0, n = segment_frames(cfg, when, end)[idx]
    ev = cfg["_draw"]["envelope"]
    f_close = round(when(ev["closeup"]) * FPS) - f0             # наезд на индекс
    f_back = round(when(ev["back"]) * FPS) - f0                 # отъезд к целому адресу
    f_ring = [round(when(t) * FPS) - f0 for t in ev["rings"]]   # удары штемпеля
    assert 0 < f_close < f_back < n and len(f_ring) == 3 and f_close + MOVE_IN <= f_ring[0], (f_close, f_ring, f_back, n)
    assert all(b - a >= 2 for a, b in zip(f_ring, f_ring[1:])) and f_ring[-1] < f_back, f_ring

    mid = ((ENVELOPE[0] + ENVELOPE[2]) / 2, (ENVELOPE[1] + ENVELOPE[3]) / 2)
    full0, full1 = (W / 2, H / 2, 1.0), (mid[0], mid[1], 1.07)
    s0, s1 = 1.66, 1.75                                         # индекс крупно; весь адрес ещё в кадре
    code = lay["code_mid"]

    def close(s):                                               # индекс встаёт чуть левее и выше середины кадра:
        return (code[0] + (W / 2 - 510) / s, code[1] + (H / 2 - 870) / s, s)      # правые 15 % кадра остаются свободны

    back0, back1 = (mid[0], mid[1], 1.17), (mid[0], mid[1], 1.05)

    def camera(f):
        if f < f_close:
            return mix(full0, full1, f / max(f_close - 1, 1))
        slow = close(math.exp(math.log(s0) + (math.log(s1) - math.log(s0)) * (f - f_close) / max(f_back - 1 - f_close, 1)))
        if f < f_back:
            return mix(full1, slow, ease_out((f - f_close + 1) / MOVE_IN))
        far = mix(back0, back1, (f - f_back) / max(n - 1 - f_back, 1))
        return mix(close(s1), far, ease_in_out((f - f_back + 1) / MOVE_OUT))

    settled = [plate]                                           # пластины с 0, 1, 2 и 3 готовыми кольцами
    for p in patches:
        nxt = settled[-1].copy()
        stamp(nxt, p)
        settled.append(nxt)

    out = OV / f"envelope-{lang}.mp4"
    ff = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12",
                           "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    spare = 12                                                  # запас кадров в конце клипа
    for f in range(n + spare):
        g = min(f, n - 1)
        done = sum(g >= fr + len(POP) for fr in f_ring)         # сколько колец уже легло
        img = settled[done]
        flying = [(i, g - fr) for i, fr in enumerate(f_ring) if 0 <= g - fr < len(POP)]
        if flying:
            img = img.copy()
            for i, k in flying:
                stamp(img, patches[i], POP[k][0], POP[k][1])
        cx, cy, s = camera(g)
        cx = min(max(cx, W / 2 / s), W - W / 2 / s)             # камера не выходит за край картинки
        cy = min(max(cy, H / 2 / s), H - H / 2 / s)
        box = ((cx - W / 2 / s) * K, (cy - H / 2 / s) * K, (cx + W / 2 / s) * K, (cy + H / 2 / s) * K)
        ff.stdin.write(img.resize((W, H), Image.LANCZOS, box=box).tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg не записал клип конверта")
    print(f"{out.relative_to(EP)}: {n} кадров (+{spare} запас), сегмент с {f0 / FPS:.2f} с; "
          f"наезд {(f0 + f_close) / FPS:.2f}, кольца {', '.join(f'{(f0 + x) / FPS:.2f}' for x in f_ring)}, отъезд {(f0 + f_back) / FPS:.2f}")


# ---------- 2. Голубой конверт героя: смех, написанный маркером ----------
# Углы конверта на frames/03-haha.png (левый верхний, правый верхний, правый нижний, левый нижний; левый нижний
# закрыт большим пальцем — он достроен по краям). Конверт повёрнут примерно на 10,7° против часовой стрелки.
QUAD = [(173.2, 915.9), (446.0, 865.1), (487.0, 1068.0), (213.0, 1114.0)]
EW, EH = 278.0, 205.0                   # его размер в собственных единицах (пиксели исходной картинки)
LAUGH = {"ru": "ХА-ХА-ХА", "en": "HA HA HA"}      # ru — кириллица: латинское HA русский зритель прочтёт как «НА»
MARKER = (22, 26, 50)
# Буквы — из прямых штрихов маркера: (ширина в долях высоты, штрихи). Шрифта с почерком в системе нет.
GLYPH = {
    "Х": (0.48, [[(0.04, 0.0), (0.96, 1.0)], [(0.96, 0.0), (0.04, 1.0)]]),
    "А": (0.50, [[(0.0, 1.0), (0.5, 0.0), (1.0, 1.0)], [(0.2, 0.64), (0.8, 0.64)]]),
    "H": (0.46, [[(0.05, 0.0), (0.05, 1.0)], [(0.95, 0.0), (0.95, 1.0)], [(0.05, 0.5), (0.95, 0.5)]]),
    "-": (0.28, [[(0.08, 0.57), (0.92, 0.57)]]),
    " ": (0.30, []),
}
GLYPH["A"] = GLYPH["А"]                 # латинская A пишется так же
GAP, LETTER_H, TEXT_AT = 0.15, 52.0, (139.0, 96.0)      # зазор между буквами, высота букв и центр надписи на конверте


def homography(src, dst):
    """Коэффициенты для Image.transform(PERSPECTIVE): точка результата dst → точка исходной маски src."""
    rows, rhs = [], []
    for (u, v), (x, y) in zip(src, dst):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        rhs += [u, v]
    return np.linalg.solve(np.array(rows, dtype=np.float64), np.array(rhs, dtype=np.float64)).tolist()


def laugh_mask(text, r):
    """Надпись маркером в координатах конверта (r точек на единицу)."""
    rng = np.random.default_rng(sum(map(ord, text)))
    total = sum(GLYPH[ch][0] for ch in text) + GAP * (len(text) - 1)
    x = TEXT_AT[0] - total * LETTER_H / 2
    mask = Image.new("L", (int(EW * r), int(EH * r)), 0)
    d = ImageDraw.Draw(mask)
    for ch in text:
        gw, strokes = GLYPH[ch]
        h = LETTER_H * float(rng.uniform(0.95, 1.05))
        top = TEXT_AT[1] - h / 2 + LETTER_H * float(rng.uniform(-0.04, 0.04))
        lean = float(rng.uniform(-0.05, 0.03))                  # буквы чуть валятся — писали от руки
        for stroke in strokes:
            width = LETTER_H * 0.128 * float(rng.uniform(0.92, 1.08))
            pts = []
            for px, py in stroke:
                px += float(rng.uniform(-0.03, 0.03))
                py += float(rng.uniform(-0.025, 0.025)) if 0 < py < 1 else float(rng.uniform(-0.018, 0.018))
                pts.append(((x + (px * gw + lean * (0.5 - py)) * LETTER_H) * r, (top + py * h) * r))
            d.line(pts, fill=255, width=round(width * r), joint="curve")
            for px, py in pts:                                  # круглые концы штриха
                d.ellipse([px - width * r / 2, py - width * r / 2, px + width * r / 2, py + width * r / 2], fill=255)
        x += (gw + GAP) * LETTER_H
    return mask


def haha(lang):
    up = 2                                                      # картинка вдвое крупнее кадра: надпись чёткая и на наезде
    base = Image.open(EP / "frames/03-haha.png").convert("RGB").resize((W * up, H * up), Image.LANCZOS)
    r = 8
    mask = laugh_mask(LAUGH[lang], r)
    src = [(0, 0), (EW * r, 0), (EW * r, EH * r), (0, EH * r)]
    dst = [(x * up, y * up) for x, y in QUAD]
    xs, ys = [p[0] for p in dst], [p[1] for p in dst]
    box = (int(min(xs)) - 4, int(min(ys)) - 4, int(max(xs)) + 4, int(max(ys)) + 4)
    local = [(x - box[0], y - box[1]) for x, y in dst]
    warped = mask.transform((box[2] - box[0], box[3] - box[1]), Image.PERSPECTIVE, homography(src, local), Image.BICUBIC)
    warped = warped.filter(ImageFilter.GaussianBlur(0.5 * up))
    uneven = 0.88 + 0.12 * grain(warped.size, 7, 11)
    warped = Image.fromarray((np.asarray(warped, dtype=np.float32) * uneven).astype(np.uint8))
    ink(base, warped, MARKER, 0.9, box)
    out = OV / f"03-haha-{lang}.png"
    base.save(out, optimize=True)
    print(f"{out.relative_to(EP)}: {base.size[0]}×{base.size[1]}, надпись «{LAUGH[lang]}»")


# ---------- 3. Стук штемпеля ----------


def thud():
    """Короткий глухой стук: низкий тон с быстрым спадом и щелчок удара по бумаге. 0,085 с, пик −6 дБ."""
    sr, dur = 48000, 0.085
    t = np.arange(int(sr * dur)) / sr
    rng = np.random.default_rng(7)
    body = np.sin(2 * np.pi * (95 * t + (175 - 95) * 0.02 * (1 - np.exp(-t / 0.02)))) * np.exp(-t / 0.022)     # 175 → 95 Гц
    knock = rng.standard_normal(len(t))
    spec = np.fft.rfft(knock)
    freq = np.fft.rfftfreq(len(t), 1 / sr)
    spec[(freq < 350) | (freq > 1800)] = 0                     # шум удара: только середина, без шипения
    knock = np.fft.irfft(spec, len(t)) * np.exp(-t / 0.007)
    x = body + 0.5 * knock / np.abs(knock).max()
    x *= np.minimum(t / 0.0015, 1.0) * np.minimum((dur - t) / 0.012, 1.0)
    x = x / np.abs(x).max() * 10 ** (-6 / 20)
    out = EP / "audio/sfx/stamp-thud.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    print(f"{out.relative_to(EP)}: {dur} с")


if __name__ == "__main__":
    langs = sys.argv[1:] or ["ru", "en"]
    OV.mkdir(exist_ok=True)
    thud()
    plate, lay = address_plate()
    patches = [ring_patch(lay, i) for i in range(3)]
    ref = plate.copy()
    for p in patches:
        stamp(ref, p)
    ref.resize((W, H), Image.LANCZOS).save(OV / "02-address.png", optimize=True)
    for lang in langs:
        haha(lang)
        cfg = json.loads((EP / "build" / f"{lang}.json").read_text(encoding="utf-8"))
        envelope_clip(lang, cfg, plate, lay, patches)
