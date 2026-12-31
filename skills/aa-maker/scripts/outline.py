"""The outlines a picture already has: what is darker than both its sides within a few pixels. For the day no image tool answers.
A picture with crisp drawn outlines comes out as a line drawing that lies on it to the pixel; a soft, glowing or modelled one comes out in bits (`whole` says which)."""
import numpy as np
from PIL import Image, ImageChops, ImageFilter

SIDES = (1000, 1400, 2000, 3000)  # the picture is looked at so large; thin lines want the large ones, in a small or enlarged picture they are thick there and fall out
CUT, NEAR, LEAST = 15, 5, 40  # so much darker than both sides; half the width a line may have; what is shorter in a picture 3000 pixels long is a speck
WHOLE = .55  # share of the ink in lines a fifth of the picture long: ten pictures with crisp outlines have .58 to .91, fifteen soft, glowing or modelled ones .08 to .48


def groove(im):
    """how much darker each pixel is than the picture with its narrow dark places closed, in the channel that shows it most"""
    out = None
    for ch in im.split():
        c = ch
        for f in [ImageFilter.MaxFilter(3)] * NEAR + [ImageFilter.MinFilter(3)] * NEAR:
            c = c.filter(f)
        out = ImageChops.subtract(c, ch) if out is None else ImageChops.lighter(out, ImageChops.subtract(c, ch))
    return np.asarray(out)


def pieces(b):
    """(runs [(row, from, to)], for each run the box and the size of the piece it belongs to [x0, y0, x1, y1, pixels])"""
    up, runs, last = [], [], []

    def root(a):
        while up[a] != a:
            up[a] = up[up[a]]
            a = up[a]
        return a
    for y, row in enumerate(b):
        d = np.flatnonzero(np.diff(np.concatenate(([0], row.view(np.int8), [0]))))
        now, j = [], 0
        for s, e in zip(d[::2].tolist(), d[1::2].tolist()):
            i = len(up)
            up.append(i)
            runs.append((y, s, e))
            now.append((s, e, i))
            while j < len(last) and last[j][1] < s:
                j += 1
            k = j
            while k < len(last) and last[k][0] <= e:
                up[root(last[k][2])] = root(i)
                k += 1
        last = now
    box = {}
    for i, (y, s, e) in enumerate(runs):
        q = box.setdefault(root(i), [s, y, e, y, 0])
        q[0], q[2], q[3], q[4] = min(q[0], s), max(q[2], e), y, q[4] + e - s
    return runs, [box[root(i)] for i in range(len(runs))]


def seen(im, side):
    z = side / max(im.size)
    b = groove(im.resize((round(im.width * z), round(im.height * z)), Image.BICUBIC).filter(ImageFilter.GaussianBlur(1))) > CUT
    out, (runs, box) = np.full(b.shape, 255, np.uint8), pieces(b)
    for (y, s, e), q in zip(runs, box):
        if max(q[2] - q[0], q[3] - q[1]) >= max(12, LEAST * side / 3000):
            out[y, s:e] = 0
    return Image.fromarray(out).resize(im.size, Image.LANCZOS)


def own(im):
    """the outlines of a picture as black lines on white, in its size: at the finest look that still has the lines of the coarser one"""
    im, fat = im.convert("RGB"), ImageFilter.MaxFilter(2 * max(1, round(max(im.size) / 600)) + 1)
    dark = lambda q: q.point(lambda v: 255 * (v < 140))
    now = seen(im, SIDES[0])
    for side in SIDES[1:]:
        fine = seen(im, side)
        old = np.asarray(dark(now)) > 0
        if (old & (np.asarray(dark(fine).filter(fat)) > 0)).sum() < .85 * old.sum():
            break
        now = fine
    return now


def whole(art):
    """share of the ink that stands in lines a fifth of the picture long; 0 for an empty sheet"""
    b = np.asarray(art) < 140
    box = list({id(q): q for q in pieces(b)[1]}.values())
    return sum(q[4] for q in box if max(q[2] - q[0], q[3] - q[1]) >= .2 * max(b.shape)) / max(1, b.sum())
