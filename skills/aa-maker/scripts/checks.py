"""Points 1-7 of the last look, counted on the finished text alone, with the places a missed point can be mended at.

check(rows, pale=False) -> (missed, lines)
rows    the rows of the text
pale    white or very light hair: it has no tone, so the points about lines inside the hair (1, 6) are not counted
missed  numbers of the missed points; four and more = it does not look like the master's hand
lines   one line per point: values, the master's range, and for a missed point up to six places (rows, x of the first row)
"""
import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

import engine as E
import manner as M

UPRIGHT = set("|│｜lｌi!")
FLAT = re.compile(r"[_＿､、,\-‐─―ーｰ=￣⌒~～'\"^´｀`丶ミ＞＜]{2,}|[＿￣─―⌒]")
DOTTED = re.compile(r"[‘',，｀､ﾟ｡`′ ]+")
CLOSING = set("八人乂从仝公沁込迄匂必癶└┘┐┌个介心ﾉ{}〉〈")
CURVED = set("{}┘┌┐└⌒八人公从乂〈〉()ﾉﾚＬL")
FADE = "-=‐"
LIGHT = re.compile(r"^[ 　]*:(?: :){2,}[ 　:]*$")  # yellow cloth, not hair
STRIP = set("|│_√")  # the border of a cape is the same in every row, and rightly
STEPS = json.loads((Path(__file__).resolve().parent.parent / "resources" / "steps.json").read_text(encoding="utf-8"))  # "upper lower" -> the dots at which the master sets the lower mark from the upper one
STROKE = re.compile("|".join(map(re.escape, sorted({m for q in STEPS for m in q.split(" ")}, key=len, reverse=True))))
ENOUGH = 12  # rows, rows of hair, pieces of black: with fewer a share says nothing
PLACES = 6

# measure: (point, lowest, highest, how the value is said, the master's range, the master's range with pale hair)
MEASURES = {
    "beside": (1, None, 8, "{:.0f} pairs of lines side by side", "0-1, seldom over 8", None),
    "long": (1, None, 8, "{:.1f} % of the lines keep mark and step for 5 rows", "0-5, at most 8", None),
    "stamps": (2, None, 9, "{:.0f} runs of 5 rows and more", "2-8, at most 9", "0-6, at most 9"),
    "ya": (2, None, 20, "`ﾔ` {:.1f} of 1000 glyphs", "0-19, at most 20", "0-20"),
    "both": (3, None, 10, "{:.1f} % of the black fades on both sides", "0-3, at most 10", "0-10"),
    "fades": (3, None, 65, "{:.1f} % fades at all", "32-50, at most 65", "49-65"),
    "slits": (4, .8, None, "{:.1f} white slits of 5-14 dots a row", "1.1-4.4, at least 0.8", "1.9-4.6, at least 0.8"),
    "curved": (4, 6.5, None, "{:.1f} % curved and closing glyphs", "7-12, at least 6.5", "8-19, at least 6.5"),
    "small": (4, 5, None, "{:.0f} of the ten kinds of small marks (`ﾊハ` `ト` `く` `厂` `¨` `v` `公介仝从` `「」` `ア7` `│｜`)", "6-9, at least 5", "6-9, at least 5"),
    "stays": (5, None, 2.4, "the outermost mark stays {:.1f} rows", "1.4-2.4", "1.2-2.2, at most 2.4"),
    "wall": (5, None, 6, "hair edge upright for {:.0f} rows", "2-6", None),
    "corner": (5, 2, None, "{:.1f} % curved or closing outermost", "4-15, at least 2", "7-19, at least 2"),
    "alone": (6, 50, None, "{:.1f} % of the strokes stand alone", "53-78, at least 50", None),
    "flat": (6, .5, None, "{:.1f} flat pieces in ten rows", "0.5-2.5", None),
    "bare": (6, None, 12, "{:.0f} % of the gaps between hair lines are wider than 60 dots", "0-8, at most 12", None),
    "even": (7, 88, None, "{:.0f} % of the strokes stand on the master's step to the dot under the stroke above", "90-97, at least 88", "86-96, at least 85"),
    "step": (7, 89, None, "a mark that stands three rows keeps its step in {:.0f} % of them", "94-100, at least 89", "85-99, at least 82"),
}
SMALL = ("ﾊハ", "ト", "くｰー", "厂", "¨", "v", "公介仝从", "｢「」｣", "7ｱア", "│｜")
NAMES = {1: "rails in the hair", 2: "one mark down an edge", 3: "tone as block or bowl", 4: "small hard forms", 5: "outline as geometry", 6: "crown, bundles, bare hair", 7: "uneven steps"}


