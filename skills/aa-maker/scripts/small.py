"""Small places: a cuff, the lobe of a frill, a fingertip, the end of a lock. Set by hand and out of memory they come out in the old manner of the boards, `,.-─-､` `ヽ､_` `｀ー-､` `ゝ＿ﾉ`, which stands in none of 400 finished works of the two hands this skill learns from.
Every kind of flat mark counts for itself here (`ー ‐ ─ -` lie at different heights and have different lengths; flat.py takes them for one).
small.json: `pairs`, `triples` = marks side by side that stand in a finished work; `habits` = those that stand in none and came back in our own pictures; `groups` = small groups of three works and more (text, works of the diary, works of the master)."""
import json
import re
from functools import lru_cache

import numpy as np
from PIL import Image, ImageFilter

import engine as E

MARKS = set("_,.､'\"`´｀-‐ー─―ｰ~⌒丶ヽゝ″¨rしく(){}ﾉノﾞ゛>L")
CORE = set(",.､'`´｀-‐ー─ｰ~⌒丶ヽゝしく")  # a group without one of these is a matter of slopes and joints
ALIKE = str.maketrans({"、": "､", "＿": "_", "～": "~", "〝": "″", "〟": "″"})
FEW = 4  # so many strange groups nine of ten finished works do not exceed
MUCH = 3  # one group with so many strange marks side by side in it (`-─､_`: `─､` `-─､` `─､_`): 61 of 21600 groups of finished works, one in ten of those out of memory


@lru_cache(maxsize=None)
def known():
    q = json.loads((E.RES / "small.json").read_text(encoding="utf-8"))
    return {2: set(q["pairs"].split("\n")), 3: set(q["triples"].split("\n"))}, set(q["habits"].split("\n")), [tuple(g) for g in q["groups"]]


def runs(rows):
    """[(row, x, text)]: soft marks that touch, two and more"""
    for r, s in enumerate(rows):
        for m in re.finditer(f"[{re.escape(''.join(MARKS))}、＿～〝〟]{{2,}}", s):
            t = m.group().rstrip(".")
            k = len(t) - len(t.lstrip("."))  # a dot at the end only makes a width
            if len(t) - k > 1:
                yield r, E.width(s[:m.start() + k]), t[k:]


def windows(t, n):
    t = t.translate(ALIKE)
    return [g for i in range(len(t) - n + 1) if set(g := t[i:i + n]) & CORE and len(set(g)) > 1]


@lru_cache(maxsize=None)
def strange(t):
    """(those of the marks side by side that came back in our own pictures and stand in no finished work, those that merely stand in none)"""
    have, habits, _ = known()
    bad = [g for n in (2, 3) for g in windows(t, n) if g not in have[n]]
    return tuple(dict.fromkeys(g for g in bad if g in habits)), tuple(dict.fromkeys(g for g in bad if g not in habits))


@lru_cache(maxsize=None)
def ink(t):
    a = np.array(E.draw([t], 1, E.width(t) + 2).convert("L"))[:E.ROW] < 128
    x = np.flatnonzero(a.any(0))
    return a[:, x[0]:x[-1] + 1]


@lru_cache(maxsize=None)
def blurred(t):
    a = ink(t)
    b = np.zeros((E.ROW + 8, a.shape[1] + 8), np.uint8)
    b[4:-4, 4:-4] = a * 255
    return np.array(Image.fromarray(b).filter(ImageFilter.GaussianBlur(1.6)), float)


def apart(a, b):
    """0 = the ink of two groups lies on each other, 1 = nowhere"""
    a, b = sorted((blurred(a), blurred(b)), key=lambda q: q.shape[1])
    wide = b.shape[1] + 6
    big = np.zeros((b.shape[0], wide))
    big[:, 3:3 + b.shape[1]] = b
    best = 1.0
    for s in range(wide - a.shape[1] + 1):
        c = np.zeros_like(big)
        c[:, s:s + a.shape[1]] = a
        best = min(best, np.abs(big - c).sum() / (a.sum() + b.sum()))
    return best


@lru_cache(maxsize=None)
def instead(t, keep=3, far=.36):
    """what finished works write with ink in the same place: [(text, works of the diary, works of the master)], the nearest first"""
    w, out = ink(t).shape[1], []
    for g, diary, master in known()[2]:
        if abs(E.width(g) - w) <= 12 and abs(ink(g).shape[1] - w) <= 5 and (d := apart(t, g)) <= far:
            out.append((d - .02 * np.log10(diary + master), g, diary, master))
    return [q[1:] for q in sorted(out)[:keep]]


def said(t):
    found = instead(t)
    return ", ".join(f"`{g}` ({d} + {m})" for g, d, m in found) if found else "nothing lies there in one group: it is two strokes, a corner and a line"


def asked(puts):
    """[(name, row, group, habits, others, number of the piece)] of the pieces of a plan, eyes left out"""
    out = []
    for n, p in enumerate(puts):
        if p["name"].lower().startswith("eye"):
            continue
        rows = [p["text"], *(t for _, t in p["more"])]
        out += [(p["name"], p["row"] + k, t, *s, n) for k, _, t in runs(rows) if any(s := strange(t))]
    return out


def refused(puts):
    """the pieces of a plan that are not drawn, (number, one line): every habit, and the merely strange ones when there are more of them than finished works have, or two that are strange through and through"""
    found = asked(puts)
    more = [q for q in found if not q[3]]
    whole = [q for q in more if len(q[4]) >= MUCH]
    return [(at, f"{n} R{r:02d} `{t}`" + (f" ({' '.join(f'`{g}`' for g in h)})" if h else "") + f": {said(t)}") for n, r, t, h, _, at in [q for q in found if q[3]] + (more if len(more) > FEW else whole if len(whole) > 1 else [])]


def count(rows):
    """one line for every text, also when the number is no fault: silence was read as `none`"""
    every = list(runs(rows))
    odd = [t for _, _, t in every if any(strange(t))]
    return f"small groups that stand in none of 400 finished works: {len(odd)} of {len(every)}" + (f" ({' '.join(f'`{t}`' for t in dict.fromkeys(odd[:5]))}{' ..' if len(odd) > 5 else ''})" if odd else "") + f"; a finished work has 0 to {FEW}"


def notes(rows, skip=None):
    """[HABIT] on a text, wherever it comes from"""
    every = [(r, x, t) for r, x, t in runs(rows) if not (skip and skip.search(t))]
    odd = [(r, x, t, *strange(t)) for r, x, t in every if any(strange(t))]
    old = [q for q in odd if q[3]]
    if not old and len(odd) <= FEW:
        return []
    show = old + [q for q in odd if not q[3]]
    return [f"[HABIT] {len(odd)} of {len(every)} small groups stand in none of 400 finished works, {len(old)} of them in the old manner of the boards (a finished work has 0 to {FEW}): "
            + "; ".join(f"R{r:02d} x {x} `{t}` → {said(t)}" for r, x, t, _, _ in show[:14]) + (f"; and {len(show) - 14} more" if len(show) > 14 else "")
            + ". Out of memory, not out of the source: read the line there at ten times, then `T corner` with its strokes (closeup.md 1)"]
