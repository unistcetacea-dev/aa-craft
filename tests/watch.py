"""The checks that once stood in the texts only: each has a wrong drawing that must be named and a right one that must stay silent. Run: py -3 -X utf8 tests/watch.py"""
import contextlib, io, json, math, re, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent / "skills" / "aa-maker"
sys.path.insert(0, str(SKILL / "scripts"))
import numpy as np
import aa_tool as T, corner as C, engine as E, flat as L, small as N, tidy, watch as W
from PIL import Image, ImageDraw

# the slow question of the seat (further down) is asked in five programs beside this one
PAIRS = (("‘,", 6, "/,", 5), ("/,", 5, "‘,", 6), ("‘,", 6, "/∧", 7), ("`､", 11, "/∧", 7), ("|", 0, "V/", 6))
running = {q: subprocess.Popen([sys.executable, "-X", "utf8", str(Path(__file__).with_name("side.py")), *map(str, q)], stdout=subprocess.PIPE, encoding="utf-8") for q in PAIRS}


def uneven(*pair):
    """how often each of two lines running side by side changes its step, over all distances that are hard to write; and how often a full `|` moves"""
    return json.loads(running[pair].communicate()[0])


ok = bad = 0


def check(name, good, what=""):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    if not good:
        print("FAIL", name, "|", str(what)[:600])


def call(*words):
    out = io.StringIO()
    old, sys.argv = sys.argv, ["aa_tool.py", *map(str, words)]
    try:
        with contextlib.redirect_stdout(out):
            T.main()
    except SystemExit as e:
        out.write(f"\nSTOP {e}" if e.code else "")
    finally:
        sys.argv = old
    return out.getvalue()


def page(pieces, n=24):
    """[(row, x, text)] -> the rows of a text"""
    rows = []
    for r in range(n):
        s = ""
        for _, x, t in sorted(p for p in pieces if p[0] == r):
            s += E.filling("none", x - E.width(s), not s) + t
        rows.append(s)
    return rows


def run(r, x, t, n, d):
    return [(r + i, x + d * i, t) for i in range(n)]


def blocks(r, x, seq):
    out = []
    for t, n, d in seq:
        for _ in range(n):
            out.append((r, x, t))
            r, x = r + 1, x + d
    return out


EYES = {"left": (100, 150), "right": (240, 290), "row": 8}
TEXT = {  # tag: (wrong, right)
    "[STEPS]": (run(2, 200, "_／", 4, -27), run(2, 200, "_､ ''｀", 4, -29)),
    "[KNEE]": (run(2, 40, "￣＼", 4, 28), [(2, 40, "￣＼"), *run(3, 68, "＼", 3, 17)]),
    "[TURNS]": (blocks(1, 200, [("＼", 3, 17), ("|", 2, 0), ("＼", 3, 17)]), blocks(1, 200, [("|", 3, 0), ("/∧", 4, 7), ("＼", 6, 17)])),
    "[TREADS]": (blocks(1, 200, [("|", 3, 0), ("/", 3, -8), ("|", 3, 0), ("/", 3, -8)]), blocks(1, 200, [("|", 4, 0), ("/", 5, -8), ("／", 3, -17)])),
    "[LAP]": ([(3, 150, "_ -=ﾆ￣"), (4, 128, "_ -=ﾆ￣")], [(3, 150, "_ -=ﾆ￣"), (4, 109, "_ -=ﾆ￣")]),
    "[CREASE]": ([q for k in range(5) for q in ((2 + 2 * k, 60 + 46 * k, "＼_"), (3 + 2 * k, 86 + 46 * k, "''＼"))], [(2, 60, "＼"), (3, 77, "´''～､ ,,_"), (4, 150, "⌒ﾆ=-")]),
    "[FENCE]": ([q for i in range(5) for q in run(2, 60 + 21 * i, "|", 9, 0)], [q for i in range(3) for q in run(2, 60 + 21 * i, "|", 9, 0)]),
    "[CURVE]": ([(2, 200, "/)"), (3, 192, "/"), (4, 184, "/)"), (5, 176, "/"), (6, 168, "/)"), (7, 160, "/")], [(2, 100, "＼"), (3, 117, "＼"), (4, 131, ")"), (5, 100, "__ノ"), (6, 200, "/)")]),
    "[SHAPE]": ([(2, 60, "~''＜_")], [(2, 60, "｀~､、")]),
    "[SPRUNG]": ([(1 + k, 100 + 14 * (k == 4), "|") for k in range(9)], [(1 + k, 100, "|") for k in range(9)] + [(5, 122, "|")]),
    "[DOTTED]": (run(1, 60, "‘,", 9, 6) + run(1, 80, "‘,", 9, 6), run(1, 60, "‘,", 9, 6)),
    "[SLIDES]": ([(1 + k, x, "|") for k, x in enumerate((100, 102, 100, 102, 104, 102, 104))], [(1 + k, 100, "|") for k in range(4)] + [(5, 102, "l"), (6, 104, "l")] + [(7 + k, 105, "|") for k in range(3)]),
    "[NO JOIN]": ([(2, 100, "|"), (3, 99, "ﾉ"), (4, 91, "/"), (5, 83, "/"), (6, 75, "/")], [(2, 100, "|"), (3, 99, "ﾉ"), (4, 81, "／"), (5, 64, "／")]),
    "[FONT]": ([(2, 60, "\\"), (3, 68, "\\")], [(2, 60, "＼")]),
}
for tag, (wrong, right) in TEXT.items():
    a, b = W.text(page(wrong), True), W.text(page(right), True)
    check(f"{tag} names the wrong one", any(s.startswith(tag) for s in a), a)
    check(f"{tag} leaves the right one alone", not any(s.startswith(tag) for s in b), b)