def split(row):
    """[(x, text, "ink" or the name of the tone)]; the blank beside a fading edge is a piece of its own"""
    out = []
    for x, t, gap in M.pieces(row):
        if not gap:
            out.append((x, t, "ink"))
            continue
        a, b = re.match(r"^([. 　]*　 ?)([-=:ﾆニ].*)$", t), re.match(r"^(.*[-=:ﾆニ])( ?　[. 　]*)$", t)
        for p in a.groups() if a else b.groups() if b else (t,):
            out.append((x, p, "light" if LIGHT.match(p) else M.tone_name(p)))
            x += E.width(p)
    return out


def follow(marks, same=2, one=True):
    """lines through the rows, each [(row, x, mark)]: the next x lies within 20 dots and keeps the step to `same` dots; one = the mark stays too"""
    act, out = [], []
    for r, row in enumerate(marks):
        left, new = list(row), []
        for c in act:
            x = c[-1][1]
            s = x - c[-2][1] if len(c) > 1 else None
            near = [v for v in left if (not one or v[1] == c[-1][2]) and abs(v[0] - x) <= 20 and (s is None or abs(v[0] - x - s) <= same)]
            if near:
                v = min(near, key=lambda v: abs(v[0] - x - (s or 0)))
                left.remove(v)
                new.append(c + [(r, *v)])
            else:
                out.append(c)
        act = new + [[(r, *v)] for v in left]
    return out + act


def uprights(marks):
    """chains of upright marks that stand on the dot, each [(row, x)]"""
    act, out = {}, []
    for r, row in enumerate(marks):
        new = {}
        for x, t in row:
            if set(t) <= UPRIGHT:
                new[x] = max([c for y, c in act.items() if abs(y - x) <= 1], key=len, default=[]) + [(r, x)]
        out += [c for c in act.values() if not any(n[:-1] == c for n in new.values())]
        act = new
    return out + list(act.values())


def stretches(rows, found, least):
    """stretches of at least `least` neighbouring rows of `rows` in which nothing of `found` stands, longest first"""
    out, run = [], []
    for r in rows:
        if run and (r in found or r != run[-1] + 1):
            out.append(run)
            run = []
        if r not in found:
            run.append(r)
    return sorted((q for q in out + [run] if len(q) >= least), key=len, reverse=True)


def group(spots):
    """[(row, x)] of single pieces -> [(first row, last row, x)], those under one another together, longest first"""
    out = []
    for r, x in spots:
        q = next((q for q in out if q[1] == r - 1 and abs(q[3] - x) <= 25), None)
        if q:
            q[1], q[3] = r, x
        else:
            out.append([r, r, x, x])
    return [(a, b, x) for a, b, x, _ in sorted(out, key=lambda q: q[0] - q[1])]


def rows_of(a, b):
    return f"R{a:02d}" if a == b else f"R{a:02d}-R{b:02d}"


def unknown(rows):
    """[(row, x, upper, lower)] of strokes under one another whose step was never counted: no share speaks of them"""
    return [v[:4] for v in joins(rows, True)]


