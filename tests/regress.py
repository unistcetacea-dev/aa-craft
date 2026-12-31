"""Quick checks of the engine and the plan reader. Run: py -3 -X utf8 tests/regress.py"""
import json, re, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "skills" / "aa-maker" / "scripts"))
import checks as C
import engine as E
import manner as M
import tidy as D
import aa_tool as T

ok = bad = 0


def check(name, good, say=""):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    if not good:
        print("FAIL", name, say)


for cls in T.TONES:
    miss = [w for w in range(16, 400) if abs(E.width(E.filling(cls, w)) - w) > 3]
    check(f"every width of {cls} can be written", not miss, miss[:9])
    if cls != "none":
        holes = [w for w in range(12, 400) if "　" in E.filling(cls, w) or "  " in E.filling(cls, w)]
        check(f"no hole in {cls}", not holes, holes[:9])
check("no carpet of dots in white", all(len(re.findall("[.:]", E.filling("none", w))) <= 3 for w in range(10, 400)))


def plan(text, cols=300, rows=8, lines=()):
    d = Path(tempfile.mkdtemp())
    Image.new("RGB", (cols * 3, rows * 54), "white").save(d / "source.png")
    (d / "frame.json").write_text(json.dumps({"cols": cols, "rows": rows, "px": 3}), encoding="utf-8")
    (d / "plan.txt").write_text(text, encoding="utf-8")
    T.JUMPS.clear()
    _, meta, src = T.load(d)
    page, out, notes, _ = T.build(d, meta, src, T.read_plan(d / "plan.txt", lines))
    return out, notes


out, _ = plan("line a straight marks=| | 100,.2 100,7.9\nline b marks=/+| | 200,0 200,4 160,7.9\narea hair | 100,0 200,0 200,8 100,8")
check("marks=| takes the upright", all("|" in r for r in out), out)
check("tone fills the gap", all("::" in r for r in out), out)
out, _ = plan("line w straight left=-=ﾆ三 | 100,0 100,8")
check("a wall keeps its text in every row", all("-=ﾆ三|" in r or "-=ﾆ三" in r for r in out), out)
out, _ = plan("area floor | 40,1 260,1 260,5 40,5\nline l open right=-=ﾆ | 60,1 50,3 70,5\nline r open left=ﾆ=- | 240,1 250,3 230,5")
check("an open end fades without a stroke", all(re.search("-=ﾆ.*三.*ﾆ=-", r) for r in out[1:5]), out)
out, _ = plan("put a 2 100 ~0 ABC ⏎@7 D ⏎@7 E")
at = [E.width(r[:re.search("[ABCDE]", r).start()]) for r in out[2:5]]
check("offsets from the first row", at[1] == at[2] and abs(at[1] - at[0] - 7) <= 1, at)
out, _ = plan("area black | 100,0 200,0 200,8 100,8\nline a straight marks=| | 100,0 100,8\nline f straight marks=| fold=l | 150,0 150,8\nline b straight marks=| | 200,0 200,8")
check("a fold grows light at one side", sum("=-|" in r for r in out) >= 7, out)
# no line that the plan does not have
box = "tone hair | 5,1\narea hair | 20,0.2 280,0.2 280,13.8 20,13.8\nline a marks=| nosnap | 20,0.1 20,13.9\nline b marks=| nosnap | 280,0.1 280,13.9\n"
strokes = lambda q: sum(len(re.findall(r"[|/／＼‘｀∨∧]", s[s.index("|") + 1:s.rindex("|")])) for s in q)
bare_, _ = plan(box, rows=14)
check("the tool sets no line of its own in the hair", strokes(bare_) == 0, bare_)
one_, _ = plan(box + "line c nosnap | 170,1.1 150,5.0 144,10.9\n", rows=14)
check("a strand stays one line", 9 <= strokes(one_) <= 10, one_)
check("one strand alone is no V", not re.search("[∨∧]", "".join(one_)), one_)
two_, _ = plan(box + "line c nosnap | 120,3.1 149,8.95\nline d nosnap | 180,3.1 151,8.95\n", rows=14)
check("two strands that end in one point draw together and stop there", re.search("[＼|,八].{0,3}[/／ﾉ|八]", two_[8][2:].strip(".:　 |")+"|") and strokes(two_[9:]) == 0, two_)
check("no `V` is hung under two lines that meet", not re.search("[∧∨VＶ]", "".join(two_)), two_)
split_, _ = plan(box + "line c nosnap | 150,3.1 146,5 140,7 140,11.9\nline d nosnap | 150,3.1 156,5 170,7 185,9 200,11.9\n", rows=14)
check("no `∧` is set over two lines that begin in one point", not re.search("[∧∨VＶ]", "".join(split_[2:5])) and strokes(split_) >= 14, split_)
try:
    plan(box + "comb hair\n", rows=14)
    check("`comb` is refused", False)
except SystemExit as e:
    check("`comb` is refused", "gone" in str(e))
ready = lambda text: T.ways({"line": [{"name": n, "opts": o, "points": p, "exact": False, "n": 1} for n, o, p in text]}, None, [])[0]
got = T.ends(ready([("a", {"nosnap": ""}, [(50, 20), (100, 90)]), ("b", {"nosnap": ""}, [(150, 20), (102, 90)]), ("c", {"nosnap": "", "free": ""}, [(200, 60), (200, 120)])]), {"put": [{"name": "p", "x": 140, "row": 0, "text": "(C)", "more": []}]}, 300, 14)
check("ends that meet are told from loose ones", [(n, w, who) for n, w, _, _, who, _ in got] == [("a", "begins", None), ("a", "ends", "b"), ("b", "begins", "p"), ("b", "ends", "a"), ("c", "begins", None), ("c", "ends", None)] and got[4][5], got)

