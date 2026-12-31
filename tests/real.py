"""Real pictures instead of invented ones: what finished faces, jaws, eyes and works earn no notice for, what planted faults must be named, and that nothing unread passes as looked at.
real.json holds numbers and marks only: four faces the artist let through, 23 jaws and five pairs of eyes of finished works. Run: py -3 -X utf8 tests/real.py

A notice is only worth its line when it tells the two apart. Before one is added or loosened: count it here on the finished ones and on the planted ones."""
import collections, contextlib, copy, io, json, random, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "aa-maker" / "scripts"))
sys.dont_write_bytecode = True
from PIL import Image

import aa_tool as T, checks as C, diary as Q, engine as E, jaw as J, manner as M, proportion as F, seat as Z, tidy as D, watch as W

ok = bad = 0


def check(name, good, what=""):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    if not good:
        print("FAIL", name, "|", str(what)[:700])


REAL = json.loads((HERE / "real.json").read_text(encoding="utf-8"))
tag = lambda s: re.match(r"\[([A-Z ]+)\]", s)[1] if s.startswith("[") else ""
pieces = lambda text: [(n, int(r), int(x), t) for n, r, x, t in re.findall(r"^put (\S+) (\d+) (-?\d+) ~\S+ (.+)$", text, re.M)]
plan = lambda q: {"put": [{"name": n, "row": r, "x": x, "text": t, "more": []} for n, r, x, t in q], "line": [], "run": [], "area": []}


def said(frame, face, q):
    p = plan(q)
    return [s for s in F.faults(frame, face, p) + T.eyes_said(frame, p) + Q.bare_corners(frame, p) if s.startswith("[")]


# --- four faces that were let through: silent as they are, and every planted fault has a name --------------------------
isjaw, isnose, ismouth, iseye = (lambda n, k=k: n.lower().startswith(k) for k in (("jaw", "chin"), "nose", "mou", "eye"))
IRIS = "(（{｛沙炒少代Vv乂ん)）}｝ソｿﾘリ;"
hits, asked = collections.Counter(), collections.Counter()
for k, v in REAL["faces"].items():
    frame, face, q = v["frame"], v["face"], pieces(v["plan"])
    own = said(frame, face, q)
    check(f"face {k}: a finished face earns none of the notices that say something is wrong", not [s for s in own if tag(s) in ("GAZE", "EYES", "EYE GLYPH", "EYE FLOOR", "EYE LID", "CHIN") or tag(s).startswith("JAW")], own)
    chin = max(r for n, r, *_ in q if isjaw(n))
    middle = face["chin"][0]
    left = lambda p: p[2] + E.width(p[3]) / 2 < middle
    move = lambda who, dr, dx: [(n, r + dr, x + dx, t) if who((n, r, x, t)) else (n, r, x, t) for n, r, x, t in q]
    rows = {e["side"]: e["iris"] for e in frame["eyes"]}
    mid = sum(sum(e["x"]) / 2 for e in frame["eyes"]) / 2
    iris = lambda side: (lambda p: iseye(p[0]) and p[1] == rows[side] and any(c in IRIS for c in p[3]) and (p[2] + E.width(p[3]) / 2 < mid) == (side == "left"))
    FAULTS = {
        "the left side of the jaw is missing": ("JAW", [p for p in q if not (isjaw(p[0]) and p[1] < chin and left(p))]),
        "the tip stands 14 dots aside": ("JAW|FACE", move(lambda p: isjaw(p[0]) and p[1] == chin, 0, 14)),
        "the tip stands a row lower": ("JAW|FACE", move(lambda p: isjaw(p[0]) and p[1] == chin, 1, 0)),
        "every slash of the jaw leans the other way": ("JAW", [(n, r, x, t.translate(str.maketrans("＼／", "／＼")) if isjaw(n) else t) for n, r, x, t in q]),
        "the left side stands 12 dots outside": ("JAW", move(lambda p: isjaw(p[0]) and p[1] < chin and left(p), 0, -12)),
        "the mouth stands 12 dots aside": ("FACE", move(lambda p: ismouth(p[0]), 0, 12)),
        "the mouth stands a row lower": ("FACE", move(lambda p: ismouth(p[0]), 1, 0)),
        "the nose stands 14 dots aside": ("FACE", move(lambda p: isnose(p[0]), 0, 14)),
        "the left iris stands 10 dots aside": ("GAZE", move(iris("left"), 0, 10)),
        "both irises stand 8 dots outwards": ("GAZE", [(n, r, x + (-8 if iris("left")((n, r, x, t)) else 8 if iris("right")((n, r, x, t)) else 0), t) for n, r, x, t in q]),
        "the lash stands a row too high": ("EYES", move(lambda p: iseye(p[0]) and p[1] < min(rows.values()), -1, 0)),
        "the right iris is left out": ("GAZE", [p for p in q if not iris("right")(p)]),
    }
    for what, (want, drawn) in FAULTS.items():
        if drawn == q:
            continue
        new = [s for s in said(frame, face, drawn) if s not in own]
        asked[what] += 1
        hits[what] += any(re.match(want, tag(s)) for s in new)