for t, d in (("|＿", 20), ("￣|", 15), ("＿／", -27)):
    got = W.text(page(run(2, 200, t, 6, d)), True)
    check(f"stairs of `{t}` are named", any("[STEPS]" in v for v in got), got)
for m, d in (("/", -8), ("‘,", 6), ("＼", 17)):
    got = W.text(page([(1 + k, 200 + d * k + 12 * (k == 4), m) for k in range(9)]), True)
    check(f"one `{m}` that stands 12 dots aside is named, with its place", any("[SPRUNG] R05" in v and f"x {200 + 4 * d}" in v for v in got), got)
got = W.text(page([(1 + k, 60 + 6 * k + 14 * (k > 4), "‘,") for k in range(10)]), True)
check("a line that goes on 14 dots aside is named", any("[SPRUNG]" in v and "goes on" in v for v in got), got)
for words in ("●★", "<=>", "(:)", "_　-　￣", ">r<"):
    check(f"`{words}` is named", any("[SHAPE]" in s for s in W.text(page([(2, 60, words)]), True)))

lines7 = {f"hair{i}": run(1, 40 + 50 * i, "|", 10, 0) for i in range(7)}
fork = {f"hair{i}": [*run(1, 40 + 50 * i, "|", 5, 0), (6, 33 + 50 * i, "八"), *run(7, 31 + 50 * i, "/", 2, -8)] for i in range(7)}
threads = {f"bangs{i}": run(1 + i % 2, 40 + 60 * i, "|", 5, 0) for i in range(5)}
resting = {**threads, "browline": [(6, 40, "￣" * 20), (7, 40, "￣" * 20)]}
THINGS = {  # tag: (names wrong, names right)
    "[UNDIVIDED]": (lines7, fork),
    "[HANG]": (threads, resting),
    "[ANGLE]": ({"bowR": [(3, 60, "＞")], "hairL": [(5, 90, "＜")]}, {"chin": [(3, 60, "＞　＜")], "bowR": [(5, 60, "〉")]}),
    "[BLUNT]": ({"lockL": [(9, 110, "_彡")]}, {"lockL": [(9, 110, "＼"), (10, 104, "￣￣")]}),
    "[BOX]": ({"hairL": [(8, 93, "|")], "hairR": [(8, 294, "|")]}, {"hairL": [(8, 80, "|")], "hairR": [(8, 294, "|")]}),
    "[BUST FLOOR]": ({"bust": [(4, 46, "＼＿＿＿")]}, {"bust": [(4, 46, "｀~､、")]}),
    "[BUST DOME]": ({"bust": [(2, 60, "/"), (3, 52, "/"), (6, 46, "_､ ''｀")]}, {"bust": [(2, 60, "_､ ''｀"), (3, 52, "/"), (6, 46, "｀~､、")]}),
    "[BUST STAIRS]": ({"bust": run(2, 200, "_ -￣", 3, -23)}, {"bust": run(2, 200, "_ -￣", 2, -23)}),
    "[BUST CORNER]": ({"bust": [(2, 44, "|"), (3, 46, "＼")]}, {"bust": [(2, 44, "|"), (3, 45, "‘,"), (4, 53, "＼")]}),
    "[BUST CLIFF]": ({"bust": [(2, 60, "〕Iｯ｡,,_")]}, {"bust": [(2, 49, "⌒〕Iｯ｡,,_")]}),
    "[FINGERTIP]": ({"finger1": [(3, 60, "|　r")]}, {"finger1": [(3, 60, "r―"), (4, 60, "|")]}),
    "[FINGER LINE]": ({"hand": [(3, 60, "￣￣￣"), (4, 66, "-‐''")]}, {"hand": [(3, 60, "￣￣￣"), (4, 66, "￣＼")]}),
    "[FINGER SIDES]": ({"hand": [(3, 60, "|"), (3, 76, "/"), (4, 60, "|"), (4, 68, "/"), (5, 60, "|_/")]}, {"hand": [(3, 60, "/　/"), (4, 52, "/　/"), (5, 45, "〈_./")]}),
    "[EYE SIGN]": ({"eyeL": [(3, 60, ",x云ﾐ")]}, {"eyeL": [(3, 60, ",x劣ﾐ")], "ribbon": [(5, 60, "Y")]}),
    "[NOSE]": ({"nose": [(7, 150, "､")]}, {"nose": [(7, 150, ",")]}),
    "[MOUTH LINE]": ({"mouth": [(8, 140, "－－")]}, {"mouth": [(8, 140, "､　　　,")]}),
}
for tag, (wrong, right) in THINGS.items():
    a, b = (W.things(q, page([p for v in q.values() for p in v]), EYES) for q in (wrong, right))
    check(f"{tag} names the wrong one", any(s.startswith(tag) for s in a), a)
    check(f"{tag} leaves the right one alone", not any(s.startswith(tag) for s in b), b)
raised = [(3, 78, "＼"), (4, 95, "＼　／"), (5, 112, "∨"), *run(3, 60, "|", 6, 0)]
check("the root of a gap in a raised hand is no finger", not W.fingers(raised), W.fingers(raised))
check("two like sides that lose 10 dots in a row are a wedge", W.fingers([(3, 60, "|"), (3, 80, "|"), (4, 65, "|"), (4, 75, "|"), (5, 66, "∨")]) != [])
for foot in ("＼__〉", "＼＿〉"):
    check("a pair that falls right is a finger", not W.fingers([(3, 60, "＼"), (3, 87, "＼"), (4, 77, "＼"), (4, 104, "＼"), (5, 94, foot)]))
