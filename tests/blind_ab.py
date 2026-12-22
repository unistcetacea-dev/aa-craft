#!/usr/bin/env python3
"""두 AA를 어느 쪽이 새 것인지 가린 채 나란히 그린다. 정답은 <그림이름>.key.txt 에 따로 적는다.

  py -3 tests/blind_ab.py --a 옛것.txt --b 새것.txt --out 비교.png
"""
import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "aa-maker" / "scripts"))
import aa_tool as T  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--a", required=True)
ap.add_argument("--b", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
f, _ = T.load_fonts()
pair = [a.a, a.b]
random.SystemRandom().shuffle(pair)
texts = [Path(p).read_text(encoding="utf-8").splitlines() for p in pair]
W = max(T.str_width(f, l) for t in texts for l in t) + 30
H = max(map(len, texts)) * T.LINE_HEIGHT + 50
im = T.Image.new("RGB", (W * 2, H), "white")
d = T.ImageDraw.Draw(im)
big = T.ImageFont.truetype(str(T.BUNDLED_FONT), 24)
for i, t in enumerate(texts):
    d.text((i * W + 12, 8), "12"[i], fill=(200, 0, 0), font=big)
    for r, l in enumerate(t):
        d.text((i * W + 12, 42 + r * T.LINE_HEIGHT), l, fill=0, font=f)
d.line((W, 0, W, H), fill=(190, 190, 190))
im.save(a.out)
Path(a.out + ".key.txt").write_text(f"1 = {pair[0]}\n2 = {pair[1]}\n", encoding="utf-8")
print(a.out)
