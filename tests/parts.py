"""Which part of the face a piece belongs to, and what follows from it: the job of the lash row, both eyes on one sheet, what `T try` takes off the text, held rows, the jaw of a leaning head, the mouth. The faces are the finished ones of real.json. Run: py -3 -X utf8 tests/parts.py"""
import contextlib, io, json, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "aa-maker" / "scripts"))
sys.dont_write_bytecode = True
from PIL import Image

import aa_tool as T, diary as Q, engine as E, eyekind as Y, jaw as J, proportion as F

ok = bad = 0


def check(name, good, what=""):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    if not good:
        print("FAIL", name, "|", str(what)[:900])


REAL = json.loads((HERE / "real.json").read_text(encoding="utf-8"))
pieces = lambda text: [(n, int(r), int(x), t) for n, r, x, t in re.findall(r"^put (\S+) (\d+) (-?\d+) ~\S+ (.+)$", text, re.M)]
plan = lambda q: {"put": [{"name": n, "row": r, "x": x, "text": t, "more": []} for n, r, x, t in q], "line": [], "run": [], "area": []}
lines = lambda q: "".join(f"put {n} {r} {x} ~! {t}\n" for n, r, x, t in q)


def canvas(frame, text="", face=None):
    d = Path(tempfile.mkdtemp())
    Image.new("RGB", (frame["cols"] * 3, frame["rows"] * 54), "white").save(d / "source.png")
    (d / "frame.json").write_text(json.dumps({**frame, "px": 3}), encoding="utf-8")
    (d / "plan.txt").write_text(text, encoding="utf-8")
    if face:
        (d / "face.json").write_text(json.dumps(face), encoding="utf-8")
    return d


def call(*words):
    out, was = io.StringIO(), sys.argv
    sys.argv = ["aa_tool.py", *map(str, words)]
    try:
        with contextlib.redirect_stdout(out):
            T.main()
    except SystemExit as e:
        out.write(f"\nSTOP {e}")
    finally:
        sys.argv = was
    return out.getvalue()


# --- the job of a lash row: read off all pieces of the eye, whatever they are called -----------------------------------
face = REAL["faces"]["D"]
frame, own = face["frame"], pieces(face["plan"])
other = {"eyeL10": "cornL", "eyeL10b": "irisL", "eyeR10": "irisR", "eyeR10b": "cornR", "eyeL11": "lowL", "eyeR11": "lowR"}
renamed = [(other.get(n, n), r, x, t) for n, r, x, t in own]
d = canvas(frame, lines(renamed), face["face"])
said = call("make", "--dir", d, "--bare")
check("an iris called `irisL` is an iris: neither missing nor another job", "[GAZE]" not in said and "[EYE TYPE]" not in said and "iris left" in said, said[:900])
check("a corner and a lower lash read by their place are eye, not jaw", re.search(r"\[NAMES\].*eye: cornL, cornR, lowL, lowR", said) and "jaw: corn" not in said and "[CORNER]" not in said, said[:900])
(d / "t.txt").write_text(lines([q for q in renamed if q[0].startswith(("eye", "iris", "corn"))]), encoding="utf-8")
said = call("try", "--dir", d, "--puts", d / "t.txt", "--out", d / "t.png")
check("`T try` says the same of it", "[EYE TYPE]" not in said and "STOP" not in said, said)

# --- the lid: inside the lash its height says nothing, under it it hangs -----------------------------------------------
low = [(k, s) for k, v in REAL["faces"].items() for s in T.eye_glyphs(v["frame"], plan(pieces(v["plan"]))["put"]) if "[LID LOW]" in s]
check("no finished face is said to have a hanging lid", not low, low)
thin = {**frame, "eyes": [{**e, "low": [[x, y + 2] for x, y in e["lash"]]} for e in frame["eyes"]]}
said = [s for s in T.eye_glyphs(thin, plan(own)["put"]) if "[LID LOW]" in s]
check("the same characters over a lash of two dots are", len(said) == 2, said)
offered = {g for s in said if "in the lash:" in s for g in re.findall("`(.)`", s.split("in the lash:")[-1])}
jobs = {g: j["n"] for j in Y.steps()["parts"]["eyes"]["jobs"] for g in j["glyphs"]}
check("and what is offered instead neither hangs nor does another job", offered and all(jobs.get(g, 2) == 2 for g in offered) and not any(
    "[LID LOW]" in s or "[EYE TYPE]" in s for g in offered for s in T.eye_glyphs(thin, plan([(n, r, x, t.replace("劣", g)) for n, r, x, t in own])["put"])), offered)
