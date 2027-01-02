"""Естественные звуки роликов и сведение с голосом — без музыки. Всё синтезируется кодом (лицензии не нужны).

В film.py выпуска: def SOUND(s): … — s.bed(вид, сцены, дБ), s.put(с, звук, дБ), время — s.at(сцена, сек) или s.w(реплика, слово, сдвиг).
Виды фона: room, yard, night, desert, orchard, car. Звуки — функции Kit ниже (step, clink, rustle, drip, bell, …).
Под салаватом фон приглушён почти до нуля, под хадисом — без акцентов. Голос не меняется, только общий уровень: −14 LUFS, пик −1,5.
"""
import subprocess
import sys
import wave

import numpy as np

SR, HUSH = 48000, -24.0


def db(x):
    return 10 ** (x / 20)


class Kit:
    def __init__(self, T, spans, seed=55):
        self.T, self.spans, self.n = T, spans, round(T.total * SR)
        self.rng, self.y, self.t = np.random.default_rng(seed), np.zeros(round(T.total * SR)), np.arange(round(T.total * SR)) / SR

    # --- время ---
    def at(self, shot, sec=0.0):
        a, b = self.spans[shot]
        return a + sec if sec >= 0 else b + sec

    def w(self, n, i=0, d=0.0):
        return self.T.w(n, i, d)

    def put(self, t, x, level):
        """Звук x (пик 1) в секунду t с уровнем level дБ."""
        i, x = round(t * SR), x / max(np.abs(x).max(), 1e-9) * db(level)
        if i < 0:
            x, i = x[-i:], 0
        m = min(len(x), self.n - i)
        if m > 0:
            self.y[i:i + m] += x[:m]

    # --- кирпичи ---
    def noise(self, sec, lo, hi, tilt=0.0):
        """Шум в полосе lo…hi Гц, RMS 1."""
        n = int(sec * SR)
        f = np.fft.rfftfreq(n, 1 / SR)
        g = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4) * np.maximum(f / 1000, 0.02) ** tilt
        y = np.fft.irfft(np.fft.rfft(self.rng.standard_normal(n)) * g, n)
        return y / max(np.sqrt(np.mean(y ** 2)), 1e-9)

    def slow(self, n, rate, lo=0.0):
        k = self.rng.random(int(n / SR * rate) + 4)
        return lo + (1 - lo) * np.interp(np.arange(n) / SR * rate, np.arange(len(k)), k)

    def env(self, sec, a=0.01, d=0.1):
        x = np.arange(int(sec * SR)) / SR
        return np.clip(x / a, 0, 1) * np.exp(-np.maximum(x - a, 0) / d)

    def tone(self, sec, parts, d):
        x = np.arange(int(sec * SR)) / SR
        return sum(g * np.sin(2 * np.pi * f * x + p) * np.exp(-x / (d * q)) for f, g, q, p in ((f, g, q, self.rng.uniform(0, 6)) for f, g, q in parts)) * np.clip(x / 0.0015, 0, 1)

    # --- фон ---
    def bed(self, kind, shots, level=0.0, fin=0.35, fout=0.35):
        """Ровный фон на сценах shots (подряд идущие сливаются)."""
        t0, t1 = self.spans[shots[0]][0], self.spans[shots[-1]][1]
        g = np.clip((self.t - t0) / fin + 0.5, 0, 1) * np.clip((t1 - self.t) / fout + 0.5, 0, 1)
        n, total = self.n, self.n / SR
        if kind == "room":
            y = self.noise(total, 90, 900, -0.8) * self.slow(n, 0.9, 0.85) * db(-41)
        elif kind == "yard":
            y = self.noise(total, 120, 1500, -0.9) * self.slow(n, 1.1, 0.7) * db(-40) + self.noise(total, 2200, 7000, -0.6) * self.slow(n, 0.7, 0.1) ** 2 * db(-47)
        elif kind == "orchard":
            y = self.noise(total, 150, 1600, -0.9) * self.slow(n, 0.9, 0.6) * db(-41) + self.noise(total, 1800, 6500, -0.5) * self.slow(n, 1.3, 0.1) ** 2 * db(-41)
        elif kind == "desert":
            y = self.noise(total, 160, 700, -0.6) * self.slow(n, 0.6, 0.35) * db(-37) + self.noise(total, 900, 3200, -0.8) * self.slow(n, 0.8, 0.05) ** 2 * db(-44)
        elif kind == "car":
            x = self.t
            hum = sum(a * np.sin(2 * np.pi * 31 * k * x + k + 0.25 * np.sin(2 * np.pi * 1.3 * x)) for k, a in ((1, 0.6), (2, 1.0), (3, 0.55), (4, 0.4), (6, 0.2)))
            y = hum * db(-43) + self.noise(total, 60, 420, -0.5) * self.slow(n, 6, 0.6) * db(-36)
        elif kind == "night":
            y = self.noise(total, 100, 700, -0.9) * self.slow(n, 0.7, 0.8) * db(-44)
            for c in range(3):                               # три сверчка, каждый в своём ритме
                f, gap = self.rng.uniform(4100, 4900), self.rng.uniform(0.62, 0.95)
                pos = (self.t + self.rng.uniform(0, gap)) % gap
                trill = (pos < 0.19) * np.sin(np.pi * np.clip(pos / 0.19, 0, 1)) * (0.5 + 0.5 * np.sin(2 * np.pi * 31 * pos - np.pi / 2)) ** 2
                y += np.sin(2 * np.pi * f * self.t) * trill * db(-47 - 3 * c)
        else:
            sys.exit(f"нет такого фона: {kind}")
        self.y += y * g * db(level)

    # --- звуки (пик приводит put) ---
    def step(self, hard=0.3):
        """Шаг: глухой удар подошвы и чуть песка (hard — сколько песка)."""
        n = 0.20
        a, b = self.noise(n, 55, 190) * self.env(n, 0.002, 0.030), self.noise(n, 1200, 5200, -0.3) * self.env(n, 0.012, 0.045)
        return a / np.abs(a).max() + hard * b / np.abs(b).max()

    def rustle(self, sec=0.4, lo=1500, hi=7500):
        """Ткань, бумага, листья."""
        n = int(sec * SR)
        return self.noise(sec, lo, hi, -0.4)[:n] * self.slow(n, 38, 0.05) ** 2 * np.sin(np.pi * np.linspace(0, 1, n)) ** 0.8

    def clink(self, f=2350):
        """Фарфор, стекло."""
        return self.tone(0.4, ((f, 1, 1), (f * 1.62, .6, .66), (f * 2.41, .35, .4)), 0.05)

    def bell(self, f=2650):
        """Велосипедный звонок: два удара."""
        one = self.tone(0.9, ((f, 1, 1), (f * 1.505, .5, .7), (f * 2.02, .3, .5), (f * 2.74, .15, .3)), 0.28)
        y = np.zeros(int(1.1 * SR))
        y[:len(one)] += one
        k = int(0.11 * SR)
        y[k:k + len(one)] += 0.8 * one
        return y

    def drip(self, f=900):
        """Капля: короткий звук с восходящим тоном."""
        x = np.arange(int(0.14 * SR)) / SR
        return np.sin(2 * np.pi * (f * x + 2600 * x ** 2)) * np.exp(-x / 0.022) * np.clip(x / 0.002, 0, 1)

    def splash(self, sec=0.5):
        """Плеск: шум с быстрым спадом и несколько капель."""
        y = self.noise(sec, 700, 5200, -0.3) * self.env(sec, 0.02, sec * 0.28) * 0.5
        y /= np.abs(y).max()
        for _ in range(9):
            d, i = self.drip(self.rng.uniform(600, 1500)), int(self.rng.uniform(0.02, sec * 0.7) * SR)
            m = min(len(d), len(y) - i)
            y[i:i + m] += 0.5 * d[:m]
        return y

    def pour(self, sec=1.2):
        """Вода льётся тонкой струйкой."""
        n = int(sec * SR)
        y = self.noise(sec, 500, 4200, -0.5) * self.slow(n, 24, 0.25) * 0.25
        for _ in range(int(sec * 34)):
            d, i = self.drip(self.rng.uniform(500, 1500)), int(self.rng.uniform(0, sec - 0.15) * SR)
            y[i:i + len(d)] += self.rng.uniform(0.2, 0.7) * d
        return y * np.sin(np.pi * np.linspace(0, 1, n)) ** 0.35

    def pant(self, sec, rate=3.6):
        """Собака часто дышит."""
        n = int(sec * SR)
        ph = np.arange(n) / SR * rate % 1.0
        return (self.noise(sec, 500, 2600, -0.4) * np.sin(np.pi * np.clip(ph / 0.45, 0, 1)) ** 1.5 + 0.6 * self.noise(sec, 900, 3600, -0.4) * np.sin(np.pi * np.clip((ph - 0.5) / 0.42, 0, 1)) ** 1.5) * np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / (0.12 * SR), 0, 1)

    def creak(self, sec=0.5, f=260):
        """Скрип дерева или ветки."""
        x = np.arange(int(sec * SR)) / SR
        g = np.cumsum(f * (1 + 0.35 * np.sin(2 * np.pi * 1.4 * x + 1) + 0.05 * self.slow(len(x), 60))) / SR
        y = np.sign(np.sin(2 * np.pi * g)) * 0.3 + self.noise(sec, 300, 2400) * 0.15
        fy = np.fft.rfft(y)
        q = np.fft.rfftfreq(len(y), 1 / SR)
        return np.fft.irfft(fy * np.exp(-((q - 900) / 800) ** 2), len(y)) * np.sin(np.pi * np.linspace(0, 1, len(y))) ** 1.2 * self.slow(len(y), 45, 0.1)

    def thud(self, f=90, d=0.06):
        """Глухой мягкий удар."""
        a = self.noise(0.3, f * 0.6, f * 2.4) * self.env(0.3, 0.003, d)
        return a / np.abs(a).max() + 0.12 * self.noise(0.3, 600, 2500) * self.env(0.3, 0.002, 0.02)

    def ping(self, f=1900):
        """Стеклянная бусина: мягкий тихий звон."""
        return self.tone(0.6, ((f, 1, 1), (f * 2.76, .25, .35)), 0.12)

    def rattle(self, sec=0.6, hits=7, f=3300):
        """Пуговица или карандаш прыгает и успокаивается."""
        y, t, gap = np.zeros(int((sec + 0.3) * SR)), 0.0, sec * 0.36
        for k in range(hits):
            one = self.tone(0.12, ((f * self.rng.uniform(0.94, 1.06), 1, 1), (f * 1.71, .5, .6)), 0.012) + 0.3 * self.noise(0.12, 300, 1500) * self.env(0.12, 0.001, 0.012)
            i = int(t * SR)
            m = min(len(one), len(y) - i)
            y[i:i + m] += one[:m] * 0.78 ** k
            t, gap = t + gap, gap * 0.66
        return y

    def lick(self):
        """Телёнок лизнул: влажный шлепок."""
        x = np.arange(int(0.42 * SR)) / SR
        return self.noise(0.42, 250, 2600, -0.5) * np.sin(np.pi * np.clip(x / 0.40, 0, 1)) ** 2 * (0.55 + 0.45 * np.sin(2 * np.pi * (18 + 40 * x) * x)) + 0.25 * self.noise(0.42, 2500, 7000) * np.exp(-((x - 0.33) / 0.03) ** 2)

    def whoosh(self, sec=0.35):
        x = np.linspace(0, 1, int(sec * SR))
        return self.noise(sec, 300, 1800, -0.3) * np.sin(np.pi * x) ** 2