for what, n in asked.items():
    check(f"planted in real faces: {what}: named in all but one at most", hits[what] >= max(1, n - (n > 2)), f"{hits[what]} of {n}")
check("every fault was planted in two faces and more", min(asked.values()) > 1, asked)

# --- what nobody read is said, each by its own name ------------------------------------------------------------------
v = copy.deepcopy(REAL["faces"]["A"])
v["face"]["mouth_ends"] = [[v["face"]["mouth"][0] + s * 17, v["face"]["mouth"][1]] for s in (-1, 1)]
check("a face whose places were all read has nothing unasked", not [s for s in F.unasked(v["frame"], v["face"], plan(pieces(v["plan"]))) if "hidden" not in s], F.unasked(v["frame"], v["face"], plan(pieces(v["plan"]))))
for gone, word in (("nose", "nose"), ("mouth", "mouth"), ("mouth_ends", "corners and width"), ("jaw", "jaw")):
    less = {k: w for k, w in v["face"].items() if k != gone}
    check(f"without the reading of `{gone}` the face is not passed", any(word in s for s in F.unasked(v["frame"], less, plan(pieces(v["plan"])))), F.unasked(v["frame"], less, plan(pieces(v["plan"]))))
no_eyes = {k: w for k, w in v["frame"].items() if k != "eyes"}
check("without measured eyes the face is not passed", len(F.unasked(no_eyes, v["face"], plan(pieces(v["plan"])))) >= 2)

# --- 23 jaws of finished works over their sources ----------------------------------------------------------------------
seen = collections.Counter()
for q in REAL["jaws"]:
    side = {s: [tuple(p) for p in w] for s, w in q["jaw"].items()}
    seen.update({tag(s) for s in J.faults(side, [tuple(m) for m in q["marks"]])})
