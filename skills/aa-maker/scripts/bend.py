"""A round line (breast, hip, belly, calf, shoulder, sleeve, cheek, lock): first how it bends, then the marks. For every row the angle at which it comes in and goes out and how far it turns there; then the marks whose OWN stroke has these angles and lies there, and out of them one after the other so that the drawn line turns as the source does.
Angles from level: 0 runs to the right, 90 stands, under 90 it falls to the right (`＼` 45), over 90 to the left (`／` 135)."""
import json
import math
import re
from functools import lru_cache

import numpy as np

import engine as E
import jaw as J

ROW = E.ROW
STRAIGHT = 5  # degrees a row; under it a line counts as straight there
FLAT = 34  # nearer to level than this no single mark of a row has the slope: flat pieces take over
CLOSE, LEAN = 4, 16  # dots a mark may lie beside the line, degrees each end of it may lean otherwise
SOLID = ["|", "l", "/", "／", "＼", "∧", "/∧", "八", "叭", "ﾉ", "ノ", "ｲ", "イ", ")>｡", "込､", ")ｈ､", "√", "{", "}"]
DOTS = ["‘,", "`､"]  # they have the slope, but on white they are for the wide calm places
TWO = {"∧", "/∧", "八", "叭"}  # they have a second leg: right where another line begins or ends beside this one
DARK = {"√", "叭", "/∧"}  # they carry a dark gap or edge with them