check("two rows of `V/` are no two fingers", any("not as fingers" in s for s in W.things({"a_hand": run(3, 60, "V/", 4, 6), "b_hand": run(3, 90, "V/", 4, 6)}, [])))
for name, want in {"hair:bangs": "hair", "hairL2": "hair", "ornament:frill": "frill", "bangs3": "hair", "lock_a": "hair", "ribbonL": "band", "a_hand": "hand", "bustR": "bust", "skirt": None, "eyeL": "eye", "chin": None, "bowl": None}.items():
    check(f"the name `{name}` is read as {want}", W.kind(name) == want, W.kind(name))

for name, xs in (("a slant built of `|`", (445, 447, 448, 449, 451, 452)), ("`|` pushed to and fro by one dot", (100, 101, 101, 100, 101))):
    got = W.text(page([(2 + k, x, "|") for k, x in enumerate(xs)]))
    check(f"{name} is named", any("[SLIDES] R02" in v for v in got), got)
    held, _ = T.Z.seat(T.Z.table(page([(2 + k, x, "|") for k, x in enumerate(xs)])))
    check(f"{name} is put right by the seat", not W.aslant(held), held)
    held = tidy.tidy(page([(2 + k, x, "|") for k, x in enumerate(xs)]))
    check(f"{name} is put right by tidy", not W.aslant(held), held)
check("one dot aside once is no slant", not W.aslant(page([(2 + k, 100 + (k > 2), "|") for k in range(6)])))
got, _ = T.Z.seat(T.Z.table(page([(2 + k, 60, "|") for k in range(7)] + [(2 + k, 150 - 8 * k + (k % 3 == 1), "/") for k in range(7)])), tries=4)
check("the seat sets width dots and lets both lines keep their step", T.Z.on_step(got) == 100 and sum(bool(re.search("[.]/$", s)) for s in got) > 1, got)
check("the engine builds no slant of `|`", 1 not in dict(E.STEP["|"]) and E.joint_cost("|", "|", 1) > 20)
# a slope between two marks is divided into two blocks of marks, not pressed into one (Tera: the edges of a cape, crumpled)
for name, step, want in (("`＼` at 15 a row", 15, True), ("`＼` at 13 a row", 13, True), ("`＼` at 17", 17, False), ("`＼` at 16", 16, False)):
    got = W.text(page([(2 + k, 60 + step * k, "＼") for k in range(8)]))
    check(f"{name} is {'' if want else 'not '}called squeezed", any("[SQUEEZED] R02-09" in v for v in got) == want, got)
check("it says how the slope is divided", any("1 of them `/∧` (7 a row) and 6 `＼`, each in ONE block" in v for v in W.text(page([(2 + k, 60 + 15 * k, "＼") for k in range(8)]))))


def white(points, loose=5.0, name="a", beside=(), taut=False):
    """(marks, steps) of one line, as the engine lays it on white"""
    E.on_white(True)
    sheet, ln = E.Page(760, 60), E.Line(name, E.smooth([(x, y * E.ROW) for x, y in points]), loose, taut=taut)
    sheet.add(ln)
    if beside:
        sheet.add(E.Line("b", E.smooth([(x, y * E.ROW) for x, y in beside]), loose))
    sheet.solve()
    E.on_white(False)
    x = [int(q.x[i]) for q, i in zip(ln.parts, ln.pick)]
    return "".join(q.cand[i][0] for q, i in zip(ln.parts, ln.pick)), [b - a for a, b in zip(x, x[1:])]


edge = [(433, 26.5), (455, 28.5), (480, 30.8), (540, 35), (595, 39), (615, 41), (628, 42.6)]
marks, steps = white(edge)
check("the edge of a cape hangs, flares and hangs in three blocks", re.fullmatch(r"\|{1,4}＼{9,13}\|{1,5}", marks), marks)
check("and no `＼` of it is pressed", all(d == 17 for a, b, d in zip(marks, marks[1:], steps) if a == b == "＼"), steps)
# the side of a head turns as a whole: no block may run past its bend and come back as a wall
side = [(409, 5), (434, 6), (452, 7), (462, 8), (471, 9), (478, 10), (486, 11), (493, 12), (497, 13), (500, 14), (500, 15)]
marks, steps = white(side, 4, "headR")
check("the round side of a head is no `＼＼＼＼＼` with a wall under it", not re.search(r"＼{4,}\|{4,}", marks) and len(marks) >= 9, marks)
check("and wears no `∧ ∨ { }` on the way", not re.search("[∧∨{}]", marks), marks)
for lean in (12.5, 14):
    marks, steps = white([(60, 3), (60 + 5 * lean, 8), (60 + 10 * lean, 13)])
    check(f"a straight line of {lean} dots a row is two blocks", re.fullmatch(r"＼+\|+|\|+＼+", marks), marks)
marks, _ = white(edge, 3)
check("`loose=3` keeps the line on its path", "`､" in marks or "‘," in marks, marks)
E.on_white(True)
check("three width dots in one gap are dear, one is not", E.gap_cost("none", 9) > 8 > 2 > E.gap_cost("none", 3), (E.gap_cost("none", 9), E.gap_cost("none", 3)))
check("a mark that stands back under the slash above is no joint", E.joint_cost("＼", "`､", -13) > 9 > E.joint_cost("＼", "`､", 14), (E.joint_cost("＼", "`､", -13), E.joint_cost("＼", "`､", 14)))
E.on_white(False)
for lean in (-5, -3.5, -2.5, -1.5, 1.5, 2.5, 3.5):
    for n in (8, 16):
        marks, steps = white([(300, 3), (300 + lean * n, 3 + n)])
        check(f"on white an edge of {lean} dots a row through {n} rows is no chain of `l` and no saw of `√`", not re.search("lll|√√√", marks), (marks, steps))
        if n == 16 and abs(lean) <= 2.5:
            check(f"and no more than three kinds of mark, the uprights in one block", len(set(marks)) <= 3 and len(re.findall(r"\|+", marks)) <= 3, (marks, steps))
