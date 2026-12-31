"""The jaw: how that of the source runs, which marks lie on it and join each other, and what a drawn jaw is off.
A side goes down from beside the eye. Both may end at one tip (a V); or the cheek ends at a corner and an underside goes on from there, up or down (a head seen from below, a nearly level chin, a hand before it).
Bare skin hides nothing: every mark is asked whether it lies there, leans so, and joins the one above."""
import math
import re
from functools import lru_cache

import numpy as np

import engine as E
import incline

LEFT = ["|", "‘,", "∧", "＼", "込､", ")>｡", ")ｈ､", "〕ｈ｡", "⌒)ｈ､", ")ｈ､__", "〕ｈ｡,,_", "＼__"]
RIGHT = ["|", "/", "ﾉ", "／", "ｲ", ".ｲ", "イ", ".ィ(", ".ｨi｢", "ｨf{", "_､イ", "_､rf〔", "＿_／"]
STROKES = {  # the stroke the eye follows, top to bottom or towards the chin, in dots inside the glyph; side strokes left out
    ")>｡": [(5, 3), (10, 8), (15, 11)], ")>": [(5, 3), (10, 8)], "込､": [(9, 1), (9, 4), (14, 11), (19, 13)], "込": [(9, 1), (9, 4), (14, 11)],
    "-く": [(1, 8), (8, 8), (14, 1)], "-＜": [(1, 8), (10, 7), (20, 2)], "＞": [(2, 2), (12, 7)], "＜": [(12, 2), (2, 7)], "く": [(6, 1), (0, 7)], ">": [(0, 4), (5, 9)],
    "＼": [(0, 0), (14, 14)], "／": [(14, 0), (0, 14)], "/": [(6, 2), (0, 14)], "|": [(1, 0), (1, 15)], "ｲ": [(6, 1), (4, 6), (0, 9)], "イ": [(11, 1), (7, 6), (0, 9)],
    "ﾉ": [(5, 1), (4, 8), (0, 13)], "ノ": [(9, 2), (7, 8), (0, 13)], "‘,": [(4, 1), (9, 14)],
    "∧": {"left": [(7, 1), (12, 13)], "right": [(7, 1), (2, 13)]}, "八": {"left": [(9, 0), (10, 8), (14, 14)], "right": [(4, 1), (4, 6), (0, 14)]}}
WHOLES = {"left": [">｡", "介｡"], "right": [".ィi｢", ".ィi「", ".ｨi「", ".ィ(", "-=ﾆ￣", "-‐=ﾆ￣"], "under": ["≧=≦", "≧=─=≦", "＞--＜", "＞-=≦"]}  # written as one, read as one: taken apart, their dots and dashes were blamed one by one, in finished jaws too
MARK = re.compile(r"＼[_＿]+|[_＿]+／|" + "|".join(map(re.escape, sorted({*STROKES, *(t for t in LEFT + RIGHT if t != "＿_／"), *(t for q in WHOLES.values() for t in q)}, key=len, reverse=True))) + r"|[^ 　.:]")
JOINS = {  # upper mark, lower mark: usual start of the lower one minus start of the upper one, and from where to where the eye still runs on (309 works of the diary)
    "left": {("|", "|"): (0, -1, 1), ("|", "＼"): (1, 0, 4), ("|", "∧"): (-6, -8, -3), ("＼", "＼"): (17, 16, 19), ("∧", "＼"): (15, 12, 19), ("∧", "込､"): (6, 4, 9), ("込､", "＼"): (24, 21, 26), ("込､", "＞"): (25, 20, 34), ("＼", ")>｡"): (17, 14, 20), (")>｡", ")>｡"): (22, 20, 25),
             (")>｡", "＞"): (25, 22, 34), (")ｈ､", "＞"): (25, 22, 34), ("＼", "＞"): (18, 15, 26), ("＼", ">"): (20, 17, 28)},
    "right": {("|", "|"): (0, -1, 1), ("|", "／"): (-14, -16, -12), ("|", "ﾉ"): (-5, -6, -3), ("／", "／"): (-18, -20, -16), ("|", "/"): (-6, -8, -4), ("/", "/"): (-8, -10, -7), ("/", "ｲ"): (-9, -11, -7), ("/", ".ｲ"): (-12, -14, -10), (".ｲ", "イ"): (-17, -21, -14), (".ｲ", "＜"): (-21, -30, -16), ("/", "イ"): (-14, -20, -11), ("/", "／"): (-17, -20, -15), ("ｲ", "イ"): (-21, -27, -17),
              ("ｲ", "／"): (-23, -26, -19), ("ｲ", "＜"): (-24, -36, -19), (".ｨi｢", "＜"): (-20, -26, -16), ("／", "イ"): (-17, -20, -14), ("／", "く"): (-12, -14, -9), ("／", "＜"): (-19, -26, -16), ("イ", "＜"): (-27, -37, -21)}}
LEAN, LEAN_JOINED, INSIDE, OUTSIDE, ON = 15, 20, 3.5, 4, 1.5  # three diary faces over their sources: within 9 degrees, 1.2 dots; 15 is what the table of face.md 7 needs (an upright for 4 dots a row, `＼` for 11); a mark that joins its neighbours may lean more
FAR = 9  # beside no neighbour at all a mark may not lie farther off than this
NEAR = 3.5  # what is offered; the slope by LEAN, so that no offer is named as a fault
FLAT = 40  # dots one side crosses in a row: the face is tilted
DOTTED = {"‘,", "‘", ",", "､", "｀", "i", "’", "'", "`", "-", "‐", "ー", "ﾟ", "｡"}  # little marks: between solid strokes they read as a crumpled, dirty line (Tera's correction of four of our jaws)
UNOFFERED = {"‘,", "_､イ", "_､rf〔", "〕ｈ｡,,_"}  # they stand in finished jaws, seldom; offered, they became the cheek
BARE = {"|": 1, "＼": -1}  # nothing solid stands between an upright and `＼` on the left: there the first may stand steeper, the second lie flatter than the line. The upright still stands right under the upright: stepping out by 3-5 dots a row it is a stair (in 309 works 11,974 times under each other, 261 times so)
LEAN_BARE, NEAR_BARE = 25, 4.5
LIES = {m: k for k, q in enumerate((("|",), ("∧", "/", "ﾉ"), ("＼", "／", "ｲ", ".ｲ"), ("込､", ")>｡", ")ｈ､", "〕ｈ｡", "イ", ".ィ(", ".ｨi｢", "ｨf{"), ("⌒)ｈ､", ")ｈ､__", "〕ｈ｡,,_", "＼__", "_､イ", "_､rf〔", "＿_／"))) for m in q}  # how flat a mark lies; a cheek never turns steeper again on its way down
WHOLE = 9  # so far from the source a mark may lie when it runs on from its neighbours: a whole line cuts a soft curve
GAP = 26  # dots of paper in the floor of a jaw; in 36 finished ones the middle is 18, three of four have 23 and less
WIDE = 48  # paper between the halves of a tip in the row where it lies; finished ones have up to 45, with `__` in the middle, before they go a row lower
TIP = 8  # a corner without ink nearer than this is cut off


def read(text, under=None, chin=None):
    """--jaw and --under -> {left, right, under: [[x, row, hidden]]}; `-` for a side that is not seen, h behind a row for a point something hides"""
    pts = lambda s: [[float(x), float(r), bool(h)] for x, r, h in re.findall(r"(-?[\d.]+)\s*,\s*([\d.]+)(h?)", s)]
    out, halves = {}, [h.strip() for h in (text or "").split("|")]
    if text and len(halves) != 2:
        raise SystemExit("--jaw takes both sides, `x,row x,row .. | x,row x,row ..`, each from beside the eye down, also where hair hides it (`222,15.4h`); `-` for a side that is not seen")
    for side, h in zip(("left", "right"), halves if text else ()):
        if h in ("-", ""):
            continue
        q = pts(h)
        if len(q) < 3:
            raise SystemExit(f"--jaw: the {side} side wants three points and more, from beside the eye down (`-` when it is not seen)")
        if any(b[1] < a[1] - .15 for a, b in zip(q, q[1:])):
            raise SystemExit(f"--jaw: the {side} side goes up again. A cheek ends where the jaw turns; what goes on from there (a head seen from below, a level chin, the line into the neck) is `--under \"x,row x,row ..\"`, left to right, up or down as it runs")
        out[side] = q
    if len(out) == 2 and out["left"][0][0] > out["right"][0][0]:
        out = {"left": out["right"], "right": out["left"]}
    if under:
        q = pts(under)
        if len(q) < 2 or any(b[0] <= a[0] for a, b in zip(q, q[1:])):
            raise SystemExit("--under takes the line under the chin from left to right, `x,row x,row ..`, no point left of the one before")
        out["under"] = q
    if len(out) == 2 and "under" not in out and not chin and math.dist(out["left"][-1][:2], out["right"][-1][:2]) > 12:
        raise SystemExit("--jaw: the two sides do not meet. Go on to the tip on both; or, when a nearly level line lies between them (head seen from below, broad chin), give it as `--under \"x,row ..\"`; a side that a hand or collar hides ends there, with `--under` or `--chin x,row`")
    return out


def covered(jaw):
    """the whole jaw was read as hidden (`h` behind every row): locks lie over both cheeks and the chin, no mark is asked for"""
    at = [p for k in ("left", "right", "under") for p in (jaw or {}).get(k) or []]
    return bool(at) and all(p[2] for p in at)


def tip(jaw):
    """(x, row, `tip` or `corner` or `low`) of the chin: where both sides meet, or the sharper corner between a cheek and the underside, or its lowest point"""
    if "under" not in jaw:
        ends = [jaw[s][-1] for s in ("left", "right") if s in jaw]
        return (*max(ends, key=lambda p: p[1])[:2], "tip") if ends else None
    best = [(turn(jaw, s), jaw[s][-1]) for s in ("left", "right") if s in jaw and math.dist((jaw[s][-1][0], jaw[s][-1][1] * E.ROW), corner_of(jaw, s)) <= 12]
    if best and max(best)[0] >= 35:
        return (*max(best)[1][:2], "corner")
    low = max(jaw["under"], key=lambda p: p[1])
    return (low[0], low[1], "low")


def corner_of(jaw, side):
    p = jaw["under"][0 if side == "left" else -1]
    return p[0], p[1] * E.ROW


