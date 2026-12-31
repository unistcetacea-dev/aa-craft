"""The jaw: finished jaws of the diary over their sources pass, wrong ones are named, faces that are no V are read, and nothing is skipped in silence. Run: py -3 -X utf8 tests/jaws.py"""
import re
import contextlib, io, json, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "aa-maker" / "scripts"))
import aa_tool as T, engine as E, jaw as J, proportion as F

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


SOURCES = {  # jaw of the source under three works of the diary and one the artist chose, with the marks they put there
    "422": ("190,11.2 192.5,11.86 196,12.56 205,13.67 211,14.36 217.5,14.85 224,14.99 | 317.5,13.46 312,13.67 300,14.1 280,14.43 260,14.7 240,14.96 230,15.0 224,14.99", {13: [(189, "∧")], 14: [(195, "∧")]}),
    "398": ("250,18.15 260,18.43 277.5,18.78 297.5,19.05 312.5,19.19 325,19.26 340,19.33 | 403.7,14.9 401,15.7 393.7,16.76 387.5,17.4 377.5,18.15 368.7,18.8 362.5,19.1 355,19.3 340,19.33", {16: [(393, "/")], 17: [(384, "/")], 18: [(240, "＞"), (375, "ｲ")]}),
    "chosen": ("379.5,20.3h 384.2,20.69 392.7,21.53 399.7,22.26 405,22.67 412,22.97 421.3,23.22 436.8,23.59 446.9,23.82 460.6,24.1 471.6,24.39 475,24.43 | 529.7,19.69 530.2,20.23 526,21 521.2,21.67 515.8,22.09 505.6,22.8 497.9,23.32 490.3,23.82 484.3,24.15 479.2,24.34 475,24.43",
               {20: [(527, "|")], 21: [(381, "∧"), (519, "/")], 22: [(397, "＼"), (510, "/")], 23: [(411, ")>｡"), (500, "ｲ")], 24: [(440, "＞.　_／")]})}
TILTED = "249,15h 254,16h 265,17.1h 278,17.75h 289,18.1 300,18.55 312,18.9 325,19.2 335,19.4 342,19.48 | 400,13.6h 399,14.6h 396,15.6h 391,16.6 384,17.2 376,17.8 367,18.4 358,18.95 350,19.3 342,19.48"
BESIDE = {"422": [(14, 260, "__,,.､vヽ`/"), (15, 213, "l￣∧")], "398": [(19, 281, "うぅ=‐-"), (19, 331, "-‐=≦")]}  # what else lies along the level side there: neck and collar
look = lambda line, rows, under=None, near=(): J.faults(J.read(line, under), [(r, x, m) for r, v in rows.items() for x, m in v], near)
LEANING = {"right": "75,9 86,10 92,11 106,12 115,12.5 124.5,13 129,13.25 | 214,9.4 207,10 197.5,11 184,12 167.5,12.5 155,12.75 139,13 129,13.25",
           "left": "67,9.8 71,10.9 73,12 74,13.3 87.5,14.2 110,15.04 130,15.46 150,15.83 162,16.08 | 235,9.7 232.5,10.67 229,11.57 222.5,12.5 212.5,13.5 202.5,14.14 186,14.97 175,15.46 162,16.08"}
UPRIGHT = "62,9 72,10 77,11 86,12 102,13 117,13.4 136,14 147.5,14.5 | 223,9 220,10 216,11 206,12 192,13 175,13.5 160,14 147.5,14.5"
for flat, line in LEANING.items():
    q = J.read(line)
    puts = [p.split() for p in J.offer(q) if p.strip().startswith("put ")]
    said = [p for p in puts if p[1].startswith("chin")]
    check(f"leaning head: the {flat} side is the level one", J.leaned(q) == flat, J.leaned(q))
    line_ = J.incline.heights(J.underside(q))  # it rises 19 to 27 degrees there, falls 20: neither a floor nor a slash has that slope
    check(f"leaning head, {flat}: a slow level side comes in groups of its slope, each on the line", said and all(p[5] in J.incline.ALL and J.incline.lies(p[5], int(p[3]), int(p[2]), line_) for p in said) and any(p[5] in (J.incline.RISING if flat == "right" else J.incline.FALLING) for p in said), said)
    check(f"leaning head, {flat}: the offered chin is not named", not any("[CHIN]" in f or "[JAW JOIN]" in f for f in J.faults(q, [(int(p[2]), int(p[3]), p[5]) for p in puts])), puts)
