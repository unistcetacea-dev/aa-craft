"""Whole scenes (references/scene.md): backgrounds, stages, cities, several things behind each other, colour for a board.

A scene is a small program of its own, kept beside the drawing, one file for every draft:

    import sys; sys.path.insert(0, "<skill>/scripts")
    from scene import *
    S = Scene(1360, 48)                                  # dots, rows
    S.put(move(load("figure.txt"), 420, 6), "figure", halo=12, whole=True)      # FRONT FIRST: what is put first covers what comes later
    S.body("house", (600, 20), (760, 20), (760, 36), (600, 36), tone="::")      # a closed thing: its edges, its tone, then nothing behind it shines through
    S.edges("tower", (300, 4), (300, 30), (420, 26))     # straight edges, corners on whole rows
    S.line("hill", (0, 40), (210, 33.5), (560, 31))      # one line of form, from the top down or level
    S.tone("night", poly(1360, 48, [(0, 0), (1360, 0), (1360, 30), (0, 30)]), "二")
    S.save("night_1", {"tower": "#46c", "night": "#88d"}, base="#46c")

A glyph is (row, x, character), x in whole dots. The name of a layer is what gets a colour.
"""
import base64
import html
import json
import math
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont

import engine as E

LIMIT = 20000  # characters of one post, tags, blanks and line ends counted (TunaGround, read 2026-12-30)
BLANKS = " 　\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"  # the thin ones come out to the dot; a scene is for a board, not for a Shift-JIS file
SQUARE = "░▒▓█▌▐▀▄"
NOTES = []
adv = E.char_width


# --- glyphs ---------------------------------------------------------------------------------------------------------

def text(r, x, t):
    out = []
    for c in t:
        if c not in BLANKS:
            out.append((int(r), int(x), c))
        x += adv(c)
    return out


def glyphs(rows):
    return [g for r, line in enumerate(rows) for g in text(r, 0, line)]


def load(file):
    """a finished AA, its tags taken off, and the lone `.` at the head of a row that only keeps the blanks behind it from being swallowed: on a tone it would stand in a hole of its own"""
    t = Path(file).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    rows = re.sub(r"\[/?(?:clr[^\]]*|aa|bld)\]", "", t).split("\n")
    held = {(r, 0, ".") for r, line in enumerate(rows) if re.match(f"\\.[{BLANKS}]{{2}}", line)}
    return [g for g in glyphs(rows) if g not in held]


def move(gl, dx, dr):
    return [(r + dr, x + dx, c) for r, x, c in gl]


def crop(gl, x0, x1, r0, r1):
    """what lies between these dots and rows, with its places"""
    return [(r, x, c) for r, x, c in gl if r0 <= r < r1 and x >= x0 and x + adv(c) <= x1]


def centred(rows, cx, r):
    """rows of a small thing (a head from behind, a lamp), each with its middle at dot cx"""
    return [g for i, t in enumerate(rows) for g in text(r + i, round(cx - E.width(t) / 2), t)]


def poly(W, R, points):
    """the area inside a polygon of (dot, row) points, as R x W"""
    m = np.zeros((R, W), bool)
    for r in range(R):
        y, xs = r + .5, []
        for (xa, ya), (xb, yb) in zip(points, [*points[1:], points[0]]):
            if (ya <= y) != (yb <= y):
                xs.append(xa + (y - ya) * (xb - xa) / (yb - ya))
        xs.sort()
        for a, b in zip(xs[::2], xs[1::2]):
            m[r, max(0, round(a)):max(0, min(W, round(b)))] = True
    return m


def disc(W, R, cx, cy, rx, ry):
    """the area of an ellipse; cx, rx in dots, cy, ry in rows"""
    y, x = (np.arange(R) + .5 - cy)[:, None] / ry, (np.arange(W) + .5 - cx)[None, :] / rx
    return x * x + y * y <= 1