chain = page([(2 + k, 100 + 2 * k, "l") for k in range(8)])
check("a chain of `l` with an even step is named", any("[SLIDES] R02" in s for s in W.text(chain)), W.text(chain))
check("and does not count as on step", T.Z.on_step(chain) < 30, T.Z.on_step(chain))
limb = page(blocks(2, 100, [("|", 3, 0), ("l", 2, 2), ("|", 3, 0)]))
check("two `l` between two blocks of `|` are silent", not any("[SLIDES]" in s for s in W.text(limb)), W.text(limb))
plate = lambda xs: [s for s in W.text(page([(2 + k, x, "i,") for k, x in enumerate(xs)])) if "[SLIDES]" in s]
check("`i,` with one step is silent, to and fro it is named", not plate(range(100, 132, 4)) and plate((100, 104, 110, 112, 118, 120, 126)), (plate(range(100, 132, 4)), plate((100, 104, 110, 112, 118, 120, 126))))
check("a dark cell of uprights is named, `;;;;` is not", any("`;;;;`" in s for s in W.text(page([(3, 60, "|lili|")]))) and not any("fits every width" in s for s in W.text(page([(3, 60, "|;;;;|")]))))
check("`V/` that slides is named", any("[SLIDES]" in s for s in W.text(page([(2, 60, "V/"), (3, 66, "V/"), (4, 75, "V/"), (5, 78, "V/"), (6, 84, "V/")]))))
cape = page([*run(2, 60, "V/", 3, 6), (5, 76, "|"), (6, 76, "|")])
check("`|` four dots behind `V/` is right: the pair is one mark", not [s for s in T.Z.loose(cape) if "/" in s] and not W.wobbles(cape), T.Z.loose(cape))
check("`|` thirteen dots behind it is not", T.Z.loose(page([*run(2, 60, "V/", 3, 6), (5, 86, "|"), (6, 86, "|")])))
new = T.O.unseen([{"name": "lace", "row": 1, "text": t, "more": []} for t in ("⌒〕Iｯ｡,,_", "r～", "～t_", "__,,.､vヽ`")])
check("what the texts recommend is not called strange", not new, new)
check("what nobody ever wrote still is", T.O.unseen([{"name": "x", "row": 1, "text": "≦ゞ仝", "more": []}]))

# the works a text is measured against: a check that rings there is no check
rings = {}
for f in sorted((SKILL / "resources" / "works").glob("*.txt")):
    for s in W.text(f.read_text(encoding="utf-8").rstrip("\n").split("\n")):
        if s.startswith("[SLIDES]") and "`|`" in s:  # the master pushes `|` aside evenly in 25 of 38 works, the diary hardly ever; Tera decided against it
            continue
        rings.setdefault(s.split("]")[0][1:], set()).add(f.stem)
check("the finished works stay as good as silent", all(len(v) <= 2 for v in rings.values()), {k: len(v) for k, v in rings.items()})

# and all of it is really called
tmp = Path(tempfile.mkdtemp())
d = tmp / "d"
d.mkdir()
im = Image.new("RGB", (800, 864), "white")
ImageDraw.Draw(im).rectangle([200, 180, 340, 500], fill=(150, 150, 160))
im.save(d / "source.png")
(d / "frame.json").write_text(json.dumps({"cols": 400, "rows": 24, "px": 2}), encoding="utf-8")
(d / "lines.json").write_text("[]", encoding="utf-8")
plan = "\n".join(f"put {n} {r} {x} ~! {t}" for n, v in {**{f"hair{i}": [(1 + k, 40 + 50 * i, "|") for k in range(9)] for i in range(7)}, "bust": [(14, 60, "＼＿＿＿")], "skirt": [(16, 200, "_／"), (17, 173, "_／"), (18, 146, "_／")]}.items() for r, x, t in v)
(d / "plan.txt").write_text(plan + "\n", encoding="utf-8")
said = call("make", "--dir", d, "--bare")
for tag in ("[UNDIVIDED]", "[BUST FLOOR]", "[STEPS]", "hair 7 | bust 1 | hand -"):
    check(f"`make` says {tag}", tag in said, said[-1500:])
f = tmp / "t.txt"
f.write_text("\n".join(page([*run(2, 200, "_／", 4, -27), (9, 60, "\\")])) + "\n", encoding="utf-8")
said = call("check", "--text", f)
check("`check` looks at any text", "[STEPS]" in said and "[FONT]" in said, said)
check("`tidy` says it too", "[STEPS]" in call("tidy", "--text", f, "--out", tmp / "t2.txt"))
# names, places and old pictures that once switched a check off
eye = lambda side, x: {"side": side, "lid": 6, "iris": 7, "x": [x + 12, x + 40], "y": [118, 142], "lash": [[x, 112], [x + 25, 108], [x + 52, 112]], "low": [[x, 116], [x + 25, 113], [x + 52, 116]], "ring": [[x + 12, 114], [x + 12, 136], [x + 26, 142], [x + 40, 136], [x + 40, 114]]}
plain = json.loads((d / "frame.json").read_text(encoding="utf-8"))
(d / "frame.json").write_text(json.dumps({**plain, "eyes": [eye("left", 120), eye("right", 232)]}), encoding="utf-8")
notes = {}
for name in ("eyeL", "Leye", "p1"):
    (d / "plan.txt").write_text(f"put {name} 5 120 ~! ,x云劣ﾐ\nput {name}2 7 134 ~! {{うﾘ\n", encoding="utf-8")
    notes[name] = [s.replace(name, "N") for s in call("make", "--dir", d, "--bare", "--fresh", "--out", d / f"{name}.txt").split("\n") if s.startswith(("[EYE", "[CORNER", "[LID"))]
    check(f"an eye called `{name}` is asked like an eye", any("[EYE SIGN]" in s for s in notes[name]) and any("[CORNER]" in s for s in notes[name]), notes[name])