deep = {**frame, "eyes": [{**e, **{k: [[x, y + 6] for x, y in e[k]] for k in ("lash", "low", "ring")}} for e in frame["eyes"]]}
for e in T.eye_points(deep):
    m = Y.lash_mix(Y.FONT, e, 2)
    check("what would float over a low lash is named as such and not offered in the same breath", m["over"] and not set(m["over"]) & set(m["glyphs"]), m)

# --- names: a word names a thing, a code does not ----------------------------------------------------------------------
jaw = [q for q in own if q[0].startswith(("jaw", "chin")) and q[1] > 12]  # the highest mark stands beside its line
for name, there in (("stud", False), ("chokB", False), ("tipNeck", False), ("sideTip", False), ("jL1", True), ("m3", True), ("jawR", True), ("faceR", True)):
    got = {F.part(frame, face["face"], name, r, x, t) for _, r, x, t in jaw}
    check(f"`{name}` on the line of the jaw is {'the jaw' if there else 'something else'}", (got == {"jaw"}) if there else "jaw" not in got, got)
said = F.coverage(frame, face["face"], plan([(n.replace("jaw", "side").replace("chin", "tips"), r, x, t) for n, r, x, t in own]))
check("a jaw under strange names is not passed over in silence", "jaw NOT" in said[0] and "`sideL12`" in said[0], said)

brow = next(e for e in frame["eyes"] if e["side"] == "right")["lash"][1]
for above, name, want in (("# pins", "pB", None), ("# left hand", "f1", None), ("", "pB", "brow"), ("# right brow", "pB", "brow"), ("# face", "pB", "brow"), ("", "pinB", None)):
    d = canvas(frame, f"{above}\nput {name} 6 {brow[0]:.0f} ~0 ‐-\n", face["face"])
    T.read_plan(d / "plan.txt")
    parts, unnamed = F.label(frame, face["face"], T.read_plan(d / "plan.txt"))
    check(f"`{name}` over the eye under `{above}`", list(parts) == ([f"right {want}"] if want else ["the rest"]) and bool(unnamed) == (want == "brow" and "brow" not in above), (parts, unnamed))
d = canvas(frame, "# left eye: lash, iris\n" + "".join(f"put a{k} {r} {x} ~! {t}\n" for k, (n, r, x, t) in enumerate(own) if n.startswith("eyeL")) + "# jaw\n" + "".join(f"put a{k} {r} {x} ~! {t}\n" for k, (n, r, x, t) in enumerate(own) if n.startswith(("jaw", "chin"))), face["face"])
said = call("make", "--dir", d, "--bare", "--out", d / "c.txt")
check("a comment names the eye and the jaw as well as a name does", "[NAMES]" not in said and re.search(r"eyes 4 rows.*jaw 11 pieces", said) and "left eye without" not in said, said[:900])

# --- both eyes on one sheet, and what is taken off the text ------------------------------------------------------------
d = canvas(frame, face["plan"], face["face"])
call("make", "--dir", d, "--bare", "--out", d / "aa.txt")
eyes = [q for q in own if q[0].startswith("eye")]
(d / "t.txt").write_text("= one\n" + lines(eyes) + "= two\n" + lines([(n, r, x, t.replace("劣", "尖")) for n, r, x, t in eyes]), encoding="utf-8")
seen = []
cleared = T.cleared
T.cleared = lambda *a: (got := cleared(*a), seen.append((a[4], [p.copy() for p in got[0]])))[0]
said = call("try", "--dir", d, "--puts", d / "t.txt", "--out", d / "t.png")
check("candidates that differ in both eyes show both", "[ONE PART]" not in said and all(sum("尖" in t or "劣" in t for *_, t in got) == 2 for _, got in seen[-1][0]), said)
mouths = "= one\nput mouthL 14 197 ~! ‘\nput mouthR 14 226 ~! ’\n= two\nput mouthL 14 196 ~! `\nput mouthLow 15 176 ~! ､\nput mouthR 14 226 ~! ’\n= three\nput mouthL 14 196 ~! `\nput mouthLow 15 215 ~! ､\nput mouthR 15 285 ~! ’\n"
(d / "t.txt").write_text(mouths, encoding="utf-8")
said = call("try", "--dir", d, "--aa", d / "aa.txt", "--puts", d / "t.txt", "--out", d / "t.png")
pages = seen[-1][1]
ink = lambda page, r, x, w: sum(page.convert("L").crop((x, r * E.ROW, x + w, (r + 1) * E.ROW)).histogram()[:128])
check("a mouth between two jaw marks takes no jaw mark off", [ink(p, 15, 261, 16) > 0 for p in pages] == [True] * 3 and ink(pages[0], 15, 176, 20) == ink(pages[2], 15, 176, 20) > ink(pages[1], 15, 176, 20), said)
check("what it does lie on is named", re.search(r"two: R15 x 17\d `\)` \(jaw\)", said) and "one: R" not in said, said)
check("the old mouth makes room", ink(pages[0], 14, 194, 40) == 0, ink(pages[0], 14, 194, 40))
T.cleared = cleared

