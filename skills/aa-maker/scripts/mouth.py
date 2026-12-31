"""An open mouth is ONE line round its opening. Which marks lie on it and where, by how many dots one misses the next where it hands over to it, and marks that were chosen laid so that each begins where the last one ended.
Nothing here chooses a mouth: the drawer says what kind it is and which edges tell it (face.md 5)."""
import math
from functools import lru_cache

import numpy as np

import engine as E

LINES = "／/ノﾉ＼ヽ、､ー―ｰ‐-￣_＿⌒()〈〉"  # what draws a stretch of an opening in finished works
SQUARE, SHARP = "┐┌「rf", "乂ｧツ、､,'"  # what stands on a corner: one that opens 80 degrees and more, a pointed one
NEAR, LEAN = 5.0, 34  # dots and degrees within which ink still draws the edge
MISS = 4  # 15 of 16 joints of finished mouths miss each other by less, the middle one by 1
WRITE = {w for w in range(420) if w == 0 or (E.width(b := E.blanks(w)) == w and not set(b) - set("　 "))}


def outline(pts):
    """[(x, row)] once round -> points in dots, one a dot, the way the clock goes"""
    p = np.array([(x, r * E.ROW) for x, r in pts], float)
    p = np.roll(p, -int(p[:, 0].argmin()), 0)  # from the left corner on, wherever the reading began
    q = np.vstack([p, p[:1]])
    if (q[:-1, 0] * q[1:, 1] - q[1:, 0] * q[:-1, 1]).sum() < 0:
        q = q[::-1]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
    at = np.arange(0, s[-1], 1.0)
    return np.stack([np.interp(at, s, q[:, 0]), np.interp(at, s, q[:, 1])], 1)


def three(pts):
    """the two corners and the lowest point (None when a corner is as low) of an outline [(x, row)]"""
    a, b, low = min(pts), max(pts), max(pts, key=lambda q: q[1])
    return [list(a), list(b)], list(low) if (low[1] - max(a[1], b[1])) * E.ROW >= 3 and a[0] < low[0] < b[0] else None


def slope(p, k=3):
    d = np.roll(p, -k, 0) - np.roll(p, k, 0)
    return np.degrees(np.arctan2(d[:, 1], d[:, 0]))


@lru_cache(maxsize=None)
def strokes(c):
    """the ink of a mark (x, y) and the direction in which it runs at each dot"""
    ys, xs = E.ink(c)
    dots = np.stack([xs + .5, ys + .5], 1).astype(float)
    way = np.full(len(dots), np.nan)
    for i, q in enumerate(dots):
        w = dots[np.hypot(*(dots - q).T) < 4] - q
        if len(w) >= 4:
            way[i] = math.degrees(math.atan2(*np.linalg.eigh(np.cov(w.T))[1][::-1, 1]))
    return dots, way


@lru_cache(maxsize=4096)
def _touch(key, r, x, c):
    p, a = SHAPES[key]
    dots, way = strokes(c)
    if not len(dots):
        return None
    d = dots + (x, r * E.ROW)
    far = np.hypot(p[:, None, 0] - d[None, :, 0], p[:, None, 1] - d[None, :, 1])
    off = np.abs((way[None] - a[:, None] + 90) % 180 - 90)
    far = np.where(off < LEAN, far, 99.0)  # ink that runs across the edge does not draw it; a speck (nan) draws none
    j = far.argmin(1)
    best = far[np.arange(len(p)), j]
    n = np.stack([-np.sin(np.radians(a)), np.cos(np.radians(a))], 1)
    return best, ((d[j] - p) * n).sum(1), d[j]


SHAPES = {}


def shape(p):
    key = p.tobytes()
    if key not in SHAPES:
        SHAPES[key] = (p, slope(p))
    return key


def spread(marks):
    """[(row, x, text)] -> one entry a character"""
    out = []
    for r, x, t in marks:
        for c in t:
            if c not in " 　.:;":
                out.append((r, x, c))
            x += E.width(c)
    return out


