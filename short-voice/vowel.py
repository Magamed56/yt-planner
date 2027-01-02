#!/usr/bin/env python3
"""Какая гласная звучит на самом деле: «э» или «а». Распознаватель слов такие подмены пропускает («мэ» ↔ «ма»).

    <python с praat-parselmouth> -I short-voice/vowel.py <файл.wav>:<с>:<по> …

Меряются форманты ударной части отрезка (самые громкие кадры). Расстояние F2 − F1: у «э» больше 1050 Гц, у «а» меньше 800.
"""
import sys

import numpy as np
import parselmouth


def vowel(path, a, b):
    s = parselmouth.Sound(path).extract_part(float(a), float(b))
    power, pitch = s.to_intensity(time_step=0.01), s.to_pitch(0.01, 75, 500)
    f0 = np.median([x for x in pitch.selected_array["frequency"] if x] or [150])
    form = s.to_formant_burg(time_step=0.01, max_number_of_formants=5, maximum_formant=5000 if f0 < 160 else 5500)
    rows = []
    for t in np.arange(0.02, s.duration - 0.02, 0.01):
        row = (power.get_value(t), form.get_value_at_time(1, t), form.get_value_at_time(2, t), pitch.get_value_at_time(t))
        if all(x is not None and x == x for x in row) and row[1] > 330:      # ниже — это ещё «м»
            rows.append(row)
    if len(rows) < 3:
        return None
    rows = sorted(rows, reverse=True)[:max(3, len(rows) * 2 // 3)]
    return tuple(float(np.median([r[k] for r in rows])) for k in (1, 2))


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        path, a, b = arg.rsplit(":", 2)
        got = vowel(path, a, b)
        if not got:
            print(f"{path.split('/')[-1]} {a}–{b}: голоса мало, не измерить")
            continue
        d = got[1] - got[0]
        print(f"{path.split('/')[-1]} {a}–{b}: F1 {got[0]:.0f}, F2 {got[1]:.0f}, разница {d:.0f} → {'э' if d > 1050 else 'а' if d < 800 else 'между «а» и «э»'}")
