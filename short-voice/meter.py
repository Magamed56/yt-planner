#!/usr/bin/env python3
"""Измеряет, насколько живо звучит голос (ушей у программы нет, это только числа).

    <venv с praat-parselmouth>/bin/python -I short-voice/meter.py <wav> [ещё файлы]

Громкость речи (дБ), размах громкости, средняя высота (Гц), интонация (разброс высоты в полутонах),
размах высоты, сила голоса (доля верхних частот: вялый и тихий голос глухой), чистота (HNR), доля пауз.
"""
import sys
from pathlib import Path

import numpy as np
import parselmouth


def measure(y, sr):
    s = parselmouth.Sound(np.asarray(y, dtype=float), sampling_frequency=sr)
    n = int(sr * 0.02)
    k = len(y) // n
    db = 20 * np.log10(np.sqrt((y[:k * n] ** 2).reshape(k, n).mean(1)) + 1e-7)
    loud = db > max(db.max() - 32, -55)
    f = s.to_pitch_ac(time_step=0.01, pitch_floor=70, pitch_ceiling=500, voicing_threshold=0.5).selected_array["frequency"]
    f = f[f > 0]
    med = float(np.median(f)) if len(f) else 0.0
    st = 12 * np.log2(f / med) if len(f) else np.zeros(1)
    st = st[np.abs(st) < 14]                                          # скачок на октаву — ошибка измерения, не интонация
    spec = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
    hz = np.fft.rfftfreq(len(y), 1 / sr)
    band = lambda a, b: spec[(hz >= a) & (hz < b)].sum() + 1e-12
    hnr = s.to_harmonicity_cc().values
    hnr = hnr[hnr > -100]
    return {
        "громк": 10 * np.log10(np.mean(10 ** (db[loud] / 10))),
        "размах": float(np.percentile(db[loud], 95) - np.percentile(db[loud], 20)),
        "Гц": med,
        "интон": float(st.std()),
        "высота90": float(np.percentile(st, 95) - np.percentile(st, 5)),
        "сила": 10 * np.log10(band(1000, 4000) / band(80, 1000)),
        "чист": float(np.mean(hnr)) if len(hnr) else 0.0,
        "паузы%": 100 * float((~loud).mean()),
    }


if __name__ == "__main__":
    names = None
    for p in sys.argv[1:]:
        s = parselmouth.Sound(p)
        m = measure(s.values.mean(0), int(s.sampling_frequency))
        if names is None:
            names = list(m)
            print(f"{'файл':32s}" + "".join(f"{k:>9s}" for k in names))
        print(f"{Path(p).stem[:32]:32s}" + "".join(f"{m[k]:9.1f}" for k in names))
