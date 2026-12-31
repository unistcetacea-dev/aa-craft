"""Long shallow lines as a chain, a text in colour, two texts compared: the height goes one way, no character is changed, a lost stroke is named."""
import contextlib, io, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "aa-maker" / "scripts"))
import aa_tool as T, engine as E, flat as L, overlook as O, scene as S, sweep as V, watch as W
import numpy as np

ok = bad = 0
tmp = Path(tempfile.mkdtemp())


def check(name, good, what=""):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    if not good:
        print("FAIL", name, "|", str(what)[:700])


def tool(*words):
    out, old = io.StringIO(), sys.argv
    sys.argv = ["aa_tool.py", *map(str, words)]
    try:
        with contextlib.redirect_stdout(out):
            T.main()
    except SystemExit as e:
        out.write(str(e))
    finally:
        sys.argv = old
    return out.getvalue()


def page(pieces, n=24):
    rows = []
    for r in range(n):
        s = ""
        for _, x, t in sorted(p for p in pieces if p[0] == r):
            s += E.filling("none", x - E.width(s), not s) + t
        rows.append(s)
    return rows


def ground(line, got):
    """how far the drawn line stands from the read one, and the steps in height between its groups"""
    q, far, seam = np.array(line, float), [], []
    for r, x, t in got:
        w, xs, ys = V.ink(t)
        far.append(np.abs(np.interp(xs + x, q[:, 0], q[:, 1]) - (ys + r * E.ROW)).mean())
        if seam:
            seam[-1] = V.ends(t)[0] + r * E.ROW - seam[-1]
        seam.append(V.ends(t)[1] + r * E.ROW)
    return max(far), seam[:-1]


# chains
for name, lean in (("falls gently", .12), ("falls", .28), ("climbs", -.28), ("climbs gently", -.12), ("level", 0)):
    line = [(60 + k, 200 + lean * k) for k in range(0, 420, 4)]
    [(shallow, part)] = V.parts(line)
    got = V.lay(part)
    far, seam = ground(line, got)
    check(f"a line that {name} is laid in groups", shallow and got and sum(map(len, (t for _, _, t in got))) / len(got) > 2.2, got)
    check(f"{name}: it lies on the line", far < 6, (far, got))
    check(f"{name}: from end to end", got[0][1] <= 66 and got[-1][1] + E.width(got[-1][2]) >= 470, got)
    back = [v for v in seam if v * (lean or 1) < 0 and abs(v) > 5]
    check(f"{name}: its height does not turn back", len(back) <= 1, (seam, got))
    rows = page(got)
    check(f"{name}: no crease and no habit in it", not V.creased(rows) and not [s for s in W.text(rows, True) if s.startswith(("[CREASE]", "[HABIT]", "[MADE UP]", "[KNEE]", "[LAP]"))], W.text(rows, True))
    gaps = [y - x - E.width(t) for (r, x, t), (q, y, _) in zip(got, got[1:]) if r == q]
    check(f"{name}: the gaps inside a row are blanks", set(gaps) <= {5, 11} or min(gaps, default=12) >= 12, gaps)
held = {r: [(200, 260)] for r in range(24)}
got = V.lay(V.parts([(60 + k, 200 + .2 * k) for k in range(0, 420, 4)])[0][1], held)
check("what another thing holds stays free", got and all(x + E.width(t) <= 200 or x >= 260 for _, x, t in got), got)
got = V.parts([(100, 100), (160, 110), (190, 190), (260, 205)])
check("a steep stretch is cut out", [q[0] for q in got] == [True, False, True], [(a, b[0], b[-1]) for a, b in got])
line = "one=60,3 200,4.5 340,8"
said = tool("sweep", line, "two=60,9 300,8", "--out", tmp / "puts.txt")
puts = (tmp / "puts.txt").read_text(encoding="utf-8").strip().split("\n")
check("the command writes `put`s for the plan", len(puts) > 5 and all(re.fullmatch(r"put (one|two)_\d+ \d+ \d+ ~1 \S.*", p) for p in puts), said)
check("a point alone is refused", "from one point to another" in tool("sweep", "60,3"))
(tmp / "had.txt").write_text("\n".join(["　" * 12 + "|"] * 20), encoding="utf-8")
free = lambda t: not [m for m in re.finditer(r"put \S+ \d+ (\d+) ~1 (.*)", t) if int(m[1]) < 137 and int(m[1]) + E.width(m[2]) > 133]
check("strokes of a text keep their places", free(tool("sweep", "60,3 300,8", "--aa", tmp / "had.txt")))
check("unless they are to be replaced", not free(tool("sweep", "60,3 300,8", "--aa", tmp / "had.txt", "--off", "0-19 x 100-200")))

