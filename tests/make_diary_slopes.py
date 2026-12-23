"""묶음마다 한 줄에 몇 도트를 가는 선인지 다이어리에서 재어 skills/aa-maker/resources/diary_slopes.json 에 적는다.

    py -3 tests/make_diary_slopes.py        (다이어리 글이 있는 컴퓨터에서만. tests/local.json)

같은 묶음이 줄마다 이어질 때 옆으로 가는 도트가 그 묶음의 걸음이다. 다른 기울기에 이어 쓰면 계단으로 보인다.
처음 보는 범위는 어장에 공개된 대각선 모음집(1~75도트)에서 왔고, 다이어리에 없는 묶음은 뺀다.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import regress as R  # noqa: E402

T = R.T
# 묶음: (모음집에 적힌 도트 가장 작은 것, 가장 큰 것). 왼쪽 아래로 가면 음수. 모음집에 없는 것은 다이어리에서 먼저 잰 값
LEFT = {"_〕": (3, 4), "√": (3, 4), "_￣": (5, 7), "/": (8, 8), "_｀": (8, 9), "_-": (10, 14), "_ｱ": (11, 13), "､`": (13, 15), "､｀": (13, 15), "__ア": (14, 17),
        "_-￣": (15, 16), "／": (16, 17), ".ｨi「⌒": (17, 19), ".ィi「⌒": (20, 24), "_ -￣": (21, 24), "_､‐^": (27, 29), "_ -ﾆ￣": (28, 30), "_､ ''~": (29, 32), "_､ ''｀": (28, 31),
        "＜⌒": (31, 38), "_､＜⌒": (32, 34), "､丶｀": (33, 38), "_ -=ﾆ￣": (38, 45), "_ 　-=ﾆ￣": (49, 55), "_ 　 -=ﾆ￣": (56, 58), "_　　-=ﾆ￣": (59, 60)}
# `￣＼`는 넣지 않는다: 기울기가 아니라 평평한 선이 한 번 꺾이는 자리다 (R77)
RIGHT = {"〔_": (3, 4), "/,": (4, 6), "'/": (4, 6), "￣_": (5, 7), "V/": (6, 6), "‘,": (6, 6), "/∧": (7, 8), "ﾟ｡": (8, 8), "‘i,": (8, 10), "`､": (10, 14), "｀､": (10, 14), "-_": (10, 14),
         "￣-_": (15, 16), "＼": (16, 17), "⌒>｡": (18, 20), ")>｡": (19, 23), "⌒)ｈ､": (22, 24), "´'＜": (26, 28), "⌒＞": (31, 38), "⌒〕iト": (33, 37), "⌒)iｯ｡,": (33, 39),
         "￣ﾆ=- _": (36, 45), "｀`～､、": (39, 45), "~''～ ,,": (43, 44), "~''～ ,,_": (45, 49), "￣ﾆ=-　 _": (49, 55), "´\"''～　,,": (56, 60), "~^''～　,,": (57, 60), "￣ﾆ=-　　_": (59, 60)}


def once(works):
    """고쳐 올린 판을 뺀다: 줄의 절반이 앞 작품과 같으면 같은 그림"""
    out, seen = [], []
    for w in works:
        mine = {ln.strip(" 　") for ln in w if len(ln.strip(" 　")) > 6}
        if not any(len(mine & s) >= .5 * min(len(mine), len(s)) for s in seen if mine and s):
            seen.append(mine)
            out.append(w)
    return out


def runs_of(font, works, tok, lo, hi):
    """줄마다 이어진 같은 묶음의 걸음: [(작품 번호, [걸음, ...]), ...]"""
    out, wide = [], T.str_width(font, tok)
    for n, w in enumerate(works):
        at = [[T.str_width(font, ln[:m.start()]) for m in re.finditer(re.escape(tok), ln)] for ln in w]
        used = set()
        for r, xs in enumerate(at):
            for x in xs:
                if (r, x) in used:
                    continue
                q, z, run = r, x, []
                while q + 1 < len(at):
                    near = [y for y in at[q + 1] if lo <= y - z <= hi and (q + 1, y) not in used and (not run or abs(y - z - run[-1]) <= max(5, wide // 4))]
                    if not near:
                        break
                    y = min(near, key=lambda y: abs(y - z - (run[-1] if run else (lo + hi) / 2)))
                    run.append(y - z)
                    q, z = q + 1, y
                    used.add((q, z))
                if run:
                    out.append((n, run))
    return out


def main():
    f, _ = T.load_fonts()
    R.PER_SOURCE = 10 ** 6
    works = once(R.load_works(json.loads(R.LOCAL.read_text(encoding="utf-8"))["다이어리"], rows=(12, 200), wide=2000))
    out = {}
    for side, table in ((-1, LEFT), (1, RIGHT)):
        for tok, (a, b) in table.items():
            pad = max(3, round(.25 * b))
            found = runs_of(f, works, tok, *sorted((side * (a - pad), side * (b + pad))))
            steps = sorted(abs(s) for _, run in found for s in run)
            has = sum(any(tok in ln for ln in w) for w in works)
            if len(steps) >= 5:  # 이어 쓴 자리가 모자라면 모음집의 값만
                a, b = min(a, steps[len(steps) // 10]), max(b, steps[min(len(steps) - 1, 9 * len(steps) // 10)])
            out[tok] = [side * a, side * b, has, len({n for n, _ in found}), max((len(run) + 1 for _, run in found), default=0)]
    T.SLOPE_DATA.write_text(json.dumps({"note": "묶음이 줄마다 옆으로 가는 도트 (CC BY 4.0, DIARY_LICENSE.md). [걸음 이쪽 끝, 저쪽 끝, 나온 작품 수, 줄마다 이어 쓴 작품 수, 가장 길게 이은 줄 수]. 음수는 왼쪽 아래",
                                        "works": len(works), "groups": out}, ensure_ascii=False).replace('], "', '],\n"'),
                            encoding="utf-8", newline="\n")
    for t, v in out.items():
        print(t, v)


if __name__ == "__main__":
    main()
