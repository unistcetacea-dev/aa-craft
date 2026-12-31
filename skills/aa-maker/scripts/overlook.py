"""What one overlooks: long lines of the source that nobody drew, pictures whose lines are too soft to be found, characters that break on a board, pairs of characters the master never sets, and the round before beside the new one."""
import json
import math
import re

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

import engine as E

WIDTH_DIFFERS = set("Ty‖ｷｼﾜ")  # another width in MS PGothic; `Y` too, but the master uses it in half of the master's works
NEAR = 8  # dots from a stroke within which a line of the source counts as drawn


def firmness(im, scale):
    """how much of the lines still stands out at a fine radius; .39 and more in a clear drawing, below .36 in a soft, blurred or glowing one"""
    im = im.convert("L").resize((max(1, round(im.width * 3 * scale)), max(1, round(im.height * 3 * scale))), Image.LANCZOS)

    def dark(wide, narrow):
        q = ImageChops.subtract(im.filter(ImageFilter.GaussianBlur(wide)), im.filter(ImageFilter.GaussianBlur(narrow)))
        return sum(q.point(lambda v: min(255, max(0, round((v - 2) * 18)))).histogram()[128:])
    wide = dark(12, 3)
    return dark(3, .8) / wide if wide else 0.0


def undrawn(lines, ink, least=40, skip=()):
    """[(number, dots, [(x, y)])]: stretches of found lines beside which no stroke runs; ink = picture of what is drawn, one pixel a dot, black on white.
    A stroke that only crosses a line does not draw it: a short stretch with ink between two blank ones counts as blank."""
    near = np.array(ink.convert("L").filter(ImageFilter.MinFilter(2 * NEAR + 1))) < 128
    out = []
    for n, ln in enumerate(lines):
        if n in skip:
            continue
        run, best, path = [], [], E.fine(ln["path"]).tolist()
        bare = [0 <= x < near.shape[1] and 0 <= y < near.shape[0] and not near[int(y), int(x)] for x, y in path]
        turns = [k for k in range(1, len(path)) if bare[k] != bare[k - 1]]
        for i, j in zip(turns, turns[1:]):
            if not bare[i] and sum(math.dist(a, b) for a, b in zip(path[i:j], path[i + 1:j])) < 3 * NEAR:
                bare[i:j] = [0 <= x < near.shape[1] and 0 <= y < near.shape[0] for x, y in path[i:j]]
        for (x, y), blank in [*zip(path, bare), ((-1e9, 0), False)]:
            if blank:
                run.append((x, y))
                continue
            if len(run) > len(best):
                best = run
            run = []
        long = sum(math.dist(a, b) for a, b in zip(best, best[1:]))
        if long >= least:
            out.append((n, round(long), best))
    return sorted(out, key=lambda q: -q[1])


def beside(lines, strokes, far=6, least=4):
    """[(dots, first row, last row, x, mark)]: long strokes that run evenly beside a found line, farthest first; + = right of it. lines as `lines.json` has them, strokes = [[(row, x, mark)]].
    A place to look and no fault: of 318 strokes of finished works a quarter stands 3 dots and more beside its line, one in ten 6 and more; a stroke pushed 4 dots aside cannot be told from theirs"""
    at, out = {}, []
    for n, ln in enumerate(lines):
        for x, y in E.fine(ln["path"]):
            at.setdefault(int(y), []).append((n, float(x)))
    for run in strokes:
        run, by = [q for q in run if q[2] in E.NUM], {}
        for r, x, m in run:
            mid, y, close = x + float(E.pen(m)[0].mean()), r * E.ROW + 9, {}
            for n, u in (q for v in range(y - 4, y + 5) for q in at.get(v, ())):
                d = mid - u
                if abs(d) <= 14 and abs(d) < abs(close.get(n, 99)):
                    close[n] = d
            for n, d in close.items():
                by.setdefault(n, []).append(d)
        best = None
        for v in by.values():
            if len(v) >= max(least, .75 * len(run)):
                m = float(np.median(v))
                s = float(np.median(np.abs(np.array(v) - m)))
                best = min(best or (99,), (abs(m) + s, m, s))
        if best and abs(best[1]) >= far and best[2] <= 2.5:
            out.append((round(best[1]), run[0][0], run[-1][0], run[0][1], run[0][2]))
    return sorted(out, key=lambda q: -abs(q[0]))


def breaks(rows):
    """characters and blanks that slide or vanish on a board"""
    out, two = [], [f"R{r:02d}" for r, s in enumerate(rows) if "  " in s.rstrip()]
    first = [f"R{r:02d}" for r, s in enumerate(rows) if s.startswith(" ")]
    if two:
        out.append(f"[FONT] two halfwidth blanks side by side in {', '.join(two[:12])}: a board swallows the second one and the row slides. One fullwidth blank, or another place for a neighbour")
    if first:
        out.append(f"[FONT] {', '.join(first[:12])} begins with a halfwidth blank, which a board drops")
    slash = [f"R{r:02d}" for r, s in enumerate(rows) if "\\" in s]
    if slash:
        out.append(f"[FONT] {', '.join(slash[:12])}: a backslash is the sign of a currency on old boards. `＼`, `ヽ`, `‘,` or `V/` by the slope")
    odd = {}
    for r, s in enumerate(rows):
        for ch in s:
            try:
                ch.encode("cp932")
                bad = ch in WIDTH_DIFFERS
            except UnicodeEncodeError:
                bad = True
            if bad:
                odd.setdefault(ch, []).append(r)
    if odd:
        out.append("[FONT] " + ", ".join(f"`{ch}` R{rs[0]:02d}{' and more' if len(rs) > 1 else ''}" for ch, rs in odd.items()) + ": another width, or no such character, on older boards. Take another one")
    return out


