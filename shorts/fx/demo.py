#!/usr/bin/env python3
"""Показ библиотеки приёмов: каждый приём — коротким клипом на готовых картинках выпусков, плюс обзорный лист.

    python3 -I shorts/fx/demo.py <папка>            # клипы 540×960 (≈ 30 с) и <папка>/sheet.jpg
    python3 -I shorts/fx/demo.py <папка> full       # то же в полном размере 1080×1920 (в 3–4 раза дольше)
    python3 -I shorts/fx/demo.py <папка> snow clock # только названные приёмы (лист — из них же)

Пишет <папка>/NN-имя.mp4, <папка>/sheet.jpg (по три кадра на приём: начало, середина, конец) и звуки в <папка>/sounds/.
Папку бери вне репозитория: демо в проект не кладётся. Картинки берутся из shorts/*/frames/ как есть, ничего не меняется.
Там, где приёму нужна вторая картинка (рентген, пролёт, параллакс), взята ближайшая подходящая из выпусков — это показ
механики, а не готовые сцены.
"""
import math
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True                                        # не оставлять __pycache__ в репозитории
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))          # папка shorts/ — при запуске с -I её нет в путях

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from fx import core, diagram, freeze, hud, keyframes, light, loop, parallax, particles, reveal, sound, split, zoom  # noqa: E402

SHORTS = Path(__file__).resolve().parents[1]


def orbit_card():
    """Маленькая схема для показа карточки: Земля, её тень и пунктир орбиты на тёмной плашке (по мотивам 01-orbit)."""
    lay = Image.fromarray(diagram.panel(740, 480), "RGBA")
    d = ImageDraw.Draw(lay)
    ex, ey, r, orb = 424, 240, 104, 158
    d.rectangle((ex, ey - r, 730, ey + r), fill=(2, 4, 14, 150))                      # тень Земли уходит вправо
    for a in range(0, 360, 10):
        d.arc((ex - orb, ey - orb, ex + orb, ey + orb), a, a + 6, fill=(225, 234, 255, 200), width=4)
    d.ellipse((ex - r, ey - r, ex + r, ey + r), fill=(46, 138, 232, 255), outline=(190, 225, 255, 220), width=3)
    d.pieslice((ex - r, ey - r, ex + r, ey + r), -90, 90, fill=(12, 20, 50, 255))      # ночная сторона
    for dy in (-70, 0, 70):                                                            # лучи Солнца слева
        d.line((40, ey + dy, 170, ey + dy), fill=(255, 217, 59, 235), width=7)
        d.polygon([(196, ey + dy), (166, ey + dy - 15), (166, ey + dy + 15)], fill=(255, 217, 59, 235))
    return np.array(lay), [(60 + ex + orb * math.cos(math.radians(a)), 1050 + ey - orb * math.sin(math.radians(a))) for a in range(150, 511, 6)]


