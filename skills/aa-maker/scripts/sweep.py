"""A long shallow line (train, cape, hair or water that is blown sideways) laid as finished works lay it: whole small groups end to end, chosen by their slope, whose height only climbs or only falls.
`＼` then `_` then `''＼` lies on the source too, but it goes 45 degrees, level, 45 degrees, and `''` stands lower than the head of the `＼` beside it: that is what looks crumpled. Here a height that turns back costs, and so does a level bar on a slope.
"""
import re
from functools import lru_cache

import numpy as np

import engine as E
import flat as L
from flat import FALL, RISE

BARS = "￣＿―"
ONES = (*BARS, "_", "-", "＼", "／", "⌒")
TAKEN = {"‐-": .3, "-‐": .3, ",,_": .1, ".,,_": 0, "-ﾆ": 0, "⌒ﾆ-": 0, "_､": 0, "＿_､": -.3, "､_": 0, "⌒)iｯ｡,": 1.2, "｀`～､､": .8, "⌒_": .4, "-": .1, "⌒": -.3, "＼": .2, "／": .2, "_": .05, **dict.fromkeys(BARS, -.4)}  # what each costs by itself; a whole group is wanted: -1.1
HEIGHT = {"=": 8, "ﾆ": 5, "､": 13, ")": 5, "i": 8, "ｯ": 11, "｡": 14}  # where the line runs through a mark whose ink says little about it
STEEP = 1.3
AWAY = 7  # a mark further off the line on the whole is not taken


@lru_cache(None)
def ink(t):
    """(width, columns that hold ink, height of the line in each)"""
    X, Y, x = [], [], 0
    for c in t:
        w = E.char_width(c)
        a = np.array(E.draw([c], 1, w + 2).convert("L"))[:E.ROW] < 128
        on = np.flatnonzero(a.any(0))
        X.append(on + x)
        Y.append(np.full(len(on), float(HEIGHT[c])) if c in HEIGHT else np.array([np.flatnonzero(a[:, k]).mean() for k in on]))
        x += w
    return x, np.concatenate(X), np.concatenate(Y)


@lru_cache(None)
def ends(t):
    _, _, y = ink(t)
    if len(t) == 1 and t not in "＼／":
        return y.mean(), y.mean()
    k = 3 if len(t) > 1 else 2
    return y[:k].mean(), y[-k:].mean()


def parts(path):
    """a path in dots -> [(shallow?, points from left to right)]: cut where it grows steeper than a slash or turns back in x"""
    q = np.array(path, float)
    q = q[np.concatenate(([True], np.hypot(*np.diff(q, axis=0).T) > 1e-6))]
    far = np.concatenate(([0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))))
    at = np.linspace(0, far[-1], max(3, int(far[-1] / 2) + 1))
    q = np.stack([np.interp(at, far, q[:, k]) for k in (0, 1)], 1)
    d, n = np.diff(q, axis=0), len(at) - 1
    way = []
    for i in range(n):
        v = d[max(0, i - 4):i + 5].sum(0)
        way.append(0 if abs(v[1]) > STEEP * abs(v[0]) else int(np.sign(v[0])))
    out, i = [], 0
    while i < n:
        j = i
        while j < n and way[j] == way[i]:
            j += 1
        s = q[i:j + 1]
        out.append((way[i] != 0 and abs(s[-1, 0] - s[0, 0]) >= 9, s if way[i] >= 0 else s[::-1]))
        i = j
    return out


