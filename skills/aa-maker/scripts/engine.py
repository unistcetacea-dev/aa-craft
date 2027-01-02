"""
The engine of AA Maker: paths and colour areas in, finished rows out.

Who draws decides WHERE a line runs, what is left out, and what the eyes and ornaments are.
The engine decides which glyphs lie on that path, at which step, and moves whole lines by a few dots
until the tone between them comes out without a leftover. Both are solved together, from tables counted
on the artist's finished works (resources/habits.json). x = dots, y = dots, 18 dots a row.
"""
import copy
import json
import math
import re
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

RES = Path(__file__).resolve().parent.parent / "resources"
ROW = 18
FONT = ImageFont.truetype(str(RES / "HeadKasen-Web.ttf"), 16)
HABITS = json.loads((RES / "habits.json").read_text(encoding="utf-8"))
BIG = 1e6
PLAIN = {"hair": r" ?:+ ?", "fine": r" ?(?:\.?(?::\.)+:?) ?", "black": r"[-=]*[ニﾆ]+[-=]*", "sheer": r"[ :]?\.(?: \.)*[ :]?"}
for _c, _p in PLAIN.items():  # half blank gaps were the open end of a tone, no filling
    HABITS["text"][_c] = {w: s for w, v in HABITS["text"][_c].items() if (s := [q for q in v if re.fullmatch(_p, q)])}
# what every kind of mistake costs; tuned until the engine set the artist's own marks on the artist's own paths
SET = {"bare": 3.0, "corner": .6, "turn": 1.6, "joint": .45, "rare": .22, "context": .55, "slope": .045, "dev": 1.4, "power": 1.6, "gap": 1.0, "break": 5.0, "aslant": 40.0, "keep": .12, "calm": 9.0, "first": .15,
       "b_ﾉ": .9, "b_(": 1.2, "b_)": 1.2, "b_{": 1.5, "b_}": 1.5, "b_│": 1.6, "b_八": 9.0, "b_l": .5, "b_Ⅵ": .8, "b_ﾔ": .1, "b_ﾟ｡": .5, "b_√": 0.0, "b_′": 0.0, "b_,′": 0.0, "b_,ﾞ": 0.0, "b_｀､": 0.0, "b_‘,": 0.0, "b_∨": 0.0, "b_∧": 0.0, "touch": .3}
if (RES / "weights.json").exists():
    SET.update(json.loads((RES / "weights.json").read_text(encoding="utf-8")))
SET.setdefault("speck", 0.0)
SET.setdefault("back", 6.0)
SET.setdefault("curve", 0.8)  # how much of the freedom of a line goes into taking the wobbles out of its path
SET.setdefault("strip", 1.0)
SET.setdefault("nostrip", 5.5)
SET.setdefault("fade", 2.0)
SET.setdefault("tie", 3.0)
SET.setdefault("step", 0.6)
SET.setdefault("by_slope", 0.0)  # the mark that belongs to this direction beside this tone
SET.setdefault("by_slope_dense", 2.0)
SET.setdefault("white", .45)  # the same on bare white, and what a mark costs there (`w_`)
for _g, _v in {"√": 0.0, "‘,": .6, "`､": .8, "{": 3.0, "}": 3.0}.items():  # a lone brace in a round outline is a tooth
    SET.setdefault("w_" + _g, _v)
SET.setdefault("bar", 2.5)
SET.setdefault("bar_hair", 7.0)  # in hair, ribbons and sleeves on white: a round lock with `√` in it has a tooth there
SET.setdefault("rungs", 7.0)  # `√|` over `√|`: both bars are closed at the right and stand as rungs; 19 of 362 works of the diary, two open ones under each other 158
SET.setdefault("wave", 4.0)  # `_､＜⌒` on a line that is straight there: Tera has it on an upper swell, or as one whole run on a wavy edge; one row of it in a belt is a step
SET.setdefault("corner_level", 2.0)
SET.setdefault("closing", 9.0)  # there, how badly a closed tip may fit before two edges are left as they are
SET.setdefault("early", 2.5)  # and what a row costs that it takes from the one that stops
SET.setdefault("meet", .5)  # on bare white, a dot of crack between an end and the line it runs into
SET.setdefault("dots_on", 3.0)  # on bare white, one dotted mark more under a dotted one, or `∧` under `∧`: a row or two carry a bend, a whole outline of them looks torn
SET.setdefault("full", 2.0)  # a tone that does not come out at a width
SET.setdefault("share", 0.0)  # pressure towards the share of marks a picture of the master's has: off, since it broke even runs (a leg in `ﾔ ﾔ ﾔ ﾔ`) into steps
SET.setdefault("dots_run", 5.0)  # and each further one in a run: three dotted rows and more are one in four of the diary's on white, long lines there are blocks of solid marks
SET.setdefault("astray", 1.0)  # on white, where the path turns as a whole (`swing`): what each dot costs that a mark lies farther beside the path than `loose` and two more allow. Without it `＼` ran on 16 dots past the bend of a head and came back as six `|`: a box
SET.setdefault("box", 3.0)  # `Page.unbox`: a dot beside the path in a column of `|` where the path turns
SET.setdefault("squeeze", 14.0)  # `＼` under `＼` four dots and more off its step: a slope between two marks is divided into blocks, not squeezed into one of them
SET.setdefault("knee", 10.0)  # in a `taut` line: from one straight mark into another more than 12 dots a row away
SET.setdefault("back_exact", 30.0)  # there a turn back is the form, but one single mark is no turn: `‘, ‘, ＼ ‘,`
SET.setdefault("uneven", 20.0)  # the same mark under itself off its step in such a line
SET.setdefault("exact", 6.0)  # on white, `loose=3` and less: a dot beside the source costs so much more. Arms, legs, a neck keep their swell; without it a belly of 13 dots in nine rows came out as `|||||||||`
SET.setdefault("one_bend", 12.0)  # on white, in a `taut` line: a wobble of the source under this many dots is no bend. The line keeps one sense from end to end and the source gives way
SET.setdefault("slide", 14.0)  # an `l` under an `l` pushed aside, from the second time on in one line: 362 works of the diary have 12 lines with three such steps, ours came out as `l l l l l l` from end to end, thin and crooked (Tera)
SET.setdefault("saw", 5.0)  # on white, each further `√` from the third on: its bar hangs in the paper there, a long edge of them is a saw; beside a tone the bar lies on the tone and the run costs nothing
SET.setdefault("tread", 30.0)  # on white: an upright that goes on as an upright more than six dots aside is a stair, whatever thin `l` it is written with
SET.setdefault("give", 1.8)  # there the marks that make a block (`| ＼ ／ /`) may stand this many times farther beside the source
SET.setdefault("back_cloth", 60.0)  # the price of `＼ | ＼` and `| ＼ |` there, where the form itself does not turn
SET.setdefault("stray", 6.0)  # and no `( ) { } ﾉ` between two blocks: a round mark on a straight edge is a step of a stair
SET.setdefault("back_white", 16.0)  # on white: `＼＼＼ | ＼＼＼`. Of 550 blocks of `＼` in the diary 17 are taken up again after another mark; what is left over goes to the top or the foot
SET.setdefault("never", 4.0)
SET.setdefault("deep", 4.0)
SET.setdefault("kin", 0.6)
SET.setdefault("other", 2.0)
SET.setdefault("off", 1.2)  # a run of one mark that leaves its step by a dot
SET.setdefault("again", 0.8)  # the same flat piece once more
SET.setdefault("seam", 1.2)  # in a flat piece laid anew beside a stroke: a dot by which the ink jumps from one unit to the next. For a line with all its room it is no gain: the piece without a step stopped short of its end
SET.setdefault("torn", 0.7)  # a long flat piece laid anew beside a stroke of another line: a dot of its path without ink. `､丶｀` reads as a line only while the line runs on before it
SET.setdefault("chain", 0.5)  # how much it counts which mark the master sets under which
CHAIN = {a: {b: -math.log(max(p, .002)) for b, p in v.items()} for a, v in json.loads((RES / "chain.json").read_text(encoding="utf-8")).items()}
SHARES = json.loads((RES / "shares.json").read_text(encoding="utf-8"))  # share of the strokes of a picture that each mark has: lower quartile, middle, upper quartile


@lru_cache(maxsize=None)
def char_width(c: str) -> int:
    return int(round(FONT.getlength(c)))


@lru_cache(maxsize=1 << 16)
def width(s: str) -> int:
    return sum(char_width(c) for c in s)