def silhouette(gl, W, R, grow=19):
    """the area a line drawing encloses, so that nothing shines through a body; gaps in the outline narrower than `grow` count as closed. What leaves the picture at its foot is closed there"""
    if not gl:
        return np.zeros((R, W), bool)
    pad, x0, r0 = 60, min(x for _, x, _ in gl), min(r for r, _, _ in gl)
    w, h = max(x + adv(c) for _, x, c in gl) - x0, max(r for r, _, _ in gl) - r0 + 1
    im = Image.new("L", (w + 2 * pad, h * E.ROW + 2 * pad), 0)
    d = ImageDraw.Draw(im)
    for r, x, c in gl:
        d.text((pad + x - x0, pad + (r - r0) * E.ROW + 1), c, font=E.FONT, fill=255)
    thick = im.filter(ImageFilter.MaxFilter(grow)).point(lambda v: 255 if v > 90 else 0)
    foot = [(x - x0, x - x0 + adv(c)) for r, x, c in gl if r - r0 >= h - 2]
    ImageDraw.Draw(thick).rectangle((pad + min(a for a, _ in foot), pad + h * E.ROW - 8, pad + max(b for _, b in foot), pad + h * E.ROW - 1), fill=255)
    ImageDraw.floodfill(thick, (0, 0), 128)
    inside = Image.fromarray(((np.array(thick) != 128) * 255).astype("uint8")).filter(ImageFilter.MinFilter(max(3, 2 * ((grow - 1) // 4) + 1)))
    a = (np.array(inside) > 0)[pad:pad + h * E.ROW, pad:pad + w].reshape(h, E.ROW, w).mean(1) > .45
    out = np.zeros((R, W), bool)
    for r in range(h):
        if 0 <= r + r0 < R:
            for x in np.flatnonzero(a[r]):
                if 0 <= x + x0 < W:
                    out[r + r0, x + x0] = True
    return out


# --- straight edges in perspective -----------------------------------------------------------------------------------

HIGH = {"_": 16.5, "＿": 16.5, "-": 8.5, "=": 8.5, "ﾆ": 7, "三": 7.5, "￣": 1.5}


@lru_cache(None)
def group(d, up, heavy=False):
    """one row of a shallow line that crosses the row within d dots: a band whose ink follows the line, 12 dots wider than d so that it laps the band of the next row; up = it rises to the right; heavy = with `三` at its heart, for a stretch that shines. From 60 dots on a band is a smear: then `＿ ─ ￣` by the height of the line"""
    if d >= 60:
        n = math.ceil(d / 16)
        t = "".join("＿" if (i + .5) / n < .3 else ("━" if heavy else "─") if (i + .5) / n < .7 else "￣" for i in range(n))
        return t if up else t[::-1]
    best, want = None, d + 12
    for low in range(8, 65, 8):
        for a in range(1, 8):
            for b in range(5):
                for c in range(5):
                    for e in range(1, 8):
                        s = "＿" * (low // 16) + "_" * (low % 16 // 8) + " " + "-" * a + "=" * b + "三" * heavy + "ﾆ" * c + "￣" * e
                        w = E.width(s)
                        if abs(w - want) > 3 or not heavy and a + b > 1 and not b + c:
                            continue
                        x, cost = 0, abs(w - want) * 3 + 10 * (not b) + 10 * (not c)
                        for k in s:
                            if k != " ":
                                y = 18 - 18 * (x + adv(k) / 2 - 6) / d
                                cost += adv(k) * (min(max(y, 1.5), 16.5) - HIGH[k]) ** 2 / 14
                            x += adv(k)
                        if best is None or cost < best[0]:
                            best = cost, s
    t = best[1] if best else ("_ -ﾆ￣" if d > 29 else "_ -￣")
    return t if up else t[::-1]


def flat(x0, x1, y):
    """a level line at height y (rows with fraction): `￣ ─ ＿` by the third of the row it lies in; what is left over is shared by both ends"""
    r, at, out = math.floor(y), y - math.floor(y), []
    wide, thin = ("＿", "_") if at >= .72 else ("─", "‐") if at >= .28 else ("￣", None)
    left = max(0, round(x1) - round(x0)) % 16
    x = round(x0) + (left - (left // adv(thin) * adv(thin) if thin else 0)) // 2
    while x + 16 <= x1 + .5:
        out.append((r, x, wide))
        x += 16
    while thin and x + adv(thin) <= x1 + .5:
        out.append((r, x, thin))
        x += adv(thin)
    return out


STEEP = [(2, "|", "|"), (6, "〵", "〳"), (9, "〵", "/"), (18, "＼", "／")]  # up to how many dots a row, which mark to the right and to the left. A chain of `∧` or `V/` along a straight edge reads as teeth here


def edge(p, q, foot=False, shine=None):
    """one straight edge from corner to corner = ONE mark on ONE step. Corners (dot, row) on whole rows; foot = a level edge lies at the foot of the row above; shine = (where 0-1, over how many rows) its weight swells and thins again"""
    p, q = sorted((p, q), key=lambda v: (v[1], v[0]))
    (x0, y0), (x1, y1) = p, q
    if y0 == y1:
        return flat(min(x0, x1) + 2, max(x0, x1) - 2, y0 - .1 if foot else y0 + .05)
    y0, y1 = round(y0), round(y1)
    n, d = max(1, y1 - y0), (x1 - x0) / max(1, y1 - y0)
    a = abs(d)
    if (8.5 if d > 0 else 9.5) < a < 15.5 or 18.5 < a < 20:
        near = min((8 if d > 0 else 9, 16, 18, 20), key=lambda v: abs(v - a))
        NOTES.append(f"[SLOPE] edge {x0},{y0} {x1},{y1}: {d:+.1f} dots a row, no mark lies so and it comes out as steps; with {x0 + n * math.copysign(near, d):.0f} instead of {x1} it is {math.copysign(near, d):+.0f}")
    heavy = [0] * n
    if shine:
        at, over = shine
        heavy = [max(0, min(3, round(3.9 - 3.4 * abs(i - at * (n - 1)) / over))) for i in range(n)]
    out = []
    if a >= 20:
        for i in range(n):
            t = group(min(150, round(a)), d < 0, heavy[i] >= 2)
            out += text(y0 + i, round(x0 + d * (i + .5) - E.width(t) / 2), t)
        return out
    _, right, left = next((k for k in STEEP if a <= k[0] + .5), STEEP[-1])
    c, s = (right if d > 0 else left), (0 if a <= 2.5 else round(d))
    if not s and a * n > 8:
        NOTES.append(f"[SLOPE] edge {x0},{y0} {x1},{y1}: {d:+.1f} dots a row is too little for a leaning mark, it stands upright and misses both corners by {a * n / 2:.0f} dots: give it one x, or 3 dots a row")
    first = round(x0 + d * n / 2 - s * (n - 1) / 2 - adv(c) / 2)
    for i in range(n):
        x = first + s * i
        out.append((y0 + i, x, c))
        if c == "|":
            out += {1: [(y0 + i, x + 4, "!")], 2: [(y0 + i, x - 3, "i"), (y0 + i, x + 4, "!")]}.get(heavy[i], [])
            if heavy[i] == 3:
                out[-1] = (y0 + i, x - 5, "┃")
        elif heavy[i] >= 2:
            out.append((y0 + i, x + adv(c), c))
    return out


# --- lines of form: hills, roots, rocks, cloth of a curtain ------------------------------------------------------------

RUN = {"|": (0,), "〳": (-4, -5, -6), "/": (-7, -8, -9), "／": (-16, -17, -18), "〵": (4, 5, 6, 7), "＼": (16, 17, 18), "∧": (7, 8)}


@lru_cache(None)
def ends(c):
    """x at which the wanted stroke of a mark crosses the top and the foot of its row"""
    ys, xs = E.ink(c)
    pick = max if c == "∧" else min if c in "∨V" else None
    pts = [(y, pick(xs[ys == y]) if pick else x) for y, x in zip(ys, xs)]
    y, x = np.array(pts, float).T
    if x.max() - x.min() <= 1:
        return float(x.mean()), float(x.mean())
    k, b = np.polyfit(y, x, 1)
    return float(b), float(18 * k + b)


def at(P, y):
    for (xa, ya), (xb, yb) in zip(P, P[1:]):
        if ya <= y <= yb:
            return xa + (xb - xa) * (y - ya) / max(yb - ya, 1e-6)
    return P[0][0] if y < P[0][1] else P[-1][0]


def form(points, marks="|/／〵＼", aside=11, turn=7.0):
    """a line of form as few runs of one mark, each run on one step to the dot, for the whole line at once; where two runs meet, the ink of the upper one ends where the lower one begins. The source gives way to the step by up to `aside` dots"""
    P = sorted(points, key=lambda p: p[1])
    y0, y1 = P[0][1], P[-1][1]
    rows = [r for r in range(math.floor(y0), math.ceil(y1)) if y0 <= r + .5 <= y1]
    if not rows:
        return flat(min(p[0] for p in P), max(p[0] for p in P), P[0][1])

    def x_at(y):  # beyond its ends the line goes straight on
        if y < y0:
            return at(P, y0) - (at(P, min(y0 + .6, y1)) - at(P, y0)) / .6 * (y0 - y)
        return at(P, y) if y <= y1 else at(P, y1) + (at(P, y1) - at(P, max(y1 - .6, y0))) / .6 * (y - y1)

    signs = {np.sign(b[0] - a[0]) for a, b in zip(P, P[1:])} - {0}
    lean = [abs(b[0] - a[0]) / max(b[1] - a[1], .1) for a, b in zip(P, P[1:])]
    way = 1 if lean == sorted(lean) else -1 if lean == sorted(lean, reverse=True) else 0  # a root that only bends outwards never stands up again on its way
    kinds = [(c, s) for c in marks for s in RUN[c] if len(signs) != 1 or np.sign(s) in {0, *signs}] + [("~", int(g * d)) for g in signs for d in range(23, 72, 3)]
    K = [(i, d) for i in range(len(kinds)) for d in range(-aside, aside + 1)]
    kind, off = np.array(K).T
    step = np.array([kinds[k][1] for k in kind], float)
    own = np.array([ord(kinds[k][0]) for k in kind])
    half = np.array([(ends(c)[1] - ends(c)[0]) / 2 if c != "~" else s / 2 for c, s in kinds])[kind]
    best, back, before = None, [], None
    for r in rows:
        X = round((x_at(r) + x_at(r + 1)) / 2) + off
        here = .055 * off ** 2 + .02 * np.minimum(abs(step - (x_at(r + 1) - x_at(r))), 30) ** 1.5
        if best is None:
            best, before = here, X
            continue
        gap = abs((X[None, :] - half[None, :]) - (before[:, None] + half[:, None]))
        T = turn + np.where(gap <= 1, 0, (gap - 1) * 2.5)
        T = np.where(own[:, None] == own[None, :], 1e6, T)
        if way and len(signs) < 2:
            T = np.where(way * (abs(step[None, :]) - abs(step[:, None])) < 0, 1e6, T)
        T = np.where((kind[:, None] == kind[None, :]) & (X[None, :] == before[:, None] + step[None, :]), 0, T)
        U = best[:, None] + T
        b = U.argmin(0)
        back.append(b)
        best, before = U[b, np.arange(len(K))] + here, X
    i = int(best.argmin())
    path = [i]
    for b in back[::-1]:
        i = int(b[i])
        path.append(i)
    out = []
    for r, i in zip(rows, path[::-1]):
        c, s = kinds[kind[i]]
        x = round((x_at(r) + x_at(r + 1)) / 2) + off[i]
        if c == "~":
            t = group(abs(s), s < 0)
            out += text(r, round(x - E.width(t) / 2), t)
        else:
            out.append((r, round(x - sum(ends(c)) / 2), c))
    return out


# --- round things ------------------------------------------------------------------------------------------------------

CURVE = "_＿‐─￣/／＼|ヽ"  # few marks. With the little ones (`, . ､ ' ´`) top and foot fell into specks, `( ) ノ` made bumps (sheets of 2026-12-31)


@lru_cache(None)
def _spots(c, fat=0):
    w = adv(c)
    im = Image.new("1", (w, 18), 0)
    ImageDraw.Draw(im).text((0, 1), c, font=E.FONT, fill=1)
    p = [(int(y), int(x)) for y, x in zip(*np.nonzero(np.array(im)))]
    return p if not fat else [(y, x) for y in range(18) for x in range(w) if any((y - b) ** 2 + (x - a) ** 2 <= fat * fat for b, a in p)]


def oval(cx, cy, rx, ry=None, a0=0, a1=360, n=720):
    """points of an ellipse in dots (x to the right, y down, 18 dots a row); angles from the right, downwards"""
    return [(cx + rx * math.cos(math.radians(t)), cy + (ry or rx) * math.sin(math.radians(t))) for t in np.linspace(a0, a1, n)]


def eight(cx, top, rows, side=1, wide=None, step=17):
    """corners of an eight-sided thing for `body` (lamp, drum, loudspeaker: too small for `round`, or meant to have corners): side = rows of its slanting parts"""
    k, f = side * step, max(16, (wide or rows * 18) - 2 * side * step) / 2
    foot = top + rows
    return [(cx - f, top), (cx + f, top), (cx + f + k, top + side), (cx + f + k, foot - side), (cx + f, foot), (cx - f, foot), (cx - f - k, foot - side), (cx - f - k, top + side)]


def curve(points, W, R, only=None):
    """a round line (points in DOTS, x and y): the characters whose ink lies on it, for each run of a row at once. Clean from a radius of about 33 dots on; smaller things are `eight` or a character of their own"""
    Q = []
    for (xa, ya), (xb, yb) in zip(points, points[1:]):
        n = max(1, int(math.hypot(xb - xa, yb - ya) / .7))
        Q += [(xa + (xb - xa) * i / n, ya + (yb - ya) * i / n) for i in range(n)]
    B, H = 24, R * 18
    D, T, g = np.full((H + 2 * B, W + 2 * B), 6.0, "float32"), np.zeros((H, W), "float32"), np.arange(-6, 7)
    for x, y in Q:
        ix, iy = round(x), round(y)
        if not (-10 < ix < W + 10 and -10 < iy < H + 10):
            continue
        s = D[iy + B - 6:iy + B + 7, ix + B - 6:ix + B + 7]
        np.minimum(s, np.hypot(g[:, None] + iy - y, g[None, :] + ix - x), out=s)
        if 0 <= ix < W and 0 <= iy < H:
            T[iy, ix] = .7
    C, out = np.maximum(0, D[B:-B, B:] - .9) ** 2, []
    for r in range(R):
        t = T[r * 18:r * 18 + 18]
        cols = np.flatnonzero(t.sum(0))
        if not len(cols):
            continue
        cut = np.flatnonzero(np.diff(cols) > 30)
        for a, b in zip([cols[0], *cols[cut + 1]], [*cols[cut], cols[-1]]):
            a, b = max(0, int(a) - 8), min(W, int(b) + 9)
            n = b - a
            c2, tt = C[r * 18:r * 18 + 18, a:b + 20], np.pad(t[:, a:b], ((0, 0), (0, 20)))
            col, opt = np.concatenate(([0], np.cumsum(tt.sum(0)))), []
            for c in only or CURVE:
                w = adv(c)
                if w > n:
                    continue
                m = n - w + 1
                cost, cov = np.zeros(m), np.zeros(m)
                for y, x in _spots(c):
                    cost += c2[y, x:x + m]
                for y, x in _spots(c, 5):
                    cov += tt[y, x:x + m]
                opt.append((c, w, cost * .07 + (col[w:w + m] - col[:m] - cov) + .55 + 2.5 * (c == "ヽ"), cov))
            best = [(0.0, None)] + [None] * n
            for i in range(1, n + 1):
                v, k = best[i - 1][0] + float(col[i] - col[i - 1]), (i - 1, None)
                for c, w, co, cv in opt:
                    j = i - w
                    if j >= 0 and cv[j] > 1 and best[j][0] + co[j] < v:
                        v, k = best[j][0] + float(co[j]), (j, c)
                best[i] = v, k
            i = n
            while i > 0:
                j, c = best[i][1]
                if c:
                    out.append((r, a + j, c))
                i = j
    return out


def star(x, r, big=0, mark="✦"):
    """a glint on a corner: its heart at dot x in row r"""
    out = [(r, x - adv(mark) // 2, mark), (r - 1, x - 2, "|"), (r + 1, x - 2, "|")]
    return out + (text(r, x - 24, "─") + text(r, x + 8, "─") if big else [])


# --- light of a source ---------------------------------------------------------------------------------------------------

def light(image, W, R, over=26, rows=.8):
    """brightness 0-255 of a picture that is stretched over the canvas, softened over so many dots and rows: what decides which tone a plane gets"""
    im = Image.open(image).convert("L").resize((W // 8, R * 3), Image.LANCZOS)

    def soft(a, s, axis):
        k = np.exp(-.5 * (np.arange(-3 * int(s + 1), 3 * int(s + 1) + 1) / max(s, .01)) ** 2)
        k, p = k / k.sum(), len(k) // 2
        return np.apply_along_axis(lambda v: np.convolve(np.pad(v, p, "edge"), k, "valid"), axis, a)

    a = soft(soft(np.array(im, float), over / 8, 1), rows * 3, 0).reshape(R, 3, -1).mean(1)
    a = np.repeat(a, 8, axis=1)
    return np.pad(a, ((0, 0), (0, W - a.shape[1])), "edge")


# --- the canvas ------------------------------------------------------------------------------------------------------------

class Scene:
    def __init__(self, W, R):
        self.W, self.R = W, R
        self.taken = np.zeros((R, W), bool)
        self.name = {}  # glyph -> name of its layer
        NOTES.clear()

    def put(self, gl, name, halo=1, whole=False, area=None, sure=False):
        """glyphs where nothing stands yet (what is covered is left out without a word), with `halo` white dots kept free beside them; whole = nothing of what comes later shines through the body they enclose; area = the same with a mask of your own"""
        now, kept = np.zeros_like(self.taken), []
        for r, x, c in gl:
            w = adv(c)
            if not 0 <= r < self.R or x < 0 or x + w > self.W or not sure and self.taken[r, x:x + w].any() or now[r, x:x + w].any():
                continue
            now[r, x:x + w] = True
            kept.append((r, x, c))
            self.name[(r, x, c)] = name
        for r, x, c in kept:
            self.taken[r, max(0, x - halo):x + adv(c) + halo] = True
        if whole:
            self.taken |= silhouette(gl, self.W, self.R)
        if area is not None:
            self.taken |= area
        return kept

    def own(self, mask):
        """paper that stays white"""
        self.taken |= mask

    def edges(self, name, *corners, shut=False, halo=1, foot=False, shine=None):
        """straight edges from corner to corner; shut = back to the first. foot = the level ones lie at the foot of the row above: the under edge of a thing whose own rows end there"""
        before, got = self.taken.copy(), []
        pairs = list(zip(corners, [*corners[1:], *(corners[:1] if shut else ())]))
        for p, q in sorted(pairs, key=lambda k: k[0][1] == k[1][1]):  # the level ones last: they give way at the corners, the uprights keep every row
            if p[1] == q[1]:
                a, b, r = round(min(p[0], q[0])) + 2, round(max(p[0], q[0])) - 2, math.floor(p[1] - (.1 if foot else -.05))
                if 0 <= r < self.R:
                    shut_off = lambda x: 0 <= x < self.W and self.taken[r, x] and not before[r, x]
                    a, b = next((x for x in range(a, a + 10) if not shut_off(x)), a), next((x for x in range(b, b - 10, -1) if not shut_off(x - 1)), b)
                gl = flat(a, b, p[1] - .1 if foot else p[1] + .05)
            else:
                gl = edge(p, q, foot, shine)
            kept = set(self.put(gl, name, halo))
            got += [g for g in gl if g not in kept and 0 <= g[0] < self.R and g[1] >= 0 and g[1] + adv(g[2]) <= self.W and not before[g[0], g[1]:g[1] + adv(g[2])].any()]
        if got:
            NOTES.append(f"[LEFT OUT] {name}: its own edges lie on each other, not drawn {', '.join(f'`{c}` row {r} dot {x}' for r, x, c in got[:4])}{f' and {len(got) - 4} more' if len(got) > 4 else ''}")

    def body(self, name, *corners, tone=None, inner=None, halo=1, shine=None):
        """a closed thing with straight edges, in the order that works: its edges, its tone (as layer `inner`), then its paper is its own. The level edge below lies inside its last row; a thing of one or two rows has no room for its tone then, so both its level edges go into the rows outside"""
        top, foot = min(y for _, y in corners), max(y for _, y in corners)
        low, rest = [], []
        for p, q in zip(corners, [*corners[1:], corners[0]]):
            (low if p[1] == q[1] == foot else rest).append((p, q))
        thin = tone and foot - top <= 2
        for p, q in sorted(rest, key=lambda k: k[0][1] == k[1][1]):
            self.edges(name, p, q, halo=halo, foot=bool(thin and p[1] == q[1] == top), shine=shine)
        for p, q in low:
            self.edges(name, p, q, halo=halo, foot=not thin, shine=shine)
        m = poly(self.W, self.R, corners)
        if tone:
            self.tone(inner or name, m, tone, pad=2)
        self.own(m)
        return m

    def line(self, name, *points, halo=1, **how):
        self.put(form(list(points), **how), name, halo)

    def round(self, name, points, halo=1):
        self.put(curve(points, self.W, self.R), name, halo)

    def free(self, mask, pad=0, least=0):
        """the free stretches of a mask: (row, from, to)"""
        f = mask & ~self.taken
        for r in range(self.R):
            cut = np.flatnonzero(np.diff(np.concatenate(([0], f[r].astype("int8"), [0]))))
            for a, b in zip(cut[::2], cut[1::2]):
                if b - a >= max(least, 1):
                    yield r, int(a) + pad, int(b) - pad

    def tone(self, name, mask, mark, pad=3, columns=None, least=0):
        """one tone over a plane, right up to its edges. mark = one unit (`二`, `:`, `. `). columns = dots from unit to unit: then they stand under each other over the whole picture (grilles, lines of light) and another tone may still come between them; nothing = each free stretch is filled from edge to edge, its rest shared between both ends, and the plane is this tone's: no crumbs of a later one in its rests"""
        got, room = [], False
        w = E.width(mark)
        for r, a, b in list(self.free(mask, pad, least)):
            room |= b - a > 40
            if columns:
                got += [g for x in range(a + -a % columns, b - w + 1, columns) for g in text(r, x, mark)]
            elif n := (b - a) // w:
                got += text(r, a + (b - a - n * w) // 2, mark * n)
            if not columns:
                self.taken[r, max(0, a - pad):b + pad] = True
        self.put(got, name, 0, sure=True)
        if not got and mask.any() and not room:
            NOTES.append(f"[EMPTY] {name}: not one `{mark}` found room. Something in front covers all of it, or its own two lines fill its rows (`body` puts them outside)")

    def mixed(self, name, mask, units, seed=1, pad=3, gap=(0, 3)):
        """a living surface (leaves, grass, far lights of a crowd): units of ONE darkness, shuffled anew in every row, never the same twice running. One unit repeated reads as knitting"""
        rng, got = np.random.default_rng(seed), []
        for r, x, b in list(self.free(mask, pad)):
            last = None
            self.taken[r, max(0, x - pad):b + pad] = True
            while True:
                u = units[rng.integers(len(units))]
                if u == last and len(units) > 1:
                    continue
                if x + E.width(u) > b:
                    break
                got += text(r, x, u)
                x, last = x + E.width(u) + int(rng.integers(gap[0], gap[1] + 1)), u
        self.put(got, name, 0, sure=True)

    def planes(self, name, mask, level, ladder, pad=3, run=40):
        """tones by the light: level = R x W whole numbers, 0 the darkest; ladder = the unit of each level, `""` = paper, and it stays paper. No level runs shorter than `run` dots, else the plane falls into scraps"""
        level = np.array(level)
        for r, a, b in list(self.free(mask)):
            v = level[r, a:b]
            cut = [0, *(np.flatnonzero(np.diff(v)) + 1), len(v)]
            for i, j in zip(cut, cut[1:]):
                if j - i < run and i:
                    v[i:j] = v[i - 1]
            level[r, a:b] = v
        for k, unit in enumerate(ladder):
            if unit:
                self.tone(name, mask & (level == k), unit, pad=1)
            else:
                self.own(mask & (level == k))

    # --- out ---

    def rows(self, blank=None):
        out = []
        for r in range(self.R):
            x, line = 0, ""
            for a, c in sorted((x, c) for q, x, c in self.name if q == r):
                line, x = line + (blank or gap)(a - x) + c, a + adv(c)
            out.append(line)
        return out

    def save(self, stem, colours=None, base=None, shadow=True, bold=True, over=False):
        """stem.txt (what is pasted) and its pictures, with every check of `T board`. colours = {name of a layer: '#46c'}; base = the colour of everything else, or a list [(first row, colour), ...]; shadow = each colour a second time as its glow; no colours and no base = a text without a tag"""
        f = Path(f"{stem}.txt")
        if f.exists() and not over:
            raise SystemExit(f"{f} is there already: every draft keeps a file of its own (another name, or over=True)")
        said = list(dict.fromkeys(NOTES))
        if not colours and not base:
            t = "\n".join(self.rows())
        else:
            two = lambda c: c if " " in c or not shadow else f"{c} {c}"
            bands = base if isinstance(base, list) else [(0, base or "#000")]
            lost = sorted(set(colours or {}) - set(self.name.values()))
            if lost:
                said.append(f"[COLOUR] no layer is called {', '.join(lost)}; there are {', '.join(sorted(set(self.name.values())))}")
            col = lambda g, own: two(colours[self.name[g]]) if self.name[g] in (colours or {}) else own
            parts = [nest(self.name, lambda g, own=two(b): col(g, own), a, bands[i + 1][0] if i + 1 < len(bands) else self.R, two(b)) for i, (a, b) in enumerate(bands)]
            t = "\n".join(parts)
            t = f"[aa][bld]{t}[/bld][/aa]" if bold else f"[aa]{t}[/aa]"
        if set(read(t)[0]) != set(self.name):
            raise SystemExit("the text is not the scene: two glyphs lie on each other")
        f.write_text(t, encoding="utf-8", newline="\n")
        print("\n".join(said + report(f, t)))
        return t


@lru_cache(None)
def gap(w):
    """a blank of exactly w dots, with as few characters as can be; no halfwidth ones (two in a row are swallowed)"""
    if w <= 0:
        return ""
    best = [""]
    units = [(c, adv(c)) for c in BLANKS if c != " "]
    for k in range(1, w + 1):
        best.append(min((best[k - a] + c for c, a in units if a <= k and best[k - a] is not None), key=len, default=None))
    if best[w] is None:
        raise SystemExit(f"no blank of {w} dots")
    return "".join(sorted(best[w], key=lambda c: -adv(c)))


# --- colour ------------------------------------------------------------------------------------------------------------------

def nest(gl, colour, r0, r1, base, blank=None):
    """rows r0..r1-1 with their tags inside each other, the cheapest way (dynamic programming over the pieces of one colour). A plain colour never stands inside one with a glow: the board hands the glow down. blank = {(row, x, character): the blanks before it} of a text that keeps its own"""
    item = []
    for r in range(r0, r1):
        x = 0
        for a, c in sorted((x, c) for q, x, c in gl if q == r):
            if a < x:
                raise SystemExit(f"two glyphs lie on each other in row {r} at dot {a}")
            item.append((blank[r, a, c] if blank else gap(a - x), c, colour((r, a, c))))
            x = a + adv(c)
        if r < r1 - 1:
            item.append((blank.get((r, "end"), "") if blank else "", "\n", None))
    piece = [[base, -1, -1]]
    for i, (_, c, k) in enumerate(item):
        if k is not None:
            if piece[-1][0] == k:
                piece[-1][2] = i
            else:
                piece.append([k, i, i])
    n, K = len(piece), [p[0] for p in piece]
    plain = np.concatenate(([0], np.cumsum([" " not in k for k in K])))
    whole = np.zeros((n + 2, n + 1), int)  # pieces i..j-1 with every tag they need
    inner = np.zeros((n + 2, n + 1), int)  # the same, the tag of piece i already open
    take, where = np.zeros((n + 1, n + 1), int), {}
    for i, k in enumerate(K):
        where.setdefault(k, []).append(i)
    for i in range(n - 1, -1, -1):
        inner[i, i + 1:] = whole[i + 1, i + 1:]
        for k in where[K[i]]:
            if k > i and (" " not in K[i] or plain[k] == plain[i + 1]):
                v = whole[i + 1, k] + inner[k, k + 1:]
                better = v < inner[i, k + 1:]
                inner[i, k + 1:][better] = v[better]
                take[i, k + 1:][better] = k
        whole[i, i + 1:] = inner[i, i + 1:] + len(K[i]) + 13
    opens, shuts, todo = {}, {}, [(0, n)]
    while todo:
        i, j = todo.pop()
        if i >= j:
            continue
        first = i
        while k := int(take[i, j]):
            todo.append((i + 1, k))
            i = k
        todo.append((i + 1, j))
        opens.setdefault(piece[first][1], []).append((-piece[i][2], K[first]))
        shuts[piece[i][2]] = shuts.get(piece[i][2], 0) + 1
    out = "".join(f"[clr {k}]" for _, k in sorted(opens.get(-1, [])))
    for i, (b, c, _) in enumerate(item):
        out += b + "".join(f"[clr {k}]" for _, k in sorted(opens.get(i, []))) + c + "[/clr]" * shuts.get(i, 0)
    return out + "[/clr]" * shuts.get(-1, 0)


def tint(file, stem, areas, base, bold=True, over=False):
    """a finished text with a colour for each thing, not one character of it changed. areas = [(name, colour, points, only)]: points (dot, row) of a closed outline, two = the corners of a box, none = everywhere; only = these characters alone (the `二` of a sky). Later areas win; base = the colour of all the rest. A colour is `#a70` (its own glow, Tera's way) or two, `#e40 #f90` (letter, glow)"""
    f, t = Path(f"{stem}.txt"), Path(file).read_text(encoding="utf-8-sig").replace("\r\n", "\n").rstrip("\n")
    if f.exists() and not over:
        raise SystemExit(f"{f} is there already: another --out, or --over")
    if TAG.sub(lambda m: "" if m.group()[0] == "[" and len(m.group()) > 1 else m.group(), t) != t:
        raise SystemExit(f"{file} has colour tags already: take the text without them")
    two, gl, blank = lambda c: c if " " in c else f"{c} {c}", [], {}
    for r, line in enumerate(t.split("\n")):
        x, white = 0, ""
        for c in line:
            if c in BLANKS:
                white += c
            else:
                gl.append((r, x, c))
                blank[r, x, c], white = white, ""
            x += adv(c)
        blank[r, "end"] = white
    colour, held = {g: two(base) for g in gl}, {}
    for name, c, points, only in areas:
        if len(points) == 2:
            (a, b), (p, q) = points
            points = [(a, b), (p, b), (p, q), (a, q)]
        inside = lambda x, y: not points or sum((b > y) != (q > y) and x < a + (y - b) / (q - b) * (p - a) for (a, b), (p, q) in zip(points, [*points[1:], points[0]])) % 2
        got = [g for g in gl if (not only or g[2] in only) and inside(g[1] + adv(g[2]) / 2, g[0] + .5)]
        colour.update(dict.fromkeys(got, two(c)))
        held.update(dict.fromkeys(got, name))
    count = {name: sum(v == name for v in held.values()) for name, *_ in areas}
    said = [f"[COLOUR] `{n}` holds no character: outside the picture, or a later area lies over the whole of it" for n, k in count.items() if not k]
    said.append(f"characters: {', '.join(f'{n} {k}' for n, k in count.items())}, all the rest {len(gl) - len(held)}")
    R = t.count("\n") + 1
    new = nest(gl, colour.get, 0, R, two(base), blank) + blank[R - 1, "end"]
    if re.sub(r"\[/?clr[^\]]*\]", "", new) != t:
        raise SystemExit("the letters are not the same any more: nothing written")
    new = f"[aa][bld]{new}[/bld][/aa]" if bold else f"[aa]{new}[/aa]"
    f.write_text(new, encoding="utf-8", newline="\n")
    print("\n".join(said + report(f, new)))
    return new


TAG = re.compile(r"\[clr ([^\]\s]+)(?: ([^\]\s]+))?\]|\[/clr\]|\[/?(?:aa|bld)\]|(\n)|(.)", re.S)


def read(t):
    """a text as the board reads it: ({glyph: (colour, glow)}, faults of its tags, how deep they lie, how many colour places)"""
    stack, r, x, out, wrong, deep, places = [("#000", None)], 0, 0, {}, [], 0, 0
    for m in TAG.finditer(t.replace("\r\n", "\n")):
        g = m.group()
        if g.startswith("[clr "):
            stack.append((m[1], m[2] or stack[-1][1]))
            deep, places = max(deep, len(stack) - 1), places + 1
        elif g == "[/clr]":
            if len(stack) > 1:
                stack.pop()
            else:
                wrong.append(f"row {r}: a colour is closed that was never opened")
        elif m[3]:
            r, x = r + 1, 0
        elif m[4]:
            if g not in BLANKS:
                out[(r, x, g)] = stack[-1]
            x += adv(g)
    if len(stack) > 1:
        wrong.append(f"{len(stack) - 1} colours are never closed")
    for tag in ("aa", "bld"):
        if t.count(f"[{tag}]") != t.count(f"[/{tag}]"):
            wrong.append(f"[{tag}] opened {t.count(f'[{tag}]')} times, closed {t.count(f'[/{tag}]')} times")
    return out, wrong, deep, places


def board_picture(got, bold=False, zoom=2):
    """as the board shows it: 15 px glyphs in rows of 16, a glow of 6 px"""
    f = ImageFont.truetype(str(E.RES / "HeadKasen-Web.ttf"), 15 * zoom)
    k, W, R = 15 * zoom / 16, max([x + adv(c) for _, x, c in got] or [1]), max([r for r, _, _ in got] or [0]) + 1
    im = Image.new("RGB", (int(W * k) + 8 * zoom, R * 16 * zoom + zoom), "white")

    def ink(d, only=None, fill=None):
        for (r, x, c), (a, g) in got.items():
            if only is None or g == only:
                for dx in (0, zoom * .8) if bold else (0,):
                    d.text((x * k + dx, r * 16 * zoom + zoom * .5), c, font=f, fill=fill or ImageColor.getrgb(a))

    for glow in dict.fromkeys(g for _, g in got.values() if g):
        m = Image.new("L", im.size, 0)
        ink(ImageDraw.Draw(m), glow, 255)
        im.paste(Image.new("RGB", im.size, ImageColor.getrgb(glow)), (0, 0), m.filter(ImageFilter.GaussianBlur(3 * zoom)))
    ink(ImageDraw.Draw(im))
    return im


def missing(chars):
    none = E.FONT.getmask("\ue000")
    none = none.size, bytes(none)
    return sorted(c for c in chars if ((m := E.FONT.getmask(c)).size, bytes(m)) == none)


def report(file, t=None):
    """what the board will make of a text, and its picture beside it (`.board.png`, real size; `.board2.png`, twice)"""
    file = Path(file)
    t = (t if t is not None else file.read_text(encoding="utf-8-sig")).replace("\r\n", "\n").rstrip("\n")
    got, wrong, deep, places = read(t)
    bare = re.sub(r"\[/?(?:clr[^\]]*|aa|bld)\]", "", t)
    rows = bare.split("\n")
    said = [f"{file.name}: {len(t):,} characters of {LIMIT:,} (the picture alone {len(bare):,}, {places} colour places), {len(rows)} rows x {max(map(E.width, rows))} dots"]
    if len(t) > LIMIT:
        said.append(f"[LIMIT] {len(t) - LIMIT:,} characters too many for one post: fewer colour places (21 each with a glow, 16 without), wider tone marks (`二` = 16 dots for one character, `:` = 3), or a smaller picture")
    said += [f"[TAG] {w}" for w in wrong]
    if deep > 200:
        said.append(f"[TAG] colours lie {deep} deep in each other, the board reads 200")
    if gone := missing(set(bare) - set(BLANKS) - {"\n"}):
        said.append(f"[NO GLYPH] not in the font: {' '.join(gone)}")
    if slide := [r for r, line in enumerate(rows) if "  " in line or line[:1] == " "]:
        said.append(f"[FONT] rows {', '.join(map(str, slide[:12]))}: a halfwidth blank at the start or two in a row are swallowed and the row slides")
    if any(c in bare for c in SQUARE):
        said.append("[SQUARE] square shading characters: hard blocks among lines; a tone is made of `三 二 ─ ‥` or of dots (scene.md 3)")
    im = board_picture(got, "[bld]" in t)
    im.save(file.with_suffix(".board2.png"))
    im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(file.with_suffix(".board.png"))
    said.append(f"open: {file.with_suffix('.board.png')} (as large as on the board), {file.with_suffix('.board2.png')} (twice)")
    return said


PAGE = """<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>TITLE</title>
<style>body{margin:0;background:#f4f5f7;color:#1b1d22;font:16px/1.5 "Malgun Gothic",sans-serif}main{padding:16px;max-width:WIDEpx;margin:auto}section{margin:0 0 32px}
.bar{position:sticky;top:0;background:#fff;border:1px solid #d5d8de;border-bottom:0;padding:10px 16px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}h2{font-size:19px;margin:0}
button{font:600 16px "Malgun Gothic",sans-serif;padding:10px 20px;border:0;border-radius:8px;background:#1f5fd0;color:#fff;cursor:pointer}button:focus-visible{outline:3px solid #9bbcf5}
span{color:#3a3f49}img{display:block;box-sizing:border-box;max-width:100%;background:#fff;border:1px solid #d5d8de}textarea{box-sizing:border-box;width:100%;height:200px;font:13px/16px monospace;white-space:pre;overflow:auto}</style></head><body>
<main>PARTS<p>버튼이 안 되면 버튼을 한 번 누른 뒤 아래 칸을 눌러 전체 선택하고 복사하세요.</p><textarea id="t" readonly spellcheck="false"></textarea></main>
<script>const T=TEXTS;const a=document.getElementById('t');a.value=T[0];a.onclick=()=>a.select();
function old(s){let ok=false;const h=e=>{e.clipboardData.setData('text/plain',s);e.preventDefault();ok=true};document.addEventListener('copy',h);a.focus({preventScroll:true});a.select();try{document.execCommand('copy')}catch(e){}document.removeEventListener('copy',h);return ok}
for(const b of document.querySelectorAll('button'))b.onclick=async()=>{const s=T[b.dataset.i],m=b.nextElementSibling;a.value=s;let ok=false;try{await navigator.clipboard.writeText(s);ok=true}catch(e){ok=old(s)}m.textContent=ok?'복사했습니다. 붙여넣으세요.':'복사가 막혔습니다. 맨 아래 칸에서 직접 복사하세요.'}</script></body></html>
"""


def page(files, out, title):
    """one HTML file with the picture of every text and a button that copies it whole. A text typed into a chat comes out with wrong characters and blanks"""
    texts, parts, wide = [], "", 600
    for i, f in enumerate(map(Path, files)):
        t = f.read_text(encoding="utf-8-sig").replace("\r\n", "\n").rstrip("\n")
        texts.append(t.replace("\n", "\r\n"))
        im = f.with_suffix(".board.png")
        wide = max(wide, Image.open(im).width + 40)
        name = html.escape(f.stem)
        parts += f'<section><div class="bar"><h2>{name}</h2><button data-i="{i}">{"전체" if len(files) == 1 else f"{i + 1}번"} 복사</button><span role="status">{len(t):,}자</span></div><img alt="{name}" src="data:image/png;base64,{base64.b64encode(im.read_bytes()).decode()}"></section>'
    js = json.dumps(texts).replace("</", "<\\/")
    fill = {"TITLE": html.escape(title), "WIDE": str(wide), "PARTS": parts, "TEXTS": js}
    whole = re.sub("|".join(fill), lambda m: fill[m[0]], PAGE)  # in one pass: a picture may spell any of these words
    Path(out).write_text(whole, encoding="utf-8", newline="\n")
    return texts
