"""Dark planes of kanji with smooth edges (references/dark.md): night, silhouettes, black against white.

    from scene import *; from dark import *
    S = Scene(704, 42)
    moon = ring(704, 42, 352, 16, 226)                                       # middle at dot 352, row 16; radius in dots
    tail = plane(704, 42, (352, 18, 1), (300, 15), (128, 13), (92, 10.5, 1), ...)   # a closed round line through (dot, row); a third 1 = a sharp corner
    dark(S, {"tail": (tail, "鑾"), "night": (~moon & ~grow(tail, 14), None)})     # all planes in ONE call; None = the mixed tone, else one sign repeated
    S.save("whale_1")

A mask here is as fine as the dots: R * 18 lines of W. Whatever stands in the scene before is left alone.
"""
import json
import math
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np

import engine as E
import scene as C

ROW, FAR = E.ROW, 9
RIM = json.loads((E.RES / "rim.json").read_text(encoding="utf-8"))
SIGNS = [" ", "田", *RIM["signs"]]  # paper, any sign of the tone, the signs of the rim
THIN = [SIGNS.index(c) for c in "i}{l"]
BIG = 1e9


# --- shapes ------------------------------------------------------------------------------------------------------------

def round_line(points, shut=True, n=24):
    """a round line through (dot, row) points, in dots; a third 1 = a sharp corner"""
    P, m = [(p[0], p[1] * ROW, len(p) > 2 and p[2]) for p in points], len(points)

    def lean(i):
        if P[i][2] or not shut and i in (0, m - 1):
            return None
        a, b = P[(i - 1) % m], P[(i + 1) % m]
        return np.array([b[0] - a[0], b[1] - a[1]]) / 2

    out = []
    for i in range(m if shut else m - 1):
        p, q = np.array(P[i][:2], float), np.array(P[(i + 1) % m][:2], float)
        d, a, b = q - p, lean(i), lean((i + 1) % m)
        most = 1.1 * (np.hypot(*d) or 1)
        a, b = (v if v is None or np.hypot(*v) <= most else v * most / np.hypot(*v) for v in (a, b))
        a = (1.5 * d - .5 * b if b is not None else d) if a is None else a
        b = 1.5 * d - .5 * a if b is None else b
        for t in np.arange(n) / n:
            out.append(tuple((2 * t ** 3 - 3 * t * t + 1) * p + (t ** 3 - 2 * t * t + t) * a + (3 * t * t - 2 * t ** 3) * q + (t ** 3 - t * t) * b))
    return out if shut else [*out, P[-1][:2]]


def _fill(W, R, line):
    im = C.Image.new("L", (W * 2, R * ROW * 2), 0)
    C.ImageDraw.Draw(im).polygon([(x * 2, y * 2) for x, y in line], fill=255)
    return np.array(im.resize((W, R * ROW), C.Image.BOX)) > 127


def plane(W, R, *points):
    """the area inside a closed round line through (dot, row) points; a third 1 = a sharp corner"""
    return _fill(W, R, round_line(points))


def ring(W, R, cx, cy, radius):
    """a round area: middle at dot cx, row cy; radius in dots"""
    y, x = np.mgrid[0:R * ROW, 0:W]
    return (x - cx) ** 2 + (y - cy * ROW) ** 2 < radius ** 2


def stroke(W, R, wide, *points):
    """a line that swells to `wide` dots and ends sharp at both sides: a fold, a wave, a cut. Cut it out of a dark plane (`night & ~stroke(..)`) or lay it dark on white"""
    q = round_line(points, shut=False)
    n, a, b = len(q), [], []
    for i, (x, y) in enumerate(q):
        (u, v), (s, t) = q[max(0, i - 1)], q[min(n - 1, i + 1)]
        length, h = math.hypot(s - u, t - v) or 1, wide / 2 * math.sin(math.pi * i / (n - 1)) ** .6
        a.append((x - (t - v) / length * h, y + (s - u) / length * h))
        b.append((x + (t - v) / length * h, y - (s - u) / length * h))
    return _fill(W, R, a + b[::-1])


def grow(mask, dots):
    """the mask and everything within so many dots of it"""
    H, W = mask.shape
    out, p = mask.copy(), np.pad(mask, dots)
    for dy in range(-dots, dots + 1):
        w = int((dots * dots - dy * dy) ** .5)
        c = np.cumsum(np.pad(p[dots + dy:dots + dy + H], ((0, 0), (1, 0))).astype(int), 1)
        out |= c[:, dots + w + 1:dots + w + 1 + W] - c[:, dots - w:dots - w + W] > 0
    return out


