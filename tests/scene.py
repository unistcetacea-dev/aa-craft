"""Scenes, colour and the board: edges stay on one step, planes reach their edges, tags lie inside each other rightly, the page copies to the letter."""
import contextlib, io, json, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "aa-maker" / "scripts"))
import aa_tool as T, scene as S
import numpy as np
from PIL import Image

ok = bad = 0
tmp = Path(tempfile.mkdtemp())


def check(name, good, what=""):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    if not good:
        print("FAIL", name, "|", str(what)[:700])


def quiet(f, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        r = f(*a, **k)
    return r, out.getvalue()


def call(*words):
    out = io.StringIO()
    old, sys.argv = sys.argv, ["aa_tool.py", *map(str, words)]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            T.main()
    except SystemExit as e:
        out.write(f"\nSTOP {e}" if e.code else "")
    finally:
        sys.argv = old
    return out.getvalue()


# edges
for d in (0, 3, 4, 6, 8, 16, 17, -3, -4, -6, -8, -17):
    S.NOTES.clear()
    g = sorted(S.edge((300, 3), (300 + d * 9, 12)))
    step = {b[1] - a[1] for a, b in zip(g, g[1:])}
    check(f"an edge of {d} dots a row is one mark on one step", len(g) == 9 and len({c for *_, c in g}) == 1 and len(step) == 1 and not S.NOTES, (d, g, S.NOTES))
    check(f"and it runs through both corners ({d})", abs(g[0][1] + S.adv(g[0][2]) / 2 - (300 + d / 2)) <= 1, (d, g[0]))
for d in (2, 11, 13, -12, 19):
    S.NOTES.clear()
    S.edge((300, 3), (300 + d * 9, 12))
    check(f"a slope no mark has is said ({d})", any("[SLOPE]" in n for n in S.NOTES), S.NOTES)
check("no chain of hats or wedges on a straight wall", not {c for d in range(-9, 10) for *_, c in S.edge((300, 3), (300 + d * 9, 12))} & set("∧∨V"))
for d in (24, 33, 47, 58):
    rise, fall = S.group(d, True), S.group(d, False)
    check(f"a shallow row laps the next by about 12 dots ({d})", abs(S.E.width(rise) - d - 12) <= 3 and rise == fall[::-1] and rise[0] in "_＿" and rise[-1] == "￣", rise)
for d in (60, 75, 90, 130):
    rise, fall = S.group(d, True), S.group(d, False)
    check(f"a very shallow row climbs in three clean heights ({d})", 0 <= S.E.width(rise) - d < 16 and re.fullmatch("＿+─+￣+", rise) and rise == fall[::-1], rise)
g = S.edge((100, 5), (500, 5))
check("a level edge lies at the top of its row", {(r, c) for r, _, c in g} == {(5, "￣")}, g[:3])
bright = S.edge((300, 3), (300, 15), shine=(.5, 4))
check("what shines keeps its step", {x for _, x, c in bright if c == "|"} == {298} and any(c == "┃" for *_, c in bright), bright)

# lines of form
for P in ([(840, 0), (840, 12), (820, 20), (760, 28), (640, 36)], [(870, 0), (870, 16), (850, 26), (800, 36)], [(100, 2), (110, 12), (170, 20), (330, 30)]):
    g, sign = S.form(P), np.sign(P[-1][0] - P[0][0])
    lean = {"|": 0, "〳": 5, "〵": 5, "/": 8, "／": 17, "＼": 17}
    seen = [lean[c] for _, _, c in g if c in lean]
    check("a line that bends one way never stands up again", seen == sorted(seen), g)
    check("and has no mark that leans the other way", not {c for *_, c in g} & set("〵＼" if sign < 0 else "〳/／"), g)
    miss = []
    for (r, x, c), (q, y, k) in zip(g, g[1:]):
        if c in lean and k in lean and q == r + 1:
            miss.append(abs(x + S.ends(c)[1] - y - S.ends(k)[0]))
    check("its marks run on into each other", max(miss) <= 4 and np.mean(miss) < 2, miss)

# round
for q in (33, 45, 60, 81, 110, 150):
    ring = S.curve(S.oval(200, 180, q), 420, 24)
    spots = sorted((r, x, x + S.adv(c)) for r, x, c in ring)
    turn = sorted((np.degrees(np.arctan2(r * 18 + 9 - 180, (a + b) / 2 - 200)) for r, a, b in spots))
    holes = max(b - a for a, b in zip(turn, [*turn[1:], turn[0] + 360])) * np.pi / 180 * q
    check(f"a circle of radius {q} is closed, without specks", holes < 36 and not {c for *_, c in ring} & set(",.､'´`\"") and sum(c == "ヽ" for *_, c in ring) <= 2, (holes, ring))
ring = S.curve(S.oval(200, 180, 90), 420, 22)
off = [abs(np.hypot(x + S.adv(c) / 2 - 200, r * 18 + 9 - 180) - 90) for r, x, c in ring]
check("a circle is closed and round", len({r for r, *_ in ring}) >= 10 and max(off) < 14, (len(ring), max(off)))

# loading
(tmp / "held.txt").write_text("[aa].　 　＼\n.::::／\n. ,／\n　.　 |[/aa]", encoding="utf-8")
got = S.load(tmp / "held.txt")
check("a dot that only holds a row in place stays out, every other dot comes in", [c for *_, c in got] == list("＼.::::／.,／.|") and got[0][1] == S.E.width(".　 　"), got)

# the canvas
A = S.Scene(600, 12)
A.edges("wall", (100, 2), (100, 10), (300, 10), (300, 2), shut=True)
A.own(S.poly(600, 12, [(100, 2), (300, 2), (300, 10), (100, 10)]))
A.tone("sky", S.poly(600, 12, [(0, 0), (600, 0), (600, 12), (0, 12)]), "二")
sky = [(r, x) for (r, x, c), n in A.name.items() if n == "sky"]
check("no tone inside what stays white", not [1 for r, x in sky if 2 <= r < 10 and 100 <= x < 290], sky[:5])
gaps = [b - a for r in range(2, 10) for a, b in [(max(x for q, x in sky if q == r and x < 100) + 16, 98)]]
check("the tone goes right up to the edge", max(gaps) <= 14, gaps)
check("in front covers what comes later", len({(r, x) for r, x, _ in A.name}) == len(A.name))
Q = S.Scene(300, 6)
Q.edges("box", (50, 1), (200, 1), (200, 4), (50, 4), shut=True)
check("a box keeps every row of its uprights and both level edges", sum(c == "|" for *_, c in Q.name) == 6 and {r for r, _, c in Q.name if c == "￣"} == {1, 4} and not S.NOTES, (sorted(Q.name), S.NOTES))
ends = [(min(x for r, x, c in Q.name if r == q and c == "￣"), max(x + 16 for r, x, c in Q.name if r == q and c == "￣")) for q in (1, 4)]
check("and its corners are shut", all(a - 50 <= 12 and 200 - b <= 12 for a, b in ends), ends)
Q = S.Scene(400, 3)
Q.planes("floor", np.ones((3, 400), bool), np.zeros((3, 400), int), [""])
Q.tone("later", np.ones((3, 400), bool), "三")
check("paper of `planes` stays paper", not Q.name)
Q = S.Scene(400, 1)
Q.tone("first", np.ones((1, 400), bool), "田", pad=9)
Q.tone("second", np.ones((1, 400), bool), ":", pad=0)
check("no crumbs of a second tone in the rests of the first", set(Q.name.values()) == {"first"})
Q = S.Scene(400, 1)
Q.tone("rays", np.ones((1, 400), bool), "|", columns=40)
Q.tone("air", np.ones((1, 400), bool), "二")
check("between columns another tone may lie", set(Q.name.values()) == {"rays", "air"})
Q = S.Scene(600, 8)
Q.body("beam", (50, 3), (550, 3), (550, 5), (50, 5), tone="::", inner="in")
Q.tone("wall", np.ones((8, 600), bool), "二")
seen = {n: {r for (r, *_), k in Q.name.items() if k == n} for n in ("beam", "in", "wall")}
check("a thing of two rows keeps its tone, its lines lie outside", seen["in"] == {3, 4} and seen["beam"] == {2, 3, 4, 5} and not S.NOTES, (seen, S.NOTES))
check("and nothing behind it shines through", not [1 for (r, x, c), n in Q.name.items() if n == "wall" and r in (3, 4) and 50 < x < 535])
Q = S.Scene(600, 8)
Q.edges("beam", (50, 3), (550, 3))
Q.edges("beam", (50, 5), (550, 5), foot=True)
Q.tone("in", S.poly(600, 8, [(50, 3), (550, 3), (550, 5), (50, 5)]), "::")
check("a tone that found no room is said", any("[EMPTY]" in n for n in S.NOTES), S.NOTES)
Q = S.Scene(300, 10)
Q.body("lamp", *S.eight(150, 2, 5, 1), tone="二", inner="glass")
check("eight sides: every row shut on both sides", all(len([1 for (q, _, c), n in Q.name.items() if q == r and n == "lamp" and c in "／＼|"]) == 2 for r in range(2, 7)) and not S.NOTES, (Q.rows(), S.NOTES))
B = S.Scene(400, 8)
B.mixed("leaves", np.ones((8, 400), bool), ["､ヾ;", "`'；", "ゞ:､"], seed=2)
rows = B.rows()
check("no unit follows itself, no two rows alike", not re.search(r"(､ヾ;|`'；|ゞ:､)[^､`ゞ]*\1", rows[0]) and len(set(rows)) == 8, rows[:2])
C = S.Scene(500, 10)
fig = S.text(2, 100, "／￣￣￣＼") + S.text(3, 95, "|") + S.text(3, 178, "|") + S.text(4, 95, "|") + S.text(4, 178, "|") + S.text(5, 100, "＼＿＿＿／")
C.put(fig, "figure", halo=10, whole=True)
C.tone("air", np.ones((10, 500), bool), "二")
check("nothing shines through a body", not [1 for (r, x, c), n in C.name.items() if n == "air" and r in (3, 4) and 90 < x < 180])
check("the figure keeps its strokes", set(fig) <= set(C.name))
P = S.Scene(400, 6)
P.planes("shade", np.ones((6, 400), bool), np.tile(np.r_[np.zeros(200, int), np.ones(20, int), np.zeros(20, int), np.ones(160, int)], (6, 1)), ["::", ""])
line = P.rows()[0]
check("no scrap of a tone", S.E.width(line) < 260 and "\u3000" not in line.strip("\u3000"), line)

# colour
rng = np.random.default_rng(5)
glyphs = [(r, x * 16, "二") for r in range(6) for x in range(30)]
colour = {g: f"{c} {c}" for g, c in zip(glyphs, rng.choice(["#46c", "#f4a", "#0be", "#db0"], len(glyphs), p=[.6, .2, .15, .05]))}
t = S.nest(glyphs, colour.get, 0, 6, "#46c #46c")
got, wrong, deep, places = S.read(t)
check("every glyph comes back in its colour", got == {g: tuple(c.split()) for g, c in colour.items()} and not wrong, (wrong, len(got)))
pieces = 1 + sum(colour[a] != colour[b] for a, b in zip(glyphs, glyphs[1:]))
check("tags inside each other are fewer than one for each piece", places < pieces, (places, pieces))
mixed = {g: "#46c" if g[1] < 160 else "#f4a #f4a" for g in glyphs}
got, *_ = S.read(S.nest(glyphs, mixed.get, 0, 6, "#000"))
check("a plain colour never inherits a glow", all((g[1] >= 160) == bool(v[1]) for g, v in got.items()))
_, wrong, *_ = S.read("[aa][clr #f00]二[/aa]")
check("an open tag is said", wrong, wrong)
for w in range(1, 400):
    b = S.gap(w)
    if S.E.width(b) != w or " " in b:
        check("a blank of every width, without a halfwidth one", False, (w, b))
        break
else:
    check("a blank of every width, without a halfwidth one", True)

# a place is framed without eyes and without a line drawing
Image.fromarray(np.tile(np.linspace(0, 255, 320).astype("uint8"), (180, 1))).save(tmp / "place.png")
out = call("frame", "--scene", "--image", tmp / "place.png", "--scale", "2", "--rows", "20", "--dir", tmp / "D")
check("a place is framed without eyes and line drawing", "[" not in out and "STOP" not in out and "640 dots x 20 rows" in out, out)
out = call("look", "--dir", tmp / "D", "--rows", "2,8", "--x", "100,260", "--zoom", "3", "--out", tmp / "w.png")
check("and measured under the ruler", (tmp / "w.png").exists() and "STOP" not in out, out)

# the text, its picture, its page
f = tmp / "scene"
text, said = quiet(A.save, f, {"wall": "#0be"}, "#a8e")
check("Tera's way to colour: each colour twice, one bold round the whole", text.startswith("[aa][bld][clr #a8e #a8e]") and "[clr #0be #0be]" in text and text.endswith("[/clr][/bld][/aa]"), text[:80])
check("save says how long it is and shows it", "of 20,000" in said and (tmp / "scene.board.png").exists() and "[" not in said, said)
try:
    quiet(A.save, f)
    check("a draft is not written over", False)
except SystemExit as e:
    check("a draft is not written over", "every draft" in str(e), e)
_, said = quiet(A.save, tmp / "wrongname", {"walls": "#0be"}, "#a8e")
check("a colour for no layer is said", "[COLOUR]" in said and "walls" in said, said)
text, _ = quiet(A.save, tmp / "plain")
check("without colours there is no tag", "[" not in text)
_, said = quiet(A.save, tmp / "dim", base="black", bold=False)
check("one colour round everything", (tmp / "dim.txt").read_text(encoding="utf-8").count("[clr") == 1)
bad_text = tmp / "bad.txt"
bad_text.write_text("[aa][clr #f00] 二  二[/aa]\n" + "░" * 20100, encoding="utf-8")
out = call("board", "--text", bad_text)
check("the board command names what goes wrong", all(k in out for k in ("[LIMIT]", "[TAG]", "[FONT]", "[SQUARE]")), out)
out = call("board", "--text", tmp / "scene.txt", tmp / "plain.txt", "--page", tmp / "p.html", "--title", "시험 <1>")
html = (tmp / "p.html").read_text(encoding="utf-8")
texts = json.loads(html[html.index("const T=") + 8:html.index(";const a=")])
check("the page holds every text to the letter", [t.replace("\r\n", "\n") for t in texts] == [(tmp / n).read_text(encoding="utf-8") for n in ("scene.txt", "plain.txt")] and html.count("<button") == 2 and "시험 &lt;1&gt;" in html, out)
check("a page is not written over", "there already" in call("board", "--text", tmp / "plain.txt", "--page", tmp / "p.html"))
works = sorted((HERE.parent / "skills/aa-maker/resources/works").glob("*.txt"))[:6]
for w in works:
    (tmp / w.name).write_text(w.read_text(encoding="utf-8"), encoding="utf-8")
out = call("board", "--text", *[tmp / w.name for w in works])
check("finished works pass the board", len(works) == 6 and "[" not in out, out)

print(f"{ok} passed, {bad} failed")
sys.exit(bool(bad))