def mix(T, film, spans, out):
    """Звуки + голос → <out>/mix.wav, −14 LUFS, пик не выше −1,5 дБ."""
    s = Kit(T, spans)
    film.SOUND(s)
    for n, r in enumerate(T.lines, 1):                       # под салаватом — почти тишина
        norm = [w.lower().strip(",.!?«»—:") for w in r["words"]]
        if "саллаллаху" in norm:
            a, b = T.w(n, norm.index("саллаллаху"), -1.6), T.w(n, norm.index("саллам") + 1, -0.05)
            duck = np.clip((s.t - a) / 0.4, 0, 1) * np.clip((b - s.t) / 0.3 + 1, 0, 1)
            s.y *= 10 ** (HUSH * duck / 20)
    e = int(0.05 * SR)
    s.y[:e] *= np.linspace(0, 1, e)
    s.y[-3 * e:] *= np.linspace(1, 0, 3 * e)
    nature = out / "nature.wav"
    with wave.open(str(nature), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes((np.clip(s.y, -0.9, 0.9) * 32767).astype("<i2").tobytes())

    def ff(*cmd):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-y", *map(str, cmd)], capture_output=True, text=True)
        if r.returncode:
            sys.exit("звук не свёлся: " + r.stderr[-800:])
        return r.stderr
    voice = float(ff("-i", T.wav, "-af", "ebur128", "-f", "null", "-").rsplit("I:", 1)[1].split("LUFS")[0])
    gain, target = -14.0 - voice, out / "mix.wav"
    for _ in range(3):                                       # ограничитель чуть съедает громкость — добираем до −14
        err = ff("-i", T.wav, "-i", nature, "-filter_complex", f"[0:a]aresample=48000,volume={gain:.2f}dB[v];[v][1:a]amix=inputs=2:normalize=0:duration=longest,alimiter=limit=0.80:level=false,apad,"
                 f"atrim=duration={T.total:.3f},pan=stereo|c0=c0|c1=c0,asplit[a][b];[b]ebur128[c]", "-map", "[a]", "-ar", "48000", target, "-map", "[c]", "-f", "null", "-")
        got = float(err.rsplit("I:", 1)[1].split("LUFS")[0])
        if abs(got + 14.0) < 0.25:
            break
        gain += -14.0 - got
    return target