def coarse(mask):
    """the other way: a mask as fine as the dots made to one of rows, for `S.tone`, `S.own`"""
    return mask.reshape(-1, ROW, mask.shape[1]).mean(1) > .5


def fine(mask):
    """a mask of rows (`disc`, `poly`, `S.taken`) as fine as the dots, its edges slanting from row to row instead of standing in steps"""
    R, W = mask.shape
    runs = []
    for r in range(R):
        k = np.flatnonzero(np.diff(np.concatenate(([0], mask[r].astype("int8"), [0]))))
        runs.append(list(zip(k[::2].tolist(), k[1::2].tolist())))
    out = np.zeros((R * ROW, W), bool)
    for r in range(R):
        for a, b in runs[r]:
            line = []
            for q in (r - 1, r + 1):
                near = [(c, d) for c, d in (runs[q] if 0 <= q < R else []) if c < b and d > a]
                side = lambda v, end: next(iter(sorted((e[end] for e in near if abs(e[end] - v) <= 60), key=lambda e: abs(e - v))), v)
                line.append(((a + side(a, 0)) / 2, (b + side(b, 1)) / 2))
            for y in range(ROW):
                t = (y + .5) / ROW * 2
                f, g = (line[0], t) if t < 1 else (line[1], 2 - t)
                out[r * ROW + y, max(0, round(f[0] + (a - f[0]) * g)):max(0, round(f[1] + (b - f[1]) * g))] = True
    return out


# --- signs -------------------------------------------------------------------------------------------------------------

@lru_cache(None)
def sheet():
    """the mixed tone: the kanji of JIS level 1 in their own order, without the very pale and the very black ones; 2457 signs, so none comes twice in a picture and no pattern shows"""
    out = []
    for r in range(16, 48):
        for c in range(1, 95 if r < 47 else 52):
            k = bytes([0xA0 + r, 0xA0 + c]).decode("euc_jp")
            if E.char_width(k) == 16 and .24 <= dots(k)[1:17].mean() <= .42:
                out.append(k)
    return out


@lru_cache(None)
def dots(c):
    w = max(1, E.char_width(c))
    im = C.Image.new("L", (w + 4, ROW), 0)
    C.ImageDraw.Draw(im).text((0, 1), c, font=E.FONT, fill=255)
    return np.array(im)[:, :w] > 127


@lru_cache(None)
def tables():
    """widths, ink of every sign, ink with what the eye fills in, cost of two signs side by side"""
    ink, near = [], []
    for i, c in enumerate(SIGNS):
        if i == 1:
            g = np.zeros((ROW, 16), bool)
            g[1:16, :15] = True
            ink.append(g)
            near.append(np.ones((ROW, 16), bool))
            continue
        g = dots(c) if i else np.zeros((ROW, 1), bool)
        p = np.pad(g, 4)
        ink.append(g)
        near.append(np.logical_or.reduce([p[4 + y:4 + y + ROW, 4 + x:4 + x + g.shape[1]] for y in range(-2, 3) for x in range(-2, 3)]) if i else g)
    n = len(SIGNS)
    at, cost = {c: i for i, c in enumerate(SIGNS)}, np.full((n, n), 48.)
    for kind, price in (("once", 13), ("some", 5), ("often", 0)):
        for a, s in RIM[kind].items():
            cost[at[a], [at[b] for b in s]] = price
    cost[0, 0] = cost[1, 1] = 0
    for a in THIN:
        cost[1, a] = cost[a, 1] = 0
        cost[a, 0] += 5
        cost[0, a] += 5
        cost[a, THIN] = 9  # one alone between two kanji, no bundle
    for i, c in enumerate(SIGNS):
        if i > 1 and not "一" <= c <= "鿿":
            cost[i, i] += 5 * (i not in THIN)  # a nearly level edge climbs from sign to sign, it does not repeat one
        if c in ".,;:`'´･\"":
            cost[0, i] += 5
            cost[i, 0] += 5
        if c in "j)($":
            cost[i, 1] += 30
    cost[1, at["f"]] += 8  # as a filler it makes stripes
    return np.array([g.shape[1] for g in ink]), ink, near, cost


