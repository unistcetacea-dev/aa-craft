"""What kind of eye is it, and which single glyph lies on which place of it: angles of the lid, sides of the iris, the job of the lash row.
Taken over from the older skill together with its pool of eye glyphs (built by split/eyes/build_kind.py, not by hand)."""
import heapq
import json
import math
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

RES = Path(__file__).resolve().parent.parent / "resources"
FONT = ImageFont.truetype(str(RES / "HeadKasen-Web.ttf"), 16)
LINE_HEIGHT = 18
REFUSED = "not yet: "


@lru_cache(maxsize=1)
def steps() -> dict:
    return {"parts": {"eyes": json.loads((RES / "eyes.json").read_text(encoding="utf-8"))["kinds"]}}


@lru_cache(maxsize=1)
def lash_habits() -> dict:
    return json.loads((RES / "eyes.json").read_text(encoding="utf-8"))["lashes"]


def str_width(font: ImageFont.FreeTypeFont, s: str) -> int:
    return int(round(sum(font.getlength(c) for c in s)))


def render_token_bitmap(font: ImageFont.FreeTypeFont, tok: str, ink_thresh: int = 185):
    """
    Renders `tok` at (x=4, y=1) in an `(adv_w + 8) x 18` grayscale cell so overhanging
    glyphs are captured accurately. Coordinates in `ink_pts` are relative to `x=0` of `tok`.
    """
    adv_w = max(1, str_width(font, tok))
    pad_x = 6
    im = Image.new("L", (adv_w + pad_x * 2, LINE_HEIGHT), 255)
    dr = ImageDraw.Draw(im)
    dr.text((pad_x, 1), tok, fill=0, font=font)
    px = im.load()
    pts = []
    for y in range(LINE_HEIGHT):
        for x in range(adv_w + pad_x * 2):
            if px[x, y] < ink_thresh:
                pts.append((x - pad_x, y))
    if not pts:
        bbox = (0, 0, 0, 0)
    else:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        bbox = (min(xs), min(ys), max(xs), max(ys))
    return {
        "tok": tok,
        "adv_w": adv_w,
        "bbox": bbox,
        "pts": pts,
        "im": im,
        "pad_x": pad_x,
    }


def lid_bar(font, ch: str):
    """(x, y) where the lowest long horizontal stroke of a glyph starts: the eyelid. Above it is lash, below it iris."""
    w = str_width(font, ch)
    im = Image.new("L", (w, LINE_HEIGHT), 255)
    ImageDraw.Draw(im).text((0, 1), ch, fill=0, font=font)
    px = im.load()
    for y in range(LINE_HEIGHT - 1, -1, -1):
        run = 0
        for x in range(w):
            run = run + 1 if px[x, y] < 128 else 0
            if run >= 7:
                return x - 6, y
    return None


def lash_line(font, text: str) -> list[tuple[int, int]]:
    """
    The line a lash string draws, as (x, y) pixels: from the lowest ink at the left end to the right end,
    travelling along strokes that touch. Horizontal strokes are cheap, blank pixels are dear, so the line
    does not hop onto a stroke that is not joined to it.
    """
    w, h = str_width(font, text), LINE_HEIGHT
    im = Image.new("L", (w, h), 255)
    ImageDraw.Draw(im).text((0, 1), text, fill=0, font=font)
    px = im.load()
    cost = {}
    for y in range(h):
        x = 0
        while x < w:
            e = x
            while e < w and px[e, y] < 128:
                e += 1
            for k in range(x, e):
                cost[k, y] = 0.55 if e - x >= 5 else 0.7 if e - x >= 3 else 0.85 if e - x == 2 else 1.25
            x = e + 1
    if not cost:
        return []
    a, b = min(x for x, _ in cost), max(x for x, _ in cost)
    start = (a, max(y for x, y in cost if x == a))
    bar = lid_bar(font, text[0])
    if bar and bar[0] <= a + 4:  # `芯` `芥` `笊`: start on the eyelid stroke, not on a leg below it
        start = bar
    low = max(y for x, y in cost if x >= b - 2)  # `ミ` and `ｋ` close the eye with their lowest stroke
    dist, prev, heap, best = {start: 0.0}, {}, [(0.0, start)], None
    while heap:
        d, (x, y) = heapq.heappop(heap)
        if d > dist[x, y]:
            continue
        if best and d >= best[0]:
            break
        if x >= b - 2 and (x, y) in cost:
            end = d + (b - x) * 1.5 + (low - y if text[-1] in "kｋ" else 0.5 * (low - y) if text[-1] in "ミﾐ" else 0)
            if best is None or end < best[0]:
                best = (end, (x, y))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                n = (x + dx, y + dy)
                if (dx or dy) and a <= n[0] <= b and 0 <= n[1] < h:
                    c = d + (1.0 if dy == 0 else 1.1) * cost.get(n, 2.4) + (0.6 if dx < 0 else 0)
                    if c < dist.get(n, 1e9):
                        dist[n], prev[n] = c, (x, y)
                        heapq.heappush(heap, (c, n))
    path = [best[1]]
    while path[-1] in prev:
        path.append(prev[path[-1]])
    return path[::-1]


def lash_heights(path) -> dict[int, float]:
    cols = {}
    for x, y in path:
        cols.setdefault(x, []).append(y)
    return {x: sum(v) / len(v) for x, v in sorted(cols.items())}


def lash_upper(font, text: str) -> dict[int, float]:
    """The upper edge of a lash string, column by column: the outer points a ball rolling over it would touch (dots, heads of uprights, ends of strokes), and what runs between them."""
    tops, x, ball = {}, 0, 22
    for ch in text:
        for a, b in render_token_bitmap(font, ch)["pts"]:
            tops[x + a] = min(b, tops.get(x + a, 99))
        x += str_width(font, ch)
    if not tops:
        return {}
    dip = [ball - math.sqrt(ball * ball - k * k) for k in range(ball + 1)]
    rest = {c: min(tops[x] + dip[abs(x - c)] for x in tops if abs(x - c) <= ball) for c in range(min(tops) - ball, max(tops) + ball + 1) if any(abs(x - c) <= ball for x in tops)}
    return {x: max(rest[c] - dip[abs(x - c)] for c in range(x - ball, x + ball + 1) if c in rest) for x in range(min(tops), max(tops) + 1)}


def outer_heights(font, ch: str) -> tuple[int, int, int] | None:
    """How high the outer points of one glyph stand, in dots below the top of the row: at its left end, at its peak, at its right end."""
    pts = render_token_bitmap(font, ch)["pts"]
    if not pts:
        return None
    a, b = min(x for x, _ in pts), max(x for x, _ in pts)
    return tuple(min(y for x, y in pts if lo <= x <= hi) for lo, hi in ((a, a + 2), (a, b), (b - 2, b)))


def lash_pieces(font, text: str) -> list[dict]:
    """Per glyph: angle in degrees (+ = rises to the right) and the height (0 top .. 17 bottom) it enters and leaves at."""
    hs, out, x = lash_heights(lash_line(font, text)), [], 0
    for ch in text:
        w = str_width(font, ch)
        pts = [(k, v) for k, v in hs.items() if x <= k < x + w]
        x += w
        if len(pts) < 2:
            continue
        mx, my = sum(k for k, _ in pts) / len(pts), sum(v for _, v in pts) / len(pts)
        slope = sum((k - mx) * (v - my) for k, v in pts) / sum((k - mx) ** 2 for k, _ in pts)
        out.append({"ch": ch, "angle": -math.degrees(math.atan(slope)), "in": pts[0][1], "out": pts[-1][1]})
    return out


def fit_lash(font, text: str, line: list[tuple[float, float]], row: int):
    """(mean distance in dots from the eyelid line, x of the string) at the best horizontal place in `row`."""
    hs, line = lash_heights(lash_line(font, text)), sorted(line)
    x0, x1, best = line[0][0], line[-1][0], None

    def eyelid(x):
        for (xa, ya), (xb, yb) in zip(line, line[1:]):
            if x <= xb:
                return ya + (yb - ya) * (x - xa) / max(xb - xa, 1e-6)
        return line[-1][1]

    first, last = min(hs), max(hs)
    for x in range(int(x0) - first - 10, int(x1) - last + 11):
        d = [abs(y + row * LINE_HEIGHT - eyelid(x + k)) for k, y in hs.items() if x0 <= x + k <= x1]
        if not d:
            continue
        over = len(hs) - len(d)
        miss = max(0, x1 - x0 + 1 - len(d))
        score = sum(d) / len(d) + 0.07 * miss + 0.04 * over
        if best is None or score < best[0]:
            best = (score, sum(d) / len(d), x)
    return best[1:] if best else (float("inf"), 0)