# --- held rows are looked at like drawn ones ---------------------------------------------------------------------------
tags = lambda said: sorted(re.findall(r"^\[(?:EYE|GAZE|CORNER|TWO|LID|JAW|FACE|CHIN|MOUTH|NOSE)[A-Z ]*\]", said.replace("[FACE DOT]", ""), re.M))
specks = lambda said: sum(map(int, re.findall(r"^\[GAP\] (\d+) width dots beside eyes", said, re.M))) + sum(len(re.findall(r"R\d+ x \d+", v)) for v in re.findall(r"^\[FACE DOT\].*", said, re.M))  # what `make` has just set [GAP] names with its neighbours, what is held [FACE DOT]
moved = [(n, r, x + 9 * (n == "eyeL10b"), t) for n, r, x, t in own]
(d / "plan.txt").write_text(lines(moved), encoding="utf-8")
drawn = call("make", "--dir", d, "--bare", "--out", d / "all.txt", "--fresh")
(d / "plan2.txt").write_text("put hairL 2 20 ~! ／\nhold all.txt 8-17\n", encoding="utf-8")
kept = call("make", "--dir", d, "--bare", "--plan", d / "plan2.txt", "--out", d / "kept.txt", "--fresh")
check("a face in held rows earns the notices it has when it is drawn", "[GAZE]" in tags(drawn) and tags(kept) == tags(drawn) and "jaw NOT" not in kept, (tags(drawn), kept[:900]))
check("its width dots are named in both rounds, each once", specks(drawn) == specks(kept) == 2, (specks(drawn), specks(kept)))
(d / "alone.txt").write_text((d / "all.txt").read_text(encoding="utf-8"), encoding="utf-8")
(d / "plan2.txt").write_text("put hairL 2 20 ~! ／\nhold alone.txt 8-17\n", encoding="utf-8")
kept = call("make", "--dir", d, "--bare", "--plan", d / "plan2.txt", "--out", d / "kept.txt", "--fresh")
check("a text without a plan of its own is read by the newest of the folder that names its pieces", tags(kept) == tags(drawn), kept[:900])
for f in d.glob("*.made.txt"):
    f.unlink()
kept = call("make", "--dir", d, "--bare", "--plan", d / "plan2.txt", "--out", d / "kept.txt", "--fresh")
check("without any the eyes are found by their place", "[GAZE]" in kept and "eyes NOT" not in kept, kept[:900])
(d / "plan2.txt").write_text(lines(moved) + "hold all.txt 8-17\n", encoding="utf-8")
kept = call("make", "--dir", d, "--bare", "--plan", d / "plan2.txt", "--out", d / "kept.txt", "--fresh")
check("what is drawn and held is counted once", re.search("eyes [^|]*", kept)[0] == re.search("eyes [^|]*", drawn)[0], (kept[:500], drawn[:500]))

# --- a neck is known, there is only no rule of its own for it ----------------------------------------------------------
(d / "plan.txt").write_text(lines(own) + "put neckL 18 190 ~! |\n# neck\nput k1 18 240 ~! |\n# hair\nput k2 2 20 ~! ／\nput zz 3 20 ~! ／\n# left\nput navel 3 90 ~! ／\n", encoding="utf-8")
said = call("make", "--dir", d, "--bare", "--out", d / "n.txt", "--fresh")
check("a neck, by its name or its comment, is no piece known as nothing", "known as no thing" in said and re.search("sleeves: navel \\(", said) and "others, without rules of their own" in said, said[-1500:])

