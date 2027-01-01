#!/usr/bin/env python3
"""Самопроверка библиотеки приёмов. Рисует всё на двух придуманных картинках — выпуски и сеть не нужны.

    python3 -I shorts/fx/selftest.py                # ≈ 10 с
    python3 -I shorts/fx/selftest.py <папка>        # куда писать пробные файлы (иначе временная папка, потом удаляется)
    python3 -I shorts/fx/selftest.py <папка> quick  # без прогона в полном размере 1080×1920

По каждому приёму проверяется: число кадров; размер и тип кадра; кадры не чёрные; в клипе что-то меняется; повторный
запуск с теми же параметрами (и тем же seed) даёт в точности те же кадры; исходные картинки не испорчены. Где есть точное
обещание — оно тоже проверяется (пролёт кончается ровно второй картинкой, петля замыкается без скачка и т. п.).
Звуки: длина, что не тишина, повторяемость, запись WAV; четыре звука из выпусков сверяются с файлами выпусков.
Печатает строку на приём и итог. Код выхода 1, если что-то провалилось.

Чего проверка НЕ видит: красиво ли это. Она ловит поломки; смотреть глазами — shorts/fx/demo.py.
"""
import shutil
import sys
import tempfile
import time
import wave
from pathlib import Path

sys.dont_write_bytecode = True                                        # не оставлять __pycache__ в репозитории
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))          # папка shorts/ — при запуске с -I её нет в путях

import numpy as np  # noqa: E402

from fx import core, diagram, freeze, hud, keyframes, light, loop, parallax, particles, reveal, sound, split, zoom  # noqa: E402

SHORTS = Path(__file__).resolve().parents[1]
SMALL = (270, 480)                                                    # четверть кадра: быстро, а масштаб координат проверяется
N = 14


def picture(size, kind):
    """Пробная картинка: плавный цветной фон, круги и полосы — есть и светлое, и тёмное, и мелкие детали."""
    w, h = size
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = x / w, y / h
    if kind == 0:
        rgb = [70 + 150 * u, 60 + 120 * v, 190 - 110 * u * v]
        spots = [(0.3, 0.35, 0.16, (250, 230, 120)), (0.7, 0.6, 0.2, (40, 60, 120))]
    else:
        rgb = [200 - 130 * v, 90 + 100 * u, 70 + 120 * (1 - u)]
        spots = [(0.6, 0.3, 0.18, (30, 40, 60)), (0.35, 0.7, 0.15, (240, 240, 250))]
    img = np.stack(rgb, axis=-1)
    img += 18 * np.sin(x * 40 / w + kind)[..., None] * np.sin(y * 64 / h)[..., None]
    for cx, cy, r, color in spots:
        inside = np.clip((r * w - np.hypot(x - cx * w, y - cy * h)) / 2 + 0.5, 0, 1)[..., None]
        img = img * (1 - inside) + np.array(color, dtype=np.float32) * inside
    return np.clip(img, 0, 255).astype(np.uint8)


def same(a, b):
    return a.shape == b.shape and np.array_equal(a, b)


def far(a, b):
    """Средняя разница двух кадров в уровнях яркости (0…255)."""
    return float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean())


