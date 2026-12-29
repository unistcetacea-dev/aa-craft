"""How a finished text is made: a few shares that hold in nearly all works of the artist, counted on the text alone."""
import json
import re
from collections import Counter

import engine as E

BLANK = " 　"
FILL = set(".:;iｉﾆニ二三=- 　")
MARK = re.compile(r"‘,|'，|｀､|`､|ﾟ｡|,ﾞ|,′|[|│｜l/／＼√ﾔⅥ∨∧ﾉノ(){}〈〉′八]")
CLOSE = re.compile(r"[八人乂从仝公沁込迄匂必癶L└┘┐┌ﾉノ∨V＞＜〈〉〔〕]")
FLAT = re.compile(r"｀丶、|_､-''~|_､ ?''~|｀`～､、|´\^''=‐-|-‐=''\^｀|_､‐\^|''\^~?[｀￣]|￣~\"''|\"''～|〕iト|\)ｈ|rf〔|〕ｈ")


def pieces(ln):
    """[(x, text, True for a gap)]"""
    out, i, x = [], 0, 0
    while i < len(ln):
        g, j = ln[i] in FILL, i
        while j < len(ln) and (ln[j] in FILL) == g:
            j += 1
        out.append((x, ln[i:j], g))
        x += E.width(ln[i:j])
        i = j
    return out


def tone_name(t):
    s = t.replace("　", "").replace(" ", "")
    if re.search("[ﾆニ二三]", s):
        return "black"
    if re.search(r"[:;][iｉ][:;]", s):
        return "dense"
    if re.search(r"\.:\.|:\.:", s):
        return "fine"
    if "::" in s:
        return "hair"
    if re.search(r"[.:] [.:]", t):
        return "sheer"
    return "none"


def runs(rows):
    """lines of one mark with one step: how many of the runs of four rows and more keep their step to the dot"""
    M = [[(E.width(ln[:m.start()]), m.group()) for m in MARK.finditer(ln)] for ln in rows]
    used, good, total, longest = set(), 0, 0, []
    for r, row in enumerate(M):
        for x, g in row:
            if (r, x, g) in used:
                continue
            want = E.RUNS.get(g)
            if not want:
                continue
            q, xs = r, [x]
            used.add((r, x, g))
            while q + 1 < len(M):
                near = [(abs(y - xs[-1] - s), y) for y, h in M[q + 1] if h == g and (q + 1, y, g) not in used for s in want if abs(y - xs[-1] - s) <= 2]
                if not near:
                    break
                q, y = q + 1, min(near)[1]
                xs.append(y)
                used.add((q, y, g))
            if len(xs) >= 4:
                total += 1
                good += len({b - a for a, b in zip(xs, xs[1:])}) == 1
            if len(xs) >= 2:
                longest.append(len(xs))
    return good, total, longest


def rails(rows):
    """[(mark, first row, [x per row])]: runs of three rows and more of one mark with one step"""
    M = [[(E.width(ln[:m.start()]), m.group()) for m in MARK.finditer(ln)] for ln in rows]
    used, out = set(), []
    for r, row in enumerate(M):
        for x, g in row:
            if (r, x, g) in used or g not in E.RUNS:
                continue
            q, xs = r, [x]
            used.add((r, x, g))
            while q + 1 < len(M):
                near = [(abs(y - xs[-1] - s), y) for y, h in M[q + 1] if h == g and (q + 1, y, g) not in used for s in E.RUNS[g] if abs(y - xs[-1] - s) <= 1]
                if not near:
                    break
                q, y = q + 1, min(near)[1]
                xs.append(y)
                used.add((q, y, g))
            if len(xs) >= 3:
                out.append((g, r, xs))
    return out


def stiff(rows):
    """what makes a drawing stiff: long runs of one mark, and neighbours that run beside each other with the same step"""
    L = rails(rows)
    long = sorted((q for q in L if len(q[2]) >= 7), key=lambda q: -len(q[2]))
    beside = []
    for i, (g, r, xs) in enumerate(L):
        for h, s, ys in L[i + 1:]:
            a, b = max(r, s), min(r + len(xs), s + len(ys))
            d = [ys[k - s] - xs[k - r] for k in range(a, b)]
            if b - a >= 4 and max(d) - min(d) <= 2 and 0 < abs(d[0]) < 60:
                beside.append((g, h, a, b - 1, xs[a - r], ys[a - s]))
    out = [f"R{r:02d}-R{r + len(x) - 1:02d} `{g}` from x {x[0]}" for g, r, x in long[:8]]
    pairs = [f"R{a:02d}-R{b:02d} `{g}` x {x} beside `{h}` x {y}" for g, h, a, b, x, y in sorted(beside, key=lambda q: q[2] - q[3])[:8]]
    return out, pairs


