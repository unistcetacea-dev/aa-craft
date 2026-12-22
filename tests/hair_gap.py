"""머리의 흐름을 재는 숫자를 다이어리와 견준다. 그림을 하나 끝낼 때마다 돌려서 다음에 고칠 곳을 고른다.

    py -3 tests/hair_gap.py [그림.txt ...]      (없으면 cases/ 의 그림 전부)

다이어리 글이 이 컴퓨터에 없으면(tests/local.json) 2026-12-22에 268점에서 잰 값을 쓴다.
숫자는 어디를 볼지 고르는 데만 쓴다. 숫자를 맞추려고 글자를 넣지 않는다(장부 X03).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import regress as R  # noqa: E402

T = R.T
NAMES = {"tips": "닫은 끝", "gentle": "완만한 묶음", "long": "4줄 넘는 선", "faint": "흐린 획 %", "soft": "세로획 앞 : %"}
DIARY = {"tips": (8, 17), "gentle": (6, 15), "long": (9, 16), "faint": (1, 5), "soft": (75, 100)}  # 가운데 절반


def measure(font, lines):
    text = "\n".join(lines)
    dots = re.findall(r"(?:^|(?<=[ 　]))([.:])[|l]", text, re.M)
    return {"tips": len(T.LOCK_TIP.findall(text)), "gentle": len(T.GENTLE_CURVE.findall(text)),
            "long": len(T.stroke_runs(font, lines)), "faint": round(100 * T.faint_share(lines)),
            "soft": round(100 * dots.count(":") / len(dots)) if dots else None}


def main():
    font, _ = T.load_fonts()
    usual, source = dict(DIARY), "저장된 값"
    if R.LOCAL.exists():
        spec = json.loads(R.LOCAL.read_text(encoding="utf-8")).get("다이어리")
        got = [measure(font, w) for w in R.load_works(spec)] if spec else []
        for k in usual if len(got) >= 20 else ():
            v = sorted(g[k] for g in got if g[k] is not None)
            usual[k] = (v[len(v) // 4], v[3 * len(v) // 4])
        source = f"다이어리 {len(got)}점" if len(got) >= 20 else source
    print(f"{'':32}" + "  ".join(NAMES.values()))
    print(f"{'보통 (' + source + ')':28}" + "  ".join(f"{a}~{b}".rjust(8) for a, b in usual.values()))
    for p in [Path(a) for a in sys.argv[1:]] or sorted(R.ROOT.glob("cases/*/stage1.txt")):
        m = measure(font, p.read_text(encoding="utf-8").splitlines())
        out = [NAMES[k] for k, (a, b) in usual.items() if m[k] is not None and not a <= m[k] <= b]
        print(f"{(p.parent.name if p.name == 'stage1.txt' else p.name)[:30]:32}" + "  ".join(str(v).rjust(8) for v in m.values()) + ("   볼 곳: " + ", ".join(out) if out else ""))


if __name__ == "__main__":
    main()
