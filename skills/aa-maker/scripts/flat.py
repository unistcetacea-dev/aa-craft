"""Flat stretches: a line that lies nearly level inside one row is written as one group of small marks, `｀`～､、` `_､-''~` `￣ﾆ=- _`.
Spelled mark by mark, or mirrored from a rising one, it comes out as a group that nobody writes (`｀''‐-､_`), although every two neighbours in it are known.
flat.json holds what 347 finished works have: every four marks in a row (`windows`) and the groups that come back (`groups`: text, works of the diary, works of the master).
"""
import json
import re
from functools import lru_cache

import numpy as np

import engine as E

MARKS = "_＿,.､、｡'\"`´｀￣-‐ー─―=ﾆ~～⌒^丶ヽ″〝〟¨"
ALIKE = str.maketrans({"、": "､", "＿": "_", "─": "-", "―": "-", "ー": "-", "‐": "-", "～": "~", '"': "″", "〝": "″", "〟": "″", "｡": "."})
RUN = re.compile(f"[{re.escape(MARKS)}]+(?: [{re.escape(MARKS)}]+)*")
# not written at all: 0 or 1 of 347 works has them, our drawings had them everywhere
NEVER = re.compile(r"[｀~～^`]''[‐\-]+[､,_.]*|''[‐\-]+(?:[､,_.]+|'')|(?<!ー)[-‐]‐(?:''|\")")
CHAIN = re.compile(r"([^\s￣＿―─ー])\1{4,}")
SPAN = 9
LEAP = re.compile("[‐ー―─━][⌒￣]")  # a bump in the middle of a level line: `‐⌒` in none of 400 works, `‐￣` in 4; `-⌒` in 11, `-￣` in 190, and `ALIKE` makes one of the two
STRANGE = 1.5  # what each four marks that stand in no finished work cost a piece the engine puts together

# the groups of a long shallow edge that is blown sideways (train, cape, hair), end to end, in a finished work that the artist named as the model for it: the height only climbs or only falls. `sweep.py` lays them
RISE = ("_､‐''~", "_､‐''^~", "_､‐''^~￣", "_､‐''^~⌒", "-=ﾆ⌒", "-=ﾆ￣", "-=ﾆ⌒￣", "-ﾆ⌒", "-ﾆ", "_,,..", "-‐", "''”⌒", "''^｀", "''^~⌒", "''^~￣", "''^ﾟ~￣", "__,,.､vヽ`", "＿,,.､vヽ`", "_､丶`", "_､", "＿_､")
FALL = ("⌒ﾆ=-", "⌒ﾆ-", "￣⌒ﾆ=-", "´''～､", ",,_", "⌒\"''～", ".,,_", "￣~ﾟ^''", "￣~^''", "~ﾟ^''", "‐-", "⌒)iｯ｡,", "｀`～､､", "⌒_", "､_")
WAYS = [re.compile("(?:" + "|".join(map(re.escape, sorted(q, key=len, reverse=True))) + "|[￣＿―_⌒-])+") for q in (RISE, FALL)]


def whole(t):
    """is this run put together out of the groups of a long shallow edge, all of them going one way?"""
    return len(set(t)) > 2 and any(q.fullmatch(t.replace(" ", "")) for q in WAYS)

@lru_cache(maxsize=None)
def known():
    q = json.loads((E.RES / "flat.json").read_text(encoding="utf-8"))
    return set(q["windows"].split("\n")), [tuple(g) for g in q["groups"]]


def runs(rows, least=4, one=None):
    """[(row, x, text)] of the flat groups of a text, tones left out. one(row, x, x) says of two places whether they are one thing of the plan (None = nobody knows)"""
    for r, s in enumerate(rows):
        for m in RUN.finditer(s):
            for i, t in apart(m.group(), one and (lambda i, j: one(r, E.width(s[:m.start() + i]), E.width(s[:m.start() + j])))):
                if len(t) >= least and len(set(t.translate(ALIKE)) - {" "}) > 1 and not re.fullmatch("[ﾆ= -]+", t.translate(ALIKE)):
                    yield r, E.width(s[:m.start() + i]), t


