"""다이어리에서 윤곽선을 이루는 조각을 모아 skills/aa-maker/resources/diary_lines.json 에 적는다.

    py -3 tests/make_diary_lines.py        (다이어리 글이 있는 컴퓨터에서만. tests/local.json)

조각은 빈칸으로 나뉜 글자 묶음이고, 두 작품 넘게 나온 것만 남긴다. 숫자는 나온 작품 수.
"""
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import regress as R  # noqa: E402

T = R.T
LINE_CHARS = set("|l/／＼_＿￣ー‐-=ﾆ二～~'‘’\"｀`´^⌒､、,，.｡。ノﾉイｲくﾚL＜＞<>()（）{}〔〕[]Iｯトrfiｨ√Vv∨∧八人乂彡冖厂┐┘└┌〈〉ヽ丶′ ")


def main():
    f, m = T.load_fonts()
    R.PER_SOURCE = 10 ** 6
    works = R.load_works(json.loads(R.LOCAL.read_text(encoding="utf-8"))["다이어리"])
    seen = collections.defaultdict(set)
    for i, w in enumerate(works):
        for ln in w:
            for wide in re.findall("[^ 　]+(?: [^ 　]+)*", ln):
                for s in {wide, *wide.split(" ")}:
                    s = s.strip(" .:")
                    if s and set(s) <= LINE_CHARS and T.str_width(f, s) <= 120 and T.is_cp932_and_crossfont_safe(f, m, s):
                        seen[s].add(i)
    keep = {s: len(v) for s, v in seen.items() if len(v) >= 2}
    out = T.LINE_DATA
    out.write_text(json.dumps({"note": "테라의 다이어리에서 윤곽선을 이루는 조각과 그것이 나온 작품 수 (CC BY 4.0, DIARY_LICENSE.md)",
                               "works": len(works), "pieces": dict(sorted(keep.items(), key=lambda p: (-p[1], p[0])))},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    print(len(works), "점,", len(keep), "조각,", out.stat().st_size, "바이트")


if __name__ == "__main__":
    main()
