#!/usr/bin/env python3
"""Распознавание кыргызской речи офлайн (Omnilingual ASR 300M CTC) → words.json для voice.py.

    <asr>/venv/bin/python -I build/asr_ky.py <папка модели> <папка с WAV> <words.json>

Нужны только времена: слова сверяются со сценарием по буквам, текст подписей всегда из script.json.
"""
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
import sherpa_onnx

model, wavs, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
model = model if (model / "model.int8.onnx").exists() else next(model.glob("*omnilingual*"))
rec = sherpa_onnx.OfflineRecognizer.from_omnilingual_asr_ctc(model=str(model / "model.int8.onnx"), tokens=str(model / "tokens.txt"), num_threads=2)


def heard(samples, at):
    """Слова куска: [[время, слово]]."""
    s = rec.create_stream()
    s.accept_waveform(16000, samples)
    rec.decode_stream(s)
    words, cur, t0 = [], "", None
    for tok, t in zip(s.result.tokens, s.result.timestamps):
        if tok.startswith((" ", "▁")) and cur:
            words.append([round(at + t0, 2), cur])
            cur, t0 = "", None
        tok = tok.strip(" ▁")
        if tok:
            t0 = t if t0 is None else t0
            cur += tok
    return words + ([[round(at + t0, 2), cur]] if cur else [])


res = {}
for who in ("main", "second"):
    src = wavs / f"ky-nan-sadaka-{who}.wav"
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", f"{tmp}/a.wav"], check=True)
        with wave.open(f"{tmp}/a.wav") as w:
            a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    # длинную запись распознаём кусками, разрезая по самой тихой точке
    n, cuts, pos = 1600, [0], 0
    rms = np.sqrt(np.maximum((a[:len(a) // n * n].reshape(-1, n) ** 2).mean(1), 1e-12))
    while len(a) - pos > 16000 * 18:
        lo, hi = (pos + 16000 * 8) // n, (pos + 16000 * 16) // n
        soft = np.convolve(rms, np.ones(4) / 4, "same")
        pos = (lo + int(np.argmin(soft[lo:hi]))) * n
        cuts.append(pos)
    cuts.append(len(a))
    words = [w for p, q in zip(cuts, cuts[1:]) for w in heard(a[p:q], p / 16000)]
    res[who] = {"file": src.name, "seconds": round(len(a) / 16000, 2), "words": words}
    print(f"{who}: {' '.join(w for _, w in words)}")
out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