check("leaning head: a tip hanging alone under the level side is named", any("hangs alone" in f for f in look(LEANING["right"], {10: [(77, "∧"), (200, "/")], 11: [(92, "＼"), (191, "ｲ")], 12: [(109, "＼"), (150, "＿／")], 13: [(121, "＞")]})))
check("upright head: `＞＜` in a row of its own is no hanging tip", J.leaned(J.read(UPRIGHT)) is None and not any("hangs" in f for f in look(UPRIGHT, {13: [(106, ")>｡"), (175, "イ")], 14: [(131, "＞"), (149, "＜")]})))
for k, (line, rows) in SOURCES.items():
    if k == "422":  # its cheek carries `∧` in two rows: the artist's own, the tool only says so
        got = [s for s in look(line, rows, None, BESIDE[k]) if "HATS" not in s]
    else:
        got = look(line, rows, None, BESIDE.get(k, ()))
    if k in BESIDE:
        check(f"the level side of {k} would be open without its collar", any("[JAW GAP]" in s for s in look(line, rows)), look(line, rows))
    check(f"the artist's jaw {k} passes", not [s for s in got if not s.startswith("[CHIN]")], got)
line, rows = SOURCES["chosen"]
for name, l, r, want in (("a stroke far from the line, though it runs on", TILTED, {17: [(378, "/")], 18: [(276, "＼"), (361, "／")], 19: [(297, "＞"), (344, "＜")]}, "R19 `＞` (left) lies 9 dots outside"),
                         ("a tip that hangs under its line", TILTED, {17: [(378, "/")], 18: [(270, ")>｡"), (361, "／")], 19: [(292, "＞"), (336, "_／")]}, "R19 `＞` (left)"),
                         ("one mark that does not join", line, {**rows, 23: [(411, ")>｡"), (488, "イ")]}, "[JAW JOIN]"),
                         ("three dotted rows", "110,8 114,9 121,10 129,11 139,12 163,13 200,14 | 292,9 283,10 269,11 250,12 220,13 200,14", {9: [(110, "‘,")], 10: [(117, "‘,")], 11: [(125, "‘,")]}, "[JAW DOTS] left R09-11"),
                         ("a mark far off with no neighbour", "110,8 114,9 121,10 129,11 139,12 163,13 200,14 | 292,9 283,10 269,11 250,12 220,13 200,14", {9: [(97, "|")]}, "outside the jaw")):
    got = look(l, r)
    check(f"{name} is named", any(want in s for s in got), got)
check("a whole line may cut a soft curve by some dots", not [s for s in look(TILTED, {17: [(378, "/")], 18: [(296, "＼"), (361, "／")], 19: [(317, "＞"), (344, "＜")]}) if "(left)" in s])
check("on the line there is nothing to say", not look(TILTED, {17: [(378, "/")], 18: [(287, ")>｡"), (358, "／")], 19: [(321, "＞"), (342, "＜")]}))
for flat in (40, 44, 48):
    lying = f"180,8 186,9 194,10 202,11 {202 + flat},12 {204 + flat},12.2 | 330,8 322,9 310,10 290,11 {218 + flat},12 {204 + flat},12.2"
    off = lambda m: [s for s in look(lying, {11: [(202, m)]}) if "OFF" in s]
    check(f"`＼__` lies on a side of {flat} dots, a bare `＼` does not", not off("＼__") and off("＼"), (off("＼__"), off("＼")))