# --- the jaw of a leaning head ------------------------------------------------------------------------------------------
LEAN = {"left": [[295.0, 13.75, True], [303.0, 14.15, True], [312.0, 14.45, True], [319.0, 14.67, True], [334.0, 14.93, False], [345.0, 15.1, False], [357.0, 15.23, False], [369.0, 15.35, False], [379.0, 15.4, False]], "right": [[411.5, 10.8, False], [412.3, 11.5, False], [411.0, 12.5, False], [408.0, 13.0, False], [400.0, 13.85, False], [392.5, 14.5, False], [385.0, 15.2, False], [379.0, 15.4, False]]}
WIDER = {"left": [[322.0, 14.6, True], [331.0, 15.4, False], [345.0, 15.95, False], [362.0, 16.3, False], [390.0, 16.6, False], [410.0, 16.7, False], [434.0, 16.72, False]], "right": [[463.0, 12.8, False], [462.0, 13.6, False], [458.0, 14.3, False], [452.0, 15.0, False], [446.0, 15.8, False], [440.0, 16.45, False], [434.0, 16.72, False]]}
SIDE = [(11, 410, "|"), (12, 410, "|"), (13, 402, "/"), (14, 323, "＞")]
said = lambda jaw, marks: " ".join(J.faults(jaw, marks))
one, two = said(LEAN, SIDE + [(14, 369, "＿／")]), said(LEAN, SIDE + [(14, 369, "＿"), (14, 385, "／")])
check("a tip written as one piece or as two gets the same answer", one == two == "", (one, two))
for x in (350, 353, 356, 361, 369):
    check(f"the floor of a tip closed a row above it, at {x}", "[JAW" not in said(LEAN, SIDE + [(14, x, "＿"), (14, 385, "／")]), said(LEAN, SIDE + [(14, x, "＿"), (14, 385, "／")]))