n = len(REAL["jaws"])
check("no side of a finished jaw counts as missing", not seen["JAW OPEN"], seen)
check("a finished jaw is seldom said to lie beside its source", seen["JAW OFF"] <= n // 8, seen)
check("no notice about the jaw blames half of the finished ones", max(seen.values(), default=0) < n / 2, seen)
tilted = 0
for q in REAL["jaws"]:
    side = {s: [tuple(p) for p in w] for s, w in q["jaw"].items()}
    turned = [(r, x, m.translate(str.maketrans("＼／", "／＼"))) for r, x, m in map(tuple, q["marks"])]
    tilted += turned != [tuple(m) for m in q["marks"]] and any(tag(s) == "JAW OFF" for s in J.faults(side, turned))
check("slashes that lean the wrong way are named in most of them", tilted >= .6 * sum(any(c in "＼／" for _, _, m in q["marks"] for c in m) for q in REAL["jaws"]), tilted)

check("no ugly form in a finished jaw", not seen["JAW FORM"], seen)
hit = 0
for q in REAL["ugly"]:
    side = {s: [tuple(p) for p in w] for s, w in q["jaw"].items()}
    hit += any(tag(s) == "JAW FORM" for s in J.faults(side, [tuple(m) for m in q["marks"]]))
check("the jaws that were sent back as ugly are named", hit == len(REAL["ugly"]), f"{hit} of {len(REAL['ugly'])}")
right = total = kinks = 0
for q in REAL["jaws"]:  # the ready jaw of `T face` beside what the artist drew
    side = {s: [tuple(p) for p in w] for s, w in q["jaw"].items()}
    ready = [(a[:4], int(r), int(x), t) for a, r, x, t in re.findall(r"put (\S+) (\d+) (-?\d+) ~\S+ (.+)", "\n".join(J.offer(side)))]
    by = {(a, r): t for a, r, _, t in ready}
    kinks += any(J.kink(t, by.get((a, r + 1), " ")) for (a, r), t in by.items() if a in ("jawL", "jawR"))
    for r, x, m in q["marks"]:
        if m.strip("_＿"):
            total, right = total + 1, right + any(a == r and abs(b - x) <= 5 and t == m for _, a, b, t in ready)
check("the ready jaw: no kink, and half its marks are those the artist took", not kinks and right >= total / 2, (kinks, right, total))

# --- five pairs of eyes of finished works --------------------------------------------------------------------------------
seen = collections.Counter()
for q in REAL["eyes"]:
    p = plan([tuple(w) for w in q["put"]])
    seen.update(tag(s) for s in T.eyes_said(q["frame"], p) + Q.bare_corners(q["frame"], p))
check("finished eyes: no iris beside its place, no floor open, no row closed too early", not any(seen[t] for t in ("GAZE", "EYE FLOOR", "EYE LID", "EYES")), seen)
check("finished eyes: a glyph off the lid is seldom named", seen["EYE GLYPH"] <= 2, seen)

# the kanji of a finished lash stand among the first four offers, each face left out of what the tool has learnt
Y = T.Y
pairs = Y.lash_habits()["pairs"]
n = alone = beside = 0
for k, pair in enumerate(list(pairs)):
    Y.lash_kanji.cache_clear()
    Y.lash_habits()["pairs"] = pairs[:k] + pairs[k + 1:]
    for s, text in enumerate(pair):
        row = [(E.width(text[:i]), g) for i, g in enumerate(text)]
        for x, g in row:
            if Y.is_kanji(g):
                p, rest = {"x": (x, x + E.width(g))}, [q for q in row if q[0] != x]
                n += 1
                alone += g in Y.usual(p, 0, E.width(text), 4)
                beside += g in Y.usual(p, 0, E.width(text), 4, rest, tuple(c for c in pair[1 - s] if Y.is_kanji(c)))
Y.lash_habits()["pairs"] = pairs
Y.lash_kanji.cache_clear()
check("lash kanji: half are among the first four by the place alone, seven of ten beside their neighbours", alone >= .5 * n and beside >= .7 * n, (alone, beside, n))

# a closed eye: five of finished works; the steep ends of a lash: twelve faces
n = hit = 0
for e in REAL["shut"]:
    got = Y.shut_offers(Y.FONT, e, True)
    for r, x, g in e["marks"]:
        m = x + E.width(g) / 2
        n, hit = n + 1, hit + any(g == c for q in got if q["row"] == r and q["x"][0] - 3 <= m <= q["x"][1] + 3 for c, _ in q["offers"])
check("closed eyes: nearly half of the marks stand among the seven offers", hit >= .42 * n, (hit, n))
hit = sum(any(g == c for _, q in Y.steep_marks(Y.FONT, {"x": (0, E.width(g)), "y": (a, b)}) for c, _ in q) for g, a, b in REAL["steep"])
check("steep ends of a lash: half of the marks stand among the three offers", hit >= .45 * len(REAL["steep"]), (hit, len(REAL["steep"])))
check("where a lash is level no small marks are offered instead of a kanji", not Y.steep_marks(Y.FONT, {"x": (0, 16), "y": (2, 6)}))
check("a closed eye may be answered in a few words of Korean", Y.read_type("open=closed corner=up bend=up lash=thick => 활짝 웃음").get("why"))

# a stroke pushed aside from its line, and a slant made of uprights
line = [{"path": [[100 + .5 * y, y] for y in range(0, 180, 6)], "long": 200}]
stroke = lambda dx: [[(r, round(100 + .5 * (r * 18 + 9) - 1 + dx), "|") for r in range(1, 9)]]
check("a stroke that lies on its line is no place to look at", not T.O.beside(line, stroke(0)))
check("one twelve dots beside it is", [abs(q[0]) >= 6 for q in T.O.beside(line, stroke(12))] == [True], T.O.beside(line, stroke(12)))
steps = ["　" * 2 + "".join(E.filling("none", 60 - 7 * r, True)) + "|" for r in range(6)]
check("uprights that walk aside are named as stairs", any("walk aside" in s for s in W.text(steps, True)), W.text(steps, True)[:3])

# --- texts of finished works ----------------------------------------------------------------------------------------------
WORKS = {p.stem: p.read_text(encoding="utf-8").rstrip("\n").split("\n") for p in sorted((E.RES / "works").glob("*.txt"))}
lines = sum(map(len, WORKS.values()))
found = sum(len(W.tone_holes(rows)) for rows in WORKS.values())
check("blank gaps in a tone: finished works have hardly any", found <= .008 * lines, f"{found} in {lines} rows")
open_ = {k: W.unclosed(rows) for k, rows in WORKS.items()}
check("finished works close their ends: hardly one has a long stretch without a tip or a corner", sum(bool(q and (q[0] or q[1])) for q in open_.values()) <= 2, {k: q for k, q in open_.items() if q and (q[0] or q[1])})
slashes = str.maketrans("八人乂从彡└┘┐┌〈〉〔〕厂L", "／＼／／＼||||//||||")
part = lambda rows: [s.translate(slashes) if 6 <= r < 22 else s for r, s in enumerate(rows)]
large = [rows for rows in WORKS.values() if W.unclosed(rows) is not None and len(rows) >= 24]
said_few = lambda rows: any("in the whole picture" in q for q in W.ends_said(rows))
check("a finished work is hardly ever said to have no closed ends", sum(map(said_few, large)) <= len(large) // 20, sum(map(said_few, large)))
check("the same works with every closing mark turned into a slash are all named", all(said_few(["".join("／" if c in W.CLOSING else c for c in s) for s in rows]) for rows in large))
check("sixteen rows of a finished work with every tip and corner turned into a slash are named", sum(bool(W.unclosed(part(rows))[0]) for rows in large) == len(large) > 20, len(large))
random.seed(3)
n = hit = 0
for rows in WORKS.values():
    spots = [(r, i) for r in range(1, len(rows) - 1) for i, (x, t, g) in enumerate(M.pieces(rows[r])) if g and x and E.width(t) >= 30 and M.tone_name(t) != "none"]
    random.shuffle(spots)
    for r, i in spots[:2]:
        holed = list(rows)
        holed[r] = "".join(E.filling("none", E.width(u), False) if j == i else u for j, (y, u, g) in enumerate(M.pieces(rows[r])))
        n, hit = n + 1, hit + any(q[0] == r for q in W.tone_holes(holed))
check("a gap emptied in a finished tone is named in three of ten and more", hit >= .3 * n, f"{hit} of {n}")

# `seat` brings strokes onto their step and makes no stairs of slanting lines: works whose strokes were shaken by up to two dots
before, after = collections.Counter(), collections.Counter()
for name in list(WORKS)[::9]:
    table = Z.read(Z.table(WORKS[name][:26]))
    shaken = {r: [(c, x if x is None or m == "FIX" else x + random.choice((-2, -1, 0, 0, 1, 2)), t, m) for c, x, t, m in q] for r, q in table.items()}
    one = Z.Seat(shaken)
    rough = one.text()
    even = one.run(3).text()
    for box, rows in ((before, rough), (after, even)):
        box["on"] += Z.on_step(rows)
        box["stairs"] += len(D.stairs(rows))
check("seat: more strokes on their step", after["on"] > before["on"], (before, after))
check("seat: no more stairs than before", after["stairs"] <= before["stairs"], (before, after))

# --- a line that another piece crowds gives way, it does not lose a row ---------------------------------------------------
page = E.Page(300, 9)
page.add(E.Line("edge", E.fine([(150, 10), (150, 150)]), 5.0))
page.add(E.Put(4, 153, "込", 0, "next"))
page.solve(6)
check("a piece four dots into a line leaves no hole in it", all(p.on for ln in page.lines if ln.name == "edge" for p in ln.parts) and not page.lost, page.lost)

# --- the whole way, on a blank picture: the last lines tell what nobody checked --------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    for name, cut in (("read", ()), ("unread", ("nose", "mouth_ends"))):
        d = Path(tmp) / name
        d.mkdir()
        frame = v["frame"]
        for f in ("source.png", "lineart.png"):
            Image.new("RGB", (frame["cols"] * frame.get("px", 3), frame["rows"] * E.ROW * frame.get("px", 3)), "white").save(d / f)
        (d / "frame.json").write_text(json.dumps({**frame, "image": str(d / "source.png")}), encoding="utf-8")
        (d / "lines.json").write_text("[]", encoding="utf-8")
        old = {k: ({s: [p[:2] for p in w] for s, w in q.items()} if k == "jaw" else q) for k, q in v["face"].items() if k not in cut}  # points of two values, as older frames have them
        (d / "face.json").write_text(json.dumps(old), encoding="utf-8")
        (d / "plan.txt").write_text(v["plan"], encoding="utf-8")
        out, argv = io.StringIO(), sys.argv
        sys.argv = ["aa_tool.py", "make", "--dir", str(d), "--bare"]
        try:
            with contextlib.redirect_stdout(out):
                T.main()
        except SystemExit as e:
            out.write(f"\nSTOP {e}")
        finally:
            sys.argv = argv
        text = out.getvalue()
        check(f"make ({name}) runs to its end, also on an older reading", "STOP" not in text and (d / "aa.txt").exists(), text[-400:])
        if cut:
            check("make names what nobody read and does not call it a pass", "NOT CHECKED" in text and "nose: its place was never read" in text and "nothing to mend" not in text, text[-900:])
        else:
            check("make does not claim that something is unread when all is read", "never read" not in text, text[-900:])

print(f"{ok} passed, {bad} failed")
sys.exit(bool(bad))