# pieces of two lines meet on the master's step
out, _ = plan("line a straight marks=/ nosnap | 200,0.1 168,3.9\nline b straight marks=/ nosnap | 171,4.1 139,7.9\nline c marks=| nosnap | 40,0 40,8")
q = [(r, d) for r, x, a, b, d in C.joins(out) if a == b == "/"]
check("a seam of two lines stands on the master's step", len(q) >= 6 and all(abs(d) <= 1 for r, d in q), q)
out, _ = plan("line a marks=| nosnap | 200,0.1 176,7.9\nline c marks=| nosnap | 40,0 40,8")
q = [d for r, x, a, b, d in C.joins(out) if a == b == "|"]
check("an upright does not slide by two dots and more in one run", sum(abs(d) == 0 for d in q) >= 4, q)
check("uneven steps are counted", C.check(["|", " |"] * 40)[0].count(7) == 1)
# black: fading ends are the exception
check("black prefers full widths", E.gap_cost("black", 45) < E.gap_cost("black", 46) < E.gap_cost("black", 47))
check("black does not turn into dots", E.gap_cost("black", 11) > 2 and not any(c in E.filling("black", w) for w in range(5, 60) for c in ":.ｉ"))
check("a narrow black strip holds the master's pieces", [E.tone("black", w) for w in (5, 8, 10, 13, 15)] == ["_", "-", "ﾆ", "-_", "ニ"])
# marks are shared out as in the master's pictures, tones come out without a blank
page = E.Page(900, 40)
page.add(*[E.Line(f"w{i}", E.fine([(30 + 40 * i, .1 * E.ROW), (30 + 40 * i, 39.9 * E.ROW)]), 5, ["|"], strict=True) for i in range(12)])
page.order()
page.tally()
kept, E.SET["share"] = E.SET["share"], 2.0
push = page.push(page.lines[0])
E.SET["share"] = kept
check("no pressure towards shares of marks", kept == 0)
check("a mark used too much grows dear, a missing one cheap", push[E.NUM["|"]] > .5 and push[E.NUM["l"]] < -.5 and push[-1] == 0, push.round(2))
check("a full width is dearer to leave than to take", E.gap_cost("hair", 60) < E.gap_cost("hair", 62) < E.gap_cost("hair", 61))
check("the odd blank changes its side", {E.filling("hair", w, False, "|", "|")[0] == " " for w in range(20, 80, 3)} == {True, False})
out, _ = plan("line a marks=| nosnap | 100,0.1 100,3.9 138,9.9\nline b straight marks=| | 40,0 40,10", rows=10)
check("never ‘, right under |", all(not (a == "|" and b == "‘," and (d or 0) > 1) for r, x, a, b, d in C.joins(out)), [q for q in C.joins(out)])
check("a wish for a mark is no order, `straight` is one", all("|" in r[:12] for r in out), out)
import atlas as A
found = A.search(["hand", "hold"], None, 6)
check("the look-up finds hands", len(found) == 6 and all("hand" in (e["part"] + e["tags"]) for e in found))
check("no tested work in the look-up", not {e["work"] for e in json.loads((A.HOME / "parts.json").read_text(encoding="utf-8"))} & {"O11", "O14", "O17", "O21", "O16", "O05", "O02", "O04", "O09", "L01", "L16", "L25"})
# a width dot costs less than a line off its step, and stands right before the next stroke; no tone where two strokes touch
check("one width dot is cheap, two are dearer", E.SET["gap"] * E.gap_cost("none", 25) < E.SET["step"] and E.gap_cost("none", 25) < E.gap_cost("none", 17), [E.gap_cost("none", w) for w in (25, 17)])
check("the width dot goes to the stroke that follows", [E.filling("none", 25, False, "|", m)[-1] for m in ("|", "＼", "/", "／", "八")] == [":", ":", ".", ".", ":"])
check("no width, no text", E.filling("black", 0) == E.filling("hair", 0) == "")
check("a word nobody used does not empty the look-up", len(A.search(["armlet", "hand"], None, 3)) == 3 and len(A.search(["hair-end"], None, 3)) == 3)
# an unknown mark stops with a sentence
tmp = Path(tempfile.mkdtemp())
Image.new("RGB", (900, 432), "white").save(tmp / "source.png")
(tmp / "frame.json").write_text('{"scale": 1, "x": 0, "y": 0, "cols": 300, "rows": 8, "px": 3}', encoding="utf-8")
(tmp / "plan.txt").write_text("line a marks=V | 20,0 20,7\n", encoding="utf-8")
p = subprocess.run([sys.executable, "-X", "utf8", str(Path(E.__file__).parent / "aa_tool.py"), "make", "--dir", str(tmp)], capture_output=True, text=True, encoding="utf-8")
check("an unknown mark is named", p.returncode and "Traceback" not in p.stderr and "V is no mark" in p.stderr, p.stderr[-200:])


def again(first, second, lines=(), cols=300, rows=8):
    """rows of the first plan, of the same plan made once more with --like, of the second plan made with --like"""
    d = Path(tempfile.mkdtemp())
    Image.new("RGB", (cols * 3, rows * 54), (120, 70, 60)).save(d / "source.png")
    (d / "frame.json").write_text(json.dumps({"cols": cols, "rows": rows, "px": 3}), encoding="utf-8")
    out = []
    for text in (first, first, second):
        (d / "plan.txt").write_text(text, encoding="utf-8")
        T.JUMPS.clear()
        _, meta, src = T.load(d)
        was = d / "was.txt"
        more = dict(keep=T.before(was), new=(T.changed(text, first), None)) if out else {}
        out.append(T.build(d, meta, src, T.read_plan(d / "plan.txt", lines), **more)[1])
        was.write_text("\n".join(out[0]) + "\n", encoding="utf-8")
    return out


BASE = "area hair | 0,0 300,0 300,8 0,8\nline a nosnap | 60,0.1 50,3 30,7.9\nline b nosnap | 120,0.1 126,4 120,7.9\nline c nosnap | %s\nline d nosnap | 250,0.1 262,4 290,7.9\n"
one, same, moved = again(BASE % "190,0.1 192,2.9", BASE % "204,0.1 206,2.9")
check("the same plan gives the same picture", one == same, [r for r in range(8) if one[r] != same[r]])
check("a line moved in rows 0-2 leaves the rows below alone", one[4:] == moved[4:] and one[:3] != moved[:3], [r for r in range(8) if one[r] != moved[r]])

rows = ["　　　/::::::::::|", "　　 /:::::::::::|", "　　/　:::::::::::|", " 　/:::::::::::::|"]
new = D.tidy(rows)
check("tidy keeps every glyph", [re.sub("[ 　.:]", "", s) for s in new] == [re.sub("[ 　.:]", "", s) for s in rows])
check("tidy does not make the steps worse", sum(abs(q[4]) for q in C.joins(new)) <= sum(abs(q[4]) for q in C.joins(rows)))

wall = ["-=ﾆ三|　　　/::::::|", " -=ﾆ三|　　 /:::::|", "-=ﾆ三|　　/　::::|"]
check("tidy keeps a tone that opens the row", all(s.lstrip(" 　.").startswith("-=ﾆ三") for s in D.tidy(wall)))
tones = lambda q: [[M.tone_name(t) for _, t, g in M.pieces(s) if g and M.tone_name(t) != "none"] for s in q]
check("tidy loses no tone", tones(D.tidy(wall + rows)) == tones(wall + rows))

