"""What was mended after the picture drawn stage by stage (2026-12-31): no width dot on the bare face, gaps that can be written, notices that spoke of two things or of no fault, small commands. Run: py -3 -X utf8 tests/said.py"""
import contextlib, io, json, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent / "skills" / "aa-maker"
sys.path.insert(0, str(SKILL / "scripts"))
sys.dont_write_bytecode = True
import numpy as np
import aa_tool as T, engine as E, proportion as F, seat as Z, tidy as D, watch as W
import eyekind as Y, jaw as J
from PIL import Image, ImageDraw

ok = bad = 0


def check(name, good, what=""):
    global ok, bad
    try:
        good, what = good() if callable(good) else good, what() if callable(what) else what
    except Exception as e:
        good, what = False, f"{type(e).__name__}: {e}"
    ok, bad = ok + bool(good), bad + (not good)
    if not good:
        print("FAIL", name, "|", str(what)[:700])


def call(*words):
    out = io.StringIO()
    old, sys.argv = sys.argv, ["aa_tool.py", *map(str, words)]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            T.main()
    except SystemExit as e:
        out.write(f"\nSTOP {e}" if e.code else "")
    except Exception as e:
        out.write(f"\nBROKEN {type(e).__name__}: {e}")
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


tags = lambda notes, tag: [s for s in notes if s.startswith(f"[{tag}]")]
tmp = Path(tempfile.mkdtemp())
SKIN, HAIR = (250, 226, 214), (110, 80, 120)