def turn(jaw, side):
    """degrees the line turns where a cheek ends and the underside begins, read over about a row on both sides"""
    c = np.array([jaw[side][-1][0], jaw[side][-1][1] * E.ROW])
    a = way(jaw[side])
    b = way(jaw["under"])
    b = b if side == "left" else b[::-1]
    p = next((q for q in a[::-1] if math.dist(q[:2], c) > 18), a[0])
    n = next((q for q in b if math.dist(q[:2], c) > 24), b[-1])
    u, v = c - p[:2], np.array(n[:2]) - c
    return math.degrees(math.acos(max(-1, min(1, float(u @ v) / ((np.hypot(*u) * np.hypot(*v)) or 1)))))


def way(pts):
    """a soft curve through the points: [(x, y in dots, hidden)]"""
    pts = [(*p, False)[:3] for p in pts]
    q, out = [pts[0], *pts, pts[-1]], []
    for a, b, c, d in zip(q, q[1:], q[2:], q[3:]):
        for t in (i / 12 for i in range(12)):
            x, y = (.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1))
            out.append((x, y * E.ROW, b[2] or c[2]))
    return out + [(pts[-1][0], pts[-1][1] * E.ROW, pts[-1][2])]


def ways(jaw):
    """every line of the jaw, left to right along the face, so that outside is always the same hand"""
    return {s: way(p)[::-1] if s == "right" else way(p) for s, p in jaw.items()}


@lru_cache(maxsize=None)
def stroke(mark, side):
    """(stroke inside the glyph, pairs of points whose slope counts)"""
    wide = E.width(mark) - 1
    if side != "under":
        if re.fullmatch("＼[_＿]+", mark):
            return [(0, 0), (14, 14), (wide, 15)], [((0, 0), (14, 14)), ((0, 0), (wide, 15))]
        if re.fullmatch("[_＿]+／", mark):
            return [(0, 15), (wide - 15, 15), (wide, 0)], [((wide - 15, 15), (wide, 0)), ((0, 15), (wide, 0))]
        w = STROKES.get(mark)
        w = w[side] if isinstance(w, dict) else w
        if w:
            return w, [(w[1], w[2]) if mark in ("-く", "-＜") else (w[0], w[-1])]
    ys, xs = E.ink(mark)
    if not len(xs):
        return [], []
    if side in ("left", "right") and mark in (LEFT if side == "left" else RIGHT) + WHOLES[side]:  # bends in itself: where it enters above and where it leaves below
        s = 1 if side == "left" else -1
        head = ys <= ys.min() + 4
        i = np.lexsort((ys[head], s * xs[head]))[0]
        k = np.lexsort((-ys, -s * xs))[0]
        w = [(int(xs[head][i]), int(ys[head][i])), (int(xs[k]), int(ys[k]))]
    else:  # a level mark: from its left end to its right end
        a, b = xs <= xs.min() + 2, xs >= xs.max() - 2
        w = [(int(xs.min()), float(ys[a].mean())), (int(xs.max()), float(ys[b].mean()))]
    return w, [(w[0], w[-1])]


def lies(line, mark, side, left, r):
    """how one mark lies on a line: mean distance (+ = outside the face), largest distance, how many degrees steeper it stands, whether something hides the line there"""
    s, ends = stroke(mark, side)
    if not s:
        return None
    A = np.array([p[:2] for p in line], float)
    d = np.diff(A, axis=0)
    n = (d ** 2).sum(1)
    n[n == 0] = 1
    hid = np.array([a[2] or b[2] for a, b in zip(line, line[1:])])

    def foot(pts):
        P = np.array(pts, float)
        t = np.clip(((P[:, None] - A[None, :-1]) * d[None]).sum(2) / n[None], 0, 1)
        q = A[None, :-1] + t[..., None] * d[None]
        far = np.hypot(*(np.moveaxis(q - P[:, None], 2, 0)))
        k = far.argmin(1)
        side_ = d[k, 0] * (P[:, 1] - A[k, 1]) - d[k, 1] * (P[:, 0] - A[k, 0])
        rows_ = np.arange(len(P))
        return [(float(f), g, bool(h), 1 if o > 0 else -1) for f, g, h, o in zip(far[rows_, k], q[rows_, k], hid[k], side_)]

    at = lambda w: np.array([left + w[0], r * E.ROW + w[1]], float)
    lean = lambda a, b: math.degrees(math.atan2(abs(b[1] - a[1]), abs(b[0] - a[0])))
    to = lambda a, b: (b[0] - a[0]) * (1 if b[1] >= a[1] else -1)  # how far it goes to the right on its way down
    dots = [at(a) + (at(b) - at(a)) * i / 6 for a, b in zip(s, s[1:]) for i in range(7)]
    feet = foot(dots + [at(w) for e in ends for w in e])
    tips, feet, leans = feet[len(dots):], feet[:len(dots)], []
    for k, (u, v) in enumerate(ends):
        a, b = tips[2 * k][1], tips[2 * k + 1][1]
        if math.dist(a, b) <= 4 and mark in "＼／/ﾉ|∧":  # square to the line: both its ends fall on one spot of it, so the way of the line there is asked
            i = min(range(len(d)), key=lambda i: math.dist(A[i] + d[i] / 2, a))
            a, b = (0, 0), tuple(d[i] / (math.hypot(*d[i]) or 1) * 9)
        if math.dist(a, b) > 4:
            other = to(u, v) * to(a, b) < 0 and min(abs(to(u, v)), abs(to(a, b))) > 2 and side != "under"
            leans.append(180 - lean(u, v) - lean(a, b) if other else lean(u, v) - lean(a, b))
    return {"off": sum(f[0] * f[3] for f in feet) / len(feet), "far": max(f[0] for f in feet), "lean": min(leans, key=abs, default=None), "hidden": sum(f[2] for f in feet) * 2 > len(feet)}


def single(text):
    """(place in the text, mark) of every mark in a piece; a long floor on a slash is a line of its own"""
    for m in MARK.finditer(text):
        t, at = m.group(), m.start()
        if len(t) > 1 and set(t[1:]) <= {"_", "＿"} and E.width(t[1:]) > 30:
            yield from ((at, t[0]), (at + 1, t[1:]))
        elif len(t) > 1 and set(t[:-1]) <= {"_", "＿"} and E.width(t[:-1]) > 30:
            yield from ((at, t[:-1]), (at + len(t) - 1, t[-1]))
        else:
            yield at, t


def closed(y):
    """the row a tip at height y is closed in: one that lies just into a row gets no row of its own, which would hang from the face"""
    return int(y + .5) - 1


def parted(x, at, m, tip_x):
    """a slash with a floor on it is one mark, and two where the floor runs on under the other cheek (tip_x None: no tip to cross)"""
    n = len(m) - 1
    if tip_x is not None and n and m[0] == "＼" and set(m[1:]) <= {"_", "＿"} and x + E.width(m[0]) + E.width(m[1:]) / 2 > tip_x:
        return [(at, m[0]), (at + 1, m[1:])]
    if tip_x is not None and n and m[-1] == "／" and set(m[:-1]) <= {"_", "＿"} and x + E.width(m[:-1]) / 2 < tip_x:
        return [(at, m[:-1]), (at + n, m[-1])]
    return [(at, m)]


def marks(jaw, pieces):
    """[(row, x, text)] -> [{row, x, mark, side, off, far, lean, hidden}], each mark at the line it lies nearest to"""
    lines, out = ways(jaw), []
    t = tip(jaw)
    v = "under" not in lines and len(lines) == 2
    over = max(0, t[1] * E.ROW - (closed(t[1]) + 1) * E.ROW) if v else 0  # how far the tip hangs over the row it is closed in
    for r, x, text in pieces:
        for at, m in (q for at, m in single(text) for q in parted(x + E.width(text[:at]), at, m, t[0] if v else None)):
            left, best = x + E.width(text[:at]), None
            mid = left + E.width(m) / 2
            floor = set(m) <= set("_＿￣")
            for side, line in lines.items():
                if floor and side != "under" and "under" in lines:
                    continue
                if side != "under" and v and (side == "left") != (mid < t[0]):
                    continue
                on = lies(line, m, side, left, r)
                if on and (best is None or on["far"] < best["far"]):
                    best = {**on, "side": side}
            if best and floor:
                best["lean"] = None  # a floor runs from one cheek to the other, level
                if v and r == closed(t[1]) and best["off"] < 0:
                    best = {**best, "off": min(0, best["off"] + over), "far": max(0, best["far"] - over)}
            if best:
                out.append({"row": r, "x": left, "mark": m, **best})
    return out


def beside(jaw, pieces):
    """how many dots the drawn chin stands to the right of its line: how far `＞` and `＜` slide until each lies on its own side of the jaw that was read, the mean of both. The middle between the halves says nothing: one half may rightly stand 30 dots from the tip. None without halves"""
    got = [(r, x + E.width(t[:i]), c) for r, x, t in pieces for i, c in enumerate(t) if c in "＞＜"]
    lines, out = ways(jaw), []
    for r, x, c in got:
        side = "left" if c == "＞" else "right"
        if r == max(q[0] for q in got) and side in lines:
            line = lines[side][::1 if side == "left" else -1]
            out.append(-min((lies(line, c, side, x + k, r)["far"] + abs(k) * .02, k) for k in range(-40, 41))[1])
    return sum(out) / len(out) if out else None


def leaning(mark, side, lean):
    """how far this mark may lean on this side"""
    return LEAN_BARE if side == "left" and lean * BARE.get(mark, 0) > 0 else LEAN


def near(jaw, r, x, text, far=16):
    """does this piece belong to the jaw, by its place? every mark of it lies along the line that was read"""
    got = marks(jaw, [(r, x, text)])
    return bool(got) and max(g["far"] for g in got) <= far and any(abs(g["off"]) <= 12 for g in got)


def bare(x, mark):
    """the slash of a mark with a floor on it, and where it stands: `＼__` joins what is above as `＼` does, `＿／` as `／`"""
    if re.fullmatch("＼[_＿]+", mark):
        return x, "＼"
    if re.fullmatch("[_＿]+／", mark):
        return x + E.width(mark[:-1]), "／"
    return x, mark