def offered():
    """pairs of neighbours in the pieces that the texts of this skill recommend: whoever follows them is not told that they are strange"""
    out = set()
    for f in sorted((E.RES.parent / "references").glob("*.md")):
        if f.stem == "improving":
            continue
        for t in f.read_text(encoding="utf-8").split("\n"):  # whole lines: a piece with a backtick in it ends the code span too early
            out |= {(a, b) for a, b in zip(t, t[1:]) if not (a.isspace() or b.isspace()) and not (a.isalnum() and b.isalnum() and ord(a) < 128 and ord(b) < 128)}
    return out


def unseen(puts):
    """pairs of neighbours inside your pieces that stand in none of the master's works, in fewer than three of the diary and in none of the texts"""
    known, told = json.loads((E.RES / "pairs.json").read_text(encoding="utf-8")), offered()
    out = []
    for p in puts:
        for k, t in enumerate([p["text"], *(t for _, t in p["more"])]):
            for a, b in zip(t, t[1:]):
                if not a.isspace() and not b.isspace() and b not in known.get(a, "") and (a, b) not in told:
                    out.append(f"`{a}{b}` {p['name']} R{p['row'] + k:02d}")
    return out


def strangers(puts):
    """single characters of your pieces that stand in no work of the master, in fewer than three of the diary and in none of the texts"""
    known = json.loads((E.RES / "pairs.json").read_text(encoding="utf-8"))
    seen = set(known) | set("".join(known.values())) | {c for f in (E.RES.parent / "references").glob("*.md") if f.stem != "improving" for c in f.read_text(encoding="utf-8") if ord(c) > 127 or not c.isalnum()}
    return [f"`{c}` {p['name']} R{p['row'] + k:02d}" for p in puts for k, t in enumerate([p["text"], *(t for _, t in p["more"])]) for c in dict.fromkeys(t) if not c.isspace() and c not in seen]


def touching(pieces):
    """strange neighbours at the seam of two pieces: [(name, [(row, x, text)])] as they stand"""
    at = sorted((r, x, t, name) for name, v in pieces for r, x, t in v if t.strip())
    seams = [{"name": f"{a[3]}+{b[3]}", "row": a[0], "text": a[2].rstrip()[-1] + b[2].lstrip()[0], "more": []} for a, b in zip(at, at[1:]) if a[0] == b[0] and a[3] != b[3] and 0 <= b[1] - a[1] - E.width(a[2]) <= 1 and a[2][-1:].strip() and b[2][:1].strip()]
    return unseen(seams)


def strayed(old, new, boxes=(), slack=3):
    """(gone, come): strokes that are in one of two texts and not in the other, [(row, x, text)], outside the boxes (row, row, x, x) that were to be changed. A stroke moved by `slack` dots is the same one, width dots do not count"""
    def marks(rows):
        out = []
        for r, s in enumerate(rows):
            x = 0
            for c in s:
                if c.strip() and c not in ".:":
                    out.append((r, x, c))
                x += E.char_width(c)
        return out

    def runs(q):
        out = []
        for r, x, c in q:
            if out and out[-1][0] == r and 0 <= x - out[-1][1] - E.width(out[-1][2]) <= 6:
                out[-1][2] += c
            else:
                out.append([r, x, c])
        return [tuple(v) for v in out]

    a, b = marks(old), marks(new)
    left = {}
    for r, x, c in b:
        left.setdefault((r, c), []).append(x)
    gone = []
    for r, x, c in a:
        q = left.get((r, c), [])
        near = min(q, key=lambda v: abs(v - x), default=None)
        if near is not None and abs(near - x) <= slack:
            q.remove(near)
        else:
            gone.append((r, x, c))
    come = sorted((r, x, c) for (r, c), q in left.items() for x in q)
    free = lambda q: runs([v for v in q if not any(p <= v[0] <= s and i <= v[1] + E.char_width(v[2]) / 2 <= j for p, s, i, j in boxes)])
    return free(gone), free(come)


def compare(base, old, new, cols, rows):
    """source | the round before | now, at real size; rows that changed are marked at the edge"""
    pics = [base.convert("RGB").resize((cols, rows * E.ROW))]
    for text in (old, new):
        im = Image.new("RGB", (cols, rows * E.ROW), "white")
        im.paste(E.draw((text + [""] * rows)[:rows], 1).convert("RGB"))
        pics.append(im)
    out = Image.new("RGB", (3 * cols + 24, rows * E.ROW), (200, 200, 200))
    for k, im in enumerate(pics):
        out.paste(im, (k * (cols + 12), 0))
    q = ImageDraw.Draw(out)
    for r in range(rows):
        if (old + [""] * rows)[r].rstrip() != (new + [""] * rows)[r].rstrip():
            q.rectangle((2 * cols + 13, r * E.ROW + 1, 2 * cols + 20, (r + 1) * E.ROW - 2), fill=(220, 0, 0))
    return out