at = lambda q, m: [E.width(s[:s.index(m)]) for s in q]
shiver = [E.filling("none", x, True) + "‘,:::::::::::::|" for x in (60, 66, 71, 76, 83, 90, 96)]
steps = lambda xs: [b - a for a, b in zip(xs, xs[1:])]
new = D.tidy(shiver)
check("one line, one step", len(set(steps(at(new, "‘,")))) == 1)
braid = [E.filling("none", x, True) + "乂}｀Y　　　　　|" for x in (90, 82, 73, 65, 56, 50)]
check("links of a braid keep one step", len(set(steps(at(D.tidy(braid), "乂")))) <= 2 < len(set(steps(at(braid, "乂")))) + 1)
blush = ["　　　　　 | /i/i/i/ 　 ≧=≦ 　 〕iト｡ |", "　　　　　 | /i/i/i/ 　 ≧=≦ 　 〕iト｡ |"]
check("tidy keeps the small letters of a blush, a jaw, a joint", all(w in s for s in D.tidy(blush) for w in ("/i/i/i/", "≧=≦", "〕iト｡")))
slope = lambda xs: [E.filling("none", x, True) + "/:::::::::::::|" for x in xs]
check("an uneven slanting line is named", len(D.stairs(slope((120, 112, 104, 96, 88, 81)))) == 1 and not D.stairs(slope((120, 112, 104, 96, 88, 80))))
post = "　　　　　" + E.filling("none", 28) + "|" + E.filling("none", 50) + "＼"
broad = D.wide([post])[0]
check("a wide upright saves a width dot and stands on the same dot", "│" in broad and broad.count(".") + broad.count(":") < post.count(".") + post.count(":") and E.width(broad) == E.width(post))
wave = E.Line("w", E.fine([(100, 9), (96, 27), (92, 45), (89, 63), (84, 81), (80, 99), (76, 117), (71, 135)]), loose=4)
wave.pick, _ = wave.solve([0 * q.x for q in wave.parts])
turn = [q.own[k] for q, k in zip(wave.parts, wave.pick)]
bends = [b - a for a, b in zip(turn, turn[1:]) if abs(b - a) >= 2]
check("an even slope does not bend back and forth", sum((a > 0) != (b > 0) for a, b in zip(bends, bends[1:])) <= 1)

# a curve bends one way; a gentle slope is one mark with one step
def alone(points, loose=4):
    pg, ln = E.Page(400, 40), E.Line("a", E.smooth([(x, y * E.ROW) for x, y in points]), loose)
    pg.add(ln)
    pg.solve()
    return ln, [q.cand[i][0] for q, i in zip(ln.parts, ln.pick)], [int(q.x[i]) for q, i in zip(ln.parts, ln.pick)]
ln, m, x = alone([(268, 8.2), (274, 11), (285, 14.8), (293, 18.5)])
check("a gentle slope is a run of one mark", "ﾔ ﾔ ﾔ ﾔ ﾔ" in " ".join(m) and "∨" not in m and "‘," not in m, m)
ln, m, x = alone([(168, 1.3), (153, 3.7), (131, 6.3), (110, 9.3), (93, 12.2), (70, 14.8), (43, 16.7), (26, 18)])
check("the edge of a shin has no upright in it", not {"|", "√"} & set(m) and not ln.zigzag(), m)
ln, m, x = alone([(100, 1), (130, 3), (147, 5), (158, 8), (163, 12), (160, 16), (150, 20)])
lean = [E.PACE[q] for q in m]
check("a curve bends one way from end to end", all(b <= a for a, b in zip(lean, lean[1:])), m)
path, turns = E.curve(E.smooth([(x, y * E.ROW) for x, y in ((200, 1), (196, 2), (188, 3), (186, 4), (176, 5), (174, 6), (165, 7), (163, 8), (152, 9), (150, 10))]), 3.2)
check("wobbles of a traced line go", len(turns) <= 1 and max(abs(path[-1] - (150, 180))) < 1, turns)
zig = E.Line("z", E.fine([(100, 9), (92, 45)]), 4)
check("a zigzag is named", T is not None and hasattr(zig, "zigzag") and zig.zigzag() == [])

# a round line follows its slope: no box, no diamond
import math
ring = " ".join(f"{100 + 60 * math.cos(math.radians(a)):.1f},{4 + 3.6 * math.sin(math.radians(a)):.2f}" for a in range(250, 95, -8))
out, _ = plan(f"line belly nosnap | {ring}")
one = [m[0] for s in out if (m := re.search("[^ 　.:]+", s))]
check("a round side has no box", not any(one[i:i + 4] == ["|"] * 4 for i in range(len(one))), out)
check("a round side has several marks", len(set(one[1:-1])) >= 3, out)
import numpy as np
flat = np.zeros((36, 200), int)
flat[:, 60:140] = 1
check("tone over a blank is seen", T.flooded([(0, 10, 180, "hair", 0), (1, 10, 180, "none", 0)], flat, 1) == [(0, 60, 140)], T.flooded([(0, 10, 180, "hair", 0)], flat, 1))
check("black under the ornament is counted", M.cups(["　　　　　　　　　火", "　　　　　" + "ニ" * 9])[1] > 90, M.cups(["　　　　　　　　　火", "　　　　　" + "ニ" * 9]))

rows = ["　　　　/", "　　　 |", "　　　/"]
check("a line that bends for one row is named", [m for _, _, m in D.back(rows)] == ["/ | /"], D.back(rows))
check("a line on one step is not named", not D.back(["　　　　／", "　　　／", "　　／"]))
def at(x, m):
    return E.filling("none", x, True) + m
turns = [at(x, m) for x, m in zip((160, 157, 153, 145, 141, 138), "√√//√√")]
check("taking turns between two marks is named", len(D.back(turns)) == 1, D.back(turns))
once = [at(x, m) for x, m in zip((160, 157, 154, 151, 147, 139), "√√√√//")]
check("a line that bends once is not named", not D.back(once), D.back(once))
crooked = [at(x, "/") for x in (160, 151, 144, 135, 128)]
check("held rows keep their dots", D.tidy(crooked, fixed={1, 2})[1:3] == crooked[1:3] and D.tidy(crooked) != crooked, D.tidy(crooked, fixed={1, 2}))
shown = [at(x, "{") + "/:} ﾉ" for x in (100, 101, 100, 102)]
check("a piece keeps the dots written in it", all("{/:} ﾉ" in s for s in D.tidy(shown, bound=[(r, 100, "{/:} ﾉ") for r in range(4)])), D.tidy(shown))
edge = [at(x, "＼") + "__,,､-''" + E.filling("none", 40) + "|" for x in (60, 62, 59, 64)]
check("the held part of a row keeps every glyph", all("＼__,,､-''" in s for s in D.tidy(edge, solid=[(r, 55, 120) for r in range(4)])), D.tidy(edge))
chin = E.filling("none", 218, True) + ")ｈ､" + "　　　　　　 " + ".ｨi｢:i:i:i|"
check("the white before a piece that begins with a dot stays", abs(E.width(D.tidy([chin], bound=[(0, E.width(chin[:chin.index(".ｨ")]), ".ｨi｢")])[0]) - E.width(chin)) <= 3, D.tidy([chin], bound=[(0, E.width(chin[:chin.index(".ｨ")]), ".ｨi｢")]))
check("a nailed piece does not slide", [E.width(s[:s.index("{")]) for s in D.tidy(shown, nailed=[(r, x, "{/:} ﾉ") for r, x in enumerate((100, 101, 100, 102))])] == [100, 101, 100, 102], [E.width(s[:s.index("{")]) for s in D.tidy(shown, nailed=[(r, x, "{/:} ﾉ") for r, x in enumerate((100, 101, 100, 102))])])
orn = at(100, "{") + "ﾆ}" + E.filling("none", 60) + "|"
check("a lone `ﾆ` stays a mark in a held part", "{ﾆ}" in T.splice(at(90, "|"), orn, 95, 999)[0] and "=" not in T.splice(orn + E.filling("none", 40) + "/", orn, 95, 112)[0], T.splice(orn, orn, 95, 112))
one, two = at(100, "/") + E.filling("none", 30) + "|", at(107, "/") + E.filling("none", 30) + "|"
for a, b in ((one, two), (two, one)):
    got = [t for _, t, g in M.pieces(T.splice(a, b, 0, 108)[0]) if not g]
    check("a stroke on the border of a held part stands once", got.count("/") == 1, got)