def joins(jaw, got):
    """(what does not meet, {(row, side)} that meets every neighbour)"""
    out, good = [], set()
    for side, table in JOINS.items():
        line = {}
        for m in sorted((m for m in got if m["side"] == side and not m["hidden"]), key=lambda m: (m["row"], m["x"])):
            line.setdefault(m["row"], []).append((m["x"], m["mark"]))
        heads = {r: bare(*(q[0] if side == "left" else q[-1])) for r, q in line.items()}
        line = {r: (q[-1] if side == "left" else q[0], heads[r]) for r, q in line.items()}  # the one that goes on downwards, the one that comes from above
        meets = {r: table.get((line[r][0][1], line[r + 1][1][1])) for r in line if r + 1 in line}
        off = {r: line[r + 1][1][0] - line[r][0][0] for r, w in meets.items() if w and not w[1] <= line[r + 1][1][0] - line[r][0][0] <= w[2]}
        good |= {(r, side) for r in line if (n := [q for q in (r - 1, r) if q in meets]) and any(meets[q] for q in n) and not any(q in off for q in n)}
        out += [f"[JAW JOIN] R{r + 1:02d} `{line[r + 1][1][1]}` ({side}) stands {d:+.0f} dots from `{line[r][0][1]}` above it; the eye runs on at {meets[r][1]:+d} to {meets[r][2]:+d}" for r, d in off.items()]
    return out, good


def level(jaw):
    """[CHIN]: one side runs nearly level into the tip"""
    if "under" in jaw:
        return []
    for side in ("left", "right"):
        if side not in jaw:
            continue
        line = way(jaw[side])
        low = max(p[1] for p in line)
        rows = [max(q) - min(q) for r in range(int(jaw[side][-1][1]) - 2, int(jaw[side][-1][1]) + 1) if (q := [p[0] for p in line if r * E.ROW <= p[1] <= (r + 1) * E.ROW])]
        last = [p[0] for p in line if p[1] >= low - E.ROW]
        wide = max([w for w in rows if w >= FLAT] + [w for w in (max(last) - min(last),) if w >= FLAT * 1.5], default=0)
        if wide:
            return [f"[CHIN] the {side} side of this jaw crosses {wide:.0f} dots in one row, nearly level: the face is tilted. Tip and turn belong into one row, the rest stays open (`＼__　＜`, `＞.　_／`), no band along the level side; an even `＞＜` a row below hangs on the neck like an x"]
    return []


LEANS = 8  # degrees one side of the jaw comes into the tip flatter than the other: the head leans. Six leaning faces 12-29, upright ones 0-6


def leaned(jaw):
    """the side of a V that comes nearly level into the tip while the other falls steeply, None on an upright head. The steep side runs straight into the point, the level one turns up at the far end: that corner (`＞` `＜` `介`) is no tip"""
    if "under" in jaw or not all(s in jaw for s in ("left", "right")) or tip(jaw)[2] != "tip":
        return None
    down = {}
    for side in ("left", "right"):
        line = way(jaw[side])
        end = line[-1]
        far = next((p for p in line[::-1] if math.dist(p[:2], end[:2]) >= 46), line[0])
        down[side] = math.degrees(math.atan2(end[1] - far[1], abs(end[0] - far[0]) or .1))
    flat = min(down, key=down.get)
    return flat if max(down.values()) - down[flat] >= LEANS else None


def as_lean(jaw):
    """(jaw, its level side or None): a cheek that ends at a corner, with a line from there that falls or climbs by more than half a row to the other cheek, is a leaning head too: that line is the last part of the level side"""
    if "under" not in jaw:
        return jaw, leaned(jaw)
    q = jaw["under"]
    if not all(s in jaw for s in ("left", "right")) or abs(q[0][1] - q[-1][1]) < .6:
        return jaw, None
    steep = "left" if q[0][1] < q[-1][1] else "right"  # the higher end is the point of the chin, and from there the line sinks towards the lower ear; or the lower end is, and the line climbs slowly from it
    steep = steep if turn(jaw, steep) >= 35 else "right" if steep == "left" else "left"
    if turn(jaw, steep) < 35 or any(math.dist((jaw[s][-1][0], jaw[s][-1][1] * E.ROW), corner_of(jaw, s)) > 12 for s in ("left", "right")):
        return jaw, None
    flat = "right" if steep == "left" else "left"
    run = q if flat == "left" else q[::-1]
    return {steep: [*jaw[steep][:-1], list(run[-1])], flat: [*jaw[flat], *run[1:]]}, flat


PAPER, LONE, CARRIED, FOOT = 24, 34, 46, 16  # paper in the level side: between the marks of eleven finished leaning chins stand 4 to 27 dots, once 32, once 45. Beyond LONE the mark on the far side floats, unless the cheek goes on above it: then up to CARRIED. FOOT = height of `＿` in its row


def level_run(jaw, flat, r, foot):
    """how far the level side is seen from the foot of the tip outwards before it climbs out of its row: (x of that end, whether hair closes it there, the row it has sunk to, the places where it changed rows)"""
    s = 1 if flat == "right" else -1  # outwards
    path = way(jaw[flat])[::-1]
    end, row, cuts, on = foot, r, [], False
    for x, y, hid in path:
        if (x - foot) * s <= 0:
            continue
        if hid:
            return end, True, row, cuts
        if y > row * E.ROW + FOOT + 9 and y > path[0][1] + 6:  # it sinks on, into the foot of the next row
            cuts.append(x)
            row += 1
        elif y < row * E.ROW + FOOT - 9 and (on or abs(x - foot) > 40):
            break
        on = on or abs(y - row * E.ROW - FOOT) <= 9
        end = x
    return end, False, row, cuts


def level_side(jaw, flat, r, foot, above):
    """the level side from the foot of the tip outwards: [(row, x, text)]. It is a line, no corner with paper beside it: floors in the rows whose foot it touches, one stretch of paper at most, and at its end the slash that climbs on, or nothing where hair closes it"""
    s = 1 if flat == "right" else -1
    end, hair, row, cuts = level_run(jaw, flat, r, foot)
    out = []
    slash = "＼" if flat == "left" else "／"
    if not hair:  # it climbs on: the slash that lies there and runs on from the mark above it
        at = None
        w = E.width(slash)
        spots = range(round(end) - 3 * w, round(end) + w)
        if above and above[0] == row - 1 and (j := JOINS[flat].get((above[2], slash))):
            spots = range(above[1] + j[1], above[1] + j[2] + 1)
        for x in spots:
            q = lies(way(jaw[flat]), slash, flat, x, row)
            if q and q["far"] <= WHOLE + 3 * (len(spots) < w) and (at is None or q["far"] < at[0]):
                at = (q["far"], x)
        if at:
            end = at[1] + (w if flat == "left" else 0)
            out.append((row, at[1], slash))
    ends = [foot, *(p for c in cuts for p in (c - s * PAPER / 2, c + s * PAPER / 2)), end]
    parts = [[r + k, ends[2 * k], ends[2 * k + 1]] for k in range(len(cuts) + 1)]
    if not cuts and not hair and abs(end - foot) > PAPER + 8:  # one floor between two slashes would be a bowl: paper in it, nearer to the ear than to the chin
        side = abs(end - foot) - PAPER
        near = max(16, round(side * .55))
        parts = [[r, foot, foot + s * near], [r, end - s * (side - near), end]]
    for row_, a, b in parts:
        t = floor_text((b - a) * s + (3 if hair and b == end else 0)) if (b - a) * s > 0 else ""
        if t:
            hang = b if b == end and a != foot else None  # the outer piece hangs on the outer end, the inner one on the tip
            x = (hang - E.width(t) if s > 0 else hang) if hang is not None else (a if s > 0 else a - E.width(t))
            out.append((row_, round(x), t))
    return out


def slow_side(jaw, flat):
    """the level side where it rises or falls slowly: [(row, x, text)] in the groups that have its slope (`incline`), None where a floor stands for it"""
    x, y = tip(jaw)[:2]
    line = way(jaw[flat])
    part = incline.low(line, x)
    return part and incline.lay([p for p in line if part[0] - 9 <= p[0] <= part[1] + 9], *part, (x, y * E.ROW))


SKIN = 52  # dots from one lone corner mark to the next one a row higher: 63 places in 54 finished works have 22 to 44, the artist's own leaning chin over its source 51


def lone(jaw):
    """the slow side of a leaning head as single corner marks, one a row where the line crosses its middle, plain skin between them: [(row, x, mark)] from the tip outwards, the tip itself `>＜` in the row it lies in. None when the head does not lean, or when hardly a mark finds room"""
    jaw, flat = as_lean(jaw)
    if not flat:
        return None
    x, y = tip(jaw)[:2]
    mark, line, out = "＜" if flat == "right" else "＞", way(jaw[flat]), []
    r = int(y) if y % 1 >= .12 else int(y) - 1
    out = [(r, round(x) - 4, ">＜") if flat == "right" else (r, round(x) - 20, "＞<")]
    for row in range(r - 1, r - 6, -1):
        got = []
        for g in (mark, *(("イ",) if flat == "right" else ("込､", ")>｡"))):
            w = stroke(g, flat)[0]
            for k in range(-SKIN, SKIN + 1):
                q = lies(line, g, flat, out[-1][1] + k, row)
                if q and q["lean"] is not None and q["far"] <= NEAR and abs(q["lean"]) <= LEAN:
                    got.append((q["far"] + abs(q["lean"]) / 6 + (g != mark), out[-1][1] + k, g, q["hidden"]))
        if not got or min(got)[3]:
            break
        out.append((row, *min(got)[1:3]))
    return out if len(out) > 1 else None


def runs_on(jaw, pieces):
    """does the slow side go on from the tip in single corner marks, one row up and not farther than the eye goes?"""
    flat = as_lean(jaw)[1]
    if not flat:
        return False
    at = [(r, x + E.width(t[:i])) for r, x, t in pieces for i, c in enumerate(t) if c in ("＜<" if flat == "right" else "＞>") and t[i - 1:i + 2] != ")>｡"]
    low = max((r for r, _ in at), default=0)
    return any(r == low and q == r - 1 and 14 <= abs(u - x) <= SKIN for r, x in at for q, u in at)


def steep_end(jaw, steep, r):
    """the last mark of the steep side, whose foot is the tip: solid, the slash that has the slope there and runs on from the one above -> [(row, x, mark)] of the whole side"""
    cheek, line = one(jaw, steep, r, False), way(jaw[steep])
    by, s = [p for p in line if (r - .4) * E.ROW <= p[1] <= (r + 1.4) * E.ROW][::1 if steep == "left" else -1], 1 if steep == "left" else -1
    if len(by) < 2:
        return cheek
    best = None
    for g in ("＼", "∧", "込､") if s > 0 else ("／", "/", "ｲ"):  # the bent ones where the cheek is round there, and only when they lie plainly better
        w = stroke(g, steep)[0]
        for k in range(-6, 7):
            x = round((by[0][0] + by[-1][0]) / 2 - (w[0][0] + w[-1][0]) / 2) + k
            q = lies(by, g, steep, x, r)
            if q and q["lean"] is not None:
                c = q["far"] + abs(q["lean"]) / 6 + 1.5 * (g in "込､ｲ") + .5 * max(0, abs(x + w[-1][0] - tip(jaw)[0]) - 4) + (meet(steep, cheek[-1][1:], (x, g)) if cheek and cheek[-1][0] == r - 1 else 0)
                best = min(best or (c, x, g), (c, x, g))
    return cheek + ([(r, best[1], best[2])] if best else [])