@lru_cache(None)
def white(first):
    """widths below 46 dots that full- and halfwidth blanks can make, and what each costs: a `.` in the white is worth a little"""
    out = {}
    for w in range(3, 46):
        t = E.blanks(w, first=first)
        if E.width(t) == w:
            out[w] = 0 if not set(t) - set(" 　") else 2
    return out


# --- laying ------------------------------------------------------------------------------------------------------------

def _far(mask):
    """how far each dot lies outside the dark, up to FAR"""
    H, W = mask.shape
    d, p = np.full((H, W), float(FAR)), np.pad(mask, FAR)
    for dy in range(-FAR, FAR + 1):
        for dx in range(-FAR, FAR + 1):
            v = math.hypot(dx, dy)
            if v < FAR:
                d = np.where(p[FAR + dy:FAR + dy + H, FAR + dx:FAR + dx + W], np.minimum(d, v), d)
    return d + 2.5 * (d >= 3)


def lay(mask, wall=None):
    """the signs of a dark plane: rows of (dot, number in SIGNS), and what the whole costs (less = the rim lies better). wall = R x W, cells that belong to something else"""
    wide, ink, near, pair = tables()
    n, (H, W) = len(SIGNS), mask.shape
    pad, every, out, total, old = 20, np.arange(n), [], 0., []
    d, m = _far(mask), np.pad(mask, ((0, 0), (0, pad)), "edge").astype(float)
    d = np.pad(d, ((0, 0), (0, pad)), "edge")
    for r in range(H // ROW):
        M, D = m[r * ROW:(r + 1) * ROW], d[r * ROW:(r + 1) * ROW]
        if not M.any():
            out.append([])
            old = []
            continue
        w1 = W + pad
        fm, fd = (np.fft.rfft(a, w1 + 32, axis=1) for a in (M, D))
        price = np.empty((n, w1))
        for i in range(1, n):  # ink outside the shape, and shape without ink
            f = lambda full, g: np.fft.irfft((full * np.conj(np.fft.rfft(g.astype(float), w1 + 32, axis=1))).sum(0), w1 + 32)[:w1]
            price[i] = f(fd, ink[i]) + .42 * f(fm, ~near[i])
        paper = .42 * 1.4 * M.sum(0)
        for i in THIN:
            price[i] += 3
            price[i][0] += 6
            for x in old:  # not under the thin one of the row above: that would be a stripe
                price[i][max(0, x - 6):x + 7] += 1.5
        if wall is not None and wall[r].any():
            c = np.concatenate(([0], np.cumsum(np.pad(wall[r], (0, pad + 32)))))
            for i in range(1, n):
                price[i][c[wide[i]:wide[i] + w1] - c[:w1] > 0] = 1e6
                if SIGNS[i] in "()[]":  # right beside an upright of the thing in front it reads as a second one
                    price[i][:w1 - 6] += 8 * (c[wide[i] + 6:wide[i] + w1] - c[:w1 - 6] > 0)
                    price[i][6:] += 8 * (c[6:w1] - c[:w1 - 6] > 0)
        run = np.concatenate(([0], np.cumsum(paper), np.zeros(80)))
        best, back = np.full((w1 + 60, n), BIG), np.zeros((w1 + 60, n), int)
        long, since = np.full(w1 + 60, BIG), np.zeros(w1 + 60, int)
        best[0, 0] = 0
        for x in range(W):
            if long[x] < best[x, 0]:
                best[x, 0], back[x, 0] = long[x], since[x]
            b = best[x]
            if b.min() < BIG:
                t = b[:, None] + pair
                a = t.argmin(0)
                v = t[a, every] + price[:, x]
                q = x + wide
                better = v < best[q, every]
                better[0] = False
                best[q[better], every[better]] = v[better]
                back[q[better], every[better]] = a[better] * 100000 + x
                k = b.copy()
                k[0] = 0 if x == 0 else BIG
                j = int((k + pair[:, 0]).argmin())
                start = k[j] + pair[j, 0]
                if start < BIG:
                    for s, more in white(x == 0).items():
                        c = start + run[x + s] - run[x] + more
                        if x + s <= W and c < best[x + s, 0]:
                            best[x + s, 0], back[x + s, 0] = c, j * 100000 + x
                    c = start + run[min(x + 46, W)] - run[x]
                    if x + 46 <= W and c < long[x + 46]:
                        long[x + 46], since[x + 46] = c, j * 100000 + x
            c = long[x] + run[x + 1] - run[x]
            if c < long[x + 1]:
                long[x + 1], since[x + 1] = c, since[x]
        if long[W] < best[W, 0]:
            best[W, 0], back[W, 0] = long[W], since[W]
        if M[:, W - 1].mean() > .7:  # the edge of the picture is no rim
            best[W, [i for i in range(n) if i > 1 and i not in THIN and not "一" <= SIGNS[i] <= "鿿"]] += 60
        x, g, q = W, int(best[W].argmin()), []
        total += float(best[W].min())
        while x > 0:
            p, y = divmod(int(back[x, g]), 100000)
            if g:
                q.append((y, g))
            x, g = y, p
        out.append(q[::-1])
        old = [x for x, g in q if g in THIN]
    return out, total


def raise_by(*masks, reach=8, step=2):
    """how many dots down (+) or up (-) the whole shape should go so that its nearly level places fall well between the rows; for a picture that is all dark planes. Then move every mask by it: `down(mask, n)`. All heights are laid at the same time"""
    tries = range(-reach, reach + 1, step)
    with tempfile.TemporaryDirectory() as d:
        np.save(Path(d) / "m.npy", np.logical_or.reduce(masks))
        runs = [(n, subprocess.Popen([sys.executable, "-X", "utf8", __file__, str(Path(d) / "m.npy"), str(n)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")) for n in tries]
        said = {n: p.communicate()[0].strip() for n, p in runs}
    try:
        return min(tries, key=lambda n: (float(said[n]), abs(n)))
    except ValueError:
        raise SystemExit("raise_by: a height could not be laid: " + next(iter(said.values()))[-400:])


def down(mask, n):
    """the mask moved n dots down (up with -n); what comes in at the rim goes on as the rim was"""
    H = len(mask)
    return mask[np.clip(np.arange(H) - n, 0, H - 1)]


def dark(S, planes, start=0):
    """dark planes into a scene, all of one picture in one call: {name of the layer: (mask, sign)}; sign None = the mixed tone from its sign `start` on, else this one sign repeated. What stands already keeps its place and its white"""
    taken = fine(S.taken) if S.taken.any() else None
    wall = None
    if S.name:
        wall = np.zeros((S.R, S.W), bool)
        for r, x, c in S.name:
            wall[r, max(0, x - 1):x + C.adv(c) + 1] = True
    named = {k: (v if isinstance(v, tuple) else (v, None)) for k, v in planes.items()}
    for k, (m, c) in named.items():
        if c and (len(c) != 1 or C.adv(c) != 16):
            raise SystemExit(f"{k}: `{c}` is not one sign of 16 dots; a lighter tone goes in with `S.tone(name, coarse(mask), unit)`")
        if m.shape != (S.R * ROW, S.W):
            raise SystemExit(f"{k}: the mask is {m.shape[0]} x {m.shape[1]}, here a mask is as fine as the dots: {S.R * ROW} x {S.W}. `plane`, `ring`, `stroke` make one, `fine(..)` turns one of rows into it")
    whole = np.logical_or.reduce([m for m, _ in named.values()])
    if taken is not None:
        whole &= ~taken
    rows, cost = lay(whole, wall)
    tone, i, got = sheet(), start, {k: [] for k in named}
    for r, q in enumerate(rows):
        for x, g in q:
            w = 16 if g == 1 else C.adv(SIGNS[g])
            cell = np.s_[r * ROW:(r + 1) * ROW, x:x + w]
            k = max(named, key=lambda k: named[k][0][cell].sum())
            if not named[k][0][cell].any():  # a small sign of the rim just beside its plane
                k = max(named, key=lambda k: named[k][0][r * ROW:(r + 1) * ROW, max(0, x - 24):x + w + 24].sum())
            c = SIGNS[g]
            if g == 1:
                c = named[k][1]
                if not c:
                    c, i = tone[i % len(tone)], i + 1
            got[k].append((r, x, c))
    for k, gl in got.items():
        S.put(gl, k, 0, sure=True)
    S.taken |= coarse(whole)
    _say(whole, taken)
    return got


def soft(a, spread):
    """a map of greys blurred by so many dots: fur that grows darker towards a shade, a pale rim that runs out"""
    p, a = int(3 * spread + 4), np.asarray(a, float)
    a = np.pad(a, p, "edge")
    v, u = np.fft.fftfreq(a.shape[0])[:, None], np.fft.rfftfreq(a.shape[1])[None]
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (np.pi * spread) ** 2 * (u * u + v * v)), a.shape)[p:-p, p:-p]


@lru_cache(None)
def every():
    """all kanji 16 dots wide without the bare radicals: (signs, their ink in 4 x 4 fields, does each belong to the rarer half?)"""
    signs, fields = [], []
    for r in range(16, 85):
        for c in range(1, 95):
            try:
                k = bytes([0xA0 + r, 0xA0 + c]).decode("euc_jp")
            except UnicodeDecodeError:
                continue
            if E.char_width(k) == 16 and k not in "丶丿亅亠冖冫冂凵匚匸巛癶廴彑彳广廾辷仝〆":
                signs.append(k)
                fields.append(dots(k)[1:17].astype(float).reshape(4, 4, 4, 4).mean((1, 3)))
    return signs, np.array(fields), np.array([k.encode("euc_jp")[0] - 0xA0 >= 48 for k in signs])


def skin(S, name, mask, grey, wanted=""):
    """a whole figure as ONE surface of kanji: no white between its parts, light and dark come from the ink of the signs alone. grey = the share of ink at every dot (R * 18 x W), .05 to .44; wanted = signs that suit the picture, taken first in the darkest places. The rim is laid as in `dark`"""
    if grey.shape != mask.shape:
        raise SystemExit(f"{name}: the greys are {grey.shape[0]} x {grey.shape[1]}, the mask {mask.shape[0]} x {mask.shape[1]}")
    signs, fields, rare = every()
    ink, like, used, out = fields.mean((1, 2)), np.isin(signs, list(wanted)), [], []
    for r, x, c in sorted(dark(S, {name: (mask, "川")})[name]):
        g = grey[r * ROW + 1:r * ROW + 17, x:x + 16]
        if c == "川" and g.shape == (16, 16) and S.name.get((r, x, c)) == name:
            g = g.reshape(4, 4, 4, 4).mean((1, 3))
            t = g.mean()
            off = ((fields - g) ** 2).mean((1, 2)) + 5 * (ink - t) ** 2 + .0025 * rare * (t < .27) - .02 * like * (t > .36) * (g.std() < .05)
            late = set(used[-(150 if .12 <= t < .36 else 45 if t < .12 else 20):])  # there are few very pale and very dark signs
            q = [i for i in np.argsort(off)[:400] if i not in late][:10]
            q = [i for i in q if off[i] <= off[q[0]] + .0025]
            i = q[(7 * r + 3 * (x // 16)) % len(q)]
            used.append(i)
            del S.name[(r, x, c)]
            c = signs[i]
            S.name[(r, x, c)] = name
        out.append((r, x, c))
    return out


def _say(whole, held):
    """white between two dark planes that is too narrow to be seen"""
    white = np.pad(~whole, 12, "edge")
    lost = white & ~grow(~grow(~white, 5), 5)  # narrower than about 11 dots
    lost, spots = lost[12:-12, 12:-12], []
    if held is not None:  # beside a thing in front its own halo is the white
        lost &= ~grow(held, 6)
    for r in range(len(whole) // ROW):
        c = lost[r * ROW:(r + 1) * ROW].sum(0)
        spots += [(int(c[x:x + 32].sum()), r, x) for x in range(0, whole.shape[1], 32) if c[x:x + 32].sum() >= 100]
    if len(spots) > 7:  # a cut may run out thin at its ends
        C.NOTES.append(f"[NARROW] white between dark planes is less than 11 dots wide at {len(spots)} places and drowns ({', '.join(f'row {r} dot {x}' for _, r, x in sorted(spots, reverse=True)[:4])} ...): 14 or more, 22 is the rule in finished works; `grow(shape, 14)` cut out of the plane behind")


def ends(side, step, n=6):
    """end pieces that stand at such an edge in finished works: side `left` or `right` of the dark, step = dots a row, + to the right going down. For mending by hand"""
    near = sorted((abs(e[1] - step), -e[4], e) for e in RIM["ends"] if e[0] == side and (e[1] >= 0) == (step >= 0))
    return [(e[2], e[1], e[4]) for _, _, e in near[:n]]


if __name__ == "__main__":  # one height for `raise_by`
    print(lay(down(np.load(sys.argv[1]), int(sys.argv[2])))[1])