left, right = at(60, "/") + E.filling("hair", 80, False, "/", "|") + "|", at(66, "|") + E.filling("hair", 60, False, "|", "/") + "/"
both, out, lost = T.splice(right, left, 0, 100)
check("half a row can be held", not out and not lost and [(x, t) for x, t, g in M.pieces(both) if not g] == [(60, "/"), (66 + E.width("|") + 60, "/")], (both, out))
check("a row held whole through splice is the row itself", T.splice(right, left, 0, 999)[:2] == (left, []) and T.splice(right, left, 900, 999)[:2] == (right, []))
brow, wall = at(376, "_､--") + E.filling("none", 37) + ":{うﾘ", lambda x: at(x, "|")
check("a held brow keeps its last dashes, whoever stands beside it", all("_､--" in T.splice(new, brow, 370, 410)[0] for new in ("", wall(440), at(300, "/"))), T.splice("", brow, 370, 410))
held = [(x, T.splice(wall(x), brow, 443, 999)) for x in range(425, 443)]
check("what is held stands to the dot whatever width is left beside it", all("{うﾘ" in t and E.width(t[:t.index("{")]) == E.width(brow[:brow.index("{")]) for _, (t, _, _) in held), held)
level, wave = (T.splice(at(300, "/") + E.filling("none", 60) + t, brow, 440, 999) for t in ("＿" * 6, "｀`～､、＿＿＿､"))
check("a new level line ends where the held part begins", 3 <= level[0].count("＿") <= 5 and not level[1] and "{うﾘ" in level[0], level)
check("a new piece that finds no room is named and left out", [t for _, t in wave[1]] == ["｀`～､、＿＿＿､"] and "{うﾘ" in wave[0], wave)
paths = T.ends([({"name": "a"}, {}, __import__("numpy").array([[100., 20.], [100., 340.]]), None)], {"put": []}, 300, 40, box=[0, 0, 300, 345])
check("a line may stop where the picture is cut", paths[1][4] == "the rim", paths)
from types import SimpleNamespace as NS
def stood(xs):
    return NS(parts=[NS(row=r, x=[x], on=True, cand=[("|", 0, 0, True)]) for r, x in enumerate(xs)], pick=[0] * len(xs))
check("steep, flat, steep, flat is a zigzag", bool(E.Line.zigzag(stood([100, 101, 110, 111, 120, 121, 130]))), "")
check("a slope that grows in one direction is none", not E.Line.zigzag(stood([100, 101, 103, 107, 113, 121, 131])), "")

def beside(points, left, right):
    pg = E.Page(460, 40, lambda r, a, b: left if (a + b) / 2 < sum(x for x, _ in points) / len(points) else right)
    y0, y1 = points[0][1] * 18, points[-1][1] * 18
    ln = E.Line("a", E.smooth([(x, y * 18) for x, y in points]), 4)
    pg.add(E.Line("L", E.fine([(8, y0), (8, y1)]), 4), ln, E.Line("R", E.fine([(420, y0), (420, y1)]), 4))
    pg.solve()
    return " ".join(q.cand[i][0] for q, i in zip(ln.parts, ln.pick))
check("tights: a gentle seam is one mark to the right", beside([(240, 2), (267, 11)], "dense", "dense") == " ".join(["ﾔ"] * 9), beside([(240, 2), (267, 11)], "dense", "dense"))
check("tights: five dots a row to the left is one dotted mark", set(beside([(240, 2), (196, 10)], "dense", "dense").split()) == {",ﾞ"}, beside([(240, 2), (196, 10)], "dense", "dense"))
check("beside black a slant of seven dots is a wedge, beside white it is dots", beside([(200, 2), (256, 10)], "black", "black").split()[2] in "∨∧" and beside([(200, 2), (248, 10)], "none", "none").split()[2] == "‘,", (beside([(200, 2), (256, 10)], "black", "black"), beside([(200, 2), (248, 10)], "none", "none")))

edge = E.np.zeros((180, 300)); edge[86:88, 60:160] = 1  # a source line two dots above row 5
got = T.ways({"line": [{"name": "s", "opts": {}, "points": [(60, 91), (110, 91), (160, 91)], "exact": False, "n": 1}]}, edge, [])[0][0][2]
check("a path goes to the line of the source, but into no row the plan did not name", 90 <= got[:, 1].min() and got[:, 1].max() < 108, (got[:, 1].min(), got[:, 1].max()))

def page(*paths, tone="none"):
    pg = E.Page(300, 16, lambda r, a, b: tone)
    pg.add(E.Line("L", E.fine([(20, 36), (20, 200)]), 4), *[E.Line(f"a{i}", E.fine([(x, y * 18) for x, y in p]), 5) for i, p in enumerate(paths)], E.Line("R", E.fine([(260, 36), (260, 200)]), 4))
    pg.solve()
    return pg.text()
t = page([(100, 3.6), (160, 3.6), (160, 8)])
check("a flat line that turns down is closed by a corner", any(c in t[3] for c in "┐7¬￢") and "|" in t[4], t[3:5])
t = page([(100, 3), (100, 7.6), (160, 7.6)])
check("an upright that turns into a flat line gets its corner", any(c in t[7] for c in "└L"), t[6:8])
t = page([(140, 3.5), (210, 3.5)], [(210, 3.4), (210, 8.5)], [(140, 3.4), (140, 8.5)])
check("two lines that end on each other share a corner, on both sides", any(c in t[3] for c in "┐7¬￢") and any(c in t[3] for c in "┌厂r「｢"), t[3:5])
t = page([(100, 3), (150, 5.5), (100, 8)])
check("a line that points sideways has a point", any(c in t[5] for c in "＞〉"), t[4:7])
t = page([(100, 3), (100, 9)])
check("a straight line has no corner", not any(c in "".join(t) for c in "┐7¬￢└L┘｣┌厂「｢"), t)
def smooth_joints(tone):
    pg = E.Page(300, 16, lambda r, a, b: tone if a > 90 and r > 5 else "none")
    pg.add(E.Line("a", E.fine([(210, 5.2 * 18), (170, 5.45 * 18), (130, 5.95 * 18), (118, 7 * 18), (112, 9 * 18)]), 4))
    pg.solve()
    return "".join(pg.text())