def lean_chin(jaw):
    """the chin of a leaning head: the last slash of the steep side ends in the tip, and from its foot the level side runs on. Where that side turns sharply within a few dots its corner stands in the same row, `＼＿　＜`, `＞　＿／`; where it lies long and soft it is drawn as a line (`level_side`). None for an upright head. -> (row, {side: cheek marks}, [(row, x, text)])"""
    jaw, flat = as_lean(jaw)
    if not flat:
        return None
    steep = "left" if flat == "right" else "right"
    x, y = tip(jaw)[:2]
    r = closed(y)
    if (slow := slow_side(jaw, flat)):  # it rises or falls slowly: the steep side stands with its foot in the tip, and the groups run up to it
        high = min(q[0] for q in slow)
        climbs = one({flat: jaw[flat]}, flat, high, False) if not any(p[2] for p in jaw[flat]) else []
        return r, {steep: steep_end(jaw, steep, r), flat: climbs}, slow
    line = way(jaw[flat])
    low = max(range(len(line)), key=lambda i: line[i][1])
    off = next((p for p in line[::-1] if abs(p[0] - x) >= 25), line[0])
    sinks = off[1] > y * E.ROW + 2
    if sinks and abs(off[1] - (r + 1) * E.ROW - FOOT) < abs(off[1] - r * E.ROW - FOOT):
        r += 1  # the level side sinks away from the tip: its foot, not the tip, decides the row
    sign = 1 if steep == "left" else -1
    slash, corner = ("＼", "＜") if steep == "left" else ("／", "＞")
    down = next((k for k, p in enumerate(jaw[flat]) if p[1] == max(q[1] for q in jaw[flat])), len(jaw[flat]) - 1)
    cheek = {steep: one(jaw, steep, r, False), flat: one({flat: jaw[flat][:down + 1]}, flat, max(r, closed(line[low][1] / E.ROW))) if down > 1 else []}
    # the slash ends in the tip; it runs on from the one above
    end_ = [p for p in way(jaw[steep]) if 4 <= y * E.ROW - p[1] <= E.ROW]
    tall = math.degrees(math.atan2(abs(end_[0][1] - end_[-1][1]), abs(end_[0][0] - end_[-1][0]))) if len(end_) > 1 else 45
    spots = []
    for g, d in ((slash, 45), *((("/", 64),) if sign < 0 else ())):  # `／` in the place of a steep end cuts the corner of the chin off
        a = due = round(x) - E.width(g) if sign > 0 else round(x)
        if sinks:  # the row of the floor: the slash goes through the tip, which lies at its head or some dots further down
            (x0, y0), (x1, y1) = stroke(g, steep)[0]
            a = due = round(x - x0 - (x1 - x0) * min(1, max(0, (y * E.ROW - r * E.ROW - y0) / (y1 - y0))))
        if cheek[steep] and (j := JOINS[steep].get((cheek[steep][-1][2], g))):
            a = min(max(a, cheek[steep][-1][1] + j[1]), cheek[steep][-1][1] + j[2])
        spots.append((abs(a - due) + abs(tall - d) / 4, a, g))
    _, a, slash = min(spots)
    foot = a + E.width(slash) if sign > 0 else a
    # the corner stands where the level side has climbed half a row
    rise, high, hair = turning(line, y)
    c = round(rise) - (3 if sign > 0 else E.width(corner) - 3)
    c = max(c, foot + 34) if sign > 0 else min(c, foot - 34 - E.width(corner))
    joined = False
    if cheek[flat] and cheek[flat][-1][0] == r - 1 and (j := JOINS[flat].get((cheek[flat][-1][2], corner))):
        near_ = min(max(c, cheek[flat][-1][1] + j[1]), cheek[flat][-1][1] + j[2])
        c = near_ if abs(near_ - c) <= 14 or (near_ - foot if sign > 0 else foot - near_ - E.width(corner)) >= 11 else c  # what joins the mark above comes before the width of the paper
        joined = cheek[flat][-1][1] + j[1] <= c <= cheek[flat][-1][1] + j[2]
    room = c - foot if sign > 0 else foot - c - E.width(corner)
    if hair or room > (LONE if joined else PAPER) + 16 or line[low][1] > y * E.ROW + 6:
        side = level_side(jaw, flat, r, foot, cheek[flat][-1] if cheek[flat] else None)
        return r, cheek, [(r, a, slash), *side]
    floor = floor_text(min(16, max(6, room - 18))) if room >= 16 else ""
    return r, cheek, [(r, a, slash), *([(r, foot if sign > 0 else foot - E.width(floor), floor)] if floor else []), (r, c, corner)]


def two_corners(jaw):
    """the line of a leaning head turns sharply in one point, its chin. A second corner at the end of a cheek that hair covers = a lock of hair was followed instead of the jaw behind it. -> that side, or None"""
    _, flat = as_lean(jaw)
    if not flat or "under" not in jaw or turn(jaw, flat) < 35 or not any(len(p) > 2 and p[2] for p in jaw[flat][-3:-1]):
        return None
    return flat


def level_gap(jaw, pieces, near=()):
    """[JAW GAP] on a leaning head: paper in its level side, as far as that is seen. `near` = everything else in the plan: a collar that lies right along the line closes it as well"""
    jaw, flat = as_lean(jaw)
    if not flat:
        return []
    r, x = lean_chin(jaw)[0], tip(jaw)[0]
    if max(q[0] for q in pieces) < r:
        return []  # not drawn down to its floor yet
    end, hair, _, _ = level_run(jaw, flat, r, x)
    path = sorted((p[0], p[1]) for p in way(jaw[flat]))
    a, b = sorted((x, end))
    ink = {round(a), round(b)}
    for row, at, text in [*pieces, *near]:
        ys, xs = E.ink(text)
        for u, v in zip(xs + at, ys + row * E.ROW):
            if a <= u <= b and abs(v - np.interp(u, *zip(*path))) <= 14:
                ink.add(int(u))
    ink = sorted(ink)
    wide, start = max((v - u - 1, u) for u, v in zip(ink, ink[1:])) if len(ink) > 1 else (0, 0)
    s, beyond = (1, start + wide) if flat == "right" else (-1, start + 1)
    outer = [p for p in pieces if (p[1] + E.width(p[2]) / 2 - beyond) * s > 0]
    carried = any(q[0] == min(p[0] for p in outer) and q[0] < max(p[0] for p in outer) for q in outer) if outer else False
    if wide <= (CARRIED if carried or runs_on(jaw, pieces) else LONE):
        return []
    return [f"[JAW GAP] {wide} dots of paper in the {flat} side of this leaning jaw from x {start}, with the source line running through: the face is open there and the corner beside it floats. That side is a line" + (" up to the hair" if hair else "") + f"; finished ones leave 4 to 27. Let the floor run on (`＿＿＿／`, `＼＿　＿／`), or lay the edge of the collar along it when that is what the source has there"]


def turning(line, y):
    """the point of the level side where it has climbed half a row from the tip at height y: there stands its corner"""
    return next((p for p in line[::-1] if p[1] <= y * E.ROW - 8), line[0])


def hangs(jaw, pieces):
    """[CHIN]: on a leaning head the tip mark stands alone in a row below the level side"""
    flat = leaned(jaw)
    if not flat or runs_on(jaw, pieces):
        return []
    low = max(r for r, _, _ in pieces)
    last = [t.strip() for r, _, t in pieces if r == low and t.strip()]
    if len(last) != 1 or last[0] not in ("＞", "＜", "＞＜", "＞ ＜"):
        return []
    return [f"[CHIN] R{low:02d} `{last[0]}` hangs alone below the face: this head leans, its {flat} side comes nearly level into the tip. Tip, floor and the corner of that side stand in ONE row (`＼＿　　＜`, `＞　　＿／`), `T face` writes it out"]


def even_tip(pieces):
    """is the lowest row an even `＞＜`, close together? Only that hangs under a level side like an x; `＼__　＜` is what the artist does there"""
    row = max((r for r, _, _ in pieces), default=None)
    at = {c: x + E.width(t[:i]) for r, x, t in pieces if r == row for i, c in enumerate(t) if c in "＞＜"}
    return len(at) == 2 and 0 < at["＜"] - at["＞"] < 40