# the notice
crumpled = [(2 + 2 * k, 60 + 46 * k, "＼_") for k in range(5)] + [(3 + 2 * k, 86 + 46 * k, "''＼") for k in range(5)]
got = [s for s in W.text(page(crumpled), True) if s.startswith("[CREASE]")]
check("five creases are named, with their places", got and got[0].count("''＼") == 5 and "T sweep" in got[0], got)
check("three are not", not [s for s in W.text(page(crumpled[:3] + crumpled[5:8]), True) if s.startswith("[CREASE]")])
works = [f for f in (E.RES / "works").rglob("*.txt")]
loud = [f.name for f in works if len(V.creased(f.read_text(encoding="utf-8", errors="replace").split("\n"))) > V.MOST]
check("no finished work of the skill has so many", len(works) > 20 and not loud, (len(works), loud))
check("the groups of a chain are not called made up", all(L.whole(t) for t in ("_､‐''^~￣￣⌒"[:7], "⌒ﾆ=-", "-=ﾆ⌒")) and not L.whole("~''‐-_''"))

# two texts
old = page([(1, 40, "／￣＼"), (3, 60, "|"), (5, 80, ",ィ"), (6, 200, "＼＿＿")])
new = page([(1, 42, "／￣＼"), (3, 60, "|"), (6, 200, "＼＿＿"), (8, 300, "ﾉ")])
gone, come = O.strayed(old, new)
check("a stroke that is gone and one that is new are named, a small move is not", gone == [(5, 80, ",ィ")] and come == [(8, 300, "ﾉ")], (gone, come))
check("inside the box nothing is said", O.strayed(old, new, [(5, 8, 60, 320)]) == ([], []))
for name, t in (("old", old), ("new", new)):
    (tmp / f"{name}.txt").write_text("[aa]" + "\n".join(t) + "[/aa]", encoding="utf-8")
said = tool("same", "--old", tmp / "old.txt", "--new", tmp / "new.txt", "--but", "8 x 280-340")
check("the command says it", "gone: 1" in said and "R05 x 80 `,ィ`" in said and "new: 0" in said, said)
check("a box that cannot be read is refused", "12-18 x 330-480" in tool("same", "--old", tmp / "old.txt", "--new", tmp / "new.txt", "--but", "8,9"))

# colour
text = "　 ／￣￣＼\u2009二二二\n　|: : : :|二二\n\n　 ＼＿＿／ ::\u200a　二"
(tmp / "t.txt").write_text(text + "\n", encoding="utf-8")
(tmp / "a.txt").write_text("// the things\nsky #46c | \nhead #e40 #f90 | 0,0 90,0 90,4 0,4\nstars #fff only=二 | 100,0 400,1 // a box\n", encoding="utf-8")
said = tool("tint", "--text", tmp / "t.txt", "--areas", tmp / "a.txt", "--out", tmp / "c", "--base", "#ccc")
got = (tmp / "c.txt").read_text(encoding="utf-8")
check("letters and blanks are the same, to the thin ones", re.sub(r"\[/?(?:clr[^\]]*|aa|bld)\]", "", got) == text, got)
check("each thing has its colour", all(c in got for c in ("[clr #e40 #f90]", "[clr #46c #46c]", "[clr #fff #fff]")) and got.startswith("[aa][bld]"), got)
check("the print counts them", "head " in said and "sky " in said and "[TAG]" not in said and (tmp / "c.board.png").exists(), said)
check("a text that stands there is not written over", "--over" in tool("tint", "--text", tmp / "t.txt", "--areas", tmp / "a.txt", "--out", tmp / "c"))
check("nor is a coloured one coloured again", "colour tags already" in tool("tint", "--text", tmp / "c.txt", "--areas", tmp / "a.txt", "--out", tmp / "d"))
(tmp / "b.txt").write_text("sky 46c | 1,2\n", encoding="utf-8")
check("a line that says no colour is refused, with its number", "line 1" in tool("tint", "--text", tmp / "t.txt", "--areas", tmp / "b.txt", "--out", tmp / "e"))
(tmp / "b.txt").write_text("far #46c | 900,0 990,3\n", encoding="utf-8")
check("an area that holds nothing is named", "[COLOUR] `far`" in tool("tint", "--text", tmp / "t.txt", "--areas", tmp / "b.txt", "--out", tmp / "e"))
print(f"{ok} passed, {bad} failed")