LID_START = (",x", "x", "r", "jI", "ｨ", "抖", "斗")  # single glyphs that can lie on an upper lid: at its first end, along it, at its last end


LID_MID = ("斗", "f", "‐", "-", "笊", "笏", "妥", "芥", "示", "宍", "芹", "竿", "羔", "尖", "劣", "斧", "芯", "ぞ", "抒", "う", "ぅ", "芳", "符", "弃", "灯", "勿", "ｾ", "圷")


LID_END = ("ミ", "㍉", "ﾐ")


IRIS_EDGES = {"ん": ("L", -7, -9, -6, "opens the top", 8), "灯": ("L", -3, -3, -3, "dark top", 1), "f": ("L", -2, -4, 0, "thin top", 9), "{": ("L", 0, 0, 0, "plain", 4), "(": ("L", 0, 0, 0, "plain, round", 9), "（": ("L", 0, 0, 0, "plain, round", 4), "｛": ("L", 0, 0, 0, "plain", 4), "ﾋ": ("L", 0, 0, 0, "plain, closes the floor", 9),
              "V": ("L", 8, 8, 8, "narrow, ends in a point", 25), "代": ("L", 6, 6, 6, "dark", 11), "弋": ("L", 10, 2, 15, "plain", 3), "乂": ("L", 14, 6, 18, "plain, round floor", 10), "う": ("L", 5, 7, -13, "light, open", 7),
              "心": ("R", 11, 18, -5, "goes on outwards", 1), "沁": ("R", 9, 8, -1, "bends like `)`, twice", 4), "狄": ("R", 10, 5, 8, "outer lash too", 2), "寸": ("R", 0, 0, 0, "dark", 1), "}": ("R", 0, 0, 0, "plain", 6), ")": ("R", 0, 0, 0, "plain, round", 9), "）": ("R", 0, 0, 0, "plain, round", 4), "｝": ("R", 0, 0, 0, "plain", 4),
              "ﾘ": ("R", -4, 0, -7, "white inside", 4), "り": ("R", -7, 0, -12, "white inside", 7), "リ": ("R", -7, 0, -10, "white inside", 12), "じ": ("R", -25, -25, -25, "light, round floor", 1), "ソ": ("R", -13, -6, -17, "plain, round floor", 4),
              "ﾂ": ("R", -11, 0, -15, "plain, round floor", 1), "ノ": ("R", -15, -7, -18, "plain", 15), "少": ("R", -30, 13, -22, "pale, flat floor", 1), "沙": ("R", -30, 10, -23, "dark, flat floor", 1),
              "ﾉ": ("R", -7, -3, -12, "plain, narrow", 12), "ｿ": ("R", -8, -4, -12, "plain, narrow, round floor", 4), "ツ": ("R", -11, -3, -18, "pale, round floor", 3), "シ": ("R", -3, 27, -20, "light, flat floor", 4), "〉": ("R", 0, 9, -9, "plain, a corner", 5)}


LOWER_TICK = re.compile(r"[´｀ﾞ'\"’‘ 　.]+|(?:ﾞ[;:]?|[;:]ﾞ)[ﾞ;: 　]*")  # the lower lash, or blush in its place; it is not part of the iris


@lru_cache(maxsize=1)
def lid_strokes(font) -> dict[str, dict[int, float]]:
    """For every single glyph of the lid: how many dots below the top of the row its lid stroke runs, column by column."""
    return {g: lash_heights(lash_line(font, g)) for g in {*LID_START, *LID_MID, *LID_END, "､", "ヾ"}}


def lid_height(lid: list[tuple[float, float]], x: float) -> float:
    k = 0
    while k < len(lid) - 2 and x > lid[k + 1][0]:
        k += 1
    (xa, ya), (xb, yb) = lid[k], lid[k + 1]
    return ya + (yb - ya) * min(1, max(0, (x - xa) / max(xb - xa, 1e-6)))