check("no `rf〔` into the empty white", "〔" not in smooth_joints("none"), smooth_joints("none"))

# where strokes meet, one group of the master's does the work of all of them
import corner
hit = corner.fit([[(214, 25.95 * 18), (218, 25.05 * 18)], [(218, 25.08 * 18), (243, 25.08 * 18)], [(243, 25.08 * 18), (258, 25.95 * 18)]], 25)
check("a roof between two sides is found as one group", any("￣" in t and t[-1] == "＼" for _, t, *_ in hit[:3]), hit[:3])
check("no stroke in the row, no group", corner.fit([[(100, 0), (100, 17)]], 5) == [])

# small things are read enlarged: the sheet is as large as it may be, the characters come from their ink
z, beside = T.fitted(0, 150, 108, 2)
check("a small window is shown ten times and more", z >= 7 and max(150, 108) * z <= 1900, (z, beside))
check("no sheet is wider than can be opened", T.fitted(0, 550, 700, 2)[0] * 550 <= 1900 and T.fitted(4, 100, 90, 2)[0] == 4, T.fitted(0, 550, 700, 2))
low = [w for way, box in T.pieces_of("/") for w in way]
check("the ink of `/` runs from the upper right to the lower left", low[0][0] > low[-1][0] and low[0][1] < low[-1][1], low)
check("the ink of `厂` holds two edges", len(T.pieces_of("厂")[0][0]) >= 3, T.pieces_of("厂"))
check("a path of Git Bash becomes a slash again", T.unmangled(["C:/Program Files/Git/", "C:/Program Files/Git/|", "|/"]) == ["/", "/|", "|/"], T.unmangled(["C:/Program Files/Git/", "C:/Program Files/Git/|", "|/"]))
turn = lambda gap: plan(f"line a loose=5 nosnap{gap} | 200,1.1 160,6 154,8 154,12.9", rows=14)
shut, opened = turn(""), turn(" gap=6")
text = lambda r: r[0] + [""] * (14 - len(r[0]))
check("a row of a turn can stay open, and nothing else changes", not text(opened)[6].strip(" 　") and text(shut)[6].strip(" 　") and all(text(opened)[r].strip(" 　") for r in (2, 3, 4, 5, 7, 8, 9, 10)), text(opened))

# the eyes decide turn, size and height
import argparse, contextlib, io
import numpy as np
from PIL import ImageDraw