check("a floor that runs up to the hair closes a leaning jaw, no corner is missed", said(LEAN, SIDE[:3] + [(14, 324, "＿＿"), (14, 369, "＿／")]) == "", said(LEAN, SIDE[:3] + [(14, 324, "＿＿"), (14, 369, "＿／")]))
check("a lone corner with a wide blank beside it is named", "[JAW GAP]" in said(LEAN, SIDE + [(14, 379, "_／")]), said(LEAN, SIDE + [(14, 379, "_／")]))
under = {**LEAN, "left": [[x, r, x < 350] for x, r, _ in LEAN["left"]]}
check("where hair lies over that corner none is missed", "a pot" not in said(under, SIDE[:3] + [(14, 324, "＿＿"), (14, 369, "＿／")]))
hung = J.lean_chin(under)[2]
check("and none is offered: the floor runs up to the hair", [m[0] for _, _, m in hung] == ["／", "＿"] and abs(hung[1][1] - 350) <= 8 and hung[1][1] + E.width(hung[1][2]) == hung[0][1], hung)
one, two = (" ".join(J.form(LEAN, [{"row": r, "x": x, "mark": m, "side": "right", "hidden": False} for r, x, m in [(13, 402, "/"), *tip, (15, 366, "＜")]])) for tip in ([(14, 369, "＿／")], [(14, 369, "＿"), (14, 385, "／")]))
check("a floor in the middle of a cheek is a kink, in one piece and in two", "R13-14 right" in one and "R13-14 right" in two, (one, two))
ready = [q.split(None, 5) for q in map(str.strip, J.offer(WIDER)) if q.startswith("put ")]
chin = sorted((int(q[3]), int(q[3]) + E.width(q[5]), q[5]) for q in ready if q[1].startswith("chin"))
blank = [b[0] - a[1] for a, b in zip(chin, chin[1:])]
check("the ready chin of a leaning head is one line without a hole", [q[2] in J.incline.FALLING for q in chin] == [True, False] and set(chin[1][2]) == {"＿"} and max(blank) <= J.incline.APART, chin)  # 34, 18, 10 degrees, then level
long = {"left": [[295.0, 14.6, True], [310.0, 14.62, False], [434.0, 14.7, False]], "right": [[463.0, 10.8, False], [462.0, 11.6, False], [458.0, 12.3, False], [452.0, 13.0, False], [446.0, 13.8, False], [440.0, 14.45, False], [434.0, 14.7, False]]}
check("a side that lies level stays a floor", J.slow_side(long, "left") is None and any("＿" in t for _, _, t in J.lean_chin(long)[2]), J.lean_chin(long))
TURNS = {"left": [[593.0, 21.6, True], [633.0, 24.41, False], [661.4, 24.57, False], [680.0, 24.44, False], [700.0, 24.21, False], [725.7, 23.83, False], [748.6, 23.48, False], [757.0, 23.24, False]], "right": [[770.0, 20.38, False], [766.4, 21.49, False], [761.4, 22.84, False], [757.0, 23.24, False]]}
got = J.lean_chin(TURNS)
check("a side that comes up at 7, 12, 15 degrees is no floor and no slash", got and [t for _, _, t in sorted(got[2], key=lambda q: q[1])][-1] in J.incline.ONWARD and "".join(t for _, _, t in got[2]).count("''^｀") == 1 and all(t in J.incline.ALL for _, _, t in got[2]), got)
bent = [q for v in got[1].values() for q in v] + got[2]
check("and nothing is said of it", not re.search(r"JAW (OFF|DOTS|FORM|GAP|JOIN)", said(TURNS, bent)), said(TURNS, bent))
hill = [q for v in got[1].values() for q in v] + [(24, 648, "‐-‐=''^｀"), (23, 703, "__,,.､vヽ`")]
check("a climb that lies down again between two groups is named as a hill", "a hill the source does not have" in said(TURNS, hill), said(TURNS, hill))
check("the same group on a level stretch is named", "another slope or height" in said(long, [(13, 446, "/"), (14, 380, "__,,.､vヽ`")]), said(long, [(13, 446, "/"), (14, 380, "__,,.､vヽ`")]))
check("the offer says how steep the low part is, stretch by stretch", any("by its slope" in q and "°" in q for q in J.offer(TURNS)))
check("nothing is said of the ready jaw", said(WIDER, [(int(q[2]), int(q[3]), q[5]) for q in ready]) == "", said(WIDER, [(int(q[2]), int(q[3]), q[5]) for q in ready]))
SHEER = {"left": [[334, 11.2, True], [345, 12.1, True], [357, 12.8, False]], "right": [[434, 8.2, False], [436, 9, False], [436, 9.6, False], [434, 10.4, False], [432, 11.2, False], [430, 11.8, False]],
         "under": [[357, 12.8, False], [368, 12.8, False], [380, 12.7, False], [395, 12.6, False], [410, 12.3, False], [421, 12.1, False], [430, 11.8, False]]}
SINKS = {"left": [[593.0, 21.6, True], [605.0, 22.4, True], [617.0, 23.4, True], [630.0, 24.3, True], [637.0, 24.6, False]], "right": [[770.0, 17.0, False], [772.5, 18.0, False], [773.5, 19.0, False], [772.0, 20.0, False], [769.0, 21.0, False], [765.0, 22.0, False], [762.0, 23.0, False], [758.0, 23.4, False]], "under": [[637.0, 24.6, False], [670.0, 24.55, False], [700.0, 24.3, False], [730.0, 23.95, False], [750.0, 23.6, False], [758.0, 23.4, False]]}
side = J.as_lean(SINKS)
check("a cheek, a corner and a falling line under it are one leaning jaw", side[1] == "left" and set(side[0]) == {"left", "right"} and J.as_lean({**SINKS, "under": [[p[0], 24.0, False] for p in SINKS["under"]]})[1] is None, side)
got = J.lean_chin(SINKS)
low = sorted((r, x, x + E.width(m)) for r, x, m in got[2])
check("a level side that sinks away goes on a row lower, with the paper at the change", {r for r, _, _ in low} == {23, 24} and 0 <= low[0][1] - low[-1][2] <= J.LONE, low)
flat_ = [q for v in got[1].values() for q in v] + got[2]
check("nothing is said of that chin either", said(SINKS, flat_) == "", said(SINKS, flat_))
check("a second corner beside hidden points is a lock that was followed", J.two_corners(SINKS) == "left" and any("TWO CORNERS" in q for q in J.offer(SINKS)) and J.two_corners(LEAN) is None)
check("the line under that chin is not offered a second time", not any(q.strip().startswith("put jawU") for q in J.offer(SINKS)))
check("a sheer cheek is not offered as a wall the tool itself refuses", "NOT ONE TO TAKE" not in " ".join(J.offer(SHEER)), J.offer(SHEER)[-12:])