def apart(t, one=None):
    """[(place, text)]: a group ends where the plan has the next mark under another name. A halfwidth blank holds one together only where finished works write across it (`_ -=ﾆ￣`) or both sides have one name; else two things stand five dots apart"""
    q, out, a = t.translate(ALIKE), [], 0
    for i in range(1, len(q)):
        gap = q[i] == " "
        said = one(i - 1, i + gap) if one and q[i - 1] != " " else None
        if said is False or gap and said is None and any(q[k:k + 4] not in known()[0] for k in range(max(0, i - 3), min(i, len(q) - 4) + 1)):
            out.append((a, t[a:i]))
            a = i + gap
    return [*out, (a, t[a:])]


def windows(t):
    t = t.translate(ALIKE)
    return [t[i:i + 4] for i in range(len(t) - 3)]


@lru_cache(maxsize=None)
def strange(t):
    """how many four marks in a row of a piece stand in no finished work; a long level dash that leaps to the top of the row counts as three"""
    return 3 * len(LEAP.findall(t)) + sum(w not in known()[0] for m in RUN.finditer(t) if not set(m.group().translate(ALIKE)) <= set("ﾆ=- ") for w in windows(m.group()))


def stands(t):
    """does this very group stand in finished works?"""
    q = t.translate(ALIKE)
    if own := [g for g in known()[1] if g[0].translate(ALIKE) == q]:
        return f"stands in finished works: {sum(g[1] for g in own)} of the diary, {sum(g[2] for g in own)} of the master" + counted(t)
    if len(windows(t)) and (odd := [w for w in windows(t) if w not in known()[0]]):
        return "stands in no finished work: none has " + ", ".join(f"`{w}`" for w in dict.fromkeys(odd))
    return "is none of the groups that come back in finished works" + (", though each four marks of it stand in one" if len(t) > 4 else "") + counted(t)


def counted(t):
    """long rows of one mark in figures: nobody counts six `､` by eye"""
    q = [f"`{m[1]}` {len(m[0])} times" for m in CHAIN.finditer(t)]
    return f" ({', '.join(q)})" if q else ""


@lru_cache(maxsize=None)
def shape(t):
    """(heights of the ink at nine places from left to right, first dot, last dot): 0 = top of the row"""
    ink = np.array(E.draw([t], 1, E.width(t) + 2).convert("L"))[:E.ROW] < 128
    at = [(x, np.flatnonzero(ink[:, x]).mean()) for x in range(ink.shape[1]) if ink[:, x].any()]
    return smooth(at), at[0][0], at[-1][0]


def smooth(at):
    x, y = (np.array(v, float) for v in zip(*at))
    k = max(3, (x[-1] - x[0]) / 8)
    return np.array([np.average(y, weights=np.exp(-((x - u) / k) ** 2)) for u in np.linspace(x[0], x[-1], SPAN)])


def fitting(heights, wide, keep=4, far=3.2):
    """groups of finished works that lie on this stretch: [(cost, text, first dot of the ink, works of the diary, works of the master)]"""
    out = []
    for t, diary, master in known()[1]:
        h, a, b = shape(t)
        w = b - a + 1
        if abs(w - wide) > max(6, .3 * wide) or (d := np.abs(h - heights).mean()) > far:
            continue
        turn = abs((h[-1] - h[0]) - (heights[-1] - heights[0]))  # what falls is not answered with what rises
        if turn > 7:
            continue
        out.append((d + .25 * turn + .06 * abs(w - wide) - .5 * np.log10(diary + master), t, a, diary, master))
    return sorted(out)[:keep]


# a stretch of 60 dots and more that lies in one row: one mark over and over between two ends; (first end, mark, last end, works with 60-89 dots of it, works with 90 and more), each (of the diary, of the master), counted in 400 works, free at both sides
LONG = (("", "￣", "", (87, 1), (17, 1)), ("", "―", "", (24, 0), (13, 0)), ("ー", "―", "", (22, 0), (7, 0)), ("", "＿", "", (47, 0), (10, 1)),
        ("''\"ﾟ~", "￣", "~ﾟ\"''", (142, 6), (18, 0)), ("_,,..", "､", "..,,_", (21, 0), (1, 0)), ("_ -=ﾆ", "￣", "", (22, 0), (13, 0)), ("＿_ -=ﾆ", "￣", "", (22, 0), (13, 0)),
        ("＿＿_ -=ﾆ", "￣", "", (22, 0), (13, 0)), ("", "￣", "ﾆ=- _", (12, 0), (1, 0)), ("", "￣", "ﾆ=- _＿", (12, 0), (1, 0)), ("_ -=ﾆ", "￣", "ﾆ=- _", (3, 0), (3, 0)))