def measure(rows):
    rows = [r.rstrip() for r in rows]
    c, toned, wide, marks, close, flat, gaps, dots, area = Counter(), 0, [], 0, 0, 0, 0, 0, 0
    dotted = 0
    for ln in rows:
        P = pieces(ln)
        if not P:
            continue
        ink = [q for q in P if not q[2]]
        if ink:
            area += ink[-1][0] + E.width(ink[-1][1]) - ink[0][0]
        for i, (x, t, g) in enumerate(P):
            w = E.width(t)
            if g and 0 < i < len(P) - 1:
                n = tone_name(t)
                if n != "none":
                    toned += w
                    wide.append(w)
                    c[n] += w
                else:
                    gaps += 1
                    dots += bool(re.search(r"[.:;]", t))
        ms = [m.group() for m in MARK.finditer(ln)]
        marks += len(ms)
        dotted += sum(m in ("‘,", "'，", "｀､", "`､", "ﾟ｡", "′", ",′", ",ﾞ") for m in ms)
        close += len(CLOSE.findall(ln))
        flat += len(FLAT.findall(ln))
    good, total, longest = runs(rows)
    wide.sort()
    longest.sort()
    n = max(1, len(rows))
    held = sum(len(x) for _, _, x in rails(rows))
    return {"marks in runs": 100 * held / max(1, marks), "one step": 100 * good / max(1, total), "long runs a row": total / n, "tone width": wide[len(wide) // 2] if wide else 0, "tone share": 100 * toned / max(1, area),
            "marks per 1000 dots": 1000 * marks / max(1, area), "dotted share": 100 * dotted / max(1, marks), "closing marks a row": close / n, "flat units a row": flat / n,
            "dots in white": 100 * dots / max(1, gaps)}


ADVICE = {"marks in runs": ("", "one mark is repeated over too many rows (points 1 and 2 below): this is what gives a drawing away first"), "one step": ("lines change their step: fewer bend points, a larger loose=", ""), "long runs a row": ("few long even lines: join short lines, let them run on", "many long even lines"),
          "tone width": ("the tone is cut into small pieces: leave out inner lines", "wide empty tone: more parallel lines inside"),
          "tone share": ("little tone", "nearly everything is toned: leave skin, light folds and white gaps blank"),
          "marks per 1000 dots": ("very few lines", "too many lines: leave out inner ones"), "dotted share": ("few dotted marks: soft and leaning lines are dotted in the master's works", "very many dotted marks"),
          "closing marks a row": ("line ends stay open: close tips, corners and hems (`八 人 L ┘ ﾉ 沁`)", "very many corner marks"), "flat units a row": ("few flat units: hems, arches and undersides are drawn with them", "very many flat units"),
          "dots in white": ("", "many width dots in white: slide pieces by a dot or two (`put ~2`)")}


def words(rows, kind):
    """how rich the drawing is in glyphs and in neighbours, and which glyphs of nearly all the master's works it has not got"""
    t = json.loads((E.RES / "words.json").read_text(encoding="utf-8"))[kind]
    same = str.maketrans({"ｌ": "l", "｜": "|", "ｉ": "i", "Λ": "∧"})
    ink = [re.sub("[ 　]", "", r.translate(same)) for r in rows]
    n = len(re.sub("[:.;]", "", "".join(ink))) or 1
    kinds, pairs = len(set("".join(rows).translate(same))), len({q for r in ink for q in zip(r, r[1:])}) / n ** .8
    out = [f"  different glyphs: {kinds} (the master's {t['kinds'][0]} .. {t['kinds'][1]} .. {t['kinds'][2]})", f"  different neighbours: {pairs:.2f} (the master's {t['pairs'][0]:.2f} .. {t['pairs'][1]:.2f} .. {t['pairs'][2]:.2f})"]
    miss = [g for g in t["glyphs"] if g not in "".join(ink)]
    if miss and (kinds < t["kinds"][1] or pairs < t["pairs"][1]):
        out.append("  in three of four of the master's works, not yet in yours: " + " ".join(miss) + "  (they stand at bends, ends and corners of small things: hands, bows, collars, tips. Look at `find`; never strew them)")
    return out


def report(rows, table):
    out = []
    for k, v in measure(rows).items():
        if k == "one step":  # point 7 of the last look counts this better
            continue
        lo, mid, hi = table[k]
        low, high = ADVICE[k]
        note = low if v < lo and low else high if v > hi and high else ""
        out.append(f"  {k}: {v:.1f} (the master's {lo:.1f} .. {mid:.1f} .. {hi:.1f})" + (f"  <- {note}" if note else ""))
    return out


def cups(rows):
    """(row of the chest ornament, dots of black in the seven rows under it, 115 dots to each side), or None"""
    for r, row in enumerate(rows):
        m = re.search("火|[ＹYΥ]⌒[ＹYΥ]", row)
        if m:
            x, n = E.width(row[:m.start()]) + 8, 0
            for s in rows[r + 1:r + 8]:
                n += sum(max(0, min(a + E.width(t), x + 115) - max(a, x - 115)) for a, t, g in pieces(s) if g and tone_name(t) == "black")
            return r, int(n)
    return None