def joins(rows, strange=False, both=False):
    """[(row, x of the upper stroke, upper, lower, dots off the master's step)] of all strokes that stand under one another; strange = those without a counted step instead; both = the x of the lower stroke behind it"""
    line = []
    for row in rows:
        q, x, at = [], 0, 0
        for m in STROKE.finditer(row):
            x += E.width(row[at:m.start()])
            at = m.start()
            p = E.pen(m.group())[0]
            q.append((x, x + p[1], x + p[16], m.group()))
        line.append(q)
    out = []
    for r, (up, low) in enumerate(zip(line, line[1:])):
        near = sorted((abs(b[1] - a[2]) + .3 * abs(b[2] - b[1] - a[2] + a[1]), i, j) for i, a in enumerate(up) for j, b in enumerate(low) if abs(b[1] - a[2]) <= 9)
        done, used = set(), set()
        for _, i, j in near:
            if i in done or j in used:
                continue
            done.add(i)
            used.add(j)
            a, b = up[i], low[j]
            steps = STEPS.get(f"{a[3]} {b[3]}")
            if strange:
                out += [] if steps else [(r, a[0], a[3], b[3], 0)]
            elif steps:
                out.append((r, a[0], a[3], b[3], min((b[0] - a[0] - s for s in steps), key=abs), *([b[0]] if both else [])))
    return out


def slid(joined):
    """{(row, x of the upper stroke)} of joins in which an `l` is pushed aside under an `l` that was pushed aside the same way already. Each of these steps has been counted in finished works, so `joins` finds nothing wrong;
    it is the chain that they do not have: the line is thin, each piece of it stands a little beside the last (Tera). joined = what `joins(rows, both=True)` gives"""
    step = {(r, x): y - x for r, x, a, b, _, y in joined if a == b == "l" and 0 < abs(y - x) < 5}
    above = {(r + 1, x + d): d for (r, x), d in step.items()}
    return {k for k, d in step.items() if above.get(k, 0) * d > 0}


def roofless(rows, last=None, least=28):
    """where a tone stops on white and no mark closes it: (row, x, dots). Hair over a forehead nearly always has a lower edge: in the head rows of 38 works
    three such places are wider than 26 dots. last = the last row that is looked at"""
    n, res = max(map(E.width, rows), default=0) + 1, []
    kinds = []
    for row in rows:
        q = []
        for _, t, gap in M.pieces(row.rstrip()):
            if not gap:
                q += ["mark"] * E.width(t)
            elif M.tone_name(t) == "none":
                q += [""] * E.width(t)
            else:
                a, b, c = re.match("^([ 　]*)(.*?)([ 　]*)$", t).groups()
                q += [v if v == "tone" or E.width(s) < 11 else "" for v, s in (("", a), ("tone", b), ("", c)) for _ in range(E.width(s))]
        kinds.append((q + [""] * n)[:n])
    for r in range(len(rows) - 1 if last is None else min(last + 1, len(rows) - 1)):
        start = None
        for x in range(n):
            bare = kinds[r][x] == "tone" and kinds[r + 1][x] == ""
            if bare and start is None:
                start = x
            if not bare and start is not None:
                if x - start >= least:
                    res.append((r, start, x - start))
                start = None
    return res


TWIN = re.compile(r"‘,|ﾟ｡|｀､|[/／|＼liｉ]")