@lru_cache(maxsize=None)
def ink(text: str):
    """(ys, xs) of the ink of a piece, in dots from its left edge and the top of its row."""
    im = Image.new("L", (width(text) + 16, ROW + 2), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = "L"
    x = 0
    for c in text:
        d.text((x + 4, 1), c, fill=255, font=FONT)
        x += char_width(c)
    ys, xs = np.nonzero(np.array(im) > 105)
    return ys, xs - 4


def edge(text):
    """x at half height of the stroke of a two-stroke group that is the edge"""
    ys, xs = ink(text)
    if text not in ("V/", "/∧"):
        return (xs.min() + xs.max()) / 2
    leg = np.array([(xs[ys == y].min() if text == "V/" else xs[ys == y].max(), y) for y in sorted(set(ys.tolist()))], float)
    return leg[:, 0].mean() + {"V/": 6, "/∧": 7}[text] / ROW * (8.5 - leg[:, 1].mean())


@lru_cache(maxsize=None)
def pen(text: str):
    """x of the stroke for each of the 18 heights of a row (straight on beyond its ends), and its first and last height."""
    ys, xs = ink(text)
    if WHITE.on and text == "/,":
        return xs.mean() + 5 / ROW * (np.arange(ROW) - 8.5), 0, ROW - 1
    if WHITE.on and text in ("V/", "/∧"):  # two strokes, but the edge is ONE of them, the leg that falls to the right; the other is its thickness. `＼` before and after it runs on into that leg (＼ over /∧ at 0-2, /∧ over ＼ at 21-25, over | at 19-21)
        return edge(text) + {"V/": 6, "/∧": 7}[text] / ROW * (np.arange(ROW) - 8.5), 0, ROW - 1
    at = {}
    for y in sorted(set(ys.tolist())):
        at[y] = xs[ys == y].mean()
    k = sorted(at)
    v = np.array([at[y] for y in k])
    slope = np.polyfit(k, v, 1)[0] if len(k) > 2 else 0.0
    out = np.interp(range(ROW), k, v)
    for y in range(ROW):
        if y < k[0]:
            out[y] = v[0] + slope * (y - k[0])
        elif y > k[-1]:
            out[y] = v[-1] + slope * (y - k[-1])
    return out, k[0], k[-1]


@lru_cache(maxsize=None)
def ridge(text: str):
    """height of the stroke for every column of a flat glyph (nan = no ink there)."""
    ys, xs = ink(text)
    out = np.full(max(1, width(text)), np.nan)
    for x in range(len(out)):
        if (xs == x).any():
            out[x] = ys[xs == x].mean()
    return out


# --- marks of steep lines -----------------------------------------------------------------------------------------

STEEP = ["|", "/", "／", "＼", "√", "ﾔ", "‘,", "｀､", "ﾟ｡", "∨", "∧", "′", ",′", ",ﾞ", "l", "Ⅵ", "ﾉ", "(", ")", "{", "}", "│", "八", "人"]
ONLY_WHITE = ["`､", "V", "乂", "〈", "〉", "ノ", "V/", "/∧", "/,"]  # marks that a line gets on bare white only, where no tone holds the dotted ones together
STEEP += ONLY_WHITE
DOUBLE = ("/∧", "V/")  # on white the marks for a slope of 5-10 dots a row to the right, between `|` and `＼`: `/∧` when the open side lies at the right (an outline), `V/` when the thing itself does (the edge of a coat that stands open)
TONED = {"｀､", "ﾟ｡", ",′", ",ﾞ", "ﾔ", "│", "∨", "Ⅵ"}  # these stand beside a tone only: on white the diary has them in one stroke of a thousand
CLOSE = {"八": -1.8, "人": -1.6, "ﾉ": -1.4}  # what may end a line that goes on nowhere
CLOSES = {("|", "/"): 0, ("/", "／"): 1.2, ("|", "／"): 1.5, ("＼", "|"): 1.5, ("＼", "l"): 1.9, ("＼", "/"): 1.9, ("√", "/"): 2, ("|", "√"): 2, ("l", "/"): 2}  # on white, what closes two edges in one row: -log of how many of the 358 works have it, `|/` first
RUNS = {"|": {0: 0}, "l": {-2: .9, 2: .9, -3: 1.3, 3: 1.3, 1: .8, -1: .8}, "/": {-8: 0}, "／": {-17: 0, -18: .5},
        "＼": {17: 0, 18: .5}, "√": {-3: 0}, "ﾔ": {3: 0}, "‘,": {6: 0}, "｀､": {11: 0, 12: .3}, "ﾟ｡": {8: 0, 9: .3}, "∨": {7: 0}, "∧": {7: 0},
        "′": {-6: 0, -5: .3}, ",′": {-6: 0}, ",ﾞ": {-5: 0, -6: .3}, "Ⅵ": {6: 0}, "│": {0: 0},
        "`､": {11: 0, 12: .3}, "V/": {6: 0}, "/∧": {7: 0}, "/,": {5: 0}}  # one line, one step. `|` fills its row and only stands: pushed aside row by row it is a flight of stairs (Tera); what leans gently is `l`, white above and below it, or a slanting mark
DOTTED = {"‘,", "｀､", "`､", "ﾟ｡", "′", ",′", ",ﾞ"}
TOPS = {g: math.log(max(1, HABITS["count"].get(g, 1))) for g in STEEP}


USUAL = json.loads((RES / "steps.json").read_text(encoding="utf-8"))  # "upper lower" -> the dots at which the master sets the lower mark from the upper one
STROKE = re.compile("|".join(map(re.escape, sorted({m for q in USUAL for m in q.split(" ")}, key=len, reverse=True))))


PACE = {"|": 0, "l": 0, "│": 0, "{": 0, "}": 0, "/": -8, "／": -17, "＼": 17, "√": -3, "ﾔ": 3, "‘,": 6, "｀､": 11, "ﾟ｡": 8, "∨": 7, "∧": 7, "′": -6, ",′": -6, ",ﾞ": -5, "Ⅵ": 6, "ﾉ": -8, "`､": 11, "V/": 6, "/∧": 7, "/,": 5}  # dots a row at which it is repeated


@lru_cache(maxsize=None)
def lean_of(g):
    """dots a row that a mark leans by itself"""
    p = pen(g)[0]
    return float((p[17] - p[0]) / 17 * ROW)


@lru_cache(maxsize=None)
def strokes_in(text):
    """the strokes of a piece: [(offset, upper end, lower end, mark)]"""
    out = []
    for m in STROKE.finditer(text):
        a, p = width(text[:m.start()]), pen(m.group())[0]
        out.append((a, int(a + p[1]), int(a + p[16]), m.group()))
    return out


@lru_cache(maxsize=None)
def off_step(a, b, dx):
    """how many dots `b` stands off the master's step under `a`; None = the master hardly ever sets them so"""
    s = USUAL.get(f"{a} {b}")
    return min(abs(dx - d) for d in s) if s else None


@lru_cache(maxsize=None)
def joint_table(a: str, b: str):
    t = HABITS["joints"].get(f"{a} {b}")
    if WHITE.on and (t is None or a in ONLY_WHITE or b in ONLY_WHITE) and f"{a} {b}" in WHITE.joints:  # the diary's dots spread more: of a pair the exact table does not know, or knows from toned works only, the steps it takes most
        t = WHITE.joints[f"{a} {b}"]
        t = {d: n for d, n in t.items() if n > 3 and 2 * n >= max(t.values())}
    return {int(d): n for d, n in (t or {}).items()}


@lru_cache(maxsize=None)
def after_total(a: str) -> float:
    return sum(sum(v.values()) for k, v in HABITS["joints"].items() if k.split(" ")[0] == a and k.split(" ")[1] in NUM and (WHITE.on or k.split(" ")[1] not in ONLY_WHITE)) or 1.0


@lru_cache(maxsize=None)
def joint_cost(a: str, b: str, dx: int) -> float:
    """What it costs to set `b` at `dx` dots from `a` in the row below, as one line."""
    if a == b and a in "|│" and dx:
        return SET["aslant"]
    if a == b == "l" and dx:  # as a run it has its price there; here it would begin anew in every row
        return SET["aslant"]
    if WHITE.on and ({a, b} & set("{}")) and ({a, b} & set("|│l")) and abs(dx + pen(b)[0][1] - pen(a)[0][17]) > 3:  # `| { |` as a step from one upright block into the next: once in 489 works; they take `/`, `＼` or `八` in one row
        return SET["aslant"]
    t = joint_table(a, b)
    pa, pb = pen(a)[0], pen(b)[0]
    gap = abs(dx + pb[1] - pa[17])
    if WHITE.on and (a in ONLY_WHITE or b in ONLY_WHITE):  # marks without an exact table: on the diary's step or not at all
        t = [d for d in t if abs(d + pb[1] - pa[17]) < 13]  # `＼` with `､ 13 dots back under it is another line beside it, no joint
        return 3.0 * min(abs(dx - d) for d in t) + 1.0 if t else 14.0
    if t:
        top = max(t.values())
        best = min((SET["joint"] * -math.log(n / top) + 1.3 * abs(dx - d) for d, n in t.items() if abs(d + pb[1] - pa[17]) < 13), default=9.0)
        rare = -math.log((sum(n for d, n in t.items() if abs(d + pb[1] - pa[17]) < 9) + 1) / (after_total(a) + 20))
        off = off_step(a, b, dx)
        real = sum(n for d, n in t.items() if abs(d + pb[1] - pa[17]) < 9)
        return max(min(best, 0.8 * gap + 1.5), SET["step"] * (off or 0)) + SET["rare"] * rare + (0 if real > 3 else SET["never"])  # the master knows both marks, but not one under the other
    return 0.9 * max(0.0, gap - 1) + 2.8 + SET["never"]


def marks_of(c):
    return HABITS["context"].get(c, {})


class WHITE:
    """The tables above were counted on toned works. On bare white nothing holds dotted and toothed marks together, so there the strokes that finished works
    have IN WHITE say which mark lies at which slope, which follows which and which flat pieces exist (`white.json`)."""
    on, slope, chain, joints, units = False, None, None, {}, {}


def on_white(yes, file=None):
    """tables for a drawing without tone (True) or for a toned one"""
    if yes and (WHITE.slope is None or file):
        t = json.loads(Path(file or RES / "white.json").read_text(encoding="utf-8"))
        assert t["marks"] == STEEP
        WHITE.slope, WHITE.joints, WHITE.units = t["slope"], t["joints"], {u: math.log(n) for u, n in t["units"].items()}
        WHITE.chain = {a: {b: CHAIN[a][b] if a in CHAIN and b in CHAIN[a] else -math.log(max(p, .002)) for b, p in v.items()} for a, v in t["chain"].items()}
        WHITE.on = not yes  # the caches are of the table before
    if WHITE.on != bool(yes):
        WHITE.on = bool(yes)
        for f in (pen, lean_of, strokes_in, gap_row, joint_table, after_total, joint_cost, slope_row, context_row, unit_table, unit_ends):
            f.cache_clear()


@lru_cache(maxsize=None)
def bent(left: str, right: str):
    """How much more (+) or less (-) often than elsewhere the artist takes each mark between these two tones."""
    t = marks_of(f"{KIN.get(left, left)} {KIN.get(right, right)}")
    every = {}
    for v in HABITS["context"].values():
        for g, n in v.items():
            every[g] = every.get(g, 0) + n
    total, here = sum(every.values()), sum(t.values())
    out = {}
    for g in STEEP:
        want = every.get(g, 0) / total * here
        out[g] = math.log((t.get(g, 0) + 4.0) / (want + 4.0))
    return out


SLOPES = json.loads((RES / "slopes.json").read_text(encoding="utf-8"))  # which mark the master sets on a line of this direction between these two tones


@lru_cache(maxsize=None)
def slope_row(left: str, right: str, k: int):
    """per mark of STEEP, for the k-th direction of the table; the last place is for pieces that are no marks.
    It chooses among the marks that can run at this slope (‘, or ∨, ﾔ or l); whether a line bends is not its business: an even slope stays one mark."""
    near = {"strokes": "hair", "wood": "black", "floor": "black"}
    r = SLOPES["cost"][f"{near.get(left, left)} {near.get(right, right)}"][k]
    if WHITE.on and left == right == "none":
        out = np.array([v / 100 for v in WHITE.slope[k]] + [0.0])
        step = ROW / math.tan(math.radians(SLOPES["first"] + k * SLOPES["step"]))
        off = np.array([abs(PACE[g] - step) if g in PACE and g not in TONED else 99.0 for g in STEEP] + [99.0])
        out = np.maximum(0, out - out[off <= max(1.6, off.min() + .4)].min())  # what can run at this slope costs nothing, or a line would change its mark with every wobble
        out[-1] = 0
        return out
    out = np.array([r[SLOPES["marks"].index(g)] / 100 if g in SLOPES["marks"] else 7.0 for g in STEEP] + [0.0])
    step = ROW / math.tan(math.radians(SLOPES["first"] + k * SLOPES["step"]))
    off = np.array([abs(PACE[g] - step) if g in PACE and g in SLOPES["marks"] else 99.0 for g in STEEP] + [99.0])
    runs = off <= max(1.6, off.min() + .4)
    out = np.maximum(0, out - out[runs].min())
    out[-1] = 0
    return out


def direction(path, row):
    """which direction of the table a path has in a row: 90 degrees = upright, less = it falls to the right like a backslash"""
    p = path[np.argsort(path[:, 1])]
    y0, y1 = max(p[0, 1], row * ROW - 5), min(p[-1, 1], (row + 1) * ROW + 5)
    dx = np.interp(y1, p[:, 1], p[:, 0]) - np.interp(y0, p[:, 1], p[:, 0])
    angle = 90 - math.degrees(math.atan2(dx, max(1.0, y1 - y0)))
    return int(np.clip(round((angle - SLOPES["first"]) / SLOPES["step"]), 0, len(SLOPES["cost"]["none none"]) - 1))


def context_cost(g: str, left: str, right: str) -> float:
    return -SET["context"] * bent(left, right)[g]


# fills besides the five: which of the five they behave like, and their unit
KIN = {"dense": "hair", "light": "sheer", "strokes": "hair", "wood": "black", "floor": "black"}
UNIT_OF = {"light": ":", "strokes": "/", "wood": "-_", "floor": "三"}


# --- gaps ---------------------------------------------------------------------------------------------------------

def fits(cls: str, w: int, first: bool = False) -> bool:
    """can this width be written at all?"""
    return width(filling(cls, w, first)) == w


@lru_cache(maxsize=None)
def spare(w: int, first: bool = False) -> bool:
    """can a white gap of w dots be written with blanks alone, without a width dot? first = the gap at the start of a row: no halfwidth blank may begin it, so 85 and 117 go inside a row only"""
    return w == 0 or w > 0 and not set(s := blanks(w, first)) - set(" 　") and width(s) == w


def spared(w: int, first: bool = False, reach: int = 9) -> list:
    """the widths near w that need no width dot, the nearest first (w itself is not among them)"""
    return sorted((v for v in range(max(0, w - reach), w + reach + 1) if v != w and spare(v, first)), key=lambda v: (abs(v - w), v))


def filling(cls: str, w: int, first: bool = False, left: str = "", right: str = "") -> str:
    """The text of a gap. A width that cannot be written becomes the nearest one that can; the next gap takes up the difference."""
    for d in (0, 1, -1, 2, -2, 3, -3) if w > 0 else ():
        if w + d > 0:
            s = blanks(w + d, first, left, right) if cls == "none" or first else tone(cls, w + d, left, right)
            if width(s) == w + d:
                return s
    return ""


STRIP = {5: "_", 8: "-", 10: "ﾆ", 13: "-_", 15: "ニ", 18: "ﾆ-", 20: "ﾆﾆ"}  # what a narrow black strip holds between two strokes: 93, 37, 110, 36, 76, 9 and 43 times; no other width, never a `:`


def gap_cost(cls: str, w: int, first: bool = False) -> float:
    if w < 0:
        return 30.0 + 6 * -w
    if w and w < 300 and not fits(cls, w, first):
        return 14.0
    if first:
        t = HABITS["start"]
        return 0.6 * min(4.0, t[w] if w < len(t) else 0.0) + (SET["dots"] if ".:" in blanks(w, True) else 0)
    if w == 0:
        return 0.5
    if cls in ("strokes", "wood", "floor"):
        s = pattern(cls, w)
        return .5 * sum(c not in UNIT_OF[cls] for c in s) if s else 3.0
    if cls == "dense" and w >= 9 and w != 11:
        w -= w % 3
    cls = KIN.get(cls, cls)
    if cls == "black" and w <= 20:
        return SET["strip"] * {5: .8, 8: 1.3, 13: 1.3, 18: 1.8}.get(w, 0) if w in STRIP else SET["nostrip"]
    if cls != "none" and w < 6:
        return {1: 4.0, 2: 4.0, 3: 1.2, 4: 4.0, 5: 1.4}[w]
    t = HABITS["gap"][cls]
    c = t[w] if w < len(t) else t[len(t) - (MOD[cls] * 3) + (w - len(t)) % MOD[cls]]
    c = min(5.0, c)
    if cls == "none" and re.search("[.:]", blanks(w)):  # a width dot is cheap, a line off its step is not: every fourth white gap of the diary holds one, in toned works too
        n = len(re.findall("[.:]", blanks(w)))
        c = SET["speck"] + SET["dots"] * (n - 1) + (6.0 if n > 2 else 0.0)  # `＼...‘,`: three in a row are seen
    if cls == "black" and 10 < w < 15:  # `:: ` and `ﾆ:` look like hair
        c += 3
    if cls in ("hair", "fine") and w > 8 and SET["full"]:  # two in three of the master's come out without a blank
        c += SET["full"] * (0, 2, 1)[w % 3]
    if cls == "black" and SET["fade"]:  # an edge that fades is chosen now and then, both edges hardly ever
        s = tone("black", w)
        c += SET["fade"] * (0, 1, 3)[(s[:1] in "-=") + (s[-1:] in "-=")]
    return c


MOD = {"hair": 3, "fine": 3, "black": 5, "sheer": 8, "none": 11}


SPAN = 900


@lru_cache(maxsize=None)
def gap_row(cls: str, first: bool):
    return np.array([gap_cost(cls, w, first) for w in range(-SPAN, SPAN + 1)])


FOREIGN = 8.0


@lru_cache(maxsize=256)
def context_row(left: str, right: str, weight: float):
    """per mark of STEEP; the last place is for pieces that are no marks"""
    left, right = KIN.get(left, left), KIN.get(right, right)
    if WHITE.on and left == right == "none":  # the table by slope speaks there
        return np.zeros(len(STEEP) + 1)
    out = np.array([context_cost(g, left, right) for g in STEEP] + [0.0])
    known = HABITS["known"].get(f"{left} {right}")
    if known:  # a mark the master never sets between these two tones
        out[[i for i, g in enumerate(STEEP) if g not in known]] += FOREIGN
    if left == right == "hair":  # inside hair a V or a roof is two strands that meet, and `join` sets those
        out[[NUM["∨"], NUM["∧"]]] += FOREIGN
    return out


def blanks(w: int, first: bool = False, left: str = "", right: str = "") -> str:
    """Fullwidth and halfwidth blanks of exactly `w` dots; where these two alone do not make it a `.` or `:`, right before the stroke that follows (`:|` `./` `:＼`: three of four in the diary), not afloat in the white."""
    if w <= 0:
        return ""

    def pure(v):
        for a in range(v // 11 + 1):
            b, rest = divmod(v - 11 * a, 5)
            if not rest and b <= a + (0 if first else 1):
                return a, b
        return None

    def lay(a, b):
        if not b:
            return "　" * a
        s = " " if b == a + 1 else ""
        b2 = b - 1 if s else b
        return s + "　" * (a - b2) + "　 " * b2
    p = pure(w)
    if p:
        return lay(*p)
    for n, dots in ((3, (".", ":")), (6, (".:", ".:"))):
        p = pure(w - n) if w >= n else None
        if w == n or p:
            body = lay(*p) if p else ""
            if first:
                return dots[0] + body
            if right and right[0] in "/／√′ﾉノ_＿￣-‐":
                return body + dots[0]
            if right:
                return body + dots[1]
            if left[-1:] in ("＼", ",", "､"):
                return dots[0] + body
            return (dots[1] if left[-1:] in ("|", "l", "}") else dots[0]) + body
    return "." * (w // 3) if w < 10 else ""


@lru_cache(maxsize=None)
def pattern(cls: str, w: int) -> str:
    """`-_-_-`, `//////`, `-=ﾆ三三ﾆ=-`: the unit repeated, a halfwidth blank at the ends where the width needs it."""
    unit = UNIT_OF[cls]
    ends = (("", ""), ("", "ﾆ"), ("ﾆ", ""), ("", "="), ("=", ""), ("", "ﾆ="), ("ﾆ", "ﾆ"), ("=ﾆ", ""), ("=ﾆ", "ﾆ="), ("", " ")) if cls == "floor" else (("", ""), (" ", ""), (" ", " "), (":", ""), (".", ""))
    for head, tail in ends:
        for n in range(1, w // 4 + 2):
            s = head + (unit * n)[:n] + tail
            if width(s) == w:
                return s
    return ""


# how often the odd halfwidth blank of a tone stands behind the mark at its left, before the mark at its right
BESIDE = ({"|": .31, "/": .32, "＼": .12, "／": .2, ",": .4, "八": .25, "{": .43, "∧": .5, "}": .6, "ﾉ": .9}, {"|": .51, "＼": .43, "‘,": .09, "/": .42, "／": .68, "ﾉ": .55, "八": .89, "√": .88, "￣": .71, "｀": .8, "{": .95})


def tone(cls: str, w: int, left: str = "", right: str = "") -> str:
    """The artist's filling of a gap of `w` dots."""
    if w <= 0:
        return ""
    if cls == "none":
        return blanks(w, False, left, right)
    if cls == "dense" and w >= 9 and w != 11:  # halfwidth marks first, then one `i` after the other becomes `ｉ` from the right until it fits: every width can be written, no blank, no stroke has to give way
        s = (":i" * w)[:w // 3]
        for _ in range(w % 3):
            k = s.rindex("i")
            s = s[:k] + "ｉ" + s[k + 1:]
        return s
    if cls == "dense":
        return "".join(c if c != ":" else ":i"[i % 2] for i, c in enumerate(tone("hair", w, left, right)))
    if cls == "light":
        return tone("sheer", w, left, right).replace(".", ":")
    if cls in UNIT_OF:
        return pattern(cls, w)
    if KIN.get(cls, cls) in ("hair", "fine") and w > 8 and w % 3 == 2:
        dots = "".join(":." [cls == "fine" and i % 2] for i in range(w // 3 - 1))
        a, b = BESIDE[0].get(left[-1:], .3), BESIDE[1].get(right[:2] if right[:2] in STEEP and right[:2] not in ONLY_WHITE else right[:1], .45)
        return dots + " " if b / (a + b) > (w * 7 + sum(map(ord, left[-1:] + right[:1]))) % 10 / 10 else " " + dots
    if cls == "black" and w <= 20 and w != 16:
        return STRIP.get(w, "")
    known = HABITS["text"].get(cls, {}).get(str(w))
    if known and w > 5:
        return known[0]
    if w in (3, 5, 6, 8, 4, 1, 2, 7):
        return {3: ":", 5: " ", 6: "::", 8: "-" if cls == "black" else " :", 4: "ｉ", 7: ":ｉ"}.get(w, "")
    if cls in ("hair", "fine"):
        n, r = divmod(w, 3)
        dots = lambda k: (":" * k) if cls == "hair" else (":." * k)[:k]
        return dots(n) if r == 0 else dots(n - 1) + " " if r == 2 else " " + dots(n - 3) + " " if n > 3 else "ｉ" + dots(n - 1)
    if cls == "black":
        def core(v):
            return "ニ" * (v // 15) if v % 15 == 0 else "ニ" * ((v - 10) // 15) + "ﾆ" if v % 15 == 10 else "ニ" * ((v - 20) // 15) + "ﾆﾆ"
        r = w % 5
        if r == 0:
            return core(w) if w >= 10 else ""
        if r == 3 and w >= 18:
            return core(w - 8) + "-"
        if r == 1:
            return "=-" if w == 16 else core(w - 16) + "=-" if w >= 26 else ":: " if w == 11 else ""
        if r == 4 and w >= 34:
            return "-" + core(w - 24) + "=-"
        if r == 2 and w >= 42:
            return "-=" + core(w - 32) + "=-"
        return "ﾆ:" if w == 13 else ""
    n, r = divmod(w, 8)
    dots = lambda k: " ".join("." * k)
    return {3: dots(n + 1), 0: " " + dots(n), 5: " " + dots(n) + " ", 6: dots(n + 1) + ":", 1: ":" + dots(n) + ":" if n > 1 else ""}.get(r, "")


# --- paths --------------------------------------------------------------------------------------------------------

def fine(points, step=1.0):
    """The polyline, a point every dot."""
    out = [np.array(points[0], float)]
    for a, b in zip(points, points[1:]):
        a, b = np.array(a, float), np.array(b, float)
        n = max(1, int(math.hypot(*(b - a)) / step))
        out += [a + (b - a) * i / n for i in range(1, n + 1)]
    return np.array(out)


def smooth(points):
    """A soft curve through the points (Catmull-Rom), so that a few points are enough for a bend."""
    p = [np.array(q, float) for q in points]
    if len(p) < 3:
        return fine(points)
    p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        n = max(2, int(math.hypot(*(c - b))))
        for k in range(n):
            t = k / n
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [p[-2]])


def snap(path, edge, reach=6, stiff=0.35):
    """Move a drawn path onto the nearest strong edge of the source, sideways only and without jumps. `edge` = strength per dot, 0..1."""
    n = len(path)
    idx = np.arange(0, n, 3)
    if idx[-1] != n - 1:
        idx = np.append(idx, n - 1)
    p = path[idx]
    t = np.gradient(p, axis=0)
    ln = np.hypot(t[:, 0], t[:, 1]) + 1e-6
    normal = np.stack([-t[:, 1] / ln, t[:, 0] / ln], 1)
    off = np.arange(-reach, reach + 1)
    q = p[:, None, :] + off[None, :, None] * normal[:, None, :]
    xi, yi = np.rint(q[..., 0]).astype(int), np.rint(q[..., 1]).astype(int)
    ok = (xi >= 0) & (xi < edge.shape[1]) & (yi >= 0) & (yi < edge.shape[0])
    e = np.where(ok, edge[np.clip(yi, 0, edge.shape[0] - 1), np.clip(xi, 0, edge.shape[1] - 1)], 0.0)
    cost = (1 - e) + 0.03 * np.abs(off)[None, :]
    trans = stiff * np.abs(off[:, None] - off[None, :])
    acc, back = cost[0].copy(), []
    for i in range(1, len(p)):
        m = acc[:, None] + trans
        b = m.argmin(0)
        back.append(b)
        acc = m[b, np.arange(len(off))] + cost[i]
    k = int(acc.argmin())
    o = [k]
    for b in reversed(back):
        k = int(b[k])
        o.append(k)
    o = off[np.array(o[::-1])]
    o = np.convolve(np.pad(o, 2, mode="edge"), np.ones(5) / 5, "valid")
    return fine(p + o[:, None] * normal), float(np.mean(e[np.arange(len(p)), np.clip(np.rint(o).astype(int) + reach, 0, len(off) - 1)]))


def signed(y, sign):
    """The curve through the ends of `y` that lies closest to `y` and bends at every inner place only the way `sign` says (+1, -1)."""
    n = len(y) - 1
    t = np.arange(n + 1)
    chord = y[0] + (y[-1] - y[0]) * t / n
    k = np.arange(1, n)
    tent = -np.minimum(t[None, :] * (n - k)[:, None], k[:, None] * (n - t)[None, :]) / n  # second difference 1 at place k, zero at both ends
    a = tent * np.asarray(sign, float)[:, None]
    g, b, c = a @ a.T, a @ (y - chord), np.zeros(n - 1)
    for _ in range(60):
        old = c.copy()
        for i in range(n - 1):
            c[i] = max(0.0, c[i] + (b[i] - g[i] @ c) / g[i, i])
        if np.abs(c - old).max() < 1e-3:
            break
    return chord + c @ a


def one_way(y, tol):
    """`y` = the place of a line at every row border. Its slope may go up and down with the wobbles of the source; here it changes in ONE direction
    and turns back only where the line really swings the other way, by more than `tol` dots. -> (new places, inner places where the sense of the bend changes)"""
    n = len(y) - 1
    if n < 2:
        return y, []
    soft = np.convolve(np.pad(np.diff(y, 2), 1, mode="edge"), [.25, .5, .25], "valid")
    cross = [i for i in range(1, len(soft)) if soft[i - 1] * soft[i] < 0]
    best = None
    for many in range(0, 5):
        for cut in combinations(cross, many):
            for first in (1, -1):
                sign, now = [], first
                for i in range(n - 1):
                    if i in cut:
                        now = -now
                    sign.append(now)
                z = signed(y, sign)
                far = np.abs(z - y).max()
                if best is None or far < best[0]:
                    best = far, z, [c + 1 for c in cut]
        if best[0] <= tol or many >= len(cross):
            break
    return best[1], best[2]


def one_lean(path, least=5):
    """Does this line of five rows and more lean to ONE side from its beginning to its end? Only then can it be `taut`."""
    down = path if path[-1, 1] >= path[0, 1] else path[::-1]
    v = np.maximum.accumulate(down[:, 1])
    if np.ptp(v) < least * ROW or (v - down[:, 1]).max() > 3:
        return False
    v = v + np.arange(len(v)) * 1e-6
    step = np.diff(np.interp(np.arange(v[0], v[-1] + 1, ROW), v, down[:, 0]))
    return bool(abs(step.sum()) >= 2 * len(step) and (step.min() >= -2 or step.max() <= 2))


def curve(path, tol=2.5):
    """A drawn path without the small wobbles: between two real turns its slope changes in one direction only, a little in every row, which is what makes a curve
    of it and not a zigzag. Its ends, its flat stretches and its real corners stay. -> (path, rows in which the line begins to bend the other way)"""
    y = path[:, 1]
    if len(path) < 4 or np.ptp(y) < 2.2 * ROW:
        return path, set()
    down = path if y[-1] >= y[0] else path[::-1]
    v = np.maximum.accumulate(down[:, 1])
    if (v - down[:, 1]).max() > 3:  # turns back upwards: not one line from top to bottom
        return path, set()
    v = v + np.arange(len(v)) * 1e-6
    first, last = math.ceil(v[0] / ROW), math.floor(v[-1] / ROW)
    at = np.unique(np.concatenate([[v[0]] if first * ROW - v[0] > 5 else [], np.arange(first, last + 1) * ROW, [v[-1]] if v[-1] - last * ROW > 5 else []]))
    if len(at) < 4:
        return path, set()
    x = np.interp(at, v, down[:, 0])
    step = np.diff(x) / np.maximum(.25, np.diff(at) / ROW)
    move, turns, i = np.zeros(len(at)), set(), 0
    while i < len(step):
        j = i
        while j < len(step) and abs(step[j]) <= 24:
            j += 1
        if j - i >= 3:
            z, back = one_way(x[i:j + 1], tol)
            move[i:j + 1] = z - x[i:j + 1]
            turns |= {int(at[i + b] // ROW) for b in back}
        i = max(j, i + 1)
    out = down.copy()
    out[:, 0] += np.interp(v, at, move)
    return (out if down is path else out[::-1]), turns


def edges(im: Image.Image):
    """Strength of the lines and colour borders of a framed picture (one pixel a dot), 0..1."""
    top = None
    for ch in im.convert("RGB").filter(ImageFilter.GaussianBlur(.6)).split():
        g = ImageChops.subtract(ch.filter(ImageFilter.MaxFilter(3)), ch.filter(ImageFilter.MinFilter(3)))
        top = g if top is None else ImageChops.lighter(top, g)
    a = np.array(top, float)
    return np.clip(a / 90, 0, 1)


def portions(path):
    """The path cut at the row borders: [(row, points in order along the line)]. Tiny ends are dropped."""
    rows = np.floor(path[:, 1] / ROW).astype(int)
    out, i = [], 0
    while i < len(path):
        j = i
        while j + 1 < len(path) and rows[j + 1] == rows[i]:
            j += 1
        out.append((int(rows[i]), path[i:j + 1]))
        i = j + 1
    keep = []
    for k, (r, q) in enumerate(out):
        dy, dx = np.ptp(q[:, 1]), np.ptp(q[:, 0])
        end = k in (0, len(out) - 1)
        if len(out) > 1 and (dy < (8 if end else 3) and dx < (9 if end else 4)):
            continue
        keep.append((r, q))
    return keep


# --- candidates for one row of a line -----------------------------------------------------------------------------

FLAT = [c for c in "_＿､、,-‐─―ｰ=￣⌒~～'\"^´｀`丶ヽ＼／"]


@lru_cache(maxsize=None)
def flat_cost(a: str, b: str) -> float:
    t = HABITS["flat"].get(a, {})
    return min(5.0, -math.log((t.get(b, 0) + .5) / (sum(t.values()) + 10)))


UNITS = {s: math.log(n) for s, n in HABITS["units"].items()}
ARCH = 3.0  # what a finished arch is worth where the line bulges its way within the row, and what it costs on any other line


@lru_cache(maxsize=None)
def arch(u):
    """+1: `u` is a whole top (`''"~~"''` at the head of the row, `-‐━‐-` in the middle, `_,,..､､､､､､..,,_` at the foot), -1: a whole bottom (`´^''冖''^｀`), 0: neither"""
    return -1 if re.fullmatch(r"´\^''.*''\^｀", u) else 1 if re.fullmatch(r"''\"[ﾟ~￣]+\"''|_,,\.\.､+\.\.,,_|-‐[━…‥・]+‐-", u) else 0


UNIT, PRIOR, HEIGHT, BARE, HOLE = 4.35, .29, .066, .37, .146  # one more unit, how much a common one is worth, a dot of height off, ink beside the path, path without ink


LEVEL = {"￣": 1, "―": 8, "＿": 16}  # a long level line in finished works is one mark over and over (127, 51 and 69 works of the diary), never put together
LONG_LEVEL, FLAT_ENOUGH = 60, 3.0  # dots


def level(want):
    """the height of the one mark that carries a long level stretch, or None: between two of the three heights the line moves, by 4 dots at most"""
    n = len(want)
    if want.max() - want.min() > FLAT_ENOUGH or abs((want[:max(1, n // 8)].mean() + want[-max(1, n // 8):].mean()) / 2 - want[n // 2 - n // 16:n // 2 + n // 16 + 1].mean()) >= 1.5:
        return None  # it leans, or it is a low arch
    return min(LEVEL.values(), key=lambda h: abs(h - want.mean()))


def flat_pieces(q, keep=14, reach=5, at=None, seam=0.0):
    """Pieces along a shallow stretch inside one row, put together from the artist's own units (`_､-''~`, `｀丶、` ...): [(text, x, cost)]."""
    if q[0, 0] > q[-1, 0]:
        q = q[::-1]
    x0, x1 = int(round(q[:, 0].min())), int(round(q[:, 0].max()))
    n = x1 - x0 + 1
    want = np.full(n, np.nan)
    for x, y in q:
        i = int(round(x)) - x0
        want[i] = y % ROW if np.isnan(want[i]) else (want[i] + y % ROW) / 2
    ok = ~np.isnan(want)
    want = np.interp(np.arange(n), np.nonzero(ok)[0], want[ok])
    h = at if at is not None else level(want) if n >= LONG_LEVEL else None  # at: the stretch is the rest of a longer one, whose height is settled
    if h is not None:
        want = np.full(n, float(h))
    names, W, R, inkm, first, last, prior = unit_table()
    big = R.shape[1]
    lo, hi = -14, n + reach  # a glyph may have white at its side, so the text can begin before the path
    path = np.concatenate([np.full(-lo, np.nan), want, np.full(big + reach + 2, np.nan)])
    cost = np.empty((hi - lo, len(names)))
    for i in range(hi - lo):
        part = path[i:i + big]
        out_side = np.isnan(part)
        d = np.abs(R - part)
        d[np.isnan(d)] = 0
        cost[i] = HEIGHT * np.minimum(d, 9).sum(1) + BARE * (inkm & out_side).sum(1) + HOLE * (~inkm & ~out_side & WITHIN[big](W)).sum(1)
    cost += UNIT - PRIOR * prior
    if WHITE.on:
        m = max(2, n // 8)
        rise = (want[:m].mean() + want[-m:].mean()) / 2 - want[n // 2 - m // 2:n // 2 + m // 2 + 1].mean()
        even = abs(want[:m].mean() - want[-m:].mean()) < 4
        way = 0 if abs(rise) < 1.5 or not even else 1 if rise > 0 else -1
        cost += np.array([0.0 if not arch(u) else -ARCH if arch(u) == way and w > .7 * n else ARCH for u, w in zip(names, W)])  # one top, not two beside each other
    s_at = np.arange(lo, hi)
    late = s_at[:, None] + last[None, :]
    cost[(late > n + reach) | (s_at[:, None] + first[None, :] < -reach)] = BIG
    head = BARE * np.maximum(0, s_at[:, None] + first[None, :])  # path left bare before the first ink
    tail = BARE * np.maximum(0, n - 1 - late)
    state, done = {s: [(0.0, "", s)] for s in range(lo, reach + 1)}, []
    into, out_of = unit_ends()
    climbs = [np.ptp(y) if len(y := path[max(0, i - 4):i + 5][~np.isnan(path[max(0, i - 4):i + 5])]) else 0.0 for i in range(hi - lo)]

    def leaps(last, i):
        """dots by which the ink jumps from the character `last` into every unit set behind it, more than the path climbs there"""
        return np.maximum(0.0, np.abs(into - out_of[last]) - climbs[i] - 3)
    for s in range(lo, hi):
        if s not in state:
            continue
        i = s - lo
        for c, txt, st in sorted(state.pop(s))[:3]:
            v = c + cost[i] + (head[i] if not txt else seam * leaps(txt[-1:], i))
            fin = v + tail[i]
            for u in np.argsort(fin)[:6]:
                if fin[u] < BIG / 2:
                    done.append((float(fin[u]), txt + names[u], st))
            per = v + BARE * .8 * np.maximum(0, n - s - W)
            for u in np.argsort(per)[:12]:
                e = s + int(W[u])
                if v[u] < BIG / 2 and e < n - 2 and len(txt) < 24:
                    state.setdefault(e, []).append((float(v[u]), txt + names[u], st))
    import flat  # here, for flat.py itself needs this module
    falls = want[-max(2, n // 6):].mean() - want[:max(2, n // 6)].mean()

    def against(txt):
        """+ dear: a piece that rises where the line falls (`､丶｀` on a falling one): each of its marks lies near the path, the whole leans the other way"""
        if abs(falls) < 6 or not txt.strip():
            return 0.0
        h = flat.shape(txt)[0]
        return 6.0 if (h[-1] - h[0]) * falls < -6 * abs(falls) else 0.0
    done = sorted((c + flat.STRANGE * flat.strange(txt) + against(txt), txt, st) for c, txt, st in done if not flat.NEVER.search(txt))
    if h == LEVEL["―"]:  # the table of units has the master's `─`, of the same width; the long line of the diary is `―`
        done = [(c, txt.replace("─", "―"), st) for c, txt, st in done]
    out, seen = [], set()
    for c, txt, st in done:
        if (st, width(txt)) in seen or (txt, st) in seen:
            continue
        seen |= {(st, width(txt)), (txt, st)}
        out.append((txt, x0 + st, c))
        if len(out) >= keep or c > done[0][0] + 5:
            break
    return out


# pieces that turn from upright to flat: the line runs through them from one height to another, not through the middle of their ink
BENDS = {"〕iト": (1, 11), "〕ｈ": (1, 10), ")ｈ": (2, 11), "〕i": (1, 7), "rf〔": (11, 1), "ｨi〔": (12, 1), "ィi〔": (12, 1)}


def shape(u):
    for core, (y0, y1) in BENDS.items():
        k = u.find(core)
        if k >= 0:
            return np.concatenate([ridge(c) for c in u[:k]] + [np.linspace(y0, y1, width(core))] + [ridge(c) for c in u[k + len(core):]])
    return np.concatenate([ridge(c) for c in u])


class WITHIN:
    """columns that belong to a unit, by its width"""
    memo = {}

    def __class_getitem__(cls, big):
        return lambda w: cls.memo.setdefault(big, np.arange(big)[None, :] < w[:, None])


@lru_cache(maxsize=1)
def unit_ends():
    """(height at which the ink of every unit begins, {character: height at which its ink ends})"""
    ends = lambda v, k: (w[k] if len(w := v[~np.isnan(v)]) else np.nan)
    names = unit_table()[0]
    return np.nan_to_num(np.array([ends(shape(u), 0) for u in names]), nan=8.0), {c: float(np.nan_to_num(ends(ridge(c), -1), nan=8.0)) for c in {u[-1] for u in names}}


@lru_cache(maxsize=1)
def unit_table():
    """names, widths, ink height per column (padded), where there is ink, first and last ink column, log of how often"""
    units = WHITE.units if WHITE.on else UNITS
    names = list(units)
    r = [shape(u) for u in names]
    big = max(len(v) for v in r)
    table = np.full((len(names), big), np.nan)
    for i, v in enumerate(r):
        table[i, :len(v)] = v
    has = ~np.isnan(table)
    return names, np.array([len(v) for v in r]), table, has, has.argmax(1), big - 1 - has[:, ::-1].argmax(1), np.array([units[u] for u in names])


def leans(rows):
    """dots a row of a path, row by row"""
    return np.clip(np.array([(q[-1, 0] - q[0, 0]) / max(3.0, abs(q[-1, 1] - q[0, 1])) * ROW * (1 if q[-1, 1] >= q[0, 1] else -1) for _, q in rows]), -26, 26)


def swing(rows, reach=3):
    """for every row, 0-1: does the path turn as a whole here, over seven rows? A cape that hangs, flares and hangs turns by 4-6 dots a row and may be laid in blocks beside its path; the side of a head turns by 10 and more, there a block is a corner."""
    v = leans(rows)
    return np.array([min(1.0, max(0.0, (np.ptp(v[max(0, i - reach):i + reach + 1]) - 6) / 4)) for i in range(len(v))])


def roundness(rows):
    """for every row of a path, 0-1: how much its slope changes there. A straight line keeps one mark; on a round one every row takes the mark that has its slope."""
    lean = leans(rows)
    out = np.zeros(len(lean))
    for i in range(len(lean)):
        a, b = max(0, i - 1), min(len(lean) - 1, i + 1)
        if b > a:
            out[i] = min(1.0, max(0.0, (abs(lean[b] - lean[a]) / (b - a) - 1.5) / 2.5))
    return out


def steep_pieces(q, loose, allow, bias, near=None, bent=0.0, calm=False, exact=False, round_=0.0):
    """Marks for one row of a steep line: [(text, x, cost)]. bent = roundness of the path in this row, round_ = swing around it"""
    near = near or (20 if calm else 24 if WHITE.on else 12)
    loose = max(2.5, loose - 2.0 * bent)
    ys = np.clip((q[:, 1] % ROW).astype(int), 0, ROW - 1)
    lean = (q[-1, 0] - q[0, 0]) / max(3.0, abs(q[-1, 1] - q[0, 1])) * ROW * (1 if q[-1, 1] >= q[0, 1] else -1)
    off = np.arange(-near, near + 1)
    out = []
    for g in allow:
        p, _, _ = pen(g)
        own = (p[17] - p[0]) / 17 * ROW
        d = q[:, 0] - p[ys]
        x = int(round(float(d.mean()))) + off
        dev = np.abs(d[:, None] - x[None, :]).mean(0)
        against = SET["against"] if own * lean < 0 and abs(own - lean) > 9 else 0.0  # a mark that leans the other way
        c = against + (SET["stray"] if (calm or exact) and g in "(){}ﾉ" else 0.0) + (SET["exact"] if exact else SET["dev"]) * (np.maximum(0.0, dev - .7) / (loose * (SET["give"] if calm and g in "|＼／/" else 1))) ** SET["power"] + (SET["astray"] * round_ * np.maximum(0.0, dev - loose - 2) if WHITE.on and not (calm or exact) else 0.0) + (SET["slope"] + SET["round"] * bent) * max(0.0, abs(own - lean) - 2) + (SET["leg"] * bent if g in ("∨", "∧") else 0.0) + bias.get(g, SET.get("w_" + g, 6.0 if g in TONED else SET.get("b_" + g, 0.0)) if WHITE.on else SET.get("b_" + g, 0.0))
        out += [(g, int(v), float(w)) for v, w in zip(x, c) if w < 9]
    out.sort(key=lambda t: t[2])
    return out[:120] + ([t for t in out[120:] if t[0] in "|＼／/"] if WHITE.on else [])  # on white a slope between two marks is two blocks of them, and at their bend they lie far beside the path


# the edge of black cloth without a stroke: the tone itself steps down, `ﾆﾆ-_` twelve dots a row, `ﾆﾆ- _` twenty-two
FOLD = ("=-", "-=", "ﾆ=-", "-=ﾆ")  # black that grows light on one side of a fold or towards an open end: the tone goes on beyond it
LADDER = {"-_": 12, "- _": 22, "_-": -12, "_ -": -22}


def ladder_pieces(q):
    down = q[q[:, 1].argmax()]
    up = q[q[:, 1].argmin()]
    right = down[0] > up[0]
    out = []
    for g in ("-_", "- _") if right else ("_-", "_ -"):
        want = round(down[0] - (width(g) if right else 0))
        out += [(g, want + d, .35 * abs(d)) for d in range(-7, 8)]
    return out


STEP = {g: list(v.items()) for g, v in RUNS.items()}
NUM = {g: i for i, g in enumerate(STEEP)}
REACH = 80
ALSO = {"|": ["|", "l", "│"], "/": ["/", "′"], "‘,": ["‘,", "ﾟ｡", "∨", "∧"], "｀､": ["｀､", "ﾟ｡"], "＼": ["＼", "｀､"], "∨": ["∨", "∧", "‘,"], "∧": ["∧", "∨"], "√": ["√", "′"]}  # marks that may stand for one another


def joint_grid():
    """joint costs of all pairs of marks at every offset, for the weights that hold now"""
    key = (WHITE.on, *(SET[k] for k in ("turn", "joint", "rare", "break", "step", "chain", "never", "dots_on", "squeeze", "tread")))
    chain = WHITE.chain if WHITE.on else CHAIN
    if joint_grid.key != key:
        joint_cost.cache_clear()
        g = np.full((len(STEEP), len(STEEP), 2 * REACH + 1), 40.0)
        now = [(a, i) for a, i in NUM.items() if WHITE.on or a not in ONLY_WHITE]
        for a, i in now:
            for b, j in now:
                for d in range(-45, 46):
                    v = joint_cost(a, b, d)
                    g[i, j, d + REACH] = (SET["tread"] if WHITE.on and a in "|l│" and b in "|l│" and abs(d) > 6 else 0) + (6.0 if a == b and a in ONLY_WHITE and a not in RUNS else 0) + (SET["dots_on"] if WHITE.on and (a in DOTTED and b in DOTTED or a == b == "∧") else 5.0 if WHITE.on and (a == "∧" and b in DOTTED or b == "∧" and a in DOTTED) else 0) + SET["chain"] * chain[a][b] + (SET["break"] + abs(v) + (SET["squeeze"] if WHITE.on and a in "＼／/" and min(abs(d - s) for s in RUNS[a]) > 3 else 0) if a == b and a in RUNS else SET["turn"] + min(14.0, v))
        joint_grid.key, joint_grid.value = key, g
    return joint_grid.value


joint_grid.key = joint_grid.value = None


# corners: a flat stretch that turns into a steep one is closed by ONE character that has both, `-─┐`, `厂￣`, `└-‐`; a line that points sideways by `＞ ＜`.
# where the character is open towards the next row: (x at its lower end, x at its upper end); bar = height of its flat part
CORNER = {"┐": (7, None, 8), "7": (2, None, 4), "¬": (8, None, 7), "￢": (13, None, 6), "┌": (7, None, 8), "厂": (0, None, 1), "r": (1, None, 8), "「": (2, None, 1), "｢": (1, None, 1),
          "┘": (None, 7, 8), "｣": (None, 4, 15), "└": (None, 7, 8), "L": (None, 1, 14), "＞": (2, 2, None), "〉": (0, 0, None), "＜": (12, 12, None), "〈": (6, 6, None), "<": (5, 5, None), "く": (7, 6, None)}
AT = {("R", 1): "┐7¬￢", ("L", 1): "┌厂r「｢", ("R", -1): "┘｣", ("L", -1): "└L"}
POINT = {1: {"＞": (2.2, 13), "〉": (.45, 3)}, -1: {"＜": (2.2, 1), "く": (1.1, 0), "〈": (.45, 3)}}  # slope of its two legs (dots sideways for one down), x of its point


def corner_pieces(q, ends):
    """q = the flat stretch of one row; ends = {"R": 1, "L": -1}: at its right end it turns into a steep line going down, at its left into one going up: [(text, x, cost)]"""
    if q[0, 0] > q[-1, 0]:
        q = q[::-1]
    inner = q[(q[:, 0] > q[0, 0] + 3) & (q[:, 0] < q[-1, 0] - 3)]  # without the uprights that stand in this row
    at = level(inner[:, 1] % ROW) if np.ptp(q[:, 0]) + 1 >= LONG_LEVEL else None

    def marks(side, way):
        tx = q[:, 0].max() if side == "R" else q[:, 0].min()
        hy = float(np.median(q[np.abs(q[:, 0] - tx) <= 9, 1])) % ROW if at is None else at
        for n, g in enumerate(AT[side, way]):
            low, up, bar = CORNER[g]
            yield g, round(tx - (low if up is None else up)), SET["corner"] + .25 * n + HEIGHT * 7 * max(0.0, abs(bar - hy) - 2)
    left = list(marks("L", ends["L"])) if "L" in ends else [("", None, 0.0)]
    right = list(marks("R", ends["R"])) if "R" in ends else [("", None, 0.0)]
    out = []
    for a, ax, ac in left:
        for b, bx, bc in right:
            rest = q
            if a:
                rest = rest[rest[:, 0] > ax + width(a) + 1]
            if b:
                rest = rest[rest[:, 0] < bx - 2]
            if len(rest) < 5 or np.ptp(rest[:, 0]) < 8:
                if a and b:
                    d = bx - ax - width(a)
                    if abs(d) <= 4:
                        out.append((a + b, ax, ac + bc + .5 * abs(d)))
                else:
                    out += [(a or b, (ax if a else bx) + d, ac + bc + .5 * abs(d) + BARE * max(0.0, np.ptp(q[:, 0]) - width(a or b))) for d in range(-3, 4)]
                continue
            for t, x, c in flat_pieces(rest, at=at):
                d = abs(x - width(a) - ax) if a else 0
                e = abs(x + width(t) - bx) if b else 0
                if d <= 4 and e <= 4:
                    out.append((a + t + b, x - width(a), c + ac + bc + .5 * (d + e)))
    if at == LEVEL["―"]:  # a level line in the middle of its row meets an upright at the very height of the corner: closed in 14 of 26 places of the diary
        out = [(t, x, c - SET["corner_level"]) for t, x, c in out]
    out.sort(key=lambda t: t[2])
    return out[:24]


def point_pieces(q, sign):
    """q = the row in which a line points to the right (sign 1) or left (-1) and goes back"""
    i = int((q[:, 0] * sign).argmax())
    if not 3 <= abs(q[i, 1] - q[0, 1]) or not 3 <= abs(q[-1, 1] - q[i, 1]):
        return []
    s = (abs(q[i, 0] - q[0, 0]) + abs(q[i, 0] - q[-1, 0])) / max(4.0, np.ptp(q[:, 1]))
    if s < .4:
        return []
    return [(g, round(q[i, 0] - x) + d, SET["corner"] + 1.2 * abs(slope - s) + .5 * abs(d)) for g, (slope, x) in POINT[sign].items() for d in range(-3, 4)]


# a line that goes up and comes down again (1) or down and up (-1) inside one row, each in five and more of 400 finished works: (text, works)
BOWS = {1: {"／￣＼": 118, "/￣＼": 102, "／⌒＼": 50, "／￣￣＼": 36, "/^＼": 27, "(⌒)": 23, "〈￣＼": 19, "/⌒＼": 17, "/￣￣＼": 17, "／^＼": 16, "(⌒＼": 15, "／⌒)": 13, "/^〉": 11, "/￣〉": 11, "ノ￣＼": 11, "(^＼": 7, "/⌒)": 6, "(￣＼": 6, "ノ⌒＼": 6, "/⌒丶": 6},
        -1: {"＼_/": 62, "＼__/": 55, "＼__／": 41, "＼＿／": 35, "＼＿ノ": 34, "(_)": 26, "(__)": 26, "＼_／": 23, "＼__ノ": 22, "＼＿＿／": 22, "＼＿＿ノ": 19, "＼_)": 15, "乂__／": 15, "＼＿/": 14, "＼_ノ": 14, "乂__ノ": 12, "＼＿＿/": 12, "＼__〉": 10, "〈_/": 10, "＼__)": 10}}
PAIRS = json.loads((RES / "pairs.json").read_text(encoding="utf-8"))  # character -> those that finished works set right behind it
ROOM = 3  # dots by which two pieces may lie on each other and still make room by going aside (`shoved`)
LONG = 60  # dots of a level stretch from which on solid groups exist for it; a shorter slant has only dotted ones


def beside(t, x, q):
    """what a flat piece costs, laid anew where a stroke of another line stands beside it: holes in a long one, leaps up or down that are no step of a band, neighbours no finished work has"""
    ink_, way = np.flatnonzero(~np.isnan(shape(t))) + x, np.arange(int(q[:, 0].min()), int(q[:, 0].max()) + 1)
    holes = int((np.abs(way[:, None] - ink_[None, :]).min(1) > 2).sum()) if len(ink_) and len(way) > LONG else 0
    pairs = [(a, b) for a, b in zip(t, t[1:]) if not (a + b).isspace() and " " not in (a, b) and "　" not in (a, b)]
    end = lambda c, k: next(iter((v := ridge(c))[~np.isnan(v)][k:][:1]), 8.0)
    leaps = sum(max(0.0, abs(end(a, -1) - end(b, 0)) - 5) for a, b in pairs if not {a, b} <= set("￣-=ﾆ_＿"))
    return SET["torn"] * holes + leaps + 3 * sum(b not in PAIRS.get(a, "") for a, b in pairs)


BOW = 5  # dots that both ends lie lower (higher) than the middle


def bow_pieces(q, way):
    """q = a row in which the line comes back to the height it began at, with both legs in the row below (1: the loop of a strand) or above (-1: the floor of a pocket): written as one arch, not as the two halves of a flat line"""
    y = q[:, 1]
    i = int((-y * way).argmax())
    if not (min((y[0] - y[i]) * way, (y[-1] - y[i]) * way) >= BOW and np.ptp(y) >= max(8, .3 * np.ptp(q[:, 0])) and min(abs(q[i, 0] - q[0, 0]), abs(q[-1, 0] - q[i, 0])) >= 4 and (q[i, 0] - q[0, 0]) * (q[-1, 0] - q[i, 0]) > 0):
        return []
    p, out = np.stack([q[:, 0], y % ROW], 1), []
    for t, works in BOWS[way].items():
        ys, xs = ink(t)
        if not .6 <= np.ptp(xs) / max(1, np.ptp(q[:, 0])) <= 1.6:
            continue
        mid = round((q[:, 0].min() + q[:, 0].max() - xs.min() - xs.max()) / 2)
        foot = xs[ys >= ys.max() - 1] if way > 0 else xs[ys <= ys.min() + 1]  # there the legs go on in the next row
        for x in range(mid - 5, mid + 6):
            far = np.hypot(xs[:, None] + x - p[None, :, 0], ys[:, None] - p[None, :, 1])
            legs = abs(foot.min() + x - q[:, 0].min()) + abs(foot.max() + x - q[:, 0].max())
            out.append((t, x, UNIT / 2 - PRIOR * math.log(works) + far.min(0).mean() + far.min(1).mean() + .2 * legs))
    return sorted(out, key=lambda c: c[2])[:12]


def open_end(t, x, edge):
    """x where a piece with a corner character meets the row above (edge 0) or below (edge 17); None = it has none there"""
    for g, k in ((t[-1:], x + width(t[:-1])), (t[:1], x)):
        v = CORNER.get(g)
        if v and v[0 if edge else 1] is not None and not (len(t) > 1 and g in "＞〉＜〈<く"):
            return k + v[0 if edge else 1]
    return None


SOFT = lambda name: False  # aa_tool puts watch.soft here: which names mean hair, ribbon or sleeve


class Line:
    pale = False

    def __init__(self, name, path, loose=4.0, marks=None, bias=None, solid=False, left="", right="", ladder=False, keep=None, alone=False, open_=False, strict=False, taut=False):
        self.name, self.path, self.loose = name, path, loose
        self.fade = left, right  # text that hugs the line on either side in every row, such as `-=ﾆ三`; `=-` of a fold keeps its tone beyond it
        self.alone = alone or open_  # no joining mark at its ends
        self.strict = bool(marks and strict)
        self.soft = SOFT(name)  # hair, ribbon, sleeve: no `＞ ＜` as a corner (bare.md 4)
        self.calm = bool(WHITE.on and taut and not marks and one_lean(path))  # said in the plan, never guessed from a name: a long edge that falls taut bends once; an arm, a leg, a lock keeps every swell
        self.exact = bool(WHITE.on and loose <= 3 and not marks)
        known = [g for g in STEEP if g != "人" and (g not in ONLY_WHITE or WHITE.on and g == "`､" or self.calm and g in DOUBLE) and not (self.exact and g in "八∧∨" or WHITE.on and not solid and g in "∧∨")]  # a limb that forks nowhere ends in no `八` and wears no `∧` as a hat; `∧ ∨` stand on white only where the plan names them or says `solid`: over a `|` they are a hat; `乂 〈 〉 V` belong to ends, and `V/ /∧` to a `taut` line: elsewhere only where the plan names them
        allow = [g for g in known if not (solid and g in DOTTED)]
        b = dict(bias or {})
        if marks and strict:
            allow = list(marks)
        elif marks:  # who names the marks gets these and no others
            allow = list(marks)
        self.allow, self.bias = allow, b
        self.named = bool(marks)
        self.strange = []  # rows in which none of the named marks lies near the path
        self.parts = []
        turns = self.turns = set()
        if SET["curve"] and not (ladder or open_ or self.strict):
            path, turns = curve(path, SET["one_bend"] if self.calm else min(4.0, SET["curve"] * loose))
            self.path, self.turns = path, turns
        rows = portions(path)
        bent = roundness(rows) if loose < 7 and not self.strict and not ladder and not open_ else np.zeros(len(rows))  # inside hair (loose 7 and more) a line stays plain
        far = swing(rows) if bent.any() else bent
        for k, ((r, q), arc) in enumerate(zip(rows, bent)):
            dx, dy = np.ptp(q[:, 0]), np.ptp(q[:, 1])
            cand = []
            if open_:  # an end of a tone without any stroke
                at = round(float(q[:, 0].mean()))
                self.parts.append(Part(r, q, [("", at + d, .12 * abs(d), False) for d in range(-9, 10)], self))
                continue
            if ladder:
                cand = [(t, x, c, False) for t, x, c in ladder_pieces(q)]
                self.parts.append(Part(r, q, cand, self))
                continue
            if dx <= 30 and not (dy < 5 and dx > 9):
                cand += [(t, x, c, True) for t, x, c in steep_pieces(q, loose, allow, b, (14 if self.calm else 10) if WHITE.on and k in (0, len(rows) - 1) else None, arc, self.calm, self.exact, far[k])]  # its middle may leave the path for one even step, its ends hang on something
            if (dx > 17 or dy < 8 and dx > 7) and not (marks and cand):  # who names the marks wants no flat unit
                cand += [(t, x, c + (0 if dx > 24 else .6) + SET["wave"] * (1 - arc) * ("＜⌒" in t), False) for t, x, c in flat_pieces(q)]
            if SET["corner"] < 9 and not self.strict:
                cand += [c for c in self.corners(rows, r, q, bool(marks)) if not self.soft or c[0] not in ("＞", "＜")]
            legs = {rows[j][0] - r for j in (k - 1, k + 1)} if 0 < k < len(rows) - 1 else set()  # both ends go on in the same next row: an arch whose one end stops here is the shoulder of a strand
            bows = bow_pieces(q, *legs) if legs in ({1}, {-1}) and not marks and not self.strict and 12 <= dx <= 60 else []
            if bows:  # neither a flat group nor a single stroke shows such a loop: they put a line there which the source does not have
                cand = [(t, x, c, False) for t, x, c in bows]
            if not cand:
                cand += [(t, x, c, True) for t, x, c in steep_pieces(q, loose, allow, b, 20.0)]
            if not cand and marks:
                self.strange.append(r)
                cand += [(t, x, c, True) for t, x, c in steep_pieces(q, loose, known, b, 20.0)]
            if not cand:
                continue
            low = min(c for *_, c, _ in cand)
            cand = [c for c in cand if c[2] < low + 7]
            if keep:  # what stood there in the round before stays, unless something speaks clearly against it
                cand = [(t, x, c - (SET["stay"] if keep(r, x, t) else 0), st) for t, x, c, st in cand]
            self.parts.append(Part(r, q, cand, self))
            self.parts[-1].bent, self.parts[-1].bow = float(arc), bool(bows)
            self.parts[-1].way = direction(path, r)
        self.free = [bool({a.row, b.row} & turns) for a, b in zip(self.parts, self.parts[1:])]  # here the line really swings the other way
        self.relink()

    def now_at(self, p):
        """the text that one of its rows has now"""
        return p.cand[self.pick[self.parts.index(p)]][0] if p in self.parts else ""

    def joined(self, a, b):
        """An exact line keeps the step of a mark as strictly as any other: it follows the form by CHANGING the mark, never by pushing the same one 8 8 5 8."""
        m = self.link(a, b)
        if self.calm:  # `|` straight into `＼` leaves the slope between them out: two rulers with a knee
            m = m + SET["knee"] * (np.abs(np.nan_to_num(a.own)[:, None] - np.nan_to_num(b.own)[None, :]) > 12)
        return m + SET["uneven"] * ((a.num[:, None] == b.num[None, :]) & (a.num[:, None] >= 0)) if self.exact else m

    def relink(self):
        self.links = [self.joined(a, b) - SET["bend"] * min(getattr(a, "bent", 0.0), getattr(b, "bent", 0.0)) for a, b in zip(self.parts, self.parts[1:])]
        self.runs = [self.run(a, b) for a, b in zip(self.parts, self.parts[1:])]
        self.pick = [min(range(len(p.cand)), key=lambda i: p.cand[i][2]) for p in self.parts]

    @staticmethod
    def corners(rows, r, q, named):
        """corner characters for a row in which the line turns sharply"""
        k = next(i for i, (_, p) in enumerate(rows) if p is q)
        dx, dy, out, ends = np.ptp(q[:, 0]), np.ptp(q[:, 1]), [], {}
        if dx >= 9 and dy < 13 and not named:
            for j, end in ((k - 1, q[0]), (k + 1, q[-1])):
                if not 0 <= j < len(rows) or abs(rows[j][0] - r) != 1:
                    continue
                n = rows[j][1]
                if np.ptp(n[:, 1]) < 9 or np.ptp(n[:, 0]) > .6 * np.ptp(n[:, 1]):
                    continue
                side = "R" if abs(end[0] - q[:, 0].max()) < abs(end[0] - q[:, 0].min()) else "L"
                near = q[np.abs(q[:, 0] - end[0]) <= 14]
                if abs(end[0] - (q[:, 0].max() if side == "R" else q[:, 0].min())) > 4 or np.ptp(near[:, 0]) < 1.6 * abs(np.median(near[:len(near) // 3 + 1, 1]) - np.median(near[-(len(near) // 3) - 1:, 1])):
                    continue
                ends[side] = 1 if rows[j][0] > r else -1
            if ends:
                out += [(t, x, c, False) for t, x, c in corner_pieces(q, ends)]
        if len(q) >= 12 and 6 <= dx <= 40 and not named:
            for sign in (1, -1):
                out += [(t, x, c, False) for t, x, c in point_pieces(q, sign)]
        return out

    def stiff(self, least=5, most=8):
        """[(first row, last row, dots)]: an upright kept through five rows and more while the source goes that many dots aside from it: a round thing comes out as a box"""
        p, out, k = sorted(((q.row, q.cand[i][0], q.q[:, 0] - q.x[i]) for q, i in zip(self.parts, self.pick) if q.on and q.cand[i][3]), key=lambda t: t[0]), [], 0
        while k < len(p):
            e = k
            while e + 1 < len(p) and p[e + 1][0] == p[e][0] + 1 and p[k][1] in "|l│" and p[e + 1][1] in "|l│":
                e += 1
            way = [x.mean() for _, _, x in p[k:e + 1]]
            if e - k + 1 >= least and max(way) - min(way) >= most:
                out.append((p[k][0], p[e][0], round(max(way) - min(way))))
            k = e + 1
        return out

    def zigzag(self, swing=5, near=4):
        """[(first row, last row, marks)]: places where the line as it stands grows steeper, flatter and steeper again (or the other way round) within a few rows"""
        p = [(q.row, q.x[i] + float(pen(q.cand[i][0])[0][[0, 17]].mean()), q.cand[i][0]) for q, i in zip(self.parts, self.pick) if q.on and q.cand[i][3]]
        p.sort(key=lambda t: t[0])
        out, k = [], 0
        while k < len(p):
            e = k
            while e + 1 < len(p) and p[e + 1][0] == p[e][0] + 1:
                e += 1
            run, k = p[k:e + 1], e + 1
            v = [b[1] - a[1] for a, b in zip(run, run[1:])]
            ends, lo, hi, way = [], 0, 0, 0
            for i, x in enumerate(v):
                hi, lo = i if x > v[hi] else hi, i if x < v[lo] else lo
                if way >= 0 and v[hi] - x >= swing:
                    ends, way, lo = ends + [hi] * (way > 0 or hi > 0), -1, i
                elif way <= 0 and x - v[lo] >= swing:
                    ends, way, hi = ends + [lo] * (way < 0 or lo > 0), 1, i
            for a, b in zip(ends, ends[1:]):
                if b - a <= near:
                    out.append((run[a][0], run[b + 1][0], " ".join(m for *_, m in run[max(0, a - 1):b + 3])))
        return out

    @staticmethod
    def link(a, b):
        """(cost matrix for a change or a break, for each step of a run the index of the candidate it comes from)."""
        up, low = (a, b) if a.row < b.row else (b, a)
        d = np.clip(low.x[None, :] - up.x[:, None], -REACH, REACH) + REACH
        m = joint_grid()[np.maximum(up.num, 0)[:, None], np.maximum(low.num, 0)[None, :], d]
        if (up.num < 0).any() or (low.num < 0).any():
            for i in range(len(up.cand)):
                for j in range(len(low.cand)):
                    if up.cand[i][0] in LADDER and low.cand[j][0] in LADDER:
                        g, h, s = up.cand[i][0], low.cand[j][0], low.x[j] - up.x[i]
                        m[i, j] = min(7.0, .9 * abs(s - LADDER[h]) + (0 if g == h else 1.5))
                    elif up.num[i] < 0 or low.num[j] < 0:
                        m[i, j] = Line.touch(up, i, low, j) + (.3 if up.num[i] < 0 and low.num[j] < 0 else .5)
        return m if up is a else m.T

    @staticmethod
    def run(a, b):
        """For every candidate of `b` and every step of its mark: the candidate of `a` the run comes from, what the step costs, and whether there is one."""
        i = np.zeros((len(b.cand), 9), int)
        w = np.zeros((len(b.cand), 9))
        ok = np.zeros((len(b.cand), 9), bool)
        for j, (g, x, _, st) in enumerate(b.cand):
            if not st or g not in STEP:
                continue
            for s, (dx, c) in enumerate(STEP[g], 1):
                k = a.index.get((g, x - dx if b.row > a.row else x + dx))
                if k is not None:
                    i[j, s], ok[j, s] = k, True
                    w[j, s] = c + (SET["off"] if s > 1 else 0)
                    w[j, s] += SET["chain"] * (WHITE.chain if WHITE.on else CHAIN)[g][g] + (SET["dots_on"] if WHITE.on and (g in DOTTED or g == "∧") else 0)
        return i, w, ok

    @staticmethod
    def touch(up, i, low, j):
        """Distance between the end of the upper piece and the start of the lower one, where the path itself crosses the row border."""
        down = up.q[-1, 1] > up.q[0, 1] if abs(up.q[-1, 1] - low.q[0, 1]) < 3 else False
        ax = up.q[-1, 0] if abs(up.q[-1, 1] - low.q[0, 1]) < 3 else up.q[0, 0]
        d = 0.0
        for p, k, edge in ((up, i, 17), (low, j, 0)):
            t, x, _, st = p.cand[k]
            at = x + pen(t)[0][edge] if st else open_end(t, x, edge)
            if at is None:
                at = min((x, x + width(t)), key=lambda v: abs(v - ax))
            d += at if p is up else -at
        return SET["touch"] * max(0.0, abs(d) - 3)

    def solve(self, extra, loose_ends=True):
        """Best pieces for all rows, `extra` = one cost array per part (gaps and neighbours). Returns the new choice; None = row left out."""
        S = 9  # 0 = no step yet, 1..8 = step number of the run
        cost, back = None, []  # cost[candidate, step of the run, which way the line has bent last: 0 not yet, 1 one way, 2 the other]
        for k, p in enumerate(self.parts):
            local = np.array([c[2] for c in p.cand]) + extra[k]
            m = len(p.cand)
            if k == 0:
                cost = np.full((m, S, 3), BIG)
                cost[:, 0, 0] = local
                continue
            prev = self.parts[k - 1]
            new = np.full((m, S, 3), BIG)
            frm = np.zeros((m, S, 3, 3), int)
            turn = p.own[None, :] - prev.own[:, None]
            again = (SET["back_cloth" if self.calm else "back_exact" if self.exact else "back_white"] if WHITE.on else SET["back"]) * (.4 if self.free[k - 1] else 1)
            bend = np.where(np.isnan(turn), -1, np.where(np.abs(turn) < 2, 0, np.where(turn > 0, 1, 2)))  # -1 = a flat piece: the line begins anew
            flat, fs = cost.min(1), cost.argmin(1)
            both = SET["rungs"] * (prev.rung[:, None] & p.rung[None, :]) if prev.rung is not None and p.rung is not None else np.zeros((len(prev.cand), m))
            for was in range(3):
                t = flat[:, was, None] + self.links[k - 1] + both
                for now in range(3):
                    ok = (bend == now) & (now > 0) | (bend == 0) & (now == was) | (bend == -1) & (now == 0)
                    c = np.where(ok, t + (again if was and now and was != now else 0.0), BIG)
                    i = c.argmin(0)
                    v = c[i, np.arange(m)]
                    j = np.nonzero(v < new[:, 0, now])[0]
                    new[j, 0, now] = v[j]
                    frm[j, 0, now] = np.stack([i[j], fs[i[j], was], np.full(len(j), was)], 1)
            frm_i, w, ok = self.runs[k - 1]
            on = np.array([SET["slide"] if c[0] == "l" else SET["saw"] if WHITE.on and c[0] == "√" else SET["dots_run"] if WHITE.on and (c[0] in DOTTED or c[0] == "∧") else 0.0 for c in p.cand])  # a run of `l` is always one that slides: standing still it is none (`RUNS`)
            if ok.any():
                j, s = np.nonzero(ok)
                i = frm_i[j, s]
                for d in range(3):
                    a, c = cost[i, 0, d] + w[j, s] + SET["first"] + both[i, j], cost[i, s, d] + SET["keep"] * w[j, s] + on[j] + both[i, j]
                    new[j, s, d] = np.minimum(a, c)
                    frm[j, s, d] = np.stack([i, np.where(a < c, 0, s), np.full(len(i), d)], 1)
            cost = new + local[:, None, None]
            back.append(frm)
        j, s, d = np.unravel_index(cost.argmin(), cost.shape)
        total = float(cost[j, s, d])
        out = [int(j)]
        for frm in reversed(back):
            j, s, d = frm[j, s, d]
            out.append(int(j))
        return out[::-1], total


class Part:
    def __init__(self, row, q, cand, line):
        self.row, self.q, self.cand, self.line = row, q, cand, line
        self.mid = float(q[:, 0].mean())
        self.unboxed = False  # set by `Page.unbox`
        self.bow = False  # an arch that goes up and down in this row, `(^＼`: it is a stroke and gives way to none
        self.on, self.shut = True, False  # shut = left out below a tip that `close_tips` has closed
        self.refresh()

    def refresh(self):
        cand = self.cand
        self.index = {(t, x): i for i, (t, x, _, st) in enumerate(cand) if st}
        self.x = np.array([c[1] for c in cand])
        self.w = np.array([width(c[0]) for c in cand])
        self.num = np.array([NUM[c[0]] if c[3] else -1 for c in cand])
        self.rung = None  # which of them is a `√` closed at its right, set by `Page.extra`
        self.own = np.array([PACE.get(c[0], lean_of(c[0])) if c[3] else np.nan for c in cand], float)  # dots a row at which the mark runs


class Put:
    """A piece whose glyphs are already chosen (eyes, mouth, ornaments, fingers): one row, or several that belong together.
    The whole may slide by `slide` dots, a single row by one more."""
    def __init__(self, row, x, text, slide=1, name="put", cost=.6, more=()):
        self.name, self.row, self.slide, self.cost = name, row, slide, cost
        self.parts, self.links, self.at = [], [], []
        for k, (dx, s) in enumerate([(0, text), *more]):
            x += dx
            self.at.append(x)
            q = np.array([[x, (row + k) * ROW], [x + width(s), (row + k) * ROW + 17]], float)
            self.parts.append(Part(row + k, q, [(s, x + d, 0.0, False) for d in range(-slide - 1, slide + 2)], self))
        self.pick = [slide + 1] * len(self.parts)

    def solve(self, extra):
        n, best = self.slide, None
        for s in range(-n, n + 1):
            total, pick = self.cost * abs(s), []
            for e in extra:
                v = [e[s + n + 1 + d] + (.7 * abs(d) if n or not d else BIG) for d in (0, -1, 1)]
                k = int(np.argmin(v))
                total += v[k]
                pick.append(s + n + 1 + (0, -1, 1)[k])
            if best is None or total < best[0]:
                best = float(total), pick
        return best[1], best[0]


NET = 24  # `V/` with `/∧` at its right nearer than this: one of 400 finished works has it through three rows


class Page:
    def __init__(self, cols, rows, classes=None):
        """`classes(row, x0, x1)` names the tone that the source has there."""
        self.cols, self.rows, self.classes = cols, rows, classes or (lambda r, a, b: "none")
        self.lines = []
        self.nudged = {}  # (row, name) -> dots a piece went aside because it lay on its neighbour
        self.short = []  # (row, name, from, to): a stretch of a flat line for which no room was found
        self.lost = {}  # (row, name) -> (name of the piece in the way, dots they shared)
        self.keep = None  # keep(row, x, text): did this piece stand there in the round before?
        self.new, self.stir = set(), None  # names of the lines the plan has changed since; [row, x] where it has changed a tone
        self.kind("toned")

    def kind(self, name):
        """`toned` or `pale`: which works of the master's say how often a mark is used"""
        Line.pale = name == "pale"  # there an upright moves by a dot in one row of five, in dark works in two of five
        self.share = np.array([[SHARES[name].get(g, (0, 0, 99))[i] for g in STEEP] for i in (0, 2)])

    def add(self, *lines):
        self.lines += [ln for ln in lines if ln.parts]

    def closers(self):
        """The lower end of a line that goes on nowhere may close with 八 人 ﾉ."""
        tops = [min((ln.parts[0].q[0], ln.parts[-1].q[-1]), key=lambda p: p[1]) for ln in self.lines]
        for ln in self.lines:
            if isinstance(ln, Put) or len(ln.parts) < 2 or getattr(ln, "strict", False) or any(ln.fade):
                continue
            k = max((0, len(ln.parts) - 1), key=lambda i: ln.parts[i].row)
            p = ln.parts[k]
            end = max((p.q[0], p.q[-1]), key=lambda v: v[1])
            if p.row >= self.rows - 1 or not p.on or not p.cand[0][3] or self.meets.get((id(ln), k)) or any(abs(t[0] - end[0]) < 12 and -8 < t[1] - end[1] < 16 for t in tops):
                continue
            p.cand = [c for c in p.cand if c[0] not in CLOSE] + [(*c, True) for c in steep_pieces(p.q, ln.loose, ["ﾉ"] if getattr(ln, "exact", False) else list(CLOSE), CLOSE, 8)][:40]
            p.refresh()
            ln.links = [ln.joined(a, b) for a, b in zip(ln.parts, ln.parts[1:])]
            ln.runs = [ln.run(a, b) for a, b in zip(ln.parts, ln.parts[1:])]

    def rest(self):
        """Where a piece and all its neighbours stood in the round before, it is held there, so that a change in one place stays in that place."""
        self.held, was = {}, {}
        for ln in self.lines:
            for k, p in enumerate(ln.parts):
                m = np.zeros(len(p.cand), bool) if ln.name in self.new else np.array([bool(c[0]) and bool(self.keep(p.row, c[1], c[0])) for c in p.cand])
                was[id(ln), k] = m if m.any() else None
                if m.any() and p.on:
                    ln.pick[k] = int(np.where(m, [c[2] for c in p.cand], BIG).argmin())
        for ln in self.lines:
            for k, p in enumerate(ln.parts):
                m = was[id(ln), k]
                if m is None or not p.on:
                    continue
                near = [(id(it[1]), it[2]) for it in self.next_to[id(ln), k] if it] + [(id(ln), j) for j in (k - 1, k + 1) if 0 <= j < len(ln.parts) and ln.parts[j].on]
                self.held[id(ln), k] = (SET["calm"] if not (self.stir is not None and self.stir[p.row, max(0, int(p.mid) - 40):max(1, int(p.mid) + 40)].any()) and all(was[q] is not None for q in near) else SET["stay"] if isinstance(ln, Put) else 0.0) * m

    def tally(self):
        """marks in use, line by line, and what each costs because the picture has too many or too few of it"""
        self.used = {}
        for ln in self.lines:
            self.used[id(ln)] = self.marks_of(ln)
        self.sum = sum(self.used.values(), np.zeros(len(STEEP)))

    @staticmethod
    def marks_of(ln):
        v = np.zeros(len(STEEP))
        for p, k in zip(ln.parts, ln.pick):
            t, _, _, st = p.cand[k]
            if p.on and st:
                v[NUM[t]] += 1
            elif p.on:
                for *_, g in strokes_in(t):
                    if g in NUM:
                        v[NUM[g]] += 1
        return v

    def flat_texts(self, but):
        """the flat pieces of all other lines and how often each stands"""
        out = {}
        for ln in self.lines:
            if ln is not but:
                for p, k in zip(ln.parts, ln.pick):
                    if p.on and not p.cand[k][3]:
                        out[p.cand[k][0]] = out.get(p.cand[k][0], 0) + 1
        return out

    def cores(self, t):
        """how many of the smooth joints `rf〔` `〕iト` the other lines have already, if this piece holds one"""
        if not any(b in t for b in BENDS):
            return 0
        return max(0, sum(n for u, n in self.flats.items() if any(b in u for b in BENDS)) - 1)

    def push(self, ln):
        """per mark of STEEP, and 0 for pieces that are no marks"""
        q = self.sum - .5 * self.used[id(ln)]
        n = max(60.0, self.sum.sum())
        low, high = self.share[0] * n / 100, self.share[1] * n / 100
        c = np.where(q > high, np.log((q + 1.5) / (high + 1.5)), np.where(q < low, np.log((q + 1.5) / (low + 1.5)), 0.0))
        return np.append(SET["share"] * np.clip(c, -SET["deep"], 2.5), 0.0)

    def order(self):
        self.by_row = {}
        for ln in self.lines:
            for k, p in enumerate(ln.parts):
                if p.on:
                    self.by_row.setdefault(p.row, []).append((p.mid, ln, k))
        for r in self.by_row:
            self.by_row[r].sort(key=lambda t: t[0])
        self.next_to = {}
        for r, row in self.by_row.items():
            for i, (_, ln, k) in enumerate(row):
                self.next_to[id(ln), k] = (row[i - 1] if i else None, row[i + 1] if i + 1 < len(row) else None)

    def now(self, item):
        _, ln, k = item
        t, x, _, _ = ln.parts[k].cand[ln.pick[k]]
        return t, x, x + width(t)

    @staticmethod
    def fade_of(a, b):
        """the fading texts between two neighbours of a row: behind the left one, before the right one"""
        return getattr(a[1], "fade", ("", ""))[1] if a else "", getattr(b[1], "fade", ("", ""))[0] if b else ""

    def tie(self):
        """Pieces of different lines that stand under one another belong together to the eye: they shall meet on the master's step, just as the rows of one line do."""
        self.ties = {}
        for r, row in self.by_row.items():
            up = [(it, s, self.now(it)[1]) for it in row for s in strokes_in(self.now(it)[0])]
            low = [(it, s, self.now(it)[1]) for it in self.by_row.get(r + 1, ()) for s in strokes_in(self.now(it)[0])]
            near = sorted((abs(y + b[1] - x - a[2]) + .3 * abs(b[2] - b[1] - a[2] + a[1]), i, j) for i, (_, a, x) in enumerate(up) for j, (_, b, y) in enumerate(low) if abs(y + b[1] - x - a[2]) <= 11)
            done, used = set(), set()
            for _, i, j in near:
                if i in done or j in used:
                    continue
                done.add(i)
                used.add(j)
                (one, a, _), (two, b, _) = up[i], low[j]
                if one[1] is two[1] or getattr(one[1], "fade", ("", "")) != ("", "") and getattr(two[1], "fade", ("", "")) != ("", ""):
                    continue
                self.ties.setdefault((id(one[1]), one[2]), []).append((True, a, two, b))
                self.ties.setdefault((id(two[1]), two[2]), []).append((False, b, one, a))

    def meetings(self):
        """On bare white an end that the plan lays on another line has to touch it, for no tone fills the crack: {(line, part): [(at its foot, the other)]}"""
        self.meets, near = {}, []
        if not WHITE.on:
            return
        for ln in self.lines:
            if isinstance(ln, Put) or ln.alone or any(ln.fade):
                continue
            for k in {0, len(ln.parts) - 1}:
                p = ln.parts[k]
                for tip, on in ((ln.path[0], ln.path[min(len(ln.path) - 1, 12)]), (ln.path[-1], ln.path[max(0, len(ln.path) - 13)])):
                    if not p.on or abs(tip[1] - p.row * ROW - 9) > 11 or len(ln.parts) > 1 and (tip is ln.path[0]) != (k == 0):
                        continue
                    best = None
                    for o in self.lines:
                        if o is ln or getattr(o, "alone", False):
                            continue
                        q = np.array([(x + dx, (r + n) * ROW + y) for n, r, x, t in self.pieces_of(o) for dx, y in zip(ink(t)[1], ink(t)[0])], float) if isinstance(o, Put) else o.path
                        if not len(q):
                            continue
                        d = np.hypot(q[:, 0] - tip[0], .7 * (q[:, 1] - tip[1]))
                        i = int(d.argmin())
                        if d[i] > (9 if isinstance(o, Put) else 7) or best and best[0] <= d[i]:
                            continue
                        if not isinstance(o, Put) and min(i, len(q) - 1 - i) < 8:  # the other line begins where this one stops and runs on the same way: `tie` sets the step
                            go, his = tip - on, (q[min(len(q) - 1, i + 12)] if i < len(q) / 2 else q[max(0, i - 12)]) - q[i]
                            if go @ his > .8 * np.hypot(*go) * np.hypot(*his):
                                continue
                        best = float(d[i]), o
                    if best:
                        self.meets.setdefault((id(ln), k), []).append((tip[1] > on[1] if abs(tip[1] - on[1]) > 5 else None, tip[0] > on[0], best[1]))

    def close_tips(self):
        """Two edges of a lock that draw together stand side by side for rows, `| |`, when both are drawn as far as the source has them. The diary closes them in one row,
        one leaning into the other (`CLOSES`), and from there on one stroke goes on alone. Chosen by how far the two stand apart where the row begins."""
        self.closed, taken = [], set()
        long = {id(ln): ln for ln in self.lines if not isinstance(ln, Put)}
        pairs = {}
        for (who, k), ways in self.meets.items():
            for foot, _, o in ways:
                ln = long.get(who)
                if ln and foot is not None and foot and id(o) in long and ln.soft and o.soft and not ln.strict and not o.strict and not ln.named and not o.named:
                    pairs.setdefault(tuple(sorted((who, id(o)))), (ln, o))
        for ln, o in pairs.values():
            A, B = ({p.row: p for p in q.parts if p.on and np.ptp(p.q[:, 0]) <= 26} for q in (ln, o))
            both = sorted(set(A) & set(B))
            if len(both) < 3 or id(ln) in taken or id(o) in taken:
                continue
            at = lambda p, y: float(p.q[np.abs(p.q[:, 1] - p.row * ROW - y).argmin(), 0])
            if at(A[both[-1]], 9) > at(B[both[-1]], 9) and at(A[both[-3]], 9) > at(B[both[-3]], 9):
                ln, o, A, B = o, ln, B, A  # ln is the left one
            ends = max(A), max(B)
            best = None
            for r in both[-4:]:
                if r - 1 not in A or r - 1 not in B:
                    continue
                ha, hb = at(A[r], 0), at(B[r], 0)
                for (g, h), often, goes in ((k, v, w) for k, v in CLOSES.items() for w in (0, 1)):  # goes: which of the two goes on below
                    x = ha - float(pen(g)[0][0])
                    x += (hb - float(pen(h)[0][0]) - x - width(g)) / 2
                    miss = abs(x + float(pen(g)[0][0]) - ha), abs(x + width(g) + float(pen(h)[0][0]) - hb)
                    on, foot, i = (A, g, x) if goes == 0 else (B, h, x + width(g))
                    if ends[1 - goes] - r > 2 or abs(ends[0] - ends[1]) <= 1 and max(ends) - r > 2:
                        continue
                    after = abs(i + float(pen(foot)[0][17]) - at(on[r], 17))
                    c = 1.0 * sum(max(0.0, m - 1) for m in miss) + .3 * max(0.0, after - 3) + SET["early"] * ((ends[1 - goes]) - r) + .8 * often
                    if max(miss) <= 6 and (best is None or c < best[0]):
                        best = c, r, g, h, round(x), goes
            if best is None or best[0] > SET["closing"]:
                continue
            c, r, g, h, x, goes = best
            for q, P, mark, left in ((ln, A, g, x), (o, B, h, x + width(g))):
                P[r].cand = [(mark, left + d, .3 * abs(d), True) for d in range(-3, 4)]
                P[r].refresh()
                gone = [p for p in q.parts if p.row > r] if q is (o if goes == 0 else ln) or abs(ends[0] - ends[1]) <= 1 else []  # both end here: the tip is the end, no tail under it
                for p in gone:
                    p.on, p.shut = False, True
                q.links = [q.joined(a, b) for a, b in zip(q.parts, q.parts[1:])]
                q.runs = [q.run(a, b) for a, b in zip(q.parts, q.parts[1:])]
                k = q.parts.index(P[r])
                self.meets[id(q), k] = [(None, q is ln, o if q is ln else ln)]
                taken.add(id(q))
            self.closed.append((r, g + h, ln.name, o.name))

    @staticmethod
    def pieces_of(o):
        """[(0, row, x, text)] of what a line or a piece has now"""
        return [(0, p.row, int(p.x[i]), p.cand[i][0]) for p, i in zip(o.parts, o.pick) if p.on]

    def met(self, ln, k):
        """what the crack between an end and the line it runs into costs, for every candidate"""
        p, out = ln.parts[k], 0.0
        for foot, right, o in self.meets.get((id(ln), k), ()):
            his = [(x + ink(t)[1], (r - p.row) * ROW + ink(t)[0]) for _, r, x, t in self.pieces_of(o) if abs(r - p.row) <= 1]
            if not his:
                continue
            hx, hy = np.concatenate([a for a, _ in his]), np.concatenate([b for _, b in his])
            c = np.zeros(len(p.cand))
            for i, (t, x, _, _) in enumerate(p.cand):
                ys, xs = ink(t)
                if not len(ys):
                    continue
                mine = (xs > xs.max() - 6 if right else xs < xs.min() + 6) if foot is None else ys > ys.max() - 5 if foot else ys < ys.min() + 5
                c[i] = np.hypot(hx[:, None] - xs[mine] - x, .7 * (hy[:, None] - ys[mine])).min()
            out = out + SET["meet"] * np.clip(c - 4, 0, 9)
        return out

    def tied(self, ln, k):
        """what the steps to the strokes of other pieces above and below cost, for every candidate"""
        p, out = ln.parts[k], 0.0
        for above, mine, other, his in self.ties.get((id(ln), k), ()):
            if not other[1].parts[other[2]].on:
                continue
            x, c = self.now(other)[1] + his[0], []
            for t, y, _, _ in p.cand:
                best = None
                for a, _, _, g in strokes_in(t):
                    if len(p.cand) and isinstance(ln, Put) and a != mine[0]:
                        continue
                    d = off_step(g, his[3], x - y - a) if above else off_step(his[3], g, y + a - x)
                    if d is None:
                        d = 3
                    best = d if best is None else min(best, d)
                c.append(1.5 if best is None else .3 * best if best <= 1 else min(4.5, .9 * best))
            out = out + SET["tie"] * np.array(c)
        return out

    def extra(self, ln, k):
        """Cost of the two gaps beside every candidate of this row, the neighbours standing where they are now."""
        p = ln.parts[k]
        left, right = self.next_to[id(ln), k]
        a = self.now(left)[2] if left else 0
        b = self.now(right)[1] if right else None
        ca = self.tone_of.get((id(ln), k, 0), "none") if left else "none"
        cb = self.tone_of.get((id(ln), k, 1), "none") if right else "none"
        fa, fb = self.fade_of(left, (id(ln), ln, k)), self.fade_of((id(ln), ln, k), right)
        if any(fa):
            ca, a = ca if all(f in FOLD for f in fa if f) else "none", a + width(fa[0]) + width(fa[1])
        if any(fb) and b is not None:
            cb, b = cb if all(f in FOLD for f in fb if f) else "none", b - width(fb[0]) - width(fb[1])
        out = SET["gap"] * gap_row(ca, left is None)[np.clip(p.x - a, -SPAN, SPAN) + SPAN]
        if b is not None:
            out = out + SET["gap"] * gap_row(cb, False)[np.clip(b - p.x - p.w, -SPAN, SPAN) + SPAN]
        if (p.num >= 0).any():
            if not (SET["by_slope"] and "dense" in (ca, cb)):  # tights and dark shoes are no hair: there the table by direction speaks alone
                out = out + context_row(ca, cb, SET["context"])[p.num]
            if SET["by_slope"] and hasattr(p, "way"):
                out = out + (SET["white"] if WHITE.on else SET["by_slope"] * (SET["by_slope_dense"] if "dense" in (ca, cb) else 1)) * slope_row(ca, cb, p.way)[p.num]
            out = out + self.pushed[p.num]
        if not isinstance(ln, Put) and self.flats and (p.num < 0).any():
            out = out + np.array([SET["again"] * math.log(1 + self.flats.get(c[0], 0)) + SET["core"] * self.cores(c[0]) if not c[3] else 0.0 for c in p.cand])
        if not isinstance(ln, Put) and (p.num < 0).any():  # `rf〔` `〕iト` round off a tone or lean on the next stroke: 20 of the master's 22
            wide_b = np.full(len(p.cand), 99.0) if b is None else b - p.x - p.w
            wide_a = p.x - a if left else np.full(len(p.cand), 99.0)
            out = out + np.array([SET["bare"] * ("〔" in c[0] and cb == "none" and wb > 18 or any(q in c[0] for q in ("〕", ")ｈ")) and ca == "none" and wa > 18) for c, wa, wb in zip(p.cand, wide_a, wide_b)])
        if WHITE.on and (p.num == NUM["√"]).any():  # its bar runs on into what stands at its right; before an open white it reads as `厂`
            free = np.full(len(p.cand), True) if b is None else b - p.x - p.w > 6
            p.rung = (p.num == NUM["√"]) & ~free
            out = out + SET["bar_hair" if getattr(ln, "soft", False) else "bar"] * (p.num == NUM["√"]) * free
        return out + self.tied(ln, k) + self.met(ln, k) - self.held.get((id(ln), k), 0.0)

    def settle(self, along=.55):
        """Which tone each gap has. A gap agrees with the gaps above and below that it opens into, unless its own colour says otherwise clearly."""
        gaps = []
        for r in sorted(self.by_row):
            row = self.by_row[r]
            for a, b in zip(row, row[1:]):
                x0, x1 = self.now(a)[2], self.now(b)[1]
                if x1 - x0 < 1:
                    x0, x1 = int(min(x0, x1)), int(max(x0, x1)) + 1
                gaps.append([r, x0, x1, a, b, self.classes.shares(r, x0, x1) if hasattr(self.classes, "shares") else {self.classes(r, x0, x1): 1.0}])
        by = {}
        for i, g in enumerate(gaps):
            by.setdefault(g[0], []).append(i)
        near = [[] for _ in gaps]
        for i, g in enumerate(gaps):
            for j in by.get(g[0] + 1, []):
                h = gaps[j]
                lap = min(g[2], h[2]) - max(g[1], h[1])
                if lap >= 5:
                    w = lap / max(1, min(g[2] - g[1], h[2] - h[1]))
                    near[i].append((j, w))
                    near[j].append((i, w))
        now = [max(g[5], key=g[5].get) for g in gaps]
        for _ in range(12):
            moved = False
            for i, g in enumerate(gaps):
                total = sum(w for _, w in near[i]) or 1
                size = min(1.0, (g[2] - g[1]) / 40)
                names = set(g[5]) | {now[j] for j, _ in near[i]}
                v = {n: (.45 + .55 * size) * g[5].get(n, 0) + along * sum(w for j, w in near[i] if now[j] == n) / total for n in names}
                new = max(v, key=v.get)
                if new != now[i] and v[new] > v.get(now[i], 0.0) + .02:
                    now[i], moved = new, True
            if not moved:
                break
        self.tone_of, self.tone_at = {}, {}
        for g, n in zip(gaps, now):
            self.tone_of[id(g[3][1]), g[3][2], 1] = n
            self.tone_of[id(g[4][1]), g[4][2], 0] = n

    def join(self):
        """One mark where a line leaves another inside a row: 八 under the point where it forks. Where two lines only begin or end in one point each keeps its own mark:
        no `∧` over them, no `V ∨` under them (Tera: a way they never use; 4 of 362 finished works have such a tip)."""
        self.joined = []
        long = [ln for ln in self.lines if not isinstance(ln, Put) and not ln.alone]

        def ends(p, y):
            """x of the piece of a path nearest to a height of its row"""
            return float(p.q[np.abs(p.q[:, 1] - y).argmin(), 0])
        for ln in long:
            for last in (False, True):
                k = len(ln.parts) - 1 if last else 0
                p = ln.parts[k]
                if len(ln.parts) < 2 or np.ptp(p.q[:, 0]) > 26:
                    continue
                falls = ln.parts[-1].row >= ln.parts[0].row
                top = last != falls  # this end is the upper end of the line
                tip = p.q[-1] if last else p.q[0]
                far = ends(p, p.row * ROW + (17 if top else 0))
                for other in long:
                    if other is ln:
                        continue
                    for j, o in enumerate(other.parts):
                        if o.row != p.row or not (o.on or p.on) or np.ptp(o.q[:, 0]) > 26 or not o.cand[0][3]:
                            continue
                        near = ends(o, tip[1])
                        if abs(near - tip[0]) > 5:
                            continue
                        there = ends(o, p.row * ROW + (17 if top else 0))
                        spread = abs(there - far)
                        both = j in (0, len(other.parts) - 1) and abs(o.q[-1 if j else 0][1] - tip[1]) < 7
                        apart = (there - near) * (far - tip[0]) < 0 or min(abs(there - near), abs(far - tip[0])) < 3
                        if not 8 <= spread <= 24 or not apart:
                            continue
                        if both or not top or spread < 10:
                            continue
                        mark = "八"
                        x = round((there + far) / 2 - width(mark) / 2)
                        o.cand = [(mark, x + d, .3 * abs(d), mark in NUM and (WHITE.on or mark not in ONLY_WHITE)) for d in range(-3, 4)]
                        o.on = True
                        o.refresh()
                        other.links = [other.joined(a, b) for a, b in zip(other.parts, other.parts[1:])]
                        other.runs = [other.run(a, b) for a, b in zip(other.parts, other.parts[1:])]
                        p.on = False
                        self.joined.append((p.row, mark, ln.name, other.name))
                        break
                    if not p.on:
                        break

    def corner(self):
        """Where a flat line ends on the end of a steep one, one character carries both: `-─┐`, `└‐-`."""
        self.cornered = []  # (flat line, its part, part of the upright that the corner stands for)
        if SET["corner"] >= 9:
            return
        long = [ln for ln in self.lines if not isinstance(ln, Put) and not ln.alone and not ln.strict]
        for ln in long:
            at, off = {}, []
            for last in (False, True):
                p = ln.parts[-1 if last else 0]
                q = p.q
                if np.ptp(q[:, 0]) < 9 or np.ptp(q[:, 1]) > 12 or not p.on:
                    continue
                tip = q[-1] if last else q[0]
                side = "R" if abs(tip[0] - q[:, 0].max()) < abs(tip[0] - q[:, 0].min()) else "L"
                near = q[np.abs(q[:, 0] - tip[0]) <= 14]
                if np.ptp(near[:, 0]) < 1.6 * np.ptp(near[:, 1]):
                    continue
                for other in long:
                    if other is ln or not other.parts:
                        continue
                    for j in (0, len(other.parts) - 1):
                        o = other.parts[j]
                        path = other.path if np.hypot(*(other.path[0] - tip)) < np.hypot(*(other.path[-1] - tip)) else other.path[::-1]
                        if np.hypot(*(path[0] - tip)) > 8 or abs(o.row - p.row) > 1 or not o.on:
                            continue
                        go = path[np.hypot(path[:, 0] - tip[0], path[:, 1] - tip[1]) <= 24]
                        dx, dy = go[-1] - path[0]
                        way = 1 if dy > 0 else -1
                        if abs(dy) < 12 or abs(dx) > .6 * abs(dy) or (o.row - p.row) * way < 0 or o.row == p.row and len(other.parts) < 2:
                            continue
                        at.setdefault(p, {})[side] = way
                        off += [(p, o)] * (o.row == p.row)
                        break
            for p, ends in at.items():
                new = [(t, x, c, False) for t, x, c in corner_pieces(p.q, ends)] or [(t, x, c, False) for e in ends.items() for t, x, c in corner_pieces(p.q, dict([e]))]
                if new:
                    p.cand = p.cand + new
                    p.refresh()
                    ln.links = [ln.joined(a, b) for a, b in zip(ln.parts, ln.parts[1:])]
                    ln.runs = [ln.run(a, b) for a, b in zip(ln.parts, ln.parts[1:])]
                    for q, o in off:
                        if q is p:
                            o.on = False
                            self.cornered.append((ln, p, o))

    def sides(self):
        """`/∧` or `V/`: an edge with 60 dots of open white at its right is an outline and takes `/∧`, every other one `V/`"""
        at = {}
        for ln in self.lines:
            for p in ln.parts:
                at.setdefault(p.row, []).append((p.q[:, 0].min(), id(ln)))
        for ln in self.lines:
            if not getattr(ln, "calm", False) or not any(c[0] in DOUBLE for p in ln.parts for c in p.cand):
                continue
            gap = [min([x - p.q[:, 0].max() for x, who in at[p.row] if who != id(ln) and x > p.q[:, 0].max()], default=999) for p in ln.parts if any(c[0] in DOUBLE for c in p.cand)]
            drop = "V/" if np.median(gap) > 60 else "/∧"
            for p in ln.parts:
                p.cand = [c for c in p.cand if c[0] != drop] or p.cand
                p.refresh()
            ln.relink()
            ln.open_side = float(np.median(gap))
        calm = [ln for ln in self.lines if hasattr(ln, "open_side")]
        for a in calm:
            for b in calm:
                if a.open_side > 60 or b.open_side <= 60:
                    continue
                mine, theirs = ({p.row: p.q[:, 0] for p in ln.parts} for ln in (a, b))
                near = [r for r in mine if r in theirs and max(mine[r].min(), theirs[r].min()) - min(mine[r].max(), theirs[r].max()) <= NET]
                if len(near) > 2:  # `V/ /∧` side by side through three rows is a net: the one with less white at its right is drawn with one stroke a row
                    for p in a.parts:
                        p.cand = [c for c in p.cand if c[0] not in DOUBLE] or p.cand
                        p.refresh()
                    a.relink()
                    break

    def solve(self, rounds=6, say=None):
        self.sides()
        self.join()
        self.corner()
        self.meetings()
        self.close_tips()
        self.closers()
        self.order()
        for ln in self.lines:
            ln.pick, _ = ln.solve([np.zeros(len(p.cand)) for p in ln.parts])  # each line for itself
        self.held = {}
        if self.keep:
            self.rest()
        last = None
        for n in range(rounds):
            if n < 4:
                self.settle()
            if n < 5:
                self.tie()
            total = 0.0
            if n < 4:
                self.unbox()
            self.tally()
            for ln in (self.lines if n % 2 == 0 else self.lines[::-1]):
                self.pushed = self.push(ln)
                self.flats = self.flat_texts(ln)
                ln.pick, c = ln.solve([self.extra(ln, k) if p.on else np.zeros(len(p.cand)) for k, p in enumerate(ln.parts)])
                total += c
                now = self.marks_of(ln)
                self.sum += now - self.used[id(ln)]
                self.used[id(ln)] = now
            if say:
                say(f"round {n + 1}: {total:.0f}")
            if last is not None and abs(last - total) < 1:
                break
            last = total
        self.uncorner()
        self.yields()
        self.clear()
        return total

    def unbox(self):
        """The side of a body that turns, in and out again, came back as four and five `|` in one column: each stood only a little beside its path, and a change of mark is dear.
        Where that happens, and only there, standing beside the path costs more. Hair, limbs, `taut` cloth and a straight slope laid in two blocks are left as they are."""
        for ln in self.lines if WHITE.on else ():
            if not isinstance(ln, Line) or ln.soft or ln.calm or ln.exact or ln.named or ln.loose > 6 or not (runs := ln.stiff(4, 7)):
                continue
            turn = {p.row: v for p, v in zip(ln.parts, swing([(p.row, p.q) for p in ln.parts]))}
            for p in ln.parts:
                if not p.unboxed and any(a <= p.row <= b and max(turn[r] for r in range(a, b + 1)) >= .5 for a, b, _ in runs):
                    p.unboxed = True
                    p.cand = [(t, x, c + (SET["box"] * max(0.0, abs(float(p.q[:, 0].mean() - x - pen(t)[0].mean())) - 1.5) if st else 0.0), st) for t, x, c, st in p.cand]

    def uncorner(self):
        """an upright that made room for a corner which the flat line did not take in the end stands again"""
        for ln, p, o in self.cornered:
            t = ln.now_at(p)
            if p.on and t and not o.shut:
                o.on = not set(t[:1] + t[-1:]) & set("".join(AT.values()))
                o.shut = not o.on  # the corner stands there for it: nothing is left out

    def anew(self, lines, new=(), rounds=2):
        """these lines once more, everything else as it stands now. Their marks stay and only find back to their places; the parts `new` are chosen freely"""
        self.order()
        self.settle()
        self.tie()
        self.tally()
        for _ in range(rounds):
            for ln in lines:
                self.pushed = self.push(ln)
                self.flats = self.flat_texts(ln)
                same = [0.0 if any(p is q for q in new) or not p.on else np.array([BIG / 10 * (c[0] != p.cand[i][0]) for c in p.cand]) for p, i in zip(ln.parts, ln.pick)]
                ln.pick, _ = ln.solve([(self.extra(ln, k) if p.on else np.zeros(len(p.cand))) + v for (k, p), v in zip(enumerate(ln.parts), same)])

    def yields(self):
        """A flat piece that lies on a stroke of another line gives way by its LENGTH: it ends where the stroke stands and goes on behind it (`|＿＿＿`, `￣＼￣`; 304 of 400 finished works
        have a flat line against a stroke, 67 one on both sides of it). What finds no room at the very top or foot of its row stands as `＿` in the row above, as `￣` in the row below.
        Before, one of the two went out as a whole, or the stroke was pushed off its path."""
        flat = lambda it: isinstance(it[1], Line) and not it[1].parts[it[2]].cand[it[1].pick[it[2]]][3] and bool(self.now(it)[0]) and self.now(it)[0] not in LADDER and not it[1].parts[it[2]].bow
        self.order()
        cut, beside = {}, {}
        for r, row in self.by_row.items():
            for i, a in enumerate(row):
                for b in row[i + 1:]:
                    lap = min(self.now(a)[2], self.now(b)[2]) - max(self.now(a)[1], self.now(b)[1])
                    if not (flat(a) or flat(b)) or lap <= ROOM and not (one := next((q for q, p in ((a, b), (b, a)) if flat(q) and self.aside(q, p)), None)):
                        continue
                    if lap > ROOM:
                        one = a if not flat(b) or flat(a) and self.dearer(b, a) else b
                    cut[id(one[1]), one[2]] = r, one[1], one[2]
                    for it in (a, b):
                        beside[id(it[1])] = it[1]
        if not cut:
            return
        for r, ln, k in cut.values():
            ln.parts[k].on = False
        pushed = [p for ln in beside.values() for p, i in zip(ln.parts, ln.pick) if p.cand[i][2] > min(c[2] for c in p.cand) + 3]
        self.anew([ln for ln in beside.values() if any(p.on for p in ln.parts)], pushed)  # the strokes go back to where they belong, now that nothing pushes them
        fresh = []
        for r, ln, k in sorted(cut.values(), key=lambda t: (t[0], t[1].parts[t[2]].mid)):
            fresh += self.fitted(ln, k)
        self.lines += fresh
        self.anew([ln for ln in [*beside.values(), *fresh] if any(p.on for p in ln.parts)], [ln.parts[k] for _, ln, k in cut.values()] + [ln.parts[0] for ln in fresh])

    def aside(self, one, two):
        """did the flat piece `one` take a worse place or worse marks because its best would lie on `two`?"""
        p, (_, a, b) = one[1].parts[one[2]], self.now(two)
        t, x, c, _ = min(p.cand, key=lambda v: v[2])
        return np.ptp(p.q[:, 0]) >= LONG and min(x + width(t), b) - max(x, a) >= 1 and p.cand[one[1].pick[one[2]]][2] > c + 1

    def dearer(self, a, b):
        """two flat pieces lie on each other: would more of the drawing be lost if `a` gave way than if `b` did?"""
        def loss(one, two):
            q, (_, x0, x1) = one[1].parts[one[2]].q, self.now(two)
            under = (q[:, 0] > x0) & (q[:, 0] < x1)
            his = two[1].parts[two[2]].q
            far = sum(min(9.0, float(np.hypot(his[:, 0] - x, his[:, 1] - y).min())) for x, y in q[under])
            left = max((np.ptp(v) for v in np.split(q[:, 0], np.flatnonzero(np.diff(under.astype(int))) + 1) if len(v) and not x0 < v.mean() < x1), default=0)
            _, a, b = self.now(one)
            return 0 if b - a <= 12 else far + (200 if left < 12 else 0)  # for a single `-` no other line is cut; who would go as a whole stays
        return loss(a, b) > loss(b, a)

    def free(self, r, x0, x1, but=None):
        """the free stretches of a row between two places: [(from, to)]"""
        taken = sorted((a, b) for it in self.by_row.get(r, ()) if it[1].parts[it[2]].on and it[1].parts[it[2]] is not but for _, a, b in [self.now(it)] if b > a)
        out, at = [], 0
        for a, b in [*taken, (self.cols, self.cols)]:
            if a > at:
                out.append((at, a))
            at = max(at, b)
        return [(a, b) for a, b in out if b > x0 and a < x1]

    def fitted(self, ln, k):
        """the flat part `k` of a line laid anew into what is free of its row -> the pieces beside it that carry the rest"""
        p, more = ln.parts[k], []
        q = p.q if p.q[0, 0] <= p.q[-1, 0] else p.q[::-1]
        r, xs, high = p.row, q[:, 0], q[:, 1] - p.row * ROW

        def lay(q, r, a, b):
            """candidates for the points `q` between the dots `a` and `b` of row `r`"""
            every = []
            for less in (0, 3, 6):  # the ends of the stretch may stay bare, at a price
                s = q[(q[:, 0] >= a - 2 + less) & (q[:, 0] <= b + 2 - less)] if less else q
                if len(s) < 4 or np.ptp(s[:, 0]) < 5 and np.ptp(s[:, 1]) < 8:
                    break
                c = [(t, x, c + BARE * less + beside(t, x, s), False) for t, x, c in flat_pieces(s, 60, 3, seam=SET["seam"]) if "＜" not in t] if np.ptp(s[:, 0]) > 7 else []  # beside a stroke the lower arm of `＜⌒` is a stroke of its own
                if np.ptp(s[:, 0]) <= 30 and np.ptp(s[:, 1]) >= 8:
                    c += [(*v, True) for v in steep_pieces(s, ln.loose, ln.allow, ln.bias, 8)]
                crack = lambda t, x: 3.0 * ((0 < x - a < 5) + (0 < b - x - width(t) < 5))  # right against the stroke, `|＿＿＿`, or well away from it: a crack of three dots is filled with a speck
                c = [(t, x, v + crack(t, x), steep) for t, x, v, steep in c] + [(t, y, v + .3 * abs(y - x), False) for t, x, v, steep in c if not steep for y in (a, b - width(t)) if 0 < abs(y - x) <= 4]
                every += [v for v in c if a <= v[1] and v[1] + width(v[0]) <= b and v[0].strip()]
            low = min((v[2] for v in every), default=0)
            return sorted((v for v in every if v[2] < low + 7), key=lambda v: v[2])

        def part(at, r, q, cand):
            new = Part(r, q, cand, at)
            new.bent, new.way = 0.0, direction(q, r)
            return new
        def cuts(mask):
            """the runs of True in a mask, as index ranges"""
            return [v for v in np.split(np.arange(len(mask)), np.flatnonzero(np.diff(mask.astype(int))) + 1) if len(v) and mask[v[0]]]
        open_ = np.zeros(len(q), bool)
        for a, b in self.free(r, xs.min(), xs.max(), p):
            open_ |= (xs >= a) & (xs <= b)
        gone, here = np.ones(len(q), bool), np.ones(len(q), bool)  # not drawn yet; to be drawn in its own row
        for near, way, at in ((high <= 4, -1, ROW - 1.5), (high >= ROW - 4, 1, 1.0)):  # at the rim of the row, and strokes take a good part of it: the whole stretch goes into the row beside, where it lies as high
            for s in cuts(near):
                if np.ptp(xs[s]) < 20 or (~open_[s]).sum() / len(s) * np.ptp(xs[s]) < 14 or not 0 <= r + way < self.rows:
                    continue
                t = q[s].copy()
                t[:, 1] = (r + way) * ROW + at
                for a, b in self.free(r + way, t[0, 0], t[-1, 0]):
                    u = (t[:, 0] >= a) & (t[:, 0] <= b)
                    if u.sum() > 3 and np.ptp(t[u, 0]) >= max(14, .6 * np.ptp(xs[s])) and (c := lay(t[u], r + way, a, b)):
                        more.append((r + way, t[u], c))
                        gone[s[u]] = here[s[u]] = False
        runs = []
        for a, b in self.free(r, xs.min(), xs.max(), p):
            for s in cuts((xs >= a) & (xs <= b) & here):
                if len(s) > 3 and (np.ptp(xs[s]) >= 9 or np.ptp(high[s]) >= 8) and (c := lay(q[s], r, a, b)):
                    runs.append((np.ptp(xs[s]), s, c))
        runs = sorted((t for t in runs if t[0] >= min(20, .6 * np.ptp(xs[here]))), key=lambda t: -t[0])  # half a stretch, too short to be read as this line, is a dash in the air
        for n, (_, s, c) in enumerate(runs):
            gone[s] = False
            if n:
                more.append((r, q[s], c))
            else:
                ln.parts[k] = part(ln, r, q[s], c)
        if not runs:
            ln.parts[k].on, ln.parts[k].shut = False, bool(more) or np.ptp(xs) < 14 and np.ptp(high) < 9  # the mere tip of a line under another stroke is no loss
            laps = [(min(b, xs.max()) - max(a, xs.min()), it[1].name) for it in self.by_row.get(r, ()) if it[1].parts[it[2]].on for _, a, b in [self.now(it)]]
            if not ln.parts[k].shut and laps and max(laps)[0] > 0:
                self.lost[r, ln.name] = (max(laps)[1], round(max(laps)[0]))
        lost = [s for s in cuts(gone) if np.ptp(xs[s]) >= 20]
        self.short += [(r, ln.name, round(xs[s[0]]), round(xs[s[-1]])) for s in lost] if runs or more else []
        ln.links = [ln.joined(a, b) for a, b in zip(ln.parts, ln.parts[1:])]
        ln.runs = [ln.run(a, b) for a, b in zip(ln.parts, ln.parts[1:])]
        ln.pick[k] = min(range(len(ln.parts[k].cand)), key=lambda i: ln.parts[k].cand[i][2])
        if runs:
            self.by_row.setdefault(r, []).append((ln.parts[k].mid, ln, k))
        out = []
        for r, s, c in more:
            new = copy.copy(ln)
            new.parts, new.turns = [part(new, r, s, c)], set()
            new.rest = True
            new.relink()
            out.append(new)
            self.by_row.setdefault(r, []).append((new.parts[0].mid, new, 0))
        return out

    def clear(self):
        """Where two pieces still lie on each other, the row end of the weaker line gives way; the lines the tool has set itself go first."""
        weak = lambda it: not getattr(it[1], "auto", False)
        for _ in range(12):
            hit = False
            self.order()
            for r, row in self.by_row.items():
                laps = [(min(weak(a), weak(b)), a, b, self.now(a)[2] - self.now(b)[1]) for a, b in zip(row, row[1:]) if self.now(a)[2] > self.now(b)[1]]
                if not laps:
                    continue
                hit = True
                _, a, b, lap = min(laps, key=lambda q: (q[0], -q[3]))  # the widest first: when that one is out of the way the narrow ones find room
                pick = min((a, b), key=lambda it: (weak(it), isinstance(it[1], Put), len(it[1].parts) if it[2] not in (0, len(it[1].parts) - 1) else 0, len(it[1].parts)))
                if lap <= 2 and self.squeezed(row, a, b, int(lap)):  # one or two dots: a piece moves over, no line is lost for that
                    continue
                if self.shoved(row):
                    continue
                if self.narrowed(row, a, b):  # another mark of the same line, or the same one a few dots aside, beats a hole in it
                    continue
                pick[1].parts[pick[2]].on = False
                self.lost[r, pick[1].name] = ((b if pick is a else a)[1].name, int(lap))
            if not hit:
                return

    def shoved(self, row, most=ROOM):
        """pieces of a row that share three dots at most make room for each other, all together and each as little as it can: written numbers are often off by a dot or two, and a dropped piece is a hole.
        A row of a piece of several rows gives two dots at most, the face and what is nailed only when nothing else helps"""
        if max(self.now(a)[2] - self.now(b)[1] for a, b in zip(row, row[1:])) > most:
            return False
        ways = self.shifts(row, most)
        if ways is None:
            return False
        for (_, ln, k), d in zip(row, ways):
            if d:
                p = ln.parts[k]
                t, x, c, steep = p.cand[ln.pick[k]]
                p.cand = [*p.cand, (t, x + d, c, steep)]
                p.refresh()
                ln.pick[k] = len(p.cand) - 1
                self.nudged[p.row, ln.name] = self.nudged.get((p.row, ln.name), 0) + d
        return True

    def shifts(self, row, most=3, blank=3.0, nails=True):
        """the cheapest shift of every piece of a row at which none lies on another; `blank` = what a gap in white costs that cannot be written. nails=False: what is nailed stays"""
        best = {0: (0.0, [])}  # end of the piece before -> (cost, shifts so far)
        for it in row:
            ln, k, (t, x, _) = it[1], it[2], self.now(it)
            put = isinstance(ln, Put)
            face = re.match("eye|iris|lash|brow|nose|mouth|lip|jaw|chin|cheek", ln.name.lower())
            dear = (8 if face else 5 if getattr(ln, "nail", False) else 1) if put else 2
            far = 0 if put and not nails and getattr(ln, "nail", False) else min(most, 2) if put and len(ln.parts) > 1 or face or not put else most
            cls, new = self.tone_of.get((id(ln), k, 0), "none"), {}
            for d in range(-far, far + 1):
                for end, (c, way) in best.items():
                    gap = x + d - end
                    if gap < 0:
                        continue
                    q = c + dear * abs(d) ** 1.5 + (0 if not gap or cls != "none" or fits("none", gap, not way) else blank)
                    if (e := x + d + width(t)) not in new or new[e][0] > q:
                        new[e] = q, [*way, d]
            if not new:
                return None
            best = new
        return min(best.values())[1]

    def narrowed(self, row, a, b, far=6):
        """two pieces lie on each other: the next choice of one of them that is free of both its neighbours, near its place"""
        best = None
        for it in (a, b):
            ln, k, n = it[1], it[2], row.index(it)
            if isinstance(ln, Put) or ln.parts[k].cand[ln.pick[k]][0] in LADDER:
                continue
            lo = self.now(row[n - 1])[2] if n else 0
            hi = self.now(row[n + 1])[1] if n + 1 < len(row) else self.cols
            mark, here, cost, steep = ln.parts[k].cand[ln.pick[k]]
            aside = min(max(here, lo), hi - width(mark))
            if lo <= aside and 0 < abs(aside - here) <= far and all(c[:2] != (mark, aside) for c in ln.parts[k].cand):
                ln.parts[k].cand = [*ln.parts[k].cand, (mark, aside, cost + 2, steep)]
                ln.parts[k].refresh()
            for i, (t, x, c, _) in enumerate(ln.parts[k].cand):
                if t and lo <= x and x + width(t) <= hi and abs(x - here) <= far:
                    q = c - cost + abs(x - here) + (3 if getattr(ln, "auto", False) else 4)
                    if best is None or q < best[0]:
                        best = q, ln, k, i
        if best:
            best[1].pick[best[2]] = best[3]
        return bool(best)

    def squeezed(self, row, a, b, lap):
        """one of two pieces that share a dot or two goes aside, when there is room behind it"""
        for it, step in ((b, lap), (a, -lap)):
            ln, k = it[1], it[2]
            i = ln.pick[k] + step
            if not isinstance(ln, Put) or not 0 <= i < len(ln.parts[k].cand):
                continue
            n = row.index(it) + (1 if step > 0 else -1)
            if 0 <= n < len(row) and (self.now(it)[2] + step > self.now(row[n])[1] if step > 0 else self.now(it)[1] + step < self.now(row[n])[2]):
                continue
            ln.pick[k] = i
            return True
        return False

    def text(self):
        self.order()
        self.settle()
        out = []
        self.gaps = []
        for r in range(self.rows):
            s, x, last, before = "", 0, "", None  # before = the piece at the left, last = its text
            for it in self.by_row.get(r, []):
                t, a, b = self.now(it)
                fade = self.fade_of(before, it)
                if any(fade) and a - x >= width(fade[0] + fade[1]):
                    w = a - x - width(fade[0] + fade[1])
                    cls = self.tone_of.get((id(it[1]), it[2], 0), "none") if before and all(f in FOLD for f in fade if f) else "none"
                    g = filling(cls, w, not before, fade[0] or last, fade[1] or t)
                    self.gaps.append((r, x, w, cls, width(g) - w))
                    s += fade[0] + g + fade[1]
                    x += width(fade[0] + g + fade[1])
                w = a - x
                if w > 0:
                    cls = self.tone_of.get((id(it[1]), it[2], 0), "none") if before else "none"
                    g = filling(cls, w, not before, last, t)
                    self.gaps.append((r, x, w, cls, width(g) - w))
                    s += g
                    x += width(g)
                s += t
                x += width(t)
                last, before = t, it
            out.append(s)
        return out


def draw(rows, zoom=1, cols=None):
    w = cols or max([width(r) for r in rows] + [1]) + 8
    im = Image.new("L", (w, ROW * len(rows)), 255)
    d = ImageDraw.Draw(im)
    for i, r in enumerate(rows):
        x = 0
        for c in r:
            d.text((x, i * ROW + 1), c, fill=0, font=FONT)
            x += char_width(c)
    return im if zoom == 1 else im.resize((round(im.width * zoom), round(im.height * zoom)), Image.LANCZOS)