def demos(size):
    """Список показов: (имя, подпись для листа, функция → поток кадров)."""
    def pic(path):
        return core.load(SHORTS / path, size)

    def camera():
        return core.camera(pic("06-nose/frames/01-hook.png"), 44, [(0, 540, 960, 1.0), (6, 540, 960, 1.0), (40, 566, 850, 1.9)])

    def snow():
        img = pic("06-nose/frames/06-joke.png")                       # фигуры «где снега нет» — из build/snow.py выпуска
        mask = core.soft_mask(img, ellipses=[(556, 624, 275, 326)], inside=False, polys=[
            [(335, 826), (184, 1152), (130, 1536), (216, 1920), (907, 1920), (1004, 1459), (907, 998), (778, 826)],
            [(0, 1152), (216, 1018), (497, 1056), (508, 1459), (259, 1594), (0, 1574)]])
        return particles.snow(img, 44, mask=mask, seed=23)

    def steam():
        return particles.steam(pic("06-nose/frames/05-window.png"), 44, origin=(468, 1042), direction=-6, spread=18, speed=1.6, size=0.9)

    def rain():
        return particles.drops(pic("03-grapes/frames/03-clock.png"), 36, count=220)

    def dust():
        return particles.dust(pic("01-orbit/frames/02-dark.png"), 44, count=110, size=1.4, area=(380, 420, 1080, 1500))

    def sparks():
        return particles.sparks(pic("03-grapes/frames/03-clock.png"), 36, origin=(540, 300), count=80, at=4, life=(0.6, 1.3))

    def split_demo():
        return split.split_screen(pic("02-reindeer/frames/01-eye-summer.png"), pic("02-reindeer/frames/02-eye-winter.png"), 36,
                                  pos=[(0, 1100), (4, 1100), (16, 571, "out")])

    def xray_window():
        return reveal.xray_window(pic("02-reindeer/frames/01-eye-summer.png"), pic("02-reindeer/frames/02-eye-winter.png"), 44,
                                  center=[(0, (380, 1080)), (8, (380, 1080)), (40, (640, 930))], radius=[(0, 0), (9, 250, "overshoot")])

    def xray_band():
        return reveal.xray_wipe(pic("01-orbit/frames/01-wake.png"), pic("01-orbit/frames/02-dark.png"), 44, band=300, tilt=12)

    def xray_cut():
        return reveal.xray_wipe(pic("06-nose/frames/02-inhale.png"), pic("06-nose/frames/04-exhale.png"), 40)

    def dive():
        return zoom.zoom_through(pic("06-nose/frames/02-inhale.png"), pic("06-nose/frames/03-macro.png"), 44, (760, 1010))

    def pull_out():
        return zoom.zoom_through(pic("06-nose/frames/02-inhale.png"), pic("06-nose/frames/03-macro.png"), 44, (760, 1010), out=True)

    def freeze_demo():
        img = pic("06-nose/frames/01-hook.png")
        frames = freeze.dim(img, 44, spots=[(566, 880, 120, 115)], at=3, gray=0.4)
        frames = freeze.rings(frames, spots=[(566, 880, 84, 76)], at=8, pulse=1.0)
        return freeze.callout(frames, anchor=(632, 928), text="НОС", text_at=(800, 1090), at=13, size=64)

    def stamps():
        return freeze.rings(pic("05-santa-code/frames/02-envelope.png"), 36, spots=[(420, 960, 46, 60), (545, 960, 46, 60), (670, 960, 46, 60)],
                            at=[6, 12, 18], color=freeze.STAMP_RED, width=9, ink=True)

    def card():
        layer, orbit = orbit_card()
        frames = diagram.card(pic("01-orbit/frames/01-wake.png"), 48, layer, center=(430, 1290), at=3)
        return diagram.flow(frames, path=orbit, kind="comet", color=(255, 228, 120), width=9, speed=420, at=8, draw=6)

    def air():
        path = diagram.bezier([(1075, 1345), (905, 1090), (700, 850), (340, 985)])
        frames = diagram.flow(pic("06-nose/frames/02-inhale.png"), 44, path, kind="dashes", color=diagram.AIR, speed=420, at=2, draw=12)
        return hud.gauge(frames, box=(70, 300, 130, 700), level=[(8, 0.08), (40, 0.92)], ticks=4, at=2)

    def rays():
        img = pic("02-reindeer/frames/02-eye-winter.png")
        frames = diagram.flow(img, 44, [(90, 700), (560, 965)], kind="arrow", color=diagram.LIGHT, width=10, at=3, draw=10)
        frames = diagram.flow(frames, path=[(560, 985), (90, 1250)], kind="arrow", color=diagram.AIR, width=10, at=16, draw=10)
        return diagram.flow(frames, path=diagram.bezier([(1000, 500), (900, 800), (700, 950)]), kind="dots", color=(255, 255, 255), width=7, speed=200, at=3)

    def game():
        frames = hud.counter(pic("01-orbit/frames/01-wake.png"), 48, hud.count_up(1, 16, 4, 40, "{}"), center=(440, 1285), size=200, prefix="×")
        frames = hud.timer_ring(frames, 48, center=(170, 560), radius=76, start=2, end=44, seconds=9)
        return hud.gauge(frames, box=(120, 1560, 700, 1620), level=[(2, 0.0), (44, 1.0, "linear")], colors=((255, 217, 59), (255, 150, 40)), at=2)

    def daynight():
        return light.relight(pic("01-orbit/frames/02-dark.png"), pic("01-orbit/frames/01-wake.png"), 48,
                             level=[(0, 1), (3, 1), (11, 0), (16, 0), (24, 1), (29, 1), (37, 0)])

    def torch():
        eye = (571, 972)
        frames = light.spotlight(pic("02-reindeer/frames/01-eye-summer.png"), 44, at=[(0, (-200, 1350)), (20, eye, "out")],
                                 power=[(0, 0.0), (4, 0.42), (20, 0.42), (36, 0.12)])
        return light.shine(frames, center=eye, level=[(12, 0.0), (23, 1.0)])

    def clock():
        return light.clock(pic("03-grapes/frames/03-clock.png"), 48, center=(539.5, 1133), radius=(116, 103.5), tilt=2.0, hours=(21.0, 24.0))

    def parallax_demo():
        img = pic("06-nose/frames/01-hook.png")
        hero = core.soft_mask(img, ellipses=[(540, 690, 350, 400)], blur=10, polys=[
            [(216, 960), (22, 1459), (0, 1920), (1080, 1920), (1058, 1459), (886, 960)]])
        return parallax.parallax(img, 44, parallax.cutout(img, hero), start=(540, 960, 1.0), end=(540, 900, 1.12), depth=1.9, anchor=(540, 900))

    def blink():
        a, b = pic("02-reindeer/frames/03-meet.png"), pic("02-reindeer/frames/04-night-mode.png")
        face = keyframes.diff_mask(a, b)
        return core.camera(keyframes.blink(a, b, 44, at=(3, 19), hold=4, mask=face), keys=[(0, 400, 800, 2.2)])

    def loop_demo():
        return loop.crossfade(particles.snow(pic("06-nose/frames/01-hook.png"), 60, count=420, seed=11), blend=12)

    return [
        ("camera", "Камера: наезд в точку · core.camera", camera),
        ("snow", "Снег за героем · particles.snow", snow),
        ("steam", "Пар / дыхание · particles.steam", steam),
        ("rain", "Капли дождя · particles.drops", rain),
        ("dust", "Пыль в луче · particles.dust", dust),
        ("sparks", "Искры, «хлоп» · particles.sparks", sparks),
        ("split", "Разделённый экран · split.split_screen", split_demo),
        ("xray-window", "Рентген-окно · reveal.xray_window", xray_window),
        ("xray-band", "Полоса-сканер · reveal.xray_wipe(band)", xray_band),
        ("xray-cut", "Разрез · reveal.xray_wipe", xray_cut),
        ("dive", "Микромир: пролёт · zoom.zoom_through", dive),
        ("pull-out", "Макромир: отъезд · zoom_through(out)", pull_out),
        ("freeze", "Заморозка · freeze.dim + rings + callout", freeze_demo),
        ("stamps", "Штемпели краской · freeze.rings(ink)", stamps),
        ("card", "Схема: карточка + комета · diagram.card, flow", card),
        ("air", "Поток воздуха + шкала · diagram.flow, hud.gauge", air),
        ("rays", "Лучи и точки · diagram.flow(arrow, dots)", rays),
        ("game", "Счётчик, таймер, шкала · hud", game),
        ("daynight", "День ↔ ночь · light.relight", daynight),
        ("torch", "Фонарик и отсвет · light.spotlight, shine", torch),
        ("clock", "Ход часов · light.clock", clock),
        ("parallax", "Параллакс · parallax.parallax", parallax_demo),
        ("blink", "Моргание · keyframes.blink", blink),
        ("loop", "Петля наплывом · loop.crossfade", loop_demo),
    ]