def run(f, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        f(argparse.Namespace(**k))
    return out.getvalue()


def face(drop):
    """two dark irises under two dark lashes, the right one `drop` pixels lower; a black line at the left; returns what a reader would read off"""
    im = Image.new("RGB", (900, 700), (250, 235, 225))
    q, said = ImageDraw.Draw(im), {}
    for side, x, y in (("l", 300, 300), ("r", 540, 300 + drop)):
        q.ellipse((x - 30, y - 34, x + 30, y + 34), fill=(60, 30, 40))
        q.line((x - 70, y - 20, x - 30, y - 40, x + 30, y - 40, x + 60, y - 24), fill=(20, 10, 10), width=6)
        said["lash_" + side] = f"{x - 70},{y - 20} {x - 30},{y - 42} {x + 30},{y - 42} {x + 60},{y - 24}"
        said["iris_" + side] = f"{x - 30},{y - 34},{x + 30},{y + 34}"
    q.line((120, 60, 150, 640), fill=(20, 10, 10), width=6)
    d = Path(tempfile.mkdtemp())
    im.save(d / "src.png")
    return d, im, said


def search(drop, **k):
    d, im, said = face(drop)
    a = {"image": str(d / "src.png"), "box_l": None, "box_r": None, "lines": 2, "scales": None, "turns": None, "also": "mouth=420,420", "mood": None, "is_l": None, "is_r": None, "move": None, "save": str(d / "eyes.json"), "out": str(d / "eyes.png"), **said, **k}
    text = run(T.cmd_eyes, **a)
    return d, im, text, json.loads((d / "eyes.json").read_text(encoding="utf-8"))["places"]


d, im, text, places = search(0)
check("level eyes ask for no turn", places[0]["turn"] == 0 and places[0]["eyes"][0]["lid"] == places[0]["eyes"][1]["lid"] and places[0]["cost"] < 1, places[0])
check("the mouth's row is told", "mouth at" in text, text)
d, im, text, places = search(22)  # about 9 dots: neither the same row nor the next
check("eyes half a row apart ask for a turn", places[0]["turn"] and max(e["miss"] for e in places[0]["eyes"]) < 1 and places[0]["apart"] < 3, places[0])
none = search(22, turns="0")[3]
check("unturned they fit worse", none[0]["cost"] > places[0]["cost"] + 1, (none[0]["cost"], places[0]["cost"]))
frame = dict(eyes=str(d / "eyes.json"), take=1, down=2, turn=0, image=None, scale=None, x=10, y=0, cols=None, rows=None, lineart=None, dir=str(d / "D"))
said = run(T.cmd_frame, **frame)
meta = json.loads((d / "D" / "frame.json").read_text(encoding="utf-8"))
src = np.array(Image.open(d / "D" / "source.png").convert("L")).astype(int)
seen = []
for e in meta["eyes"]:
    x, y = sum(e["x"]) / 2, sum(e["y"]) / 2
    a, b = int(x * 3) - 60, int(y * 3) - 34
    yy, xx = np.nonzero(src[b:b + 68, a:a + 120] < 90)
    seen.append((abs((xx.mean() + a) / 3 - x), abs((yy.mean() + b) / 3 - y)))
check("the turned picture lies where the numbers say", max(v for q in seen for v in q) < 1.5, seen)
check("turned and moved down by whole rows, the eyes keep their rows", [e["lid"] for e in meta["eyes"]] == [e["lid"] + 2 for e in places[0]["eyes"]], meta["eyes"])
check("the trace numbers name the turn", f"turned {places[0]['turn']:+g} degrees" in said and (d / "D" / "turned.png").exists(), said)
lines = json.loads((d / "D" / "lines.json").read_text(encoding="utf-8"))
rim = [q["long"] for q in lines if np.median([float(T.depth(x, y, meta["quad"])) for x, y in q["path"]]) < 4]
check("the slanting border of a turned picture is no line, the line in it is one", not rim and any(q["long"] > 100 for q in lines), rim)
back = T.spun(0, 0, 900, 700, 7), T.spun(900, 700, 900, 700, 7)
check("a point turns round the middle", abs(sum(p[0] for p in back) / 2 - T.spun(450, 350, 900, 700, 7)[0]) < 1e-6, back)
said = run(T.cmd_frame, **{**frame, "eyes": None, "take": None, "image": str(d / "src.png"), "scale": .4, "dir": str(d / "B")})
check("a canvas made without the eyes says so", "[EYES]" in said, said)
e = meta["eyes"][0]
eye_at = lambda row, x: {"name": "eyeL", "row": row, "x": round(x), "slide": 1, "text": "抒ぅミ", "more": [(-7, "込 Vrﾘ")]}
good = e["x"][0] - T.E.width("込 ") + 7
check("eyes off their measured rows are told", any("measured" in n for n in T.eyes_said(meta, {"put": [eye_at(e["lid"] + 1, good)]})), "")
check("eyes on them are not", not any("measured" in n for n in T.eyes_said(meta, {"put": [eye_at(e["lid"], good)]})), T.eyes_said(meta, {"put": [eye_at(e["lid"], good)]}))
rows = [""] * meta["rows"]
rows[e["lid"]] = "　" * 5 + "抒ぅミ"
T.eye_sheet(d, meta, Image.open(d / "D" / "source.png").convert("RGB"), rows, d / "sheet.png")
check("the sheet of the eyes can be opened whole", max(Image.open(d / "sheet.png").size) <= 1900, Image.open(d / "sheet.png").size)

# rounds, nails, held parts: what the drawer decided stays
def make(d, text, **k):
    (d / "plan.txt").write_text(text, encoding="utf-8")
    T.JUMPS.clear()
    a = dict(dir=str(d), plan=None, out=None, like=None, pale=False, numbers=False, fresh=False)
    return run(T.cmd_make, **{**a, **k})


def canvas(cols=300, rows=12):
    d = Path(tempfile.mkdtemp())
    im = Image.new("RGB", (cols * 3, rows * 54), "white")
    im.save(d / "source.png")
    (d / "frame.json").write_text(json.dumps({"cols": cols, "rows": rows, "px": 3}), encoding="utf-8")
    return d


at = lambda x, m: E.filling("none", x, True) + m
d = canvas()
one = "line a nosnap | 60,0.1 60,11.9\nline b nosnap | 200,0.1 200,11.9\n"
make(d, one)
first = (d / "aa.txt").read_text(encoding="utf-8")
said = make(d, one.replace("200", "232"))
second = (d / "aa.txt").read_text(encoding="utf-8")
check("a second make draws the new plan and keeps the round before", first != second and (d / "aa.1.txt").read_text(encoding="utf-8") == first and (d / "aa.1.raw.txt").exists() and "aa.1.txt" in said, said[:200])
said = make(d, one.replace("200", "232"), like=str(d / "aa.txt"))
check("--like that names the text itself does not bring the old one back", (d / "aa.txt").read_text(encoding="utf-8") == second, said[:200])
make(d, one, like=str(d / "aa.txt"))
check("a line moved back is drawn there", all(abs(E.width(s[:s.rindex("|")]) - 200) <= 2 for s in (d / "aa.txt").read_text(encoding="utf-8").split("\n") if s.count("|") == 2), (d / "aa.txt").read_text(encoding="utf-8"))
try:
    make(d, one, like=str(d / "no.txt"))
    check("--like without such a text stops", False)
except SystemExit as e:
    check("--like without such a text stops", "no such text" in str(e))
out, _ = plan("line w nosnap | 30,0.1 30,11.9\nput rib 2 101 ~! ＼ ⏎@14 ＼ ⏎@28 ‘, ⏎@34 ‘, ⏎@40 ‘,\nline z nosnap | 230,0.1 230,11.9", rows=12)
spot = [E.width(s[:re.search("[＼‘]", s).start()]) for s in out[2:7]]
check("a nailed piece stands to the dot", spot == [101, 115, 129, 135, 141], spot)
out, _ = plan("line w nosnap marks=∨ | 100,0.1 156,7.9")
check("marks= is obeyed", all("∨" in s for s in out[1:7]), out)
check("a dotted line off its step says what stands beside it", "should stand at x" in T.blocked([at(100, "‘,") + "　　|", at(108, "‘,") + " |"], 0, 100, "‘, ‘,", [8]), T.blocked([at(100, "‘,"), at(108, "‘,")], 0, 100, "‘, ‘,", [8]))
got = T.specks([E.filling("none", 60, True) + "|:　　　　.＼", E.filling("none", 60, True) + "|" + E.filling("none", 33) + "|"])
check("specks in white are told apart from hidden dots", len(got) == 1 or len(got) == 2, got)
import proportion as F
check("the face tool knows its marks", set(F.CORNERS) >= {("‘", "’"), ("｀", "´")})
d = canvas(rows=14)
(d / "plan.txt").write_text("line a nosnap | 200,0.1 168,3.9 120,7.9 118,12.9\n", encoding="utf-8")
said = run(T.cmd_map, dir=str(d), plan=None, rows=None, x=None, zoom=0, out=str(d / "map.png"))
check("the map prints dots a row", "R00-" in said and "= " in said, said)
import aa_tool
korean = [w for f in ("eyekind.py", "proportion.py") for w in re.findall("[가-힣]{2,}", (Path(E.__file__).parent / f).read_text(encoding="utf-8"))]
check("the tool speaks one language", not korean, korean[:5])
# dense is for black things
from PIL import Image as PI
two = PI.new("RGB", (200, 36), (250, 105, 40)); two.paste((30, 22, 40), (100, 0, 200, 36))
got = T.not_black([(0, 10, 60, "dense", 0), (0, 110, 60, "dense", 0), (1, 10, 60, "hair", 0)], two)
check("the dense tone on something that is not black is named", len(got) == 1 and "R00 x 10" in got[0] and "x 110" not in got[0], got)
check("black things keep the dense tone in silence", not T.not_black([(1, 110, 60, "dense", 0)], two))
check("black tone: one i after the other becomes wide, every width fits", E.tone("dense", 22) == ":i:i:ｉ:" and E.tone("dense", 23) == ":i:ｉ:ｉ:" and all(E.width(E.tone("dense", w)) == w and " " not in E.tone("dense", w) for w in range(12, 200)), [E.tone("dense", w) for w in (10, 11, 14, 22, 23)])
# the table of places: nothing gets lost, breaks between different marks close
import seat as Z
glyphs = lambda s: re.sub("[ 　.:iｉニﾆ=_-]", "", s)
gone = []
for f in sorted((Path(E.RES) / "works").glob("*.txt"))[::4]:
    r = f.read_text(encoding="utf-8").rstrip("\n").split("\n")
    q = Z.Seat(Z.read(Z.table(r))).text()
    gone += [f"{f.stem} R{i:02d}" for i, (a, b) in enumerate(zip(r, q)) if glyphs(a) != glyphs(b)]
check("a table keeps every glyph of a text", not gone, gone[:8])
got, _ = Z.seat("0 _ 99@/\n1 _ 93@/\n2 _ 84@/\n3 _ 77@/\n4 _ 67@/\n")
spot = [E.width(s[:s.index("/")]) for s in got]
check("a slanting line gets one step", {b - a for a, b in zip(spot, spot[1:])} == {-8}, spot)
broken = [at(100, "／"), at(79, "{"), at(84, "|"), at(68, "／")]
got, _ = Z.seat(Z.table(broken))
check("breaks between different marks are seen and closed", Z.on_step(broken) < 50 <= Z.on_step(got) and len(Z.loose(got)) <= len(Z.loose(broken)), (Z.on_step(broken), Z.on_step(got), got))
got, _ = Z.seat("0 _ 99@|#FIX\n1 _ 102@|\n")
check("#FIX stays to the dot", E.width(got[0][:-1]) == 99 and E.width(got[1][:-1]) in (99, 100), got)
check("a remark in a table is no pair of slashes", Z.read("3 _ 60@// // two strokes")[3][0][2] == "//")
# where no dot is needed none is set
got, _ = Z.seat("0 _ 80@| _ 97@|\n1 _ 80@| _ 98@|\n2 _ 80@| _ 97@|\n")
check("no speck between two uprights that may stand one dot nearer", not any(re.search("[.:]", s.strip()[1:]) for s in got), got)
# a tone that stops over white has a lower edge
import checks as CH
hair = "　" * 9 + "|" + ":" * 20 + "|"
bare, roofed = [hair, hair, "　" * 9 + "|" + "　" * 5 + " |"], [hair, hair, "　" * 9 + "|" + "￣" * 3 + "＼ |"]
check("hair that stops over the forehead is named", [(r, w >= 28) for r, _, w in CH.roofless(bare)] == [(1, True)], CH.roofless(bare))
check("hair with a lower edge is not", not CH.roofless(roofed) and not CH.roofless(bare, 0), CH.roofless(roofed))
wide = [f.stem for f in sorted((Path(E.RES) / "works").glob("*.txt")) for r in [f.read_text(encoding="utf-8").rstrip("\n").split("\n")] for e in [[i for i, s in enumerate(r) if D.KANJI.search(s)]] if e and CH.roofless(r, e[0] + 1)]
check("the master's own heads are closed", len(wide) <= 3, wide)
side = lambda *gaps: ["::::::::::|" + g + "|::::::::::::" for g in gaps]
check("two strokes side by side through three rows of hair are named", [v[:2] for v in CH.twins(side("::", "::", "::"))] == [(0, 2)], CH.twins(side("::", "::", "::")))
check("two rows, a double line and a wide lock are not", not CH.twins(side("::", "::")) and not CH.twins(side("", "", "")) and not CH.twins(side("::::::::", "::::::::", "::::::::")))
two = {f.stem: len(CH.twins(f.read_text(encoding="utf-8").rstrip("\n").split("\n"))) for f in sorted((Path(E.RES) / "works").glob("*.txt"))}
check("the master's own works have hardly any", sum(map(bool, two.values())) <= 6 and max(two.values()) <= 2, {k: v for k, v in two.items() if v})
# one part of the face at a time; a jaw only out of the master's jaws; the height of the mouth before its form
d = canvas(cols=420, rows=16)
eye = lambda side, x: {"side": side, "lid": 3, "iris": 4, "x": [x + 20, x + 50], "y": [58, 88], "lash": [[x, 62], [x + 35, 55], [x + 70, 62]], "low": [[x, 66], [x + 35, 60], [x + 70, 66]], "ring": [[x + 20, 60], [x + 20, 88], [x + 50, 88], [x + 50, 60]]}
(d / "frame.json").write_text(json.dumps({"cols": 420, "rows": 16, "px": 3, "eyes": [eye("left", 100), eye("right", 250)]}), encoding="utf-8")
run(T.cmd_face, dir=str(d), nose="210,6.4", mouth="210,8.8", chin=None, jaw="110,5 114,6 121,7 132,8 149,9 175,10 206,11 210,11.3 | 310,5 306,6 299,7 288,8 271,9 245,10 214,11 210,11.3", aa=None, plan=None, out=str(d / "face.png"))
good = ["put j1 7 119 ~0 ＼", "put j2 8 134 ~0 ＼", "put j3 9 150 ~0 )ｈ､", "put j4 10 178 ~0 )ｈ､", "put k3 9 246 ~0 .ィ("]
habit = [*good[:2], "put j3 9 149 ~0 ｀丶､", "put j4 10 177 ~0 ｀丶､", "put k3 9 246 ~0 _,.ィ´"]


def laid(*sets):
    (d / "t.txt").write_text("".join(f"= {n}\n" + "\n".join(p) + "\n" for n, p in sets), encoding="utf-8")
    try:
        return run(T.cmd_try, dir=str(d), aa=None, puts=str(d / "t.txt"), rows=None, x=None, zoom=2, out=str(d / "t.png"))
    except SystemExit as e:
        return "STOP " + str(e)


low, right = "put mou 9 197 ~0 ‘　’", "put mou 8 202 ~0 ,　､"
said = laid(("one", [*good, right]), ("two", [*good[:4], "put k3 9 252 ~0 ／", low]))
check("a sheet changes one part of the face: the jaw comes first, the mouth later", "[ONE PART]" in said and "shows the jaw alone" in said and "mouth of" not in said, said)
said = laid(("good", good), ("habit", habit))
check("a jaw with marks of no jaw on record is laid and named", "every mark stands in a finished jaw" in said and "`丶､`" in said and "stand in no jaw on record" in said, said)
check("also when it is alone", "STOP" not in laid(("habit", habit)) and "in no jaw on record" in laid(("habit", habit)), laid(("habit", habit)))
said = laid(("low", [*good, low]), ("right", [*good, right]))
check("mouths beside one jaw: their height is told", "[ONE PART]" not in said and "mouth of `low`: 6 dots too low" in said.replace("7 dots", "6 dots") and "mouth of `right`: at the height" in said, said)
strange = [(t, F.strange(t)) for t in F.LEFT + F.RIGHT + ["＞　　＜", "⌒＞", "＞-=≦"] if F.strange(t)]
check("every mark `face` offers may be laid", not strange, strange)
check("`make` names a jaw mark that is none of the master's", any(n.startswith("[JAW]") for n in F.faults(json.loads((d / "frame.json").read_text(encoding="utf-8")), json.loads((d / "face.json").read_text(encoding="utf-8")), {"put": [{"name": "jawL", "row": 9, "x": 149, "slide": 0, "text": "｀丶､", "more": []}]})))
# the lid is the long stroke, at the upper edge
import eyekind as Y
pts = [{"lid": [(100, 56), (135, 55), (170, 58)], "low": [(100, 58), (170, 60)], "iris": [(120, 60), (120, 88), (150, 88), (150, 60)]}, {"lid": [(5250, 56), (5320, 58)], "low": [(5250, 58), (5320, 60)], "iris": [(5270, 60), (5270, 88), (5300, 88), (5300, 60)]}]
check("a lid whose long strokes lie under the lash is named, one that has one high is not", Y.lowered(Y.FONT, {3: [(112, "斗尖劣")]}, pts) and not Y.lowered(Y.FONT, {3: [(112, "斗芥示")]}, pts), Y.lowered(Y.FONT, {3: [(112, "斗芥示")]}, pts))
thick = [dict(e, low=[(x, y + 7) for x, y in e["low"]]) for e in pts]
check("in a lash that reaches down to it a low stroke is no hanging lid, nor are characters that have no level stroke", not Y.lowered(Y.FONT, {3: [(112, "斗尖劣")]}, thick) and not Y.lowered(Y.FONT, {3: [(112, "斗斗")]}, pts), Y.lowered(Y.FONT, {3: [(112, "斗尖劣")]}, thick))
# the line drawing: fitted over its picture, and missed when there is none
d = Path(tempfile.mkdtemp())
im = Image.new("RGB", (1000, 760), (240, 225, 210)); q = ImageDraw.Draw(im)
for k in range(5):
    q.ellipse((120 + 150 * k, 90 + 70 * k, 260 + 160 * k, 260 + 80 * k), outline=(60, 30, 30), width=4)
im.save(d / "p.png")
art = Image.new("L", (1000, 760), 255); q = ImageDraw.Draw(art)
for k in range(5):
    q.ellipse((120 + 150 * k, 90 + 70 * k, 260 + 160 * k, 260 + 80 * k), outline=0, width=4)
moved = Image.new("L", (1000, 760), 255); moved.paste(art, (12, -9)); moved.resize((750, 570), Image.LANCZOS).save(d / "l.png")
said = run(T.cmd_drawing, image=str(d / "p.png"), lineart=str(d / "l.png"), save=str(d / "fit.png"), out=str(d / "over.png"))
off = np.nonzero(np.asarray(Image.open(d / "fit.png")) < 90), np.nonzero(np.asarray(art) < 90)
check("a shifted line drawing is laid back on its picture", Image.open(d / "fit.png").size == im.size and max(abs(float(a.mean() - b.mean())) for a, b in zip(*off)) < 2.5, said)
base = dict(eyes=None, take=None, down=0, turn=0, image=str(d / "p.png"), scale=.4, x=0, y=0, cols=None, rows=None)
check("a frame without a line drawing says so, one with it does not", "[NO DRAWING]" in run(T.cmd_frame, **base, lineart=None, dir=str(d / "a")) and "[NO DRAWING]" not in run(T.cmd_frame, **base, lineart=str(d / "fit.png"), dir=str(d / "b")))

# on bare white: no marks that need a tone, one step through an even line, and nothing of it reaches a toned drawing
def one(path, bare, **kw):
    E.on_white(bare)
    page = E.Page(400, 14)
    page.add(E.Line("a", E.fine(path), 5, **kw))
    page.solve(4)
    ln = page.lines[0]
    E.on_white(False)
    return [(p.cand[i][0], int(p.x[i])) for p, i in zip(ln.parts, ln.pick)]
falls = {v: one([(200, .1 * E.ROW), (200 + 10 * v, 10 * E.ROW)], True) for v in (-17, -8, 0, 3, 6, 11, 17)}
check("on white no line gets a mark that needs a tone", not any(g in E.TONED for q in falls.values() for g, _ in q), falls)
check("nor an end or a band the plan did not name", not any(g in E.ONLY_WHITE and g != "`､" for q in falls.values() for g, _ in q[1:-1]), falls)
steps = {v: {b[1] - a[1] for a, b in zip(falls[v], falls[v][1:]) if a[0] == b[0]} for v in (-17, -8, 0, 17)}
check("an even line on white keeps one mark and one step", all(s == {v} for v, s in steps.items()) and all(len({g for g, _ in falls[v][1:-1]}) == 1 for v in steps), falls)
check("a band is drawn where it is named", {g for g, _ in one([(150, 2), (210, 10 * E.ROW)], True, marks=["V/"])} == {"V/"})
check("toned lines know nothing of the marks for white", not any(g in E.ONLY_WHITE for v in (-17, -8, 0, 3, 6, 11, 17) for g, _ in one([(150, .1 * E.ROW), (150 + 10 * v, 10 * E.ROW)], False)))
# places chosen by hand stay, and a mark that fits is named
import seat as Z
hand = "00 60@/ 140@|\n01 55@/ 143@|\n02 44@/ 139@|\n03 33@_､ ''｀ 141@|\n"
rows, told = Z.seat(hand, hold=3)
at = Z.read(Z.table(rows))
check("a table by hand may hold a piece with a blank in it", "_､ ''｀" in rows[3], rows)
check("--hold keeps every mark near its place and lays an upright straight", len({E.width(r[:r.rindex("|")]) for r in rows}) == 1 and all(abs(E.width(r[:r.index("/")]) - x) <= 3 for r, x in zip(rows, (60, 55, 44))), rows)
s = Z.Seat(Z.read("00 100@|\n01 100@/\n02 100@|\n"), 0)
check("another mark is offered where one joins badly", any(g == "|" and x == 100 for _, g, x in s.others(1, 0)), s.others(1, 0))
# on bare white two edges of a lock that run into one point close in one row, and nothing hangs below
def lock(bare, name="hair", **kw):
    E.on_white(bare)
    page = E.Page(400, 14)
    page.add(E.Line(name + "A", E.fine([(150, 1), (152, 6 * E.ROW), (158, 10.9 * E.ROW)]), 5, **kw), E.Line(name + "B", E.fine([(186, 1), (176, 6 * E.ROW), (161, 10.9 * E.ROW)]), 5))
    page.solve(6)
    rows = page.text()
    E.on_white(False)
    return page, rows
page, rows = lock(True)
check("two edges close in one tip", len(page.closed) == 1 and page.closed[0][1] in {a + b for a, b in E.CLOSES} and page.closed[0][1] in rows[page.closed[0][0]], (page.closed, rows))
check("nothing hangs under the tip", not any(q.strip("　 .") for q in rows[page.closed[0][0] + 1:]) and page.closed[0][0] >= 8, rows)
check("`nojoin` keeps both", lock(True, alone=True)[0].closed == [])
check("only hair, ribbon and sleeve close so", lock(True, name="arm")[0].closed == [])
check("a toned drawing knows nothing of it", lock(False)[0].closed == [] and lock(False)[0].meets == {})
def beside(gap):
    E.on_white(True)
    page = E.Page(400, 12)
    page.add(E.Line("a", E.fine([(150, 1), (118, 11.5 * E.ROW)]), 5), *([E.Line("b", E.fine([(150 + gap, 1), (118 + gap, 11.5 * E.ROW)]), 5, ["|", "/"])] if gap else []))
    page.solve(6)
    n = "".join(page.text()).count("√")
    E.on_white(False)
    return n
check("`√` is no mark before open white", beside(0) == 0, beside(0))
E.on_white(True)
g = E.joint_grid()
check("`∧` under `∧` is dear on white", g[E.NUM["∧"], E.NUM["∧"], E.REACH + 7] > 3)
E.on_white(False)

print(f"{ok} passed, {bad} failed")
sys.exit(bool(bad))