def fit_strip(font, lid, iris, shift: float, rows: int = 2) -> dict:
    """An eye whose glyph is the iris itself: the lid lies at the top of its row or on the floor of the row above, the iris ends in it.
    `rows` 1: the lid is the upper part of that glyph, 2 to 8 dots down, and nothing stands in the row above."""
    floor, level = max(y for _, y in iris) + shift, sum(y for _, y in lid) / len(lid) + shift
    out = []
    for row in range(max(1, int(floor // LINE_HEIGHT) - 1), int(floor // LINE_HEIGHT) + 1):
        drop, off = row * LINE_HEIGHT + 14 - floor, max(-3 - (level - row * LINE_HEIGHT), level - row * LINE_HEIGHT - (8 if rows == 1 else 4), 0)
        out.append({"score": .5 * off + .25 * max(0, abs(drop) - 1.5), "off": off, "worst": off, "worst_at": .5, "row": row - (rows > 1), "drop": drop, "rows": min(rows, 2), "line": []})
    return min(out, key=lambda q: q["score"], default={})


def iris_shape(iris: list[tuple[float, float]]) -> tuple[float, float, float, float, float]:
    """(middle x, middle y, half width, half height, dots it leans per dot down) of the oval through the left edge, the lowest point and the right edge."""
    (xl, yl), (xr, yr), (xb, yb) = min(iris), max(iris), max(iris, key=lambda p: p[1])
    cx, cy = (xl + xr) / 2, min((yl + yr) / 2, yb - 3)
    return cx, cy, max(3, (xr - xl) / 2), yb - cy, max(-.6, min(.6, (xb - cx) / (yb - cy)))


def iris_edge(shape, y: float, side: int) -> float:
    cx, cy, a, b, lean = shape
    return cx + lean * (y - cy) + side * a * math.sqrt(max(0, 1 - ((y - cy) / b) ** 2))


def iris_sides(iris) -> dict[str, list[tuple[float, float]]]:
    """Its outline as (y, x) from the top down, left and right: as it was read from five points on, otherwise the oval through three."""
    if len(iris) >= 5:
        k = max(range(len(iris)), key=lambda i: iris[i][1])
        return {"L": sorted((y, x) for x, y in iris[:k + 1]), "R": sorted((y, x) for x, y in iris[k:])}
    shape = iris_shape(iris)
    ys = [shape[1] - shape[3] + shape[3] * k / 12 for k in range(25)]
    return {s: [(y, iris_edge(shape, y, k)) for y in ys] for s, k in (("L", -1), ("R", 1))}


def iris_ring(iris) -> list[tuple[float, float]]:
    sides = iris_sides(iris)
    return [(x, y) for y, x in sides["L"]] + [(x, y) for y, x in sides["R"][::-1]]


@lru_cache(maxsize=None)
def outer_ink(font, g: str, side: str) -> dict[int, int]:
    """The outermost ink of a glyph on one side, dot row by dot row: this is what draws the edge of the iris."""
    out = {}
    for x, y in render_token_bitmap(font, g)["pts"]:
        out[y] = min(out.get(y, x), x) if side == "L" else max(out.get(y, x), x)
    return out


def iris_offers(font, iris, p: dict, side: str, first: list[str], most: int = 6) -> tuple[list[str], int]:
    """Glyphs for one edge of the iris in one row, and how many more there are. Ranked by how evenly their outer ink runs along the edge that was read,
    with a little for those the artist sets there often; `first` holds the ones the lid or a leaning iris asks for (ledger C55)."""
    line, top, (lo, hi), cost = iris_sides(iris)[side], p["row"] * LINE_HEIGHT, p["y"], {}
    for g, v in IRIS_EDGES.items():
        if v[0] == side:
            ink = outer_ink(font, g, side)
            off = sorted(ink[y] - lid_height(line, y + top) for y in range(int(lo), int(hi) + 1) if y in ink)
            if len(off) >= 4:  # what the glyph leaves empty at its top or foot is an edge nobody draws
                cost[g] = sum(abs(d - off[len(off) // 2]) for d in off) / len(off) + .15 * (int(hi) - int(lo) + 1 - len(off)) - .2 * math.log(1 + v[5])
    ranked = first + [g for g in sorted(cost, key=cost.get) if g not in first]
    return ranked[:most], max(0, len(ranked) - most)


def leans_out(rows: list[dict]) -> bool:
    """A leaning iris: in its last row the left side still runs on to the left before the floor turns in."""
    (a, m, b), (lo, hi) = rows[-1]["L"], rows[-1]["y"]
    return not rows[-1]["lash"] and (m - a) / (hi - lo) * 2 * LINE_HEIGHT < -1 and b > m


def lid_ways(font, ch: str) -> list[dict[int, float]]:
    """The strokes of a glyph that can lie on a falling lid instead of its lowest one: the upper strokes of `ミ` `ﾐ` (the others then darken the iris top) and the falling arm of `x`."""
    if ch == "x":
        return [{k: 8 + k for k in range(7)}]
    if ch not in "ミﾐ":
        return []
    left, ways = {(x, y) for x, y in render_token_bitmap(font, ch)["pts"]}, []
    while left:
        todo, one = [left.pop()], []
        while todo:
            x, y = todo.pop()
            one.append((x, y))
            near = {(x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)} & left
            left -= near
            todo += near
        ways.append({x: sum(b for a, b in one if a == x) / sum(a == x for a, _ in one) for x in sorted({a for a, _ in one})})
    return sorted(ways, key=lambda w: sum(w.values()) / len(w))[:-1]


def flat_top(font, ch: str) -> tuple[int, int] | None:
    """(first, last) dot of a level bar of eight dots and more right at the top of a glyph, as in `示` `芥` `宍`."""
    pts = set(render_token_bitmap(font, ch)["pts"])
    for y in range(4):
        row = [x for x in range(20) if (x, y) in pts]
        for x in row:
            if all((x + k, y) in pts for k in range(8)):
                return x, max(k for k in row if all((q, y) in pts for q in range(x, k + 1)))
    return None


IRIS_ENDS = frozenset("沁心狄りリﾘ)}｝）ソｿツﾂノﾉ")  # they draw the right side of an iris


def roofs(font, tokens: dict[int, list[tuple[int, str]]], points: list[dict]) -> list[str]:
    """Neighbouring glyphs whose tops form one level bar while the lid under them bends: the eye then has a flat roof instead of an arch, however near each stroke lies."""
    mid, out = (points[0]["lid"][-1][0] + points[1]["lid"][0][0]) / 2, []
    for side, e in enumerate(points):
        rows = {r: [(x, t) for x, t in v if (x + str_width(font, t) / 2 < mid) == (side == 0)] for r, v in tokens.items()}
        for r in [r for r in sorted(rows) if rows[r]][:1]:
            line, run = [(x + sum(str_width(font, c) for c in t[:i]), ch) for x, t in rows[r] for i, ch in enumerate(t)], []
            for x, ch in line + [(0, "")]:
                bar = flat_top(font, ch) if ch else None
                if bar:
                    run.append((ch, x + bar[0], x + bar[1]))
                    continue
                if len(run) > 1:
                    ys = [lid_height(e["lid"], min(max(k, e["lid"][0][0]), e["lid"][-1][0])) for k in range(run[0][1], run[-1][2] + 1)]
                    if max(ys) - min(ys) >= 4:
                        out.append(f"[EYE ROOF] R{r:02d} x {run[0][1]}..{run[-1][2]} `{''.join(q[0] for q in run)}` ({EYE_SIDES[side]}): their top bars stand level side by side, while the lid under them bends {max(ys) - min(ys):.0f} dots. "
                                   "The eye reads the top edge first: keep one such glyph, at the highest place of the lid, and take pointed or slanting tops beside it (`劣` `尖` `符` `斗` before, `ミ` `ﾐ` `x` after)")
                run = []
    return out


def floor_fit(font, tokens: dict[int, list[tuple[int, str]]], points: list[dict]) -> list[str]:
    """An iris of two rows and more: does each side run on from one row into the next, and is the floor closed? Depth alone lets a floor pass that shrinks at once,
    and either side alone lets one pass that shrinks a little on both. Then the rows of an iris: does one end with an iris side where the lid still runs?"""
    out, mid = [], (points[0]["lid"][-1][0] + points[1]["lid"][0][0]) / 2
    for side, e in enumerate(points):
        rows, shape = [], iris_shape(e["iris"])
        for p in [p for p in eye_places(e)[1] if p["row"] > lid_height(e["lid"], shape[0]) // LINE_HEIGHT]:
            ink, text = [], ""
            for x, t in tokens.get(p["row"], []):
                for ch in t:
                    w = str_width(font, ch)
                    if abs(x + w / 2 - shape[0]) <= shape[2] + 3 and ch not in " 　":
                        ink, text = ink + [(x + a, b) for a, b in render_token_bitmap(font, ch)["pts"]], text + ch
                    x += w
            if ink:
                rows.append((p["row"], text, ink))
        for (r, up, a), (s, low, b) in zip(rows, rows[1:]):
            foot, head = [x for x, y in a if 10 <= y <= 16], [x for x, y in b if y <= 6]
            if s != r + 1 or not foot or not head:
                continue
            lt, rt = min(head) - min(foot), 0 if lid_tail(e, r)[1] else max(foot) - max(head)  # under the lid the side of the iris starts anew
            narrow = [f"{n:.0f} dots on its {w}" for n, w in ((lt, "left"), (rt, "right")) if n > 2] if lt > 4 or rt > 5 or min(lt, rt) > 2 else []
            xs = sorted({x for x, _ in b})
            hole = max(((k - j - 1, j) for j, k in zip(xs, xs[1:])), default=(0, 0))
            if narrow or hole[0] > 14:
                out.append(f"[EYE FLOOR] R{s:02d} `{low}` under `{up}` ({EYE_SIDES[side]}): " + " and ".join(filter(None, (narrow and "it starts narrower than the row above, by " + ", ".join(narrow), hole[0] > 14 and f"{hole[0]} dots stand open at x {hole[1] + 1}")))
                           + f". The iris then closes twice, like two bowls. In the row above its sides end at x {min(foot):.0f}" + ("" if lid_tail(e, r)[1] else f" and {max(foot):.0f}")
                           + ": start this row there, within 2 dots, and close the ring, as `乂;;ノツ` under `んう心`: move the glyphs, one more, or wider ones")
        for p in [p for p in eye_places(e)[1] if not p["lash"]]:
            on, hidden = lid_tail(e, p["row"])
            if max(y for _, y in e["iris"]) < (p["row"] + 1) * LINE_HEIGHT + 2:
                continue  # the iris ends in this row: nothing below could close it
            put = [(ch, x + sum(str_width(font, c) for c in t[:i])) for x, t in tokens.get(p["row"], []) if (x + str_width(font, t) / 2 < mid) == (side == 0) for i, ch in enumerate(t) if ch not in " 　"]
            if not hidden or not put:
                continue
            shut = [ch for ch, x in put if ch in IRIS_ENDS and x + str_width(font, ch) > on[0][0] and x < on[-1][0]]
            ink = {(x + a, b) for ch, x in put if ch not in IRIS_ENDS for a, b in render_token_bitmap(font, ch)["pts"]}
            under_it = [x for r, _, a in rows for x, y in a if r == p["row"] + 1 and y <= 6]
            foot = [x for r, _, a in rows for x, y in a if r == p["row"] and 10 <= y <= 16]
            again = any(c in IRIS_ENDS for r, t, _ in rows if r == p["row"] + 1 for c in t)
            if shut and (not again or foot and abs(max(foot) - max(under_it)) <= 3):
                continue  # this row closes the iris and nothing below closes it a second time, or the row below goes on from its foot: finished eyes have `心` `ｿ` `)` there
            kept = sum(any((x + k, round(y) - p["row"] * LINE_HEIGHT) in ink for k in range(-5, 6)) for x, y in on) / len(on)
            if kept < .5:
                out.append(f"[EYE LID] R{p['row']:02d} ({EYE_SIDES[side]}): the row still ends with the lid here, which falls from x {on[0][0]} to {on[-1][0]} and hides the side of the iris; "
                           + (f"`{shut[-1]}` turns in and closes the iris one row too early" if shut else "nothing carries it on") + ". Take marks that fall with it (`ミ` `ﾐ` `x` `ヾ` `､`), and let the iris close in the row below")
    return out


REST_LOW = ("￣", "~", "｀", "´", "`", '"', "'", "ﾞ", "ヾ", "ｰ", "冖")  # finished eyes write what is left of an iris floor with these, each at the height it has in its row
REST_HIGH = ("_", "＿", ",", "､", "二", "-", "=")  # and what is left of a lash with these, in the row above
FALLING, RISING = frozenset("｀`ヾ"), frozenset("´\"'")


def rest_below(e: dict) -> tuple[int, list[tuple[float, float]]]:
    """The end of an iris that hangs a few dots into the row under its own: that row and the floor there as (x, dots below the top of the row). Nothing when the floor ends in its row, or so deep that this is a row of the iris."""
    ring = iris_ring(e["iris"])
    floor, (cx, cy, half, _, _) = max(y for _, y in ring), iris_shape(e["iris"])
    row = int(floor // LINE_HEIGHT)
    if not 1 <= floor - row * LINE_HEIGHT <= 10 or row * LINE_HEIGHT - lid_height(under(e), cx) < 8:
        return row, []
    line = sorted((x, y - row * LINE_HEIGHT) for x, y in ring if y >= cy)
    if len(line) < 2:
        return row, []
    xs = range(math.ceil(max(line[0][0], cx - half)), math.floor(min(line[-1][0], cx + half)) + 1)
    return row, [(x, d) for x in xs for d in [lid_height(line, x)] if d >= -2]


def rest_above(e: dict) -> tuple[int, list[tuple[float, float]]]:
    """The top of a lash that rises a few dots over its row: the row above and the upper edge there as (x, dots below the top of that row). Nothing when the lash keeps to one row, or rises so high that the row above is the lash row."""
    lid = e["lid"]
    top, mean = min(y for _, y in lid), lid_height(lid, iris_shape(e["iris"])[0])
    row = int(top // LINE_HEIGHT)
    edge = (row + 1) * LINE_HEIGHT
    if not 1 <= edge - top <= 11 or lid_height(under(e), iris_shape(e["iris"])[0]) < edge + 3 or mean < edge - 11:
        return row, []
    return row, [(x, y - row * LINE_HEIGHT) for x in range(math.ceil(lid[0][0]), math.floor(lid[-1][0]) + 1) for y in [lid_height(lid, x)] if y < edge - .5]


MIXES = ((4, "almost all lash", "level strokes down to where the lash ends, dark above and below alike"),
         (9, "lash with the top of the iris under it", "level strokes down to where the lash ends, short thin ones below"),
         (14, "a thin edge of lash over half an iris", "level strokes only near the top; below them strokes where the iris is dark, a blank where it shines"),
         (99, "almost all iris", "the lash goes into the row above with small marks, and this row gets characters of the iris"))


LOW_LASH = 4  # dots of white over the lash in its own row that no character shows any more


def last_bar(font, ch: str) -> int | None:
    """height of the lowest level stroke of seven dots and more: there the lash part of a kanji ends"""
    return next(iter(reversed(level_bars(font, ch))), None)


def level_bars(font, ch: str) -> list[int]:
    """heights of all level strokes of seven dots and more, from the top"""
    pts = set(render_token_bitmap(font, ch)["pts"])
    return [y for y in range(LINE_HEIGHT) if any(all((x + k, y) in pts for k in range(7)) for x in range(24))]


def lash_mix(font, e: dict, job: int = 0) -> dict:
    """How the row in which the lash ends is shared between lash and iris, at the middle of the iris: {row, top and end of the lash (dots down), iris (dots left for it), name, how, glyphs whose last level stroke ends with the lash, those that fit its upper edge too first, and with `job` none that does another one; over = the known ones whose first one stands above it}

    A lash whose upper edge lies low in its row (more than 4 dots down) gets no character with a level stroke above it: that stroke is read as the lid."""
    middle = iris_shape(e["iris"])[0]
    end = lid_height(under(e), middle)
    row = int((end - 3) // LINE_HEIGHT)
    end -= row * LINE_HEIGHT
    top = lid_height(e["lid"], middle) - row * LINE_HEIGHT
    iris = max(0, LINE_HEIGHT - end)
    name, how = next((n, h) for most, n, h in MIXES if iris < most + .5)
    bars = {g: last_bar(font, g) for g in LID_MID if is_kanji(g)}
    goal = min(end, 12)  # no kanji of a lash has its last level stroke lower than 11
    near = sorted((g for g, y in bars.items() if y is not None and -5 <= y - goal <= 3), key=lambda g: abs(bars[g] - goal + 1) + abs(level_bars(font, g)[0] - top) / 2)
    jobs = {g: j["n"] for j in steps()["parts"]["eyes"]["jobs"] for g in j["glyphs"]}
    near = [g for g in near if jobs.get(g, job) == job] or near if job else near
    over = [g for g, y in bars.items() if y is not None and level_bars(font, g)[0] < top - 2.5] if top > LOW_LASH else []
    return {"row": row, "top": top, "end": end, "iris": iris, "name": name, "how": how, "glyphs": [] if iris > 14.5 else [g for g in near if g not in over], "over": over}


def rest_offers(font, line: list[tuple[float, float]], marks: tuple, step: int = 9) -> list[tuple[int, int, float, float, list[str]]]:
    """That end stretch by stretch: (x from, x to, height at both ends, the marks whose ink stands there, nearest first)"""
    out, xs = [], [x for x, _ in line]
    n = max(1, round((xs[-1] - xs[0] + 1) / step)) if xs else 0
    for k in range(n):
        part = [p for p in line if xs[0] + (xs[-1] - xs[0]) * k / n <= p[0] <= xs[0] + (xs[-1] - xs[0]) * (k + 1) / n]
        a, b, mid = part[0][1], part[-1][1], sum(y for _, y in part) / len(part)
        cost = {}
        for g in marks:
            ys = [y for _, y in render_token_bitmap(font, g)["pts"]]
            cost[g] = abs((max(ys) if marks is REST_HIGH else (min(ys) + max(ys)) / 2) - mid) + (2 if b - a >= 2 and g in RISING or a - b >= 2 and g in FALLING else 0)
        out.append((part[0][0], part[-1][0], a, b, sorted(cost, key=cost.get)[:3]))
    return out


def rests(font, tokens: dict[int, list[tuple[int, str]]], points: list[dict]) -> list[str]:
    """What hangs over the rows of an eye and was written nowhere. 32 finished eyes whose floor hangs 3 dots or more into the next row: one leaves that row blank; 15 whose lash rises 4 or more: none."""
    out = []
    for side, e in zip(EYE_SIDES, points):
        if e.get("shut") or not any(x0 < e["lid"][-1][0] and x0 + str_width(font, t) > e["lid"][0][0] for v in tokens.values() for x0, t in v):
            continue
        for word, (row, line), least, marks in (("below", rest_below(e), 3, REST_LOW), ("above", rest_above(e), 4, REST_HIGH)):
            deep = [(x, y) for x, y in line if (y >= least if word == "below" else LINE_HEIGHT - y >= least)]
            if len(deep) < 8:
                continue
            ink = {round(x + a) for x, t in tokens.get(row, []) for a, _ in render_token_bitmap(font, t)["pts"]}
            own = tokens.get(row + (-1 if word == "below" else 1), [])
            if not any(x < deep[-1][0] and x + str_width(font, t) > deep[0][0] for x, t in own) or any(deep[0][0] - 2 <= x <= deep[-1][0] + 2 for x in ink):
                continue
            far = max(y for _, y in deep) if word == "below" else LINE_HEIGHT - min(y for _, y in deep)
            say = " | ".join(f"x {a:.0f} {' '.join(g)}" for a, _, _, _, g in rest_offers(font, line, marks))
            out.append(f"[EYE REST] R{row:02d} ({side}): " + (f"the floor of the iris hangs {far:.0f} dots into this row" if word == "below" else f"the lash rises {far:.0f} dots into this row") + " and nothing is written there: the eye looks cut. "
                       f"Write the rest at its height: {say}. Do not make the picture smaller for it")
    return out



EYE_SIDES = ("left", "right")  # as seen on the screen


SIDE_NAMES = {"left": "left eye", "right": "right eye"}


EYE_LOOK = {  # what is read off an eye before any glyph, in this order: word -> how the check list says it
    "open": ("how far it is open", {"closed": "closed", "narrow": "narrow", "half": "half open", "usual": "open as usual", "wide": "wide open"}),
    "corner": ("the outer corner against the inner one", {"up": "outer corner higher", "level": "corners level", "down": "outer corner lower"}),
    "gaze": ("where the eye looks: the side of the white to which the iris has moved", {"left": "looks to the left of the picture", "right": "looks to the right of the picture", "middle": "looks straight", "up": "looks up", "down": "looks down"}),
    "lean": ("how the iris stands: its long axis, and to which side its top leans", {"upright": "iris an upright oval", "round": "iris round", "flat": "iris cut flat by the lid", "left": "top of the iris leans to the left", "right": "top of the iris leans to the right"}),
    "lash": ("the band of the upper lash", {"thin": "thin lash", "usual": "usual lash", "thick": "thick lash"}),
    "under": ("what lies right below that band: a gap before the iris, its dark top, a white light, or a flat strip of iris under a mere line",
              {"apart": "a gap below it, the iris begins lower", "dark": "dark iris right below it", "light": "white light right below it", "strip": "flat iris right under a thin lid"}),
    "iris": ("its colour", {"pale": "pale iris", "mid": "middle iris", "dark": "dark iris"}),
    "shine": ("where the largest white light sits in the iris", {"none": "no light", "left": "light on the left", "right": "light on the right", "middle": "light in the middle", "top": "light at the top"}),
    "rows": ("rows from the lash to the iris floor at the size you want (1: the glyph holds the whole eye, so job 4)", {"1": "one row", "2": "two rows", "3": "three rows", "4": "four rows"}),
}


SHUT_LOOK = {k: EYE_LOOK[k] for k in ("open", "corner")} | {  # the same for a closed eye, which is one line and no iris
    "bend": ("which way the one line of the closed eye bends: `down` hangs (at rest, eyes cast down), `up` arches (a smile), `slant` hardly bends",
             {"down": "a line that hangs", "up": "a line that arches", "slant": "a slanting line"}), "lash": EYE_LOOK["lash"]}


def shut_form(bend: str) -> dict:
    return next((c for c in steps()["parts"]["eyes"]["closed"] if c["bend"] == bend), {})


def shut_lines(t: dict) -> list[str]:
    c = shut_form(t["bend"])
    out = [f"  {c['name']}: {c['when']}", f"  {c['work']}"]
    for r in c["thick" if t["lash"] == "thick" else "light"]:
        out += ["     " + r[0]] + ["     " + q for q in r[1:]] + [""]
    return out[:-1]


SHUT_MARKS = tuple("_ , x z ＝ = ﾆ 二 三 - ｰ ＿ ' ` \" ﾞ ⌒ ^ ￣ ﾐ ミ ヾ ､ f 宍 斧 冖 彡 爻 ＼".split())


def shut_offers(font, e: dict, thick: bool = False, most: int = 7) -> list[dict]:
    """The rows of a closed eye in stretches of about twelve dots, each with the marks whose top lies on it: {row, x, edge: upper | lower, y, offers: [(glyph, dots too low)]}.
    In five closed eyes of finished works the marks follow the UPPER edge of the band as long as it lies in their row, and in the row below, into which the band only hangs, its LOWER edge:
    29 of 45 marks stand within three dots of it, of marks taken at random 14. 22 of the 45 stood in such a list of seven: it helps to look, it does not choose."""
    lid, low, H, out = e["lid"], e["low"], LINE_HEIGHT, []
    x0, x1 = lid[0][0], lid[-1][0]
    n = max(2, round((x1 - x0) / 12))
    for r in range(int(min(y for _, y in lid) // H), int((max(y for _, y in low) - 1) // H) + 1):
        for k in range(n):
            a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
            up, foot = [[lid_height(line, x) - r * H for x in (a, b)] for line in (lid, low)]
            edge = "upper" if -4 <= sum(up) / 2 < H else "lower" if sum(up) / 2 < -4 and 2 <= sum(foot) / 2 <= H else ""
            if not edge:
                continue
            y, got = up if edge == "upper" else foot, []
            for g in SHUT_MARKS:
                if is_kanji(g) and g not in "二三冖" and not (thick and edge == "upper" and abs(up[0] - up[1]) < 4 and max(foot) <= H):
                    continue  # one kanji may stand where a thick band is level and lies whole in the row
                hs = list(tops(font, g).values())
                off = sum(hs) / len(hs) - max(1, sum(y) / 2)
                got.append((abs(off) + abs((hs[-1] - hs[0]) - (y[1] - y[0])) / 4, g, off))
            out.append({"row": r, "x": (a, b), "edge": edge, "y": y, "offers": [(g, o) for _, g, o in sorted(got)[:most]]})
    return out


STEEP_UP, STEEP_DOWN = ("_", ",", "x", "ｨ", "f"), ("i", "x", "ﾐ", "､", "ヽ", ",", "㍉", ")")


def steep_marks(font, p: dict, most: int = 3) -> list[tuple[int, list[tuple[str, float]]]]:
    """Where the lash climbs or falls by thirty degrees and more no kanji lies along it: small marks step along it, each by the height of its top. [(x, [(mark, dots too low)])], a piece about every eight dots.
    In twelve finished faces 66 marks stand at such places, `_ , x f` going up, `x ､ ﾐ` coming down, `)` in the next row; 33 of them are among these three"""
    (a, b), (ya, yb) = p["x"], p["y"]
    if abs(yb - ya) < .577 * (b - a):
        return []
    out, n = [], max(1, round((b - a) / 8))
    for k in range(n):
        u, v = (ya + (yb - ya) * q / n for q in (k, k + 1))
        mid = min(max((u + v) / 2, 1), 17)
        got = []
        for g in STEEP_UP if yb < ya else STEEP_DOWN:
            hs = list(tops(font, g).values())
            off = sum(hs) / len(hs) - mid
            got.append((abs(off) + abs(hs[-1] - hs[0] - v + u) / 6, g, off))
        out.append((round(a + (b - a) * k / n), [(g, o) for _, g, o in sorted(got)[:most]]))
    return out


def line_bend(font, items: dict[int, list[tuple[int, str]]]) -> float:
    """How far the middle of one drawn line stands above its two ends, in dots; negative when it hangs."""
    r0, x0 = min(items), min(x for v in items.values() for x, _ in v)
    im = Image.new("L", (max(x + str_width(font, t) for v in items.values() for x, t in v) - x0 + 4, (max(items) - r0 + 1) * LINE_HEIGHT), 255)
    for r, v in items.items():
        for x, t in v:
            ImageDraw.Draw(im).text((x - x0, (r - r0) * LINE_HEIGHT), t, fill=0, font=font)
    ink = [(x, y) for x in range(im.width) for y in range(im.height) if im.getpixel((x, y)) < 128]
    a, b = min(x for x, _ in ink), max(x for x, _ in ink)
    mean = lambda lo, hi: sum(q := [y for x, y in ink if a + lo * (b - a) <= x <= a + hi * (b - a)]) / max(1, len(q))
    return (mean(0, .2) + mean(.8, 1)) / 2 - mean(.35, .65)


def shut_note(font, t: dict, mine: dict[int, list[tuple[int, str]]]) -> str:
    """What is wrong with a drawn closed eye: an iris under it, several kanji, or a line that bends the other way."""
    dark = [c for v in mine.values() for _, s in v for c in s if re.match("[一-鿿々〆]", c) and c not in "冖二三彡込"]
    if len(dark) > (1 if t["lash"] == "thick" else 0):
        return f"{''.join(dark)!r} makes it look half open: " + ("a thick closed lash takes one kanji, in the middle" if t["lash"] == "thick" else "a closed eye with a light lash takes none")
    bend = line_bend(font, mine)
    if t["bend"] == "up" and bend < 0 or t["bend"] == "down" and bend > 0:
        return f"it bends {'up' if bend > 0 else 'down'} by {abs(bend):.0f} dots, chosen was `{t['bend']}`"
    return ""


def job_of(n: int) -> dict:
    return next((j for j in steps()["parts"]["eyes"]["jobs"] if j["n"] == n), {})


def job_lines(job: dict) -> list[str]:
    out = [f"  {job['n']}. {job['name']}: {job['shows']}. {job['when']}"]
    for p in job["pieces"]:
        out += ["     an eye of another artist's finished work, for the kind only:"] + ["       " + q for q in p["rows"]]
    return out


def one_row() -> dict:
    return steps()["parts"]["eyes"]["one_row"]


def one_row_lines() -> list[str]:
    """The kanji that hold a whole eye, by the form of the iris they draw; the marks before and after them; pairs of the diary."""
    one = one_row()
    out = [f"  eye of one row: {one['say']}"]
    for k in one["kanji"]:
        out.append(f"   {k['form']}: {' '.join(k['glyphs'])}" + (f" (from a list, not seen in works: {' '.join(k['list'])})" if k["list"] else "") + f". {k['note']}")
    for side in EYE_SIDES:
        out.append(f"   {SIDE_NAMES[side]}: before it {' '.join(f'`{m}`' for m in one['before'][side])}, behind it {' '.join(f'`{m}`' for m in one['after'][side])}, or nothing")
    out.append(f"   {one['below']}")
    for p in one["pieces"]:
        out += ["     an eye of another artist's finished work, for the kind only:"] + ["       " + q for q in p["rows"]]
    return out


def iris_box(font, g: str) -> tuple[int, int, int]:
    """(left, right, height of the lid) of a kanji that holds a whole eye: its lowest long bar in the upper half is the lid, the ink below it the iris; -1 = no lid of its own."""
    pts, lid = set(render_token_bitmap(font, g)["pts"]), -1
    for y in range(9):
        lid = max([lid] + [y for x in range(20) if all((x + k, y) in pts for k in range(8))])
    xs = [x for x, y in pts if y > lid]
    return min(xs), max(xs), lid


def one_row_parts(font, side: str, e: dict) -> tuple[list[str], list[tuple[int, int, str]]]:
    """One eye of one row: where each kanji stands when its iris lies on the one that was read, and how much room is left before and after it."""
    one, shape = one_row(), iris_shape(e["iris"])
    row, (x0, x1) = fit_strip(font, e["lid"], e["iris"], 0, 1)["row"], (e["lid"][0][0], e["lid"][-1][0])
    lines, put = [], []
    for k in one["kanji"]:
        at = {}
        for g in k["glyphs"] + k["list"]:
            a, b, _ = iris_box(font, g)
            put.append((row, round(shape[0] - (a + b) / 2), g))
            at.setdefault(put[-1][1], []).append(g)
        lines.append(f"   {k['form']}: " + ", ".join(f"{' '.join(v)} at x {x}" for x, v in sorted(at.items())))
    x = sorted(q[1] for q in put)[len(put) // 2]
    out = [f"  one row, R{row:02d}: lid x {x0:.0f}..{x1:.0f}, middle of the iris x {shape[0]:.0f}, iris {2 * shape[2]:.0f} wide. The kanji is lid and iris at once, so nothing is matched stroke by stroke.",
           "  What kind of iris is it (round, closed below, open to one side, dark, no lid)? Here the iris of each kanji lies on the one you read:", *lines,
           f"  Beside a kanji at x {x}: {max(0, x - x0):.0f} dots to the start of the lid, {max(0, x1 - x - 16):.0f} from the kanji to its end; the outer corner lies {'before' if side == 'left' else 'after'} it. Marks of the diary for this eye, with their widths:"]
    for name, marks in (("before", one["before"][side]), ("after", one["after"][side])):
        out.append(f"   {name}: " + "  ".join(f"`{m}` {str_width(font, m)}" for m in marks) + ", or nothing")
    return out + [f"  R{row + 1:02d}: {one['below']}", f"  R{row - 1:02d}: brow or crease, where the source has one: `--` `___` `''^~￣`"], put


def eye_jobs(text: str, below: bool = True) -> set[int]:
    """What the glyphs of a lash row do, as far as they are sorted; empty for the others. `below`: an iris follows in the next rows."""
    found = {j["n"] for j in steps()["parts"]["eyes"]["jobs"] if set(j["glyphs"]) & set(text)}
    return {4} if found and not below else found or ({1} if re.search(r"[斗f⌒][‐\-]{1,3}[ミ㍉ﾐ]", text) else set())


def type_words(t: dict) -> str:
    look = EYE_LOOK if t.get("job") else SHUT_LOOK
    words = " · ".join(look[k][1][t[k]] for k in look if k in t)
    return words + (f" → job {t['job']}, {job_of(t['job'])['name']}" if t.get("job") else " → one line, no iris") + f" · {t['why']}"


def iris_below(mine: dict[int, list[tuple[int, str]]], top: int) -> bool:
    """Whether anything but a lower lash, a corner or a soft arch stands below the row `top` of one eye."""
    rest = [t for r, items in mine.items() if r > top for _, t in items]
    return any(not LOWER_TICK.fullmatch(t) and not re.fullmatch(r"[込､⌒ﾉノ^´｀'\"冖‐\- 　.]*", t) for t in rest)


def read_type(text: str) -> dict:
    """'open=usual lash=thick ... job=2 => what the eye says, and why this job'"""
    head, _, why = text.partition("=>")
    got = dict(w.split("=", 1) for w in head.split() if "=" in w)
    look = SHUT_LOOK if got.get("open") == "closed" else EYE_LOOK
    need = [*look] if look is SHUT_LOOK else [*look, "job"]
    bad = [f"{k}={got[k]}: one of {' | '.join(look[k][1])}" for k in need if k in got and k != "job" and got[k] not in look[k][1]]
    bad += [f"{k} is missing" for k in need if k not in got] + [f"{k}: no such question" + (" for a closed eye" if need[-1] != "job" else "") for k in got if k not in need]
    if "job" in need and "job" in got and got["job"] not in "1234":
        bad.append(f"job={got['job']}: 1 | 2 | 3 | 4")
    elif "job" in need and got.get("rows") == "1" and got.get("job", "4") != "4":
        bad.append(f"rows=1 job={got['job']}: in an eye of one row the glyph is lid and iris at once, that is job 4")
    if len(why.strip()) < 4:
        bad.append("after `=>`: what this eye says (awake, drowsy, sharp, soft ...)" + (", and why the lash row gets this job" if "job" in need else ", and which way its line goes"))
    if bad:
        raise SystemExit(REFUSED + "\n  ".join(bad))
    return {**{k: got[k] for k in need if k != "job"}, **({"job": int(got["job"])} if "job" in need else {}), "why": why.strip()}


def type_sheet(font, im: Image.Image, boxes: dict, jobs: dict | None = None) -> Image.Image:
    """The eyes cut out of the picture, large; beside them how they look at the size of one to four rows, or diary eyes of the chosen job."""
    rows = []
    for side in EYE_SIDES:
        if side not in boxes or (jobs is not None and side not in jobs):
            continue
        x0, y0, x1, y1 = boxes[side]
        cut, wide = im.crop((x0, y0, x1, y1)), 420 if jobs is None else 260
        cells = [cut.resize((wide, max(1, round(wide * cut.height / cut.width))), Image.LANCZOS)]
        if jobs is None:
            cells += [cut.resize((w, max(1, round(w * cut.height / cut.width))), Image.LANCZOS) for w in (42, 60, 100, 138)]
        else:
            for p in jobs[side]["pieces"]:
                ink = Image.new("RGB", (max(str_width(font, r) for r in p["rows"]) + 8, len(p["rows"]) * LINE_HEIGHT + 4), "white")
                for i, r in enumerate(p["rows"]):
                    ImageDraw.Draw(ink).text((4, 2 + i * LINE_HEIGHT), r, fill=0, font=font)
                cells += [ink.resize((ink.width * 2, ink.height * 2), Image.NEAREST), ink]
            if len(cells) > 7:  # the pairs of one-row eyes: three to a line
                lines = [cells[i:i + 6] for i in range(1, len(cells), 6)]
                block = Image.new("RGB", (max(sum(c.width + 14 for c in line) for line in lines), sum(max(c.height for c in line) + 8 for line in lines)), (225, 225, 225))
                at = 0
                for line in lines:
                    for i, c in enumerate(line):
                        block.paste(c, (sum(q.width + 14 for q in line[:i]), at))
                    at += max(c.height for c in line) + 8
                cells = [cells[0], block]
        rows.append((f"{side}" + ("   large | about one row | two | three | four" if jobs is None else f"   job {jobs[side]['n']}: diary {', '.join(str(p['work']) for p in jobs[side]['pieces'])}, each at x2 and x1"), cells))
    out = Image.new("RGB", (max(sum(c.width + 14 for c in cells) for _, cells in rows) + 14, sum(max(c.height for c in cells) + 34 for _, cells in rows)), (225, 225, 225))
    y = 0
    for name, cells in rows:
        ImageDraw.Draw(out).text((8, y + 4), name, fill=(180, 0, 0), font=font)
        x = 14
        for c in cells:
            out.paste(c, (x, y + 26))
            x += c.width + 14
        y += max(c.height for c in cells) + 34
    return out


# The lash is read by its UPPER edge: that edge is the shape of the eye (where it is highest, whether the corner rises or droops) and it is seen first.
# The lower edge says where the white and the iris begin; it only checks that no long stroke covers the white.


@lru_cache(maxsize=None)
def tops(font, ch: str) -> dict[int, float]:
    """The upper outline of one glyph, column -> dots below the top of the row: dots, heads of uprights, ends of strokes. In a wide glyph its highest point in each third, for between them the eye runs on."""
    pts = render_token_bitmap(font, ch)["pts"]
    if not pts:
        return {}
    a, b = min(x for x, _ in pts), max(x for x, _ in pts)
    if b - a < 9:
        return lash_upper(font, ch)
    w, third = b - a + 1, []
    for i in range(3):
        lo, hi = a + w * i // 3, a + w * (i + 1) // 3 - 1
        y, x = min((y, abs(x - (lo + hi) / 2)) for x, y in pts if lo <= x <= hi)
        third.append(((lo + hi) / 2 if i == 1 else a if i == 0 else b, y))
    return {x: lid_height(third, x) for x in range(a, b + 1)}


@lru_cache(maxsize=None)
def top_bar(font, ch: str) -> tuple[int, int, int] | None:
    """(height, first, last dot) of the highest level stroke of eight dots and more in a glyph. The points above it only thicken the lash; THIS stroke is what the eye reads as the lid."""
    pts = set(render_token_bitmap(font, ch)["pts"])
    for y in range(LINE_HEIGHT):
        run = [x for x in range(24) if all((x + k, y) in pts for k in range(8))]
        if run:
            return y, run[0], next(x for x in range(run[0], 40) if (x + 1, y) not in pts)
    return None


HANGS = 3  # dots its highest level stroke may lie under the lower edge of the lash: 43 of 44 kanji of finished eyes, laid over their sources, keep to it. Inside the lash its height says nothing: 10 of them have it in the lowest quarter


def hangs(font, g: str, p: dict) -> float:
    """how many dots the lid stroke of a glyph lies below the upper edge of the lash on this stretch; 0 when it has none"""
    bar = top_bar(font, g) if len(g) == 1 else None
    return bar[0] - sum(p["y"]) / 2 if bar else 0


def under(e: dict) -> list[tuple[float, float]]:
    """the lower edge of the lash; where it was not read, two dots under the upper one"""
    return e.get("low") or [(x, y + 2) for x, y in e["lid"]]


def eye_places(e: dict) -> tuple[list[dict], list[dict], tuple[float, float]]:
    """What the source does at every place where a glyph can stand: the upper edge of the lash stretch by stretch, the iris edges row by row, and the white left and right of the iris."""
    lid, low, shape = e["lid"], under(e), iris_shape(e["iris"])
    x0, x1, floor = lid[0][0], lid[-1][0], shape[1] + shape[3]
    mids = max(1, math.ceil((x1 - x0 - 19) / 16 - .35))
    cuts = [x0, x0 + 8, *(x0 + 8 + (x1 - x0 - 19) * k / mids for k in range(1, mids)), x1 - 11, x1]
    lash = []
    for a, b in zip(cuts, cuts[1:]):
        r = int(lid_height(lid, (a + b) / 2) // LINE_HEIGHT)
        lash.append({"row": r, "x": (a, b), "y": tuple(lid_height(lid, x) - r * LINE_HEIGHT for x in (a, b)), "low": tuple(lid_height(low, x) - r * LINE_HEIGHT for x in (a, b)),
                     "over": "iris" if min(b, shape[0] + shape[2]) - max(a, shape[0] - shape[2]) > (b - a) / 2 else "white"})
    sides, rows = iris_sides(e["iris"]), []
    top = max(lid_height(low, shape[0]), min(sides["L"][0][0], sides["R"][0][0]))
    for r in range(int(top // LINE_HEIGHT), int((floor - 1) // LINE_HEIGHT) + 1):
        lo, hi = max(r * LINE_HEIGHT, top) + 1, min((r + 1) * LINE_HEIGHT, floor) - 1
        if hi - lo >= 4:
            ends = {s: tuple(lid_height(line, y) for y in (lo, (lo + hi) / 2, hi)) for s, line in sides.items()}
            rows.append({"row": r, "y": (lo - r * LINE_HEIGHT, hi - r * LINE_HEIGHT), **ends, "lash": r == int(lid_height(lid, shape[0]) // LINE_HEIGHT), "floor": hi >= floor - 1.5})
    return lash, rows, (shape[0] - shape[2] - x0, x1 - shape[0] - shape[2])


def white_beside(im, px: int, e: dict) -> list[tuple[int, int]]:
    """Left and right of the iris, out to the end of the lash: (dots of white, dots of dark behind them), looked up in the picture. A black tail beside the iris is ink, no white, though the lash line runs on over it."""
    grey, low, shape, out = np.asarray(im.convert("L")), under(e), iris_shape(e["iris"]), []
    floor = shape[1] + shape[3]
    for x, end, way in ((shape[0] - shape[2], e["lid"][0][0], -1), (shape[0] + shape[2], e["lid"][-1][0], 1)):
        light = []
        for u in np.arange(x - (way < 0), end - (way < 0) / 2, way):
            y = min(lid_height(low, u) + 1, floor - 3)
            part = grey[round(max(0, y) * px):round(floor * px), round(max(0, u) * px):round(max(0, u) * px) + px]
            light.append(part.size == 0 or np.median(part) >= 128)
        rim = next((k for k, v in enumerate(light[:3]) if v), 0)  # up to two dots of the dark rim of the iris
        white = next((k for k, v in enumerate(light[rim:]) if not v), len(light) - rim)
        out.append((white, light[rim + white:].count(False)))
    return out


def lid_tail(e: dict, r: int) -> tuple[list[tuple[int, float]], bool]:
    """How the lash runs on through row `r`, right of the middle of the iris: its points, and whether it hides the side of the iris there. Nothing when it only grazes the row."""
    mid, line = iris_shape(e["iris"])[0], under(e)
    on = [(x, y) for x, y in ((x, lid_height(line, x)) for x in range(math.ceil(mid), math.floor(line[-1][0]) + 1)) if r * LINE_HEIGHT <= y < (r + 1) * LINE_HEIGHT]
    if not on or on[-1][1] - on[0][1] < 6:
        return [], False
    x, y = on[len(on) // 2]
    return on, lid_height(iris_sides(e["iris"])["R"], y) >= x - 4


SIDE_MARKS = (",", "x", ",x", "r", "i", "f", "ｨ", "jI")  # step up to the first kanji
END_MARKS = ("ミ", "㍉", "ﾐ", "x", "k", "､", "ヾ", "ア", "ｱ", "i", ",")  # leave the last one


def edge_words(font, g: str, p: dict) -> tuple[float, str]:
    """how far the long stroke of a glyph lies below the lower edge of the lash there, and what the glyph carries"""
    jobs = {q: j["n"] for j in steps()["parts"]["eyes"]["jobs"] for q in j["glyphs"]}
    hs = list(lash_heights(lash_line(font, g)).values())
    drop = sum(hs) / len(hs) - sum(p["low"]) / 2
    low = hangs(font, g, p)
    return drop, ", ".join(filter(None, ({2: "dark below", 3: "light below"}.get(jobs.get(g), ""), f"LID STROKE {beneath:.0f} UNDER THE LASH" if (beneath := low - (sum(p["low"]) - sum(p["y"])) / 2) > HANGS else f"lid stroke {low:+.0f}" if top_bar(font, g) and len(g) == 1 else "", "flat top" if flat_top(font, g) else "", f"bar {drop:.0f} into the white" if drop > 3 and p["over"] == "white" and len(hs) > 9 else "")))


def stands(font, g: str, p: dict) -> tuple[str, float, str]:
    """one glyph on one stretch of the lash: (glyph, dots too low (+) or too high (-), what it carries)"""
    hs = list(tops(font, g).values())
    return g, (sum(hs[:3]) / 3 - p["y"][0] + sum(hs[-3:]) / 3 - p["y"][1]) / 2, edge_words(font, g, p)[1]


def is_kanji(g: str) -> bool:
    return ("ぁ" <= g < "゛" or "一" <= g < "\uff00") and g != "彡"


@lru_cache(maxsize=1)
def lash_kanji() -> list[tuple[str, float, str, str]]:
    """every kanji of the finished lashes: (kanji, its middle in the row 0..1, the glyph before it, the glyph after it)"""
    out = []
    for text in (t for q in lash_habits()["pairs"] for t in q if t):
        x, wide = 0, str_width(FONT, text)
        for i, g in enumerate(text):
            w = str_width(FONT, g)
            if is_kanji(g):
                out.append((g, (x + w / 2) / wide, text[i - 1] if i else "", text[i + 1:i + 2]))
            x += w
    return out


def likely(mid: float, before: str = "", after: str = "", other: tuple = ()) -> dict[str, float]:
    """How often finished lashes have each kanji at this place (0..1 of the row), beside these neighbours, with these in the lash of the other eye.
    With each face left out, the kanji its artist took is among the first four in 57 of 100 by the place alone, in 74 with the neighbours and the other eye."""
    n = {}
    for g, at, a, b in lash_kanji():
        w = max(0, 1 - abs(at - mid) / .2) + .001
        n[g] = n.get(g, 0) + w * (7 if before and a == before else 1) * (7 if after and b == after else 1)
    whole = sum(n.values())
    for g in other:
        n[g] = n.get(g, 0) + whole / 4
    return n


def usual(p: dict, x0: float, x1: float, most: int = 4, row=(), other: tuple = ()) -> list[str]:
    """the kanji that finished lashes have most often on this stretch; `row` = [(x, glyph)] of this lash that is drawn already"""
    a, b = p["x"]
    left = [g for x, g in row if x + str_width(FONT, g) / 2 < a + 2]
    right = [g for x, g in row if x + str_width(FONT, g) / 2 > b - 2]
    n = likely(((a + b) / 2 - x0) / (x1 - x0), left[-1] if left else "", right[0] if right else "", other)
    return [g for g in sorted(n, key=n.get, reverse=True) if g in LID_MID + LID_START and n[g] > .5][:most]


def reach(font, p: dict, far: float = 3) -> list[tuple[str, float, str]]:
    """Single glyphs whose upper outline goes the way of the upper edge of the lash on this stretch: (glyph, dots too low (+) or too high (-), what it carries)."""
    out = []
    for g in dict.fromkeys((LID_START + SIDE_MARKS if p["at"] == "first" else ()) + LID_MID + (END_MARKS if p["at"] == "last" else ("ミ", "㍉") if p["at"] == "mid" else ())):
        hs = list(tops(font, g).values())
        side = [sum(v) / len(v) - y for v, y in ((hs[:3], p["y"][0]), (hs[-3:], p["y"][1]))]
        if abs(sum(side) / 2) <= far and max(map(abs, side)) <= far + 2.5:
            out.append((g, sum(side) / 2, edge_words(font, g, p)[1]))
    return out


def laid_anywhere(font, p: dict) -> list[tuple[str, float, str]]:
    """For a stretch no glyph fits from end to end: the ones that miss it least"""
    return [(g, o, ", ".join(filter(None, ("bends otherwise", w)))) for g, o, w in reach(font, p, 5)]


LASH_OFFERS = 6  # glyphs shown for one place of the lid


def lash_offers(font, lash: list[dict], job: int = 0, most: int = LASH_OFFERS, row=(), other: tuple = ()) -> list[tuple[list[tuple[str, float, str]], int]]:
    """For every place of one lid the few glyphs worth trying, and how many more reach it. First the height and slope of the upper outline, then whether the long stroke
    covers the white, whether the glyph is usual at this end of a lash, and whether it has stood beside one that the next place offers. `row`: what is drawn of this lash, `other`: the kanji of the other one."""
    at, after = lash_habits()["at"], lash_habits()["next"]
    jobs = {g: j["n"] for j in steps()["parts"]["eyes"]["jobs"] for g in j["glyphs"]}
    x0, x1, pools, out = lash[0]["x"][0], lash[-1]["x"][1], [], []
    for p in lash:
        (a, b), pool = p["x"], {}
        mid, half = ((a + b) / 2 - x0) / (x1 - x0), (b - a) / (x1 - x0) / 2 + .08
        found = reach(font, p) or laid_anywhere(font, p)
        for g, off, what in found:
            seen, hs = at.get(g[0], []), list(tops(font, g).values())
            here = sum(abs(q - mid) <= half for q in seen) / len(seen) if len(seen) > 3 else .3
            if here >= .1 and not (job and p["over"] == "iris" and jobs.get(g, job) != job):
                bar = max(0, edge_words(font, g, p)[0] - 3) if p["over"] == "white" and len(hs) > 9 else 0
                pool[g] = max(0, hangs(font, g, p) - 3) / 2 + abs(off) + abs((sum(hs[-3:]) - sum(hs[:3])) / 3 - (p["y"][1] - p["y"][0])) / 3 + bar / 3 - 2 * here
        pools.append((found, pool))
    for i, (found, pool) in enumerate(pools):
        cost = {}
        for g, c in pool.items():
            for k in (i - 1, i + 1):
                near = sorted(pools[k][1], key=pools[k][1].get)[:most] if 0 <= k < len(lash) and lash[k]["row"] == lash[i]["row"] else []
                c -= not near or any((h[0] in after.get(g[-1], "")) if k > i else (g[0] in after.get(h[-1], "")) for h in near)
            cost[g] = c
        first = sorted(cost, key=cost.get)[:most]
        got = sorted((q for q in found if q[0] in first), key=lambda q: first.index(q[0]))
        if lash[i]["x"][1] - lash[i]["x"][0] > 6:  # four by what finished lashes have there, two by what the edge asks: the edge alone found 5 of 20
            often = [g for g in usual(lash[i], x0, x1, 4, row, other) if not (job and lash[i]["over"] == "iris" and jobs.get(g, job) != job)]
            often = [q for g in often if abs((q := next((q for q in found if q[0] == g), None) or stands(font, g, lash[i]))[1]) <= 12]  # farther off it stands in another row
            got = often + [q for q in got if q[0] not in [g for g, *_ in often]][:most - len(often)]
        out.append((got, len({q[0] for q in found} - {q[0] for q in got})))
    return out


def fit_tops(font, text: str, e: dict, row: int, x: int | None = None) -> tuple[float, float, int, dict[int, float]]:
    """How far the upper outline of a lash string lies from the upper edge of the lash: (mean distance, mean height above (-) or below (+) it, x of the string, its outline). Without x at its best place."""
    hs, lid = lash_upper(font, text), e["lid"]
    if not hs:
        return 99, 0, 0, hs
    a, b, best = lid[0][0], lid[-1][0], None
    for q in [x] if x is not None else range(round(a) - min(hs) - 8, max(round(b) - max(hs) + 9, round(a) - min(hs) - 7)):
        d = [h + row * LINE_HEIGHT - lid_height(lid, q + k) for k, h in hs.items() if a <= q + k <= b]
        if d:
            score = sum(map(abs, d)) / len(d) + .07 * max(0, b - a + 1 - len(d)) + .04 * (len(hs) - len(d))
            if best is None or score < best[0]:
                best = (score, sum(map(abs, d)) / len(d), sum(d) / len(d), q)
    return (*best[1:], hs) if best else (99, 0, 0, hs)


def lowered(font, tokens: dict[int, list[tuple[int, str]]], points: list[dict]) -> list[dict]:
    """The eyes whose lid is drawn below the lash: at the highest stretch every long stroke lies under its lower edge."""
    mid, out = (points[0]["lid"][-1][0] + points[1]["lid"][0][0]) / 2, []
    for side, e in enumerate(points):
        mine = {r: [(x, t) for x, t in v if (x + str_width(font, t) / 2 < mid) == (side == 0)] for r, v in tokens.items()}
        r = next((r for r in sorted(mine) if mine[r]), None)
        if r is None:
            continue
        a, b, peak, seen = e["lid"][0][0], e["lid"][-1][0], min(y for _, y in e["lid"]), []
        for x, t in mine[r]:
            for ch in t:
                w, bar = str_width(font, ch), top_bar(font, ch)
                m = x + w / 2
                if w > 9 and a <= m <= b and lid_height(e["lid"], m) - peak < 4:  # the arch itself, not its two ends
                    seen.append((ch, None if bar is None else bar[0] + r * LINE_HEIGHT - lid_height(under(e), m)))
                x += w
        bars = [d for _, d in seen if d is not None]
        if bars and min(bars) > HANGS:  # inside the band a low stroke is still lash; without any level stroke the points are the lid (`斗`, `笊`)
            out.append({"side": EYE_SIDES[side], "row": r, "glyphs": seen})
    return out


def lash_off(font, tokens: dict[int, list[tuple[int, str]]], points: list[dict]) -> list[dict]:
    """Each glyph of the drawn lash row by itself: how far its upper outline lies from the upper edge of the lash (+ = too low), and how far its long stroke reaches below the lower edge.
    A mean over the whole string hides the one that is off."""
    mid, out = (points[0]["lid"][-1][0] + points[1]["lid"][0][0]) / 2, []
    for side, e in enumerate(points):
        mine = {r: [(x, t) for x, t in v if (x + str_width(font, t) / 2 < mid) == (side == 0)] for r, v in tokens.items()}
        for r in [r for r in sorted(mine) if mine[r]][:1]:
            for x, t in mine[r]:
                bars, at = lash_heights(lash_line(font, t)), 0
                for ch in t:
                    w, on = str_width(font, ch), lambda k: e["lid"][0][0] <= x + at + k <= e["lid"][-1][0]
                    far = [h + r * LINE_HEIGHT - lid_height(e["lid"], x + at + k) for k, h in tops(font, ch).items() if on(k)]
                    bar = [h + r * LINE_HEIGHT - lid_height(under(e), x + k) for k, h in bars.items() if at <= k < at + w and on(k - at)]
                    if len(far) > 2:
                        out.append({"side": EYE_SIDES[side], "row": r, "x": x + at, "ch": ch, "off": sum(far) / len(far), "ends": (sum(far[:3]) / 3, sum(far[-3:]) / 3), "bar": sum(bar) / len(bar) if bar else 0,
                                    "out": min(x + at + w / 2 - e["lid"][0][0], e["lid"][-1][0] - x - at - w / 2) / max(1, e["lid"][-1][0] - e["lid"][0][0]),
                                    "white": abs(x + at + w / 2 - iris_shape(e["iris"])[0]) > iris_shape(e["iris"])[2]})
                    at += w
    return out
