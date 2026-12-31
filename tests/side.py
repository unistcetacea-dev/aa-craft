"""python tests/side.py A STEP B OTHER: how often each of two lines running side by side changes its step. A program of its own, so that tests/watch.py can ask for several pairs at the same time."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "aa-maker" / "scripts"))
import engine as E, seat as Z


def uneven(a, step, b, other):
    """how often each of two lines running side by side changes its step, over all distances that are hard to write"""
    out, bare = [0, 0], 0
    for gap in range(8, 34, 2):
        E.on_white(True)
        done = Z.Seat({r: [("none", 100 + step * r, a, "A"), ("none", 100 + E.width(a) + gap + other * r, b, "B")] for r in range(9)}).search(2)
        E.on_white(False)
        for i in (0, 1):
            xs = [done.X[r, i] for r in range(9)]
            d = [q - p for p, q in zip(xs, xs[1:])]
            out[i] += sum(p != q for p, q in zip(d, d[1:]))
            if (a, b)[i] == "|":
                bare += sum(v != 0 and not (done.thin[r, i] or done.thin[r + 1, i]) for r, v in enumerate(d))
    return out, bare


a, step, b, other = sys.argv[1:]
print(json.dumps(uneven(a, int(step), b, int(other))))