def cases(size, n):
    """Список проверок: (имя, сколько кадров должно выйти, функция → поток кадров, доп. проверка или None).

    Доп. проверка получает список кадров и возвращает текст ошибки или None. Координаты везде — как для кадра 1080×1920.
    """
    a, b = picture(size, 0), picture(size, 1)
    dark = (a * 0.3).astype(np.uint8)
    m = n - 1
    hero = core.soft_mask(a, ellipses=[(540, 900, 300, 420)], blur=10)
    fg = parallax.cutout(a, hero)
    behind = core.soft_mask(a, ellipses=[(540, 900, 300, 420)], inside=False)
    plate = diagram.panel(600, 380)
    curve = diagram.bezier([(1000, 1500), (800, 1000), (500, 800), (200, 1000)])
    changed = keyframes.diff_mask(a, b)
    blend = min(10, max(n // 2, 1))                           # наплыв петли; клип для неё длиннее на blend кадров

    def ends(first=None, last=None, slack=0.0):
        """Первый и последний кадр должны совпасть с картинкой: точно или (slack) с точностью до округления."""
        def check(frames):
            for frame, want, which in ((frames[0], first, "первый"), (frames[-1], last, "последний")):
                if want is None or same(frame, want) or (slack and far(frame, want) <= slack and int(np.abs(frame.astype(int) - want).max()) <= 2):
                    continue
                return f"{which} кадр не равен ожидаемой картинке (разница {far(frame, want):.2f})"
        return check

    def seamless(frames):
        jump, step = loop.seam(frames)
        if jump > 2.0 * step + 0.3:
            return f"шов петли заметен: скачок {jump:.2f} при обычном шаге {step:.2f}"

    def freeze_all():
        frames = freeze.dim(a, n, spots=[(540, 900, 160, 160)], at=1, fade=4, gray=0.3)
        frames = freeze.rings(frames, spots=[(540, 900, 120, 110)], at=3, pulse=1.0)
        return freeze.callout(frames, anchor=(640, 960), text="ТЕСТ", text_at=(800, 1200), at=5, draw=4)

    def hud_all():
        frames = hud.counter(a, n, hud.count_up(1, 6, 1, m, "{}"), center=(540, 1300), size=200, prefix="×")
        frames = hud.timer_ring(frames, center=(200, 500), radius=80, start=0, end=m, seconds=5)
        return hud.gauge(frames, box=(120, 1560, 700, 1620), level=[(0, 0.0), (m, 1.0, "linear")])

    def flows():
        frames = diagram.card(a, n, plate, center=(430, 1290), at=1, rise=4)
        frames = diagram.flow(frames, path=curve, kind="dashes", at=1, draw=5)
        frames = diagram.flow(frames, path=[(100, 300), (900, 500)], kind="arrow", at=2, draw=5)
        frames = diagram.flow(frames, path=[(100, 500), (900, 700)], kind="dots", at=1)
        return diagram.flow(frames, path=curve, kind="comet", color=diagram.HEAT, speed=600, at=1)

    return [
        ("core.camera", n, lambda: core.camera(a, n, [(0, 540, 960, 1.0), (m, 600, 800, 1.8)]), ends(first=a)),
        ("core.camera_move", n, lambda: core.camera_move(a, n, (540, 960, 1.6), (420, 1100, 1.0)), ends(last=a)),
        ("particles.snow", n, lambda: particles.snow(a, n, mask=behind, seed=23), None),
        ("particles.drops", n, lambda: particles.drops(a, n, count=200), None),
        ("particles.steam", n, lambda: particles.steam(dark, n, origin=(400, 1000), direction=-10, speed=1.5), None),
        ("particles.steam(loop)", n, lambda: particles.steam(dark, n, origin=(400, 1000), loop=True), seamless),
        ("particles.dust", n, lambda: particles.dust(dark, n, count=120, size=1.5), None),
        ("particles.dust(loop)", n, lambda: particles.dust(dark, n, count=120, size=1.5, loop=True), seamless),
        ("particles.sparks", n, lambda: particles.sparks(dark, n, origin=(540, 700), count=60, at=1, life=(0.5, 1.0)), ends(first=dark)),
        ("split.split_screen", n, lambda: split.split_screen(a, b, n, pos=[(0, 1100), (m, 540, "out")]), ends(first=a)),
        ("reveal.xray_window", n, lambda: reveal.xray_window(a, b, n, center=[(0, (400, 1000)), (m, (640, 900))],
                                                             radius=[(0, 0), (m // 2, 250, "overshoot")]), ends(first=a)),
        ("reveal.xray_wipe", n, lambda: reveal.xray_wipe(a, b, n), ends(first=a, last=b)),
        ("reveal.xray_wipe(band)", n, lambda: reveal.xray_wipe(a, b, n, band=260, tilt=12), ends(first=a, last=a)),
        ("zoom.zoom_through", n, lambda: zoom.zoom_through(a, b, n, (760, 1010)), ends(first=a, last=b)),
        ("zoom.zoom_through(out)", n, lambda: zoom.zoom_through(a, b, n, (760, 1010), out=True, round_window=False), ends(first=b, last=a)),
        ("freeze.dim+rings+callout", n, freeze_all, ends(first=a)),
        ("freeze.rings(ink)", n, lambda: freeze.rings(a, n, spots=[(420, 960, 46, 60), (660, 960, 46, 60)], at=[1, 4],
                                                      color=freeze.STAMP_RED, width=9, ink=True), ends(first=a)),
        ("diagram.card+flow", n, flows, ends(first=a)),
        ("hud.counter+timer+gauge", n, hud_all, None),
        ("light.relight", n, lambda: light.relight(dark, a, n, level=[(0, 1), (m // 2, 0), (m, 1)]), ends(first=a, last=a)),
        ("light.spotlight+shine", n, lambda: light.shine(light.spotlight(a, n, at=[(0, (-200, 1350)), (m, (540, 960), "out")], power=0.4),
                                                         center=(540, 960), level=[(0, 0.0), (m, 1.0)]), None),
        ("light.clock", n, lambda: light.clock(a, n, center=(324, 672), radius=(150, 150), hours=(9.0, 12.0)), None),
        ("parallax.parallax", n, lambda: parallax.parallax(a, n, fg, end=(540, 900, 1.12), depth=1.9, anchor=(540, 900)), ends(first=a, slack=0.3)),
        ("parallax (без слоя)", n, lambda: parallax.parallax(a, n, end=(600, 900, 1.3)), ends(first=a)),
        ("keyframes.swap", n, lambda: keyframes.swap([a, b], n, [(0, 0), (m // 2, 1)], fade=4), ends(first=a, last=b)),
        ("keyframes.blink", n, lambda: keyframes.blink(a, b, n, at=(2,), hold=3, mask=changed), ends(first=a, last=a)),
        ("loop.crossfade", n, lambda: loop.crossfade(particles.snow(a, n + blend, seed=5), blend=blend), seamless),
        ("loop.pingpong", 2 * n - 2, lambda: loop.pingpong(core.camera_move(a, n, (540, 960, 1.0), (540, 800, 1.5))), seamless),
        ("loop.to_start", n, lambda: loop.to_start(core.camera_move(a, n, (540, 960, 1.0), (540, 800, 1.5)), a, blend=6), ends(last=a)),
    ], (a, b, dark)


class Report:
    def __init__(self):
        self.failed = []
        self.count = 0

    def line(self, name, problems, note=""):
        self.count += 1
        if problems:
            self.failed.append(name)
            print(f"ПРОВАЛ  {name}: " + "; ".join(problems), flush=True)
        else:
            print(f"ок      {name}" + (f" — {note}" if note else ""), flush=True)


def check_frames(report, size, n, full=False):
    """Все приёмы в размере size. full — короткий прогон: только то, что кадры выходят нужного размера и не чёрные."""
    todo, sources = cases(size, n)
    before = [s.copy() for s in sources]
    for name, want, make, extra in todo:
        problems, t0 = [], time.time()
        try:
            frames = list(make())
            if len(frames) != want:
                problems.append(f"кадров {len(frames)}, а должно быть {want}")
            bad = [f for f in frames if f.shape != (size[1], size[0], 3) or f.dtype != np.uint8]
            if bad:
                problems.append(f"кадр не {size[0]}×{size[1]} uint8 RGB: {bad[0].shape} {bad[0].dtype}")
            elif frames:
                if min(float(f.mean()) for f in frames) < 4:
                    problems.append("есть чёрный кадр")
                move = max(far(f, frames[0]) for f in frames)
                if not full:
                    if move < 0.02:
                        problems.append("все кадры одинаковые")
                    again = list(make())
                    if len(again) != len(frames) or not all(same(x, y) for x, y in zip(frames, again)):
                        problems.append("повторный запуск дал другие кадры")
                    if extra:
                        said = extra(frames)
                        if said:
                            problems.append(said)
        except Exception as e:                                # noqa: BLE001 — проверка должна дойти до конца и назвать все провалы
            problems.append(f"{type(e).__name__}: {e}")
        if any(not same(s, was) for s, was in zip(sources, before)):
            problems.append("исходная картинка испорчена")
            for s, was in zip(sources, before):               # вернуть как было — следующие проверки идут на тех же картинках
                s[...] = was
        label = f"{name} @ {size[0]}×{size[1]}" if full else name
        note = "" if problems else (f"{len(frames)} кадр., {time.time() - t0:.1f} с" if full else
                                    f"{len(frames)} кадр. {size[0]}×{size[1]}, меняется на {move:.1f}, повтор совпал, {time.time() - t0:.1f} с")
        report.line(label, problems, note)


def check_clip(report, folder):
    """Запись и чтение mp4."""
    a = picture(SMALL, 0)
    problems = []
    try:
        path = folder / "selftest-clip.mp4"
        frames = list(core.camera_move(a, 12, (540, 960, 1.0), (600, 900, 1.4)))
        wrote = core.write_clip(path, iter(frames))
        info = core.clip_info(path)
        if wrote != 12 or info != (SMALL[0], SMALL[1], 12):
            problems.append(f"записано {wrote}, в файле {info}, а должно быть {(SMALL[0], SMALL[1], 12)}")
        back = list(core.read_clip(path))
        if len(back) != 12:
            problems.append(f"прочитано {len(back)} кадров из 12")
        elif max(far(x, y) for x, y in zip(frames, back)) > 6:
            problems.append("кадры после записи сильно отличаются от исходных")
        try:
            core.write_clip(folder / "selftest-odd.mp4", [np.zeros((11, 10, 3), dtype=np.uint8)])
            problems.append("нечётный размер кадра не отвергнут")
        except ValueError:
            pass
        layer = core.text([("Проверка ", core.WHITE), ("текста", core.YELLOW)], 40)
        if layer.ndim != 3 or layer.shape[2] != 4 or layer[..., 3].max() < 200:
            problems.append("core.text не дал слой RGBA с буквами")
        halo = core.glow(layer, 6)
        if halo.shape != layer.shape or int(halo[..., 3].astype(int).sum()) <= int(layer[..., 3].astype(int).sum()):
            problems.append("core.glow не добавил свечения")
        png = folder / "selftest-overlay.png"
        core.overlay_png(png, layer, (SMALL[0] / 2, SMALL[1] / 2), SMALL)
        if core.load_rgba(png).shape != (SMALL[1], SMALL[0], 4):
            problems.append("core.overlay_png записал слой не в размер кадра")
    except Exception as e:                                    # noqa: BLE001
        problems.append(f"{type(e).__name__}: {e}")
    report.line("core.write_clip / clip_info / read_clip / text / glow / overlay_png", problems, "mp4 12 кадр. записан и прочитан, подпись и PNG-слой на месте")


# звуки, которые раньше синтезировали скрипты выпусков: новый код обязан давать ровно те же отсчёты
EPISODE_SOUNDS = {"pop": "03-grapes/audio/sfx/pop.wav", "bell": "03-grapes/audio/sfx/bell.wav",
                  "thud": "05-santa-code/audio/sfx/stamp-thud.wav", "drip": "06-nose/overlays/drip.wav"}
SOUND_LEN = {"pop": 0.16, "bell": 0.95, "thud": 0.085, "drip": 0.17, "whoosh": 0.32, "click": 0.045}


def read_wav(path):
    with wave.open(str(path), "rb") as f:
        info = (f.getframerate(), f.getnchannels(), f.getsampwidth())
        return info, np.frombuffer(f.readframes(f.getnframes()), dtype="<i2")


def check_sounds(report, folder):
    for name, make in sound.SOUNDS.items():
        problems, note = [], ""
        try:
            y = np.asarray(make(), dtype=np.float64)
            want = SOUND_LEN.get(name)
            if y.ndim != 1 or not np.isfinite(y).all():
                problems.append("сигнал не одномерный или в нём не числа")
            else:
                if want is not None and abs(len(y) / sound.SR - want) > 0.002:
                    problems.append(f"длина {len(y) / sound.SR:.3f} с, а должна быть {want} с")
                peak = float(np.abs(y).max())
                loud = float(np.sqrt(np.mean((y / max(peak, 1e-9)) ** 2)))
                if peak < 1e-4 or loud < 0.03:
                    problems.append("тишина")
                if not np.array_equal(y, np.asarray(make(), dtype=np.float64)):
                    problems.append("повторный запуск дал другой звук")
                path = folder / f"selftest-{name}.wav"
                secs = sound.save_wav(path, y)
                info, pcm = read_wav(path)
                if info != (48000, 1, 2) or len(pcm) != len(y):
                    problems.append(f"WAV не 48 кГц моно 16 бит или другой длины: {info}, {len(pcm)} отсчётов")
                elif abs(int(np.abs(pcm).max()) / 32767 - 10 ** (-6 / 20)) > 0.01:
                    problems.append(f"пик в файле {int(np.abs(pcm).max()) / 32767:.3f}, а должен быть −6 дБ (0.501)")
                note = f"{secs:.3f} с, 48 кГц моно, пик −6 дБ, не тишина"
                ref = SHORTS / EPISODE_SOUNDS.get(name, "-")
                if name in EPISODE_SOUNDS and ref.exists() and not problems:
                    _, old = read_wav(ref)
                    if len(old) != len(pcm) or int(np.abs(old.astype(int) - pcm.astype(int)).max()) > 0:
                        problems.append(f"не совпал с файлом выпуска {EPISODE_SOUNDS[name]}")
                    else:
                        note += f", отсчёт в отсчёт как {EPISODE_SOUNDS[name]}"
        except Exception as e:                                # noqa: BLE001
            problems.append(f"{type(e).__name__}: {e}")
        report.line(f"sound.{name}", problems, note)


def main(argv):
    quick = "quick" in argv
    argv = [v for v in argv if v != "quick"]
    made = None
    if argv:
        folder = Path(argv[0]).resolve()
        folder.mkdir(parents=True, exist_ok=True)
    else:
        made = folder = Path(tempfile.mkdtemp(prefix="fx-selftest-"))
    t0 = time.time()
    report = Report()
    try:
        check_frames(report, SMALL, N)
        if not quick:
            check_frames(report, (1080, 1920), 3, full=True)
        check_clip(report, folder)
        check_sounds(report, folder)
    finally:
        if made:
            shutil.rmtree(made, ignore_errors=True)
    bad = len(report.failed)
    print(f"ИТОГ: проверок {report.count}, прошло {report.count - bad}, провалов {bad}, {time.time() - t0:.0f} с"
          + (": " + "; ".join(report.failed) if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
