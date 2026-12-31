#!/usr/bin/env python3
"""Распознаёт речь офлайн и печатает JSON: [{"file", "seconds", "text", "words": [[время, слово], ...]}].

Запускает его prep.py — питоном из папки распознавания (там venv с sherpa-onnx и две модели):
    <asr>/venv/bin/python -I asr_words.py <ru|en> <asr> <звук или видео> [ещё файлы]
ru — GigaAM v2 (папка *giga-am*), en — Parakeet TDT (папка *parakeet*). Время слова — его начало;
в начале фразы оно может уехать до 0,2 с, поэтому prep.py поправляет его по огибающей громкости.
"""
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
import sherpa_onnx

lang, asr, files = sys.argv[1], Path(sys.argv[2]), sys.argv[3:]
if lang == "ru":
    m = next(asr.glob("*giga-am*"))
    rec = sherpa_onnx.OfflineRecognizer.from_nemo_ctc(model=f"{m}/model.int8.onnx", tokens=f"{m}/tokens.txt", num_threads=2)
else:
    m = next(asr.glob("*parakeet*"))
    rec = sherpa_onnx.OfflineRecognizer.from_transducer(
        encoder=f"{m}/encoder.int8.onnx", decoder=f"{m}/decoder.int8.onnx", joiner=f"{m}/joiner.int8.onnx",
        tokens=f"{m}/tokens.txt", model_type="nemo_transducer", num_threads=4)

out = []
for src in files:
    with tempfile.TemporaryDirectory() as tmp:
        wav = f"{tmp}/a.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav], check=True)
        with wave.open(wav) as w:
            a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    s = rec.create_stream()
    s.accept_waveform(16000, a)
    rec.decode_stream(s)
    r = s.result
    words, cur, t0 = [], "", None
    for tok, t in zip(r.tokens, r.timestamps):
        new_word = tok.startswith((" ", "▁"))          # пробел — граница слова (у русской модели пробел идёт отдельной меткой)
        tok = tok.strip(" ▁")
        if new_word and cur:
            words.append([round(t0, 2), cur])
            cur, t0 = "", None
        if tok:
            if t0 is None:
                t0 = t
            cur += tok
    if cur:
        words.append([round(t0, 2), cur])
    out.append({"file": src, "seconds": round(len(a) / 16000, 2), "text": r.text.strip(), "words": words})
print(json.dumps(out, ensure_ascii=False))
