#!/usr/bin/env python3
"""Общий движок кыргызских роликов: картинки + готовый диалог → ролик. Вид подписей, плашки и звук — как в утверждённом «Нан».

    python3 -I islam-ky/build/film.py <выпуск> <папка с голосом> <папка сборки>                     # весь ролик
    python3 -I islam-ky/build/film.py <выпуск> <папка с голосом> <папка сборки> --at porch:0.5,1.2  # только кадры → look/
    python3 -I islam-ky/build/film.py <выпуск> <папка с голосом> <папка сборки> --only porch,stars  # только эти сцены

Голос — <папка>/<id>.wav (собирает golos/sobrat.sh), времена реплик — <выпуск>/dialog.json, слов — golos/*.words.json.
Сцены описаны в <выпуск>/film.py:
    TITLE  — вопрос первой реплики, стоит целиком (\\N — перенос, *слово* — жёлтое); None — первая реплика идёт подписями
    CAPS   — {номер реплики: [подписи]}; салават и «Пайгамбарыбыз Мухаммад» пишутся как все; слова сверяются с речью
    PLATE  — [(реплика, слово, реплика, текст)]: плашка источника с этого слова до конца второй реплики; text=None — source_line
    SHOTS  — сцены по порядку, см. класс Shot; TAIL — сколько секунд добавить в конце; SOUND(s) — звуки, см. sound.py
Сцены с прежним отпечатком не перерисовываются. Рот и веки берутся только из нарисованных картинок (см. kit.py).
"""
import argparse
import hashlib
import importlib.util
import json
import math
import re
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "islam-ky/01-nan-sadaka/build"), str(ROOT / "islam-ky/build"), str(ROOT / "shorts")]
import kit as K  # noqa: E402
import sloi  # noqa: E402
from fx import core  # noqa: E402
from kit import FPS, H, W, bump, ramp, sway, u8, zone  # noqa: E402

FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
ZONE = json.loads((ROOT / "islam-ky/profile.json").read_text(encoding="utf-8"))["frame"]
TOP, LOW, BIG, MIDX = (ZONE[k] for k in ("captions_top", "captions_bottom_max", "caption_size", "captions_center_x"))
MIDY, ROOM, PER_EM = (TOP + LOW) // 2, 2 * (ZONE["captions_right_max"] - MIDX), 1.2102


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ch = module(ROOT / "long/build/chapter.py", "chapter")