(d / "frame.json").write_text(json.dumps(plain), encoding="utf-8")
(d / "plan.txt").write_text("put far 30 60 ~! |\nput left 3 -20 ~! ＼\nput here 3 60 ~! |\n", encoding="utf-8")
said = call("make", "--dir", d, "--bare", "--fresh", "--out", d / "o.txt")
check("pieces beyond the canvas are named", "[OUT]" in said and "far R30" in said and "left R03" in said and "here" not in said.split("[OUT]")[1].split("\n")[0], said)
check("no joints, no hundred points", "too few for a share" in said and "100 of 100" not in said, said)
(d / "old.txt").write_text("\n".join(page([(3, 100, "/"), (4, 92, "/")])) + "\n", encoding="utf-8")
(d / "plan.txt").write_text("hold old.txt 3-4\nput new 3 200 ~! ⌒\nput kept 4 92 ~! /\n", encoding="utf-8")
said = call("make", "--dir", d, "--bare", "--fresh", "--out", d / "h.txt")
check("a new piece that a held row swallows is named", "new R03" in (hold := next(s for s in said.split("\n") if "[HOLD]" in s)) and "kept" not in hold, said)
im.save(tmp / "pic.png")
call("frame", "--image", tmp / "pic.png", "--lineart", tmp / "pic.png", "--scale", "0.5", "--dir", tmp / "again")
said = call("frame", "--image", tmp / "pic.png", "--scale", "0.4", "--dir", tmp / "again")
check("a second frame does not go on with the drawing of the first", "lineart.old.png" in said and not (tmp / "again" / "lineart.png").exists(), said)
bare_, toned_ = page([(4, 100, "|"), (4, 200, "|")]), ["", "", "", "", E.filling("none", 100, True) + "|" + E.filling("hair", 200 - 100 - E.width("|")) + "|"]
check("a tone counts as no stroke in `left --aa`", T.without_tone(toned_)[4].strip() == bare_[4].strip(), (T.without_tone(toned_)[4], bare_[4]))
(d / "lines.json").unlink(missing_ok=True)
said = call("left", "--dir", d, "--out", tmp / "l.png")
check("`left` without found lines does not say that all is drawn", "[LEFT] nobody can say" in said and "no long line" not in said, said)
rows = [" " * 0 + E.filling("none", 80, True) + "|" + E.filling("none", 40) + "|" + E.filling("none", 40) + "|" for _ in range(20)]
f.write_text("\n".join(rows) + "\n", encoding="utf-8")
two = "area dense | 82,5 125,5 125,14 82,14\narea dense | 126,5 169,5 169,14 126,14\n"
(d / "plan.txt").write_text(two, encoding="utf-8")
said = call("tone", "--dir", d, "--text", f, "--out", tmp / "toned.txt")
check("`tone` names two dark things side by side", "[SAME TONE]" in said, said)
check("`tone` says where dense stands on a source that is not black", "[DENSE]" in said, said)
(d / "plan.txt").write_text(two.replace("area dense | 126", "area black | 126"), encoding="utf-8")
said = call("tone", "--dir", d, "--text", f, "--out", tmp / "toned2.txt")
check("two dark tones beside each other are right", "[SAME TONE]" not in said, said)
# the comment above a group says what its lines are
for line, want in (("# ---- side locks left", "hair"), ("# hair and tail below", "hair"), ("# ---- bust", "bust"), ("# left hand", "hand"), ("# 앞머리", "hair"), ("# 왼손", "hand"), ("# ---- hand on the hair", None), ("# ---- fringe and face", None), ("# ---- shoulders, arms", "limb"), ("# 왼팔", "limb"), ("# 어깨끈", None), ("# ---- arm and sleeve", None), ("# braids, collar, straps, shoulders, dress", None)):
    check(f"a heading names one thing or nothing: {line}", W.headed(line) == want, W.headed(line))
# ends that are closed nowhere
long = lambda *more: page([(r, x, "|") for r in range(24) for x in (100, 160, 220, 280) if not (r > 11 and x == 160)] + list(more))
said = W.text(long())
check("a tall text without one tip or corner is named, with a line that stops", any(s.startswith("[ENDS] R00-23") and "R11 x 160 `|`" in s for s in said), said)
check("tips every few rows and one corner: silent", not any("[ENDS]" in s for s in W.text(long((8, 320, "八"), (16, 320, "└"), (20, 320, "人")))), W.text(long((8, 320, "八"), (16, 320, "└"), (20, 320, "人"))))
check("tips without a corner in all rows: asked for the corners alone", [s for s in W.text(long((8, 320, "八"), (16, 320, "人"))) if "[ENDS]" in s and "not one corner" in s])
check("a small drawing is not passed: nobody could look", W.unclosed(long()[:19]) is None)
f.write_text("\n".join(long()[:12]) + "\n", encoding="utf-8")
check("`check` says that it could not look at the ends of a small drawing", "NOT CHECKED" in (said := call("check", "--aa", f)) and "ends are closed" in said, said)
f.write_text("\n".join(long()) + "\n", encoding="utf-8")
check("`check` names open ends without being asked", "[ENDS]" in (said := call("check", "--aa", f)) and "NOT CHECKED" not in said, said)
# flat groups that nobody writes
for t in ("｀''‐-､_", "~''‐-､_", "｀''‐---''´", "｀''‐-..,,_", "~''-､_", "-‐''´", "｀''‐､"):
    got = W.text(page([(2, 60, t)]), True)
    check(f"`{t}` is named, with what finished works have", any("[MADE UP]" in v and "→" in v for v in got), got)
    f.write_text(f"put a 3 60 ~0 ／ ⏎+16 {t}\n", encoding="utf-8")
    said = call("try", "--dir", d, "--puts", f, "--out", tmp / "made.png")
    check(f"a plan with `{t}` is not drawn, and the row is named", "not drawn" in said and "R04" in said and not (tmp / "made.png").exists(), said)
