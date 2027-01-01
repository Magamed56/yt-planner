"""Звуки выпуска — синтез на numpy, чужих записей нет. Файлы audio/sfx/bar-*.wav, 48 кГц моно.

Запуск: draw.py sounds [имя …]. На слух кодом не проверить — только уровни и длина; слушает владелец.
"""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[2])]
import barcode  # noqa: E402
from fx import sound  # noqa: E402

SR = 48000


def T(d):
    return np.arange(int(SR * d)) / SR


def noise(n, lo, hi, seed):
    """Шум в полосе lo–hi Гц, средний уровень 1."""
    sp = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    sp *= np.exp(-((np.minimum(f - lo, 0)) / (lo * 0.25 + 1)) ** 2) * np.exp(-((np.maximum(f - hi, 0)) / (hi * 0.25)) ** 2)
    y = np.fft.irfft(sp, n)
    return y / (y.std() + 1e-9)


def tone(f, n=None):
    """Синус с меняющейся частотой (массив Гц)."""
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def edges(y, a=0.004, b=0.02):
    t = np.arange(len(y)) / SR
    return y * np.minimum(t / a, 1) * np.minimum((t[-1] - t) / b, 1)


def sweep_noise(d, f0, f1, width, seed, shape):
    """Взмах: полоса шума едет от f0 к f1 (кусками по 20 мс с перекрытием)."""
    n, hop = int(SR * d), 960
    out = np.zeros(n + 4 * hop)
    w = np.hanning(2 * hop)
    for i in range(0, n, hop):
        c = f0 * (f1 / f0) ** (i / n)
        out[i:i + 2 * hop] += noise(2 * hop, c / width, c * width, seed + i) * w
    t = np.arange(n) / n
    return out[:n] * shape(t)


def hum():                                   # магазин: лента тихо гудит, холодильник вдалеке
    t = T(3.4)
    y = 0.5 * np.sin(2 * np.pi * 98 * t) + 0.25 * np.sin(2 * np.pi * 147 * t + 1) + 0.5 * noise(len(t), 140, 420, 1) * (1 + 0.25 * np.sin(2 * np.pi * 7.3 * t))
    return edges(y, 0.25, 0.5)


def laser():                                 # луч включился
    t = T(0.3)
    return edges(tone(700 + 1500 * (t / 0.3) ** 0.6) * 0.5 + tone(1405 + 3000 * (t / 0.3) ** 0.6) * 0.2, 0.02, 0.2)


def vision():                                # мир погас: глухой провал
    t = T(0.62)
    return edges(tone(58 + 130 * np.exp(-t / 0.1)) * np.exp(-t / 0.22) + 0.16 * noise(len(t), 90, 500, 3) * np.exp(-t / 0.12), 0.005, 0.1)


def beep():                                  # «пик» кассы: чистый короткий тон
    t = T(0.15)
    return edges(np.sin(2 * np.pi * 2050 * t) + 0.16 * np.sin(2 * np.pi * 4100 * t) + 0.1 * np.sin(2 * np.pi * 6150 * t), 0.003, 0.012)


def rush():                                  # рывок к окошку
    return edges(sweep_noise(0.5, 260, 2600, 1.7, 11, lambda t: t ** 1.6 * (1 - t) ** 0.3), 0.01, 0.04)


def eye():                                   # зрачок озирается: два крошечных моторчика
    t = T(0.13)
    a = edges(tone(900 + 500 * np.sin(np.pi * t / 0.13)), 0.01, 0.04)
    b = edges(tone(1200 - 420 * np.sin(np.pi * t / 0.13)), 0.01, 0.04)
    return np.concatenate([a, np.zeros(int(SR * 0.08)), b])


def burst():                                 # луч вырвался
    t = T(0.55)
    return edges(sweep_noise(0.55, 500, 5200, 1.9, 21, lambda u: np.minimum(u / 0.3, 1) * np.exp(-np.maximum(u - 0.35, 0) * 5)) * 0.5
                 + 1.6 * tone(50 + 90 * np.exp(-np.maximum(t - 0.2, 0) / 0.08)) * np.exp(-np.abs(t - 0.24) / 0.1), 0.01, 0.08)


def fly():                                   # полёт: начинается почти из тишины (на слове «луч»), штрихи свистят во второй половине
    y = sweep_noise(1.5, 320, 1500, 1.8, 31, lambda u: 0.03 + 0.97 * u ** 3)
    t = T(1.5)
    for k, at in enumerate((0.9, 1.04, 1.16, 1.27, 1.36)):
        u = t - at
        y += 1.1 * np.exp(-(u / 0.045) ** 2) * tone(1500 - 500 * np.tanh(u / 0.04) + 90 * k)
    return edges(y, 0.06, 0.05)