def long_ones(heights, wide, high=4, bend=2.0):
    """the same as `fitting` for stretches too long for a group of a fixed width: as a whole up to `high` dots off its height, in its form `bend` (a band between two level ends takes half as much again: it climbs faster than the line)"""
    out = []
    for a, mark, b, short, long in LONG if wide >= 60 else ():
        n = max(2, round((wide - E.width(a + b)) / E.width(mark)))
        for t in (a + mark * k + b for k in (n - 1, n, n + 1) if k > 1):
            h, first, last = shape(t)
            up = (h - heights).mean()
            if abs(last - first + 1 - wide) <= 9 and abs(up) <= high and np.abs(h - heights - up).mean() <= bend * (1.5 if "ﾆ" in t else 1):
                works = short if wide < 90 else long
                if sum(works) > 2:
                    out.append((np.abs(h - heights).mean() + .06 * abs(last - first + 1 - wide) - .5 * np.log10(sum(works)), t, first, *works))
    return sorted(out)[:3]


def two(points):
    """where a stretch without a group of its own is cut: ((first group, its first dot), (second, its first dot)); None when no cut helps"""
    x, y = np.array(points, float).T
    best = None
    for c in np.arange(x[0] + 24, x[-1] - 24, 4) if x[-1] - x[0] > 50 else ():
        halves = []
        for on in (x <= c, x >= c):
            h, w = (smooth(list(zip(x[on], y[on]))), np.ptp(x[on]) + 1) if on.sum() > 3 else (None, 0)
            q = sorted(long_ones(h, w) + fitting(h, w, 1, 2.4)) if w else []
            halves += [(*q[0], (x[on][0] + x[on][-1] - q[0][2] - shape(q[0][1])[2]) / 2)] if q else []
        if len(halves) == 2 and (best is None or halves[0][0] + halves[1][0] < best[0]):
            best = (halves[0][0] + halves[1][0], *((h[1], max(0, round(h[-1]))) for h in halves))
    return best and best[1:]


def instead(t):
    """what finished works write where this group lies"""
    h, a, b = shape(t)
    return [q for q in fitting(h, b - a + 1, keep=4) if q[1] != t]


def said(found):
    return ", ".join(f"`{t}` ({E.width(t)} dots, {d + m} works)" for _, t, _, d, m in found)


def refused(puts):
    """pieces of a plan that hold a group nobody writes: (number of the piece, one line with what lies there in finished works)"""
    out = []
    for n, p in enumerate(puts):
        for k, t in enumerate([p["text"], *(t for _, t in p["more"])]):
            for m in NEVER.finditer(t):
                whole = next((q.group() for q in RUN.finditer(t) if q.start() <= m.start() < q.end()), m.group())
                out.append((n, f"{p['name']} R{p['row'] + k:02d} `{whole}`: " + (f"finished works have {s}" if (s := said(instead(whole))) else "read the line again, two groups or one `line` lie there")))
    return out


def notes(rows, one=None):
    """[MADE UP]: groups nobody writes. [RARE]: those of which finished works have no four marks in a row (one group in twenty is such a one in them too)"""
    never, odd = [], []
    for r, x, t in runs(rows, 3, one):
        if NEVER.search(t):
            never.append((r, x, t))
        elif strange(t) >= 2 and not whole(t):
            odd.append((r, x, t))
    tell = lambda q: f"R{q[0]:02d} x {q[1]} `{q[2]}`" + (f" → {s}" if (s := said(instead(q[2])[:2])) else "")
    out = []
    if never:
        out.append(f"[MADE UP] {'; '.join(map(tell, never[:12]))}{f'; and {len(never) - 12} more' if len(never) > 12 else ''}: finished works do not write a flat line so (0 to 2 of 347); it was spelled mark by mark. It goes out, and `T flat` shows what lies on the line of the source there")
    if len(odd) > 2 and len(odd) >= .12 * len(list(runs(rows, one=one))):  # each finished work held against all others: 6 of 400 have so many
        out.append(f"[RARE] {'; '.join(map(tell, odd[:8]))}{f'; and {len(odd) - 8} more' if len(odd) > 8 else ''}: four marks in a row that stand in no finished work. One such group in twenty is usual, more is a habit: look at the line there (`T flat`)")
    return out
