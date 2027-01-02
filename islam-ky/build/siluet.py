"""Силуэты людей и зверей с картинок серий: нужны, чтобы за поворотом головы не гнулись стены и столбы.

Запуск: <python с onnxruntime> -I siluet.py <модель isnet-general-use.onnx> <папка серии> …
Кладёт islam-ky/siluet/<серия>-<картинка>.webp (белое — герой). Готовые не пересчитывает."""
import re
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "siluet"
# бледные места силуэта, которые на самом деле тело: (x, y, rx, ry) — усиливаются до белого
SOLID = {"25-sobaka-sb4-thanks": [(790, 940, 52, 74)]}


def solid(y, spots):
    """y — силуэт 1080×1920, 0…255: внутри пятен всё заметное становится сплошным."""
    Y, X = np.mgrid[0:1920, 0:1080].astype(np.float32)
    for cx, cy, rx, ry in spots:
        m = np.clip((1 - np.hypot((X - cx) / rx, (Y - cy) / ry)) * 6, 0, 1)
        y = np.maximum(y, np.clip((y - 20) / 45, 0, 1) * 255 * m)
    return y.astype(np.uint8)


def main():
    o = ort.SessionOptions()
    o.intra_op_num_threads = 2
    net = ort.InferenceSession(sys.argv[1], o)
    OUT.mkdir(exist_ok=True)
    todo = []
    for ep in map(Path, sys.argv[2:]):
        code = (ep / "film.py").read_text(encoding="utf-8")
        base = {}
        for names, paths in re.findall(r'^((?:\w, )*\w) = ("\.\.[^#\n]+)', code, re.M):    # O = "…/" или O, D = "…/", "…/"
            base.update(zip(names.split(", "), re.findall(r'"([^"]+)"', paths)))
        for var, name in sorted(set(re.findall(r'pic=(?:(\w) \+ )?"([\w-]+)"', code))):
            todo.append(((ep.resolve() / "frames" / base.get(var, "")).resolve(), name))
    for frames, name in dict.fromkeys(todo):
        out = OUT / f"{frames.parent.name}-{name}.webp"
        src = next((p for p in (frames / f"{name}.png", frames / f"{name}.webp") if p.exists()), None)
        if out.exists() or src is None:
            print("пропуск" if src else "НЕТ КАРТИНКИ", out.name, flush=True)
            continue
        im = Image.open(src).convert("RGB")
        x = np.asarray(im.resize((1024, 1024), Image.BILINEAR), np.float32) / 255 - 0.5
        y = net.run(None, {net.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0, 0]
        y = (y - y.min()) / max(float(y.max() - y.min()), 1e-6)
        y = np.asarray(Image.fromarray((y * 255).astype(np.uint8)).resize((1080, 1920), Image.BICUBIC), np.float32)
        Image.fromarray(solid(y, SOLID.get(out.stem, []))).save(out.with_suffix(".tmp"), "WEBP", quality=85)
        out.with_suffix(".tmp").replace(out)
        print(out.name, flush=True)


main()