def sheet(rows, path, thumb=(240, 426)):
    """Обзорный лист: на каждый приём три кадра и подпись."""
    cols, gap, cap, pad = 3, 6, 50, 22
    cell_w = thumb[0] * 3 + gap * 2
    lines = math.ceil(len(rows) / cols)
    out = Image.new("RGB", (pad + cols * (cell_w + pad), pad + lines * (thumb[1] + cap + pad)), (18, 20, 26))
    d = ImageDraw.Draw(out)
    f = core.font(25)
    for j, (title, shots) in enumerate(rows):
        x, y = pad + (j % cols) * (cell_w + pad), pad + (j // cols) * (thumb[1] + cap + pad)
        d.text((x, y + 8), title, font=f, fill=(255, 217, 59))
        for i, frame in enumerate(shots):
            out.paste(Image.fromarray(frame).resize(thumb, Image.LANCZOS), (x + i * (thumb[0] + gap), y + cap))
    out.save(path, quality=88)


def keep(frames, kept, half=False):
    """Пропускает кадры дальше и складывает их в список kept — для обзорного листа (half — в половинном размере)."""
    for frame in frames:
        kept.append(np.ascontiguousarray(frame[::2, ::2]) if half else frame)
        yield frame


def main(argv):
    if not argv:
        sys.exit(__doc__)
    out = Path(argv[0]).resolve()
    want = argv[1:]
    size = (1080, 1920) if "full" in want else (540, 960)
    want = [w for w in want if w != "full"]
    todo = demos(size)
    unknown = set(want) - {name for name, _, _ in todo}
    if unknown:
        sys.exit(f"не знаю приём: {' '.join(sorted(unknown))}; есть: {' '.join(name for name, _, _ in todo)}")
    out.mkdir(parents=True, exist_ok=True)
    rows, t_all = [], time.time()
    for j, (name, title, make) in enumerate(todo, 1):
        if want and name not in want:
            continue
        t0, kept = time.time(), []
        n = core.write_clip(out / f"{j:02d}-{name}.mp4", keep(make(), kept, half=size[0] > 540))
        rows.append((title, [kept[round((n - 1) * q)] for q in (0.12, 0.5, 0.94)]))
        extra = ""
        if name == "loop":
            jump, step = loop.seam(kept)
            extra = f"  шов {jump:.2f} при обычном шаге {step:.2f}"
        print(f"{j:02d}-{name}.mp4: {n} кадров ({n / core.FPS:.1f} с), {size[0]}×{size[1]}, {time.time() - t0:.1f} с{extra}", flush=True)
    sheet(rows, out / "sheet.jpg")
    for name, make in sound.SOUNDS.items():
        sound.save_wav(out / "sounds" / f"{name}.wav", make())
    print(f"лист: {out / 'sheet.jpg'} · звуки: {out / 'sounds'} · всего {time.time() - t_all:.0f} с")


if __name__ == "__main__":
    main(sys.argv[1:])