# the bare face among finished ones
with tempfile.TemporaryDirectory() as t:
    T.bare_sheet([(3, 40, "xf劣ミ"), (4, 48, "(沙)"), (3, 140, "xf劣ミ"), (4, 148, "(沙)"), (9, 90, "＞"), (9, 130, "＜")], Path(t) / "b.png")
    from PIL import Image
    with Image.open(Path(t) / "b.png") as im:
        cell = im.width // 6
        high = im.height // 4
        full = [im.convert("L").crop((i % 6 * cell, i // 6 * high + 16, (i % 6 + 1) * cell, (i // 6 + 1) * high)).getextrema()[0] < 128 for i in range(12)]
        check("nine finished faces, yours twice and once large", full == [True] * 11 + [False] and im.convert("L").crop((0, 2 * high + 40, 2 * cell, 4 * high)).getextrema()[0] < 128, full)
        check("both of yours are the same", im.crop((2 * cell, 16, 3 * cell, high)).tobytes() == im.crop((2 * cell, high + 16, 3 * cell, 2 * high)).tobytes())
faces = json.loads((E.RES / "bare_faces.json").read_text(encoding="utf-8"))["faces"]
check("a bare face stays inside its tile", all(r >= 0 and x >= 0 for f in faces for r, x, _ in f["marks"]) and sum(f["tilted"] for f in faces) == 3)
# what is offered
rows_ = {(q["row"], q["side"]): q["marks"] for q in J.fits(J.read(line))}
kept = [(21, "left", "∧", 381), (22, "left", "＼", 397), (21, "right", "/", 519), (22, "right", "/", 510), (23, "right", "ｲ", 500)]
gone = [k for k in kept if not any(m["mark"] == k[2] and abs(m["x"] - k[3]) <= 6 for m in rows_.get(k[:2], []))]
check("the marks the artist chose are among the offers", not gone, (gone, {k: [(m["mark"], m["x"]) for m in v] for k, v in rows_.items()}))
kept_ = {}


def offered(jaw):
    """J.offer, reckoned once for each jaw: it is asked many times below"""
    key = json.dumps(jaw, sort_keys=True)
    if key not in kept_:
        kept_[key] = J.offer(jaw)
    return kept_[key]


FACES = {"front": ("110,8 114,9 121,10 129,11 139,12 163,13 200,14 211,14.3 | 292,9 283,10 269,11 250,12 220,13 211,14.3", None),
         "slender": ("113,12 118,13 126,14 133,15 151,16 185,17 210,17.7 | 297,13 289,14 277,15 260,16 235,17 210,17.7", None),
         "tilted": ("118,11.5 118,12 121,13 135,14 146,15 166,16.17 | 240,15.2 228,15.45 195,16.06 166,16.17", None),
         "from below": ("110,12 112,13 116,14 121,15 128,16.1 | 259,15.1 246,15.6 232,16", "128,16.1 180,17.05 200,18.9"),
         "hand before it": ("141,14 150,15 163,15.8 | 289,9 296,10 299,11 301,12 301,13.7", "163,15.8 180,16.2 207,16.4 245,16.2 280,15.8"),
         "one side": ("- | 292,9 283,10 269,11 250,12 220,13 211,14.3", None)}
plan_of = lambda said: [(int(q[2]), int(q[3]), q[5]) for q in (t.split(None, 5) for t in said if t.startswith("  put "))]
for name, (l, u) in FACES.items():
    try:
        jaw = J.read(l, u)
        said, v = "\n".join(offered(jaw)), J.close(jaw)
        mine = plan_of(offered(jaw))
        got = [s for s in J.faults(jaw, mine) if not s.startswith(("[CHIN]", "[JAW TIP]"))]
        ugly = [s for s in got if s.startswith("[JAW FORM]")]
        check(f"{name}: the jaw the tool puts together has none of the faults it names", mine and len(got) == len(ugly), (mine, got))
        check(f"{name}: an ugly form in it is said beside the offer, a kink is never in it", bool(ugly) == ("NOT ONE TO TAKE" in said) and "kink" not in str(ugly), (mine, ugly))
        check(f"{name}: no three dotted rows, no mark a finished jaw has not", not F.jaw_words({"jaw": jaw}, mine)[0] and "put jaw" in said, said)
        for r, p in ((r, p) for r, p in E.portions(E.smooth([(q[0], q[1] * 18) for q in jaw["under"]]))) if u else ():
            steep = abs(p[-1][1] - p[0][1]) > .6 * abs(p[-1][0] - p[0][0])
            low = [(r, x, t) for x, t in (J.slanting(p, r)[:1] if steep else J.floor_marks(__import__("numpy").array(p), r))]
            check(f"{name}: what is offered under the chin R{r:02d} may stand there", not J.faults({"under": jaw["under"]}, low) and not F.jaw_words({"jaw": jaw}, low)[0], (low, J.faults({"under": jaw["under"]}, low)))
    except SystemExit as e:
        check(f"{name}: read", False, e)
check("the chin of a head seen from below is its corner", J.tip(J.read(*FACES["from below"]))[2] == "corner", J.tip(J.read(*FACES["from below"])))
v = J.close(J.read(FACES["slender"][0]))
p = F.tip_of([{"row": v[0], "x": v[1], "text": "＞", "more": []}, {"row": v[0], "x": v[3], "text": "＜", "more": []}])
check("the two halves that are offered meet at the tip", abs(p[0] - 210) <= 3 and abs(p[1] - 17.7 * 18) <= 3, (v, p))
for wrong, want in (("110,12 128,16.1 200,15 | 259,15 232,16 200,16.2", "--under"), ("110,12 112,13 128,16 | 259,14 246,15 232,16", "do not meet")):
    try:
        J.read(wrong)
        check("a jaw that is no V is not refused without a way on", False)
    except SystemExit as e:
        check("the refusal says how to go on", want in str(e), e)


# through the commands: names, no eyes, tilted heads
def canvas(plan, tilt=0, eyes=True):
    d = Path(tempfile.mkdtemp())
    E.Image.new("RGB", (400 * 2, 20 * 18 * 2), "white").save(d / "source.png")
    eye = lambda side, x, down: {"side": side, "lid": 6, "iris": 7, "x": [x + 12, x + 40], "y": [118 + down, 142 + down], "lash": [[x, 112 + down], [x + 25, 108 + down], [x + 52, 112 + down]], "low": [[x, 116 + down], [x + 25, 113 + down], [x + 52, 116 + down]],
                                 "ring": [[x + 12, 114 + down], [x + 12, 136 + down], [x + 26, 142 + down], [x + 40, 136 + down], [x + 40, 114 + down]]}
    (d / "frame.json").write_text(json.dumps({"cols": 400, "rows": 20, "px": 2, **({"eyes": [eye("left", 120, 0), eye("right", 232, -tilt)]} if eyes else {})}), encoding="utf-8")
    (d / "lines.json").write_text("[]", encoding="utf-8")
    (d / "plan.txt").write_text(plan, encoding="utf-8")
    return d


# solid strokes: what the tool offers, what it names (Tera, 2026-12-28: no jaw of crumpled lines with dotted marks mixed in)
LITTLE = set("‘’,､｀'`-‐ー")
for name, (l, u) in FACES.items():
    said = "\n".join(t for t in offered(J.read(l, u)) if t.startswith(("  put jaw", "  jaw ")))
    marks_ = [m for m in re.findall(r"`([^`]+)` x", said) + re.findall(r"~0 (\S+)", said) if set(m) & LITTLE - {"､"} or m in ("､", "_､イ")]
    check(f"{name}: no little mark is offered for a jaw", not marks_, marks_)
DIRTY = {"from below": {12: [(109, "|")], 13: [(112, "|")], 14: [(112, "‘,")], 15: [(118, "‘,"), (230, "_､イ")], 16: [(126, "￣￣￣")]},
         "tilted": {12: [(118, "|")], 13: [(119, "＼")], 14: [(136, "＼")], 15: [(153, "＼"), (202, "＿､-‐")], 16: [(169, "￣￣")]},
         "hand before it": {14: [(134, "＼")], 15: [(150, "＼")], 16: [(167, "￣"), (189, "ー-"), (222, "-‐")]},
         "slender": {12: [(113, "|")], 13: [(110, "‘,")], 14: [(116, "‘,")], 15: [(134, "＼")], 16: [(153, ")>｡")], 17: [(185, "＞　 ＜")]}}
CLEAN = {"from below": {12: [(110, "|")], 13: [(114, "|")], 14: [(118, "|")], 15: [(123, "|"), (229, "＿／")], 16: [(127, "￣￣￣")]},
         "tilted": {12: [(118, "|")], 13: [(120, "＼")], 14: [(136, "＼")], 15: [(152, "＼__")], 16: []},
         "hand before it": {14: [(132, "＼")], 15: [(150, "＼")], 16: [(167, "￣￣")]},
         "slender": {12: [(113, "|")], 13: [(118, "|")], 14: [(121, "＼")], 15: [(139, "＼")], 16: [(155, "＼__")], 17: [(185, "＞　 ＜")]}}
for name in DIRTY:
    jaw = J.read(*FACES[name])
    says = lambda rows: [t for t in J.faults(jaw, [(r, x, t) for r, q in rows.items() for x, t in q]) if "DOTS" in t]
    check(f"{name}: little marks between solid strokes are named", says(DIRTY[name]), J.faults(jaw, [(r, x, t) for r, q in DIRTY[name].items() for x, t in q]))
    check(f"{name}: solid strokes are let be", not says(CLEAN[name]), says(CLEAN[name]))

JAW = "113,8 118,9 126,10 133,11 151,12 185,13 210,13.7 | 297,9 289,10 277,11 260,12 235,13 210,13.7"
BAD = "put {} 9 113 ~! ‘,\nput {} 10 120 ~! ‘,\nput {} 11 128 ~! ‘,\nput {} 12 149 ~! ｀丶､\n"
for names in (("jawL", "jaw2", "jaw3", "chin"), ("jL1", "jL2", "jL3", "ch"), ("p0", "p1", "p2", "p3")):
    d = canvas(BAD.format(*names))
    call("face", "--dir", d, "--nose", "205,9.2", "--mouth", "206,11.3", "--jaw", JAW, "--out", d / "f.png")
    said = call("make", "--dir", d, "--bare")
    check(f"a jaw is asked whatever it is called: {names[0]}", "[JAW] in no jaw on record" in said and "[JAW DOTS]" in said and "jaw 4 pieces" in said, said)
    check(f"names that say nothing are named: {names[0]}", ("[NAMES]" in said) == (names[0] != "jawL"), said)
d = canvas("put eyeL 6 120 ~0 斗劣ミ\nput x1 12 300 ~0 |\n")
said = call("make", "--dir", d, "--bare")
check("what was not asked is said", "jaw NOT: its line was not read" in said and "nose NOT" in said and "[FACE] nobody measured" in said, said)
d = canvas("put jaw 9 116 ~0 ‘,\n", eyes=False)
said = call("face", "--dir", d, "--jaw", JAW, "--out", d / "f.png")
check("a frame without eyes still gets its jaw measured, and says what is not", "only the jaw is measured" in said and "put jawL" in said and (d / "f.png").exists() and "STOP" not in said, said)
said = call("make", "--dir", d, "--bare")
check("`make` says that this frame knows no eyes", "knows no two eyes" in said and "STOP" not in said, said)
for tilt in (30, 60):
    d = canvas("put jawL 9 116 ~0 ‘,\nput nose 8 210 ~0 ,\nput mouth 10 190 ~0 ､　,\n", tilt=tilt)
    said = call("face", "--dir", d, "--nose", "215,7.6", "--mouth", "212,10.6", "--jaw", JAW, "--out", d / "f.png")
    check(f"a head tilted by {tilt} dots is measured along itself", "along the tilted face" in said and "do not follow" not in said and "STOP" not in said, said)
    check(f"and `make` goes on with it: {tilt}", "text:" in call("make", "--dir", d, "--bare"))
d = canvas("put jawL 9 116 ~0 ‘,\nput nose 8 210 ~0 ,\n")
said = call("face", "--dir", d, "--nose", "215,13.9", "--mouth", "212,10.6", "--jaw", JAW, "--out", d / "f.png")
check("places that do not follow each other are said, not stopped", "do not follow each other" in said and "STOP" not in said and "text:" in call("make", "--dir", d, "--bare"), said)
# strokes that run into each other: four jaws that lay row by row on the source and stood there as stairs, and the same ones drawn as whole lines
STAIRS = {"from below": (("[JAW JOIN]",), CLEAN["from below"]), "slender": (("[JAW JOIN]",), CLEAN["slender"]),
          "broad": (("[JAW GAP]",), {12: [(119, "|")], 13: [(119, "＼")], 14: [(136, "＼"), (251, "／")], 15: [(153, "＼__"), (232, "＜")]})}
FACES["broad"] = ("118,12 121,13 134,14 149,15 162,16 166,16.2 | 277,13.2 268,14 248,14.9 228,15.4", "166,16.2 180,16.1 195,15.9 215,15.7 228,15.4")
FACES["low corner"] = ("110,12 112,13 116,14 121,15 127,16 | 259,15.1 246,15.6 232,16", "127,16 140,16.1 180,16.2 215,16.1 232,16")
WHOLE = {"low corner": {12: [(114, "|")], 13: [(114, "|")], 14: [(114, "|")], 15: [(115, "＼＿＿＿＿＿＿＿／")]},
         "slender": {12: [(119, "|")], 13: [(119, "|"), (290, "/")], 14: [(119, "＼"), (282, "/")], 15: [(136, "＼"), (265, "／")], 16: [(153, "＼"), (249, "イ")], 17: [(174, "＞"), (200, "__"), (226, "＜")]},
         "broad": {11: [(120, "|")], 12: [(120, "|")], 13: [(120, "＼"), (267, "/")], 14: [(137, "＼"), (250, "／")], 15: [(154, "＼＿＿__"), (234, "＜")]}}
says = lambda name, rows: J.faults(J.read(*FACES[name]), [(r, x, t) for r, q in rows.items() for x, t in q])
for name, (want, rows) in STAIRS.items():
    got = says(name, rows)
    check(f"{name}: strokes that do not run on are named", all(any(t.startswith(w) for t in got) for w in want), got)
for name, rows in WHOLE.items():
    got = [t for t in says(name, rows) if t.startswith(("[JAW JOIN]", "[JAW GAP]"))]
    check(f"{name}: whole lines are let be", not got, got)
for name, (l, u) in FACES.items():
    line = {}
    for r, x, t in plan_of(offered(J.read(l, u))):
        line.setdefault(t, []).append((r, x))
    steps = [b[1] - a[1] for a, b in zip(line.get("|", []), line.get("|", [])[1:]) if b[0] == a[0] + 1]
    check(f"{name}: an upright that is offered stands right under the upright", not any(1 < abs(k) < 40 for k in steps), line)
# the way of the first tool: the line, then one whole chin that can lie on it, then cheeks whose bends are marks of finished jaws
BENT = ("込", ")>｡", ")ｈ､", "イ", "ｲ", "ｨf{", ".ィ(", ".ｨi｢")
for name in ("front", "slender"):
    said = offered(J.read(*FACES[name]))
    check(f"{name}: the line comes first, then the chin, then the cheeks", [t[0] for t in said if t[:2] in ("1 ", "2 ", "3 ")] == ["1", "2", "3"], said[:9])
    check(f"{name}: the chins that can lie there are named", len(J.chins(J.read(*FACES[name]))) >= 2, J.chins(J.read(*FACES[name])))
    check(f"{name}: a cheek that lies down has marks that bend in themselves", any(t.startswith(BENT) for _, _, t in plan_of(said)), plan_of(said))
check("a tilted jaw is offered a chin with a level line, no narrow tip", {k for k, _ in J.chins(J.read(*FACES["broad"]))} == {4, 5, 8}, J.chins(J.read(*FACES["broad"])))
d = canvas("put jawL 9 116 ~0 |\n")
said = call("face", "--dir", d, "--nose", "205,9.2", "--mouth", "206,11.3", "--jaw", JAW, "--out", d / "f.png")
check("the line is shown alone, and the chins that can lie on it", "stands alone on white" in said and (d / "f.chins.png").exists(), said)
check("no hat above a hat", "\n".join(s for s in offered(J.read(*FACES["from below"])) if s.startswith("  put")).count("∧") <= 1, offered(J.read(*FACES["from below"])))  # one `∧` between an upright and `＼` stands in four jaws the owner let through
# the mouth by its corners
for marks, bad_ in (("､__,", True), ("‘　　　’", False)):
    d = canvas(f"put mouth 10 {196 if bad_ else 188} ~! {marks}\n")
    said = call("face", "--dir", d, "--nose", "205,9.2", "--mouth", "188,10.3 226,10.3", "--jaw", JAW, "--out", d / "f.png") + call("make", "--dir", d, "--bare")
    check(f"the width of a mouth is measured: {marks}", ("dots wide, the source" in said) == bad_ and ("[MOUTH LINE]" in said) == bad_ and "STOP" not in said, said)
check("a mouth of one point still goes", "STOP" not in call("face", "--dir", d, "--mouth", "206,10.3", "--jaw", JAW, "--out", d / "f.png") and "mouth_ends" not in json.loads((d / "face.json").read_text(encoding="utf-8")))
check("four points are no mouth", "both corners" in call("face", "--dir", d, "--mouth", "1,2 3,4 5,6 7,8", "--jaw", JAW, "--out", d / "f.png"))
# the place of the mouth: the line from the middle of the eyes to the chin that was drawn, not the x of the source
import proportion as F
eye_ = {"mid": 200.0, "from": (200.0, 180.0), "span": 150}
check("a chin in its place carries nothing with it", F.shift(eye_, (210, 360), (210, 362), 280) < .2)
check("a chin a few dots off leaves the mouth where the source has it", F.shift(eye_, (210, 360), (220, 360), 270) == 0)
check("the floor mark is the tip", F.tip_of([{"row": 19, "x": 208, "text": "＞", "more": []}, {"row": 19, "x": 229, "text": "__", "more": []}, {"row": 19, "x": 276, "text": "＜", "more": []}])[0] == 234)
check("a chin drawn 20 dots right carries the mouth halfway along", 9 < F.shift(eye_, (210, 360), (230, 360), 270) < 11)
check("without a chin nothing is moved", F.shift(eye_, (210, 360), None, 270) == 0)
for ends in ([(188, 185), (226, 185)], [(188, 194), (226, 194)], [(188, 200), (226, 192)]):
    got = F.mouths(ends)
    check(f"pairs lie on both corners {ends}", len(got) >= 2 and all(abs(r * T.E.ROW + F.middle(t)[0] - y) <= 5 and abs(x + F.middle(t)[1 + k] - ex) <= 1.5 for _, _, two in got for k, ((r, x, t), (ex, y)) in enumerate(zip(two, ends))), got)
at_ = F.seated([(10, 116, "|"), (10, 290, "/")], [(10, 186, "‘"), (10, 222, "’")])
check("a seated mouth leaves only blanks that can be written", at_ and not any(set(T.E.blanks(b - a)) - set("　 ") for a, b in ((116 + T.E.width("|"), at_[0][1]), (at_[0][1] + T.E.width("‘"), at_[1][1]), (at_[1][1] + T.E.width("’"), 290))), at_)
low = "put jawL 9 116 ~0 |\nput chin 14 {0} ~! ＞　　＜\nput mouth 10 183 ~! ‘　　　’\n"
for at0 in (184, 230):
    d = canvas(low.format(at0))
    call("face", "--dir", d, "--mouth", "188,10.3 226,10.3", "--jaw", JAW, "--out", d / "f.png")
    said, made = call("mouth", "--dir", d, "--out", d / "m.png"), call("make", "--dir", d, "--bare")
    check(f"T mouth lays the pairs into the drawn face {at0}", (d / "m.png").exists() and said.count("put mouthL") >= 2 and "STOP" not in said, said)
    check(f"the mouth goes with the drawn chin {at0}", ("because the chin was drawn" in said) == (at0 == 230) and ("the mouth goes with it" in made) == (at0 == 230), made.split("\n", 4)[-1][:1500])
d = canvas("put mouth 10 190 ~! ‘　　　’\n")
call("face", "--dir", d, "--jaw", JAW, "--out", d / "f.png")
check("a mouth nobody measured is named, last of all", "[MOUTH]" in (said := call("make", "--dir", d, "--bare")) and "NOT YET A FACE TO SHOW" in said, said)
check("T mouth asks for the corners", "read both corners" in call("mouth", "--dir", d))
# the artist's own redrawing of a leaning chin over its source: one corner mark a row, skin between
OWN = ("168,14h 170,15h 171,15.8 172,16.5 175,17.1 186,18 203,19.1 217,19.8 228,20.25 | 354,15h 350,16.4h 340,17.6h 326,18.3", "228,20.25 237,20.25 258,20.0 278,19.5 296,19.15 310,18.75 326,18.3")
own, drawn = J.read(*OWN), [(17, 169, "∧"), (18, 187, "＼"), (19, 203, "＼"), (20, 225, ">＜"), (19, 283, "＜"), (18, 315, "イ")]
check("the artist's chin of single corner marks passes", not J.faults(own, drawn), J.faults(own, drawn))
check("a chin whose lower end is the point leans as well", J.as_lean(own)[1] == "right")
free = J.lone(own)
check("the tool lays that chin itself, within ten dots", free and free[0][2] == ">＜" and abs(free[0][1] - 225) <= 3 and free[1][0] == 19 and free[1][2] == "＜" and abs(free[1][1] - 283) <= 10, free)
check("it is offered beside the ready jaw, not inside it", any("corner by corner" in q and "`＜` R19" in q for q in J.offer(own)) and not any(q.startswith("  put") and "＜" in q for q in J.offer(own)))
other = {{"left": "right", "right": "left", "under": "under"}[k]: [[600 - p[0], *p[1:]] for p in (q[::-1] if k == "under" else q)] for k, q in own.items()}
check("the same chin the other way round", J.as_lean(other)[1] == "left" and J.lone(other)[1][2] == "＞", J.lone(other))
check("the tip alone, with nothing on the slow side, does not pass", J.faults(own, [q for q in drawn if q[2] not in ("＜", "イ")]), "")
check("a corner mark beside its line does not pass", any("[JAW OFF] R19" in q for q in J.faults(own, [*drawn[:4], (19, 246, "＜"), drawn[5]])), J.faults(own, [*drawn[:4], (19, 246, "＜"), drawn[5]]))
check("an upright head gets no such chin", J.lone(J.read(UPRIGHT)) is None)
check("the closed line of a large face is let be", not T.W.things({"mouth": [(8, 140, "'ー-‐'")]}, []))
print(f"{ok} passed, {bad} failed")
sys.exit(bool(bad))