# --- the mouth ---------------------------------------------------------------------------------------------------------
wrong = []
for x in range(150, 172):  # whatever stands beside it, a pair that is offered can be written with blanks alone
    around = [(10, 90, "|"), (10, 290, "/")]
    two = F.seated(around, [(10, x, "､"), (10, x + 27, "'")])
    row = sorted((x, t) for _, x, t in around + (two or []))
    gaps = [(b[0] - a[0] - E.width(a[1])) for a, b in zip(row, row[1:])]
    wrong += [(x, g) for g in gaps if two and (E.width(E.blanks(g)) != g or set(E.blanks(g)) - set("　 "))]
check("no pair is offered beside a blank that cannot be written", not wrong, wrong)
face = dict(REAL["faces"]["D"]["face"])
x, y = face["mouth"]
d = canvas(frame, lines([m for m in own if not m[0].startswith("mou")]), face)
call("face", "--dir", d, "--mouth", f"{x + 17},{y} {x - 17},{y} {x + 2},{y + 1.3}")
now = json.loads((d / "face.json").read_text(encoding="utf-8"))
check("the third point of a mouth is its floor, whatever the order", now.get("mouth_ends") == [[x - 17, y], [x + 17, y]] and now.get("mouth_floor") == [x + 2, y + 1.3], now)
said = call("mouth", "--dir", d, "--out", d / "m.png")
check("an open mouth without its edge gets no finished mouth to copy, only the question for the edge", "once round" in said and "#" not in said and "put mouthC" not in said, said[:900])
check("marks need the edge they are laid on", "nobody read that" in call("mouth", "--dir", d, "--marks", f"{int(y)} ┐"))
check("a third point that is no floor is refused", "of three points" in call("face", "--dir", d, "--mouth", f"{x - 17},{y} {x + 17},{y} {x},{y - .2}"))

# an open mouth is one line round its opening: five edges read off line drawings; what was thrown together was sent back ("twisted"), what was joined was let through
import mouth as MO
EDGES = {"leaning laugh": "425,16.58 430,16.33 440,16 450,15.72 457,15.58 461,15.56 462,15.78 461.5,16.28 460,16.72 456.5,17.06 451,17.25 445,17.31 438,17.22 431,16.94",
         "small laugh": "125.8,12 126.4,11.91 133,11.93 140.3,12 146.4,12.07 152.7,12.19 149.8,12.43 146.4,12.63 142.6,12.77 138.9,12.82 135.7,12.77 131.2,12.57 128,12.31",
         "trembling": "110.9,12 112.6,11.89 115.9,11.82 119,11.94 121,11.83 126.4,11.92 130.3,12.09 133.7,12.22 139.8,12.28 144.8,12.36 145.6,12.52 144.4,12.71 139.8,12.82 134.8,12.78 129.8,12.68 122,12.6 115.3,12.48 112,12.31",
         "wide": "290,15.47 292,15.43 300,15.38 314,15.33 324,15.35 332.5,15.39 328,15.68 321.4,15.93 316,16.03 311,16.04 304,15.97 300,15.87 295,15.71 291.5,15.6"}
edge = {k: MO.outline([tuple(map(float, q.split(","))) for q in v.split()]) for k, v in EDGES.items()}
TOSSED = {"leaning laugh": [(15, 451, "┐"), (16, 424, "､"), (16, 453, "ノ"), (17, 436, "ー")], "trembling": [(11, 110, "_,､＿"), (12, 110, "(~-､ノ")]}
JOINED = {"leaning laugh": [(15, ["┐"]), (16, ["／", "ﾉ"]), (17, ["ー"])], "small laugh": [(12, ["「￣ﾉ"])], "trembling": [(11, ["_,__"]), (12, ["ヽ-､ノ"])], "wide": [(15, ["乂＿ノ"])]}
for k, v in TOSSED.items():
    check(f"marks that were tossed together are named: {k}", MO.bad(edge[k], v), MO.words(edge[k], v))
