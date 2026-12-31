"""Where lines meet, turn or end, one group of characters does the work of several strokes. This looks through all groups the master has written
and through the small groups that come back in the diary (small.json, three works and more), and finds those whose ink lies on the strokes that meet in a place."""
import re
from functools import lru_cache

import numpy as np

import engine as E
import manner as M
import small as N

SKIP = re.compile(r"[ぁ-ゖ一-龯匚-龠]")  # kanji and kana carry too much ink of their own, except the ones that are shapes
SHAPES = set("人八乂く厂辷介个丁寸ノハトアイミメソリレヽヾ々")


@lru_cache(maxsize=1)
def groups():
    """[(text, number of works, number of times, ink rows, ink columns)]: what stands between two gaps in finished works, up to 90 dots wide"""
    seen = {}
    for f in sorted((E.RES / "works").glob("*.txt")):
        for row in f.read_text(encoding="utf-8").split("\n"):
            q = M.pieces(row)
            for _, t, gap in q:
                if gap or not 3 <= E.width(t) <= 90 or any(SKIP.match(c) and c not in SHAPES for c in t):
                    continue
                n = seen.setdefault(t, [set(), 0])
                n[0].add(f.stem)
                n[1] += 1
    for t, diary, master in N.known()[2]:
        if diary and 3 <= E.width(t) <= 90 and not any(SKIP.match(c) and c not in SHAPES for c in t):
            q = seen.setdefault(t, [set(), 0])
            q[0] |= {f"diary {k}" for k in range(diary)}
            q[1] += diary
    out = []
    for t, (w, n) in seen.items():
        a = np.array(E.draw([t], 1).convert("L"))[:E.ROW, :E.width(t)] < 128
        y, x = np.nonzero(a)
        if len(y):
            out.append((t, len(w), n, y, x))
    return out


def far(shape, y, x, top=9.0):
    """distance of every dot of a field to the nearest of the dots (y, x), at most `top`"""
    gy, gx = np.mgrid[:shape[0], :shape[1]]
    d = np.full(shape, top * top)
    for k in range(0, len(y), 64):
        d = np.minimum(d, ((gy[..., None] - y[k:k + 64]) ** 2 + (gx[..., None] - x[k:k + 64]) ** 2).min(-1))
    return np.sqrt(d)


def fit(strokes, row, slide=5, keep=10, worst=4.2):
    """strokes = paths in dots. -> [(cost, text, x, works, times)] for this row: how far the master's ink lies from the strokes, and the strokes from the master's ink"""
    pts = np.concatenate([E.fine(s) for s in strokes])
    pts = pts[(pts[:, 1] >= row * E.ROW) & (pts[:, 1] < (row + 1) * E.ROW)]
    if len(pts) < 5:
        return []
    x0 = int(pts[:, 0].min()) - 40
    ty, tx = (pts[:, 1] - row * E.ROW).round().astype(int).clip(0, E.ROW - 1), (pts[:, 0] - x0).round().astype(int)
    span = tx.max() - tx.min()
    field = far((E.ROW, tx.max() + 90), ty, tx)
    first = []
    for t, works, times, y, x in groups():
        if x.max() - x.min() < .55 * span - 6 or x.max() - x.min() > span + 14:
            continue
        mid = round((tx.min() + tx.max()) / 2 - (x.min() + x.max()) / 2)
        at = np.arange(max(0, mid - slide - 3), mid + slide + 4)
        at = at[at + x.max() < field.shape[1]]
        if not len(at):
            continue
        c = field[y[None, :], x[None, :] + at[:, None]].mean(1)
        k = int(c.argmin())
        first.append((float(c[k]), t, int(at[k]), works, times, y, x))
    first.sort(key=lambda q: q[0])
    out = []
    for c, t, at, works, times, y, x in first[:260]:
        d = np.sqrt(((ty[:, None] - y[None, :]) ** 2 + (tx[:, None] - x[None, :] - at) ** 2).min(1))
        out.append((c + 1.3 * float(np.minimum(d, 12).mean()) - .6 * np.log(1 + works) + .5, t, at + x0, works, times))
    out.sort(key=lambda q: q[0])
    return [q for q in out if q[0] <= worst][:keep]


def places(ready, taken, rows, reach=12, bend=50, wide=22):
    """Where one group could do the work of several strokes: ends that meet something, forks, sharp turns inside one row.
    ready = [(name, path)], taken = [(row, x0, x1)] of finished pieces. -> [(row, x0, x1, names, [strokes cut to the row])]"""
    spots = []
    for k, (name, p) in enumerate(ready):
        for end in (p[0], p[-1]):
            near = [n for j, (n, q) in enumerate(ready) if j != k and np.hypot(q[:, 0] - end[0], q[:, 1] - end[1]).min() <= reach]
            if near:
                spots.append((int(end[1] // E.ROW), float(end[0]), {name, *near}))
        for r in range(int(p[:, 1].min() // E.ROW), int(p[:, 1].max() // E.ROW) + 1):
            i = np.nonzero((p[:, 1] >= r * E.ROW) & (p[:, 1] < (r + 1) * E.ROW))[0]
            if len(i) < 14:
                continue
            a, b = p[i[6]] - p[i[0]], p[i[-1]] - p[i[-7]]
            turn = abs((np.degrees(np.arctan2(a[1], a[0]) - np.arctan2(b[1], b[0])) + 180) % 360 - 180)
            if turn >= bend:
                step = np.diff(p[i], axis=0)
                way = np.unwrap(np.arctan2(step[:, 1], step[:, 0]))
                spots.append((r, float(p[i[int(np.abs(way - (way[0] + way[-1]) / 2).argmin())], 0]), {name}))
    spots.sort(key=lambda s: (s[0], s[1]))
    out = []
    for r, x, names in spots:
        if out and out[-1][0] == r and x - out[-1][2] <= wide:
            out[-1][2] = x
            out[-1][3] |= names
        else:
            out.append([r, x, x, set(names)])
    done = []
    for r, a, b, names in out:
        if not 0 <= r < rows or any(q == r and u < b and v > a for q, u, v in taken):
            continue
        cut = []
        for name, p in ready:
            ok = (p[:, 1] >= r * E.ROW) & (p[:, 1] < (r + 1) * E.ROW) & (p[:, 0] >= a - wide) & (p[:, 0] <= b + wide)
            i = np.nonzero(ok)[0]
            for run in np.split(i, np.nonzero(np.diff(i) > 1)[0] + 1) if len(i) else []:
                if len(run) >= 4:
                    cut.append([tuple(map(float, q)) for q in p[run]])
                    names.add(name)
        if cut:
            done.append((r, a, b, sorted(names), cut))
    return done