# --- the bare face: from the brow to the chin, without the locks over it ----------------------------------------------
real = json.loads((HERE / "real.json").read_text(encoding="utf-8"))["faces"]["A"]
d = tmp / "face"
d.mkdir()
frame, face = real["frame"], real["face"]
eye, chin = F.eyes_of(frame), face["chin"]
high, mid = int((chin[1] * E.ROW - eye["floor"]) // E.ROW), int(eye["mid"])
top = int(eye["floor"] // E.ROW) - 3  # a row of the forehead, above both lids
k = frame.get("px", 3)
im = Image.new("RGB", (frame["cols"] * k, frame["rows"] * E.ROW * k), SKIN)
ImageDraw.Draw(im).rectangle([0, 0, (mid - 10) * k, (top + 1) * E.ROW * k], fill=HAIR)  # a lock over the left half of the forehead
im.save(d / "source.png")
(d / "frame.json").write_text(json.dumps({**frame, "image": str(d / "source.png")}), encoding="utf-8")
(d / "face.json").write_text(json.dumps(face), encoding="utf-8")
(d / "lines.json").write_text("[]", encoding="utf-8")
mask = F.within(frame, T.known_face(d), im)
at = lambda x, y: bool(mask[int(y // E.ROW), int(x)])
check("the forehead between the eyes, nose and mouth are bare face", at(mid + 12, top * E.ROW + 9) and at(mid, eye["floor"] + 9) and at(chin[0], chin[1] * E.ROW - 20), mask.sum(1))
check("a lock over the forehead, the neck and the page beside the face are none", not at(mid - 24, top * E.ROW + 9) and not at(chin[0], chin[1] * E.ROW + 30) and not at(4, eye["floor"]))
check("without eyes or without a chin nothing is said about the face", F.within({**frame, "eyes": []}, face, im) is None and F.within(frame, {}, im) is None)
nail = lambda yes: "#FIX" if yes else ""
two = lambda gap, fix: "\n".join(f"{top - 3 + i:02d} _ {mid + 4}@|{nail(fix(i))} _ {mid + 4 + E.width('|') + gap}@|{nail(fix(i))}" for i in range(4))  # two uprights 19 dots apart, the lowest row on the forehead
dots = lambda rows: [s for s in rows if set(s.strip(" 　|")) & set(".:")]
free, kept = (Z.seat(two(19, lambda i: i < 3), face=m)[0] for m in (None, mask))
check("without a face the seat sets a width dot between two lines that stand on their step", dots(free[top:]), free)
check("on the forehead one of the lines gives way instead", not dots(kept[top:]) and sum(c in "|l" for c in kept[top]) == 2, kept)
said = Z.seat(two(19, lambda i: True), face=mask)[1]
check("where neither may move it says where the dot stands and which widths need none", len(got := tags(said, "FACE DOT")) >= 1 and f"R{top:02d}" in " ".join(got) and "16 or 21 or 22 need none" in got[0] and "may not move" in got[0], said)
f = tmp / "t.txt"
f.write_text("\n".join(page([(top, mid + 4, "|"), (top, mid + 5 + E.width("|") + 18, "|"), (top - 1, mid - 60, "|"), (top - 1, mid - 60 + E.width("|") + 19, "|")])) + "\n", encoding="utf-8")
said = call("check", "--text", f, "--dir", d)
check("`T check --dir` names the dot on the skin and not the one in the hair", "[FACE DOT]" in said and f"R{top:02d} x" in said.split("[FACE DOT]")[1][:90] and f"R{top - 1:02d}" not in said.split("[FACE DOT]")[1][:200], said)
check("without --dir nobody knows where the face is", "[FACE DOT]" not in call("check", "--text", f))
(d / "plan.txt").write_text(f"put lockA {top} {mid + 4} ~! |\nput lockB {top} {mid + 5 + E.width('|') + 18} ~! |\n", encoding="utf-8")
said = call("make", "--dir", d, "--bare", "--fresh", "--out", d / "o.txt")
twice = [("face", "R12 x 341 (a gap of 68 dots; 66 or 69 need none)"), ("face", "R12 x 500 (a gap of 3 dots)"), ("face", "R13 x 341 (a gap of 9 dots)"), ("seen", "R14 x 9 (4 dots)")]
check("a dot that [GAP] has named with both neighbours is not told a second time, any other is", "R12 x 341" not in (one := T.on_skin(twice, [(12, 276, 344)])[0]) and "R12 x 500" in one and "R13 x 341" in one and "R14" not in one and T.on_skin(twice[:1], [(12, 276, 344)]) == [], one)
check("`make` says that it filled a gap of the face with a width dot", "[FACE DOT]" in said and "BROKEN" not in said, said)
said = call("table", "--text", d / "o.txt", "--dir", d, "--face", "--out", tmp / "a.tab")
check("`T table --dir --face` nails everything between brow and chin", (tmp / "a.tab").read_text(encoding="utf-8").count("|#FIX") == 2, said)
said = call("table", "--text", d / "o.txt", "--face", f"{top}-{top} x 0-{mid + 12}", "--out", tmp / "b.tab")
check("`--face` takes a box as `hold` does", (tmp / "b.tab").read_text(encoding="utf-8").count("|#FIX") == 1, said)

# --- which gaps can be written -----------------------------------------------------------------------------------------
check("`spare` is what the blanks of the engine come to", all(E.spare(w, f) == (not set(E.blanks(w, f)) - set(" 　") and E.width(E.blanks(w, f)) == w) for w in range(1, 160) for f in (False, True)) and E.spare(0) and not E.spare(-1))
check("85 goes inside a row and not at its start", E.spare(85) and not E.spare(85, True) and E.spared(85, True)[:2] == [86, 87], E.spared(85, True))
said = call("widths", 85, 19)
check("`T widths` answers for the widths it is asked", "85: inside a row blanks alone make it; at the start of a row it needs a width dot, there 86 or 87 needs none" in said and "19: needs a width dot; 16 or 21 needs none, at the start of a row 16 or 22" in said, said)
check("and still for a tone", "comes out" in call("widths", "hair", 18) and "free:" in call("widths", "hair") and "leaves something over" in call("widths", "hair", 17))
rows = page([(5, 100, "|"), (5, 100 + E.width("|") + 60, "|")])
said = T.gaps_said("A", [(5, 100 + E.width("|") + 19, "＼")], rows, set())
check("a candidate is told on which side it needs a dot and which x needs none", "19 dots before it" in said and (m := re.search(r"x (\d+)(?: or \d+)? needs none", said)) and E.spare(int(m[1]) - 100 - E.width("|")) and E.spare(160 + E.width("|") - int(m[1]) - E.width("＼")), said)
said = T.gaps_said("A", [(5, 100 + E.width("|") + 16, "＼")], page([(5, 100, "|")]), set())
check("a candidate without such a gap is told so", "every white gap beside it is written with blanks alone" in said, said)
said = T.gaps_said("A", [(5, 85, "|"), (6, 90, "|")], [""] * 9, set())
check("the start of a row is asked by its own rule", "85 dots before it" in said, said)
said = T.gaps_said("A", [(5, 85, "|"), (5, 85 + E.width("|") + 11, "|")], [""] * 9, set())
check("the whole of a candidate may move together", "All of it 1 dots to the right: none" in said, said)

# --- notices that spoke of two things, or of no fault ------------------------------------------------------------------
curve = [(4, 300, "l"), (5, 297, "l"), (6, 294, "l"), (7, 290, "l"), (8, 285, "l"), (9, 273, "/"), (10, 265, "/")]  # an arm that leans 3 3 4 5 dots a row and goes on as `/`
check("uprights that lean more and more and go on as a slash are a curve", not W.walking(page(curve)), W.walking(page(curve)))
stair = [(4, 300, "|"), (5, 300, "|"), (6, 296, "|"), (7, 291, "|"), (8, 286, "|"), (9, 286, "|")]
check("uprights that walk aside between two that stand are a staircase", W.walking(page(stair)), page(stair))
check("so are those that walk on evenly to the end", W.walking(page([(r, 300 - 5 * r, "|") for r in range(1, 6)])))
wob = page([(3, 300, "/"), (4, 299, "|"), (5, 292, "/")])
who = lambda low: {"shoulderL": [(3, 300, "/"), (4, 299, "|")], low: [(5, 292, "/")]}
check("a line that bends for one row and back is named, with its names too", D.back(wob) and D.back(wob, who("shoulderL2")), D.back(wob))
check("a shoulder and the frill under it are no line", not D.back(wob, who("frillL")), D.back(wob, who("frillL")))
pl = lambda nail, xs: "".join(f"put strand{'ABCDEF'[i]} {4 + i} {x} {nail} ＼\n" for i, x in enumerate(xs))
e = tmp / "bare"
e.mkdir()
Image.new("RGB", (400 * 3, 20 * E.ROW * 3), "white").save(e / "source.png")
(e / "frame.json").write_text(json.dumps({"cols": 400, "rows": 20, "px": 3, "scale": 1, "image": str(e / "source.png")}), encoding="utf-8")


def stack(text):
    (e / "plan.txt").write_text(text, encoding="utf-8")
    return tags(call("make", "--dir", e, "--bare", "--fresh").split("\n"), "STACK")


check("marks set one by one, off their step, are asked to be one edge", stack(pl("~!", (100, 117, 130, 149, 162))), "")
check("and those that are not nailed, whatever their step", stack(pl("~2", (100, 117, 134, 151, 168))))
check("nailed one by one on one step they are as they should be", not (got := stack(pl("~!", (100, 117, 134, 150, 168)))), lambda: got)
check("strands beside each other are no edge", not (got := stack("".join(f"put s{a}{r} {4 + r} {100 + 40 * a + 12 * (r % 2)} ~! ＼\n" for a in range(3) for r in range(5)))), lambda: got)
long = lambda *more: page([(r, 160, "|") for r in range(24)] + [(r, 220, "|") for r in range(24)] + [(r, 280, "|") for r in range(24)] + list(more))
said = tags(W.ends_said(long((10, 100, "＼_|"), (12, 100, "＼_|"))), "ENDS")
check("few tips and corners are counted, and what strokes close is called right", said and "0.0 of 100 marks" in said[0] and "2 ends are closed by their strokes" in said[0] and "hardly an end is closed" not in said[0], said)
low = page([(2, 100, "＼"), (3, 117, "＼"), (3, 134, "く")])
check("a line that comes down on the mark beside it does not stop there", not W.stops(low, 0, 3) and W.stops(page([(2, 100, "＼"), (3, 117, "＼")]), 0, 3), W.stops(low, 0, 3))
Image.new("RGB", (400 * 3, 20 * E.ROW * 3), "white").save(e / "lineart.png")
for rgb, named in (((45, 40, 60), False), ((200, 60, 90), True)):
    im = Image.new("RGB", (400 * 3, 20 * E.ROW * 3), "white")
    ImageDraw.Draw(im).rectangle([100 * 3, 4 * E.ROW * 3, 200 * 3, 9 * E.ROW * 3], fill=rgb)
    im.save(e / "source.png")
    (e / "plan.txt").write_text("area dense | 104,4 196,4 196,9 104,9\n", encoding="utf-8")
    f.write_text("\n".join(page([(r, x, "|") for r in range(4, 9) for x in (100, 200)])) + "\n", encoding="utf-8")
    said = call("tone", "--dir", e, "--text", f, "--out", tmp / "toned.txt")
    check(f"`dense` is asked of the colour picture, not of the line drawing: {rgb}", ("[DENSE]" in said) == named and ":i" in (tmp / "toned.txt").read_text(encoding="utf-8"), said)

# --- a tone of two dots ------------------------------------------------------------------------------------------------
strip = lambda text, rows: page([(4 + 2 * i + r, x, t) for i in range(5) for r in range(rows) for x, t in ((100 + 40 * i, "|"), (100 + 40 * i + E.width("|"), text + "|"))])
said = W.scraps_said(strip(" :. ", 1))
check("strips that hold two dots of tone and nothing fuller beside them are named", len(said) == 1 and said[0].startswith("[SCRAP] 5 gaps") and "R04 x 104 16 dots" in said[0], (said, strip(" :. ", 1)[4:6]))
check("two or three of them stand in finished works too", not W.scraps_said(strip(" :. ", 1)[:9]))
check("a strip that the tone fills is none", not W.scraps(strip(":.:.", 1)), W.scraps(strip(":.:.", 1)))
check("nor is a width dot right before a stroke", not W.scraps(strip("　.:", 1)), W.scraps(strip("　.:", 1)))
f.write_text("\n".join(strip(" :. ", 1)) + "\n", encoding="utf-8")
check("`check --toned` says it, a line-art is not asked", "[SCRAP]" in call("check", "--text", f, "--toned") and "[SCRAP]" not in call("check", "--text", f))
(e / "plan.txt").write_text("".join(f"area fine | {104 + 40 * i},{4 + 2 * i} {118 + 40 * i},{4 + 2 * i} {118 + 40 * i},{5 + 2 * i} {104 + 40 * i},{5 + 2 * i}\n" for i in range(5)), encoding="utf-8")
f.write_text("\n".join(page([(4 + 2 * i, 100 + 40 * i + dx, "|") for i in range(5) for dx in (0, E.width("|") + 16)])) + "\n", encoding="utf-8")
said = call("tone", "--dir", e, "--text", f, "--out", tmp / "toned.txt")
check("`tone` says that a narrow thing got a scrap only", "[SCRAP]" in said, said + (tmp / "toned.txt").read_text(encoding="utf-8"))

# --- the jaw ----------------------------------------------------------------------------------------------------------
right = [[481, 12.5], [484.5, 13], [486, 13.5], [487.5, 14], [488, 15], [487.2, 15.5], [484, 16], [481, 16.5], [478, 17], [473.4, 17.5], [469, 18], [467, 18.25], [465, 18.42]]
left = [[360, 17.53, True], [372, 17.95, True], [391, 18.34, True], [396, 18.41], [410, 18.52], [440, 18.58], [456, 18.57], [461, 18.53], [465, 18.42]]
hid = lambda q: [[*p, False][:3] for p in q]
r, _, chin_ = J.lean_chin({"left": hid(left), "right": hid(right)})
steep = [(x, t) for row, x, t in chin_ if t in "/／"]
check("a side that falls into the tip at 63 degrees ends in `/`, on its line", len(steep) == 1 and steep[0][1] == "/" and abs(steep[0][0] - 463) <= 1, (r, chin_))
got = J.lean_chin({"left": hid(left), "right": hid([[503, 12.5], [506, 14], [505, 15], [499, 16], [488, 17], [474, 17.9], [465, 18.42]])})
check("one that comes in at 45 degrees and less keeps `／`", got and [t for _, x, t in got[2] if t in "/／"] == ["／"], got)
mid = {"left": hid([[300, 12], [306, 14], [316, 16], [330, 17.46]]), "right": hid([[400, 12], [394, 14], [384, 16], [370, 17.46]]), "under": hid([[330, 17.46], [350, 17.48], [370, 17.46]])}
said = "\n".join(J.offer(mid))
row = next(t for t in said.split("\n") if t.startswith("  jaw under"))
check("a floor through the middle of its row is offered as `＿`", "`＿" in row and "open" not in row, said)

# --- the small commands -----------------------------------------------------------------------------------------------
c = tmp / "small"
Image.new("RGB", (400, 700), "white").save(tmp / "p.png")
call("frame", "--image", tmp / "p.png", "--scale", 1, "--x", 0, "--y", 0, "--cols", 400, "--rows", 38, "--dir", c)
turns = lambda said: [abs(int(v)) for v in re.findall(r"turns ([-+]\d+)|, (\d+) a row", said) for v in v if v]
hook = "340,21.05 356,22 376,23 386,24 391,25 397,25.9 410,25.95 420,25.8 432,25.7 425,25.6"  # stands up, goes over the lowest place and a little up again
said = call("curve", "--dir", c, hook, "--bare")
check("a line that goes on over the level does not turn by a whole circle", turns(said) and max(turns(said)) < 130, said)
back_ = "586,16.55 565,15.75 540,15.45 523,16 517,17 528,18 547,18.65 578,18.75"  # a round thing: over the top and down
said = call("curve", "--dir", c, back_, "--bare")
check("the part that goes up again is told apart", turns(said) and max(turns(said)) < 200 and "is not in it" in said, said)
round_ = "103.5,33.4 108,33.85 113,34.46 119.1,35.03 126.9,35.54 135.8,35.98 144.9,36.42 154.3,36.83"
said, bare = call("curve", "--dir", c, round_), call("curve", "--dir", c, round_, "--bare")
check("`T curve --bare` offers nothing that needs a tone", "dotted" in said and "BROKEN" not in bare and "put curve35" in bare and not re.search("`(√|叭|/∧|‘,|`､)`", bare), bare)
said = [call("show", v, "--out", tmp / "s.png") for v in ("467", "#368", "407")]
check("the works of the diary the text points to can be seen", all("open:" in v and "STOP" not in v for v in said) and (tmp / "s.png").exists(), said)
check("of one that is not handed on it says so", "nothing is handed on" in call("show", "#442"), call("show", "#442"))
text = "".join(p.read_text(encoding="utf-8") for p in (SKILL / "references").glob("face.md"))
lead = re.search(r"\*\*A leaning head\*\*.*", text).group()
check("every work named for the leaning head is there", all(int(n) in T.Q.works() for n in re.findall(r"#(\d+)", lead)), lead[:300])
check("`T find` says which word no finished work has", "has a `microphone`" in call("find", "thing", "microphone", "--out", tmp / "f.png") and "no finished work" not in call("find", "hand", "holding", "cup", "--out", tmp / "f.png"))
check("the clothes the notice names are known", all(W.kind(w) or W.plain(w) for w in W.CLOTHES.split()) and W.CLOTHES in W.spoken(["topR", "innerL"]), W.spoken(["topR", "innerL"]))
im = Image.new("L", (80, 60), 250)
q = ImageDraw.Draw(im)
q.ellipse((24, 14, 50, 46), fill=90)
eye = {"lid": [(14, 20), (24, 14), (37, 10), (50, 13), (62, 22)], "low": [(14, 24), (24, 18), (37, 14), (50, 17), (62, 26)], "iris": [(24, 30), (37, 46), (50, 30)]}
check("white is counted on both sides of the iris", [w for w, _ in Y.white_beside(im, 1, eye)][0] >= 8 and Y.white_beside(im, 1, eye)[1][0] >= 10, Y.white_beside(im, 1, eye))
q.polygon([(12, 20), (24, 14), (26, 46), (14, 40)], fill=30)
(l, dark), (r, _) = Y.white_beside(im, 1, eye)
check("a black tail beside the iris is no white", l == 0 and dark >= 8 and r >= 10, ((l, dark), r))

# --- `‘i,` on white: text and notice say the same -----------------------------------------------------------------------
col = lambda n, name=None: [t for t in W.text(page([(3 + i, 60 + 8 * i, "‘i,") for i in range(n)]), True, named=name) if t.startswith("[DOTTED]")]
check("four rows of `‘i,` may stand on white, five are named", not col(4) and "four rows at most" in "".join(col(5)), (col(4), col(5)))
check("not on an arm", not col(6, {"armL": [(3 + i, 60 + 8 * i, "‘i,") for i in range(6)]}), col(6, {"armL": [(3 + i, 60 + 8 * i, "‘i,") for i in range(6)]}))
check("bare.md says the same number", re.search(r"`‘i,` \(8; only in a `put`, four rows at most\)", (SKILL / "references" / "bare.md").read_text(encoding="utf-8")))

print(f"{ok} passed, {bad} failed")
sys.exit(bool(bad))
