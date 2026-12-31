"""Dark planes: the shape is cut to the dot, no stripes and no repeats in the tone, things in front keep their place, a drowned white band is said."""
import contextlib, io, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "aa-maker" / "scripts"))
import dark as D, scene as S
import numpy as np

ok = bad = 0
tmp = Path(tempfile.mkdtemp())
ROW = D.ROW


def check(name, good, what=""):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    if not good:
        print("FAIL", name, "|", str(what)[:700])


def stops(f, *a):
    try:
        f(*a)
    except SystemExit as e:
        return str(e)


def ink(A):
    m = np.zeros((A.R * ROW, A.W), bool)
    for r, x, c in A.name:
        g = D.dots(c)
        m[r * ROW:(r + 1) * ROW, x:x + g.shape[1]] |= g[:, :A.W - x]
    return m


def off(A, mask):
    """how far ink lies outside the shape, and how much of the shape stays without ink near it"""
    m = ink(A)
    return [int((m & ~D.grow(mask, k)).sum()) for k in (2, 4)], float((mask & ~D.grow(m, 3)).sum() / mask.sum())


# signs
sheet = D.sheet()
check("the mixed tone has more than 2000 signs, none twice", len(sheet) > 2000 and len(set(sheet)) == len(sheet), len(sheet))
check("each 16 dots wide and of nearly the same grey", {S.adv(c) for c in sheet} == {16} and np.std([D.dots(c).mean() for c in sheet]) < .05)
check("every sign can stand on a board of the old kind", not [c for c in [*sheet, *D.SIGNS] if not c.encode("cp932", "ignore")])
check("no square shading and no upright among the rim signs", not set(D.SIGNS) & set(S.SQUARE + "|"))
check("no sign of the rim is made of blanks", not [c for c in D.SIGNS[1:] if not D.dots(c).any()])
text = (HERE.parent / "skills/aa-maker/references/dark.md").read_text(encoding="utf-8")
known, table = {(s, t): v for s, v, t, *_ in D.RIM["ends"]}, [line for line in text.split("\n") if re.match(r"\| (begins|ends) further", line)]
edges = [(2.5, 5.5), (5.5, 10), (10, 15.5), (14.5, 21.5), (22, 28.5), (30, 99)]
check("the table of ends has its four rows", len(table) == 4)
for line in table:
    head, *cells = [c.strip() for c in line.strip("|").split("|")]
    side, sign = "left" if head.startswith("begins") else "right", 1 if "right" in head else -1
    for (a, b), cell in zip(edges, cells, strict=True):
        for t in re.findall(r"``\s(.+?)\s``|`(.+?)`", cell):
            t = t[0] or t[1]
            check(f"{head}: {t} stands in its column", (side, t) in known and a <= sign * known[side, t] <= b, known.get((side, t)))
for side, step in (("left", -8), ("left", 13), ("right", 8), ("right", -17)):
    got = D.ends(side, step)
    check(f"`ends` gives pieces that lean that way ({side} {step})", got and all((v > 0) == (step > 0) for _, v, _ in got) and abs(got[0][1] - step) <= 1, got)

# a disc, white in the dark and dark on white; an S-line
W, R = 400, 16
moon = D.ring(W, R, 200, 8, 125)
wave = D.plane(W, R, (-30, 9, 1), (60, 6), (170, 9.5), (290, 6.4), (430, 9, 1), (430, 20, 1), (-30, 20, 1))
for name, m in (("a white disc", ~moon), ("a dark disc", moon), ("a wave", wave)):
    A = S.Scene(W, R)
    D.dark(A, {"n": (m, None)})
    (two, four), bare = off(A, m)
    check(f"{name}: no ink beside the shape", four <= 2 and two <= 60, (two, four))
    check(f"{name}: no hole in it", bare < .035, bare)
    rows = [sorted((x, c) for q, x, c in A.name if q == r) for r in range(R)]
    check(f"{name}: no two signs on each other", all(a + S.adv(c) <= b for q in rows for (a, c), (b, _) in zip(q, q[1:])))
    check(f"{name}: no bundle of thin signs", not re.search(r"[i}{l|]{3}", "\n".join("".join(c for _, c in q) for q in rows)), rows)
    thin = {(r, x) for r, q in enumerate(rows) for x, c in q if c in "i}{l"}
    check(f"{name}: no stripe of them", sum((r + 1, x + d) in thin for r, x in thin for d in range(-2, 3)) <= 2, sorted(thin))
    plain = [c for _, _, c in A.name if c in set(sheet) - set(D.SIGNS)]
    check(f"{name}: no sign of the tone twice", len(plain) == len(set(plain)))
    full = [r for r in range(R) if m[r * ROW:(r + 1) * ROW].all()]
    check(f"{name}: a full row is full from edge to edge", all(rows[r][0][0] == 0 and rows[r][-1][0] + S.adv(rows[r][-1][1]) == W and all(b - a - S.adv(c) == 0 for (a, c), (b, _) in zip(rows[r], rows[r][1:])) for r in full))
    check(f"{name}: nothing to say", not S.NOTES, S.NOTES)