for k, v in JOINED.items():
    got = MO.lay(edge[k], v)
    ends_ = [min(x + int(E.ink(t)[1].min()) for _, x, t in got), max(x + int(E.ink(t)[1].max()) for _, x, t in got)]
    check(f"the marks that were chosen are laid so that they meet: {k}", not MO.bad(edge[k], got) and [(r, t) for r, _, t in got] == [(r, t) for r, ts in v for t in ts], (got, MO.words(edge[k], got)))
    check(f"and reach from corner to corner: {k}", abs(ends_[0] - edge[k][:, 0].min()) <= 6 and abs(ends_[1] - edge[k][:, 0].max()) <= 6, (got, ends_))
    back = MO.outline([tuple(q) for q in (edge[k] / (1, E.ROW))[::-1]])
    check(f"whichever way round it was read: {k}", all(abs(a_[1] - b_[1]) <= 1 for a_, b_ in zip(got, MO.lay(back, v))), (got, MO.lay(back, v)))
got = dict((t, x) for _, x, t in MO.lay(edge["leaning laugh"], JOINED["leaning laugh"]))
check("`┐` over `ﾉ` as the diary has it", 0 <= got["ﾉ"] - got["┐"] <= 3, got)
said = dict((n, m) for n, _, _, m in MO.lying(edge["leaning laugh"]))
check("a blunt corner gets the square mark, a flat stretch no square one", "┐" in [c for c, *_ in said["right corner"]] and not {"┐", "┌", "「"} & {c for n, m in said.items() if "corner" not in n for c, *_ in m}, said)
check("a pointed corner gets no square one", not {"┐", "┌", "「", "r", "f"} & {c for n, _, _, m in MO.lying(edge["wide"]) if "corner" in n for c, *_ in m})
three = F.seated([(16, 380, "＼"), (15, 500, "|")], [(15, 456, "┐"), (16, 422, "／"), (16, 459, "ﾉ")], 3, loose=True, whole=True)[0]
check("an open mouth moves as one piece", len({x - y_ for (_, x, _), y_ in zip(three, (456, 422, 459))}) == 1, three)
d = canvas(frame, lines([m for m in own if not m[0].startswith("mou")]), face)
brought = lambda k, by, up: " ".join(f"{float(q.split(',')[0]) + by:g},{float(q.split(',')[1]) + up:.2f}" for q in EDGES[k].split())  # by whole rows: the height in the row stays
there = brought("wide", x - 311, round(y - 15.6))
said = call("face", "--dir", d, "--mouth", there)
now = json.loads((d / "face.json").read_text(encoding="utf-8"))
check("eight points and more are the edge of an opening: corners and floor come out of it", len(now["mouth_line"]) == 14 and abs(now["mouth_ends"][1][0] - now["mouth_ends"][0][0] - 42.5) < .1 and now["mouth_floor"][1] == max(q[1] for q in now["mouth_line"]) and "stretch of the edge" in said, (now, said))
said = call("mouth", "--dir", d, "--out", d / "m.png")
check("T mouth says of every stretch what lies there", all(w in said for w in ("left corner", "upper lip, middle", "right corner", "floor", "degrees", "--marks")), said[:1500])
row_ = int(min(q[1] for q in now["mouth_line"]))
said = call("mouth", "--dir", d, "--marks", f"{row_} 乂＿ノ", "--marks", f"{row_} 乂 ノ", "--out", d / "m.png")
check("and lays what was chosen, each version by itself", said.count("put mouthA") == 2 and "乂＿ノ" in said and (d / "m.edge.png").exists(), said[:1500])
check("a row beside the mouth is refused", "does not touch the mouth" in call("mouth", "--dir", d, "--marks", f"{row_ + 6} 乂＿ノ"))
puts_ = lambda q: "".join(f"put mouth{k} {r} {x_} ~! {t}\n" for k, (r, x_, t) in enumerate(q))
up_ = round(y - 16.5)
call("face", "--dir", d, "--mouth", brought("leaning laugh", round(x) - 443, up_))
for what, q, bad_ in (("joined", MO.lay(edge["leaning laugh"], JOINED["leaning laugh"]), False), ("tossed", TOSSED["leaning laugh"], True)):
    q = [(r + up_, x_ + round(x) - 443, t) for r, x_, t in q]
    (d / "plan.txt").write_text(lines([m for m in own if not m[0].startswith("mou")]) + puts_(q), encoding="utf-8")
    said = call("make", "--dir", d, "--bare")
    check(f"make names a mouth that is torn and no other: {what}", ("[MOUTH JOIN]" in said) == bad_ and "STOP" not in said, (q, [s for s in said.split("\n") if "MOUTH" in s]))