def dive():                                  # нырок в полоску: вжух вниз
    return edges(sweep_noise(0.42, 2600, 190, 1.7, 41, lambda u: np.sin(np.pi * np.minimum(u * 1.15, 1)) ** 0.8), 0.01, 0.06)


def _tink(f):                                # свет отскочил от белого: стеклянное «тинь»
    t = T(0.34)
    return edges(sum(a * np.exp(-t / d) * np.sin(2 * np.pi * f * r * t) for r, a, d in ((1, 1, 0.09), (2.76, 0.42, 0.045), (5.4, 0.18, 0.02))), 0.001, 0.05)


def tink():
    return _tink(1760)


def gulp():                                  # чёрное сглотнуло
    t = T(0.34)
    f = np.where(t < 0.09, 190 + 2600 * t, np.maximum(424 - 2100 * (t - 0.09), 92))
    env = np.exp(-((t - 0.085) / 0.05) ** 2) + 0.85 * np.exp(-((t - 0.19) / 0.06) ** 2)
    return edges(tone(f) * env + 0.1 * noise(len(t), 250, 1100, 5) * np.exp(-((t - 0.05) / 0.02) ** 2), 0.004, 0.06)


def hi():                                    # «светло»
    t = T(0.16)
    return edges(np.sin(2 * np.pi * 988 * t) + 0.3 * np.sin(2 * np.pi * 1976 * t), 0.01, 0.1)


def lo():                                    # «темно»
    t = T(0.16)
    return edges(np.sin(2 * np.pi * 294 * t) + 0.3 * np.sin(2 * np.pi * 588 * t), 0.01, 0.1)


def code(lang="en"):                         # весь код звуком: тон звучит на белом и молчит на чёрном — те же 95 модулей
    d = 0.62
    t = T(d)
    m = 1 - barcode.modules(barcode.CODES[lang])
    gate = np.repeat(m, len(t) // barcode.N + 1)[:len(t)]
    gate = np.convolve(gate, np.ones(60) / 60, "same")
    u = t / d
    return edges((tone(820 + 560 * u) + 0.35 * tone(1640 + 1120 * u)) * gate * np.sin(np.pi * np.clip(u * 0.96 + 0.02, 0, 1)) ** 0.4, 0.01, 0.05)


def tick():                                  # полоска щёлкнула и стала цифрой
    t = T(0.06)
    return edges(np.sin(2 * np.pi * 1320 * t) * np.exp(-t / 0.009) + 0.4 * noise(len(t), 1800, 5200, 7) * np.exp(-t / 0.003), 0.0006, 0.02)


def run():                                   # волна по готовой строке: 12 лёгких ударов вверх
    y = np.zeros(int(SR * 0.9))
    for i in range(12):
        t = T(0.16)
        f = 523.25 * 2 ** ([0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24, 28][i] / 12)
        k = int(SR * i * 0.0375)
        y[k:k + len(t)] += edges(np.sin(2 * np.pi * f * t) * np.exp(-t / 0.045) + 0.25 * np.sin(2 * np.pi * f * 3 * t) * np.exp(-t / 0.015), 0.001, 0.03)
    return y


def shut():                                  # красная линия «выключает» мир
    return edges(sweep_noise(0.36, 1800, 260, 1.6, 51, lambda u: np.sin(np.pi * u) ** 0.7) + 0.5 * tone(np.linspace(520, 120, int(SR * 0.36))), 0.01, 0.08)


def puff():                                  # рассыпалось на линии: шипение и крошки
    t = T(0.42)
    y = noise(len(t), 1500, 6000, 61) * np.exp(-t / 0.075) * 0.5
    rng = np.random.default_rng(62)
    for _ in range(34):
        k = int(SR * (0.02 + 0.34 * rng.random() ** 1.5))
        n = min(240, len(t) - k)
        y[k:k + n] += rng.uniform(0.5, 2.2) * rng.choice([-1, 1]) * np.exp(-np.arange(n) / rng.uniform(12, 40))
    return edges(y + 0.9 * tone(90 + 260 * np.exp(-t / 0.03)) * np.exp(-t / 0.05), 0.002, 0.08)


def number():                                # номер встаёт и светится
    t = T(1.1)
    y = sum(a * np.sin(2 * np.pi * f * t + p) for f, a, p in ((220, 0.6, 0), (330, 0.45, 1), (440, 0.5, 2), (660, 0.25, 0.5), (880, 0.12, 1.5)))
    return edges(y * np.minimum(t / 0.3, 1) ** 1.5 * np.exp(-np.maximum(t - 0.35, 0) / 0.28) * (1 + 0.15 * np.sin(2 * np.pi * 6 * t)), 0.02, 0.2)


def hop():                                   # номер прыгнул на полочку
    t = T(0.075)
    return edges((np.sin(2 * np.pi * 760 * t) + 0.45 * np.sin(2 * np.pi * 2030 * t) * np.exp(-t / 0.006)) * np.exp(-t / 0.016), 0.0008, 0.02)


def ding():                                  # нашлось: «дзынь» и монета
    t = T(1.0)
    y = np.zeros(len(t))
    for at, f, g in ((0.0, 1318.5, 1.0), (0.09, 1975.5, 0.9), (0.2, 3520, 0.16), (0.27, 3729, 0.13), (0.33, 3951, 0.1)):
        u = np.maximum(t - at, 0)
        y += g * (t >= at) * (1 - np.exp(-u / 0.001)) * np.exp(-u / 0.21) * (np.sin(2 * np.pi * f * u) + 0.3 * np.sin(2 * np.pi * f * 2.76 * u) * np.exp(-u / 0.06))
    return edges(y, 0.001, 0.2)


def motor():                                 # лента везёт друга: мотор разгоняется и встаёт
    t = T(0.85)
    f = 62 + 46 * np.sin(np.pi * np.clip(t / 0.85, 0, 1)) ** 0.7
    saw = sum(np.sin(2 * np.pi * np.cumsum(f * k) / SR) / k for k in range(1, 9))
    return edges((saw * 0.6 + 0.3 * noise(len(t), 300, 1400, 71)) * np.sin(np.pi * np.clip(t / 0.85, 0, 1)) ** 0.5, 0.04, 0.12)


def stop():                                  # остановка: мягкий толчок
    t = T(0.2)
    return edges(tone(70 + 90 * np.exp(-t / 0.02)) * np.exp(-t / 0.045) + 0.2 * noise(len(t), 200, 900, 81) * np.exp(-t / 0.02), 0.002, 0.05)


def scan():                                  # линия ползёт по свитеру туда и обратно
    t = T(0.92)
    f = 560 + 240 * np.abs(np.sin(np.pi * t / 0.46 * 0.5 + np.pi / 4) ** 2 * 2 - 1)
    return edges(tone(f) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 38 * t))) + 0.12 * tone(f * 3), 0.03, 0.08)