def walk(p, marks):
    """round the edge: [(mark, first dot, last dot, how far beside at both ends, the ink there)] in the order of the clock, and the marks that carry nothing"""
    key, G = shape(p), spread(marks)
    T = [_touch(key, *g) for g in G]
    own = []
    for i in range(len(p)):
        best = min(((t[0][i], g) for g, t in enumerate(T) if t is not None and t[0][i] < NEAR), default=None)
        own.append(None if best is None else best[1])
    runs = []
    for i, g in enumerate(own):
        if g is None:
            continue
        if runs and runs[-1][0] == g and i - runs[-1][2] <= 4:
            runs[-1][2], runs[-1][3] = i, runs[-1][3] + 1
        else:
            runs.append([g, i, i, 1])
    if len(runs) > 1 and runs[0][0] == runs[-1][0] and runs[0][1] + len(p) - runs[-1][2] <= 4:
        runs[0][1], runs[0][3] = runs[-1][1] - len(p), runs[0][3] + runs[-1][3]
        runs.pop()
    runs = [q for q in runs if q[3] >= 2]
    carry = {r[0] for r in runs}
    return [(G[g], a, b, float(T[g][1][a % len(p)]), float(T[g][1][b % len(p)])) for g, a, b, _ in runs], [q for g, q in enumerate(G) if g not in carry and away(p, *q) > 3]


def away(p, r, x, c):
    """how far the nearest ink of a mark lies from the edge"""
    d = strokes(c)[0] + (x, r * E.ROW)
    return float(np.hypot(p[:, None, 0] - d[None, :, 0], p[:, None, 1] - d[None, :, 1]).min()) if len(d) else 0.0


def joints(p, marks):
    """[(mark, next mark, dots of edge without ink between them, by how many dots they miss each other sideways)], and the marks beside the edge"""
    runs, idle = walk(p, marks)
    if len(runs) < 2:
        return [], idle
    return [(a[0], b[0], (b[1] - a[2]) % len(p), round(b[3] - a[4], 1)) for a, b in zip(runs, runs[1:] + runs[:1])], idle


def bad(p, marks, reach=9):
    """the joints of a mouth that do not hold: [(mark, next, dots)]; over a longer piece of bare edge nothing has to meet"""
    return [(a, b, abs(j)) for a, b, gap, j in joints(p, marks)[0] if gap <= reach and abs(j) > MISS]


def opening(p, i, k=9):
    """how wide the edge opens at one of its points, in degrees"""
    u, v = p[(i - k) % len(p)] - p[i], p[(i + k) % len(p)] - p[i]
    return math.degrees(math.acos(max(-1, min(1, float(u @ v) / ((np.hypot(*u) * np.hypot(*v)) or 1)))))