# ---------- времена ----------
class Times:
    """Слова и рты по готовому диалогу. line(n) — реплика с 1; w(n, i) — начало слова i (с 0), end(n) — конец речи реплики."""

    def __init__(self, ep, voice, tail):
        d = json.loads((ep / "dialog.json").read_text(encoding="utf-8"))
        self.id, self.lines, takes = d["id"], [], {}
        for r in d["lines"]:
            f = ROOT / "islam-ky/golos" / r["file"]
            v = takes.get(f) or takes.setdefault(f, ch.Voice(f, f.with_name(f.stem + ".words.json")))
            words = [w for w in r["text"].split() if ch.norm(w)]
            heard = [(t, x) for t, x in v.heard if r["from"] - 0.05 <= t < r["to"]]
            got = ch.align([ch.norm(w) for w in words], heard)
            pos = np.cumsum([0] + [len(w) + 1 for w in words])
            known = {0: r["from"] + 0.07, pos[-1]: r["to"] - 0.16}
            known.update({pos[i]: t for i, t in enumerate(got) if t is not None and i})
            xs = sorted(known)
            ts = np.maximum.accumulate([known[x] for x in xs])
            at = [round(float(np.interp(p, xs, ts)) - r["from"] + r["at"], 3) for p in pos[:-1]]
            self.lines.append({"who": r["speaker"], "words": words, "at": at, "start": round(r["at"] + 0.05, 3), "end": round(r["at"] + r["to"] - r["from"] - 0.14, 3)})
        self.wav = Path(voice) / f"{self.id}.wav"
        self.sr, x = ch.read(self.wav)
        self.total = d["total"] + tail
        self.n = round(self.total * FPS)
        self.mouths(np.asarray(x, float))

    def mouths(self, x):
        win, sr = int(self.sr * 0.045), self.sr
        pad = np.concatenate([np.zeros(win), x, np.zeros(sr * 6)])
        env = np.array([np.sqrt(np.mean(pad[int(f / FPS * sr) + win // 2:int(f / FPS * sr) + win // 2 + win * 2] ** 2)) for f in range(self.n + 24)])
        self.mouth = {w: np.zeros(self.n + 48) for w in ("main", "second", "sister")}
        for d in self.lines:
            f0, f1 = max(int(d["start"] * FPS) - 1, 0), min(int(d["end"] * FPS) + 3, self.n)
            e = env[f0:f1] / max(np.percentile(env[f0:f1], 92), 1e-6)
            near = np.convolve(np.pad(e, 3, mode="edge"), np.ones(7) / 7, "valid")
            u = np.clip(0.50 * e + 1.05 * (e - near) + 0.10, 0, 1) * np.clip((e - 0.10) / 0.12, 0, 1)
            for i in range(3, len(u)):                       # рот не висит открытым: на длинном гласном слегка прикрывается
                if min(u[i - 3:i]) > 0.62:
                    u[i] = min(u[i], 0.42)
            self.mouth[d["who"]][f0:f1] = np.clip(np.convolve(np.pad(u, 1), (0.18, 0.64, 0.18), "valid"), 0, 1)

    def w(self, n, i=0, d=0.0):
        r = self.lines[n - 1]
        return r["end"] + d if i == "end" else r["at"][i] + d

    def talk(self, who, f):
        """Плавная громкость речи — для кивков в такт."""
        m = self.mouth[who]
        return float(np.mean(m[max(f - 4, 0):f + 5])) if f < self.n else 0.0


# ---------- лицо ----------
class Say(K.Mouth):
    """Рот: open="alt" | "pic" — на какой картинке он открыт; "solo" — пары нет, закрытое положение получаем, сжимая открытый рот.
    a, b — точки закрытого и открытого рта: левый угол, правый угол, верхняя губа, нижняя губа (внутр. край), низ губы, подбородок."""

    def __init__(self, a, b, spec):
        pb = [tuple(map(float, p)) for p in spec["b"]]
        self.solo = spec["open"] == "solo"
        if self.solo and "a" not in spec:
            (_, yt), (_, yb) = pb[2], pb[3]
            gap, line = yb - yt, yt + (yb - yt) * 0.35          # губы смыкаются чуть ниже верхней
            pa = [pb[0], pb[1], (pb[2][0], line - gap * 0.02), (pb[3][0], line + gap * 0.05), (pb[4][0], line + gap * 0.05 + (pb[4][1] - yb)), (pb[5][0], pb[5][1] - gap * 0.45)]
        else:
            pa = [tuple(map(float, p)) for p in spec["a"]]
        xs, wide = [p[0] for p in pa[:2] + pb[:2]], abs(pb[1][0] - pb[0][0])
        e, low = wide * 0.20, max(pa[5][1], pb[5][1])
        ys = [p[1] for p in pa[:4] + pb[:4]]
        poly = [(min(xs) - e, min(ys) - e * 0.5), (max(xs) + e, min(ys) - e * 0.5), (max(xs) + e, max(pb[3][1], pa[3][1])), (pb[5][0] + wide * 0.42, low), (pb[5][0] - wide * 0.42, low), (min(xs) - e, max(pb[3][1], pa[3][1]))]
        super().__init__(a, b, list(zip(pa, pb)), polys=[spec.get("area", poly)], blur=spec.get("soft", max(wide * 0.06, 4)), mix=(-1.0, 0.0) if self.solo else (0.02, 0.32))

    def on(self, im, u):
        k = round(min(max(u, 0.0), 1.0) * self.N)
        if self.solo:
            self.steps[max(k - 1, 0)].on(im)
        elif k:
            self.steps[k - 1].on(im)


class Face:
    """Голова героя: покачивание, дыхание, кивки в такт речи, кудри, рот, веки.

    who — чей голос шевелит рот (None — молчит); head — (cx, cy, rx, ry) вместе с волосами или калпаком; neck — точка поворота;
    body — (cx, cy, rx, ry) груди; mouth — см. Say; lids — [(x, y, rx, ry)] закрытых глаз на «alt» ("lids_from": "pic");
    blink — секунды миганий внутри сцены или функция от сцены; nod — [(секунда, сила)]; live — общий размах (1)."""

    def __init__(self, i, pic, alt, base, spec):
        self.s, self.i = spec, i
        self.who, self.k = spec.get("who"), spec["head"][2] / 210 * spec.get("live", 1.0)
        cx, cy, rx, ry = spec["head"]
        soft = max(rx * 0.085, 8)
        self.bones = {f"head{i}": (zone(ellipses=[(cx, cy, rx, ry)], grow=rx * 0.05, blur=soft), spec["neck"])}
        if "body" in spec:
            bx, by, bw, bh = spec["body"]
            self.bones[f"body{i}"] = (zone(ellipses=[(bx, by, bw, bh)], blur=bw * 0.28), (bx, by + bh))
        m = spec.get("mouth")
        self.say = Say(pic if m["open"] == "solo" else base, {"alt": alt, "pic": pic, "solo": pic}[m["open"]], m) if m else None
        self.lids = K.Lids(base, pic if spec.get("lids_from") == "pic" else alt, spec["lids"], blur=spec.get("lids_soft", 5)) if "lids" in spec else None

    def paint(self, im, t, sc):
        if self.lids:
            times = self.s.get("blink", [0.5 + 0.37 * self.i, 2.9, 5.6])
            self.lids.on(im, K.blink_at(t, times(sc) if callable(times) else times))
        if self.say:
            u = float(sc.T.mouth[self.who][sc.f0 + int(round(t * FPS))]) if self.who else 0.0
            self.say.on(im, u * self.s.get("loud", 1.0))

    def move(self, t, sc):
        k, n = self.k, self.i * 7 + sc.seed
        talk = sc.T.talk(self.who, sc.f0 + int(round(t * FPS))) if self.who else 0.0
        br = K.breath(t, 3.1 + 0.3 * self.i, 0.37 * self.i)
        nod = sum(p * bump(t, a, 0.16, 0.34) for a, p in (self.s["nod"](sc) if callable(self.s.get("nod")) else self.s.get("nod", [])))
        out = {f"head{self.i}": dict(rot=0.75 * sway(t, n, 3.0) + 0.9 * talk - 0.6 * nod + self.s.get("lean", lambda t, s: 0)(t, sc), dx=2.0 * k * sway(t, n + 1, 2.6), dy=k * (-2.4 * br + 3.4 * talk + 9 * nod))}
        if "body" in self.s:
            out[f"body{self.i}"] = dict(dy=-3.0 * k * br)
        return out


# ---------- сцена ----------
class Shot:
    """Сцена. Поля:
    paint(pic, alt, папка) — собрать alt самому; shut(pic, папка) — та же pic, но рот закрыт (тогда alt остаётся для swap, а рот open="pic");
    name, at — (реплика, слово | "end", сдвиг) или 0; pic, alt — картинки; use — фигуры zone(), где сразу берётся alt;
    cam — [(cx, cy, z[, крен]), (…)] начало и конец, или path — [(с, (cx, cy, z)), …] по точкам; into — кадров мягкого входа; shake — дрожь камеры, px;
    faces — [Face]; swap — [dict(zone=…, at=с, back=с, len=с)] — кусок alt появляется и уходит (over=True — поверх рта и век);
    bones — {имя: (zone(), (x, y), f(t, s) → dict(dx, dy, rot, grow))}; вместо фигур zone() можно head=(cx, cy, rx, ry) — голова целиком,
    on="fon" | "geroy" — чей это кусок, если по силуэту решилось неверно; wind — [(zone(), размах px, длина волны, скорость)];
    lamp — [(x, y, rx, ry, сила, цвет | None)] — живой тёплый свет в точках картинки; dust — (x0, y0, x1, y1, штук, сила); rays — (Rays, сила);
    init(s), pre(im, t, s) — поверх исходника 2160×3840, post(f, t, cam, s) — поверх готового кадра float32.
    Внутри функций: s.ev(реплика, слово, сдвиг) — секунда от начала сцены, s.sec — длина, s.T — времена."""

    def __init__(self, T, spec, f0, f1, ep):
        self.T, self.s, self.f0, self.n, self.sec = T, spec, f0, f1 - f0, (f1 - f0) / FPS
        self.seed = int(hashlib.sha1(spec["name"].encode()).hexdigest()[:4], 16) % 900
        self.pic = K.load(ep / f"frames/{spec['pic']}.png")
        self.alt = K.load(ep / f"frames/{spec['alt']}.png") if "alt" in spec else None
        if "paint" in spec:
            self.alt = spec["paint"](self.pic, self.alt, ep)
        base = self.pic
        if "shut" in spec:
            base = spec["shut"](self.pic, ep)
        if "use" in spec:
            base = base.copy()
            K.Patch((0, 0, W, H), np.asarray(self.alt), zone(**{"blur": 5, **spec["use"]}), scale=1).on(base)
        self.base = base
        big = base.resize((W * 2, H * 2), Image.LANCZOS)
        self.src = big.filter(ImageFilter.UnsharpMask(2.2, 45, 2)) if max(c[2] for c in spec.get("cam") or [c for _, c in spec["path"]]) > 1.3 else big
        self.faces = [Face(i, self.pic, self.alt, base, f) for i, f in enumerate(spec.get("faces", []))]
        bones = {k: v for f in self.faces for k, v in f.bones.items()}
        self.own = spec.get("bones", {})
        bones.update({k: (zone(**{"ellipses": [z["head"]]} if "head" in z else {a: v for a, v in z.items() if a != "on"}), p) for k, (z, p, _) in self.own.items()})
        self.rig = K.Rig(**bones)
        self.wind = [(K.coarse(zone(**z)), a, lam, v) for z, a, lam, v in spec.get("wind", [])]
        self.mat, self.lay, self.hero = sloi.silhouette(ep / "frames", spec["pic"]), None, set()
        if self.mat is not None:                               # есть силуэт: герой и фон двигаются порознь
            self.lay = sloi.Layers(base, self.mat, [f.s["head"] for f in self.faces])
            self.mat = self.lay.mat
            for f, m in zip(self.faces, sloi.heads([f.s["head"] for f in self.faces], [f.s.get("grab", 1.0) for f in self.faces])):
                self.rig.b[f"head{f.i}"] = (m, f.s["neck"])
            self.hero = {k for k in self.rig.b if k not in self.own or (self.own[k][0].get("on") or ("geroy" if self.lay.share(self.rig.b[k][0]) > 0.35 else "fon")) == "geroy"}
            for k in self.hero & set(self.own):                # кости героя: твёрдые внутри; "head" — голова зверя или молчуна
                z, p, _ = self.own[k]
                self.rig.b[k] = (sloi.heads([z["head"]])[0] if "head" in z else sloi.hard(self.rig.b[k][0]), p)
            self.hero |= {i for i, q in enumerate(self.wind) if self.lay.share(q[0]) > 0.5}
        self.swaps = [(K.eyes(base, self.alt, **{"blur": 5, **{k: v for k, v in q["zone"].items()}}), q) for q in spec.get("swap", [])]
        d = spec.get("dust")
        self.dust = K.Specks(d[4], d[:4], "dust", seed=self.seed) if d else None
        if "init" in spec:
            spec["init"](self)

    def ev(self, n, i=0, d=0.0):
        return self.T.w(n, i, d) - self.f0 / FPS

    def cam(self, t):
        if "path" in self.s:                                 # [(секунда, (cx, cy, z))] — камера идёт по точкам
            pts = [(at(self) if callable(at) else at, (*c, 0.0)[:4]) for at, c in self.s["path"]]
            q = list(pts[0][1])
            for (a, p), (b, r) in zip(pts, pts[1:]):
                u = ramp(t, a, b)
                q = [x + (y - x) * u for x, y in zip(p, r)] if t >= a else q
            return K.Cam(*q)
        a, b = ((*c, 0.0)[:4] for c in (self.s["cam"][0], self.s["cam"][-1]))
        u = ramp(t, -0.7, self.sec + 0.7)
        q = [x + (y - x) * u for x, y in zip(a, b)]
        s = self.s.get("shake", 1.2)
        return K.Cam(q[0] + s * sway(t, self.seed + 5, 2.3), q[1] + s * sway(t, self.seed + 6, 1.9), q[2], q[3])

    def field(self, t, part=None):
        """Сдвиги в момент t: все, только героя (part=True) или только фона (False)."""
        mv = {k: v for f in self.faces for k, v in f.move(t, self).items()}
        mv.update({k: go(t, self) for k, (_, _, go) in self.own.items()})
        wind = [q for i, q in enumerate(self.wind) if part is None or (i in self.hero) == part]
        mv = {k: v for k, v in mv.items() if part is None or (k in self.hero) == part}

        def go(X, Y):
            dx, dy = self.rig.field(X, Y, **mv)
            if wind:
                gx, gy = np.clip(X / K.G, 0, K.GX.shape[1] - 1).round().astype(int), np.clip(Y / K.G, 0, K.GX.shape[0] - 1).round().astype(int)
                for m, a, lam, v in wind:
                    ph = X / lam + Y / (lam * 1.7)
                    dx += m[gy, gx] * a * (np.sin(ph - t * v) + 0.45 * np.sin(ph * 2.3 - t * v * 1.7 + 1))
                    dy += m[gy, gx] * a * 0.35 * np.sin(ph * 1.4 - t * v * 1.2)
            return dx, dy
        return go

    def frame(self, t):
        im = self.src.copy()

        def swap(over):
            for p, q in self.swaps:
                if bool(q.get("over")) == over:
                    at, back = (v(self) if callable(v) else v for v in (q["at"], q.get("back", 1e9)))
                    p.on(im, ramp(t, at, at + q.get("len", 0.10)) * (1 - ramp(t, back, back + q.get("len", 0.10))))
        swap(False)
        for f in self.faces:
            f.paint(im, t, self)
        swap(True)
        if "pre" in self.s:
            im = self.s["pre"](im, t, self) or im
        c = self.cam(t)
        f = self.lay.shoot(im, c, self.field(t, True), self.field(t, False)) if self.lay else np.asarray(K.shoot(im, c, self.field(t)), np.float32)
        for j, (x, y, rx, ry, k, *col) in enumerate(self.s.get("lamp", [])):
            gx, gy = c.to(x, y)
            f = K.warm(f, K.halo(float(gx), float(gy), rx * c.z, ry * c.z), k * (0.25 + 1.6 * (K.flicker(t, self.seed + j * 9) - 0.9)), *col)
        if "rays" in self.s:
            f = self.s["rays"][0].draw(f, t, self.s["rays"][1])
        if self.dust:
            f = self.dust.draw(f, t, self.s["dust"][5])
        if "post" in self.s:
            f = self.s["post"](f, t, c, self)
        return f


# ---------- подписи ----------
def fits(text, want, track=0):
    """Кегль не больше want, при котором строки влезают и по ширине, и в полосу подписей."""
    face = ImageFont.truetype(FONT, 200)
    rows = text.replace("*", "").split("\\N")
    return min(want, int((LOW - TOP - 4) / len(rows)), *(int((ROOM - 14 + track * (len(r) - 1)) / (face.getlength(r) / 200 / PER_EM)) for r in rows))


def shade(text, size, path, track=0):
    """Мягкая тень под подпись: на светлом буквы от неё читаются."""
    rows, px = text.replace("*", "").split("\\N"), size / PER_EM
    f, m = ImageFont.truetype(FONT, round(px)), Image.new("L", (W, 360), 0)
    for i, row in enumerate(rows):
        ImageDraw.Draw(m).text((MIDX, 180 + (i - (len(rows) - 1) / 2) * size + 0.363 * px), row, font=f, fill=255, anchor="ms", stroke_width=12)
    im = Image.new("RGBA", (W, 360), (20, 16, 18, 0))
    im.putalpha(m.filter(ImageFilter.GaussianBlur(15)).point(lambda v: round(min(v * 1.25, 255) * 0.62)))
    im.save(path)


def plate(text, path):
    """Плашка источника: «Хадистин мааниси» и откуда хадис."""
    rows = [("Хадистин мааниси", 36, (255, 222, 150, 255)), (text, 46, (255, 244, 226, 255))]
    fonts = [ImageFont.truetype(FONT, s) for _, s, _ in rows]
    cx, top = ZONE["source_center_x"], ZONE["source_top"]
    half = max(f.getlength(t) for f, (t, _, _) in zip(fonts, rows)) / 2 + 30
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).rounded_rectangle((round(cx - half), top, round(cx + half), top + 142), 28, fill=158)
    im = Image.new("RGBA", (W, H), (22, 20, 34, 0))
    im.putalpha(sh.filter(ImageFilter.GaussianBlur(1)))
    for f, (t, _, color), y in zip(fonts, rows, (top + 50, top + 111)):
        ImageDraw.Draw(im).text((cx, y), t, font=f, fill=color, anchor="ms")
    im.save(path)


def captions(T, film):
    """Подписи [(с, до, текст, кегль, разрядка)] — каждое слово речи ровно один раз."""
    rows = []
    for n, line in enumerate(T.lines, 1):
        last = n == len(T.lines)
        if n == 1 and film.TITLE:
            texts = [film.TITLE]
        elif n in film.CAPS:
            texts = film.CAPS[n]
        else:
            sys.exit(f"нет подписей к реплике {n}: {' '.join(line['words'])}")
        i = 0
        for k, text in enumerate(texts):
            words = [ch.norm(x) for x in re.sub(r"\*|\\N", " ", text.replace("*", "")).split() if ch.norm(x)]
            have = [ch.norm(x) for x in line["words"][i:i + len(words)]]
            if words != have:
                sys.exit(f"реплика {n}: подпись «{text}» не совпадает с речью {have}")
            track = 2 if n == 1 and film.TITLE else 0
            t0 = 0.0 if not rows else T.w(n, i, -0.05)
            rows.append([t0, None if k + 1 < len(texts) else (T.total if last else line["end"] + 0.22), text, fits(text, ZONE["title_size"] if track else BIG, track), track])
            i += len(words)
        if i != len(line["words"]):
            sys.exit(f"реплика {n}: подписи кончились раньше речи")
    for a, b in zip(rows, rows[1:]):
        a[1] = min(a[1] or 1e9, b[0])
    return rows


def ts(t):
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def ass(rows, path):
    size = min(BIG, *(r[3] for r in rows))
    head = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Sub,Inter ExtraBold,{size},&H00FFFFFF,&H00FFFFFF,&H00141210,&H96000000,0,0,0,0,100,100,0,0,1,6,2,8,60,60,{TOP},1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    body = ""
    for i, (a, b, text, s, track) in enumerate(rows):
        pop = "" if i == 0 else "{\\fad(40,0)\\fscx90\\fscy90\\t(0,90,\\fscx100\\fscy100)}"
        out, on = "", False
        for piece in text.split("*"):
            out += ("{\\c&H003BD9FF&}" if on else "{\\c&H00FFFFFF&}") + piece if piece else ""
            on = not on
        body += f"Dialogue: 0,{ts(a)},{ts(b)},Sub,,0,0,0,,{pop}{{\\fs{s}\\an5\\pos({MIDX},{MIDY})\\fsp-{track}}}{out}\n"
    path.write_text(head + body, encoding="utf-8")


# ---------- сборка ----------
def run(*cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        sys.exit("не вышло: " + " ".join(map(str, cmd))[:300] + "\n" + (r.stderr or r.stdout)[-1500:])
    return r


def render(a, film, T, shots):
    """Рисует сцены, у которых поменялись код, картинки или времена; каждая — отдельный процесс."""
    code = (Path(a.ep) / "film.py").read_text(encoding="utf-8")
    common = Path(__file__).read_text(encoding="utf-8") + (ROOT / "islam-ky/01-nan-sadaka/build/kit.py").read_text(encoding="utf-8") + (ROOT / "islam-ky/build/sloi.py").read_text(encoding="utf-8")
    jobs = []
    for i, (s, f0, f1) in enumerate(shots):
        near = [i - 1, i] if s.get("into") else [i]
        pics = [hashlib.sha1(K.file(Path(a.ep) / f"frames/{p}.png").read_bytes()).hexdigest() for j in near for p in (shots[j][0]["pic"], shots[j][0].get("alt")) if p]
        talk = {k: v[shots[near[0]][1]:f1].round(3).tolist() for k, v in T.mouth.items()}
        own = code if "# ОБЩЕЕ" in code else "".join(part for part in re.split(r"(?m)^(?=# сцена )", code) if any(part.startswith(f"# сцена {shots[j][0]['name']}\n") for j in near) or not part.startswith("# сцена "))
        key = hashlib.sha1(json.dumps([common, own, [shots[j][1:] for j in near], pics, talk]).encode()).hexdigest()
        mp4 = Path(a.out) / f"clips/{s['name']}.mp4"
        if not (mp4.exists() and mp4.with_suffix(".mark").exists() and mp4.with_suffix(".mark").read_text() == key):
            jobs.append((s["name"], mp4, key))

    def one(job):
        run(sys.executable, "-I", __file__, a.ep, a.voice, a.out, "--clip", job[0])
        job[1].with_suffix(".mark").write_text(job[2])
        print("  готова сцена", job[0], flush=True)
    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(one, jobs))


def final(a, film, T, shots):
    import sound
    out = Path(a.out)
    rows = captions(T, film)
    ass(rows, out / "subs.ass")
    lst, over = out / "clips/all.txt", []
    lst.write_text("".join(f"file '{out}/clips/{s['name']}.mp4'\n" for s, _, _ in shots), encoding="utf-8")
    for i, (t0, t1, text, size, track) in enumerate(rows):
        shade(text, size, out / f"clips/shade-{i:02d}.png", track)
        over.append((out / f"clips/shade-{i:02d}.png", t0, t1, 0.08, MIDY - 180))
    src = json.loads((Path(a.ep) / "script.json").read_text(encoding="utf-8"))["source_line"]
    for i, (n, w, m, text) in enumerate(film.PLATE):
        plate(text or src, out / f"clips/plate-{i}.png")
        over.append((out / f"clips/plate-{i}.png", T.w(n, w), T.w(m, "end", 0.3), 0.3, 0))
    wav = sound.mix(T, film, {s["name"]: (f0 / FPS, f1 / FPS) for s, f0, f1 in shots}, out)
    cmd, fc, last = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst], "", "0:v"
    for j, (p, t0, t1, fade, y) in enumerate(over, 1):
        cmd += ["-loop", "1", "-framerate", FPS, "-t", f"{t1 - t0:.3f}", "-i", p]
        fin = "" if t0 == 0 else f"fade=t=in:st=0:d={fade}:alpha=1,"
        fc += f"[{j}:v]format=rgba,{fin}fade=t=out:st={t1 - t0 - fade:.3f}:d={fade}:alpha=1,setpts=PTS+{t0:.3f}/TB[o{j}];[{last}][o{j}]overlay=0:{y}:eof_action=pass[v{j}];"
        last = f"v{j}"
    fc += f"[{last}]ass='{out}/subs.ass'[v]"
    mp4 = out / f"{T.id}.mp4"
    run(*cmd, "-i", wav, "-filter_complex", fc, "-map", "[v]", "-map", f"{len(over) + 1}:a", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", FPS, "-frames:v", T.n,
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", mp4)
    return mp4, rows


def check(mp4, T, rows, shots, out):
    """Размер, длина, чёрные кадры, громкость и лист кадров."""
    p = json.loads(run("ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries", "stream=width,height,r_frame_rate,nb_read_packets", "-of", "json", mp4).stdout)["streams"][0]
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(mp4), "-vf", "blackdetect=d=0.04:pix_th=0.06", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    tail = err.rsplit("Summary:", 1)[1]
    print(f"{T.id}: {p['width']}×{p['height']}, {p['nb_read_packets']} кадров из {T.n}, {T.total:.1f} с · чёрные кадры: {'ЕСТЬ' if 'black_start' in err else 'нет'} · {tail.split('I:')[1].split('LUFS')[0].strip()} LUFS, пик {tail.split('Peak:')[1].split('dBFS')[0].strip()}")
    pick = sorted({min(f0 + round((f1 - f0) * q), T.n - 1) for _, f0, f1 in shots for q in (0.06, 0.5, 0.94)})
    sel = "+".join(f"eq(n\\,{n})" for n in pick)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(mp4), "-vf", f"select='{sel}',scale=300:534", "-vsync", "0", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    tiles = np.frombuffer(raw, np.uint8).reshape(-1, 534, 300, 3)
    sheet = Image.new("RGB", (6 * 304, -(-len(tiles) // 6) * 538))
    for i, t in enumerate(tiles):
        sheet.paste(Image.fromarray(t), (i % 6 * 304, i // 6 * 538))
    sheet.save(out / "sheet.jpg", quality=88)


def stretch(T, shots, ep, only):
    """Где картинку героя тянет: по каждой сцене — наибольшее растяжение лица, волос и остального героя, место и секунда."""
    for s, p, q in shots:
        if only and s["name"] not in only.split(","):
            continue
        sc = Shot(T, s, p, q, ep)
        if not sc.lay:
            print(f"{s['name']:9s} нет силуэта")
            continue
        top = np.max([sloi.strain(sc.field(t, True), sc.mat) for t in np.arange(0, sc.sec, 1 / 8)], axis=0)
        near = [np.hypot((K.GX - f.s["head"][0]) / f.s["head"][2], (K.GY - f.s["head"][1]) / f.s["head"][3]) for f in sc.faces]
        face = np.min(near, axis=0) < 0.9 if near else np.zeros_like(top, bool)
        hair = (np.min(near, axis=0) < 1.3) & ~face & (K.GY < min(f.s["head"][1] + 0.4 * f.s["head"][3] for f in sc.faces)) if near else face
        row = [f"{s['name']:9s} фон: {','.join(k for k in sc.own if k not in sc.hero) or '—':24s}"]
        for name, m in (("лицо", face), ("волосы", hair), ("тело", ~face & ~hair)):
            v = top * m
            j, i = np.unravel_index(v.argmax(), v.shape)
            row.append(f"{name} {100 * v[j, i]:4.1f}% ({K.GX[j, i]:.0f},{K.GY[j, i]:.0f}){' !' if v[j, i] > (0.02 if name != 'тело' else 0.16) else '  '}")
        print("  ".join(row), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ep"), ap.add_argument("voice"), ap.add_argument("out")
    ap.add_argument("--at"), ap.add_argument("--clip"), ap.add_argument("--only"), ap.add_argument("--times", action="store_true"), ap.add_argument("--stretch", action="store_true")
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args()
    ep, out = Path(a.ep).resolve(), Path(a.out).resolve()
    a.ep, a.out = str(ep), str(out)
    (out / "clips").mkdir(parents=True, exist_ok=True)
    film = module(ep / "film.py", "episode_film")
    T = Times(ep, a.voice, getattr(film, "TAIL", 0.0))
    if a.times:
        for n, r in enumerate(T.lines, 1):
            print(n, r["who"], " ".join(f"{w}@{t:.2f}" for w, t in zip(r["words"], r["at"])), f"| {r['end']:.2f}")
        return
    f = [0 if s["at"] == 0 else round(T.w(*s["at"]) * FPS) for s in film.SHOTS] + [T.n]
    shots = [(s, p, q) for s, p, q in zip(film.SHOTS, f, f[1:])]
    for s, p, q in shots:
        if q - p < 10:
            sys.exit(f"сцена {s['name']}: всего {q - p} кадров")
    if a.stretch:
        return stretch(T, shots, ep, a.only)
    made = {}

    def frame(i, k):
        """Кадр k сцены i вместе с мягким входом из предыдущей."""
        sc = made.get(i) or made.setdefault(i, Shot(T, *shots[i], ep))
        y, d = sc.frame(k / FPS), shots[i][0].get("into", 0)
        if k < d:
            old = made.get(i - 1) or made.setdefault(i - 1, Shot(T, *shots[i - 1], ep))
            q = (k + 1) / (d + 1)
            q = q * q * (3 - 2 * q)
            y = np.asarray(old.frame(old.sec + k / FPS), np.float32) * (1 - q) + y * q
        return u8(y)
    index = {s["name"]: i for i, (s, _, _) in enumerate(shots)}
    if a.at:
        (out / "look").mkdir(exist_ok=True)
        for part in a.at.split(";"):
            name, at = part.split(":")
            for t in at.split(","):
                Image.fromarray(frame(index[name], min(round(float(t) * FPS), shots[index[name]][2] - shots[index[name]][1] - 1))).save(out / f"look/{name}-{t}.png")
        return
    if a.clip:
        i = index[a.clip]
        core.write_clip(out / f"clips/{a.clip}.mp4", (frame(i, k) for k in range(shots[i][2] - shots[i][1])), crf=12, preset="veryfast")
        return
    if a.only:
        shots = [x for x in shots if x[0]["name"] in a.only.split(",")]
        render(a, film, T, shots)
        return
    render(a, film, T, shots)
    mp4, rows = final(a, film, T, shots)
    for s, p, q in shots:
        print(f"  {s['name']:9s} {p / FPS:5.2f}–{q / FPS:5.2f}")
    check(mp4, T, rows, shots, out)


if __name__ == "__main__":
    main()