def deny():                                  # отказ: низкое «бу-у»
    def one(f, d):
        t = T(d)
        y = sum(np.sin(2 * np.pi * f * k * t) / k ** 1.15 for k in (1, 3, 5, 7)) + 0.5 * np.sin(2 * np.pi * f * 1.012 * t)
        return edges(y, 0.006, 0.05)
    return np.concatenate([one(196, 0.15), np.zeros(int(SR * 0.055)), one(139, 0.44)])


def wipe():                                  # огромная шоколадка пролетает у самой камеры: шуршит обёртка
    y = sweep_noise(0.78, 420, 900, 2.1, 91, lambda u: np.sin(np.pi * u) ** 1.3)
    t = T(0.78)
    rng = np.random.default_rng(92)
    cr = np.zeros(len(t))
    for _ in range(70):
        k = int(len(t) * np.clip(rng.normal(0.5, 0.2), 0.03, 0.95))
        n = min(360, len(t) - k)
        cr[k:k + n] += rng.uniform(-1, 1) * np.exp(-np.arange(n) / rng.uniform(15, 70))
    return edges(y + 1.5 * cr * np.sin(np.pi * t / 0.78), 0.03, 0.1)


ALL = dict(hum=hum, laser=laser, vision=vision, beep=beep, rush=rush, eye=eye, burst=burst, fly=fly, dive=dive, tink=tink, gulp=gulp, hi=hi, lo=lo,
           tick=tick, run=run, shut=shut, puff=puff, number=number, hop=hop, ding=ding, motor=motor, stop=stop, scan=scan, deny=deny, wipe=wipe)
ALL["code-en"] = lambda: code("en")
ALL["code-ru"] = lambda: code("ru")


def main(folder, names=()):
    for n in names or ALL:
        d = sound.save_wav(Path(folder) / f"bar-{n}.wav", ALL[n]())
        print(f"bar-{n}.wav {d:.2f} с")