check("the diary's open mouths are shown by their kind, not offered", (lambda s: all(w in s for w in ("leaning laugh", "trembling", "#368", "#251")) and "put " not in s)(call("forms", "mouth", "--out", d / "f.png")))

# --- the numbers of finished works ---------------------------------------------------------------------------------------
said = call("faces", "--dir", d, "--out", d / "f.png")
near = Q.nearest(Q.eyes_of(frame))
check("`T faces` names the works, not their place in the data", all(Q.number(f) in said for f in near) and all(Q.number(f) == f"#{f['work']}" for f in Q.faces() if "work" in f), said[-600:])
same = [(f["work"], p["work"]) for f in Q.faces() if "work" in f for v in Q.forms().values() for g in v for p in g["pieces"] if str(p["work"]) == str(f["work"])
        for body in ["".join(t.replace("　", "").replace(" ", "") for r in f["rows"] for _, t, _ in r["cl"])] if sum("".join(s.split())[:4] in body for s in p["rows"]) >= 2]
check("and these are the numbers of `T forms`", len(same) > 20, len(same))

# --- the size of the eyes, asked again -----------------------------------------------------------------------------------
d = Path(tempfile.mkdtemp())
Image.new("RGB", (600, 400), "white").save(d / "p.png")
save = ("eyes", "--save", d / "e.json", "--out", d / "e.png")
said = call(*save, "--image", d / "p.png", "--scales", ".8,.9")
check("a size without points asks for the points, not for boxes", "--lash-l" in said and "box" not in said, said)
LASH = lambda x: " ".join(f"{x + k * 8},{200 - v},{206 - v}" for k, v in enumerate((0, 6, 9, 9, 6, 0)))
IRIS = lambda x: " ".join(f"{x + a},{b}" for a, b in ((10, 204), (8, 214), (12, 226), (20, 232), (28, 226), (32, 214), (30, 204)))
call(*save, "--image", d / "p.png", "--lines", 2, "--lash-l", LASH(200), "--iris-l", IRIS(200), "--lash-r", LASH(320), "--iris-r", IRIS(320), "--also", "chin=280,300")
state = lambda: json.loads((d / "e.json").read_text(encoding="utf-8"))
first = state()
BIG = ('336,255,262 340,246,259 345,240,252 350,235,243 355,231,238 360,229,235 367,227,234 375,228,233 381,231,235 386,234,238', '346,250 349,258 354,264 362,267 369,263 372,260 373,254 373,246 369,235',
       '428,206,217 430,203,213 435,198,205 440,195,201 446,194,200 452,195,202 457,199,208 460,202,208', '430,216 432,222 436,229 441,231 446,227 448,221 447,212 443,201')  # eyes of a leaning head whose picture was drawn at 0.987
e = Path(tempfile.mkdtemp())
Image.new("RGB", (800, 805), "white").save(e / "p.png")
call("eyes", "--save", e / "e.json", "--out", e / "e.png", "--image", e / "p.png", "--lines", 2, "--lash-l", BIG[0], "--iris-l", BIG[1], "--lash-r", BIG[2], "--iris-r", BIG[3])
sizes = [p["scale"] for p in json.loads((e / "e.json").read_text(encoding="utf-8"))["places"]]
check("by itself it finds a size with a high iris too", any(abs(s / .987 - 1) < .04 for s in sizes), sizes)
said = call(*save, "--scales", "1.1,1.2")
now = state()
check("other sizes go with the points that are saved", "STOP" not in said and now["said"] == first["said"] and all(1.1 <= p["scale"] <= 1.2 for p in now["places"]) and "chin at" in said, said[:600])
call(*save, "--turns", "0,5")
check("and so do other turns", {p["turn"] for p in state()["places"]} == {0, 5})

print(f"{ok} passed, {bad} failed")
sys.exit(bool(bad))