@lru_cache(maxsize=None)
def known():
    return json.loads((E.RES / "bends.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def strokes(mark):
    """the strokes of a mark a line can run along, from its top to its foot"""
    if mark == "∧":
        return [[(7, 1), (12, 13)], [(7, 1), (2, 13)]]
    if mark == "/∧":
        return [[(E.width("/") + 7, 1), (E.width("/") + 12, 13)], J.STROKES["/"]]
    if mark in ("八", "叭"):
        return [J.STROKES["八"]["left"], J.STROKES["八"]["right"]] if mark == "八" else [[(9, 0), (10, 8), (14, 14)], [(4, 1), (4, 6), (0, 14)]]
    if mark == "込､":
        return [[(9, 2), (14, 11), (19, 13)]]
    q = J.STROKES.get(mark)
    if isinstance(q, list):
        return [q]
    ys, xs = E.ink(mark)
    head, foot = xs[ys <= ys.min() + 1], xs[ys >= ys.max() - 1]
    mid = xs[abs(ys - (ys.min() + ys.max()) / 2) <= 1]
    return [[(float(head.mean()), int(ys.min())), (float(mid.mean()) if len(mid) else float((head.mean() + foot.mean()) / 2), int((ys.min() + ys.max()) // 2)), (float(foot.mean()), int(ys.max()))]]


def angle(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def path(pts):
    """[(x, row)] -> the line, a point every dot, small wobbles of the reading out of it; from top to bottom"""
    pts = [(float(p[0]), float(p[1])) for p in pts]
    pts = pts if pts[0][1] <= pts[-1][1] else pts[::-1]
    q = np.array([p[:2] for p in J.way([(x, y, False) for x, y in pts])])
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
    t = np.arange(0, d[-1] + .5)
    q = np.c_[np.interp(t, d, q[:, 0]), np.interp(t, d, q[:, 1])]
    for _ in range(14):
        q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
    return q


def angles(q, reach=4):
    """the angle at every point, read over some dots to both sides. It goes on over the level: a line that lies and rises a little is at -5 or 185, not at the other end of the circle"""
    n = len(q)
    a = np.degrees(np.unwrap(np.radians([angle(q[max(0, k - reach)], q[min(n - 1, k + reach)]) for k in range(n)])))
    return a - 360 * round((float(np.median(a)) - 90) / 360)


def falling(q, climb=6):
    """(the part of the line that goes down, [the parts before and behind it that go up again]): a found line may run on over a top or back out of a hollow, and a row it visits twice has no one angle. Up to `climb` dots back, and no steeper than 30 degrees, is the round of its end"""
    y, low, at, best = q[:, 1], 0, (0, len(q) - 1), 0
    for k in range(len(y)):
        low = k if y[k] < y[low] else low
        if y[k] - y[low] > best:
            best, at = y[k] - y[low], (low, k)
    (i, j), lying = at, np.sin(np.radians(angles(q))) > -.5
    while i and y[i - 1] - y[at[0]] <= climb and lying[i - 1]:
        i -= 1
    while j < len(y) - 1 and y[at[1]] - y[j + 1] <= climb and lying[j + 1]:
        j += 1
    return q[i:j + 1], [p for p in (q[:i + 1], q[j:]) if len(p) > 12]


def rows(q):
    """[{row, from, to, enter, leave, full}]: where the line comes into each row and leaves it, and at which angle"""
    a, out = angles(q), []
    for r in range(int(q[:, 1].min() // ROW), int((q[:, 1].max() - .01) // ROW) + 1):
        on = np.flatnonzero((q[:, 1] >= r * ROW) & (q[:, 1] <= (r + 1) * ROW))
        on = max(np.split(on, np.flatnonzero(np.diff(on) > 1) + 1), key=len)  # it may come back into the row at its round end
        if len(on) < 3:
            continue
        out.append({"row": r, "from": float(q[on[0], 0]), "to": float(q[on[-1], 0]), "enter": float(a[on[0]]), "leave": float(a[on[-1]]), "tall": float(q[on[-1], 1] - q[on[0], 1])})
    return out


def senses(got, least=6):
    """[(first row, last row, degrees)]: the stretches in which the line turns one way; + stands up, - lies down. A turn of under six degrees counts with the stretch it lies in"""
    out = []
    for q in got:
        t = q["leave"] - q["enter"]
        if out and (abs(t) < least or abs(out[-1][2]) < least or t * out[-1][2] > 0):
            out[-1] = (out[-1][0], q["row"], out[-1][2] + t)
        else:
            out.append((q["row"], q["row"], t))
    return out


def shape(got):
    """in words: (sentence, [row in which the bend changes its sense])"""
    parts = senses(got)
    said = []
    for a, b, t in parts:
        rows_ = [q for q in got if a <= q["row"] <= b]
        most = max(rows_, key=lambda q: (q["leave"] - q["enter"]) * (1 if t > 0 else -1))
        said.append(f"R{a:02d}-{b:02d} " + ("nearly straight: one mark, one step" if abs(t) < STRAIGHT * min(3, len(rows_)) else f"it {'stands up' if (t > 0) == (rows_[0]['enter'] <= 90) else 'lies down'} by {abs(t):.0f} degrees, {abs(t) / len(rows_):.0f} a row" + (f", most of all in R{most['row']:02d}" if len(rows_) > 1 else "")))
    upright = next((q["row"] for q in got if min(q["enter"], q["leave"]) <= 90 <= max(q["enter"], q["leave"])), None)
    return "; ".join(said) + f" (soft curves of finished works: {known()['turn'][0]} to {known()['turn'][2]} a row, mostly {known()['turn'][1]})" + (f"; upright in R{upright:02d}, there it stands farthest out" if upright is not None else ""), [a for a, _, _ in parts[1:]]


def near(q, pts):
    """(mean and largest distance of points from the line, mean with its side (+ = right of it), index of the first and of the last)"""
    P = np.array(pts, float)
    d = np.hypot(P[:, None, 0] - q[None, :, 0], P[:, None, 1] - q[None, :, 1])
    k = d.argmin(1)
    far = d[np.arange(len(P)), k]
    side = np.sign(P[:, 0] - q[k, 0])
    return float(far.mean()), float(far.max()), float((far * side).mean()), int(k[0]), int(k[-1])


def along(st, x, r):
    out = []
    for a, b in zip(st, st[1:]):
        out += [(x + a[0] + (b[0] - a[0]) * t / 5, r * ROW + a[1] + (b[1] - a[1]) * t / 5) for t in range(6)]
    return out


def lies(q, a, mark, x, r):
    """how a mark at x lies on the line: {far, most, side, enter, leave (degrees its ends lean otherwise), own (angles of its strokes)}; the best of its strokes, None when it lies nowhere near"""
    best = None
    for st in strokes(mark):
        far, most, side, i, k = near(q, along(st, x, r))
        if most > 14:
            continue
        own = (angle(*st[:2]), angle(*st[-2:]))
        got = {"far": far, "most": most, "side": side, "enter": own[0] - float(a[i]), "leave": own[1] - float(a[k]), "own": own, "foot": (x + st[-1][0], r * ROW + st[-1][1]), "head": (x + st[0][0], r * ROW + st[0][1])}
        if best is None or cost(got) < cost(best):
            best = got
    return best


def cost(got):
    return got["far"] + (abs(got["enter"]) + abs(got["leave"])) / 14


def marks(q, solid=False, bare=False):
    """{row: [(cost, x, mark, how it lies)]}, the best places of every mark. bare = on white, one of a kind: no dotted ones, none that brings its own dark. (`)>｡` `)ｈ､` stay: 170 of 224 stand on white in finished works)"""
    a, out = angles(q), {}
    for row in rows(q):
        r, got = row["row"], []
        if row["tall"] < 7:
            continue
        for m in [g for g in SOLID if not (bare and g in DARK)] + ([] if solid or bare else DOTS):
            own = []
            for x in range(int(min(row["from"], row["to"])) - E.width(m) - 2, int(max(row["from"], row["to"])) + 4):
                g = lies(q, a, m, x, r)
                if g and g["far"] <= CLOSE and max(abs(g["enter"]), abs(g["leave"])) <= LEAN + 6 * (len(strokes(m)[0]) > 2):
                    own.append((cost(g) + (.8 if m in TWO else 0) + (.8 if m in DARK else 0) + (2.2 if m in DOTS else 0), x, m, g))
            got += sorted(own, key=lambda v: v[:2])[:5]
        out[r] = sorted(got, key=lambda v: v[:2])
    return out


def joined(up, low):
    """price of a mark under another: (x, mark, how it lies) both. The eye runs on when the foot of the one and the head of the other lie on one side of the line, and where finished works set the pair, at their distance"""
    (x, m, g), (u, n, h) = up, low
    pair = known()["pairs"].get(m + " " + n) or next(([9, w[1], w[0], w[2]] for t in J.JOINS.values() for k, w in t.items() if k == (m, n)), None)
    out = .5 * abs(g["side"] - h["side"])
    if pair:
        return out + .6 * max(0, pair[1] - (u - x), (u - x) - pair[3])
    return out + 1


def draw(q, solid=False, bare=False):
    """one mark a row, each on the line and all together turning as it does: [(row, x, mark, how it lies)]; a row without a mark is left out"""
    can, line = marks(q, solid, bare), rows(q)
    sense = 1 if line[-1]["leave"] > line[0]["enter"] else -1
    bends = {row["row"]: abs(row["leave"] - row["enter"]) for row in line}
    states = {None: (0, [])}
    for r in sorted(can):
        nxt = {}
        firm = [v for v in can[r] if v[2] not in DOTS]  # a dotted mark only where no solid one lies
        for c, x, m, g in (firm or can[r])[:40]:
            for key, (was, p) in states.items():
                extra = 0
                if p and p[-1][0] == r - 1:
                    pr, px, pm, pg = p[-1]
                    extra = joined((px, pm, pg), (x, m, g))
                    back = (g["own"][0] - pg["own"][1]) * sense  # the drawn line turns on, it does not turn back
                    extra += max(0, -back - 12) / 8
                    if m == pm and len(strokes(m)[0]) == 2 and bends[r] + bends[r - 1] > 14:
                        extra += 1.5  # the same straight stroke twice in a line that turns: the bend is gone
                v = was + c + extra
                if (x, m) not in nxt or v < nxt[x, m][0]:
                    nxt[x, m] = (v, p + [(r, x, m, g)])
        states = nxt or {k: (v + 6, p) for k, (v, p) in states.items()}
    return min(states.values(), key=lambda v: v[0])[1]


def flats(q):
    """[(x0, x1, degrees)] of the stretches that lie nearer to level than a single mark can: there flat pieces follow"""
    a = angles(q)
    low, out, k = [min(v, 180 - v) < FLAT for v in a], [], 0
    while k < len(low):
        if not low[k]:
            k += 1
            continue
        j = k
        while j + 1 < len(low) and low[j + 1]:
            j += 1
        if abs(q[j, 0] - q[k, 0]) >= 20:
            out.append((k, j))
        k = j + 1
    return out


def drawn(q, text, far=12):
    """what a text has on this line: [(row, x, mark, how it lies)], the nearest mark of every row"""
    a, out = angles(q), []
    names = re.compile("|".join(map(re.escape, sorted({*SOLID, *DOTS, "‘i,", "V/", "V", "｀､", "ﾔ", "(", ")"}, key=len, reverse=True))))
    for row in rows(q):
        r = row["row"]
        if r >= len(text) or row["tall"] < 7:
            continue
        got = [(cost(g), E.width(text[r][:m.start()]), m[0], g) for m in names.finditer(text[r]) if (g := lies(q, a, m[0], E.width(text[r][:m.start()]), r)) and g["far"] <= far]
        if got:
            _, x, m, g = min(got, key=lambda v: v[:2])
            out.append((r, x, m, g))
    return out


def stiff(q, had):
    """rows in which the drawing goes straight on while the line turns: [(first row, last row, mark, degrees the line turns there)]"""
    line, out, k = {row["row"]: row for row in rows(q)}, [], 0
    while k < len(had):
        j = k
        while j + 1 < len(had) and had[j + 1][0] == had[j][0] + 1 and had[j + 1][2] == had[k][2]:
            j += 1
        r0, r1, m = had[k][0], had[j][0], had[k][2]
        turned = abs(line[r1]["leave"] - line[r0]["enter"])
        if j > k and len(strokes(m)[0]) == 2 and turned >= 9 * (j - k + 1) and sum(v[3]["far"] for v in had[k:j + 1]) / (j - k + 1) > CLOSE:
            out.append((r0, r1, m, turned))
        k = j + 1
    return out


def pieces(pts, tall=2.5):
    """a found line [(x, y in dots)] cut where it stops going down: the parts of 2.5 rows and more as [(x, row)], from top to bottom"""
    out, run, sense = [], [], 0
    low = [pts[0]]
    for p in pts[1:]:
        if abs(p[0] - low[-1][0]) + abs(p[1] - low[-1][1]) >= 5:
            low.append(p)
    for a, b in zip(low, low[1:]):
        now = 1 if b[1] > a[1] else -1
        if not run or now == sense:
            run = run or [a]
            run.append(b)
        else:
            out.append(run)
            run = [a, b]
        sense = now
    out.append(run)
    return [[(x, y / ROW) for x, y in (r if r[0][1] < r[-1][1] else r[::-1])] for r in out if len(r) > 3 and abs(r[0][1] - r[-1][1]) >= tall * ROW]


def against(lines, text):
    """a text beside the curves the source itself has (`lines.json`): [(first row, last row, x, mark, degrees the line turns there, dots beside it)]"""
    out = {}
    for ln in lines:
        for pts in pieces([tuple(p) for p in ln["path"]]):
            q = path(pts)
            if abs(np.ptp(angles(q, 9))) < 18:
                continue
            had = drawn(q, text)
            for r0, r1, m, v in stiff(q, had):
                on = [g for r, _, n, g in had if r0 <= r <= r1]
                x = next(x for r, x, n, _ in had if r == r0)
                far = sum(g["far"] for g in on) / len(on)
                if (r0, x) not in out or far < out[r0, x][5]:
                    out[r0, x] = (r0, r1, x, m, v, far)
    return sorted(out.values())
