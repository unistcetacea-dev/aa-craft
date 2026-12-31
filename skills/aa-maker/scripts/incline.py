"""A line that rises or falls slowly, 5 to 36 degrees: between a floor `＿` and a slash there is a character for every slope. Read off finished works of the diary by drawing the line through them: in which height of the row each group enters, how steep each stretch of it is, where it leaves. A group is laid only where the source runs so."""
import math
import re

import numpy as np

import engine as E

# the line through the group: (dots from its left edge, height in the row), left to right; how many works have it. The chins they were read on: #422 (over its source) · #423 · #301 · #398 · #189 · #297 · #113 · #165 · #112 · #193 · #414
RISING = {  # degrees of each stretch
    "__,,.､vヽ`": ([(2, 16), (15, 15), (30, 11), (49, 3)], 94),  # 6 16 22, the whole row
    "_,,.､vヽ`": ([(2, 16), (10, 15), (25, 11), (44, 3)], 12),
    "_､＜⌒": ([(1, 16), (13, 8), (34, 1)], 52),  # 33 18; row on row it goes +32 to +35
    "_､イ": ([(1, 16), (11, 10), (23, 2)], 57),  # 31 36
    "_､rf〔": ([(1, 16), (14, 9), (24, 3)], 32),  # 28 28
    "-‐=≦⌒": ([(2, 9), (20, 9), (48, 2)], 42),  # 0 14, from the middle of the row out at its top
    "-‐=''^｀": ([(2, 9), (19, 9), (41, 2)], 93),  # 0 18
    "‐- -‐=''^｀": ([(2, 9), (22, 9), (39, 9), (62, 2)], 88),
    "=‐- -‐=''^｀": ([(2, 9), (24, 9), (47, 9), (70, 2)], 88),
    "_､ ''｀": ([(1, 16), (14, 9), (28, 2)], 69),  # 28 27: goes on where the line already climbs; so does the next one
    "､丶｀": ([(1, 13), (14, 8), (29, 1)], 151),  # 21 25
    "―=''^｀": ([(2, 9), (19, 9), (41, 2)], 40),
    "‐-‐=''^｀": ([(2, 9), (26, 9), (48, 2)], 14)}
FALLING = {
    "´^''=‐-": ([(3, 2), (24, 9), (43, 9)], 96),  # 18 0, from the top of the row to its middle
    "⌒うぅ=‐-": ([(4, 1), (21, 7), (40, 9), (59, 9)], 29),  # 20 6 0
    "うぅ=‐-": ([(2, 2), (16, 9), (40, 9)], 45),  # 26 0
    "⌒)iｯ｡,": ([(4, 2), (18, 8), (40, 15)], 17),  # 24 18; row on row +38
    "〕Iｯ｡,,_": ([(3, 3), (13, 9), (26, 15), (34, 16)], 24),  # 31 25 7
    ")>｡,,_": ([(2, 1), (12, 8), (24, 15), (35, 16)], 1)}  # 35 30 5