for t in ("｀`～､、", "_､-''~", "￣ﾆ=- _", "_ -=ﾆ￣", "´^''=―=''^｀", "ー-‐''´", "''\"~~\"''"):
    check(f"`{t}` is left alone", not any("[MADE UP]" in v or "[RARE]" in v for v in W.text(page([(2, 60, t)]), True)) and not L.refused([{"name": "a", "row": 1, "text": t, "more": []}]))
works = [q.read_text(encoding="utf-8").split("\n") for q in sorted((E.RES / "works").glob("*.txt"))]
check("finished works are not blamed for made-up groups (2 of 38)", sum(any("[MADE UP]" in n for n in L.notes(w)) for w in works) <= 2)
fall = lambda t: L.shape(t)[0][-1] - L.shape(t)[0][0]
wrong = [(t, q[1]) for t in ("｀''‐-､_", "~''‐-", "-‐''´", "_,､-‐''´") for q in L.instead(t) if fall(t) * fall(q[1]) < 0]
check("what falls is never answered with what rises", not wrong, wrong)
made = []
for k in range(160):  # level, falling, rising, sagging and arched stretches at every height of the row
    n, a, b, c = 24 + k % 9 * 9, 1 + k * 7 % 16, 1 + k * 11 % 16, k * 5 % 13 - 6
    path = np.array([(100 + n * i / 12, 90 + min(16.5, max(.5, a + (b - a) * i / 12 + c * (1 - (i / 6 - 1) ** 2)))) for i in range(13)])
    made += [q[0] for q in E.flat_pieces(path) if L.NEVER.search(q[0])]
check("the engine puts none of them together itself", not made, made[:6])
said = call("flat", "321,20.05 340,20.5 361,20.95")
check("`flat` names whole groups of finished works first", "works of the diary" in said and "｀`～､、" in said and said.index("works of") < said.index("put together"), said)
check("`flat --like` answers a made-up group", "｀`～､、" in (said := call("flat", "--like=｀''‐-､_")), said)
# small groups in the old manner of the boards, written from memory
piece = lambda t: [{"name": "a", "row": 1, "text": t, "more": []}]
for t in (",.-─-､", "ヽ､＿,ノ", "ゝ＿_ﾉ", "｀ー-､", "｀''ー-､", ",-､", "{ー-", "⌒ヽ､_", "｀ー-‐'´", "`ー'´ヽ"):
    f.write_text(f"put a 3 60 ~0 ／ ⏎+16 {t}\n", encoding="utf-8")
    said = call("try", "--dir", d, "--puts", f, "--out", tmp / "old.png")
    check(f"a plan with `{t}` is not drawn, and the row is named", "not drawn" in said and "a R04" in said and not (tmp / "old.png").exists(), said)
    check(f"`{t}` is named in a text from elsewhere", any("[HABIT]" in v for v in W.text(page([(2, 60, t)]), True)))
for t in ("＼＿ノ", "＼＿／", "＼__/", "＼_/", "L／", "/￣＼", "／⌒＼", "-‐━‐-", "⌒＼", "￣＼__", "｀`～､、", "´^''=―=''^｀", ")>｡", "/,", "‘,", "_､-''~", "-‐…‐-", "乂__ノ"):
    check(f"`{t}` is left alone", not N.asked(piece(t)), N.asked(piece(t)))
