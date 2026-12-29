"""The drawn lines of a source picture as paths: found, thinned, joined over crossings and small gaps, measured."""
import math

import numpy as np
from PIL import Image, ImageFilter

Q = 2  # pixels a dot


def response(im):
    """How much darker than its surroundings every pixel is, 0..255 (thin dark lines), from a picture with Q pixels a dot."""
    best = None
    for ch in list(im.split()) + [im.convert("L")]:
        c = ch.filter(ImageFilter.GaussianBlur(.6))
        close = c.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
        h = np.asarray(close, float) - np.asarray(c, float)
        best = h if best is None else np.maximum(best, h * .9)
    return best


def lab(a):
    """sRGB 0..255 -> CIE Lab"""
    c = np.asarray(a, float) / 255
    c = np.where(c > .04045, ((c + .055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]])
    t = (c @ m.T) / np.array([.9505, 1, 1.089])
    f = np.where(t > .008856, np.cbrt(t), 7.787 * t + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def borders(im):
    """Where one flat colour meets another without a drawn line: strength of the step, thinned to its crest, else 0."""
    a = lab(im.filter(ImageFilter.GaussianBlur(1.3 * Q)))
    gy, gx = np.gradient(a, axis=(0, 1))
    m = np.sqrt((gx ** 2 + gy ** 2).sum(-1)) * Q * 2.5
    ang = np.arctan2((gy * np.abs(gy)).sum(-1), (gx * np.abs(gx)).sum(-1))
    horizontal = np.sqrt((gx ** 2).sum(-1)), np.sqrt((gy ** 2).sum(-1))
    sx, sy = horizontal
    sign = np.sign((gx * gy).sum(-1))
    p = np.pad(m, 1)
    at = lambda dy, dx: p[1 + dy:p.shape[0] - 1 + dy, 1 + dx:p.shape[1] - 1 + dx]
    flat = sy > 2.4 * sx
    steep = sx > 2.4 * sy
    down = ~flat & ~steep & (sign > 0)
    up = ~flat & ~steep & ~down
    top = np.zeros(m.shape, bool)
    for mask, (dy, dx) in ((flat, (1, 0)), (steep, (0, 1)), (down, (1, 1)), (up, (1, -1))):
        top |= mask & (m >= at(dy, dx)) & (m > at(-dy, -dx))
    return np.where(top, m, 0.0)


def around(b):
    """the 8 neighbours, clockwise from above"""
    p = np.pad(b, 1)
    s = lambda dy, dx: p[1 + dy:p.shape[0] - 1 + dy, 1 + dx:p.shape[1] - 1 + dx]
    return [s(-1, 0), s(-1, 1), s(0, 1), s(1, 1), s(1, 0), s(1, -1), s(0, -1), s(-1, -1)]


def thin(b):
    """Zhang-Suen"""
    b = b.copy()
    while True:
        gone = 0
        for step in (0, 1):
            n = around(b)
            total = sum(x.astype(np.uint8) for x in n)
            turns = sum((~n[i] & n[(i + 1) % 8]).astype(np.uint8) for i in range(8))
            u, r, d, l = n[0], n[2], n[4], n[6]
            c = (~(u & r & d) & ~(r & d & l)) if step == 0 else (~(u & r & l) & ~(u & d & l))
            kill = b & (total >= 2) & (total <= 6) & (turns == 1) & c
            gone += int(kill.sum())
            b &= ~kill
        if not gone:
            return b


def hysteresis(h, low, high):
    weak, strong = h > low, h > high
    im = Image.fromarray(strong)
    for _ in range(40):
        a = np.asarray(Image.fromarray((np.asarray(im) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) > 0
        new = a & weak
        if new.sum() == np.asarray(im).sum():
            break
        im = Image.fromarray(new)
    return np.asarray(im)


def trace(b):
    """The thinned lines cut at ends and crossings: lists of (y, x)."""
    pts = set(zip(*(v.tolist() for v in np.nonzero(b))))
    near = lambda p: [(p[0] + dy, p[1] + dx) for dy, dx in ((-1, 0), (0, 1), (1, 0), (0, -1), (-1, 1), (1, 1), (1, -1), (-1, -1)) if (p[0] + dy, p[1] + dx) in pts]
    nb = {p: near(p) for p in pts}
    for p, v in nb.items():  # a corner step is one neighbour, not two
        nb[p] = [q for q in v if q[0] == p[0] or q[1] == p[1] or not any((r[0] == p[0] or r[1] == p[1]) and abs(r[0] - q[0]) + abs(r[1] - q[1]) == 1 for r in v)]
    nodes = {p for p, v in nb.items() if len(v) != 2}
    seen, out = set(), []
    for s in sorted(nodes):
        for q in nb[s]:
            if (s, q) in seen:
                continue
            path, a, c = [s, q], s, q
            seen.add((s, q))
            while c not in nodes:
                nxt = [v for v in nb[c] if v != a]
                if not nxt:
                    break
                a, c = c, nxt[0]
                path.append(c)
                if len(path) > 9000:
                    break
            seen.add((c, path[-2]))
            out.append(path)
    left = pts - {p for w in out for p in w}
    while left:
        s = left.pop()
        path, c = [s], s
        while True:
            nxt = [v for v in nb[c] if v in left]
            if not nxt:
                break
            c = nxt[0]
            left.discard(c)
            path.append(c)
        if len(path) > 12:
            out.append(path)
    return out


def heading(p, at_end, n=14):
    """unit vector pointing out of the line at one of its ends"""
    q = p[-n:] if at_end else p[:n][::-1]
    v = q[-1] - q[0]
    return v / (math.hypot(*v) + 1e-9)


def join(paths, reach=5.0, turn=38):
    """Join ends that meet or nearly meet and go on in one direction; the straightest pairs first."""
    paths = [np.array(p, float) for p in paths]
    limit = math.cos(math.radians(turn))
    for r in (2.5, reach * Q, reach * Q * 1.8):
        ends = [(i, e, p[-1 if e else 0], heading(p, e), len(p)) for i, p in enumerate(paths) for e in (0, 1)]
        P = np.array([e[2] for e in ends])
        pairs = []
        for a, (i, ea, pa, ha, na) in enumerate(ends):
            d = P[a + 1:] - pa
            dist = np.hypot(d[:, 0], d[:, 1])
            for k in np.nonzero(dist <= r)[0]:
                j, eb, pb, hb, nb = ends[a + 1 + k]
                if i == j:
                    continue
                c = -float(ha @ hb)
                if dist[k] > 3:
                    u = d[k] / dist[k]
                    c = min(c, float(ha @ u), float(-hb @ u))
                if c > (limit if r < 3 else .9):
                    pairs.append((c - .02 * dist[k] + .0005 * min(na, nb, 60), i, ea, j, eb))
        used, link = set(), {}
        for c, i, ea, j, eb in sorted(pairs, reverse=True):
            if (i, ea) in used or (j, eb) in used:
                continue
            used |= {(i, ea), (j, eb)}
            link[i, ea], link[j, eb] = (j, eb), (i, ea)
        done, out = set(), []
        for start in sorted(range(len(paths)), key=lambda i: ((i, 0) in link) + ((i, 1) in link)):
            if start in done:
                continue
            i, inn = start, 0 if (start, 0) not in link else 1 if (start, 1) not in link else 0
            whole = []
            while i not in done:
                done.add(i)
                whole.append(paths[i] if inn == 0 else paths[i][::-1])
                nxt = link.get((i, 1 - inn))
                if not nxt:
                    break
                i, inn = nxt
            out.append(np.concatenate(whole))
        paths = out
    return paths


def simplify(p, tol):
    if len(p) < 3:
        return [0, len(p) - 1]
    keep, stack = {0, len(p) - 1}, [(0, len(p) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        d = p[b] - p[a]
        n = math.hypot(*d)
        q = p[a + 1:b] - p[a]
        dist = np.abs(d[0] * q[:, 1] - d[1] * q[:, 0]) / n if n > 1 else np.hypot(q[:, 0], q[:, 1])
        i = int(dist.argmax())
        if dist[i] > tol:
            keep.add(a + 1 + i)
            stack += [(a, a + 1 + i), (a + 1 + i, b)]
    return sorted(keep)


def find(src, cols, rows, row=18, shortest=14):
    """[{pts: [(x, y) in dots], long, dark, wide, sides: colours left and right}], the longest first"""
    im = src.convert("RGB").resize((cols * Q, rows * row * Q), Image.LANCZOS)
    h = response(im)
    b = hysteresis(h, 26, 55)
    b = np.asarray(Image.fromarray((b * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3))) > 0
    # colour borders where no line was drawn, away from the drawn ones
    step = borders(im)
    taken = np.asarray(Image.fromarray((b * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(4 * Q + 1))) > 0
    step = np.where(taken, 0, step)
    s = hysteresis(step, 7, 16)
    sk = thin(b) | thin(s)
    b, h = b | s, np.maximum(h, step * 2.2)
    # how thick the line is: ink in a 7 x 7 box over 7
    thick = np.asarray(Image.fromarray((b * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(3)), float) / 255 * 7
    paths = [p for p in trace(sk) if len(p) > 3 * Q]
    paths = [p for p in join(paths) if len(p) >= shortest * Q * .8]
    rgb = np.asarray(im, float)
    out = []
    for p in paths:
        k = np.array([np.convolve(np.pad(p[:, c], 3, mode="edge"), np.ones(7) / 7, "valid") for c in (1, 0)]).T
        long = float(np.hypot(*np.diff(k[::4], axis=0).T).sum() / Q) if len(k) > 8 else len(k) / Q
        if long < shortest:
            continue
        yi, xi = p[:, 0].astype(int), p[:, 1].astype(int)
        t = np.gradient(k, axis=0)
        n = np.stack([-t[:, 1], t[:, 0]], 1) / (np.hypot(t[:, 0], t[:, 1])[:, None] + 1e-6)
        side = []
        for s in (-1, 1):
            q = np.rint(k + s * 5 * Q * n / 1.6).astype(int)
            side.append(np.median(rgb[np.clip(q[:, 1], 0, rgb.shape[0] - 1), np.clip(q[:, 0], 0, rgb.shape[1] - 1)], 0))
        idx = simplify(k, 1.6 * Q)
        out.append({"pts": [(float(k[i, 0] / Q), float(k[i, 1] / Q)) for i in idx], "path": k / Q, "long": long, "dark": float(np.mean(h[yi, xi])), "wide": float(np.mean(thick[yi, xi])) / Q, "sides": side})
    out.sort(key=lambda d: -d["long"])
    return out
