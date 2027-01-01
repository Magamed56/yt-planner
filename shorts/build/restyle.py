#!/usr/bin/env python3
"""Меняет размер и место подписей в готовых настройках выпуска, сохраняя пропорции ручных правок.

    python3 -I shorts/build/restyle.py <build/ru.json> [--size 110] [--top 250] [--title-size 116] [--title-top 215]

Свои кегли отдельных подписей ("size") масштабируются вместе с общим, свои места ("top", \\pos(x,y)) сдвигаются
на ту же величину, что и общая полоса. Времена и тексты не трогаются.
"""
import argparse
import json
import re
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("cfg")
ap.add_argument("--size", type=int, default=110)
ap.add_argument("--top", type=int, default=250)
ap.add_argument("--title-size", type=int, default=116)
ap.add_argument("--title-top", type=int, default=215)
a = ap.parse_args()
p = Path(a.cfg)
c = json.loads(p.read_text(encoding="utf-8"))
st = {"font": "Inter ExtraBold", "size": 88, "outline": 5, "shadow": 2, "top": 166, "title_size": 98, "title_top": 112, **c.get("style", {})}
k, dy = a.size / st["size"], a.top - st["top"]
n = 0
for cap in c["captions"]:
    if len(cap) > 2:
        o = cap[2]
        if "size" in o:
            o["size"] = round(o["size"] * k)
            n += 1
        if "top" in o and o["top"]:
            o["top"] += dy
            n += 1
        if "tag" in o:
            o["tag"] = re.sub(r"\\pos\((\d+),(\d+)\)", lambda m: f"\\pos({m[1]},{int(m[2]) + dy})", o["tag"])
            n += 1
c["style"] = {**st, "size": a.size, "top": a.top, "title_size": a.title_size, "title_top": a.title_top, "outline": max(st["outline"], round(st["outline"] * k))}
p.write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"{p.name}: кегль {st['size']}→{a.size}, верх {st['top']}→{a.top}, заголовок {st['title_size']}→{a.title_size} / {st['title_top']}→{a.title_top}; своих правок подписей: {n}")