# two planes, a sign for each, on the board
A = S.Scene(W, R)
D.dark(A, {"night": (~moon & ~D.grow(wave, 16), None), "sea": (wave, "鑾")})
got = {n: {c for (*_, c), k in A.name.items() if k == n} for n in ("night", "sea")}
check("each plane has its own tone", "鑾" in got["sea"] and "鑾" not in got["night"] and len(got["night"]) > 60, {k: len(v) for k, v in got.items()})
A.tone("later", np.ones((R, W), bool) & S.poly(W, R, [(0, 9), (W, 9), (W, R), (0, R)]), ":")
check("no crumbs of a later tone in the dark", not [1 for (r, x, c), n in A.name.items() if n == "later" and wave[r * ROW + 9, x]])
S.NOTES.clear()
for name, how in (("plain", {}), ("coloured", {"colours": {"sea": "#46c"}, "base": "#224"})):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        t = A.save(tmp / name, **how)
    check(f"{name}: the board has nothing against it", not re.search(r"\[[A-Z ]+\]", out.getvalue()) and set(S.read(t)[0]) == set(A.name), out.getvalue())

# things in front
A = S.Scene(480, 14)
A.body("house", (120, 4), (240, 4), (240, 12), (120, 12), tone="::")
A.put(S.curve(S.oval(360, 126, 50), 480, 14), "ball", halo=10, whole=True)
front, held = dict(A.name), A.taken.copy()
D.dark(A, {"night": (np.ones((14 * ROW, 480), bool), None)}, start=500)
check("what stands in front is as it was", all(A.name.get(g) == n for g, n in front.items()))
night, inside = S.Scene(480, 14), D.fine(held)
night.name = {g: n for g, n in A.name.items() if n == "night"}
check("no ink of the dark in it nor in its white", not (ink(night) & ~D.grow(~inside, 4)).any(), int((ink(night) & ~D.grow(~inside, 4)).sum()))
for r in (6, 7, 8):
    q = [x for (k, x, _), n in A.name.items() if n == "night" and k == r]
    check(f"and stands on every side of it (row {r})", min(q) == 0 and any(250 < x < 300 for x in q) and max(q) > 420, sorted(q))
check("the tone begins at its sign `start`", not {c for (*_, c), n in A.name.items() if n == "night"} & set(sheet[:400]) - set(D.SIGNS))
check("nothing is said about the white round it", not S.NOTES, S.NOTES)

# a whole figure as one surface
W2, R2 = 480, 16
A, ball = S.Scene(W2, R2), D.ring(480, 16, 240, 8, 130)
grey = np.where(D.ring(W2, R2, 300, 6, 42), .44, np.where(D.ring(W2, R2, 175, 9, 40), .07, .15))
got = D.skin(A, "fur", ball, D.soft(grey, 2), wanted="狼牙闇")
m, seen = ink(A), {}
for name, spot in (("dark", D.ring(W2, R2, 300, 6, 26)), ("pale", D.ring(W2, R2, 175, 9, 24)), ("fur", D.ring(W2, R2, 245, 12, 26))):
    seen[name] = float(m[spot].mean())
check("light and dark come from the ink of the signs", seen["pale"] < .12 < seen["fur"] < .22 < .33 < seen["dark"], seen)
check("no white cracks inside", float((ball & ~D.grow(m, 5)).sum() / ball.sum()) < .06, float((ball & ~D.grow(m, 5)).sum() / ball.sum()))
check("what it gives back is what stands there", {(r, x, c) for r, x, c in got} >= set(A.name) and all(n == "fur" for n in A.name.values()), len(got))
inner = [c for r, x, c in got if ball[r * ROW:(r + 1) * ROW, x:x + 16].all()]
check("no sign right after itself, no placeholder left", "川川" not in "".join(inner) and all(a != b for a, b in zip(inner, inner[1:])) and len(set(inner)) > 60, len(set(inner)))
check("no bare radicals, every sign for a board of the old kind", not set(D.every()[0]) & set("亠冖匚巛") and not [c for c in inner if not c.encode("cp932", "ignore")])
check("greys of another size are refused", "the greys are" in (stops(D.skin, S.Scene(W2, R2), "fur", ball, grey[:, :100]) or ""))
S.NOTES.clear()

# what is said
for wide, said in ((7, True), (18, False)):
    A = S.Scene(640, 7)
    D.dark(A, {"n": (~D.stroke(640, 7, wide, (10, 6), (300, 2), (630, 5)), None)})
    check(f"a white cut of {wide} dots: {'said' if said else 'nothing said'}", any("[NARROW]" in n for n in S.NOTES) == said, S.NOTES)
A = S.Scene(100, 3)
check("a mask of rows is refused, with the way out", "fine(" in (stops(D.dark, A, {"n": (np.ones((3, 100), bool), None)}) or ""))
check("so is a tone that is no sign of 16 dots", "S.tone" in (stops(D.dark, A, {"n": (np.ones((3 * ROW, 100), bool), "::")}) or ""))

# masks
m = S.disc(300, 12, 150, 6, 120, 5)
f = D.fine(m)
check("a mask of rows goes to dots and back", (D.coarse(f) != m).mean() < .02)
steps = [abs(int(np.flatnonzero(a)[0]) - int(np.flatnonzero(b)[0])) for a, b in zip(f[2 * ROW:], f[2 * ROW + 1:10 * ROW]) if a.any() and b.any()]
check("its edge slants, it stands in no steps", max(steps) <= 6, max(steps))
check("moved down and up again", (D.down(D.down(moon, 5), -5) == moon)[5:-5].all())
level = np.zeros((6 * ROW, 200), bool)
level[3 * ROW + 9:] = True
n = D.raise_by(level, reach=8, step=4)
check("a level edge is moved to where a row begins", D.lay(D.down(level, n))[1] < .6 * D.lay(level)[1], (n, D.lay(level)[1], D.lay(D.down(level, n))[1]))
print(f"{ok} passed, {bad} failed")