def pointed(jaw, pieces):
    """[JAW TIP]: a corner of the source that the drawing cuts off or rounds. `＞ ＜` point at the tip themselves (proportion.tip_of) and are not asked here"""
    t = tip(jaw)
    line = jaw.get("under") or jaw.get("left") or jaw["right"]
    if not t or t[2] == "low" or any(p[2:] == [True] and abs(p[0] - t[0]) < 6 for q in jaw.values() for p in q) or any(c in "＞＜≧≦く" for _, _, s in pieces for c in s):
        return []
    x, y, far = t[0], t[1] * E.ROW, []
    if t[2] == "tip" and "under" not in jaw:
        y = min(y, (closed(t[1]) + 1) * E.ROW)
    if t[2] == "tip" and len({m["side"] for m in marks(jaw, pieces) if m["row"] >= int((y - 1) // E.ROW) - 1}) < 2:
        return []  # one side is left open on purpose, or not drawn yet
    for r, left, s in pieces:
        ys, xs = E.ink(s)
        if len(xs):
            d = np.hypot(xs + left - x, ys + r * E.ROW - y)
            far.append((float(d.min()), f"`{s.strip()}` R{r:02d}"))
    if not far or min(far)[0] <= TIP or not line:
        return []
    return [f"[JAW TIP] blunt: the source turns at x {x:.0f}, R{y / E.ROW:.1f}, and the nearest ink ({min(far)[1]}) stands {min(far)[0]:.0f} dots from there. The last mark of the one side ends at that point and the first of the other begins there; no third mark rounds it"]


def open_rows(jaw, got):
    """[JAW OPEN]: a side, a row of it or the chin that the source shows and nobody drew; the checks of place and slope ask only the marks that are there"""
    rows, out = {}, []  # one open row in a cheek is no fault: 8 of 23 finished jaws have one
    for side in ("left", "right"):
        line, want = way(jaw[side]) if side in jaw else [], []
        for r in range(int(line[0][1] // E.ROW), int(line[-1][1] // E.ROW) + 1) if line else ():
            on = [p for p in line if r * E.ROW <= p[1] <= (r + 1) * E.ROW]
            if len(on) < 2:
                continue
            if abs(on[-1][0] - on[0][0]) >= FLAT:  # where a side runs nearly level into the tip it stays open on purpose (`＼__　＜`)
                continue
            if on[-1][1] - on[0][1] >= 9 and sum(p[2] for p in on) * 2 <= len(on):
                want.append(r)
        if len(want) > 2 or len(want) == 2 and not any(m["side"] == side for m in got):  # a side without a single mark is missed from its first open row on
            rows[side] = want
    has = {s: {m["row"] for m in got if m["side"] == s} for s in rows}
    low = {m["row"] for m in got}
    for side, want in rows.items():
        miss = [r for r in want if r not in has[side] and not (r == want[-1] and r in low)]  # in the last row one mark may close both sides
        if not has[side]:
            out.append(f"{side} side: nothing drawn, R{want[0]:02d} to R{want[-1]:02d}")
        elif len(has[side]) == 1 and len(miss) > 1:  # the mark in the chin row alone is no side
            out.append(f"{side} side: one mark in R{min(has[side]):02d}, nothing in " + " ".join(f"R{r:02d}" for r in miss))
        elif miss := [r for r in miss if r > min(has[side]) and (r - 1 in miss or r + 1 in miss)]:
            out.append(f"{side} " + " ".join(f"R{r:02d}" for r in miss))
    end = tip(jaw)
    foot = int((end[1] * E.ROW - 8) // E.ROW) if end else 0  # a tip in the upper third of a row is closed in the row above
    if len(has) == 2 and all(has.values()) and max(low) < foot and not any(p[2] for s in has for p in jaw[s][-2:]):
        out.append(f"the chin: the lowest mark stands in R{max(low):02d}, the tip of the source in R{foot:02d}")
    return [f"[JAW OPEN] the source shows the jaw, the drawing does not: {' | '.join(out)}. Lay a mark there; a row that hair or a hand hides gets `h` behind its point in `--jaw`"] if out else []


def form(jaw, got):
    """[JAW FORM]: every mark joins and lies on the line, and the face is ugly all the same. Three shapes that 0 of 23 finished jaws have and all 14 that were sent back had. They were found on those 14, so they are no proof that a silent jaw is beautiful"""
    whole, lies_ = as_lean(jaw)  # a leaning head has one corner, its chin; the other end of the floor is closed by hair or climbs on in a slash
    out, side = [], {s: sorted((m for m in got if m["side"] == s and not m["hidden"]), key=lambda m: m["row"]) for s in ("left", "right")}
    low, floors = max((m["row"] for m in got), default=0), [m for m in got if set(m["mark"]) <= set("_＿")]
    for s, q in side.items():
        q = [m for m in q if m not in floors]
        for a, b in zip(q, q[1:]):
            slash = bare(0, b["mark"])[1]  # written as one piece or as two, a slash on a floor is the same ink; in the last row it is the tip
            on = slash != b["mark"] or any(f["row"] == b["row"] and abs(f["x"] - b["x"] - E.width(b["mark"]) if s == "left" else f["x"] + E.width(f["mark"]) - b["x"]) <= 3 for f in floors)
            if b["row"] == a["row"] + 1 and kink(a["mark"], slash, on and b["row"] < low):
                out.append(f"R{a['row']:02d}-{b['row']:02d} {s}: `{a['mark']}` and right under it `{b['mark']}`, a kink. Between them stands one mark that bends: " + ("`∧`, then `込､` or `＼`" if s == "left" else "`/`, then `ｲ` or `イ`"))
        run = []
        for m in q:
            run = [*run, m["row"]] if m["mark"] in ("|", "l") and run and m["row"] == run[-1] + 1 else [m["row"]] if m["mark"] in ("|", "l") else []
            if len(run) == 4 and not (lies_ and upright(way(jaw[s]), run[0], run[-1])):
                out.append(f"R{run[0]:02d}-{run[-1]:02d} {s}: four uprights under each other, a wall. The cheek begins to turn after two")
    slow = sum(E.width(m["mark"]) for m in got if m.get("lies") and m["row"] >= low - 1)  # slow groups on the line, long enough for a line: they are the underside, no bar
    done = slow >= incline.ENOUGH or lies_ and (level_run(whole, lies_, low, tip(whole)[0])[1] or any(set(m["mark"]) & set("＼／") for m in side[lies_] if m["row"] >= low - 1))
    if all(side.values()) and not any(p[2] for q in jaw.values() for p in q[-2:]) and not done:
        if not any(set(m["mark"]) & set("＞＜>くイィｨ≧≦人个ﾉ") for m in got if m["row"] == low) and not any(set(m["mark"]) & set("＞＜く≧≦") for m in got if m["row"] == low - 1):
            out.append(f"R{low:02d}: the chin is a flat bar with no `＞` or `＜` at its ends, a pot")
    return ["[JAW FORM] " + " | ".join(out) + ". Of 23 finished jaws none does this" + (" (only a tiny face may end in a bar)" if "a pot" in out[-1] else "") + "; look at `.bare.png`, the face without hair"] if out else []


def underside(jaw):
    """the low part of the jaw as one line from left to right, both cheeks as far as they lie flatter than 60 degrees: [(x, y)]"""
    out = [(p[0], p[1] * E.ROW) for p in jaw.get("under", [])]
    for side, s in (("left", 1), ("right", -1)):
        q = way(jaw[side])[::-1] if side in jaw else []
        for a, b in zip(q, q[1:]):
            if (a[0] - b[0]) * s <= 0 or abs(a[1] - b[1]) > 1.74 * abs(a[0] - b[0]):
                break
            out += [a[:2], b[:2]]
    return sorted(set(out))


def groups(jaw, pieces):
    """the slow groups (`incline`) in a drawn jaw, each read as one stroke: ([(row, x, text, does it lie on the line)], the pieces without them)"""
    line, out, rest = underside(jaw), [], []
    line = incline.heights(line) if len(line) > 1 else None
    for r, x, t in pieces:
        at = 0
        for i, g in incline.split(t):
            u = x + E.width(t[:i])
            out.append((r, u, g, bool(line) and any(incline.lies(g, u + k, r, line) for k in (-2, 0, 2))))
            rest += [(r, x + E.width(t[:at]), t[at:i])] if t[at:i].strip(" 　") else []
            at = i + len(g)
        rest += [(r, x + E.width(t[:at]), t[at:])] if t[at:].strip(" 　") else []
    return out, rest


def standing(jaw, pieces):
    """a drawn jaw: (its single marks, its slow groups, both together as marks for the questions about the whole form)"""
    slow, plain = groups(jaw, pieces)
    got, side = marks(jaw, plain), as_lean(jaw)[1] or "under"
    return got, slow, got + [{"row": r, "x": x, "mark": g, "side": side, "off": 0, "far": 0, "lean": None, "hidden": False, "lies": on} for r, x, g, on in slow]


def faults(jaw, pieces, near=()):
    """what a drawn jaw is off: place, slope, joins, dotted runs, the corner"""
    if not jaw or not pieces:
        return []
    got, slow, stand = standing(jaw, pieces)
    out, off = [], {}
    said, joined = joins(jaw, got)
    lying, last = as_lean(jaw)[1], max((m["row"] for m in got), default=0)
    pointed_ = runs_on(jaw, pieces)
    for r, x, g, on in slow:
        if not on:
            out.append(f"[JAW OFF] R{r:02d} `{g}` ({lying or 'under'}) has another slope or height than the jaw there: it goes " + " ".join(f"{incline.degrees(a, b):+.0f}" for a, b in zip(incline.GROUPS[g][0], incline.GROUPS[g][0][1:])) + " degrees; `T face` prints those of the source stretch by stretch")
    low_ = underside(jaw)
    for a in slow:
        for b in slow:
            gap_ = b[1] - a[1] - E.width(a[2])
            if a is not b and abs(a[0] - b[0]) <= 1 and -4 <= gap_ <= 26 and a[2] != b[2] and incline.turns_back(a[:3], b[:3], incline.heights(low_)):
                out.append(f"[JAW JOIN] R{a[0]:02d} `{a[2]}` and R{b[0]:02d} `{b[2]}`: the line lies down again between them, a hill the source does not have. Where it already climbs `_､ ''｀` or `､丶｀` goes on, `__,,.､vヽ`` only begins a climb (face.md 7, slow lines)")
    for m in got:
        lean, side = m["lean"] or 0, "outside" if m["off"] > 0 else "inside"
        if m["hidden"] or m["side"] == lying and set(m["mark"]) <= set("_＿") and m["far"] <= FOOT - 5:  # the floor stands for a soft line: it touches it, it does not follow it
            continue
        if pointed_ and m["row"] == last and m["mark"] in "＞＜><" and m["far"] <= WHOLE + 5:  # the tip as a corner of its own: it stands in the point, it does not follow the slow side
            continue
        held = any(o is not m and o["row"] == m["row"] and (abs(o["x"] + E.width(o["mark"]) - m["x"]) <= 3 or abs(m["x"] + E.width(m["mark"]) - o["x"]) <= 3) and set(o["mark"] + m["mark"]) & set("_＿") for o in got)  # slash and floor in one line
        if m["side"] == "under":
            if m["far"] > (WHOLE + 5 if held or m["mark"] in "＞＜" and m["row"] == last else 9):
                off.setdefault((m["row"], "under", ("below" if m["off"] > 0 else "above") + " the line under the chin", ""), []).append((m["far"], m["mark"]))
            continue
        alone = not any(o["side"] == m["side"] and abs(o["row"] - m["row"]) == 1 and abs(o["off"]) <= ON for o in got)
        if alone and abs(m["off"]) > FAR:
            off.setdefault((m["row"], m["side"], f"{side} the jaw", ""), []).append((abs(m["off"]), m["mark"]))
        elif abs(lean) > max(35 if held and m["mark"] in "＼／" or m["mark"] in "＞＜＼／" and m["row"] == max(o["row"] for o in got if o["side"] == m["side"]) and (m["row"], m["side"]) in joined else LEAN_JOINED if (m["row"], m["side"]) in joined else 0, leaning(m["mark"], m["side"], lean)) and (len(m["mark"]) < 4 or m["mark"][0] in "＼_＿"):
            how = "lean the other way than the jaw there" if abs(lean) > 80 else f"degrees {'steeper' if lean > 0 else 'flatter'} than the jaw there"
            off.setdefault((m["row"], m["side"], how, "lean"), []).append((abs(lean), m["mark"]))
        elif not -INSIDE <= m["off"] <= OUTSIDE and not alone and not ((m["row"], m["side"]) in joined and abs(m["off"]) <= WHOLE):
            off.setdefault((m["row"], m["side"], f"{side} the jaw while the mark beside it lies on it: the line breaks there", ""), []).append((abs(m["off"]), m["mark"]))
    for side in ("left", "right"):  # marks that join each other may lie some dots off one by one; a whole side off is another face (mean of finished sides: 0 to 6 dots, 2 of 45 more)
        lie = [m["off"] for m in got if m["side"] == side and not m["hidden"]]
        if len(lie) > 2 and abs(sum(lie) / len(lie)) > 7 and (min(lie) > 1 or max(lie) < -1):
            off = {k: v for k, v in off.items() if k[1] != side or k[3] == "lean"}
            out.append(f"[JAW OFF] the whole {side} side lies {abs(sum(lie) / len(lie)):.0f} dots {'outside' if lie[0] > 0 else 'inside'} the jaw of the source: move it as one, its marks keep their steps")
    for (r, side, says, kind), q in off.items():
        names = " ".join(f"`{m}`" for m in dict.fromkeys(m for _, m in q))
        far = f"{max(q)[0]:.0f} "
        out.append(f"[JAW OFF] R{r:02d} {names} ({side}) " + (says if says.startswith("lean") else f"stands {far}{says}" if kind else f"lies {far}dots {says}"))
    out += said
    for side in ("left", "right"):
        rows = {}
        for m in got:
            if m["side"] == side and not m["hidden"]:
                rows.setdefault(m["row"], []).append(m["mark"])
        for name, test, most, says in (("DOTS", lambda q: any(c in DOTTED for c in q), 0, "little marks between solid strokes: the cheek looks crumpled and dirty. One mark of a finished jaw in each row (`|` `∧` `＼` `込､` `)>｡`, `/` `／` `ｲ` `イ`), or the row stays open"), ("HATS", lambda q: "∧" in q, 1, "one above the other they read as hats")):
            run = []
            for r in range(min(rows, default=0), max(rows, default=-1) + 2):
                if r in rows and test(rows[r]):
                    run.append(r)
                    continue
                if len(run) > most:
                    what = " ".join(dict.fromkeys(f"`{c}`" for r_ in run for c in rows[r_] if name == "HATS" or c in DOTTED))
                    out.append(f"[JAW {name}] {side} R{run[0]:02d}" + (f"-{run[-1]:02d}" if len(run) > 1 else "") + f" {what}: {says}")
                run = []
    little = [m for m in got if m["side"] == "under" and m["mark"] in DOTTED]
    if little:
        out.append(f"[JAW DOTS] under R{min(m['row'] for m in little):02d} {' '.join(dict.fromkeys('`' + m['mark'] + '`' for m in little))}: little marks along the chin look like dirt. One long level mark (`￣￣`, `＿＿`) where the line really lies level, paper for the rest")
    return out + form(jaw, stand) + open_rows(jaw, stand) + (level_gap(jaw, pieces, near) or gap(jaw, pieces, got)) + pointed(jaw, pieces) + (hangs(jaw, pieces) or (level(jaw) if even_tip(pieces) and not runs_on(jaw, pieces) else []))


def fits(jaw, more=()):
    """[{row, side, from, to, tall, hidden, marks: [{mark, x, far, lean}]}] for both cheeks: how the source runs there and what can lie on it"""
    out = []
    for side in ("left", "right"):
        if side not in jaw:
            continue
        line = way(jaw[side])
        s = 1 if side == "left" else -1
        for r in range(int(line[0][1] // E.ROW), int((line[-1][1] - 1) // E.ROW) + 1):
            on = [p for p in line if r * E.ROW <= p[1] <= (r + 1) * E.ROW]
            if len(on) < 2 or on[-1][1] - on[0][1] < 3:
                continue
            by, got = [p for p in line if (r - .4) * E.ROW <= p[1] <= (r + 1.4) * E.ROW], []
            by = by if side == "left" else by[::-1]
            for g in dict.fromkeys(m for m in (LEFT + ["/"] if side == "left" else RIGHT) + (["＞"] if side == "left" else ["＜", *more]) if m not in UNOFFERED):
                w = stroke(g, side)[0]
                u, v = min(w, key=lambda q: q[1]), max(w, key=lambda q: q[1])
                y = r * E.ROW + (u[1] + v[1]) / 2
                start = round(min(on, key=lambda p: abs(p[1] - y))[0] - (u[0] + v[0]) / 2)
                best = min(((q["far"], abs(k), start + k, q) for k in range(-5, 6) if (q := lies(by, g, side, start + k, r))), key=lambda q: q[:2])
                if best[3]["lean"] is None:
                    continue
                room = leaning(g, side, best[3]["lean"])
                if best[0] <= (NEAR if room == LEAN else NEAR_BARE) and abs(best[3]["lean"]) <= room:
                    got.append({"mark": g, "x": best[2], "far": best[0], "lean": best[3]["lean"]})
            out.append({"row": r, "side": side, "from": on[0][0], "to": on[-1][0], "tall": on[-1][1] - on[0][1], "hidden": sum(p[2] for p in on) * 2 > len(on), "marks": sorted(got, key=lambda q: q["far"] + abs(q["lean"]) / 6)})
    return out


def meet(side, a, b):
    """cost of mark b (x, mark) one row under mark a: 0 when the eye runs on"""
    (x, m), (u, n) = a, bare(*b)
    known = JOINS[side].get((m, n))
    if known:
        d = u - x
        over = max(0, known[1] - d, d - known[2])
        return over and 4 + 1.5 * over or abs(d - known[0]) * (1.5 if m == n == "|" else .2)
    u, v = stroke(a[1], side)[0], stroke(b[1], side)[0]
    foot, head = max(u, key=lambda q: q[1]), min(v, key=lambda q: q[1])
    far = max(0, math.dist((a[0] + foot[0], foot[1]), (b[0] + head[0], head[1] + E.ROW)) - 6)
    return 1 + (far and 4 + .7 * far)


TURNS = {  # what stands under what, row by row, in 23 finished jaws of Tera's: how often
    "left": {"∧込､": 5, "＞＞": 5, "＼＞": 5, "＼＼": 4, ")>｡＞": 9, "∧∧": 3, "込､＞": 3, "＼)>｡": 5, ")ｈ､＞": 2, "込､＼": 4, "||": 1, "|∧": 1, "∧)>｡": 1, ")>｡)ｈ､": 2, "込､)>｡": 2, ")>｡)>｡": 1},
    "right": {"イ＜": 14, "／イ": 7, "//": 5, "/／": 5, "＜＜": 4, "/ｲ": 4, "ｲ／": 4, "ｲ＜": 3, "/.ｲ": 2, ".ｲイ": 2, "ｲイ": 2, "|/": 1, "/イ": 1, ".ｲ＜": 1, "／/": 1, "／ｲ": 1, "||": 1, "|ｲ": 1, "／＜": 1, "/＜": 1}}
RARE = {")ｈ､": 1, "〕ｈ｡": 3, ".ｨi｢": 2, "ｨf{": 3, "ﾉ": 1.5, ".ィ(": 2}  # marks that stand in few of them or in none


def upright(line, r0, r1, most=5):
    """does the source itself stand upright through these rows? The steep side of a leaning head does"""
    x = [p[0] for p in line if r0 * E.ROW <= p[1] <= (r1 + 1) * E.ROW]
    return bool(x) and max(x) - min(x) <= most


def turned(side, up, low):
    """price of a mark under another by the habit of finished jaws"""
    return {0: 2, 1: .8}.get(TURNS[side].get(up + low, 0), 0) + 8 * kink(up, low)


def kink(up, low, floor=False):
    """an upright that goes over into a full slash at once: in 23 finished jaws never, `∧` `込､` `)>｡` `ｲ` stand between; in all four of a set that was called ugly"""
    return up == "|" and low[:1] in "＼／" or up in ("|", "/", "ﾉ", "∧") and (floor and low in "＼／" or bool(re.fullmatch(r"＼[_＿]+|[_＿]+／", low)))


def one(jaw, side, end=999, corner=True):
    """one cheek, down to the row of the tip: first that every mark runs on from the one above, then how near it lies to the source. The marks that bend in themselves (`込､` `)>｡` `ｲ` `イ`) are the slope between an upright and a slash and count like the straight ones; `∧` only right above a slanting one -> [(row, x, mark)]"""
    states, rows = {(None, None, 0): (0, [])}, [q for q in fits(jaw) if q["side"] == side and not q["hidden"] and q["row"] < end and q["tall"] >= 7]
    line, solid = way(jaw[side]) if side in jaw else [], ("|", "∧", "＼") if side == "left" else ("|", "/", "ﾉ", "／")
    for q in rows:
        r, nxt = q["row"], {}
        by = [p for p in line if (r - .4) * E.ROW <= p[1] <= (r + 1.4) * E.ROW][::1 if side == "left" else -1]
        mid = {m["mark"]: m["x"] for m in q["marks"] if m["mark"] not in "＞＜" or corner and r == end - 1 or "under" in jaw and q is rows[-1] and q["tall"] < 14}
        for g in solid:
            w = stroke(g, side)[0]
            mid.setdefault(g, round((q["from"] + q["to"]) / 2 - (w[0][0] + w[-1][0]) / 2))
        can = []
        for g, x in mid.items():
            for k in range(-8, 9) if g in solid else range(-4, 5):
                f = lies(by, g, side, x + k, r)
                if f and f["lean"] is not None and abs(f["off"]) <= 7 and abs(f["lean"]) <= min(leaning(g, side, f["lean"]), LEAN_JOINED + 4):
                    can.append((x + k, g, abs(f["off"]) * .45 + abs(f["lean"]) / 9 + RARE.get(g, 0)))
        for (x0, m0, run), (cost, path) in states.items():
            linked = bool(path) and path[-1][0] == r - 1
            for x, g, c in can:
                if len(g) > 1 and "_" in g.replace("＿", "_") and (q is not rows[-1] or end < 999):
                    continue  # a floor under a mark ends the cheek: one above the other they are a stair
                if linked and g == "ﾉ" and m0 in ("ﾉ", "/"):  # a row of commas, or steeper again on the way down
                    continue
                if g == "∧" and (q is rows[-1] or linked and m0 == "∧") or linked and m0 == "∧" and g not in ("＼", "込､", ")>｡", ")ｈ､", "＼__"):
                    continue
                c += cost + (meet(side, (x0, m0), (x, g)) + (g != m0) * .4 + turned(side, m0, g) + 8 * (LIES.get(g, 9) < LIES.get(m0, 0)) if linked else 0)
                n = min(run + 1, 4) if linked and g == m0 == "|" else 1
                c += (1 if n == 4 and upright(line, r - 3, r) else 8) * (n == 4)  # four uprights under each other are a wall (`form`)
                if (x, g, n) not in nxt or c < nxt[x, g, n][0]:
                    nxt[x, g, n] = (c, path + [(r, x, g)])
        for key, (cost, path) in states.items() if not can else ():
            nxt[key] = (cost + 6, path)
        states = nxt or states
    path = min(states.items(), key=lambda v: v[1][0] + (turned(side, v[0][1], ("＞" if side == "left" else "＜") if corner else "＼" if side == "left" else "／") if v[1][1] and v[1][1][-1][0] == end - 1 else 0))[1][1]
    if len(path) > 1 and "under" in jaw and path[-1][2] in "|/ﾉ" and path[-2][0] == path[-1][0] - 1 and jaw[side][-1][1] <= path[-1][0] + 1.2:
        r, x, m = path[-1]  # the line turns at the foot of this row: its last upright becomes the slash that turns
        t = "＼" if side == "left" else "／"
        if (d := JOINS[side].get((path[-2][2], t))) and abs(jaw[side][-1][0] - x - 1) >= 6:
            path[-1] = (r, path[-2][1] + d[0], t)
            if len(path) > 2 and path[-2][2] == path[-3][2] == "|" and path[-3][0] == r - 2:  # and the upright above it bends first: no kink
                y, bend = path[-3][1], "∧" if side == "left" else "/"
                path[-2] = (r - 1, y + JOINS[side]["|", bend][0], bend)
                path[-1] = (r, path[-2][1] + JOINS[side][bend, t][0], t)
    return path


FLOOR = [(E.width(t), t) for n in range(12) for t in ("＿" * n, "＿" * n + "_", "＿" * n + "__")]


def floor_text(want):
    """level marks as wide as asked, longest first, never wider"""
    return max(((w, t) for w, t in FLOOR if w <= want), default=(0, ""))[1]


def shut(jaw, left, right):
    """both cheeks closed by a floor in one line: `＼＿＿＿／`, `＼＿＿　＜`, `＞　＿＿　＜` -> (left, right, [(name, row, x, text)]), None when they do not come down side by side"""
    if not ("under" in jaw or level(jaw)):
        return None
    if left and not right and "right" in jaw and "under" not in jaw:  # that side lies too flat for any slash: its half of the tip stands where it comes in
        right = [(left[-1][0], round(jaw["right"][0][0]) - 13, "＜")]
    elif right and not left and "left" in jaw and "under" not in jaw:
        left = [(right[-1][0], round(jaw["left"][0][0]) - 2, "＞")]
    if not left or not right:
        return None
    left, right, floor = list(left), list(right), []
    lie = [p[1] * E.ROW for p in jaw.get("under", [jaw["left"][-1], jaw["right"][-1]])]
    low = sum(lie) / len(lie)
    if "under" in jaw and max(lie) - min(lie) > E.ROW:  # it falls or climbs: no floor
        return None
    if abs(left[-1][0] - right[-1][0]) > 1:  # something hides the line on one side: the floor hangs on the other cheek, as far as the eye goes on
        side = "left" if left[-1][0] > right[-1][0] else "right"
        r, x, m = (left if side == "left" else right)[-1]
        if m not in "＼／" or abs(low - (r * E.ROW + 15)) > WHOLE + 3:
            return None
        return left, right, [(r, x + 16 if side == "left" else x - 48, "＿" * 3)]
    step = lambda side, m, t: JOINS[side].get((m, t), (None,))[0]
    # both sides down to one row: `|` and `/` turn into a slash first, `／` and `＼` go on or bend towards the floor
    while (r := max(left[-1][0], right[-1][0])) * E.ROW + 18 < low - 9 or left[-1][0] != right[-1][0] or left[-1][2] not in "＼＞" or right[-1][2] not in "／＜":
        deeper = left[-1][0] == right[-1][0]
        for side, q in (("left", left), ("right", right)):
            a, x, m = q[-1]
            if a == r and not deeper:
                continue
            flat, slash = ("＞", "＼") if side == "left" else ("＜", "／")
            t = flat if m == slash else slash
            d = step(side, m, t)
            if d is None or m == flat:
                return None
            q.append((a + 1, x + d, t))
    r, x, m = left[-1]
    _, u, n = right[-1]
    foot, head = x + E.width(m), u
    if head - foot < 5:
        return left, right, floor
    if m == "＼" and n == "／":
        w, t = min(FLOOR, key=lambda q: abs(q[0] - (head - foot)))
        right = [(a, b + foot + w - head, c) for a, b, c in right]  # the whole right line moves so that the floor meets it
        floor.append((r, foot, t))
    elif m == "＼":
        floor.append((r, foot, floor_text(head - foot - 18)))
    elif n == "／":
        t = floor_text(head - foot - 18)
        floor.append((r, head - E.width(t), t))
    elif head - foot > GAP:
        t = floor_text(max(10, head - foot - 36))
        floor.append((r, round((foot + head - E.width(t)) / 2), t))
    return left, right, [q for q in floor if q[2]]


def gap(jaw, pieces, got):
    """[JAW GAP]: more paper in the floor of a jaw than the eye crosses. A leaning head with one nearly level side has its own question (`level_gap`)"""
    sides = {s: [m for m in got if m["side"] == s] for s in ("left", "right")}
    if level(jaw) or not all(sides.values()) or any(math.dist((jaw[s][-1][0], jaw[s][-1][1] * E.ROW), corner_of(jaw, s)) > 15 for s in sides if "under" in jaw) or any(p[2] for q in jaw.values() for p in q[-2:]) or any(p[2] for p in jaw.get("under", [])):
        return []
    last = {s: max(q, key=lambda m: m["row"]) for s, q in sides.items()}
    r = max(m["row"] for m in got)
    if min(m["row"] for m in last.values()) < r - 2 or tip(jaw)[1] - r > 1.6:
        return []  # the jaw is not drawn down to its floor yet
    spans = []
    for row, x, text in pieces:
        for i, c in enumerate(text):
            ys, xs = E.ink(c)
            if len(xs) and row >= r - 2:
                at = x + E.width(text[:i])
                spans.append((at + int(xs.min()), at + int(xs.max())))
    a, b = last["left"]["x"], last["right"]["x"] + E.width(last["right"]["mark"])
    spans, wide, end = sorted(q for q in spans if q[1] > a and q[0] < b), (0, 0), None
    for x0, x1 in spans:
        if end is not None:
            wide = max(wide, (x0 - end - 1, end))
        end = max(x1, end if end is not None else x1)
    if wide[0] <= GAP:
        return []
    return [f"[JAW GAP] {wide[0]} dots of paper in the floor of the jaw from x {wide[1]}: the two cheeks stand there as two lines. Finished jaws leave 18, seldom more than 24: let the floor run on to the tip (`＼＿＿　＜`), or a short one in the middle (`＞　 __ 　＜`)"]


def close(jaw):
    """the tip of a V as `＞ ＜`: (row, x of `＞`, blank between, x of `＜`), None when the tip is no V or does not lie so"""
    t = tip(jaw)
    if not t or t[2] != "tip" or "left" not in jaw or "right" not in jaw or level(jaw) or all(jaw[s][-1][2:] == [True] for s in ("left", "right")):
        return None
    y = t[1] * E.ROW
    r = int((y - 8) // E.ROW)
    gap = round(4 * (y - r * E.ROW - 8))
    if gap > WIDE:
        r, gap = r + 1, 0
    gap = min((w for w in (0, 5, 11, 16, 21, 22, 27, 32, 33, 38, 43, 48)), key=lambda w: abs(w - gap))
    x = round(t[0] - gap / 2)
    return r, x - E.width("＞"), gap, x + gap


LEVEL = [("￣", 1), ("＿", 16)]  # level marks by the height of their stroke; `ー - ､ _` out of the middle of the row made a band of crumbs (LEAST: shorter than this it is one, too)
LEAST = 16
BOW = 7  # dots a soft underside may bend away from the one level line that stands for it
MID = 10  # and so far `＿` may lie under a floor that runs through the middle of its row: the floor of a finished chin (71 faces) is `＿` `__` some 25 times, `-` or `―` 7 times and then right between two points, `＞-＜`


def floor_marks(part, r):
    """the line under the chin inside one row as level marks, each where the line has its height; where none has it the row stays open -> [(x, text)]"""
    x, end, out = part[0][0], part[-1][0], []
    y = lambda at: float(np.interp(at, part[:, 0], part[:, 1])) - r * E.ROW
    for m, h, bow in (*((m, h, BOW) for m, h in LEVEL), (*LEVEL[1], MID)):  # a soft bow stays one line: it is not cut into the pieces that touch it
        if end - x >= LEAST - 4 and max(abs(y(x + (end - x) * i / 12) - h) for i in range(13)) <= bow:
            return [(round(x), m * max(1, int((end - x + 4) // E.width(m))))]
    while x < end - 3:
        fit = [(abs(y(x + E.width(m) / 2) - h) - E.width(m) / 12, m) for m, h in LEVEL if x + E.width(m) <= end + 4 and abs(y(x + E.width(m) / 2) - h) <= 2.5]
        if not fit:
            x += 1
            continue
        m = min(fit)[1]
        if out and abs(out[-1][0] + E.width(out[-1][1]) - x) < 1:
            out[-1] = (out[-1][0], out[-1][1] + m)
        else:
            out.append((x, m))
        x += E.width(m)
    return [(round(a), t) for a, t in out if E.width(t) >= LEAST]


def slanting(part, r):
    """a stretch of the line under the chin that falls or climbs too steeply for level marks: the slashes that lie on it -> [(x, text)]"""
    side, got = ("left" if part[-1][1] > part[0][1] else "right"), []
    line = [(x, y, False) for x, y in part]
    for g in ("＼", "ヽ", "|") if side == "left" else ("／", "/", "ﾉ", "|"):
        w = stroke(g, side)[0] or [(0, 0)]
        for k in range(-5, 6):
            x = round((part[0][0] + part[-1][0]) / 2 - (w[0][0] + w[-1][0]) / 2) + k
            q = lies(line, g, side, x, r)
            if q and q["far"] <= NEAR + 1 and abs(q["lean"] or 0) <= LEAN:
                got.append((q["far"] + abs(q["lean"] or 0) / 6, x, g))
    return [(x, g) for _, x, g in sorted({g: (c, x, g) for c, x, g in sorted(got, reverse=True)}.values())[:3]]


def chins(jaw):
    """[(number, form)] of the diary's chins (`T forms jaw`) whose first and last mark can both lie on this line, in the row of the tip or the one above; a jaw with an underside: by what the line does where the cheeks end"""
    import diary as Q
    t, forms, can, out = tip(jaw), Q.forms()["jaw chin"], {}, []
    if not t:
        return []
    for q in fits(jaw, ("-く", "-＜")):
        can[q["row"], q["side"]] = {m["mark"] for m in q["marks"]}
    low = int((t[1] * E.ROW - 1) // E.ROW)
    flat = "under" in jaw or bool(level(jaw))
    for k, f in enumerate(forms, 1):
        show = f["show"].split(",")[0]
        got = [m for _, m in single(show.replace("　", " ").strip())]
        ends = (got[0], got[-1])
        lies_ = any(ends[0] in can.get((r, "left"), ()) and ends[1] in can.get((r, "right"), ()) for r in (low - 1, low))
        level_ = flat and any(c in show for c in "_＿")  # a level line between the two ends: only the forms that have one
        if lies_ and not flat or level_:
            out.append((k, f))
    return out or [(k, f) for k, f in enumerate(forms, 1) if not flat and not set("_＿") & set(f["show"])]  # a tip that only grazes its row: none lies on it to the dot, the eye chooses


def whole_chins(jaw):
    """the chins to choose from; a slow side has the slope of none of them"""
    side = as_lean(jaw)
    return [] if side[1] and slow_side(*side) else chins(jaw)


def offer(jaw, small=False):
    """the chins that can lie on this line, the line row by row with the marks that can lie on it, one jaw out of them as lines for the plan, and its tip"""
    rows = fits(jaw)
    out = ["1  the line first: on the sheet it stands alone beside the eyes. Is that the jaw of this person: where it turns, how round, how long the underside? If not, read it again before any mark"]
    side_ = as_lean(jaw)
    slow = side_[1] and slow_side(*side_)
    can = whole_chins(jaw)
    if slow:
        out += ["2  the chin: its level side rises or falls slowly, and no whole form with a floor `＿` has that slope. The groups in the ready jaw below have it; compare them with the degrees of the low part, stretch by stretch (face.md 7, slow lines)"]
    if can:
        out += ["2  the chin as one whole form, before single marks; these can lie on this line (their number as in `T forms jaw`, at real size on the second sheet). One of them, by what the line does there:"]
        out += [f"     {k}  {f['show']}" + (f"  ({f['note']})" if f["note"] else "") for k, f in can]
    out += ["3  the cheeks down to it, each mark joined to the one above:"]
    before = {}
    for q in rows:
        run = abs(q["to"] - q["from"])
        back = f"   << steeper than the row above ({before[q['side']]:.0f}): read it again" if q["tall"] > 14 and run < before.get(q["side"], 0) - 4 else ""
        before[q["side"]] = run if q["tall"] > 14 else before.get(q["side"], 0)
        out.append(f"  jaw {q['side']:5} R{q['row']:02d}: {q['from']:.0f} -> {q['to']:.0f}, {run:.0f} dots" + (f" in {q['tall']:.0f} of the 18 of this row" if q["tall"] < 14 else "") + "   "
                   + ("hidden, no mark" if q["hidden"] else "  ".join(f"`{m['mark']}` x {m['x']} ({m['far']:.0f} off)" for m in q["marks"][:5]) or "row of the tip, or no mark lies on it: face.md 7") + back)
    t, floor = tip(jaw), []
    if (lower := underside(jaw)):
        out.append("  the low part by its slope, left to right (+ rises to the right): " + "  ".join(f"x {a:.0f}-{c:.0f} {d:+.0f}°" for a, _, c, _, d in incline.stretches(lower)) + ". From 5 to 36 degrees neither `＿` nor a slash has it: face.md 7, slow lines")
    if "under" in jaw and not slow:
        for r, part in E.portions(E.smooth([(p[0], p[1] * E.ROW) for p in jaw["under"]])):
            part = np.array(part)
            a, b = part[0], part[-1]
            steep = abs(b[1] - a[1]) > .6 * abs(b[0] - a[0])
            can = slanting(part, r) if steep else floor_marks(part, r)
            floor += [f"put jawU{r}{'abcdef'[k] if len(can) > 1 and not steep else ''} {r} {x} ~0 {m}" for k, (x, m) in enumerate(can[:1] if steep else can[:6])]
            out.append(f"  jaw under R{r:02d}: x {a[0]:.0f} -> {b[0]:.0f}, from {a[1] - r * E.ROW:.0f} to {b[1] - r * E.ROW:.0f} dots under the top of the row   " + ((" or " if steep else "  ").join(f"`{t}` x {x}" for x, t in can) or "nothing lies on it: open"))
    lean = lean_chin(jaw)
    v = None if lean else close(jaw)
    ends = lean[1] if lean else {side: one(jaw, side, v[0] if v else 999) for side in ("left", "right")}
    whole = None if v or lean else shut(jaw, ends["left"], ends["right"])
    if whole:
        ends["left"], ends["right"], level_ = whole
        floor = [f"put jawU{r} {r} {x} ~0 {m}" for r, x, m in level_]
    if lean:
        floor = []  # its level side is part of the chin
        if (lock := two_corners(jaw)):
            out.append(f"  TWO CORNERS: this head leans, and its jaw turns sharply at the chin and once more at the {lock}, where hair covers it. A jaw has one corner; the second is mostly a lock that was followed. Read the {lock} side again: from the chin on behind the hair in one soft curve up to the ear, those points with `h`")
    plan = [f"put {'chin' + side[0].upper() if m in '＞＜' else 'jaw' + side[0].upper() + str(r)} {r} {x} ~0 {m}" for side in ("left", "right") for r, x, m in ends[side]] + floor
    if lean:
        plan += [f"put chin{('LMR' if len(lean[2]) == 3 else 'ABCDEFG')[k]} {r} {x} ~0 {m}" for k, (r, x, m) in enumerate(sorted(lean[2], key=lambda q: q[1]))]
    free = lone(jaw) if lean else None
    if v:
        r, a, _, b = v
        for up in (0, 1):  # the tip begins where the cheeks end, not only where the source has it; when they already touch there, a row higher
            on, spot = {q: [m for m in ends[q] if m[0] < r - up] for q in ends}, []
            for side, half, at in (("left", "＞", a), ("right", "＜", b)):
                q = on[side][-1] if on[side] else None
                known = q and q[0] == r - up - 1 and JOINS[side].get((q[2], half))
                spot.append((min(max(at, q[1] + known[1]), q[1] + known[2]) if known else at, bool(known) or bool(q) and q[0] == r - up - 1 and meet(side, (q[1], q[2]), (at, half)) <= 1))
            if spot[1][0] - spot[0][0] >= E.width("＞") and (not up or all(k for _, k in spot)):
                r, a, b, ends = r - up, spot[0][0], spot[1][0], on
                break
        plan = [q for q in plan if int(q.split()[2]) < r]
        blank = b - a - E.width("＞")
        plan += [f"put chinL {r} {a} ~0 ＞", *([f"put chin {r} {round((a + b + E.width('＞') - 10) / 2)} ~0 __"] if blank > GAP else []), f"put chinR {r} {b} ~0 ＜"]
        v = (r, a, blank, b)
    if plan:
        out += ["one jaw out of these to begin with: every mark runs on from the one above" + (", the head leans: the tip and the level side are one line" if lean else ", the floor is closed" if v or whole or floor else "; NO CHIN IS IN IT, the source runs too level there: `＼__　＜` or `＞.　_／`, tip and turn in one row (face.md 7, 4)") + ". It may lie some dots off the source; moved mark by mark onto it, it breaks. Beside it lay the one with your form of the chin (names as they stand: the checks go by them):", *("  " + p for p in plan)]
    ugly = form(jaw, standing(jaw, [(int(q[2]), int(q[3]), q[5]) for q in (p.split(None, 5) for p in plan)])[2]) if plan else []
    if ugly:
        out.append("  THIS READY JAW IS NOT ONE TO TAKE AS IT IS: " + ugly[0][11:] + ". A head that leans or is seen from below makes such a line: set the picture upright (`T frame --turn`) and read the jaw again, or take the tip of a leaning head (face.md 7)")
    if free:
        out += ["the same chin the other way, corner by corner: one mark a row where the slow line crosses its middle, plain skin between, the steep side with a slash down to the row above the tip: " + "  ".join(f"`{m}` R{r:02d} x {x}" for r, x, m in free) + ". Both ways are the artist's: lay both on one sheet and take one, never a mixture (face.md 7, a leaning head)"]
    if not v and not lean:
        out += level(jaw)
    if v:
        r, a, gap, b = v
        out.append(f"  the tip lies at x {t[0]:.0f}, R{t[1]:.1f}. As two halves: `＞` R{r:02d} x {a}, {gap} dots blank, `＜` x {b}; closer together they stand above the tip and the chin is blunt. Other tips: face.md 7, 4")
    elif t and t[2] == "corner":
        side = "left" if "left" in jaw and abs(jaw["left"][-1][0] - t[0]) < 13 else "right"
        out.append(f"  corner at x {t[0]:.0f}, R{t[1]:.1f}: the line turns by {turn(jaw, side):.0f} degrees in one point. The last mark of the cheek ends there, the first of the underside begins there, no third one rounds it")
    if small:
        at = {(q["row"], q["side"]): q for q in rows if not q["hidden"]}
        for (r, side), q in at.items():
            up, run = at.get((r - 1, side)), abs(q["to"] - q["from"])
            if up and up["tall"] >= 14 and q["tall"] >= 14 and abs(up["to"] - up["from"]) <= 10 and run >= 15:
                out.append(f"  small face, {side} cheek: {abs(up['to'] - up['from']):.0f} dots in R{r - 1:02d}, {run:.0f} in R{r:02d}, no row between for the turn: one mark in R{r:02d} that bends in itself ({'`込､`' if side == 'left' else '`ｲ` `イ`'}), no bare slash")
    return out