check("a made-up eye is not this check's business", not N.asked([{"name": "eyeL", "row": 1, "text": "｀ー-", "more": []}]))
odd = lambda n: [{"name": f"p{k}", "row": k, "text": t, "more": []} for k, t in enumerate(["ゝﾉ", "ヽﾘ-(", "`‐､", "(ー-", "r'´", "'ー､_)"][:n])]
check("merely strange groups: as many as finished works have are drawn, more are not", all(any(q[4] for q in N.asked([p])) for p in odd(1)) and not N.refused(odd(3)) and len(N.refused(odd(6))) > N.FEW, (N.asked(odd(6)), N.refused(odd(6))))
check("a round underside is answered with what the diary writes", {"＼＿ノ", "＼＿／"} <= {q[1] for q in C.fit([np.array([(100 + 40 * i / 12, 58 + 11 * (1 - (i / 6 - 1) ** 2)) for i in range(13)])], 3)[:4]})
check("no answer is refused itself", not [g for g, _, _ in N.known()[2] if N.asked(piece(g))] and not [g[0] for g in L.known()[1] if N.asked(piece(g[0]))])
stored = [r for q in json.loads((E.RES / "diary_forms.json").read_text(encoding="utf-8"))["forms"].values() for v in q for p in v["pieces"] for r in p["rows"]]
check("the forms of the diary hold no habit", len(stored) > 300 and not any(N.strange(t)[0] for _, _, t in N.runs(stored)))
check("finished works are not blamed for habits", not [1 for w in works if any(N.strange(t)[0] for _, _, t in N.runs(w))])
said = call("size", ",.-─-､")
check("`size` says so before it stands in a plan", "old manner" in said and "`" in said, said)
# the seat looks on after the first arrangement that holds
# a `taut` edge bends once: `/∧` before `＼`, `V/` when the thing lies at its right; nothing else takes these marks, and no name makes a line taut
E.SOFT = W.soft
cape = [(498, 19), (505, 20), (510, 21), (515, 22), (519, 23), (523, 24), (527, 25), (531, 26), (535, 27), (550, 28), (560, 29), (568, 30), (579, 31), (595, 32), (610, 33), (626, 34), (639, 35), (652, 36)]
marks, steps = white(cape, taut=True)
check("a taut edge: one block of `/∧`, then one of `＼`, each at one step", re.fullmatch("(/∧){7,}＼{4,}", marks) and set(steps[:6]) == {7} and set(steps[-3:]) == {17}, (marks, steps))
near = white(cape, taut=True, beside=[(x + 45, y) for x, y in cape])[0]
check("with a neighbour close at its right it is `V/`", "V/" in near and "/∧" not in near, near)
check("a line is never taut because of its name", white(cape, name="capeR") == white(cape) and not re.search("/∧|V/", white(cape)[0]))
check("a line that swings is not made taut", white([(300, 3), (322, 7), (326, 9), (318, 13), (300, 17)], taut=True) == white([(300, 3), (322, 7), (326, 9), (318, 13), (300, 17)]))
# an arm, a leg: the swell stays, the marks follow each other in the order of their slopes, and none leaves its step
import numpy as np
for lean, belly in ((0, 13), (0, -13), (3, -10), (-3, 13), (6, 7), (-6, -13)):
    t = np.linspace(0, 1, 40)
    limb = [(300 + lean * 12 * u + belly * math.sin(math.pi * u ** .85), 3 + 12 * u) for u in t]
    marks, steps = white(limb, 3)
    seq = re.findall("‘,|`､|.", marks)
    even = all(abs(b - a) <= 1 for a, b, p, q, r in zip(steps, steps[1:], seq, seq[1:], seq[2:]) if p == q == r)
    E.on_white(True)
    ink = [x0 + float(np.nanmean(E.pen(g)[0][2:16])) for g, x0 in zip(seq, np.cumsum([0] + steps))]
    E.on_white(False)
    want = np.interp(np.arange(3, 3 + len(seq)) + .5, [y for _, y in limb], [x for x, _ in limb])
    far = np.abs((np.array(ink) - ink[0]) - (want - want[0])).max()
    check(f"a limb that leans {lean:+d} with a belly of {belly:+d} keeps it, each mark on its step", even and far <= 6 and len(set(seq)) > 1, (marks, steps, round(float(far), 1)))
check("a line named arm or leg stands exactly by itself, a sleeve, a cape or hair does not", all(map(W.limb, ("armL", "legR", "upperarm", "thighR", "neck"))) and not any(map(W.limb, ("capeR", "sleeveL", "hairL", "armor", "bow", "archL"))))
# the tool does not blame a line that it drew by its own rules: an arm, a taut edge, a lock, each alone on white
def blamed(points, loose, taut=False):
    E.on_white(True)
    sheet, ln = E.Page(760, 40), E.Line("a", E.smooth([(x, y * E.ROW) for x, y in points]), loose, taut=taut)
    sheet.add(ln)
    sheet.solve()
    rows = [s.rstrip() for s in sheet.text()]
    own = {(r, x) for r, x, _ in ((q.row, int(q.x[i]), 0) for q, i in zip(ln.parts, ln.pick) if q.on)}
    said = T.dotted_edges(sheet) + W.text(rows, True, own)
    E.on_white(False)
    return [s for s in said if not s.startswith(("[ENDS]", "[UNSEEN]", "[FONT]"))]


u = np.linspace(0, 1, 40)
for lean, belly in ((6, -13), (6, 13), (0, 13), (-6, 7)):
    got = blamed([(300 + lean * 12 * v + belly * math.sin(math.pi * v ** .85), 3 + 12 * v) for v in u], 3)
    check(f"no notice about an arm drawn by the rule ({lean:+d}, {belly:+d})", not got, got)
for d in (0, 3, 5, 8):
    got = blamed([(300 + d * min(14 * v, 9) + 17 * max(0, 14 * v - 9), 3 + 14 * v) for v in u], 5, True)
    check(f"no notice about a taut edge drawn by the rule ({d} a row, then 17)", not got, got)
for swing in (8, 20):
    got = blamed([(300 + swing * math.sin(2 * math.pi * v), 3 + 18 * v) for v in u], 6)
    check(f"no notice about a lock drawn by the rule ({swing})", not got, got)
got = W.text(page([(2 + k, 200 + 12 * k, "＼") for k in range(8)]), True)
check("squeezed slashes on cloth: the cure is the mark of the slope between, no upright", any(s.startswith("[SQUEEZED]") and "`/∧`" in s and "`|`" not in s for s in got), got)
import say as H
order = H.ordered(["[ZIGZAG] a", "[OPTION] line x: `tautt`", "[BESIDE] c"])
check("a zigzag reads badly, a word nobody understands is something missing", [s for s in order if s.startswith("-- ")] == ["-- MISSING OR BROKEN", "-- READS BADLY", "-- GOOD TO KNOW"], order)

# a top or a bottom inside one row is one finished arch, eight of them as the diary draws them
def bow(span, end, mid):
    E.on_white(True)
    said = E.flat_pieces(E.smooth([(100 + span * i / 8, 180 + mid + (end - mid) * (i / 4 - 1) ** 2) for i in range(9)]))[0][0]
    E.on_white(False)
    return said