RESTING = {t: ([(1, 16.5), (E.width(t) // 2, 16.5), (E.width(t) - 1, 16.5)], 90) for n in range(8) for t in ("＿" * n, "＿" * n + "_", "＿" * n + "__") if t and E.width(t) >= 10}
GROUPS = {**RISING, **FALLING}
ALL = {**GROUPS, **RESTING}
STEEP = 36  # degrees from which on a slash of the cheek takes over
HEIGHT, LEANS, REST = 6, 13, 8  # dots a group may lie beside the line, degrees a stretch of it may differ, degrees up to which a level mark stands for the line
ONWARD = {"_､ ''｀", "､丶｀"}  # they carry a climb on into the next row and never begin one: at a tip they are crumbs
BACK = 8  # degrees a line may lie down again where two groups meet, against what the source does there
APART, STEP = 17, 8  # paper between two groups end to end (finished works: 0 to 16), and dots their heights may differ there
HEAVY = {"-‐=≦⌒": 1.6}  # three strokes over each other in one place of a thin line: only where nothing lighter lies so
AGAIN = {"_､＜⌒", "⌒)iｯ｡,", "_､イ"}  # the only groups that go on in themselves a row further; the others change with the slope
ENOUGH = 40  # a slow line shorter than this is no line: a single small group reads as a crumb


def degrees(a, b):
    """how steeply it rises to the right, falling is minus"""
    return math.degrees(math.atan2(a[1] - b[1], b[0] - a[0]))


def stretches(line, off=1.2):
    """[(x, y, x, y, degrees)] of a line [(x, y dots)], as few straight stretches as follow it within `off` dots"""
    line = sorted((float(p[0]), float(p[1])) for p in line)

    def cut(a, b):
        (x0, y0), (x1, y1) = line[a], line[b]
        far = [(abs((y1 - y0) * (x - x0) - (x1 - x0) * (y - y0)) / (math.hypot(x1 - x0, y1 - y0) or 1), k) for k, (x, y) in enumerate(line[a + 1:b], a + 1)]
        return [a, b] if not far or max(far)[0] <= off else cut(a, max(far)[1])[:-1] + cut(max(far)[1], b)
    at = cut(0, len(line) - 1) if len(line) > 1 else []
    return [(*line[a], *line[b], degrees(line[a], line[b])) for a, b in zip(at, at[1:])]


def heights(line):
    """(first x, height of the line at every dot from there on)"""
    xs, ys = zip(*sorted((float(p[0]), float(p[1])) for p in line))
    first = math.floor(xs[0])
    return first, np.interp(np.arange(first, math.ceil(xs[-1]) + 1), xs, ys)


def beside(text, x, r, line):
    """how a group at x in row r lies on the line (`heights`): (dots beside it at worst, degrees off at worst), None where the line does not reach"""
    pts, (first, ys) = ALL[text][0], line
    if x + pts[0][0] < first - 4 or x + pts[-1][0] > first + len(ys) + 3:
        return None
    at = lambda u: float(ys[min(max(x + u - first, 0), len(ys) - 1)]) - r * E.ROW
    far = max(abs(h - at(u)) for u, h in pts)
    if far > HEIGHT + 3:
        return far, 90
    return far, max(abs(degrees(a, b) - degrees((a[0], at(a[0])), (b[0], at(b[0])))) for a, b in zip(pts, pts[1:]))


def lies(text, x, r, line):
    """does the group lie on the line there, by height and by slope?"""
    got = beside(text, x, r, line)
    return got and got[0] <= HEIGHT + 3 * (text in RESTING) and got[1] <= (REST if text in RESTING else LEANS)


def turns_back(p, q, line):
    """does the eye go over a hill where group q (right) follows group p (left)? (row, x, text) both; line = `heights`. A line that climbs goes on in a group that climbs as steeply (`..=''^｀` -> `_､ ''｀` in the row above, #208), never in one that begins level again (`__,,.､vヽ``): there it bends a second time (Tera)"""
    first, ys = line
    at = lambda x: float(ys[min(max(round(x) - first, 0), len(ys) - 1)])
    (r, x, t), (r2, x2, t2) = p, q
    e, s = ALL[t][0], ALL[t2][0]
    end, begin = degrees(e[-2], e[-1]), degrees(s[0], s[1])
    w = 14
    was, goes = (degrees((0, at(v)), (w, at(v + w))) for v in (x + e[-1][0] - w, x2 + s[0][0]))
    up = end + begin >= 0  # it climbs to the right: the slope may only grow; a falling one only wanes
    return (abs(begin) - abs(end) if up else abs(end) - abs(begin)) < (abs(goes) - abs(was) if up else abs(was) - abs(goes)) - BACK


def lay(line, a, b, tip):
    """the groups that lie end to end on the line between x a and b: each on it by height and slope, each beginning at the height where the one before ended. tip = (x, y): the end they have to reach. [(row, x, text)], left to right; None when there is no such line of them"""
    can, line = [], heights(line)
    for t, (pts, works) in ALL.items():
        for x in range(int(a) - 3, int(b) - E.width(t) + 4):
            y = line[1][min(max(x + E.width(t) // 2 - line[0], 0), len(line[1]) - 1)]
            for r in range(int(y // E.ROW) - 1, int(y // E.ROW) + 2):
                if lies(t, x, r, line):
                    got = beside(t, x, r, line)
                    can.append((x, x + E.width(t), r, t, got[0] * .25 + got[1] * .06 + 2 - .25 * math.log(works) + HEAVY.get(t, 0)))
    can.sort()
    ends = lambda q, k: ALL[q[3]][0][k][1] + q[2] * E.ROW
    right = abs(tip[0] - b) < abs(tip[0] - a)  # the tip lies at the right end
    open_ = lambda d: .1 * max(0, d) if d <= 8 else .8 + .35 * (d - 8)
    meets = lambda q, k: open_(abs((q[1] if k else q[0]) - tip[0])) + .3 * max(0, abs(ends(q, -k) - tip[1]) - 6)
    best = []
    for i, q in enumerate(can):
        m = (999 if q[3] in ONWARD else open_(q[0] - a) if right else meets(q, 0), None)
        for j, p in enumerate(can[:i]):
            d, step = q[0] - p[1], abs(ends(p, -1) - ends(q, 0))
            if -3 * (p[2] != q[2]) <= d <= APART and step <= STEP and not (p[3] in RESTING and q[3] in RESTING) and (q[3] in AGAIN if p[3] == q[3] else not turns_back((p[2], p[0], p[3]), (q[2], q[0], q[3]), line)):
                c = best[j][0] + open_(d) + .15 * step + .5 * (d < 2 and p[2] != q[2])  # in two rows they need a dot or two, else the end of the one lies on the beginning of the other
                if c < m[0]:
                    m = (c, j)
        best.append((m[0] + q[4], m[1]))
    if not can:
        return None
    done = lambda i: best[i][0] + (meets(can[i], 1) if right else open_(b - can[i][1]))
    i, out = min(range(len(can)), key=done), []
    while i is not None:
        out.append(can[i])
        i = best[i][1]
    out = out[::-1]
    free = max(out[0][0] - a, b - out[-1][1])
    return [(r, x, t) for x, _, r, t, _ in out] if out[0][3] not in ONWARD and any(q[3] in GROUPS for q in out) and free <= APART + 5 else None


def low(line, foot):
    """the slow part of a line, going out from x foot: as far as it stays under STEEP degrees and nothing hides it -> (x, x) left to right, None where it is too short for a line or stays inside half a row (then a floor stands for it). line = [(x, y, hidden)]"""
    s = 1 if sum(p[0] for p in line) / len(line) > foot else -1
    path = sorted(((p[0] - foot) * s, p[1], p[2]) for p in line if (p[0] - foot) * s >= -1)
    end = len(path)
    for k, p in enumerate(path):
        if k and (p[2] and path[k - 1][2] or p[0] > 14 and math.degrees(math.atan2(abs(p[1] - np.interp(p[0] - 14, [q[0] for q in path], [q[1] for q in path])), 14)) > STEEP):
            end = k
            break
    on = path[:end]
    if len(on) < 2 or on[-1][0] < ENOUGH or max(p[1] for p in on) - min(p[1] for p in on) <= E.ROW / 2 - 1:
        return None
    return tuple(sorted((foot, foot + on[-1][0] * s)))


CHEEK = {"_､イ", "_､rf〔"}  # they are marks of a cheek as well (`jaw.RIGHT`) and are asked there, one by one
SPLIT = re.compile("|".join(map(re.escape, sorted(set(GROUPS) - CHEEK, key=len, reverse=True))))


def split(text):
    """[(place, group)] of the groups in a piece; the longest first, floors before and after them stay what they are"""
    return [(m.start(), m[0]) for m in SPLIT.finditer(text)]