def lying(p, most=5):
    """for each stretch of the edge the marks whose ink lies on it: [(name, degrees, a point of it, [(mark, row, x, dots beside)])]; at the two corners how wide they open instead of the degrees"""
    key = shape(p)
    L, R = int(p[:, 0].argmin()), int(p[:, 0].argmax())
    n, found = len(p), []
    up, down = [(L + i) % n for i in range((R - L) % n + 1)], [(R + i) % n for i in range((L - R) % n + 1)]
    third = lambda w: [w[:len(w) // 3], w[len(w) // 3:2 * len(w) // 3], w[2 * len(w) // 3:]]
    for r in range(int(p[:, 1].min() // E.ROW), int(p[:, 1].max() // E.ROW) + 1):
        for c in dict.fromkeys(LINES + SQUARE + SHARP):
            for x in range(int(p[:, 0].min()) - 16, int(p[:, 0].max()) + 4):
                t = _touch(key, r, x, c)
                if t is None:
                    continue
                d = strokes(c)[0] + (x, r * E.ROW)
                far = np.hypot(p[:, None, 0] - d[None, :, 0], p[:, None, 1] - d[None, :, 1])
                if (lies := (far.min(0) < 3.2).mean()) > (.8 if c in "()〈〉⌒" else .55):
                    found.append((c, r, x, t[0] < 3.2, far.min(1), lies))
    out = []
    corner = lambda i: [(i + k) % n for k in range(-5, 6)]
    names = [("left corner", corner(L), L)] + [(f"upper lip, {s}", w, None) for s, w in zip(("left", "middle", "right"), third(up))] + [("right corner", corner(R), R)] + [(s, w, None) for s, w in zip(("right side", "floor", "left side"), third(down))]
    for name, w, at in names:
        best, wide = {}, at is not None and opening(p, at)
        for c, r, x, on, far, lies in found:
            if at is None:
                if c not in LINES or on[w].sum() < min(4, len(w) * .5):
                    continue
                s = on[w].mean() + .8 * lies - .12 * far[w][on[w]].mean()
            else:
                if c not in (SQUARE if wide >= 88 else SHARP if wide < 72 else SQUARE + SHARP) or far[at] > 3:
                    continue
                s = lies - .15 * far[at]
            best[c] = max(best.get(c, (-9,)), (s, r, x))
        got = sorted(((s, c) for c, s in best.items()), reverse=True)[:most]
        v = p[w[-1]] - p[w[0]]
        lean = wide if at is not None else (math.degrees(math.atan2(-v[1], v[0])) + 90) % 180 - 90
        out.append((name, lean, p[w[len(w) // 2]], [(c, s[1], s[2]) for s, c in got]))
    return out


def lay(p, rows):
    """[(row, [pieces of one or more characters written side by side])] -> [(row, x, piece)]: every piece on the edge, each beginning where the last one ended, and the blanks between the pieces of a row writable. The drawer chose the marks, only x is looked for"""
    key = shape(p)
    want = [(r, t) for r, ts in rows for t in ts]
    lo, hi = int(p[:, 0].min()) - 18, int(p[:, 0].max()) + 6

    ends = []  # the outer mark of the row in which a corner lies stands on that corner, else it is another one's mouth: (which mark, its x)
    for i, side, out in ((int(p[:, 0].argmin()), min, np.min), (int(p[:, 0].argmax()), max, np.max)):
        row = min({r for r, _ in want}, key=lambda r: abs(r * E.ROW + 9 - p[i, 1]))
        k = side(k for k, (r, _) in enumerate(want) if r == row)
        ends.append((k, round(p[i, 0] - out(E.ink(want[k][1])[1]))))

    def cost(marks):
        got = 0.0
        for r in {m[0] for m in marks}:
            line = [m for m in marks if m[0] == r]
            for (_, x, t), (_, y, _) in zip(line, line[1:]):
                g = y - x - E.width(t)
                got += 200 - g if g < 0 else 0 if g in WRITE else 12
        js, idle = joints(p, marks)
        got += sum(min(abs(j), 12) ** 1.5 * min(1, max(0, 2 - g / 14)) for _, _, g, j in js) + 9 * len(idle)
        covered = set()
        for a, i, j, s, e in walk(p, marks)[0]:
            covered |= {k % len(p) for k in range(i, j + 1)}
            got += .8 * (abs(s) + abs(e))
        got += sum(1.3 * abs(marks[k][1] - x) for k, x in ends)
        return got - .5 * len(covered)

    def alone(r, t):
        best = []
        for x in range(lo, hi):
            q = [_touch(key, r, x + E.width(t[:i]), c) for i, c in enumerate(t) if c not in " 　"]
            q = [v for v in q if v is not None]
            on = sum(((v[0] < NEAR) * (NEAR - v[0])).sum() for v in q)
            best.append((-on, x))
        return [x for _, x in sorted(best)[:10]]

    first = [alone(r, t) for r, t in want]
    starts = [[(r, f[min(k, len(f) - 1)], t) for (r, t), f in zip(want, first)] for k in (0, 3, 6)]
    starts.append([(r, dict(ends).get(k, x), t) for k, (r, x, t) in enumerate(starts[0])])
    last = None
    for marks in starts:
        now = cost(marks)
        n = len(marks)
        for reach in (8, 4, 3, 2):
            for i, j in [(i, i + 1) for i in range(n)] + [(i, i + 2) for i in range(n - 1)] * (reach < 8):  # one by one, then two neighbours together
                here = marks
                for by in range(-reach, reach + 1):
                    new = here[:i] + [(r, x + by, t) for r, x, t in here[i:j]] + here[j:]
                    if by and (c := cost(new)) < now - 1e-6:
                        now, marks = c, new
            for by in range(-3, 4):  # and the whole
                new = [(r, x + by, t) for r, x, t in marks]
                if (c := cost(new)) < now - 1e-6:
                    now, marks = c, new
        if last is None or now < last[0]:
            last = (now, marks)
    return last[1]


def words(p, marks):
    """how the marks of a mouth join, as one line"""
    js, idle = joints(p, marks)
    near = [(a, b, abs(j)) for a, b, g, j in js if g <= 9]
    out = ", ".join(f"`{a[2]}` to `{b[2]}` {j:.0f}" for a, b, j in near)
    say = f"joints, dots beside each other: {out}" if out else "no mark touches the next: the eye closes the line"
    if near and max(j for *_, j in near) > MISS:
        say += f". Over {MISS} the line breaks there (in finished mouths 1 is usual, 15 of 16 stay under {MISS})"
    if idle:
        say += ". On no edge of the source: " + " ".join(f"`{c}` R{r:02d} x {x}" for r, x, c in idle)
    return say