def lay(line, taken=None, rows=10 ** 6, thin=False, beam=12):
    """[(row, x, text)] along one shallow line, points from left to right; taken = {row: [(from, to)]} that others hold; thin = the text may hold thin Unicode blanks (a scene), else the gaps inside a row are 5 or 11 dots. None when nothing lies there"""
    C, taken = np.array(line, float), taken or {}
    first, last = int(C[0, 0]), int(C[-1, 0])
    o = first - 60
    X = np.arange(o, last + 150)
    Y = np.interp(X, C[:, 0], C[:, 1])
    lean = np.gradient(np.convolve(np.pad(Y, 6, mode="edge"), np.ones(13) / 13, "valid"))
    flat, N = 1 / np.sqrt(1 + lean ** 2), len(X)
    up, off = np.concatenate(([0], np.cumsum(lean))), np.concatenate(([0], np.cumsum(abs(lean))))
    every = ONES + RISE + FALL

    @lru_cache(None)
    def price(t, r):
        w, xs, ys = ink(t)
        n = N - w - 2
        k = np.arange(n)[:, None] + xs[None]
        far, x = abs((r * E.ROW + ys[None] - Y[k]) * flat[k]), k + o
        v = np.minimum(np.maximum(far - 1.7, 0) ** 2, 90).sum(1) / 9 + .3 * (w - len(xs)) + .8 * ((x > last + 3).sum(1) + (x < first - 3).sum(1)) + TAKEN.get(t, -1.1)
        a, b, q = xs[0], xs[-1] + 1, np.arange(n)
        slope = (off[q + b] - off[q + a]) / (b - a)
        if t in RISE or t in FALL:  # a climbing group on a line that falls
            way = (up[q + b] - up[q + a]) / (b - a)
            v = v + 1.5 * (way > .1 if t in RISE else way < -.1)
        if t in BARS or t == "-":
            v = v + (9 if t == "-" else 16) * np.maximum(slope - .12, 0)
        if t in "＼／":
            m = (up[q + b] - up[q + a]) / (b - a) * (1 if t == "＼" else -1)
            v = np.where(m < .5, 99, v + 13 * np.maximum(.78 - m, 0))
        else:
            v = np.where(slope > .62, 99, v)
        return np.where(far.mean(1) > AWAY, 99, v)

    def cost(t, r, x):
        v = price(t, r)
        return v[x - o] if 0 <= x - o < len(v) and v[x - o] < 99 else None

    def free(r, a, b):
        return 0 <= r < rows and a >= 0 and not any(p < b + 1 and a - 1 < q for p, q in taken.get(r, ()))

    @lru_cache(None)
    def best(r, x):
        q = [((v + .6) / ink(t)[0], t, v) for t in every if (v := cost(t, r, x)) is not None and free(r, x, x + ink(t)[0])]
        return [(t, v) for _, t, v in sorted(q)[:8]]

    def back(high, t, r, x):
        """what it costs when the height turns back between two marks"""
        d, s = ends(t)[0] + r * E.ROW - high, lean[min(max(x - o, 0), N - 1)]
        c = 1.2 + .8 * abs(d) if s < -.04 and d > .6 or s > .04 and d < -.6 else .35 * (abs(d) - 3) if abs(s) <= .04 and abs(d) > 3 else 0
        return min(c, 7)

    near = lambda x: {int((Y[min(max(x - o, 0), N - 1)] + k) // E.ROW) for k in (-9, -5, 0, 5, 9)}
    inside = (0, 2, 4, 5, 7) if thin else (0, 5, 11)
    at, reach = {}, int(min(90, .45 * (last - first)))  # both ends may be moved inwards when another thing stands there

    def come(x, state):
        q = at.setdefault(x, {})
        key = (state[1], state[3][-2:])
        if key not in q or q[key][0] > state[0]:
            q[key] = state

    for x in range(first - 4, first + reach, 1 if reach < 12 else 2):
        come(x, ((.3 if x < first + 9 else .55) * abs(x - first), None, 0, "", None))
    goal, x = None, first - 4
    while at:
        x = min(at)
        for c, r, high, t0, path in sorted(at.pop(x).values(), key=lambda s: s[0])[:beam]:
            if r is not None and x >= last - reach:
                g = c + (.3 if x >= last - 7 else .55) * abs(last - x)
                goal = (g, path) if goal is None or g < goal[0] else goal
            if x > last + 5:
                continue
            go = []
            if t0 and t0[-1] in BARS and (v := cost(t0[-1], r, x)) is not None and free(r, x, x + ink(t0[-1])[0]):
                go.append((t0[-1], r, x, v))
            for q in near(x) if r is None else (r - 1, r, r + 1):
                for g in (0,) if r is None else inside if q == r else range(-6, 9):
                    go += [(t, q, x + g, v + (.5 if t in "-_⌒" else 0) + (0 if r is None else .35 + (.12 if q == r else .1) * abs(g))) for t, v in best(q, x + g)]
            if r is not None:  # over a place that another thing holds
                go += [(t, q, x + g, v + 1 + .5 * g) for g in range(12, 120, 9) for q in near(x + g) for t, v in best(q, x + g)[:4]]
            for t, q, y, v in go:
                w, run = ink(t)[0], (t0 if q == r and y == x else "") + t
                if y + w > x and y + w <= last + 22 and not L.NEVER.search(run):
                    come(y + w, (c + v + (0 if r is None else back(high, t, q, y)), q, ends(t)[1] + q * E.ROW, run[-6:], (path, (q, y, t))))
    if goal is None:
        return None
    seq, path, out = [], goal[1], []
    while path:
        seq.append(path[1])
        path = path[0]
    for r, y, t in seq[::-1]:
        if out and out[-1][0] == r and out[-1][1] + E.width(out[-1][2]) == y:
            out[-1][2] += t
        else:
            out.append([r, y, t])
    return [tuple(p) for p in out]


CREASE = re.compile(r"(?:['\"”″]{2}|[\"”″])[‐-]?＼|／[‐-]?(?:['\"”″]{2}|[\"”″])")
MOST = 3  # 400 finished works: 3 in one of them, 1 or 2 in seventy; a train of cloth that was sent back as crumpled: 27


def creased(rows):
    """[(row, x, text)] of places where a shallow line dips back: a slash right beside marks that hang lower than its head"""
    return [(r, E.width(s[:m.start()]), m.group()) for r, s in enumerate(rows) for m in CREASE.finditer(s)]