def twins(rows, least=3):
    """two strokes that run on side by side inside the hair, 5-12 dots apart, for three rows and more: (first row, last row, x). In 36 of 41 works there is
    no such place, in the others one or two, mostly at the outer ends of long hair"""
    pairs = []
    for row in rows:
        marks, tone = [], []
        for x, t, gap in M.pieces(row.rstrip()):
            if gap and M.tone_name(t) == "hair":
                tone.append((x, x + E.width(t)))
            elif not gap and not re.search("[一-龥]", t):
                for k in TWIN.finditer(t):
                    a = x + E.width(t[:k.start()])
                    marks.append((a + _ink(k.group())[0], a + _ink(k.group())[1]))
        pairs.append([(a[0], b[0]) for a, b in zip(marks, marks[1:]) if 5 <= b[0] - a[1] <= 12 and any(u - 14 <= a[0] <= v + 14 for u, v in tone)])
    res, seen = [], set()
    for r, line in enumerate(pairs):
        for pair in line:
            if (r, pair) in seen:
                continue
            q, last = r + 1, pair
            while q < len(pairs):
                on = [p for p in pairs[q] if abs(p[0] - last[0]) <= 20 and abs(p[1] - p[0] - last[1] + last[0]) <= 6]
                if not on:
                    break
                seen.add((q, on[0]))
                q, last = q + 1, on[0]
            if q - r >= least:
                res.append((r, q - 1, pair[0]))
    return res


@lru_cache(maxsize=None)
def _ink(mark):
    im = E.draw([mark], 1, 24).convert("L")
    xs = [x for x in range(24) for y in range(18) if im.getpixel((x, y)) < 128]
    return min(xs), max(xs)


def uneven(rows):
    """[(row, mark, x, step, next step)] of every mark that stands three rows and changes its step, and how many threes there are"""
    import tidy
    return tidy.uneven(rows)


