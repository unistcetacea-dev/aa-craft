"""The checks that once stood in the texts only: each has a wrong drawing that must be named and a right one that must stay silent. Run: py -3 -X utf8 tests/watch.py"""
import contextlib, io, json, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent / "skills" / "aa-maker"
sys.path.insert(0, str(SKILL / "scripts"))
import aa_tool as T, engine as E, watch as W
from PIL import Image, ImageDraw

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
    "[TREADS]": (blocks(1, 200, [("|", 3, 0), ("/", 3, -8), ("|", 3, 0), ("/", 3, -8)]), blocks(1, 200, [("|", 4, 0), ("/", 5, -8), ("／", 3, -17)])),
    "[LAP]": ([(3, 150, "_ -=ﾆ￣"), (4, 128, "_ -=ﾆ￣")], [(3, 150, "_ -=ﾆ￣"), (4, 109, "_ -=ﾆ￣")]),
    "[FENCE]": ([q for i in range(5) for q in run(2, 60 + 21 * i, "|", 9, 0)], [q for i in range(3) for q in run(2, 60 + 21 * i, "|", 9, 0)]),
    "[CURVE]": ([(2, 200, "/)"), (3, 192, "/"), (4, 184, "/)"), (5, 176, "/"), (6, 168, "/)"), (7, 160, "/")], [(2, 100, "＼"), (3, 117, "＼"), (4, 131, ")"), (5, 100, "__ノ"), (6, 200, "/)")]),
    "[SHAPE]": ([(2, 60, "~''＜_")], [(2, 60, "｀~､、")]),
    "[SPRUNG]": ([(1 + k, 100 + 14 * (k == 4), "|") for k in range(9)], [(1 + k, 100, "|") for k in range(9)] + [(5, 122, "|")]),
    "[DOTTED]": (run(1, 60, "‘,", 9, 6), run(1, 60, "‘,", 3, 6)),
    "[SLIDES]": ([(1 + k, x, "|") for k, x in enumerate((100, 102, 100, 102, 104, 102, 104))], [(1 + k, 100 + k // 2, "|") for k in range(7)]),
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
for words in ("●★", "<=>", "(:)", "_　-　￣", "-‐''", ">r<"):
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
    "[EYE SIGN]": ({"eyeL": [(3, 60, ",x云ﾐ")]}, {"eyeL": [(3, 60, ",x劣ﾐ")], "ribbon": [(5, 60, "Y")]}),
    "[NOSE]": ({"nose": [(7, 150, "､")]}, {"nose": [(7, 150, ",")]}),
    "[MOUTH LINE]": ({"mouth": [(8, 140, "－－")]}, {"mouth": [(8, 140, "､　　　,")]}),
}
for tag, (wrong, right) in THINGS.items():
    a, b = (W.things(q, page([p for v in q.values() for p in v]), EYES) for q in (wrong, right))
    check(f"{tag} names the wrong one", any(s.startswith(tag) for s in a), a)
    check(f"{tag} leaves the right one alone", not any(s.startswith(tag) for s in b), b)
check("two rows of `V/` are no two fingers", any("not as fingers" in s for s in W.things({"a_hand": run(3, 60, "V/", 4, 6), "b_hand": run(3, 90, "V/", 4, 6)}, [])))
for name, want in {"hair:bangs": "hair", "hairL2": "hair", "ornament:frill": "frill", "bangs3": "hair", "lock_a": "hair", "ribbonL": "band", "a_hand": "hand", "bustR": "bust", "skirt": None, "eyeL": "eye", "chin": None, "bowl": None}.items():
    check(f"the name `{name}` is read as {want}", W.kind(name) == want, W.kind(name))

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
for line, want in (("# ---- side locks left", "hair"), ("# hair and tail below", "hair"), ("# ---- bust", "bust"), ("# left hand", "hand"), ("# 앞머리", "hair"), ("# 왼손", "hand"), ("# ---- hand on the hair", None), ("# ---- fringe and face", None), ("# ---- shoulders, arms", None), ("# braids, collar, straps, shoulders, dress", None)):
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
print(f"{ok} passed, {bad} failed")
sys.exit(bool(bad))