for shape, want in (((58, 1, 6), "´^''冖''^｀"), ((74, 1, 8), ("´^''=―=''^｀", "´^''=‐-‐=''^｀")), ((95, 1, 9), "´^''=‐- -‐=''^｀"), ((69, 16, 12), "_,,..､､､､､..,,_"), ((48, 10, 8), "-‐━‐-"), ((88, 10, 7), "-‐‥・・・‥‐-"), ((42, 5, 2), "''\"~~\"''"), ((66, 5, 1), "''\"ﾟ~￣~ﾟ\"''")):
    check(f"an arch of {shape[0]} dots is drawn as {want}", bow(*shape) in want, bow(*shape))
check("a level line is no arch", not any(E.arch(p) for p in (bow(60, 9, 9), bow(60, 1, 1))), (bow(60, 9, 9), bow(60, 1, 1)))
import random
import seat as Z
dice = random.Random(5)
rough = {r: [("none", x + dice.randint(-3, 3) if m != "沁" else x, m, "FIX" if m == "沁" else "") for x, m in ((60 + 6 * r, "‘,"), (130 + 17 * r % 40, "＼"), (190, "沁"), (300 - 8 * r, "/"), (330, "|"))] for r in range(9)}
one, two = Z.Seat(rough).run(), Z.Seat(rough).search(3)
check("a longer search is never worse than the first arrangement", two.cost(two.rows) <= one.cost(one.rows) + .01, (one.cost(one.rows), two.cost(two.rows)))
check("the same table gives the same text again", Z.Seat(rough).search(3).text() == two.text())
check("what is nailed stays to the dot, and no mark goes further than it may", all(two.X[k] == two.X0[k] for k in two.X if rough[k[0]][k[1]][3] == "FIX") and max(abs(two.X[k] - two.X0[k]) for k in two.X) <= Z.FAR)

# a thin straight line alone on wide white may be dotted, when its step is the same to the dot (Tera, on a bare thigh)
said = lambda text: [t for t in W.text(text, True) if t.startswith("[DOTTED]")]
for mark, step in (("`､", 11), ("‘,", 6), ("｀､", 11)):
    even = [(1 + k, 60 + step * k, mark) for k in range(9)]
    check(f"nine times `{mark}` with one step, alone: no notice", not said(page(even)), said(page(even)))
    off = [(r, x + (k == 4), g) for k, (r, x, g) in enumerate(even)]
    check(f"`{mark}` with one mark a dot aside: the notice says which step it needs", any(f"then {step} in every row, to the dot" in t for t in said(page(off))), said(page(off)))
    pair = said(page(even + [(r, x + 27, g) for r, x, g in even]))
    check(f"two lines of `{mark}` side by side: one of them goes solid", any("second dotted line" in t for t in pair), pair)

# a slope between two plain marks, on white
check("3-6 a row to the right: `/,`, and first of the marks with that step", "`/,`" in W.between(4.5) and W.for_slope(4).startswith("`/,`"), (W.between(4.5), W.for_slope(4)))
check("4-6 a row to the left: `_7`", "`_7`" in W.between(-5))
check("9-14 a row: no solid mark, one turn, or `` `､ ``", all("One turn" in W.between(d) for d in (-12, -10, 9, 11, 13)) and "`` `､ ``" in W.between(11))
check("where a plain mark lies nothing is said", not any(W.between(d) for d in (-17, -8, 0, 1, 7, 17)), [d for d in (-17, -8, 0, 1, 7, 17) if W.between(d)])
check("a gentle lean: one block of `|` and one turn, no chain of `l`", all("no chain of `l`" in W.between(d) and "`l`" != W.for_slope(d) for d in (-2, 2)) and "`√` under `√`" in W.between(-3), (W.between(-3), W.for_slope(2)))
walk = [t for t in W.text(page([(1 + k, 60 + 5 * k, "|") for k in range(7)]), True) if t.startswith("[STEPS]")]
check("uprights that walk aside by five: the notice names `/,`", any("`/,`" in t for t in walk), walk)

# the seat keeps the groups of the diary on their own step, also when the table has them a dot or two off
for mark, step in (("/,", 4), ("/,", 5), ("_7", -5), ("`､", 11), ("V/", 6), ("/∧", 7)):
    E.on_white(True)
    slack = [0, 1, 0, -1, 1, 0, 0, -1, 0]
    done = Z.Seat({r: [("none", 260 + step * r + slack[r], mark, "")] for r in range(9)}).search(2)
    E.on_white(False)
    xs = [done.X[r, 0] for r in range(9)]
    check(f"`{mark}` is seated with {step} in every row", {b - a for a, b in zip(xs, xs[1:])} <= {step}, xs)

# marks of one slope differ in how strictly their dots must stand: in a tight row the one with room gives way, never the dotted line, and an upright only as `l`
for a, step, b, other in PAIRS[:4]:
    got = uneven(a, step, b, other)[0]
    dotted, loose = got if a in ("‘,", "`､") else got[::-1]
    check(f"`{a}` beside `{b}`: the dotted line keeps its step, the other one gives way", dotted == 0 or dotted * 3 < loose, got)
got = uneven("|", 0, "V/", 6)
check("an upright beside `V/` never moves as a full `|`", got[1] == 0, got)
check("of two marks with one slope the notice says which edge each is for", "left edge" in W.for_slope(6) and "left edge" not in W.for_slope(17), (W.for_slope(6), W.for_slope(17)))
print(f"{ok} passed, {bad} failed")
sys.exit(bool(bad))