def count(rows):
    """({measure: value, None = cannot be said}, {measure: [place]})"""
    P = [split(r.rstrip()) for r in rows]
    n = max(1, len(P))
    ink = [[(x, t) for x, t, k in q if k == "ink"] for q in P]
    every = Counter("".join(t for q in ink for x, t in q))
    glyphs = max(1, sum(every.values()))
    value, place = {}, {}

    # lines inside the hair
    hair = [r for r, q in enumerate(P) if any(k == "hair" for x, t, k in q)]
    toned = len(hair) >= ENOUGH
    inner = [[q[i][:2] for i in range(1, len(q) - 1) if q[i][2] == "ink" and q[i - 1][2] == q[i + 1][2] == "hair"] for q in P]
    thin = [[v for v in q if len(v[1]) <= 2] for q in inner]
    lines = follow(thin)
    ways = [{r: x for r, x, t in c} for c in follow(thin, 6, False) if len(c) >= 3]
    pairs = []
    for i, a in enumerate(ways):
        for j in range(i + 1, len(ways)):
            shared = [r for r in a if r in ways[j] and abs(a[r] - ways[j][r]) < 70]
            if len(shared) >= 2:
                pairs.append((len(shared), i, j, shared))
    value["beside"] = len(pairs)
    named, place["beside"] = set(), []
    for _, i, j, shared in sorted(pairs, key=lambda q: -q[0]):
        if {i, j} <= named:
            continue
        named |= {i, j}
        x, y = sorted((ways[i][shared[0]], ways[j][shared[0]]))
        place["beside"].append(f"{rows_of(shared[0], shared[-1])} x {x} / {y}")
    by_length = sorted(lines, key=len, reverse=True)
    share = lambda k: 100 * k / max(1, len(lines))
    value["long"] = share(sum(len(c) >= 5 for c in lines)) if toned else None
    place["long"] = [f"{rows_of(c[0][0], c[-1][0])} x {c[0][1]} `{c[0][2]}`" for c in by_length if len(c) >= 5]
    value["alone"] = share(sum(len(c) == 1 for c in lines)) if toned else None
    place["alone"] = [f"{rows_of(c[0][0], c[-1][0])} x {c[0][1]} `{c[0][2]}`" for c in by_length if len(c) >= 3]
    flat = [r for r, q in enumerate(inner) for x, t in q if FLAT.search(t) and not DOTTED.fullmatch(t)]
    value["flat"] = 10 * len(flat) / max(1, len(hair)) if toned else None
    place["flat"] = []
    for q in stretches(hair, set(flat), 5):
        xs = [(x, x + E.width(t)) for r in q for x, t, k in P[r] if k == "hair"]
        place["flat"].append(f"{rows_of(q[0], q[-1])} x {min(xs)[0]}-{max(b for a, b in xs)} no flat piece")

    wide = []
    for r, q in enumerate(P):
        for i, (x, t, k) in enumerate(q):
            if k != "hair" or i and q[i - 1][2] == "hair":
                continue
            wide.append((r, x, E.width(t)))
    broad = [(r, x) for r, x, w in wide if w > 60]
    value["bare"] = 100 * len(broad) / len(wide) if toned and len(wide) > 30 else None
    place["bare"] = [f"{rows_of(a, b)} from x {x}: tone without a line" for a, b, x in sorted(group(broad), key=lambda q: q[0] - q[1])]

    # one mark down an edge; walls `三|`, posts `|-_|` and strips `|_|` count, but are no places to mend
    wall = set()
    for r, q in enumerate(P):
        for i, (x, t, k) in enumerate(q):
            beside = [q[j][1] for j in (i - 1, i + 1) if 0 <= j < len(q)]
            if k == "ink" and (any(b == "-" for b in beside) or i and "三" in q[i - 1][1] or len(t) > 1 and set(t) <= STRIP):
                wall.add((r, x))
    runs = sorted((c for c in follow([[v for v in q if len(v[1]) <= 2] for q in ink], 1) if len(c) >= 5), key=len, reverse=True)
    value["stamps"] = len(runs)
    place["stamps"] = [f"{rows_of(c[0][0], c[-1][0])} x {c[0][1]} `{c[0][2]}`" for c in runs if (c[0][0], c[0][1]) not in wall]
    value["ya"] = 1000 * every["ﾔ"] / glyphs
    place["ya"] = [f"{rows_of(a, b)} x {x} `ﾔ`" for a, b, x in group([(r, x + E.width(t[:t.index("ﾔ")])) for r, q in enumerate(ink) for x, t in q if "ﾔ" in t])]

    # how black fades
    black = [(r, x, t.strip(" 　")) for r, q in enumerate(P) for x, t, k in q if k == "black" and E.width(t) >= 18 and "三" not in t]
    one, both = [(r, x) for r, x, t in black if t[0] in FADE or t[-1] in FADE], [(r, x) for r, x, t in black if t[0] in FADE and t[-1] in FADE]
    for name, spots in (("both", both), ("fades", one)):
        value[name] = 100 * len(spots) / len(black) if len(black) >= ENOUGH else None
        place[name] = [f"{rows_of(a, b)} x {x}" for a, b, x in group(spots)]

    # small forms: white slits, odd glyphs; the same text three times under itself is a stamp
    slits = [r for r, q in enumerate(P) for x, t, k in q[1:-1] if k == "none" and 5 <= E.width(t) < 15]
    drawn = [r for r, q in enumerate(ink) if q]
    enough = len(drawn) >= ENOUGH
    value["slits"] = len(slits) / n if enough else None
    value["curved"] = 100 * sum(every[c] for c in CURVED) / glyphs if enough else None
    text = "".join(rows)
    value["small"] = sum(any(c in text for c in kind) for kind in SMALL) if enough else None
    place["small"] = ["see glyphs.md 3: missing " + " ".join(f"`{kind}`" for kind in SMALL if not any(c in text for c in kind))]
    same = follow([[v for v in q if len(set(v[1])) >= 2] for q in ink], 6)
    stamp = [f"{rows_of(c[0][0], c[-1][0])} x {c[0][1]} `{c[0][2]}` again and again" for c in sorted(same, key=len, reverse=True) if len(c) >= 3 and (c[0][0], c[0][1]) not in wall and not DOTTED.fullmatch(c[0][2])]
    curved = {r for r, q in enumerate(ink) if any(ch in CURVED for x, t in q for ch in t)}
    for name, found, what in (("slits", set(slits), "no slit"), ("curved", curved, "no curved or closing glyph")):
        empty = [f"{rows_of(q[0], q[-1])} x {min(ink[r][0][0] for r in q)}-{max(ink[r][-1][0] for r in q)} {what}" for q in stretches(drawn, found, 3)]
        place[name] = empty[:PLACES - min(3, len(stamp))] + stamp if name == "slits" else stamp[:3] + empty

    # the outline
    kept, last_of, corner, seen = [], [], 0, 0
    for side, word in ((0, "left"), (-1, "right")):
        run = []
        for r, q in enumerate(ink + [[]]):
            x, t = (q[side][0] + (E.width(q[side][1][:-1]) if side else 0), q[side][1][side]) if q else (0, None)
            if t:
                seen += 1
                corner += t in CLOSING
            if run and t != run[0][2]:
                kept.append((run, word))
                run = []
            if t:
                run.append((r, x, t))
    value["stays"] = sum(len(c) for c, _ in kept) / max(1, len(kept)) if enough else None
    value["corner"] = 100 * corner / max(1, seen) if enough else None
    place["stays"] = place["corner"] = [f"{rows_of(c[0][0], c[-1][0])} x {c[0][1]} `{c[0][2]}` {word}" for c, word in sorted(kept, key=lambda q: -len(q[0])) if len(c) >= 4 and (c[0][0], c[0][1]) not in wall]
    border = [[q[i][:2] for i in range(len(q)) if q[i][2] == "ink" and {q[i - 1][2] if i else "none", q[i + 1][2] if i + 1 < len(q) else "none"} == {"hair", "none"}] for q in P]
    edges = sorted(uprights(border), key=len, reverse=True)
    value["wall"] = len(edges[0]) if edges else 0
    place["wall"] = [f"{rows_of(c[0][0], c[-1][0])} x {c[0][1]} hair edge" for c in edges if len(c) >= 5]

    # how evenly the strokes stand under each other
    under = joins(rows)
    value["even"] = 100 * sum(abs(q[4]) <= 1 for q in under) / len(under) if len(under) >= 30 else None
    off = sorted((q for q in under if abs(q[4]) > 1), key=lambda q: (q[2] != q[3], -abs(q[4])))
    place["even"] = [f"R{r + 1:02d} x {x} `{b}` {abs(d)} dots too far {'right' if d > 0 else 'left'} under `{a}`" for r, x, a, b, d in off]
    lost, threes = uneven(rows)
    value["step"] = 100 * (1 - len(lost) / threes) if threes >= 15 else None
    place["step"] = [f"R{r:02d}-{r + 2:02d} x {x} `{m}` steps {a}, {b}" for r, m, x, a, b in sorted(lost, key=lambda q: -abs(q[3] - q[4]))]
    return value, place


def check(rows, pale=False):
    value, place = count(rows)
    missed, lines = [], []
    for point, name in NAMES.items():
        said, spots = [], []
        for k, (p, low, high, text, usual, usual_pale) in MEASURES.items():
            if p != point or value[k] is None or pale and usual_pale is None:
                continue
            if pale and k in ("even", "step"):
                low = {"even": 85, "step": 82}[k]
            said.append(f"{text.format(value[k])} (the master's {usual_pale if pale else usual})")
            if low is not None and (round(value[k]) if k in ("even", "step") else value[k]) < low or high is not None and value[k] > high:
                spots.append(place[k])
        if spots:
            missed.append(point)
        # the measures outside the master's range take turns, so that each of them names a place
        turns = [s[i] for i in range(PLACES) for s in spots if i < len(s)]
        where = "; ".join(list(dict.fromkeys(turns))[:PLACES])
        lines.append(f"{point} {name}: {', '.join(said) or 'not counted'}" + (f"  <- {where or 'everywhere'}" if spots else ""))
    return missed, lines
