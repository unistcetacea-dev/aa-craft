#!/usr/bin/env python3
"""
AA Maker: draws a picture as line-and-tone AA in the manner of one master.
  eyes   first of all: what kind of eyes these are, then the turn, size and height at which they fit the rows
  eyeparts  after frame: the angles of lid and iris place by place, and the single glyphs that lie there
  lash   the angle and height of every glyph of an eye string
  frame  place a source picture on a canvas of dots x rows, turned when the eyes ask for it
  look   a part of the source, enlarged, with dots and rows written beside it (with --aa the drawing over it)
  steps  what is there and what is still open
  faces  finished faces of the diary whose eyes stand like these; forms: how it closes a chin, a lock, a bust, a finger
  make   plan.txt (paths, pieces, colour areas) -> finished rows, pictures, and what still does not fit; --bare: without any tone
  tone   the tones of the plan into the finished line-art, its strokes stay
  flat   which flat pieces lie on a shallow stretch
  widths which gap widths a tone fills without a leftover
  colour the colour of the source at points (blush: red minus green; which tone a thing asks for)
"""
import argparse
import difflib
import json
import math
import re
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E
import manner as M
import atlas as A
import corner as C2
import strokes as K
import eyekind as Y
import bend
import outline as B
import overlook as O
import proportion as F
import jaw as J
import mouth as MO
import tidy as D
import seat as Z
import say as H
import watch as W
import flat as L
import small as N
import sweep as V

E.SOFT = W.soft
import diary as Q
try:
    import checks as C
except ImportError:
    C = None

for s in (sys.stdout, sys.stderr):
    s.reconfigure(encoding="utf-8", errors="replace")
SMALL = ImageFont.truetype(str(E.RES / "HeadKasen-Web.ttf"), 12)
TONES = {"hair": "::::", "fine": ".:.:", "dense": ":i:i", "black": "ﾆ", "sheer": ". .", "light": ": :", "strokes": "////", "wood": "-_-_", "floor": "三", "none": ""}


def picture(path):
    """a source picture upright, and on white where it is transparent"""
    im = ImageOps.exif_transpose(Image.open(path))
    if im.mode.startswith("I;16"):  # grey in sixteen bits: everything above 255 would be cut to white
        im = Image.fromarray((np.asarray(im).astype(np.uint16) // 257).astype(np.uint8))
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        im = im.convert("RGBA")
        im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im)
    return im.convert("RGB")


def load(folder):
    d = Path(folder)
    meta = json.loads((d / "frame.json").read_text(encoding="utf-8-sig"))
    return d, meta, Image.open(d / "source.png").convert("RGB")


COLOUR = False  # --colour: the sheets show the colour picture although there is a line drawing


def ground(d, src):
    """what lines are read from and measured on: the line drawing when the frame has one; the colour picture is then only for tones"""
    f = Path(d) / "lineart.png"
    if COLOUR or not f.exists():
        return src
    if f not in GROUND:
        GROUND[f] = Image.open(f).convert("RGB")
    return GROUND[f]


GROUND = {}


def spun(x, y, w, h, turn):
    """where a point of a w x h picture lies after the picture was turned clockwise by `turn` degrees (on the larger sheet of `turned`)"""
    t = math.radians(turn)
    c, n = math.cos(t), math.sin(t)
    W, H = w * abs(c) + h * abs(n), w * abs(n) + h * abs(c)
    return W / 2 + (x - w / 2) * c - (y - h / 2) * n, H / 2 + (x - w / 2) * n + (y - h / 2) * c


def turned(im, turn):
    if not turn:
        return im
    w, h = im.size
    t = math.radians(turn)
    c, n = math.cos(t), math.sin(t)
    W, H = math.ceil(w * abs(c) + h * abs(n)), math.ceil(w * abs(n) + h * abs(c))
    ox, oy = (w * abs(c) + h * abs(n)) / 2, (w * abs(n) + h * abs(c)) / 2
    return im.transform((W, H), Image.AFFINE, (c, n, w / 2 - ox * c - oy * n, -n, c, h / 2 + ox * n - oy * c), Image.BICUBIC, fillcolor=(255, 255, 255))


def depth(x, y, quad):
    """how deep points lie inside the turned picture: distance to its nearest side, negative outside"""
    out = None
    for (ax, ay), (bx, by) in zip(quad, quad[1:] + quad[:1]):
        q = ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / math.hypot(bx - ax, by - ay)
        out = q if out is None else np.minimum(out, q)
    return out


def beyond(im, meta):
    """the picture carried on past its own borders, so that the place where it was cut looks like no line"""
    if "box" not in meta:
        return im
    k = im.width / meta["cols"]
    if meta.get("quad"):
        a = np.array(im)
        yy, xx = np.mgrid[0:im.height, 0:im.width]
        ok = depth(xx / k, yy / k, meta["quad"]) > 2 / k
        some = np.flatnonzero(ok.any(1))
        for y in some:
            q = np.flatnonzero(ok[y])
            a[y, :q[0]], a[y, q[-1]:] = a[y, q[0]], a[y, q[-1]]
        if len(some):
            a[:some[0]], a[some[-1]:] = a[some[0]], a[some[-1]]
        return Image.fromarray(a)
    x0, y0, x1, y1 = (round(v * k) for v in meta["box"])
    x0, y0, x1, y1 = max(0, x0 + 2), max(0, y0 + 2), min(im.width, x1 - 2), min(im.height, y1 - 2)
    a = np.array(im)[y0:y1, x0:x1]
    return Image.fromarray(np.pad(a, ((y0, im.height - y1), (x0, im.width - x1), (0, 0)), mode="edge"))


def boxed(im, x0, y0, x1, y1, z, shift=(0, 0), step=1.0):
    """a part of a picture, z pixels for each of its units of `step` source pixels"""
    return im.transform((round((x1 - x0) * z), round((y1 - y0) * z)), Image.AFFINE, (step / z, 0, x0 * step + shift[0], 0, step / z, y0 * step + shift[1]), Image.BICUBIC, fillcolor=(255, 255, 255))


SIDES = ("left", "right")


TOPS = 1.5  # dots below the top of a row: there nearly every kanji of a lash has its highest points, so there the highest point of the source lash belongs


def shut_place(e):
    """where the band of a closed eye lies in the rows, in words"""
    top, foot = map(round, e["y"])
    a, b = top // E.ROW, (foot - 1) // E.ROW
    return f"{e['side']} eye: closed, its band {foot - top} high, " + (f"all inside R{a}, {top - a * E.ROW} below its top" if a == b else f"from R{a} ({top - a * E.ROW} below its top) into R{b} ({foot - b * E.ROW} deep)")


def cmd_eyes(a):
    """What kind of eyes are these, and at which turn, size and height do they fit the rows? The two eyes decide it, before anything is drawn."""
    log = Path(a.save or Path(a.out or "eyes.png").with_name("eyes.json"))
    log.parent.mkdir(parents=True, exist_ok=True)
    kept = json.loads(log.read_text(encoding="utf-8-sig")) if log.exists() else {}
    if a.image and kept.get("image") != str(Path(a.image).resolve()):
        kept = {"image": str(Path(a.image).resolve())}
    if not kept.get("image"):
        raise SystemExit("the first call of eyes needs --image")
    types = kept.setdefault("eye_types", {})
    keep = lambda: log.write_text(json.dumps(kept, ensure_ascii=False), encoding="utf-8")
    if a.is_l or a.is_r or a.mood:
        for n, t in zip(SIDES, (a.is_l, a.is_r)):
            if t:
                types[n] = Y.read_type(t)
        if a.mood:
            types["mood"] = a.mood.strip()
        keep()
        print(kind_words(types))
        if odd := sorted({c for t in (types.get(n) for n in SIDES) if t for c in kind_words(types) if c in "Yｼ"}):
            print(f"({' '.join(odd)}: another width on older boards; the form is what counts)")
        if not (a.iris_l or a.iris_r or a.lash_l or a.lash_r):
            return
    im = picture(kept["image"])
    if getattr(a, "lineart", None):
        kept["lineart"] = str(Path(a.lineart).resolve())
        keep()
    art = picture(kept["lineart"]) if kept.get("lineart") else None
    if art is not None and art.size != im.size:
        if abs(art.width / art.height - im.width / im.height) > .01:
            raise SystemExit(f"--lineart {kept['lineart']} has another shape than the picture: `T drawing` fits it first (lineart.md 2)")
        art = art.resize(im.size, Image.LANCZOS)
    if not a.out:
        raise SystemExit("eyes wants --out sheet.png")
    if a.move and not (1 <= a.move <= len(kept.get("places", [])) and kept.get("said")):
        raise SystemExit(f"--move wants the number of a place that `eyes` has found before, 1 to {len(kept.get('places', []))}, and --save its file")
    read = bool(a.iris_l or a.iris_r or a.lash_l or a.lash_r)
    again = not (read or a.move or a.box_l or a.box_r) and bool(a.scales or a.turns or a.lines or a.also)  # another size or turn for the points that were read before
    if again and not kept.get("said"):
        raise SystemExit(f"--scales, --turns, --lines and --also go with points that were read, and {log} holds none: --lash-l with --iris-l, --lash-r with --iris-r")
    if not (read or a.move or again):
        boxes = [(n, tuple(float(v) for v in b.split(","))) for n, b in zip(SIDES, (a.box_l, a.box_r)) if b] or list(kept.get("boxes", {}).items())
        if not boxes:
            raise SystemExit("eyes needs a box round each eye in pixels of the source, --box-l x0,y0,x1,y1 --box-r x0,y0,x1,y1; brow, lash tips and lower lid inside")
        plain = Path(a.out).with_suffix(".kind.png")
        Y.type_sheet(Y.FONT, im, {n: tuple(round(v) for v in b) for n, b in boxes}).save(plain)
        kept["boxes"] = dict(boxes)
        keep()
        tiles = []
        for n, (x0, y0, x1, y1) in boxes:
            z = min((SHEET - 10) / (x1 - x0), (900 if art is None else 620) / (y1 - y0), 14)
            for ground_ in (im, art):
                if ground_ is None:
                    continue
                c = boxed(ground_, x0, y0, x1, y1, z)
                q = ImageDraw.Draw(c)
                step = 10 if z >= 4 else 20
                for x in range(-(-int(x0) // step) * step, int(x1) + 1, step):
                    q.line(((x - x0) * z, 0, (x - x0) * z, c.height), fill=(70, 110, 230) if x % 50 == 0 else (175, 200, 240))
                    q.text(((x - x0) * z + 2, 1), str(x), fill=(0, 0, 150), font=SMALL)
                for y in range(-(-int(y0) // step) * step, int(y1) + 1, step):
                    q.line((0, (y - y0) * z, c.width, (y - y0) * z), fill=(70, 110, 230) if y % 50 == 0 else (175, 200, 240))
                    q.text((2, (y - y0) * z + 1), str(y), fill=(0, 0, 150), font=SMALL)
                tiles.append(c)
        stack(tiles).save(a.out)
        print(f"1. open {plain}: the eyes alone, and what is left of them at one, two, three and four rows. No ruler, no points, no glyph yet. Whose eyes are these, and what do they say? Then answer, for each eye by itself:")
        for word, (ask, says) in Y.EYE_LOOK.items():
            print(f"  {word:7}{' | '.join(says):44} {ask}")
        print(f"  {'job':7}{'1 | 2 | 3 | 4':44} what the lash row has to do; none is better than another, they are for different eyes:")
        print("\n".join(f"    {j['n']}. {j['name']}: {j['when']}" for j in Y.steps()["parts"]["eyes"]["jobs"]))
        print("  eyes --save FILE --mood 'who this is, what the eyes show of it' --is-l 'open=usual corner=up gaze=right lean=upright lash=thick under=dark iris=dark shine=top rows=2 job=2 => what this eye does, and why this job' --is-r '...'\n"
              f"  a closed eye: 'open=closed corner=down bend=down lash=thin => ...'; bend: {' | '.join(Y.SHUT_LOOK['bend'][1])}, {Y.SHUT_LOOK['bend'][0]}")
        print(f"2. open {a.out} (the numbers are pixels of the source) and read, for each eye by itself,\n"
              "  the dark lash from its left end to its right end, 6-10 points, more where it bends; each point with its upper and its lower edge (hair-thin tails do not count): --lash-l \"x,top,bottom x,top,bottom ...\"\n"
              "  the outline of the iris, 6-8 points from the upper left round the floor to the upper right, starting where it comes out under the lash: --iris-l \"x,y x,y ...\"\n"
              f"and call `eyes --save {log}` again with both, --lines as answered (rows for one eye), and another --out")
        return
    said = []
    for n, lash, iris in zip(SIDES, (a.lash_l, a.lash_r), (a.iris_l, a.iris_r)):
        if iris:
            if not lash:
                raise SystemExit(f"the {n} eye has an iris but no lash: read both")
            top, ring = [[float(v) for v in p.split(",")] for p in lash.split()], [[float(v) for v in p.split(",")] for p in iris.split()]
            if len(top) < 3 or any(len(p) not in (2, 3) for p in top) or not (len(ring) == 1 and len(ring[0]) == 4 or len(ring) >= 3 and all(len(p) == 2 for p in ring)):
                raise SystemExit("a lash wants at least three points x,top,bottom; an iris its outline in points x,y (or four numbers left,top,right,bottom)")
            e = {"side": n, "lash": [p[:2] for p in top], "iris": ring[0] if len(ring) == 1 else [min(x for x, _ in ring), min(y for _, y in ring), max(x for x, _ in ring), max(y for _, y in ring)]}
            if all(len(p) == 3 for p in top):
                e["low"] = [[p[0], p[2]] for p in top]
            if len(ring) > 1:
                e["ring"] = ring
            said.append(e)
        elif lash:  # one line and no iris: a closed eye, or one whose iris was forgotten
            top = [[float(v) for v in p.split(",")] for p in lash.split()]
            if len(top) < 3 or any(len(p) not in (2, 3) for p in top):
                raise SystemExit("a lash wants at least three points x,top,bottom")
            if (types.get(n) or {}).get("open") != "closed":
                print(f"[EYES] the {n} eye has a lash and no iris, so it is measured as a closed one. Is it? Then answer `--is-{n[0]} 'open=closed corner=.. bend=.. lash=.. => why'`; else read its iris")
            top.sort()
            e = {"side": n, "shut": True, "lash": [p[:2] for p in top]}
            if all(len(p) == 3 for p in top):
                e["low"] = [[p[0], p[2]] for p in top]
            said.append(e)
    for e in said:
        for k in ("lash", "low"):
            if k in e:
                e[k] = sorted(e[k])
        every = [*e["lash"], *e.get("ring", ())]
        if any(not (-9 <= x <= im.width + 9 and -9 <= y <= im.height + 9) for x, y in every):
            raise SystemExit(f"the {e['side']} eye has points beside the picture ({im.width} x {im.height}): the ruler of the first sheet gives pixels of the source")
        if e["lash"][-1][0] - e["lash"][0][0] < 2 or "iris" in e and (e["iris"][3] - e["iris"][1] < 2 or e["iris"][2] - e["iris"][0] < 2):
            raise SystemExit(f"the {e['side']} eye has no width or no height: read its points again, x,y with x to the right and y downwards")
    if len(said) == 2 and sum(x for x, _ in said[0]["lash"]) / len(said[0]["lash"]) >= sum(x for x, _ in said[1]["lash"]) / len(said[1]["lash"]):
        raise SystemExit("left and right are changed over: `-l` is the eye at the left of the picture, `-r` the one at the right")
    if not said and not a.move and not again:
        raise SystemExit("no eye was read: --lash-l with --iris-l, --lash-r with --iris-r (a closed eye: its lash alone)")
    awake = next((e for e in said if "iris" in e), None)
    for e in said:
        if "iris" not in e:  # where the iris would be: as wide as that of the other eye, under the line
            (x0, _), (x1, _), y = e["lash"][0], e["lash"][-1], sum(v for _, v in e["lash"]) / len(e["lash"])
            wide, high = (awake["iris"][2] - awake["iris"][0], awake["iris"][3] - awake["iris"][1]) if awake else (.5 * (x1 - x0), .5 * (x1 - x0))
            e["iris"] = [(x0 + x1 - wide) / 2, y - high / 2, (x0 + x1 + wide) / 2, y + high / 2]
    if a.move or again:
        said, a.lines = kept["said"], again and a.lines or kept["lines"]
    if any((len(e.get("ring", ())) < 5 and not e.get("shut")) or "low" not in e for e in said):
        print("[EYES] an iris read as a box or with fewer than five points has no lean and no angle, a lash without its lower edge no thickness: enough to place the eye, too little to choose glyphs")
    if any(n not in types for n in (e["side"] for e in said)):
        print("[EYES] what kind of eye this is was not said yet (--is-l, --is-r). It decides the glyphs, and how many rows the eye takes")
    w, h = im.size
    mid = [((e["iris"][0] + e["iris"][2]) / 2, (e["iris"][1] + e["iris"][3]) / 2) for e in said]
    tall = [e["iris"][3] - e["iris"][1] for e in said]
    span = [e["iris"][3] - min(e["iris"][1], *(y for _, y in e["lash"])) for e in said]
    rows_said = {int(t["rows"]) for e in said for t in [types.get(e["side"]) or {}] if str(t.get("rows", "")).isdigit()}
    lines = a.lines or (max(rows_said) if rows_said else 2)
    if rows_said and lines not in rows_said:
        print(f"[EYES] answered was rows={'/'.join(map(str, sorted(rows_said)))}, measured is --lines {lines}: glyphs of one kind of eye would be offered for the size of the other. One of the two is wrong")
    if not any("iris" in e and not e.get("shut") for e in said):  # both closed: the line itself gives the size
        long = [e["lash"][-1][0] - e["lash"][0][0] for e in said]
        lo, hi = (v / f(long) for v, f in zip({1: (26, 38), 2: (42, 55), 3: (62, 84), 4: (86, 110)}[lines], (max, min)))
    else:
        lo, hi = {1: (12 / max(span), 18 / max(span)), 2: (18 / max(tall), 34 / max(tall)), 3: (31 / max(tall), 46 / max(tall)), 4: (44 / min(tall), 56 / max(tall))}[lines]
    if hi <= lo:
        lo, hi = hi * .95, hi
    if a.scales:
        lo, hi = (float(v) for v in a.scales.split(","))
    sizes = [lo + (hi - lo) * i / 24 for i in range(25)]
    also = [(q.split("=")[0], *(float(v) for v in q.split("=")[1].split(","))) for q in (a.also or "").split()] or [tuple(q) for q in kept.get("also", []) if again]
    level = math.degrees(math.atan2(mid[0][1] - mid[1][1], mid[1][0] - mid[0][0])) if len(mid) == 2 else 0
    near = {0.0}
    if len(mid) == 2:  # a tilted head is turned until its eyes are level or a whole number of rows apart, whichever asks for less
        far = math.dist(*mid) * ({2: 24, 3: 35.5}[lines] / (sum(tall) / 2) if lines in (2, 3) and not a.scales and not all(e.get("shut") for e in said) else (lo + hi) / 2)  # the turn for the size most eyes have
        ways = [level + math.degrees(math.asin(k * E.ROW / far)) for k in range(-3, 4) if abs(k * E.ROW) < far]
        near |= {round(t * 2) / 2 for t in sorted(ways, key=abs)[:2] if 1 <= abs(t) <= min(12, abs(min(ways, key=abs)) + 2)}
    turns = [float(v) for v in a.turns.split(",")] if a.turns else sorted(near)

    def seat(e, turn, s, y):
        """one eye on the rows: which row holds the lid, which the iris, and by how many dots it does not fit"""
        put = lambda pts: [(px * s, py * s + y) for px, py in (spun(*p, w, h, turn) for p in pts)]
        c = [spun(*p, w, h, turn) for p in ((((e["iris"][0] + e["iris"][2]) / 2), (e["iris"][1] + e["iris"][3]) / 2), *map(tuple, e["lash"]))]
        half = (e["iris"][3] - e["iris"][1]) / 2 * s
        cx, cy = c[0][0] * s, c[0][1] * s + y
        lash = [(px * s, py * s + y) for px, py in c[1:]]
        top = min(py for _, py in lash)
        low = put([tuple(q) for q in e["low"]]) if "low" in e else [(px, py + 2) for px, py in lash]
        if e.get("shut"):  # one line: it wants to lie inside one row, at its height; one that falls through two rows is broken somewhere at any place
            foot = max(py for _, py in low)
            row = math.floor((top + foot) / 2 / E.ROW)
            return {"side": e["side"], "shut": True, "lid": row, "iris": row, "place": 0, "miss": max(0, row * E.ROW - top - 1) + max(0, foot - (row + 1) * E.ROW - 1) if foot - top <= E.ROW + 2 else 0, "lash": lash, "x": [cx - half, cx + half], "y": [top, foot], "peak": top - row * E.ROW,
                    "low": low, "ring": [(cx - half, top), (cx - half / 2, foot), (cx, foot + 1), (cx + half / 2, foot), (cx + half, top)]}
        if lines == 2:
            row = math.floor((cy + 6) / E.ROW)
            place = cy - row * E.ROW
            miss = max(0, -1.8 - place, place - 7.2) + max(0, cy + half - (row + 1) * E.ROW - 3) + max(0, (row - 1) * E.ROW - top - 3)
            first = row - 1
        else:
            first = math.floor(((top + cy + half) / 2 - lines * E.ROW / 2) / E.ROW + .5)
            place = (top + cy + half) / 2 - (first + lines / 2) * E.ROW
            miss = max(0, first * E.ROW - top - 1) + max(0, cy + half - (first + lines) * E.ROW - 1)
        return {"side": e["side"], "lid": first, "iris": first + lines - 1, "place": place, "miss": miss, "lash": lash, "x": [cx - (e["iris"][2] - e["iris"][0]) / 2 * s, cx + (e["iris"][2] - e["iris"][0]) / 2 * s], "y": [cy - half, cy + half], "peak": top - first * E.ROW,
                "low": put([tuple(q) for q in e["low"]]) if "low" in e else [(px, py + 2) for px, py in lash],
                "ring": put(e["ring"]) if "ring" in e else [(cx - (e["iris"][2] - e["iris"][0]) / 2 * s, cy), (cx, cy + half), (cx + (e["iris"][2] - e["iris"][0]) / 2 * s, cy)]}

    found, first = [], 1
    for t in turns if not a.move else ():
        for s in sizes:
            best = None
            for y in range(E.ROW):
                q = [seat(e, t, s, y) for e in said]
                open_ = [e for e in q if not e.get("shut")] or q
                apart = abs(open_[0]["place"] - open_[-1]["place"])  # inside their rows, whichever rows these are
                full = {1: 17 - max(span) * s, 2: 27 - max(tall) * s, 3: 34 - max(tall) * s, 4: 50 - max(tall) * s}[lines]  # a small eye fits anywhere: of two that fit, the one that fills its rows
                cost = sum(e["miss"] for e in q) + max(0, apart - 2) * .6 + abs(t) * .15 + (0 if all(e.get("shut") for e in said) else max(0, full) * .3) + (sum(abs(e["place"] - 2.7) * .1 + max(0, abs(e["peak"] - TOPS) - 1) * .7 for e in q if not e.get("shut")) if lines > 1 else 0) + sum(max(0, abs(e["peak"] - 2) - 1) * .3 for e in q if e.get("shut") and e["y"][1] - e["y"][0] <= E.ROW + 2)  # 2.7: the middle of where the irises of the master's eyes lie
                if best is None or cost < best["cost"]:
                    best = {"turn": t, "scale": round(s, 4), "y": y, "cost": cost, "apart": apart, "eyes": q}
            found.append(best)
    places = []
    for t in turns:
        for q in sorted((f for f in found if f["turn"] == t), key=lambda f: f["cost"]):
            if sum(p["turn"] == t for p in places) < 3 and all(abs(p["scale"] - q["scale"]) > .06 * q["scale"] for p in places if p["turn"] == t):
                places.append(q)
    places.sort(key=lambda f: f["cost"])
    if a.move:
        old, first = kept["places"], len(kept["places"]) + 1
        base = old[a.move - 1]
        for d in (-4, -2, 0, 2, 4):
            q = [seat(e, base["turn"], base["scale"], base["y"] + d) for e in said]
            places.append({"turn": base["turn"], "scale": base["scale"], "y": base["y"] + d, "cost": sum(e["miss"] for e in q), "apart": abs(q[0]["place"] - q[-1]["place"]), "eyes": q})
    tiles = []
    for k, p in enumerate(places, first):
        pic = turned(im, p["turn"])
        r0, r1 = min(e["lid"] for e in p["eyes"]) - 1, max(e["iris"] for e in p["eyes"]) + 2
        a0, a1 = min(e["lash"][0][0] for e in p["eyes"]) - 14, max(e["lash"][-1][0] for e in p["eyes"]) + 14
        parts = []
        for z in (min(7, (SHEET - 20 - (a1 - a0)) / (a1 - a0)), 1):
            c = boxed(pic, a0, r0 * E.ROW - p["y"], a1, r1 * E.ROW - p["y"], z, step=1 / p["scale"])
            q = ImageDraw.Draw(c, "RGBA")
            if z > 1:
                for e in p["eyes"]:
                    q.rectangle(((e["lash"][0][0] - a0) * z, (e["lid"] - r0) * E.ROW * z, (e["lash"][-1][0] - a0) * z, (e["iris"] + 1 - r0) * E.ROW * z), outline=(0, 150, 60, 255), width=2)
                for r in range(r0, r1 + 1):
                    q.line((0, (r - r0) * E.ROW * z, c.width, (r - r0) * E.ROW * z), fill=(40, 90, 240, 255), width=1)
            parts.append(c)
        tile = Image.new("RGB", (sum(c.width for c in parts) + 10, parts[0].height + 18), "white")
        tile.paste(parts[0], (0, 18))
        tile.paste(parts[1], (parts[0].width + 10, 18))
        ImageDraw.Draw(tile).text((2, 2), f"{k}: turn {p['turn']:+g}, scale {p['scale']}, rows as blue lines, the {lines} rows of each eye framed green", fill=(170, 0, 0), font=SMALL)
        tiles.append(tile)
        deep = p["eyes"]
        print(f"{k}: turn {p['turn']:+g} scale {p['scale']}  " + "; ".join(shut_place(e) if e.get("shut") else f"{e['side']} eye: iris {e['y'][1] - e['y'][0]:.0f} high, {'its middle ' + format(abs(e['place']), '.0f') + (' above' if e['place'] < 0 else ' below') + ' the top of its row' if lines == 2 else 'middle ' + format(e['place'], '+.0f')}, the lash peaks {abs(e['peak']):.0f} {'above' if e['peak'] < 0 else 'below'} the top of its row (glyphs: 1-2 below), {e['miss']:.0f} dots do not fit" for e in deep)
              + (("" if any(e.get("shut") for e in deep) else f"; the eyes sit {p['apart']:.0f} dots apart in height") + (f"{'; the eyes lie' if any(e.get('shut') for e in deep) else ''} on rows {abs(deep[0]['lid'] - deep[1]['lid'])} apart" if deep[0]["lid"] != deep[1]["lid"] else "") if len(deep) == 2 else "")
              + "".join(f"; left over at the {e['side']} eye: " + " and ".join(filter(None, (up > 1 and f"{up:.0f} dots of lash above its rows", dn > 1 and f"{dn:.0f} of iris floor below them"))) + ", to be written there (eyes.md 2)"
                        for e in deep if not e.get("shut") for up, dn in [(-e["peak"], e["y"][1] - (e["iris"] + 1) * E.ROW)] if max(up, dn) > 1)
              + "".join(f"; {n} at {(spun(x, y, w, h, p['turn'])[1] * p['scale'] + p['y']) / E.ROW - deep[0]['iris']:.1f} rows below the top of the {deep[0]['side']} iris row (.5 = the middle of a row)" for n, x, y in also))
    stack(tiles).save(a.out)
    out = log
    if not a.move and places and min(sizes) < max(sizes) and places[0]["scale"] in (round(sizes[0], 4), round(sizes[-1], 4)) and places[0]["cost"] > .5:
        print(f"the best size lies at the end of what was tried: go on in that direction with --scales {places[0]['scale'] * .9:.4f},{places[0]['scale'] * 1.1:.4f}")
    if also:
        kept["also"] = also
    kept.update({"lines": lines, "said": said, "level": level, "places": (kept["places"] if a.move else []) + places})
    keep()
    if len(mid) == 2 and not any(e.get("shut") for e in said):
        print(f"the line through both irises falls by {-level:+.1f} degrees; a turn of {level:+.1f} levels it" + (". That is too little to turn for" if abs(level) < 1 else ""))
    print(f"open: {a.out}. The numbers only sort. Look whether in both eyes the lash and the top of the iris fill the first green row and the lower half of the iris the next one; take the place where both sit well, also when it is turned.\n"
          + ("A closed eye has no iris to fill rows: best is a band that lies inside one row, 1-3 dots below its top; a steep one is broken between two rows wherever it lies.\n" if any(e.get("shut") for e in said) else "") +
          f"then: frame --eyes {out} --take N --x .. --cols .. --rows .. --dir D   (--down 3 moves everything three rows down); other sizes: --scales a,b; other turns: --turns 0,3,6")


def drawn_over(pic, done, out):
    """the drawing in blue on the pale picture"""
    z = min(1, 2200 / max(pic.size))
    size = (round(pic.width * z), round(pic.height * z))
    over = Image.blend(pic.convert("RGB").resize(size, Image.LANCZOS), Image.new("RGB", size, "white"), .45)
    over.paste((0, 40, 255), mask=done.resize(size, Image.LANCZOS).point(lambda v: 255 - v))
    over.save(out)


def cmd_drawing(a):
    """lays a line drawing from an image tool on the picture it was made of: finds size and shift, writes it in the size of the picture; with --own the outlines the picture itself has"""
    pic, own = picture(a.image), getattr(a, "own", False)
    if bool(a.lineart) == own:
        raise SystemExit("drawing wants --lineart L.png (what an image tool made), or --own (the outlines the picture itself has, when no image tool answers)")
    if own:
        done = B.own(pic)
        long = B.whole(done)
        done.save(a.save)
        drawn_over(pic, done, a.out)
        print(f"the outlines of the picture itself, to the pixel -> {a.save}; {long * 100:.0f} of 100 parts of their ink stand in long lines (crisp drawn outlines: 58 to 91)")
        if long < B.WHOLE:
            print("[BROKEN] this picture has no crisp outlines, they came out in bits (soft, glowing, modelled or painted ones have 8 to 48). No line drawing: lines found in it are crumbs. Ask the user for one, or trace the long lines by hand (lineart.md 1)")
        print(f"open: {a.out}. It never holds what is solid black (thick lash, pupil, brow) nor an edge between two colours without a drawn line, and it brings the background along. Read those in the colour picture and write them into D/lines.md. Then `frame .. --lineart {a.save}`")
        return
    art = picture(a.lineart).convert("L")
    if abs(art.width / art.height - pic.width / pic.height) > .04:
        raise SystemExit(f"the drawing is {art.width} x {art.height}, the picture {pic.width} x {pic.height}: another cut of it. Ask for the same framing again")
    if np.asarray(art).min() > 128:
        raise SystemExit(f"{a.lineart} holds no dark line: an empty sheet, or lines too pale to be found")
    k = 900 / max(pic.size)
    W, H = round(pic.width * k), round(pic.height * k)
    g = pic.convert("L").resize((W, H), Image.LANCZOS)
    dark = np.minimum(np.maximum(np.asarray(g.filter(ImageFilter.GaussianBlur(5)), float) - np.asarray(g.filter(ImageFilter.GaussianBlur(.7)), float), 0), 40)
    F2 = np.fft.rfft2(dark - dark.mean())

    def fit(sx, sy):
        w, h = round(W * sx), round(H * sy)
        m, p = 255 - np.asarray(art.resize((w, h), Image.LANCZOS), float), np.zeros((H, W))
        p[:min(H, h), :min(W, w)] = m[:min(H, h), :min(W, w)]
        p -= p.mean()
        c = np.fft.irfft2(F2 * np.conj(np.fft.rfft2(p)), s=(H, W))
        y, x = np.unravel_index(c.argmax(), c.shape)
        return float(c.max() / max(1e-9, (p ** 2).sum() ** .5)), sx, sy, int(x - W if x > W / 2 else x), int(y - H if y > H / 2 else y)

    best = max(fit(sx, sy) for sx in (.96, .98, 1, 1.02, 1.04) for sy in (.96, .98, 1, 1.02, 1.04))
    for step in (.01, .005, .0025):
        best = max([best] + [fit(best[1] + i * step, best[2] + j * step) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j])
    _, sx, sy, x, y = best
    done = Image.new("L", pic.size, 255)
    done.paste(art.resize((round(pic.width * sx), round(pic.height * sy)), Image.LANCZOS), (round(x / k), round(y / k)))
    done.save(a.save)
    drawn_over(pic, done, a.out)
    off = max(abs(x / k), abs(y / k)) / max(pic.size)
    print(f"drawing {art.width} x {art.height} on picture {pic.width} x {pic.height}: size {sx * 100:.1f} x {sy * 100:.1f} %, moved {x / k:+.0f},{y / k:+.0f} pixels -> {a.save}")
    if not all(.945 < v < 1.055 for v in (sx, sy)):
        print("[SHIFTED] the best size lies at the end of what was tried (95-105 %): the drawing shows another cut of the picture, or too little of it to be laid on")
    if off > .06:
        print("[SHIFTED] it had to move far: rather another cut of the picture than a tracing")
    print(f"open: {a.out} (source pale, drawing blue), then eyes, jaw, hands enlarged. The same head, nothing invented, nothing dropped? Then `frame .. --lineart {a.save}`")


def cmd_frame(a):
    chosen = None
    if a.eyes:
        log = json.loads(Path(a.eyes).read_text(encoding="utf-8-sig"))
        if not log.get("places"):
            raise SystemExit(f"{a.eyes} holds no places yet: `T eyes --save {a.eyes} --lash-l .. --iris-l .. --lash-r .. --iris-r .. --out ..` measures the eyes first")
        if a.scale or a.turn or a.y:
            raise SystemExit("--scale, --turn and --y come from the eyes: with --eyes only --take N, --down ROWS (empty rows above), --x, --cols, --rows count. Another size or turn: `T eyes --scales .. --turns ..`")
        if not 1 <= (a.take or 0) <= len(log["places"]):
            raise SystemExit(f"--take wants the number of a place of {a.eyes}, 1 to {len(log['places'])}")
        p = log["places"][a.take - 1]
        a.image, a.scale, a.turn, a.y = a.image or log["image"], p["scale"], p["turn"], p["y"] + a.down * E.ROW
        chosen = [{**e, "lid": e["lid"] + a.down, "iris": e["iris"] + a.down, "x": [v + a.x for v in e["x"]], "y": [v + a.down * E.ROW for v in e["y"]], **{k: [[x + a.x, y + a.down * E.ROW] for x, y in e[k]] for k in ("lash", "low", "ring") if k in e}} for e in p["eyes"]]
    if not a.image or not a.scale:
        raise SystemExit("frame wants --eyes FILE --take N (from `eyes`), or --image and --scale when no eye is to be seen")
    im = picture(a.image)
    size = im.size
    d = Path(a.dir)
    im = turned(im, a.turn)
    cols, rows = a.cols or round(im.width * a.scale + a.x), a.rows or -(-round(im.height * a.scale + a.y) // E.ROW)
    if cols < 1 or rows < 1:
        raise SystemExit(f"a canvas of {cols} dots by {rows} rows: --cols, --rows, --x and --scale leave nothing of the picture")
    k = 3  # pixels a dot
    meta = {"image": str(a.image), "scale": a.scale, "x": a.x, "y": a.y, "cols": cols, "rows": rows, "px": k, "box": [round(v, 1) for v in (a.x, a.y, a.x + im.width * a.scale, a.y + im.height * a.scale)], **({"turn": a.turn} if a.turn else {})}
    old = json.loads((d / "frame.json").read_text(encoding="utf-8")) if (d / "frame.json").exists() else {}
    other = [f"{n} {old.get(n, 0)} -> {meta.get(n, 0)}" for n in ("scale", "turn", "x", "y", "cols", "rows", "box") if old and np.abs(np.subtract(old.get(n, 0), meta.get(n, 0))).max() > 1e-6]
    if a.lineart and old and not other and not chosen and old.get("eyes"):  # only the line drawing is new
        chosen, log = old["eyes"], old
    if any(d.glob("plan*.txt")) and (other or old and old.get("eyes") != json.loads(json.dumps(chosen))):
        raise SystemExit(f"{d} already holds a plan drawn on another frame ({', '.join(other) or 'its eyes stand elsewhere'}). Another size, place or turn is a new folder: numbers of found lines and all coordinates belong to one frame. A new line drawing on the same numbers may stay here")
    d.mkdir(parents=True, exist_ok=True)
    if a.turn:
        im.save(d / "turned.png")
    for e in chosen or ():
        lo, hi = e["lash"][0][0], e["lash"][-1][0]
        if e["lid"] < 0 or e["iris"] >= rows or hi < 0 or lo > cols:
            raise SystemExit(f"the {e['side']} eye would stand at R{e['lid']}-{e['iris']}, x {lo:.0f}-{hi:.0f}, outside the canvas of {rows} rows and {cols} dots: "
                             + (f"--down {a.down - e['lid']} or more" if e["lid"] < 0 else f"--rows {e['iris'] + 4} or more, or a smaller --down" if e["iris"] >= rows else f"--x {a.x - lo + 33:.0f} or more" if hi < 0 else f"--cols {hi + 20:.0f} or more, or a smaller --x"))
    s = a.scale * k
    full = im.transform((cols * k, rows * E.ROW * k), Image.AFFINE, (1 / s, 0, -a.x / a.scale, 0, 1 / s, -a.y / a.scale), Image.BICUBIC, fillcolor=(255, 255, 255))
    if a.scale * k < .8:
        small = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        full = Image.new("RGB", full.size, "white")
        full.paste(small, (round(a.x * k), round(a.y * k)))
    full.save(d / "source.png")
    full.resize((cols, rows * E.ROW), Image.LANCZOS).save(d / "trace.png")
    drawn = None
    if a.lineart:
        art = picture(a.lineart)
        if abs(art.width / art.height - size[0] / size[1]) > .02:
            raise SystemExit(f"the line drawing is {art.width} x {art.height}, the picture {size[0]} x {size[1]}: it has to be the same picture in the same cut")
        art = turned(art.resize(size, Image.LANCZOS), a.turn)
        drawn = art.transform((cols * k, rows * E.ROW * k), Image.AFFINE, (1 / s, 0, -a.x / a.scale, 0, 1 / s, -a.y / a.scale), Image.BICUBIC, fillcolor=(255, 255, 255))
        drawn.save(d / "lineart.png")
    elif old and not other and (d / "lineart.png").exists():  # the same frame once more: its drawing still fits
        drawn = Image.open(d / "lineart.png").convert("RGB")
    for name in ("turned.png", *(("face.json",) if other or not old else ()), *(() if drawn or not (d / "frame.json").exists() else ("lineart.png",))):  # of the frame before this one
        if (d / name).exists() and (name != "turned.png" or not a.turn):
            (d / name).replace(d / name.replace(".", ".old."))
            if name == "face.json":
                print("[FACE] what `T face` measured in this folder belongs to the frame before and is called face.old.json now: measure again")
    if not drawn and (d / "lineart.old.png").exists() and not (d / "lineart.png").exists() and (d / "frame.json").exists():  # it belongs to the frame before this one: another size, another place
        print("[NO DRAWING] the line drawing of an earlier frame lay in this folder. It does not fit this one and is called lineart.old.png now")
    if a.turn:
        meta["quad"] = [[round(x * a.scale + a.x, 1), round(y * a.scale + a.y, 1)] for x, y in (spun(*c, *size, a.turn) for c in ((0, 0), (size[0], 0), size, (0, size[1])))]
    if chosen:
        meta["eyes"] = chosen
        meta["eye_types"] = log.get("eye_types", {})
    (d / "frame.json").write_text(json.dumps(meta), encoding="utf-8")
    found = [] if getattr(a, "scene", False) else K.find(beyond(drawn or full, meta), cols, rows)
    found = inside(found, meta["box"], quad=meta.get("quad"))
    if named := sorted({f"{p.name} line {n}" for p in d.glob("plan*.txt") for n, t in enumerate(p.read_text(encoding="utf-8-sig").split("\n"), 1) if re.match(r"\s*(line|area|tone|run|leave)\b.*@\d", t)}):
        (d / "lines.json").replace(d / "lines.old.json")
        print(f"[LINES] the found lines have new numbers. These still speak of the old ones (lines.old.json): {', '.join(named[:8])}{f' and {len(named) - 8} more' if len(named) > 8 else ''}. Look them up again: `T look --lines`")
    (d / "lines.json").write_text(json.dumps([{"long": round(q["long"]), "dark": round(q["dark"]), "path": [[round(float(x), 1), round(float(y), 1)] for x, y in q["path"][::3]] + [[round(float(v), 1) for v in q["path"][-1]]]} for q in found]), encoding="utf-8")
    if getattr(a, "scene", False):
        print(f"canvas {cols} dots x {rows} rows -> {d}: a place, so no line drawing, no eyes, no found lines. Measure with `T look --dir {d} --rows .. --x .. --zoom 3 --out ..`, then scene.md 1")
        return
    print(f"canvas {cols} dots x {rows} rows -> {d}; {len(found)} lines found in the source (look --lines shows their numbers)")
    firm = O.firmness(art, a.scale) if a.lineart else O.firmness(drawn, 1 / k) if drawn else O.firmness(im, a.scale)
    if not drawn:
        print("[NO DRAWING] framed without a line drawing. It comes first with every picture (references/lineart.md: the prompt for an image tool, `T drawing` to fit it); then the same `frame ..` once more with `--lineart L.png`. Going on without one is the last way out, and the user hears about it")
    if not found:
        print("[SOFT] no line at all was found in this picture. Is it empty, or the wrong file?")
    elif firm < .36:
        print(f"[SOFT] the lines of this picture are weak (firmness {firm:.2f}, clear ones have .39 and more): strands, folds and creases will be overlooked and found lines are bits. A drawing with firm black lines helps (references/lineart.md)")
    print(f"for the user's AA editor: {d / 'trace.png'} at 0 0 100 % lies exactly under the text")
    print(f"trace numbers for an AA editor: {'turned.png (turned ' + format(a.turn, '+g') + ' degrees clockwise)' if a.turn else Path(a.image).name}, x {a.x:g}, y {a.y:g}, {a.scale * 100:g} %")
    for e in chosen or ():
        top = min(y for _, y in e["lash"])
        print(f"{e['side']} eye: lash x {e['lash'][0][0]:.0f}-{e['lash'][-1][0]:.0f} ({e['lash'][-1][0] - e['lash'][0][0]:.0f} wide), left end {e['lash'][0][1] - top:.0f} and right end {e['lash'][-1][1] - top:.0f} dots below its highest point; iris x {e['x'][0]:.0f}-{e['x'][1]:.0f}; lid in R{e['lid']:02d}, iris in R{e['iris']:02d}")
    if chosen:
        print(f"next, before any line: eyeparts --dir {d} (eyes.md 4)")
    if not chosen:
        print("[EYES] framed without looking at the eyes first. They decide turn, size and height: `T eyes`. Only a picture without a visible eye goes without")


COLOURS = [(220, 0, 0), (0, 100, 230), (0, 130, 40), (190, 0, 190), (200, 100, 0), (0, 140, 150)]


def inside(lines, box, rim=2.5, least=18, quad=None):
    """found lines without what runs along or beyond the border of the picture"""
    out = []
    for q in lines:
        run = []
        for x, y in [*q["path"], (1e9, 1e9)]:
            if box[0] + rim < x < box[2] - rim and box[1] + rim < y < box[3] - rim and (not quad or depth(x, y, quad) > rim):
                run.append((x, y))
                continue
            long = sum(math.dist(a, b) for a, b in zip(run, run[1:]))
            if long >= least:
                out.append({**q, "path": run, "long": min(q["long"], long)})
            run = []
    return out


def known_face(d):
    """what `T face` measured, {} when it was never asked"""
    f = Path(d) / "face.json"
    if not f.exists():
        return {}
    try:
        face = json.loads(f.read_text(encoding="utf-8-sig"))
        if "jaw" in face:  # files of an earlier version know no hidden points, and may hold an empty side
            face["jaw"] = {s: [(list(p) + [False])[:3] for p in q] for s, q in face["jaw"].items() if q}
        return face
    except json.JSONDecodeError as e:
        raise SystemExit(f"{f} cannot be read ({e}). Measure the face again with `T face --nose .. --mouth .. --jaw ..`: it writes the file anew")


def found(d):
    f = Path(d) / "lines.json"
    return json.loads(f.read_text(encoding="utf-8-sig")) if f.exists() else []


def numbered(im, lines, r0, r1, x0, x1, z):
    """The found lines with their numbers over an enlarged crop."""
    q = ImageDraw.Draw(im)
    taken = []
    for i, ln in enumerate(lines):
        p = [((x - x0) * z, (y - r0 * E.ROW) * z) for x, y in ln["path"]]
        inside = [v for v in p if 0 <= v[0] < im.width and 0 <= v[1] < im.height]
        if len(inside) < 2:
            continue
        q.line(p, fill=COLOURS[i % 6], width=2)
        spots = [inside[int(len(inside) * f)] for f in (.5, .3, .7, .15, .85)]
        spot = next((s for s in spots if all(abs(s[0] - t[0]) > 20 or abs(s[1] - t[1]) > 11 for t in taken)), spots[0])
        taken.append(spot)
        box = q.textbbox((spot[0] + 2, spot[1] - 6), str(i), font=SMALL)
        q.rectangle((box[0] - 1, box[1], box[2] + 1, box[3]), fill=(255, 255, 255))
        q.text((spot[0] + 2, spot[1] - 6), str(i), fill=COLOURS[i % 6], font=SMALL)
    return im


def ruled(im, r0, r1, x0, x1, z):
    """The crop with a ruler: rows at the left, dots on top."""
    out = Image.new("RGB", (im.width + 34, im.height + 18), "white")
    out.paste(im, (34, 18))
    d = ImageDraw.Draw(out)
    for r in range(r0, r1 + 1):
        y = 18 + (r - r0) * E.ROW * z
        d.line((26, y, out.width, y), fill=(150, 190, 255))
        d.text((2, y + 1), f"R{r:02d}", fill=(0, 0, 200), font=SMALL)
    step = 10 if z >= 2.5 else 20 if z >= 1.3 else 50
    for x in range(-(-x0 // step) * step, x1 + 1, step):
        p = 34 + (x - x0) * z
        d.line((p, 13 if x % (step * 5) else 4, p, 18), fill=(0, 0, 200))
        if x % (step * 2) == 0:
            d.text((p + 2, 2), str(x), fill=(0, 0, 200), font=SMALL)
            d.line((p, 18, p, out.height), fill=(205, 220, 250))
    return out


INKS = [(220, 0, 0), (0, 110, 220), (0, 140, 40), (180, 0, 180), (210, 110, 0)]


def crop(d, meta, src, r0, r1, x0, x1, z):
    k = meta["px"]
    c = ground(d, src).crop((x0 * k, r0 * E.ROW * k, x1 * k, (r1 + 1) * E.ROW * k))
    return c.resize((round((x1 - x0) * z), round((r1 + 1 - r0) * E.ROW * z)), Image.LANCZOS)


def red_on(base, rows, r0, r1, x0, x1, z, pale=.5):
    m = Image.blend(base, Image.new("RGB", base.size, "white"), pale)
    aa = E.draw(rows, 1, max(x1, 1))
    aa = aa.crop((x0, r0 * E.ROW, x1, (r1 + 1) * E.ROW)).resize(m.size, Image.NEAREST if z >= 3 else Image.LANCZOS)
    m.paste(Image.new("RGB", m.size, (205, 0, 0)), (0, 0), aa.point(lambda v: 255 - v))
    return m


def pair(t, lo, hi, one=False):
    """`6,11` of --rows and --x inside the canvas; one = a single number stands for that row alone"""
    if not t:
        return lo, hi
    if one and re.fullmatch(r"\s*R?\d+\s*", t):
        t = f"{t.strip(' R')},{t.strip(' R')}"
    got = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*(?:,|:|-|\.\.)\s*(\d+(?:\.\d+)?)\s*", t)
    if not got:
        raise SystemExit(f"`{t}` is no range: from,to in whole numbers, `6,11` or `6..11`")
    a, b = (int(float(v)) for v in got.groups())
    if b < a or b == a and not one or b < lo or a > hi:
        raise SystemExit(f"`{t}` holds nothing of the canvas: {'rows' if one else 'dots'} go from {lo} to {hi}, the smaller number first")
    return max(lo, a), min(hi, b)


SHEET = 1850  # a picture with a side over about 2000 pixels is shrunk when it is opened


def fitted(zoom, w, h, n=1, enough=7):
    """Size at which `n` parts of w x h dots are shown, and whether they lie side by side: as large as one sheet allows, 12 at most."""
    across, down = min((SHEET - 42 * n) / (n * w), (SHEET - 20) / h), min((SHEET - 40) / w, (SHEET - 26 * n) / (n * h))
    z = zoom or min(12, max(across, down))
    z = int(z) if z >= 3 else round(z, 1)
    if not zoom and z < enough:
        print(f"[SMALL] {z} times: enough to follow long lines, too small to place characters. Large enough here: " + " or ".join(dict.fromkeys((f"{int((SHEET - 40) / 7)} dots by {int((SHEET - 26 * n) / (7 * n * E.ROW))} rows", f"{int((SHEET - 42 * n) / (7 * n))} dots by {int((SHEET - 20) / 7 / E.ROW)} rows"))) + " (--rows, --x)")
    return z, across >= down


def stack(tiles):
    out = Image.new("RGB", (max(t.width for t in tiles), sum(t.height for t in tiles) + 8 * (len(tiles) - 1)), "white")
    y = 0
    for t in tiles:
        out.paste(t, (0, y))
        y += t.height + 8
    return out


def cmd_look(a):
    d, meta, src = load(a.dir)
    r0, r1 = pair(a.rows, 0, meta["rows"] - 1, one=True)
    x0, x1 = pair(a.x, 0, meta["cols"])
    a.zoom, beside_ = fitted(a.zoom, x1 - x0, (r1 + 1 - r0) * E.ROW, 1 + a.lines + 2 * bool(a.aa), 4 if a.lines and not a.aa else 7)  # with the numbered lines one follows lines, no character is set
    base = crop(d, meta, src, r0, r1, x0, x1, a.zoom)
    tiles = [ruled(base, r0, r1, x0, x1, a.zoom)]
    if a.lines:
        tiles.append(ruled(numbered(Image.blend(base, Image.new("RGB", base.size, "white"), .45), found(a.dir), r0, r1, x0, x1, a.zoom), r0, r1, x0, x1, a.zoom))
    if a.aa:
        rows = Path(a.aa).read_text(encoding="utf-8-sig").split("\n")
        tiles.append(ruled(red_on(base, rows, r0, r1, x0, x1, a.zoom), r0, r1, x0, x1, a.zoom))
        only = E.draw(rows, 1, meta["cols"] + 60).crop((x0, r0 * E.ROW, x1, (r1 + 1) * E.ROW)).resize(base.size, Image.NEAREST if a.zoom >= 3 else Image.LANCZOS).convert("RGB")
        tiles.append(ruled(only, r0, r1, x0, x1, a.zoom))
    (side if beside_ else stack)(tiles).save(a.out)
    print("open:", a.out)


CROSSED = (("head", .08), ("middle", .5), ("foot", .92))  # heights of a row at which the lines of the source are read


def crossings(im, r0, x0, z, rows):
    """for each row and height where ink of the drawing stands: [[(first dot, last dot)], ..]; im = the crop from dot x0 and row r0, z times enlarged"""
    dark = np.asarray(im.convert("L"))
    out = []
    for r in range(rows):
        three = []
        for _, part in CROSSED:
            y = min(len(dark) - 1, round((r + part) * E.ROW * z))
            ink = np.flatnonzero(np.diff(np.concatenate([[0], (dark[max(0, y - 1):y + 1].min(0) < 150).astype(int), [0]])))
            three.append([(x0 + u / z, x0 + (v - 1) / z) for u, v in zip(ink[::2], ink[1::2])])
        out.append(three)
    return out


def cmd_cross(a):
    """where every line of the source crosses each row, in numbers: for a table or a `put` whose strokes are set by hand. Six sessions in a row each wrote such a list for themselves"""
    d, meta, src = load(a.dir)
    r0, r1 = pair(a.rows, 0, meta["rows"] - 1, one=True)
    x0, x1 = pair(a.x, 0, meta["cols"])
    z = 3
    for r, three in enumerate(crossings(crop(d, meta, src, r0, r1, x0, x1, z), r0, x0, z, r1 + 1 - r0), r0):
        for (name, _), q in zip(CROSSED, three):
            print(f"R{r:02d} {name:6} " + (" ".join(f"{round((u + v) / 2)}" if v - u < 8 else f"{round(u)}-{round(v)}" for u, v in q) or "-"))
    print("a number = a line there, a-b = a flat or thick one. Follow ONE edge down the rows first and write its dots a row (`T curve` for a round one); the mark is chosen from that, never from one row")


def apart(ready, parts, face):
    """Candidates that differ in more than one part of the face are no choice: the one with the better mouth brings its jaw along. Only the first part that differs stays on the sheet, the jaw without nose and mouth; a jaw with marks of no finished jaw is not laid."""
    # the two eyes are one choice: they are judged as a pair
    whose = lambda g: "eyes" if parts.get(g, "the rest").endswith(" eye") else parts.get(g, "the rest")
    of = lambda got, p: sorted(g for g in got if whose(g) == p)
    differ = [p for p in dict.fromkeys("eyes" if q.endswith(" eye") else q for q in [*F.ORDER, "the rest"]) if len({tuple(of(got, p)) for _, got in ready}) > 1]
    if len(ready) > 1 and len(differ) > 1 and differ[0] != "the rest":
        now, later = differ[0], differ[1:]
        print(f"[ONE PART] the candidates differ in {', '.join(differ)}. Whoever takes one of them for its {later[-1]} takes its {now} along unseen. This sheet shows the {now} alone; {', '.join(later)} come in the next calls, each with the {now} you chose")
        ready = [(name, [g for g in got if whose(g) not in later]) for name, got in ready]
        seen, once = set(), []
        for name, got in ready:
            key = tuple(of(got, now))
            if key and key not in seen:
                seen.add(key)
                once.append((name, got))
        ready, differ = once, [now]
    if any(p == "jaw" for g, p in parts.items() if any(g in got for _, got in ready)) and (differ == ["jaw"] or len(ready) == 1):
        for name, got in ready:
            new, far = F.jaw_words(face, of(got, "jaw"))
            line = "" if not far else f"; farthest from the line you read: {far[1]}, {far[0]:.0f} dots" if far[0] < 99 else f"; {far[1]} does not lie on the line you read"
            for s in J.faults(face.get("jaw"), of(got, "jaw")):
                print(f"`{name}`: {s}")
            print(f"jaw of `{name}`: " + (f"{', '.join(new)} stand in no jaw on record here. That is seldom a find and mostly a habit: `T face` prints the marks for each row; look at it beside one of them" if new else "every mark stands in a finished jaw") + line)
    for what in ("nose", "mouth"):
        if differ == [what] and face.get(what):
            for name, got in ready:
                y = [r * E.ROW + F.middle(t)[0] - face[what][1] * E.ROW for r, x, t in of(got, what) if t.strip()]
                if y:
                    off = sum(y) / len(y)
                    print(f"{what} of `{name}`: " + (f"{abs(off):.0f} dots too {'low' if off > 0 else 'high'}. The height comes before the form: `T face` prints the marks that lie right" if abs(off) > F.REACH[what] else "at the height of the source"))
    if len(ready) > 1 and "jaw" in differ and not face.get("jaw"):
        print("[JAW] nobody has read the jaw of the source yet: `T face --jaw ..` first, it prints the marks that lie on it")
    return ready


def cleared(meta, face, ink, rows, ready, parts):
    """For each candidate the old text without what it replaces: whole characters under its own pieces, and those of the same part of the face between the first and the last piece any candidate has in that row. What belongs to another part stays, or is named."""
    room = {}
    for r, x, t in {g for _, got in ready for g in got}:
        lo, hi, of = room.get(r, (9999, 0, set()))
        room[r] = (min(lo, x), max(hi, x + E.width(t)), of | {parts.get((r, x, t), "the rest")})
    old = []
    for r, (lo, hi, of) in room.items():
        x = 0
        for ch in rows[r] if r < len(rows) else "":
            if ch.strip() and x < hi + 2 and x + E.width(ch) > lo - 2:
                old.append((r, x, ch, (what := F.part(meta, face, "", r, x, ch)) in of, what))
            x += E.width(ch)
    out, under, gone = [], [], []
    for name, got in ready:
        page = ink.copy()
        gone.append(set())
        for r, x, ch, same, what in old:
            on = any(q == r and x < y + E.width(t) + 2 and x + E.width(ch) > y - 2 for q, y, t in got)
            if same or on:
                page.paste(255, (x, r * E.ROW, x + E.width(ch), (r + 1) * E.ROW))
                gone[-1].add((r, x))
            if on and not same:
                under.append(f"{name}: R{r:02d} x {x} `{ch}` ({what})")
        out.append(page)
    return out, under, gone


def gaps_said(name, got, rows, gone, reach=5):
    """in words: which white gaps beside the pieces of a candidate need a width dot, and by how many dots a piece moves until none does. rows = the text round it, [] = nobody gave one, then only the gaps inside the candidate"""
    said, others = [], {}
    for r in sorted({g[0] for g in got}):
        line, x = [], 0
        for px, t, gap in M.pieces(rows[r].rstrip()) if r < len(rows) else ():
            if gap:
                if M.tone_name(t) != "none":
                    line.append((px, t, "tone"))
                continue
            for i, ch in enumerate(t):
                at = px + E.width(t[:i])
                if (r, at) not in gone and ch.strip():
                    if line and line[-1][2] == "text" and line[-1][0] + E.width(line[-1][1]) == at:
                        line[-1] = (line[-1][0], line[-1][1] + ch, "text")
                    else:
                        line.append((at, ch, "text"))
        others[r] = sorted(line + [(x, t, "new") for q, x, t in got if q == r], key=lambda q: q[:2])

    def beside(r, k, by=0, whole=False):
        """[(width, at the start of a row?, before or after)] of the white gaps at both sides of piece k when it moves by so many dots; whole = the other new pieces go with it"""
        line, out = others[r], []
        x, t, _ = line[k]
        for j, side in ((k - 1, "before"), (k + 1, "after")):
            if not 0 <= j < len(line):
                if side == "before" and rows:
                    out.append((x + by, True, side))
                continue
            y, u, kind = line[j]
            if kind != "tone":
                y += by if whole and kind == "new" else 0
                out.append((x + by - y - E.width(u) if j < k else y - x - by - E.width(t), False, side))
        return out

    new = [(r, k) for r, line in others.items() for k, q in enumerate(line) if q[2] == "new"]
    good = lambda gaps: all(E.spare(w, first) for w, first, _ in gaps)
    bad = [(r, k) for r, k in new if not good([g for g in beside(r, k) if g[0] >= 0])]
    if not bad:
        return f"{name}: every white gap {'beside' if rows else 'inside'} it is written with blanks alone" + ("" if rows else " (`--aa` with the text round it asks the outer ones too)")
    for r, k in bad:
        x, t, _ = others[r][k]
        ways = [by for by in sorted(range(-reach, reach + 1), key=abs) if by and good(beside(r, k, by))][:2]
        off = [(w, first, side) for w, first, side in beside(r, k) if w >= 0 and not E.spare(w, first)]
        said.append(f"R{r:02d} `{t}` x {x} ({' and '.join(f'{w} dots {side} it' for w, _, side in off)}; " + (f"x {' or '.join(str(x + by) for by in sorted(ways))} needs none" if ways else
                    f"no x within {reach} dots serves both sides: its neighbour moves too, {', '.join(' or '.join(map(str, sorted(E.spared(w, first)[:2]))) + f' {side} it' for w, first, side in off)} needs none") + ")")
    whole = next((by for by in sorted(range(-reach, reach + 1), key=abs) if by and all(good(beside(r, k, by, True)) for r, k in new)), None) if len(new) > 1 else None
    return f"{name}: `make` sets a width dot (`:` `.`) beside " + " | ".join(said[:8]) + (f" and {len(said) - 8} more" if len(said) > 8 else "") + (f". All of it {abs(whole)} dots to the {'right' if whole > 0 else 'left'}: none" if whole else "")


def cmd_try(a):
    """Candidates for one place (an eye, the whole face, a hand) under each other: alone at real size in the finished text around it, enlarged over the source, enlarged alone."""
    d, meta, src = load(a.dir)
    rows = Path(a.aa).read_text(encoding="utf-8-sig").rstrip("\n").split("\n") if a.aa else []
    sets, name = [], None
    for raw in Path(a.puts).read_text(encoding="utf-8-sig").split("\n"):
        if raw.startswith("="):
            sets.append((raw[1:].strip(), []))
        elif raw.strip().startswith(("put ", "run ")):
            if not sets:
                sets.append(("as read", []))
            sets[-1][1].append(raw.strip())
        elif raw.strip().startswith(("line ", "area ", "tone ", "hold ")):
            print(f"`try` lays only `put` and `run`: `{raw.strip()[:40]}` is left out here. Lines: `T map`, or `T make --out` for each version")
    sets = [q for q in sets if q[1]]
    if not sets:
        sys.exit("no candidate in " + a.puts)
    ready, parts = [], {}
    face = known_face(d)
    for name, puts in sets:
        f = Path(a.out).with_suffix(".try.txt")
        f.write_text("\n".join(puts), encoding="utf-8")
        plan = read_plan(f)
        f.unlink()
        if plan["gone"] and len(sets) > 1:
            print(f"(that was the candidate `{name}`)")
        for n in eye_glyphs(meta, F.called(meta, face, plan)["put"]):
            print(f"{name}: {n}" if len(sets) > 1 else n)
        own = F.owners(meta, face, plan)
        got = [g for _, rows_, _ in own for g in rows_]
        parts.update({g: k for _, rows_, kinds in own for g, k in zip(rows_, kinds) if g not in parts})
        for (r, x, t), (q, y, u) in zip(sorted(got), sorted(got)[1:]):
            if r == q and x + E.width(t) > y:
                print(f"{name}: R{r:02d} `{t}` ends at x {x + E.width(t)}, `{u}` begins at {y}: they lie on each other by {x + E.width(t) - y} dots, `make` would leave one out")
        ready.append((name, got))
    for k, (name, got) in enumerate(ready):  # what lies outside the canvas is not drawn: say it, or the sheet looks as if it were wrong
        out = [g for g in got if not 0 <= g[0] < meta["rows"] or g[1] < 0 or g[1] + E.width(g[2]) > meta["cols"]]
        if out:
            print(f"{name}: outside the canvas ({meta['rows']} rows, {meta['cols']} dots) and left out: " + ", ".join(f"R{r:02d} x {x} `{t}`" for r, x, t in out[:6]) + (f" and {len(out) - 6} more" if len(out) > 6 else ""))
            ready[k] = name, [g for g in got if g not in out]
    ready = apart([q for q in ready if q[1]], parts, face)
    every = [g for _, got in ready for g in got]
    if not every:
        sys.exit("nothing of these candidates lies on the canvas")
    one = len(ready) == 1
    r0, r1 = pair(a.rows, 0, meta["rows"] - 1, one=True) if a.rows else (max(0, min(g[0] for g in every) - (1 if one else 3)), min(meta["rows"] - 1, max(g[0] for g in every) + (1 if one else 4)))
    x0, x1 = pair(a.x, 0, meta["cols"]) if a.x else (max(0, min(g[1] for g in every) - (12 if one else 70)), min(meta["cols"], max(g[1] + E.width(g[2]) for g in every) + (12 if one else 70)))
    a.zoom, beside_ = fitted(a.zoom, x1 - x0, (r1 + 1 - r0) * E.ROW, 3 if one else 4)
    ink = E.draw(rows + [""] * (r1 + 1 - len(rows)), 1, meta["cols"] + 60)
    clear, under, gone = cleared(meta, face, ink, rows, ready, parts)
    for (name, got), off in zip(ready, gone):
        print(gaps_said(name, got, rows, off))
    if under:
        print("they lie on another part of the text, which is taken off there: " + " | ".join(under[:8]) + (f" and {len(under) - 8} more" if len(under) > 8 else ""))
    base = crop(d, meta, src, r0, r1, x0, x1, a.zoom)
    if one:  # one reading of the place: the source, the characters on it, the characters alone, with a ruler, so that a miss can be read off in dots
        page = clear[0]
        for r, x, t in ready[0][1]:
            page.paste(0, (x, r * E.ROW), E.draw([t], 1, E.width(t) + 4).convert("L").point(lambda v: 255 - v))
        small = page.crop((x0, r0 * E.ROW, x1, (r1 + 1) * E.ROW)).convert("L")
        big = small.resize(base.size, Image.NEAREST)
        over = Image.blend(base, Image.new("RGB", base.size, "white"), .35)
        over.paste((0, 40, 210), (0, 0), big.point(lambda v: 255 - v))
        real = side([crop(d, meta, src, r0, r1, x0, x1, 1), small.convert("RGB"), crop(d, meta, src, r0, r1, x0, x1, 2), small.resize((small.width * 2, small.height * 2), Image.NEAREST).convert("RGB")])
        stack([(side if beside_ else stack)([ruled(t, r0, r1, x0, x1, a.zoom) for t in (base, over, big.convert("RGB"))]), real]).save(a.out)
        print("open:", a.out, "| go through it row by row: which stroke lies off its edge, by how many dots, which edge has none. Move those; then look at it small, below")
        return
    pale, box = Image.blend(base, Image.new("RGB", base.size, "white"), .5), (x0, r0 * E.ROW, x1, (r1 + 1) * E.ROW)
    named = lambda im, t: (lambda b: (b.paste(im, (0, 16)), ImageDraw.Draw(b).text((2, 1), t, fill=(0, 0, 200), font=SMALL), b)[2])(Image.new("RGB", (max(im.width, 9 * len(t) + 6), im.height + 16), "white"))
    real, large = [named(crop(d, meta, src, r0, r1, x0, x1, 1), "source")], []
    for n, (name, got) in enumerate([("the text as it stands", None), *ready]):
        page = ink if got is None else clear[n - 1]
        for r, x, t in got or []:
            page.paste(0, (x, r * E.ROW), E.draw([t], 1, E.width(t) + 4).convert("L").point(lambda v: 255 - v))
        small = page.crop(box).convert("L")
        big = small.resize(base.size, Image.NEAREST)
        over = pale.copy()
        over.paste((205, 0, 0), (0, 0), big.point(lambda v: 255 - v))
        real.append(named(small.convert("RGB"), str(n)))
        large.append(named(side([over, big.convert("RGB")]), f"{n} {name}"))
    large.insert(0, named(base, "source"))
    bands = [side(real[k:k + 6]) for k in range(0, len(real), 6)] + [side(large[k:k + 2]) for k in range(0, len(large), 2)]
    out = Image.new("RGB", (max(b.width for b in bands), sum(b.height + 6 for b in bands)), "white")
    y = 0
    for b in bands:
        out.paste(b, (0, y))
        y += b.height + 6
    out.save(a.out)
    print("open:", a.out, "| on top all of them at real size beside the source: choose there, by the look of the face, not in the enlarged part")


def side(tiles):
    out = Image.new("RGB", (sum(t.width for t in tiles) + 8 * (len(tiles) - 1), max(t.height for t in tiles)), "white")
    x = 0
    for t in tiles:
        out.paste(t, (x, 0))
        x += t.width + 8
    return out


# --- the plan -----------------------------------------------------------------------------------------------------

def points(t, n, line, lines=()):
    """x,row  or  @12 (a found line), @12:3-9.5 (only between these rows) -> (points in dots, made of found lines only?)
    A found line is turned the way round that joins its neighbours; `@12r` turns it by hand."""
    bits, exact = [], True
    for w in t.split():
        m = re.fullmatch(r"(-?\d*\.?\d+),(-?\d*\.?\d+)", w)
        g = re.fullmatch(r"@(\d+)(r?)(?::(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?))?(r?)", w)
        if m:
            q = (float(m[1]), float(m[2]) * E.ROW)
            bits.append((w, [[q]]))
            exact = False
        elif g:
            if int(g[1]) >= len(lines):
                sys.exit(f"plan line {n}: there is no found line @{g[1]} (0..{len(lines) - 1})")
            p = [tuple(v) for v in lines[int(g[1])]["path"]]
            if g[3]:
                lo, hi = sorted((float(g[3]) * E.ROW, float(g[4]) * E.ROW))
                p = [v for v in p if lo <= v[1] <= hi]
                if len(p) < 2:
                    sys.exit(f"plan line {n}: @{g[1]} has nothing between rows {g[3]} and {g[4]}; it runs from row {min(v[1] for v in lines[int(g[1])]['path']) / E.ROW:.1f} to {max(v[1] for v in lines[int(g[1])]['path']) / E.ROW:.1f}")
            bits.append((w, [p[::-1]] if g[2] or g[5] else [p, p[::-1]]))
        else:
            sys.exit(f"plan line {n}: {w!r} is no point x,row and no found line @number in: {line}")
    far = lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5
    best = [(0.0, [p]) for p in bits[0][1]] if bits else []
    for _, ways in bits[1:]:
        best = [min(((c + far(h[-1][-1], p[0]), h + [p]) for c, h in best), key=lambda v: v[0]) for p in ways]
    chain = min(best, key=lambda v: v[0])[1] if best else []
    for (w0, _), (w1, _), a, b in zip(bits, bits[1:], chain, chain[1:]):
        if "@" in w0 + w1 and far(a[-1], b[0]) > 45:
            JUMPS.append(f"[JUMP] {line.split('|')[0].strip()}: {far(a[-1], b[0]):.0f} dots from the end of {w0} ({a[-1][0]:.0f},{a[-1][1] / E.ROW:.1f}) to {w1} ({b[0][0]:.0f},{b[0][1] / E.ROW:.1f}); cut one of them with @n:row-row or set points between")
    return [q for p in chain for q in p], exact


JUMPS = []
PIECE = re.compile(r"\s*⏎\s*(@?[+-]?\d+)\s+")
BODY = re.compile(r"\s\|\s*(?=[-@.\d])")


def read_plan(path, lines=(), loud=True):
    """tone / area / line / put, one per line; `#` starts a comment. What nobody writes is taken out and named (`gone`); `loud=False` for the plan of an earlier round."""
    plan = {"tone": [], "area": [], "line": [], "put": [], "hold": [], "leave": set(), "gone": ""}
    W.UNDER.clear()
    thing = None
    for n, raw in enumerate(Path(path).read_text(encoding="utf-8-sig").split("\n"), 1):
        if raw.lstrip().startswith("#"):  # a comment that names one thing says it of the lines under it; a remark of several words between them says nothing
            if len(raw.split()) <= 9 and not re.search(r"\bdropped\b|=>|`", raw):
                thing = W.heading(raw)
            continue
        if not raw.strip():
            continue
        kind, _, rest = raw.strip().partition(" ")
        if thing and kind in ("put", "line", "run") and rest:
            W.UNDER[rest.split()[0].lower()] = thing
        if kind == "put":
            m = re.match(r"(\S+)\s+R?(\d+)\s+(-?\d+)\s+(?:~(\d+|!)\s+)?(.+)$", rest)
            if not m:
                sys.exit(f"plan line {n}: put <name> <row> <x> [~slide] <text>, `~!` = nailed to the dot: {raw}")
            first, *more = PIECE.split(re.sub(r"⏎\s*(?=⏎)", "⏎+0 ", m[5].rstrip()))  # `⏎ ⏎`: a row in which the piece has nothing
            if re.fullmatch(r"~(\d+|!)", first) or not first.strip() or "⏎" in first + "".join(more[1::2]):
                sys.exit(f"plan line {n}: a `put` without a character, or a `⏎` without a number (`⏎@8 |`): {raw}")
            steps, at = [], 0  # `⏎7` counts from the row above, `⏎@7` from the first row
            for dx, s in zip(more[::2], more[1::2]):
                step = int(dx[1:]) - at if dx[0] == "@" else int(dx)
                at += step
                steps.append((step, s))
            plan["put"].append({"name": m[1], "row": int(m[2]), "x": int(m[3]), "slide": 0 if m[4] == "!" else int(m[4] or 1), "nail": m[4] == "!", "text": first, "more": steps})
            continue
        if kind == "run":
            plan["put"].append(even(rest, n, raw, lines))
            continue
        if kind == "hold":
            m = re.fullmatch(r"(\S+)\s+R?(\d+)(?:\s*-\s*R?(\d+))?(?:\s+x\s*(\d+)\s*-\s*(\d+))?", rest.strip())
            if not m:
                sys.exit(f"plan line {n}: hold <text file of an earlier round> <row>[-<row>] [x <from>-<to>]: {raw}")
            (r0, r1), x = sorted((int(m[2]), int(m[3] or m[2]))), sorted((int(m[4]), int(m[5]))) if m[4] else None
            plan["hold"].append({"file": m[1], "rows": range(r0, r1 + 1), "x": x and tuple(x)})
            continue
        if kind == "leave":
            nums, _, why = rest.partition("|")
            if not re.fullmatch(r"\s*(@?\d+[\s,]*)+", nums) or not why.strip():
                sys.exit(f"plan line {n}: leave @12 @40 | why these lines of the source are not drawn: {raw}")
            plan["leave"] |= {int(v) for v in re.findall(r"\d+", nums)}
            if lines and (none := sorted(v for v in plan["leave"] if v >= len(lines))):
                JUMPS.append(f"[LEAVE] there is no found line {', '.join(f'@{v}' for v in none)} (0..{len(lines) - 1})")
            continue
        if kind == "comb":
            sys.exit(f"plan line {n}: `comb` is gone. It set lines the source does not have. Draw the strands you see (hair.md 1), look at them with `T map`")
        head, *body = BODY.split(rest, maxsplit=1)
        body = body[0] if body else ""
        if kind not in plan or not body:
            sys.exit(f"plan line {n}: tone|area|line <name> [options] | x,row x,row ...  or  put <name> <row> <x> <text>  or  run <name> <group> | x,row x,row: {raw}")
        name, *opts = head.split()
        o = dict(w.partition("=")[::2] for w in opts)
        odd = [w for w in o if w not in OPTIONS] if kind == "line" else opts
        if odd:
            like = {w: difflib.get_close_matches(w, OPTIONS, 1, .5) for w in odd}
            JUMPS.append(f"[OPTION] {kind} {name}: {', '.join(f'`{w}`' + (f' (`{like[w][0]}`?)' if like[w] and kind == 'line' else '') for w in odd)}: means nothing here and does nothing" + (f". A line knows {' '.join(OPTIONS)}" if kind == "line" else ""))
        plan[kind].append({"name": name, "opts": o, **dict(zip(("points", "exact"), points(body, n, raw, lines))), "n": n, "thing": thing})
        for w in ("loose", "gap", "snap"):
            if w in o and not re.fullmatch(r"-?\d+(\.\d+)?", o[w]):
                sys.exit(f"plan line {n}: {w}= wants a number, not {o[w]!r}: {raw}")
        if kind == "area" and len({p for p in plan[kind][-1]["points"]}) < 3:
            sys.exit(f"plan line {n}: an `area` is closed by three points and more: {raw}")
        if kind in ("tone", "area") and name not in TONES:
            sys.exit(f"plan line {n}: tone names are {', '.join(TONES)}, not {name!r}")
    never, out = [], {}
    for bad, which, why, how in ((L.refused(plan["put"]), lambda t: [m.group() for m in L.NEVER.finditer(t)],  # they came back in every picture, however often a note named them
                                  "not drawn, for these flat pieces stand in no finished work (they were spelled mark by mark):",
                                  "Look at the line of the source there, then `T flat \"x,row x,row\"` for the groups that lie on it. A flat line of four rows and more is a `line`"),
                                 (N.refused(plan["put"]), lambda t: sum(N.strange(t), ()),
                                  "not drawn, for these small pieces stand in none of 400 finished works. They are the old manner of the boards, written from memory. Behind each: groups of finished works with ink in the same place (works of the diary + of the master).",
                                  "The list is no choice yet: read the line of the source there at ten times, which corner it has, where it enters and leaves the row, then `T corner --dir D --strokes \"x,row x,row; ...\"`. A thing you know from memory only: `T find`")):
        if bad:
            never += [why, *marked([s for _, s in bad], which), how]
            out.update({n: plan["put"][n] for n, _ in bad})
    if out:  # such a piece goes out whole, also when one of its rows is bad: half a mouth reads as another mouth. The rest is drawn
        plan["put"] = [p for n, p in enumerate(plan["put"]) if n not in out]
        plan["gone"] = "[NOT DRAWN] " + ", ".join(f"{p['name']} R{p['row']:02d}" + (f"-{p['row'] + len(p['more']):02d}" if p["more"] else "") for _, p in sorted(out.items())) + f": {len(out)} of {len(plan['put']) + len(out)} pieces left out, each whole. The rest is drawn"
        if loud:
            print("\n".join([plan["gone"], *never]))
    return plan


def marked(lines, which):
    """each refused piece with the very marks in it that nobody writes side by side, where the line does not name them yet"""
    out = []
    for s in lines:
        t = re.search(r"R\d+ `([^`]+|`[^`]+)`", s)
        odd = [g for g in which(t[1]) if g != t[1]] if t else []
        out.append(s[:t.end()] + f" ({' '.join(f'`{g}`' for g in odd)})" + s[t.end():] if odd and not s[t.end():].startswith(" (") else s)
    return out


OPTIONS = ("taut", "nosnap", "snap", "straight", "solid", "marks", "loose", "free", "tip", "nojoin", "gap", "open", "ladder", "fold", "left", "right")  # what a `line` understands

RUNS = {"V/": (5, 8), "V∧": (6, 8), "/,": (3, 7), "/∧": (6, 8), "V": (6, 8), "￣_": (4, 6), "‘i,": (7, 10), "i,": (3, 6), "`､": (9, 12), "-_": (11, 14), "_7": (-6, -4)}  # the groups that carry a long edge by themselves, with the dots a row at which they still stand on each other


def even(rest, n, raw, lines):
    """`run capeR V/ | 402,12.1 428,16.9`: one group in every row whose middle the path passes, with one whole step for each straight stretch"""
    m = re.fullmatch(r"(\S+)\s+(\S+)(?:\s+step=(-?\d+))?\s+\|\s+(.+)", rest.strip())
    if not m:
        sys.exit(f"plan line {n}: run <name> <group> [step=6] | x,row x,row ...: {raw}")
    pts = points(m[4], n, raw, lines)[0]
    if pts[0][1] > pts[-1][1]:
        pts = pts[::-1]
    if any(b[1] <= a[1] for a, b in zip(pts, pts[1:])):
        sys.exit(f"plan line {n} ({m[1]}): a `run` goes down from row to row, no point may lie higher than the one before")
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    rows = [r for r in range(int(ys[0] // E.ROW), int(ys[-1] // E.ROW) + 1) if ys[0] <= r * E.ROW + 9 <= ys[-1]]
    if len(rows) < 2:
        sys.exit(f"plan line {n} ({m[1]}): a `run` passes the middle of two rows at least; one row is a `put`")
    here = [float(np.interp(r * E.ROW + 9, ys, xs)) for r in rows]
    at = [0]
    for r in rows[1:]:
        k = next(i for i in range(1, len(ys)) if r * E.ROW + 9 <= ys[i])
        at.append(at[-1] + (int(m[3]) if m[3] else round((xs[k] - xs[k - 1]) / (ys[k] - ys[k - 1]) * E.ROW)))
    lies = E.edge(m[2])  # the stroke that is the edge lies on the path
    start = round(sum(h - a for h, a in zip(here, at)) / len(at) - lies)
    steps = [b - a for a, b in zip(at, at[1:])]
    off = max(abs(h - lies - start - a) for h, a in zip(here, at))
    if off > 10:
        JUMPS.append(f"[RUN] {m[1]}: with its step it leaves the path by {off:.0f} dots: name the real bend as a point, or another step")
    if m[2] in RUNS and any(not RUNS[m[2]][0] <= s <= RUNS[m[2]][1] for s in steps):
        least, most = RUNS[m[2]]
        lean = {}
        for s in range(least, most + 1):  # the same group with one step it does hold: how far does it leave the path then?
            gap = [h - s * i for i, h in enumerate(here)]
            lean[s] = (max(gap) - min(gap)) / 2
        best = min(lean, key=lean.get)
        JUMPS.append(f"[RUN] {m[1]}: `{m[2]}` goes {' '.join(f'{s:+d}' for s in steps)}; it holds together only at {least} to {most} dots a row (bare.md 2). "
                     + (f"With `step={best}` in every row it leaves the path by {lean[best]:.0f} dots, and stands" if lean[best] <= 10 else "The line is no straight one: another group, or one turn"))
    return {"name": m[1], "row": rows[0], "x": start, "slide": 0, "nail": True, "text": m[2], "more": [(s, m[2]) for s in steps]}


lab = K.lab


class Colours:
    """Which tone the source asks for at every dot of every row, from sample points and drawn areas."""
    def __init__(self, src, meta, plan):
        self.rows, self.cols = meta["rows"], meta["cols"]
        im = src.resize((self.cols, self.rows * E.ROW), Image.LANCZOS)
        px = lab(np.array(im))
        self.names = list(TONES)
        proto = []
        for t in plan["tone"]:
            for x, y in t["points"]:
                x, y = int(x), int(y)
                if 0 <= x < self.cols and 0 <= y < px.shape[0]:
                    q = px[max(0, y - 2):y + 3, max(0, x - 2):x + 3].reshape(-1, 3)
                    proto.append((self.names.index(t["name"]), np.median(q, 0)))
        none = self.names.index("none")
        white = lab(np.full((1, 1, 3), 255, np.uint8))[0, 0]
        if proto and min(np.abs(c - white).sum() for _, c in proto) > 9:  # white paper is no hair, also when nobody says so
            proto.append((none, white))
        if proto:
            dist = np.stack([((px - c) * np.array([1, 1.2, 1.2])) ** 2 for _, c in proto]).sum(-1)
            near = dist.argmin(0)
            cls = np.array([k for k, _ in proto])[near]
        else:
            cls = np.full(px.shape[:2], none)
        for ar in plan["area"]:
            m = Image.new("1", (self.cols, self.rows * E.ROW), 0)
            ImageDraw.Draw(m).polygon(ar["points"], fill=1)
            cls = np.where(np.array(m), self.names.index(ar["name"]), cls)
        self.map = cls
        # share of every tone along each row
        self.sum = np.zeros((len(self.names), self.rows, self.cols + 1))
        for k in range(len(self.names)):
            v = (cls == k).reshape(self.rows, E.ROW, self.cols).mean(1)
            self.sum[k, :, 1:] = v.cumsum(1)

    def shares(self, r, a, b):
        a, b = max(0, min(a, b)), min(self.cols, max(a, b))
        if b - a < 1 or not 0 <= r < self.rows:
            return {"none": 1.0}
        cut = 1 if b - a > 6 else 0
        v = (self.sum[:, r, b - cut] - self.sum[:, r, a + cut]) / max(1, b - a - 2 * cut)
        return {n: float(x) for n, x in zip(self.names, v) if x > .02} or {"none": 1.0}

    def __call__(self, r, a, b):
        a, b = max(0, min(a, b)), min(self.cols, max(a, b))
        if b - a < 1 or not 0 <= r < self.rows:
            return "none"
        cut = 1 if b - a > 6 else 0
        v = self.sum[:, r, b - cut] - self.sum[:, r, a + cut]
        return self.names[int(v.argmax())]


def before(path):
    """was(row, x, text): did this piece stand there in the round before?"""
    rows = Path(path).read_text(encoding="utf-8-sig").split("\n")
    at = []
    for s in rows:
        x, here = 0, {}
        for i, c in enumerate(s):
            here[x] = i
            x += E.char_width(c)
        at.append(here)
    return lambda r, x, t: r < len(rows) and x in at[r] and rows[r].startswith(t, at[r][x])


def changed(new, old):
    """names of the lines and pieces that are new or changed since the round before"""
    def split(t):
        out = [s.split("#")[0].strip() if s.lstrip().startswith(("tone", "area")) else s.strip() for s in t.replace("\ufeff", "").split("\n")]
        return [s for s in out if s and not s.startswith("#")]
    a, b = split(new), split(old)
    diff = [s for s in a if s not in set(b)] + [s for s in b if s not in set(a)]
    return {s.split()[1] for s in diff if s.split()[0] in ("line", "put", "run")}


def stirred(src, meta, new, old):
    """[row, x] where the plan asks for another tone than the plan of the round before"""
    a, b = (Colours(src, meta, p).map for p in (new, old))
    return (a != b).reshape(meta["rows"], E.ROW, meta["cols"]).mean(1) > .3


def ways(plan, edge, notes, known=tuple(E.STEEP)):
    """the paths of the plan's lines, laid on the drawn lines of the source: [(line, options, path, marks)], names of those that found none"""
    free, ready = [], []
    for ln in plan["line"]:
        o = ln["opts"]
        pts = ln["points"]
        if "open" in o and not (o.get("left") or o.get("right")):
            sys.exit(f"plan line {ln['n']}: an open end needs right=-=ﾆ (the tone lies at its right) or left=ﾆ=- (at its left); right=-= and left==- are shorter")
        if len(pts) < 2:
            notes.append(f"[LINE] {ln['name']}: a line needs two points")
            continue
        path = E.fine(pts) if "straight" in o or ln["exact"] else E.smooth(pts)
        if "nosnap" not in o and not ln["exact"]:
            moved, on = E.snap(path, edge, int(o.get("snap", 5)))
            if on >= .3:  # to the line of the source, but never into a row that the plan did not name
                y = [p[1] for p in pts]
                low, high = min(y) // E.ROW * E.ROW + .5, max(y) // E.ROW * E.ROW + E.ROW - .5
                moved[:, 1] = np.clip(moved[:, 1], min(low, min(y)), max(high, max(y)))
                path = moved
            else:
                free.append(ln["name"])
        if o.get("free") not in (None, "", "top", "foot"):
            sys.exit(f"plan line {ln['n']} ({ln['name']}): free (both ends), free=top or free=foot")
        marks = o.get("marks")
        if "straight" in o and not marks and np.ptp(path[:, 0]) <= 5 and np.ptp(path[:, 1]) > 30:  # a wall, a rod
            marks = "|"
        odd = [g for g in marks.split("+") if g not in known] if marks else []
        if odd:
            sys.exit(f"plan line {ln['n']} ({ln['name']}): {' '.join(odd)} is no mark of a line. Marks: {' '.join(known)} (several: with `+` between them, `marks=/+|+‘,`" + ("" if len(known) == len(E.STEEP) else f"; {' '.join(E.ONLY_WHITE)} only with --bare; for V take ∨") + "; other glyphs: put)")
        for k, part in enumerate(opened(path, o.get("gap"), ln, notes)):
            ready.append(({**ln, "name": ln["name"] + "'" * k, "whole": ln["name"]}, o, part, marks))
    return ready, free


def opened(path, gap, ln, notes):
    """the path without the rows of `gap=12,17`: there the line turns from a slant into an upright, and the master sets no mark"""
    if gap is None:
        return [path]
    if not re.fullmatch(r"\d+(,\d+)*", gap):
        sys.exit(f"plan line {ln['n']} ({ln['name']}): gap=<row>[,<row>]: the rows in which the line stays open, not {gap!r}")
    parts = [path]
    for r in sorted(int(v) for v in gap.split(",")):
        top, foot, new = r * E.ROW, (r + 1) * E.ROW, []
        for q in parts:
            above, below = q[q[:, 1] < top], q[q[:, 1] >= foot]
            if len(above) < 2 or len(below) < 2 or len(above) + len(below) == len(q):
                new.append(q)
                continue
            new += [above, below] if q[0][1] < q[-1][1] else [below, above]
        if len(new) == len(parts):
            notes.append(f"[LINE] {ln['name']}: gap={r} opens nothing, the line does not pass through row {r}")
        parts = new
    return parts


def build(d, meta, src, plan, say=None, keep=None, pale=False, new=None, bare=False):
    E.on_white(bare)
    one = beyond(ground(d, src).resize((meta["cols"], meta["rows"] * E.ROW), Image.LANCZOS), meta)
    edge = E.edges(one)
    page = E.Page(meta["cols"], meta["rows"], Colours(src, meta, plan))
    page.kind("pale" if pale else "toned")
    page.keep = keep if new else None  # without the plan of the round before nobody knows what was changed
    page.new, page.stir = new or (set(), None)
    notes = []
    ready, free = ways(plan, edge, notes, [g for g in E.STEEP if bare or g not in E.ONLY_WHITE])
    paths = [(ln["name"], path) for ln, _, path, _ in ready]
    for ln, o, path, marks in ready:
        E_line = E.Line(ln["name"], path, float(o.get("loose", 3 if W.limb(ln["name"]) else 4 if bare and W.kind(ln["name"]) == "hair" else 5)), marks.split("+") if marks else None, None, "solid" in o, o.get("left", "=-" if o.get("fold") == "l" else ""), o.get("right", "-=" if o.get("fold") == "r" else ""), "ladder" in o, None if ln["whole"] in page.new else keep, "nojoin" in o, "open" in o, "straight" in o, "taut" in o)
        if "taut" in o and (W.limb(ln["name"]) or W.kind(ln["name"]) == "hair"):
            notes.append(f"[TAUT] {ln['name']}: `taut` rules out every swell, and an arm, a leg, a neck, a lock lives by it. Without the word the line follows its form (bare.md 2)")
        elif "taut" in o and E.WHITE.on and not E_line.calm:
            notes.append(f"[TAUT] {ln['name']}: `taut` is for a long edge of five rows and more that leans to one side from end to end (side of a cape, a coat, a skirt). This one is short, upright or swings: it follows its path instead")
        if not E_line.parts:
            notes.append(f"[SHORT] {ln['name']}: too short for a mark; use put")
            continue
        page.add(E_line)
    names = [q["name"] for q in plan["line"] + plan["put"]]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        notes.append("[NAME] used more than once, the notes cannot tell them apart: " + ", ".join(twice))
    for p in plan["put"]:
        page.add(E.Put(p["row"], p["x"], p["text"], p["slide"], p["name"], more=p["more"]))
        page.lines[-1].nail = p.get("nail", False)
    page.solve(8, say)
    rows = page.text()
    E.on_white(False)  # what comes after measures with the usual tables
    for r, mark, one, two in page.joined:
        notes.append(f"[JOINED] R{r:02d} {mark}: {one} ends on {two} (`nojoin` on {one} if they only pass each other)")
    for r, mark, one, two in getattr(page, "closed", ()):
        notes.append(f"[JOINED] R{r:02d} {mark}: {one} and {two} close here in one tip, what the plan has below it is left out (`nojoin` on {one} to keep both to their ends)")
    if free:
        notes.append("drawn off the lines of the source: " + ", ".join(free))
    return page, rows, notes, paths


def inked(text):
    """the pieces of a row as `manner.pieces` has them, but a lone `ﾆ` is a mark of an ornament, and `-` `=` outside a tone are strokes: the end of a brow, `_､--`"""
    for x, t, g in M.pieces(text):
        core = t.strip(" 　.")
        if g and M.tone_name(t) == "black" and E.width(core) <= 24:
            cut = [(t.index(core), t.index(core) + len(core))]
        else:
            cut = [m.span() for m in re.finditer("[-=]+", t)] if g and M.tone_name(t) == "none" else []
        if not cut:
            yield x, t, g
            continue
        at = 0
        for a, b in [*cut, (len(t), len(t))]:
            for k, (u, gap) in enumerate(((t[at:a], True), (t[a:b], False))):
                if u:
                    yield x + E.width(t[:a if k else at]), u, gap
            at = b


def splice(new, old, x0, x1, nailed=()):
    """(the row with the glyphs of `old` between two places and those of `new` beside them, [(x, text)] of `new` that found no room there, [(x, text)] of `old` that the border cuts off).
    What is held stands to the dot; what is new goes aside for it, up to seven dots, so that every gap can be written; [(x, text)] nailed by the plan last."""
    A, B = list(inked(new)), list(inked(old))
    after = [{}, {}]  # the gap behind a piece, up to the piece that followed it in its own text
    for k, P in enumerate((A, B)):
        for (x, t, g), (xn, tn, gn), n in zip(P, P[1:], P[2:] + [None]):
            if not g and gn and n and not n[2]:
                after[k][x, t, n[0]] = tn
            elif not g and not gn:
                after[k][x, t, xn] = ""
    mid = lambda x, t: x + E.width(t) / 2
    held = [(x, t, 1) for x, t, g in B if not g and x0 <= mid(x, t) < x1]
    free = [(x, t, 0) for x, t, g in A if not g and not x0 <= mid(x, t) < x1]
    free = [q for q in free if min(abs(mid(*q[:2]) - x0), abs(mid(*q[:2]) - x1)) > 14 or not any(q[1] == t and abs(q[0] - x) <= 9 for x, t, _ in held)]  # one stroke, once from each text
    for x, t, g in A:  # a stroke on the border that neither text would bring
        if not g and x0 <= mid(x, t) < x1 and min(mid(x, t) - x0, x1 - mid(x, t)) <= 12 and all(x + E.width(t) <= a or a + E.width(b) <= x for a, b, _ in held + free) and not any(abs(mid(x, t) - mid(a, b)) < 14 for a, b, _ in held + free):
            free.append((x, t, 0))
    ink = sorted(free + held)
    lost = [(x, t) for x, t, g in B if not g and x < x1 + 4 and x + E.width(t) > x0 - 4 and not any(abs(a - x) < 12 for a, b, _ in ink)]

    def between(a, b, w):
        """the text of a gap of `w` dots before the piece `b`; a = (the piece before it, dots it went aside), (None, 0) at the start of the row"""
        (p, d), (q, e) = a, b
        if w < 0:
            return None
        if p and p[2] == q[2] and d == e and (p[0], p[1], q[0]) in after[q[2]]:  # neighbours in one text: what stood between them stays, letter for letter
            return after[q[2]][p[0], p[1], q[0]]
        at = q[0] + e - w
        stood = [next((g for x, g, gap in P if gap and x == at and E.width(g) == w), None) for P in (A, B)]
        if (not p or p[2] == q[2] or stood[0] == stood[1]) and (same := stood[q[2]]):
            return same
        near = next((g for x, g, gap in [*B, *A] if gap and x <= at + w / 2 < x + E.width(g)), "")
        text = E.filling(M.tone_name(near) if p else "none", w, not p, p[1] if p else "", q[1])
        return text if E.width(text) == w else None

    firm = {q: 20 if any(q[0] < x + E.width(t) and x < q[0] + E.width(q[1]) for x, t in nailed) else 1 for q in ink if not q[2]}
    out = []
    while True:
        ways = {0: (0.0, [(None, 0, "")])}  # dots the last piece went aside -> (cost, the row so far)
        for q in ink:
            now = {}
            for d, (c, so) in ways.items():
                p = so[-1][0]
                for e in (0,) if q[2] else range(-7, 8):
                    w = q[0] + e - (p[0] + d + E.width(p[1]) if p else 0)
                    if (g := between((p, d), (q, e), w)) is not None and (v := c + abs(e) * firm.get(q, 1) + .8 * min(3, len(re.findall("[.:]", g)))) < now.get(e, (9e9,))[0]:
                        now[e] = v, [*so, (q, e, g)]
            if not now:  # no room for something new beside what is held
                break
            ways = now
        else:
            break
        near = [p for p in ink if not p[2]]
        if not near:  # two held pieces, and between them stood something that cannot be written again: never seen, the old text has written it
            return old, [], lost
        gone = min(near, key=lambda p: max(0, max(p[0], q[0]) - min(p[0] + E.width(p[1]), q[0] + E.width(q[1]))))
        ink.remove(gone)
        x, t, _ = gone
        wall = min((p for p in ink if p[2]), key=lambda p: abs(p[0] + E.width(p[1]) / 2 - x - E.width(t) / 2), default=None)
        if wall and len(t) > 2 and len(set(t)) == 1:  # a level line ends where the held part begins
            ink = sorted([*ink, (x, t[:-1], 0) if wall[0] > x else (x + E.width(t[0]), t[1:], 0)])
        else:
            out.append((x, t))
    return "".join(g + q[1] for q, _, g in min(ways.values(), key=lambda v: v[0])[1] if q), out, lost


def strayed(row, old, x0, x1):
    """[(text, dots)]: held pieces that do not stand where they were held"""
    out = []
    for x, t in [(x, t) for x, t, g in inked(old) if not g and x0 <= x + E.width(t) / 2 < x1]:
        at = [E.width(row[:m.start()]) - x for m in re.finditer(re.escape(t), row)]
        if 0 not in at:
            out.append((t, min(at, key=abs, default=None)))
    return out


def ends(ready, plan, cols, rows, reach=13, box=None, quad=None):
    """what every end of every line meets: [(name, "begins"/"ends", x, y, who or None)]"""
    out = []
    boxes = []
    for p in plan["put"]:
        x = p["x"]
        for k, (dx, t) in enumerate([(0, p["text"]), *p["more"]]):
            x += dx
            t2 = t.lstrip()
            boxes.append((p["name"], x + E.width(t) - E.width(t2), (p["row"] + k) * E.ROW, x + E.width(t), (p["row"] + k + 1) * E.ROW))
    for ln, o, path, _ in ready:
        for word, (x, y) in (("begins", path[0]), ("ends", path[-1])):
            best = None
            for other, _, q, _ in ready:
                if other is not ln:
                    d = np.hypot(q[:, 0] - x, (q[:, 1] - y) * .7).min()
                    if d <= reach and (best is None or d < best[0]):
                        best = float(d), other["name"]
            for name, a, t, b, u in boxes:
                if name == ln["name"] and "piece" in o:
                    continue
                d = float(np.hypot(max(a - x, 0, x - b), max(t - y, 0, y - u) * .7))
                if d <= reach and (best is None or d < best[0]):
                    best = d, name
            left, top, right, foot = box or (0, 0, cols, rows * E.ROW)  # what the picture itself cuts may simply stop
            if best is None and (x < max(8, left + 8) or x > min(cols - 8, right - 8) or y < max(10, top + 10) or y > min(rows * E.ROW - 10, foot - 10) or quad and depth(x, y, quad) < 10):
                best = 0, "the rim"
            out.append((ln["name"], word, float(x), float(y), best and best[1], "tip" in o or o.get("free") == "" or o.get("free") == ("foot" if (y, word) >= max((path[0][1], "begins"), (path[-1][1], "ends")) else "top")))
    return out


def pieces_as_lines(plan):
    """every `put` or `run` of strokes through three rows and more as a path, so that its ends can be asked like those of a line"""
    out = []
    for p in plan["put"]:
        if not p["more"][1:] or W.kind(p["name"]) in ("eye", "nose", "mouth", "frill") or re.match("eye|brow|nose|mou|lip", p["name"].lower()):
            continue
        x, path = p["x"], []
        for k, (dx, t) in enumerate([(0, p["text"]), *p["more"]]):
            x += dx
            if not C.STROKE.fullmatch(t.strip()) and t.strip() not in E.NUM and t.strip() not in RUNS:
                break
            low = x + E.width(t) - E.width(t.lstrip())
            pen = E.pen(t.strip())[0]
            path += [(low + pen[1], (p["row"] + k) * E.ROW + 1), (low + pen[16], (p["row"] + k) * E.ROW + E.ROW - 1)]
        else:
            out.append(({"name": p["name"]}, {"piece": ""}, np.array(path, float), None))
    return out


TONED = ((-13, "／"), (-6, "/"), (-3, "√"), (2, "|"), (5, "ﾔ"), (9, "‘,"), (13, "｀､"), (99, "＼"))
PALE = ((-13, "／"), (-5, "/"), (3, "|"), (8, "‘,"), (13, "`､"), (99, "＼"))  # on white (bare.md 2): no `ﾔ`, no `l` for a lean (`BETWEEN` in watch.py says how the line turns), and `√` only where its bar runs into something or a limb turns


def stretches(s):
    """[(first, last)] of the straight pieces of a line, by its dots a row: a line that bends once is two of them, and the mean of both is no slope it has"""
    best = [(0, 0)]
    for k in range(1, len(s) + 1):
        best.append(min((best[j][0] + 6 + sum(abs(v - float(np.median(s[j:k]))) for v in s[j:k]), j) for j in range(k)))
    out, k = [], len(s)
    while k:
        out.append((best[k][1], k - 1))
        k = best[k][1]
    return out[::-1]


def slopes(ready, r0, r1, x0, x1, bare=False, beside=()):
    """for every line of two rows and more: its dots a row, the mark of that slope, `!` where a slope turns back for one row. beside = strokes of the plan that are no paths"""
    out, held = [], {}
    falls = [(p if p[-1, 1] >= p[0, 1] else p[::-1]) for _, _, p, _ in [*ready, *beside]]
    for (ln, _, _, _), path in zip(ready, falls):
        ys, xs = path[:, 1], path[:, 0]
        a, b = int(np.ceil(ys[0] / E.ROW - .5)), int(np.ceil(ys[-1] / E.ROW - .5)) - 1  # rows it goes through for half their height and more
        if b <= a or np.any(np.diff(ys) < -1) or b < r0 or a > r1 or xs.max() < x0 or xs.min() > x1:
            continue
        cut = [(max(ys[0], r * E.ROW), min(ys[-1], (r + 1) * E.ROW)) for r in range(a, b + 1)]
        s = [round((np.interp(v, ys, xs) - np.interp(u, ys, xs)) * E.ROW / (v - u)) for u, v in cut]

        def near(k):
            """does another stroke stand where the bar of a `√` ends?"""
            y, x = (a + k) * E.ROW + 3, np.interp((a + k) * E.ROW + 9, ys, xs)
            return any(3 <= np.interp(y, q[:, 1], q[:, 0]) - x <= 18 for q in falls if q is not path and q[0, 1] <= y <= q[-1, 1])

        def mark(k):
            v = s[k]
            if abs(v) > 22:
                return "~"
            if bare and -5 <= v <= -2 and (near(k) or W.limb(ln["name"]) and any(-5 <= q <= -2 for q in s[max(0, k - 1):k] + s[k + 1:k + 2])):
                return "√"
            return next(m for top, m in (PALE if bare else TONED) if v <= top)

        turn = [k for k in range(1, len(s) - 1) if (s[k] - s[k - 1]) * (s[k + 1] - s[k]) < 0 and min(abs(s[k] - s[k - 1]), abs(s[k + 1] - s[k])) > 3]
        out.append(f"  {ln['name']} R{a:02d}-{b:02d}: " + " ".join(f"{v}{'!' if k in turn else ''}" for k, v in enumerate(s)) + " = " + " ".join(map(mark, range(len(s)))))
        for u, v in stretches(s):
            d = sum(s[u:v + 1]) / (v - u + 1)
            if v - u > 2 and W.between(d):
                held.setdefault(W.between(d), []).append(f"{ln['name']}{'' if v - u + 1 == len(s) else f' R{a + u:02d}-{a + v:02d}'} {d:+.0f}")
    out += [f"  between two marks, on white: {', '.join(who)}: {say} (bare.md 2)" for say, who in held.items()]
    return out


def cmd_map(a):
    """the lines of the plan as a pen drawing, before any glyph: is every line a thing, and does it end on something?"""
    d, meta, src = load(a.dir)
    plan = read_plan(a.plan or d / "plan.txt", found(d))
    one = beyond(ground(d, src).resize((meta["cols"], meta["rows"] * E.ROW), Image.LANCZOS), meta)
    told = []
    ready, _ = ways(plan, E.edges(one), told)
    r0, r1 = pair(a.rows, 0, meta["rows"] - 1, one=True)
    x0, x1 = pair(a.x, 0, meta["cols"])
    z, beside_ = fitted(a.zoom, x1 - x0, (r1 + 1 - r0) * E.ROW, 3)
    base = crop(d, meta, src, r0, r1, x0, x1, z)
    full = Colours(src, meta, plan)
    shade = {"none": 255, "sheer": 240, "fine": 228, "light": 236, "hair": 214, "dense": 200, "black": 178}
    grey = np.array([shade.get(n, 200) for n in full.names], np.uint8)[full.map]
    pen = Image.fromarray(grey).crop((x0, r0 * E.ROW, x1, (r1 + 1) * E.ROW)).resize(base.size, Image.NEAREST).convert("RGB")
    pale = Image.blend(base, Image.new("RGB", base.size, "white"), .55)
    at = lambda x, y: ((x - x0) * z, (y - r0 * E.ROW) * z)
    small = ImageFont.truetype(str(E.RES / "HeadKasen-Web.ttf"), max(12, int(6 + 2.4 * z)))
    sheet = []
    for pic, names in ((pale, True), (pen, False)):
        q = ImageDraw.Draw(pic)
        for i, (ln, o, path, _) in enumerate(ready):
            q.line([at(*p) for p in path], fill=INKS[i % 5] if names else (0, 0, 0), width=max(1, round(z * .8)))
        for p in plan["put"]:
            x = p["x"]
            for k, (dx, t) in enumerate([(0, p["text"]), *p["more"]]):
                x += dx
                im = E.draw([t], 1)
                im = im.resize((max(1, int(im.width * z)), max(1, int(im.height * z))), Image.LANCZOS)
                X, Y = at(x, (p["row"] + k) * E.ROW)
                pic.paste((0, 0, 0), (int(X), int(Y)), im.point(lambda v: 255 - v))
        if names:
            for i, (ln, o, path, _) in enumerate(ready):
                m = path[len(path) // 2]
                q.text(at(m[0] + 3, m[1] - 8), ln["name"], fill=INKS[i % 5], font=small, stroke_width=2, stroke_fill="white")
        sheet.append((pic, q))
    loose = []
    for name, word, x, y, who, said in ends(ready, plan, meta["cols"], meta["rows"], box=meta.get("box"), quad=meta.get("quad")):
        if who is None and not said:
            loose.append(f"[LOOSE] {name} {word} at R{int(y // E.ROW):02d} x {x:.0f}: it meets nothing there. Look at the source: what does it come out of, or run into? Carry it on to that, end it in one point with its partner, or write `free` when it really stops in the open")
            for _, q in sheet:
                X, Y = at(x, y)
                q.ellipse((X - 3 * z, Y - 3 * z, X + 3 * z, Y + 3 * z), outline=(230, 0, 0), width=max(2, int(z)))
    (side if beside_ else stack)([ruled(t, r0, r1, x0, x1, z) for t in (base, *(p for p, _ in sheet))]).save(a.out)
    own = pieces_as_lines(plan)
    air = [f"{name} {word} R{int(y // E.ROW):02d} x {x:.0f}" for name, word, x, y, who, _ in ends([*own, *ready], plan, meta["cols"], meta["rows"], box=meta.get("box"), quad=meta.get("quad"))[:2 * len(own)] if who is None]
    if air:
        loose.append(f"[LOOSE] written pieces with an end that meets nothing: {', '.join(air[:10])}{f' and {len(air) - 10} more' if len(air) > 10 else ''}")
    print("\n".join(H.folded(JUMPS + told + loose)) or (f"every end of {len(ready)} lines and {len(own)} written strokes meets something" if ready or own else "no `line` and no stroke through three rows in the plan: no end was looked at"))
    JUMPS.clear()
    bare = getattr(a, "bare", False)
    said = slopes(ready, r0, r1, x0, x1, bare, own)
    if said:
        print(f"dots a row, line by line, and the mark that lies so {'on white (bare.md 2)' if bare else 'beside tone (glyphs.md 1; for the round without tone `--bare`)'}; `!` = it goes back there:\n" + "\n".join(said))
    if a.rows or a.x:
        print("a part only: `left.png` (what nobody has drawn) comes with the whole, `T map --dir D --out ..`")
    else:
        left_out(d, meta, src, plan, Path(a.out).with_name("left.png"))
    print(f"open: {a.out} (source | your lines on it | your lines alone, tones as grey). Read the right one as a drawing: does it show the person without the source?")


def left_out(d, meta, src, plan, out, rows=None, r0=0, r1=None, x0=0, x1=None):
    """found lines of the source that neither a path nor a piece follows; with rows = a finished text: that no stroke follows"""
    r1, x1 = meta["rows"] - 1 if r1 is None else r1, x1 or meta["cols"]
    ink = E.draw((without_tone(rows) + [""] * meta["rows"])[:meta["rows"]], 1, meta["cols"]) if rows else Image.new("L", (meta["cols"], meta["rows"] * E.ROW), 255)
    q = ImageDraw.Draw(ink)
    if not rows:
        one = beyond(ground(d, src).resize((meta["cols"], meta["rows"] * E.ROW), Image.LANCZOS), meta)
        for _, _, path, _ in ways(plan, E.edges(one), [])[0]:
            q.line([tuple(p) for p in path], fill=0, width=1)
        for p in plan["put"]:
            x = p["x"]
            for k, (dx, t) in enumerate([(0, p["text"]), *p["more"]]):
                x += dx
                im = E.draw([t], 1)
                ink.paste(0, (x, (p["row"] + k) * E.ROW), im.point(lambda v: 255 - v))
    lines = found(d)
    if not (Path(d) / "lines.json").exists():
        print(f"[LEFT] nobody can say what is missing: {d} has no found lines (lines.json). `T frame` writes them")
        return
    if JUMPS:
        print("\n".join(H.folded(JUMPS)))
    if not lines:
        print("[LEFT] nothing to compare with: `T frame` found no line in this source. A soft or empty picture? See references/lineart.md")
        return
    got = [g for g in O.undrawn(lines, ink, skip=plan["leave"]) if any(r0 * E.ROW <= y < (r1 + 1) * E.ROW and x0 <= x < x1 for x, y in g[2])]
    if not got:
        print("no long line of the source is left without a stroke or a reason")
        return
    z = fitted(0, x1 - x0, (r1 + 1 - r0) * E.ROW, 1)[0]
    pic = Image.blend(crop(d, meta, src, r0, r1, x0, x1, z), Image.new("RGB", (round((x1 - x0) * z), round((r1 + 1 - r0) * E.ROW * z)), "white"), .45)
    q = ImageDraw.Draw(pic)
    at = lambda x, y: ((x - x0) * z, (y - r0 * E.ROW) * z)
    pic.paste((90, 90, 200), (0, 0), ink.crop((x0, r0 * E.ROW, x1, (r1 + 1) * E.ROW)).resize(pic.size, Image.NEAREST).point(lambda v: 255 - v))
    for i, (n, long, run) in enumerate(got):
        q.line([at(*p) for p in run], fill=(220, 0, 0), width=max(2, round(z * 1.2)))
    for i, (n, long, run) in enumerate(got):
        m = run[len(run) // 2]
        q.text((at(*m)[0] + 3, at(*m)[1] - 7), str(n), fill=(0, 120, 0), font=SMALL, stroke_width=2, stroke_fill="white")
    ruled(pic, r0, r1, x0, x1, z).save(out)
    print(f"[LEFT] {len(got)} long lines of the source have neither a stroke nor a reason (the longest: {' '.join(f'@{n}' for n, _, _ in got[:14])}). Open {out}: red = not drawn, blue = yours. Draw it, or write into the plan `leave @{got[0][0]} | why` (glyphs.md 7: second of two close lines, inside of one thing, background). The master leaves many out; the fault is a line nobody has thought about")


def cmd_left(a):
    d, meta, src = load(a.dir)
    plan = read_plan(a.plan or d / "plan.txt", found(d))
    rows = Path(a.aa).read_text(encoding="utf-8-sig").rstrip("\n").split("\n") if a.aa else None
    left_out(d, meta, src, plan, a.out, rows, *pair(a.rows, 0, meta["rows"] - 1, one=True), *pair(a.x, 0, meta["cols"]))


def cmd_face(a):
    """eyes, nose, mouth, chin: the proportions of the source, their places on the canvas, and what the drawing is off"""
    d, meta, src = load(a.dir)
    face = known_face(d)
    for n in ("nose", "mouth", "chin"):
        v = getattr(a, n)
        if v:
            two = n == "mouth" and (len(v.split()) in (2, 3) or len(v.split()) > 5)
            if not all(re.fullmatch(r"-?[\d.]+,[\d.]+", q) for q in (v.split() if two else [v])):
                raise SystemExit(f"--{n} takes x,row off the ruler of `T look`, x in dots, the row with its tenths: 262,18.4" + ("; better both corners, \"240,18.3 278,18.5\": then its width is measured too; an open mouth by six points and more once round the edge of the opening" if n == "mouth" else ""))
            ends, low, edge = sorted([float(q) for q in p.split(",")] for p in (v.split() if two else [v])), None, None
            if len(ends) > 5:
                edge = [[float(q) for q in p.split(",")] for p in v.split()]
                ends, low = MO.three(edge)
            elif len(ends) == 3:
                low = max(ends, key=lambda q: q[1])
                ends.remove(low)
                if (low[1] - max(q[1] for q in ends)) * E.ROW < 3 or not ends[0][0] < low[0] < ends[1][0]:
                    raise SystemExit("--mouth: of three points two are the corners and one is the lowest point of an open mouth, below both and between them. A closed mouth has two")
            face[n] = [sum(q[k] for q in ends) / len(ends) for k in (0, 1)]
            if n == "mouth":
                face.pop("mouth_ends", None)
                face.pop("mouth_floor", None)
                face.pop("mouth_line", None)
                if edge:
                    face["mouth_line"] = edge
                if two:
                    face["mouth_ends"] = ends
                if low:
                    face["mouth_floor"], face[n][1] = low, (face[n][1] + low[1]) / 2
    under = getattr(a, "under", None)
    if a.jaw or under:
        face["jaw"] = J.read(a.jaw, under, a.chin)
        if not a.chin and (at := J.tip(face["jaw"])):
            face["chin"] = list(at[:2])
    if not face.get("jaw") and not face.get("chin"):
        raise SystemExit("read them off the source first (`T look --dir D` from the eyes to the collar): --nose x,row --mouth \"x,row x,row\" (its two corners) --jaw \"x,row .. | x,row ..\", both sides from beside the eye down, also behind the hair; where the jaw turns into a level line, the line from there as --under. Without a jaw at least --chin x,row")
    (d / "face.json").write_text(json.dumps(face), encoding="utf-8")
    a.out = a.out or str(d / "face.png")
    want, eyes = F.places(meta, face), F.eyes_of(meta)
    if a.mouth and not (a.nose or a.jaw or a.chin or under or a.plan or a.aa) and want:  # the jaw stands and is not opened again
        print(f"mouth: {want['mouth'][2]:.2f} of the way from the eyes to the chin (usual 0.57)" + (f", {face['mouth_ends'][1][0] - face['mouth_ends'][0][0]:.0f} dots wide" + (f" and {(face['mouth_floor'][1] - min(q[1] for q in face['mouth_ends'])) * E.ROW:.0f} high" if face.get("mouth_floor") else "") + ". Now `T mouth --dir D`" + (": which marks lie on which stretch of the edge" if face.get("mouth_line") else ": it lays the pairs into the face you drew") if face.get("mouth_ends") else ". Better both corners, \"x,row x,row\": then `T mouth` can lay the pairs"))
        F.sheet(ground(d, src), None, meta, face, want, a.out)
        print(f"open: {a.out} (blue = the height you read): does it cross both corners?")
        return
    if want:
        print("0 = floor of the iris, 1 = the chin" + (", measured along the tilted face" if want["eye"]["tilt"] else ""))
        print("\n".join(F.offers(want, face) + want["odd"]))
    else:
        print("[EYES] this canvas knows no two eyes (`T eyes`, `T frame --eyes`): only the jaw is measured, nose and mouth are not. With one eye or a side face compare by hand: floor of the iris 0, chin 1")
    if face.get("jaw"):
        print("\n".join(J.offer(face["jaw"], bool(want) and (want["chin"][1] - want["eye"]["floor"]) / E.ROW <= 4.6)))
    ink = None
    if a.aa:
        ink = E.draw((Path(a.aa).read_text(encoding="utf-8-sig").rstrip("\n").split("\n") + [""] * meta["rows"])[:meta["rows"]], 1, meta["cols"] + 60)
    plan = Path(a.plan) if a.plan else None
    if plan:
        plan = read_plan(plan, found(d))
        print("\n".join(F.coverage(meta, face, plan) + (F.faults(meta, face, plan) or ["nothing is off in what was asked"])))
    if not want and not face.get("jaw"):
        raise SystemExit("without two eyes and without a jaw there is nothing to show")
    F.sheet(ground(d, src), ink, meta, face, want, a.out)
    print(f"open: {a.out} (green = middle of the face, blue = 0, nose, mouth, 1; yellow = the jaw you read, light blue where something hides it). Does the yellow line lie on the jaw? Beside it the line stands alone on white: is that the face of this person? Only then marks")
    if (can := J.whole_chins(face["jaw"])) if face.get("jaw") else []:
        page = str(Path(a.out).with_name(Path(a.out).stem + ".chins.png"))
        if Q.form_sheet({"chin": [f for _, f in can]}, page, [k for k, _ in can]):
            print(f"open: {page} (the chins that can lie on this line, out of finished works at real size): which of them does what the line of the source does? That one first, then the cheeks up from it, every mark joined to the next (face.md 7)")


def beside(page, r, x, n, but=None):
    """names of the pieces of a row that stand nearest to x"""
    near = sorted((it for it in page.by_row.get(r, ()) if it[1].name != but), key=lambda it: abs(sum(page.now(it)[1:]) / 2 - x))[:n]
    return " or ".join(dict.fromkeys(it[1].name for it in near)) or "nothing"


def flooded(gaps, classes, none, least=30):
    """[(row, x0, x1)]: places the plan keeps blank and that a filled gap runs over; gaps = [(row, x, width, tone, _)] as the page has filled them"""
    out = []
    for r, x, w, tone, _ in gaps:
        a, b = int(x), min(int(x + w), classes.shape[1])
        if tone in ("none", "sheer") or b <= a:
            continue
        blank = (classes[r * E.ROW + 4:r * E.ROW + 14, a:b] == none).mean(0) > .9
        edge = np.flatnonzero(np.diff(np.concatenate([[0], blank, [0]])))
        out += [(r, a + int(p), a + int(q)) for p, q in zip(edge[::2], edge[1::2]) if q - p >= least]
    return out


def holes(page, paths, reach=16):
    """rows between two lines that go on into each other in which neither of them got a stroke"""
    out = []
    rows = {}
    for ln in page.lines:  # what goes on behind a stroke of another line is a second entry with the same name
        if ln.parts:
            rows.setdefault(ln.name, []).extend(p.row for p in ln.parts)
    falling = {name: (path if path[0][1] <= path[-1][1] else path[::-1]) for name, path in paths}
    rows = {name: sorted(v) for name, v in rows.items()}
    for one, p in falling.items():
        for two, q in falling.items():
            if one.rstrip("'") == two.rstrip("'") or one not in rows or two not in rows or math.dist(p[-1], q[0]) > reach:
                continue
            first, last = rows[two][0], rows[one][-1]
            down = 1 if q[-1][1] >= q[0][1] else -1
            for r in range(last + down, first, down):
                there = [page.now(it) for it in page.by_row.get(r, ())]
                if any(x0 - 9 <= q[0][0] <= x1 + 9 for _, x0, x1 in there):
                    continue  # another line stands in the gap
                if (p[-1][1] - p[0][1]) * down > 0:
                    out.append(f"[HOLE] R{r:02d} x {q[0][0]:.0f}: {one} ends and {two} begins in this row, and neither passes its middle: no stroke stands there. In a picture made with its tones right where a line turns from `/` into `|` (then write it as one line with `gap={r}`); else end {one} at {r + .9 if down > 0 else r + .1:.1f}")
    return out


def empty(page, plan, rows=()):
    """areas with a tone in which no tone came out"""
    out, meta_rows = [], page.classes.map.shape[0] // E.ROW
    wide = lambda a: max(x for x, _ in a["points"]) - min(x for x, _ in a["points"])
    for a in plan["area"]:
        if a["name"] == "none" or wide(a) < 14:  # a sliver: its two edges are what counts
            continue
        ys = [y for _, y in a["points"]]
        inside = Image.new("L", (page.classes.map.shape[1], page.classes.map.shape[0]))
        ImageDraw.Draw(inside).polygon([(x, y) for x, y in a["points"]], fill=1)
        mask = np.array(inside, bool)
        free = mask.copy()  # what the written pieces leave over of it
        for p in plan["put"]:
            x = p["x"]
            for k, (dx, t) in enumerate([(0, p["text"]), *p["more"]]):
                x += dx
                free[max(0, (p["row"] + k) * E.ROW):max(0, (p["row"] + k + 1) * E.ROW), max(0, x):max(0, x + E.width(t))] = False
        left = max((int(np.diff(np.flatnonzero(np.diff(np.concatenate([[0], free[r * E.ROW + 9], [0]]))))[::2].max(initial=0)) for r in range(meta_rows) if free[r * E.ROW + 9].any()), default=0)
        got = 0
        for r, x, w, cls, _ in page.gaps:
            if cls == a["name"] and int(min(ys) // E.ROW) <= r <= int(max(ys) // E.ROW):
                got += int(mask[r * E.ROW + 4:r * E.ROW + 14, int(x):int(x + w)].any(0).sum())
        for r in range(max(0, int(min(ys) // E.ROW)), min(len(rows), int(max(ys) // E.ROW) + 1)):  # what a held text brings along
            for x, t, g in M.pieces(rows[r]):
                if g and M.tone_name(t) != "none":
                    got += int(mask[r * E.ROW + 4:r * E.ROW + 14, int(x):int(x + E.width(t))].any(0).sum())
        written = left < 14  # pieces bring their own tone
        if got < 10 and not written:
            out.append(f"[EMPTY] area {a['name']} at R{int(min(ys) // E.ROW):02d}-R{int(max(ys) // E.ROW):02d} x {min(x for x, _ in a['points']):.0f}: nothing of it came out. A tone fills the gap between two lines: give it a line on the open side (`ladder` for black that steps down), or widen it")
    return out


def kind_words(types):
    """what was answered about the eyes, in words; the forms of the chosen job or of a closed eye"""
    out = [f"the character: {types['mood']}"] if types.get("mood") else ["--mood is missing: who is this, and what do the eyes show of it (startled, calm, sly, drowsy ...)? The glyphs have to give that back, not only the lines"]
    for n in SIDES:
        t = types.get(n)
        if not t:
            continue
        out.append(f"{n}: {Y.type_words(t)}")
        if t["open"] == "closed":
            out += Y.shut_lines(t)
        elif t["rows"] == "1":
            out += Y.one_row_lines()
        else:
            if Y.job_of(t["job"])["under"] != t["under"]:
                out.append(f"  you saw `{t['under']}` under the lash, which mostly goes with job {next(j['n'] for j in Y.steps()['parts']['eyes']['jobs'] if j['under'] == t['under'])}; job {t['job']} is right only where the row cut makes it so")
            out += Y.job_lines(Y.job_of(t["job"]))
            if t["rows"] in ("3", "4"):
                out += Q.large_eyes(Y.steps()["parts"]["eyes"])
    if len({types[n].get("job") for n in SIDES if n in types and types[n]["open"] != "closed"}) > 1:
        out.append("the two eyes got different jobs. A tilted head, a wink or another row cut is a reason; two answers given apart from each other are none")
    return "\n".join(out + ["the pieces show how eyes of this kind are built. They solved other eyes: nothing of them is pasted, every glyph is chosen for its own place (`eyeparts`)"])


def eye_points(meta):
    """the measured eyes as the glyph tables want them, left one first; a lone eye gets a partner far away"""
    got = {e["side"]: {"lid": [tuple(p) for p in e["lash"]], "low": [tuple(p) for p in e["low"]], "iris": [tuple(p) for p in e["ring"]]} for e in meta.get("eyes", ()) if "low" in e}
    if not got:
        return []
    off = lambda e, by: {k: [(x + by, y) for x, y in v] for k, v in e.items()}
    return [got.get("left") or off(got["right"], -5000), got.get("right") or off(got["left"], 5000)]


def lash_drawn(d, points):
    """{side: [(x, glyph)]}: what `plan.txt` has so far in the rows of each lash; the next kanji is offered beside it"""
    out = {n: [] for n in SIDES}
    if not (d / "plan.txt").exists():
        return out
    try:
        puts = F.called(json.loads((d / "frame.json").read_text(encoding="utf-8")), known_face(d), read_plan(d / "plan.txt", loud=False))["put"]
    except (SystemExit, Exception):  # a plan that cannot be read is the matter of `make`
        return out
    for n, e in zip(SIDES, points):
        rows = {int(y // E.ROW) for _, y in e["lid"]}
        for p in puts:
            x = p["x"]
            for i, (dx, t) in enumerate([(0, p["text"]), *p["more"]] if p["name"].lower().startswith("eye") else ()):
                x += dx
                if p["row"] + i in rows and e["lid"][0][0] - 12 < x + E.width(t) / 2 < e["lid"][-1][0] + 12:
                    out[n] += [(x + E.width(t[:k]), g) for k, g in enumerate(t) if g not in " 　"]
        out[n].sort()
    return out


def cmd_eyeparts(a):
    """Every place of both eyes, one by one: what the source does there, and single glyphs whose stroke does the same. Choose each by looking."""
    d, meta, src = load(a.dir)
    points, types, H, k, z = eye_points(meta), meta.get("eye_types", {}), E.ROW, 4, meta["px"]
    if not points:
        raise SystemExit("this canvas was not framed from measured eyes: `T eyes`, then `frame --eyes`")
    font = Y.FONT
    if types.get("mood"):
        print("the character:", types["mood"])

    def edge_ink(g, s):  # where the upper half of a glyph has its outermost ink: that end meets the edge of the iris
        xs = [x for x, y in Y.render_token_bitmap(font, g)["pts"] if y <= 9]
        return min(xs) if s == "L" else max(xs)

    def cell(x0, x1, r0, r1, items=(), ring=(), big=None):
        q = big or k
        im = ground(d, src).crop(tuple(round(v * z) for v in (x0, r0 * H, x1, r1 * H))).resize(((x1 - x0) * q, (r1 - r0) * H * q), Image.LANCZOS)
        if items or ring:
            im = Image.blend(im, Image.new("RGB", im.size, "white"), .4)
        w = ImageDraw.Draw(im)
        for r in range(r0, r1 + 1):
            w.line((0, (r - r0) * H * q, im.width, (r - r0) * H * q), fill=(120, 150, 255))
        if ring:
            w.line([((x - x0) * q, (y - r0 * H) * q) for x, y in ring], fill=(0, 170, 60), width=2)
        if items:
            ink = Image.new("L", (x1 - x0, (r1 - r0) * H), 255)
            for r, x, t in items:
                ImageDraw.Draw(ink).text((x - x0, (r - r0) * H + 1), t, fill=0, font=font)
            im.paste((210, 0, 45), mask=ink.resize(im.size, Image.NEAREST).point(lambda v: 255 if v < 150 else 0))
        return im
    there = lash_drawn(d, points)
    for name, e in zip(SIDES, points):
        if name not in [q["side"] for q in meta["eyes"]]:
            continue
        t = types.get(name, {})
        if next(q for q in meta["eyes"] if q["side"] == name).get("shut"):  # one line: where it lies in its rows, and the forms of a closed eye
            lid, low = e["lid"], e["low"]
            print(f"\n{name} eye, closed: one line without an iris. " + (Y.type_words(t) if t else f"What kind? Not said yet: `T eyes --is-{name[0]} 'open=closed corner=.. bend=.. lash=.. => why'`"))
            x0, x1 = lid[0][0], lid[-1][0]
            for k in range(n := max(2, round((x1 - x0) / 16))):
                xa, xb = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
                ya, yb, thick = Y.lid_height(lid, xa), Y.lid_height(lid, xb), Y.lid_height(low, (xa + xb) / 2) - Y.lid_height(lid, (xa + xb) / 2)
                r = int((ya + yb) / 2 // H)
                lean = math.degrees(math.atan2(ya - yb, xb - xa))
                print(f"   R{r:02d} x {xa:.0f}..{xb:.0f}  upper edge {ya - r * H:.0f} to {yb - r * H:.0f}, " + ("flat" if abs(lean) < 6 else f"{'rises' if lean > 0 else 'falls'} {abs(lean):.0f} degrees") + f", {thick:.0f} thick")
            print("  the marks whose top lies on it, nearest first (dots too low + or too high -). In its own row they follow the upper edge; in the row below, where the band only hangs in, its lower edge. The cheek under it stays white:")
            for q in Y.shut_offers(font, e, t.get("lash") == "thick"):
                print(f"   R{q['row']:02d} x {q['x'][0]:.0f}..{q['x'][1]:.0f}  {q['edge']} edge {q['y'][0]:.0f} to {q['y'][1]:.0f}:  " + "  ".join(f"{g} {o:+.0f}" for g, o in q["offers"]))
            if t.get("bend"):
                print("\n".join(Y.shut_lines(t)))
            r0, r1 = int(min(y for _, y in lid) // H) - 1, int(max(y for _, y in low) // H) + 2
            out = d / f"eyeparts.{name}.png"
            side([cell(int(x0) - 14, int(x1) + 14, r0, r1, big=8), cell(int(x0) - 14, int(x1) + 14, r0, r1, ring=lid, big=8)]).save(out)
            print(f"open: {out} (the source, and the line you read). Lay strings on it with `T try`; `T lash '..' --dir {d}` says how far one lies off")
            continue
        strips, shape = [], Y.iris_shape(e["iris"])
        lash, rows, _ = Y.eye_places(e)
        (lw, ld), (rw, rd) = Y.white_beside(src, z, e)
        for i, p in enumerate(lash):
            p["at"] = "first" if i == 0 else "last" if i == len(lash) - 1 else "mid"
        print(f"\n{name} eye: {Y.type_words(t) if t else 'what kind of eye? not said yet: `T eyes --is-l / --is-r`'}")
        if t.get("rows") == "1":
            said, put = Y.one_row_parts(font, name, e)
            print("\n".join(said))
            r, x0, x1 = put[0][0], int(e["lid"][0][0]) - 12, int(e["lid"][-1][0]) + 12
            strips.append(("the source, and what you read off it", [cell(x0, x1, r - 1, r + 1), cell(x0, x1, r - 1, r + 1, ring=e["lid"]), cell(x0, x1, r - 1, r + 1, ring=Y.iris_ring(e["iris"]))]))
            strips.append(("one kanji on it: " + " ".join(g for _, _, g in put), [cell(x0, x1, r, r + 1, [q]) for q in put]))
            real = [cell(x0, x1, r - 1, r + 1, big=1)]
            for _, x, g in put:
                real.append(Image.new("RGB", (x1 - x0, 2 * H), "white"))
                ImageDraw.Draw(real[-1]).text((x - x0, H + 1), g, fill=0, font=font)
            strips.append(("the same at real size: source, then " + " ".join(g for _, _, g in put), real))
        else:
            looks = "left" if lw < rw - 6 else "right" if rw < lw - 6 else "middle"
            tail = lambda n: f" ({n} of dark lash: ink, no blank)" if n > 2 else ""
            print(f"  white: {lw} dots left of the iris{tail(ld)}, {rw} right of it{tail(rd)}" + (f"  <- you answered gaze={t['gaze']}: look again" if t.get("gaze") in ("left", "right", "middle") and {t["gaze"], looks} == {"left", "right"} else "")
                  + f"; iris {2 * shape[2]:.0f} wide, its middle leans {shape[4] * H:+.0f} dots per row. Keep the blanks of the white: they are the gaze")
            x0, x1 = int(e["lid"][0][0]) - 10, int(e["lid"][-1][0]) + 14
            r0, r1 = min(p["row"] for p in lash), max([p["row"] for p in lash] + [p["row"] for p in rows]) + 2
            strips.append(("the source, and what you read off it", [cell(x0, x1, r0, r1), cell(x0, x1, r0, r1, ring=e["lid"]), cell(x0, x1, r0, r1, ring=e["low"]), cell(x0, x1, r0, r1, ring=Y.iris_ring(e["iris"]))]))
            print("  upper edge of the lash, from left to right (height = dots below the top of the row). It is the shape of the eye; the numbers behind the glyphs: how far their tops stand too low (+) or too high (-), and how far their long stroke, which is read as the lid, lies below the edge:")
            offers = [(Y.reach(font, p), 0) for p in lash] if a.all else Y.lash_offers(font, lash, t.get("job") or 0, row=there[name], other=tuple(g for _, g in there[SIDES[name == "left"]] if Y.is_kanji(g)))
            hurt = lambda p, g: any(s.startswith("[EYE GLYPH]") for s in eye_glyphs({**meta, "eye_types": {}}, [{"name": "eye", "row": p["row"], "x": round(p["x"][0]) - min(Y.tops(font, g)), "text": g, "more": []}]))
            offers = [([q for q in got if not hurt(p, q[0])] or got, more) for p, (got, more) in zip(lash, offers)]  # what `make` would find fault with is not offered while another glyph is left
            for p, (got, more) in zip(lash, offers):
                (xa, xb), (ya, yb) = p["x"], p["y"]
                small = [] if a.all else Y.steep_marks(font, p)
                got = [q for q in got if abs(q[1]) <= 5] if small else got  # on a steep stretch the kanji that are left stand ten dots in the air
                lean = math.degrees(math.atan2(ya - yb, xb - xa))
                print(f"   R{p['row']:02d} x {xa:.0f}..{xb:.0f}  height {ya:.0f} to {yb:.0f}, " + ("flat" if abs(lean) < 6 else f"{'rises' if lean > 0 else 'falls'} {abs(lean):.0f} degrees") + f", over the {'dark tail' if p['over'] == 'white' and (ld > 2 > lw if xb <= shape[0] else rd > 2 > rw) else p['over']}: "
                      + ("  ".join(f"{g} {o:+.0f}" + (f" {w}" if w else "") for g, o, w in got) or ("too steep for one glyph" if small else "no single glyph runs here: a lighter one, a blank, or the next row takes it")) + (f"  ({more} more: --all)" if more > 0 else ""))
                if small:
                    print("       steep: small marks step along it, " + " | ".join(f"x {x} " + " ".join(f"{g} {o:+.0f}" for g, o in q) for x, q in small))
                if got:
                    strips.append((f"lash x {xa:.0f}..{xb:.0f}: source, then " + " ".join(g for g, _, _ in got),
                                   [cell(int(xa) - 8, int(xb) + 12, p["row"], p["row"] + 1)] + [cell(int(xa) - 8, int(xb) + 12, p["row"], p["row"] + 1, [(p["row"], round(xa) - min(Y.tops(font, g)), g)]) for g, _, _ in got]))
            m = Y.lash_mix(font, e, t.get("job") or 0)
            print(f"  R{m['row']:02d} over the iris: the lash ends {m['end']:.0f} dots down, {m['iris']:.0f} dots of iris under it = {m['name']}. {m['how'][0].upper() + m['how'][1:]}"
                  + (". Last level stroke at that height: " + " ".join(m["glyphs"][:8]) + ("" if "芥" in m["glyphs"][:8] else " (`芥` goes with any)" if m["top"] <= Y.LOW_LASH else "") if m["glyphs"] else ""))
            if m["top"] > Y.LOW_LASH:
                print(f"       Its upper edge lies {m['top']:.0f} dots under the top of the row. "
                      + (f"There {' '.join(f'`{g}`' for g in m['over'][:8])} put the lid above the lash: their first level stroke stands over it. " if m["over"] else "") +
                      f"Better: this eye {m['top'] - 1:.0f} dots higher (`T eyes --move`), if the other eye allows it, and look again")
            print("  iris, row by row (dots its edge moves sideways over one row):")
            right = shape[0] + shape[2]
            falls = Y.lid_height(e["low"], min(right, e["low"][-1][0])) - Y.lid_height(e["low"], right - 16) >= 4  # the lid runs on downwards over the right edge
            tails = {p["row"]: Y.lid_tail(e, p["row"]) for p in rows if not p["lash"]}
            below = next((r for r, (_, hidden) in tails.items() if not hidden), -1)
            for p in rows:
                if p["lash"]:
                    print(f"   R{p['row']:02d} the lash row holds its top {p['y'][1] - p['y'][0]:.0f} dots: a glyph with an iris below its stroke, or leave them out")
                    continue
                on, hidden = tails[p["row"]]
                if on:
                    print(f"   R{p['row']:02d} right end: the lid still runs here, x {on[0][0]}..{on[-1][0]}, falling. " + ("It hides the side of the iris: end this row with marks that fall with it (`ミ` `ﾐ` `x` `ヾ` `､`). `沁` `心` `り` would close the iris here and once more in the next row"
                          if hidden else "It passes outside the iris: first the side of the iris, then the lid beside it (`ヾ` or `x､`, starting 9-15 dots after the end of the lash)"))
                for s, word in (("L", "left"), ("R", "right"))[:1 if hidden else 2]:
                    (xa, xm, xb), high = p[s], p["y"][1] - p["y"][0]
                    up, low = ((v - u) / high * 2 * H for u, v in ((xa, xm), (xm, xb)))
                    bend = s == "R" and falls and p["row"] == below
                    leans = s == "L" and p is rows[-1] and Y.leans_out(rows)
                    got, more = Y.iris_offers(font, e["iris"], p, s, ["沁", "心"] * bend + ["ん"] * leans, 99 if a.all else Y.LASH_OFFERS + 2)
                    print(f"   R{p['row']:02d} {word} edge x {xa:.0f} > {xm:.0f} > {xb:.0f}, {up:+.0f} per row in its upper half, {low:+.0f} in its lower" + (", and the floor " + f"{p['y'][1]:.0f} dots down" if p["floor"] else "") + ": "
                          + ("  ".join(f"{g} " + (f"{v[1]:+d}" if v[2] == v[3] else f"{v[2]:+d}>{v[3]:+d}") + f" ({v[4]})" for g in got for v in [Y.IRIS_EDGES[g]]) + (f"  ({more} more: --all)" if more else "")))
                    if bend:
                        print("       here the outline bends: it comes down with the falling lid, gets steeper and turns in. `リ` stands upright at once and leaves a corner under the lash; `沁` falls and turns with it, `心` falls flatter and goes on outwards")
                    if leans:
                        print("       the side falls to the left before the floor turns in, for the iris leans: the long stroke of `ん` falls with it, the upper arm of `乂` `V` `弋` crosses it the other way")
                    if got:
                        lo, hi = int(min(xa, xm, xb)) - 14, int(max(xa, xm, xb)) + 14
                        strips.append((f"iris R{p['row']:02d} {word} edge: source, then " + " ".join(got), [cell(lo, hi, p["row"], p["row"] + 1, ring=Y.iris_ring(e["iris"]))] + [
                            cell(lo, hi, p["row"], p["row"] + 1, [(p["row"], round(xa) - edge_ink(g, s), g)]) for g in got]))
            if t.get("iris"):
                print(f"   its colour ({t['iris']}): " + {"dark": "`沙` `炒` `代` close it dark (`;;` inside only from 35 dots of width on)", "mid": "`少` `シ` close it, blank inside; is its floor lighter than its pupil, then `うり` `うリ` behind the left rim: pupil, open floor, right rim", "pale": "`ツ` `ソ` `り` close it, blanks fill it; `うり` `うリ` where the pupil shows"}[t["iris"]])
            if len(tails) > 1:
                print("   from one iris row to the next each side goes on within 2 dots: the lower glyph starts where the upper one ends (`乂` 2 dots left of `ん`, straight under `{`, 1 right of `Υ`; `ツ` 3, `り` 5, `ｿ` 7 right of `沁` `心`)")
            for word, (r, line), marks in (("the lash rises over its row", Y.rest_above(e), Y.REST_HIGH), ("the floor hangs into the row below", Y.rest_below(e), Y.REST_LOW)):
                if line:
                    print(f"  left over in R{r:02d}, {word}; write it at its height and slope, do not shrink the eye for it (eyes.md 2): " + "  ".join(f"x {a:.0f}..{b:.0f} height {u:.0f} to {v:.0f}: {' '.join(g)}" for a, b, u, v, g in Y.rest_offers(font, line, marks)))
            print("  then the outer corner (`込､` or `〃` left of the left eye, `ﾉ` `ノ` `狄` right of the right one), where the source has it")
        strips = [(head if i == 0 else "   (and)", cells[i:i + 11]) for head, cells in strips for i in range(0, len(cells), 11)]
        sheet = Image.new("RGB", (max(sum(c.width + 6 for c in cells) for _, cells in strips) + 8, sum(max(c.height for c in cells) + 26 for _, cells in strips)), (228, 228, 228))
        y = 0
        for head, cells in strips:
            ImageDraw.Draw(sheet).text((6, y + 3), head, fill=(180, 0, 0), font=font)
            x = 6
            for c in cells:
                sheet.paste(c, (x, y + 21))
                x += c.width + 6
            y += max(c.height for c in cells) + 26
        out = d / f"eyeparts.{name}.png"
        sheet.save(out)
        print(f"  open: {out}")
    if any((types.get(n) or {}).get("rows") in ("3", "4") for n in SIDES):
        print("\n".join(["", *Q.large_eyes(Y.steps()["parts"]["eyes"])]))
    print("\nOn the sheets stands each place with the few glyphs that lie on it. They are offers: first the kanji that finished lashes have at that place, then those that run along the edge. The right one stands among the first four in 57 of 100 by the place alone, in 74 when its neighbours and the other eye are drawn. So set the kanji you are sure of in `plan.txt` and call this again: the lists change with it. Look at the source first, then at the list.\n"
          "Choose place by place: is the lash thick here or thin, is there iris, dark or light under it, does the glyph before it leave at the height where this one starts? A kanji where the source is thin is too much; a blank is a choice too.\n"
          "Then `T try` with both eyes: does the eye say what the mood says?")


def cmd_lash(a):
    """What a lash string draws: its upper outline (the shape of the eye) and its long stroke, glyph by glyph; with --dir how far both lie from the edges that were read."""
    eyes = {}
    if a.dir:
        meta = load(a.dir)[1]
        rows = {e["side"]: e["lid"] for e in meta.get("eyes", ())}
        eyes = {n: (rows[n], e) for n, e in zip(SIDES, eye_points(meta)) if n in rows}
        for n, (row, e) in eyes.items():
            print(f"{n} upper edge in R{row:02d}, x:height " + " ".join(f"{x:.0f}:{y - row * E.ROW:.0f}" for x, y in e["lid"]))
    for t in unmangled(a.text):
        print(f"{t}  {E.width(t)} dots")
        for n, (row, e) in eyes.items():
            far, off, x, hs = Y.fit_tops(Y.FONT, t, e, row)
            ends = [hs[k] + row * E.ROW - Y.lid_height(e["lid"], x + k) for k in (min(hs), max(hs))]
            print(f"   {n} eye, best at x {x}: tops {far:.1f} dots from the upper edge ({off:+.0f}), left end {ends[0]:+.0f}, right end {ends[1]:+.0f}")
        print("   tops        " + "  ".join(f"{ch} {h[0]:.0f}>{h[len(h) // 2]:.0f}>{h[-1]:.0f}" for ch in t for h in [list(Y.tops(Y.FONT, ch).values())] if h))
        print("   lid stroke  " + "  ".join(f"{ch} {b[0]}" if b else f"{ch} none" for ch in t for b in [Y.top_bar(Y.FONT, ch)]) + "   (its highest level stroke, dots below the top of the row: that is what is read as the lid)")
        print("   longest     " + "  ".join(f"{p['ch']} {p['angle']:+.0f} deg {p['in']:.0f}>{p['out']:.0f}" for p in Y.lash_pieces(Y.FONT, t)))


def eye_glyphs(meta, puts):
    """notes about single glyphs of drawn eyes: another job than the one answered, a flat roof, rows that do not run on, a stroke off the lid"""
    points, types = eye_points(meta), meta.get("eye_types", {})
    drawn = {}
    for p in puts:
        if p["name"].lower().startswith("eye"):
            x = p["x"]
            for i, (dx, t) in enumerate([(0, p["text"]), *p["more"]]):
                x += dx
                drawn.setdefault(p["row"] + i, []).append((x, t))
    if not points or not drawn:
        return []
    font, mid, out = Y.FONT, (points[0]["lid"][-1][0] + points[1]["lid"][0][0]) / 2, []
    for n in SIDES:
        t = types.get(n) or {}
        mine = {r: v for r in sorted(drawn) if (v := [(x, s) for x, s in drawn[r] if (x + E.width(s) / 2 < mid) == (n == "left")])}
        if t.get("open") == "closed" and mine:
            if said := Y.shut_note(font, t, mine):
                out.append(f"[EYE TYPE] closed {n} eye: {said}. Look at the eye again, then change the line or the answer")
        elif t.get("job"):
            for r in list(mine)[:1]:  # only the lash row is asked: the iris row holds kanji too
                text = "".join(s for _, s in mine[r])
                if jobs := Y.eye_jobs(text, Y.iris_below(mine, r)):
                    if t["job"] not in jobs:
                        does = ", ".join(str(j) + " " + Y.job_of(j)["name"] for j in sorted(jobs))
                        out.append(f"[EYE TYPE] R{r:02d} `{text.strip()}` ({n}) does job {does}; answered was {t['job']} {Y.job_of(t['job'])['name']}. One of the two is wrong: look at the eye again")
                    break
    alone = {n for n in SIDES if (types.get(n) or {}).get("rows") == "1" or (types.get(n) or {}).get("open") == "closed"} | {e["side"] for e in meta.get("eyes", ()) if e.get("shut")}
    open_ = {r: [(x, s) for x, s in v if ("left" if x + E.width(s) / 2 < mid else "right") not in alone] for r, v in drawn.items()}
    all_ = {}
    for p in puts:  # a roof of the bangs or a cheek mark fills the row too
        x = p["x"]
        for i, (dx, t) in enumerate([(0, p["text"]), *p["more"]]):
            x += dx
            all_.setdefault(p["row"] + i, []).append((x, t))
    near = {r: all_.get(r, []) for r in range(min(open_) - 1, max(open_) + 2)} if any(open_.values()) else {}
    out += Y.roofs(font, open_, points) + Y.floor_fit(font, open_, points) + (Y.rests(font, near, [{**e, "shut": e.get("shut") or n in alone} for n, e in zip(SIDES, points)]) if near else [])
    for q in Y.lowered(font, open_, points):
        out.append(f"[LID LOW] R{q['row']:02d} {q['side']} eye: the lid hangs. On the arch stand " + " ".join(f"`{g}`" + (" (no long stroke)" if d is None else f" (long stroke {d:.0f} below the lower edge)" if d > 0 else " (long stroke in the lash)") for g, d in q["glyphs"])
                   + ": their points reach the lash, but the long stroke is what is read as the lid. At the highest place one whose first level stroke lies in the lash" + (": " + " ".join(f"`{g}`" for g in fit[:6]) if (fit := Y.lash_mix(font, points[SIDES.index(q["side"])], (types.get(q["side"]) or {}).get("job") or 0)["glyphs"]) else " (`T eyeparts`)"))
    for q in Y.lash_off(font, open_, points):
        if q["ch"] in "xkｋミ㍉ﾐ" and -6 <= q["off"] <= 3:  # they cross the lid or fall from it: their tops may stand above
            continue
        if q["off"] < 0 and q["out"] < .2 and min(q["ends"]) > -15:  # at both ends of the lash the hairs stand up over the edge
            continue
        if max(abs(q["off"]), *map(abs, q["ends"])) > 10:  # finished eyes stand up to ten dots off at one end; below that the number says nothing about the look
            out.append(f"[EYE GLYPH] R{q['row']:02d} x {q['x']} `{q['ch']}` ({q['side']}): its tops stand {abs(q['off']):.0f} dots {'below' if q['off'] > 0 else 'above'} the upper edge of the lash"
                       + (f", {q['ends'][0]:+.0f} at its left end and {q['ends'][1]:+.0f} at its right" if abs(q["ends"][0] - q["ends"][1]) > 4 else "") + ". Which way does the edge go there? `eyeparts` names glyphs for that place")
        elif q["white"] and q["bar"] > 10:
            out.append(f"[EYE GLYPH] R{q['row']:02d} x {q['x']} `{q['ch']}` ({q['side']}): its long stroke runs {q['bar']:.0f} dots below the lash, through the white of the eye")
    return out


def eyes_said(meta, plan):
    """notes about the eyes: framed without them, or their pieces stand beside what was measured"""
    puts = {p["name"].lower(): p for p in plan["put"]}
    mine = [p for n, p in puts.items() if n.startswith("eye")]
    if not mine:
        return []
    if not meta.get("eyes"):
        return ["[EYES] this canvas was framed without measuring the eyes: turn, size and height are guesses. `T eyes`, then frame again, before anything else is drawn"]
    out = []
    for e in meta["eyes"]:
        near = [p for p in mine if abs(p["x"] - e["lash"][0][0]) < 30]
        if not near:
            continue
        p = min(near, key=lambda p: (p["row"], abs(p["x"] - e["lash"][0][0])))  # the lash row is the upper one, also when a lower piece begins nearer
        if e.get("shut"):  # a band and no iris: it begins in the row of its highest point, or in the one its lower edge hangs into
            a, b = (int(f(y for _, y in e[k]) // E.ROW) for f, k in ((min, "lash"), (max, "low" if "low" in e else "lash")))
            if not a <= p["row"] <= b:
                out.append(f"[EYES] {p['name']} begins in R{p['row']:02d}; the band of the closed eye lies in R{a:02d}" + (f" to R{b:02d}" if b > a else ""))
            continue
        if p["row"] != e["lid"]:
            out.append(f"[EYES] {p['name']} begins in R{p['row']:02d}; measured was the lid in R{e['lid']:02d}")
        x = p["x"]
        for k, (dx, t) in enumerate(p["more"], 1):
            x += dx
            at = next((i for i, ch in enumerate(t) if ch in "Vv{乂└ん〃代"), None)
            if p["row"] + k == e["iris"] and at is not None and abs(x + E.width(t[:at]) - e["x"][0]) > 5:
                out.append(f"[EYES] {p['name']}: the iris begins at x {e['x'][0]:.0f}, its `{t[at]}` stands at {x + E.width(t[:at]):.0f}")
        if e["iris"] == e["lid"] and not p["more"]:  # one row: some character has to stand on the iris
            x0, x1 = p["x"], p["x"] + E.width(p["text"])
            mid = sum(e["x"]) / 2
            if not x0 + 3 < mid < x1 - 3:
                out.append(f"[EYES] {p['name']}: the middle of the iris lies at x {mid:.0f}, the string runs from {x0} to {x1}")
    if any(e["side"] not in meta.get("eye_types", {}) for e in meta["eyes"]):
        out.append("[EYES] nobody said what kind of eyes these are: `T eyes --save .. --mood .. --is-l .. --is-r ..`, frame anew")
    return out + eye_glyphs(meta, mine)


def squint(im, z=3):
    """a picture at real size as half-closed eyes see it: only the dark masses are left"""
    g = np.asarray(im.convert("L").filter(ImageFilter.GaussianBlur(2.2)), float)
    lo, hi = np.percentile(g, 1), np.percentile(g, 97)
    g = np.clip((g - lo) / max(hi - lo, 1) * 255, 0, 255).astype("uint8")
    return Image.fromarray(g).resize((im.width * z, im.height * z), Image.BICUBIC).convert("RGB")


def bare_sheet(marks, out):
    """the face alone, eyes, nose, mouth and jaw, among finished faces from which hair and neck were taken away, all at real size; below it the same face twice as large. marks = [(row, x, text)]"""
    faces = json.loads((E.RES / "bare_faces.json").read_text(encoding="utf-8"))["faces"]
    r0, x0 = min(r for r, _, _ in marks), min(x for _, x, _ in marks)
    own = [(r - r0, x - x0, t) for r, x, t in marks]
    page = [("", f["marks"]) for f in faces]
    page[2:2] = page[8:8] = [("yours", own)]
    wide = max(round(x) + E.width(t) for _, q in page for _, x, t in q) + 24
    high = max(r for _, q in page for r, _, _ in q) + 1

    def tile(q, name):
        im = Image.new("L", (wide, high * E.ROW + 34), 255)
        for r, x, t in q:
            piece = E.draw([t], 1).convert("L")
            im.paste(0, (round(x) + 12, r * E.ROW + 16), piece.point(lambda v: 255 if v < 128 else 0))
        ImageDraw.Draw(im).text((2, 2), name, fill=0, font=SMALL)
        return im

    tiles = [tile(q, n) for n, q in page]
    sheet = Image.new("L", (wide * 6, tiles[0].height * 4), 255)
    for i, im in enumerate(tiles):
        sheet.paste(im, (i % 6 * wide, i // 6 * im.height))
    sheet.paste(tiles[2].resize((wide * 2, tiles[0].height * 2), Image.NEAREST), (0, tiles[0].height * 2))
    sheet.save(out)


def eye_sheet(d, meta, src, rows, out):
    """each eye by itself, about ten times: the source | the characters on it | the characters; below them both eyes seen with half-closed eyes, then the face at real size and twice"""
    ink, tiles = E.draw(rows, 1, meta["cols"] + 60), []
    alone = lambda r0, r1, x0, x1, size, how: ink.crop((x0, r0 * E.ROW, x1, (r1 + 1) * E.ROW)).resize(size, how).convert("RGB")
    for e in meta["eyes"]:
        r0, r1 = max(0, e["lid"] - 1), min(meta["rows"] - 1, e["iris"] + 1)  # the lower lash lies in the row under the iris
        x0, x1 = max(0, round(e["lash"][0][0]) - 9), min(meta["cols"], round(e["lash"][-1][0]) + 9)
        z = min(10, int((SHEET - 130) / (3 * (x1 - x0))))
        base = crop(d, meta, src, r0, r1, x0, x1, z)
        tiles.append(side([ruled(t, r0, r1, x0, x1, z) for t in (base, red_on(base, rows, r0, r1, x0, x1, z), alone(r0, r1, x0, x1, base.size, Image.NEAREST))]))
    x0, x1 = max(0, round(min(e["lash"][0][0] for e in meta["eyes"])) - 12), min(meta["cols"], round(max(e["lash"][-1][0] for e in meta["eyes"])) + 12)
    r0, r1 = max(0, min(e["lid"] for e in meta["eyes"]) - 1), min(meta["rows"] - 1, max(e["iris"] for e in meta["eyes"]) + 1)
    k = meta["px"]  # the colour picture: in a line drawing the light and dark of an iris is lost
    seen = src.crop((x0 * k, r0 * E.ROW * k, x1 * k, (r1 + 1) * E.ROW * k)).convert("RGB").resize((x1 - x0, (r1 + 1 - r0) * E.ROW), Image.LANCZOS)
    z = max(1, min(4, int((SHEET - 60) / (2 * (x1 - x0)))))
    tiles.append(side([squint(seen, z), squint(alone(r0, r1, x0, x1, seen.size, Image.NEAREST), z)]))
    x0, x1 = max(0, round(min(e["lash"][0][0] for e in meta["eyes"])) - 60), min(meta["cols"], round(max(e["lash"][-1][0] for e in meta["eyes"])) + 60)
    r0, r1 = max(0, min(e["lid"] for e in meta["eyes"]) - 5), min(meta["rows"] - 1, max(e["iris"] for e in meta["eyes"]) + 6)
    face = [crop(d, meta, src, r0, r1, x0, x1, z) for z in (1, 2)]
    tiles.append(side([face[0], alone(r0, r1, x0, x1, face[0].size, Image.NEAREST), face[1], alone(r0, r1, x0, x1, face[1].size, Image.LANCZOS)]))
    stack(tiles).save(out)


def keep_round(out):
    """the text that lies there from the round before, with what belongs to it, under the next free number; None when there is none"""
    if not out.exists():
        return None
    trio = (".txt", ".raw.txt", ".made.txt")
    n = [int(m[1]) for p in out.parent.glob(out.stem + ".*.txt") if (m := re.fullmatch(re.escape(out.stem) + r"\.(\d+)\.txt", p.name))]
    last = out.with_name(f"{out.stem}.{max(n)}.txt") if n else None
    if last and all(last.with_suffix(s).exists() == out.with_suffix(s).exists() and (not out.with_suffix(s).exists() or last.with_suffix(s).read_bytes() == out.with_suffix(s).read_bytes()) for s in trio):
        return last
    new = out.with_name(f"{out.stem}.{max(n, default=0) + 1}.txt")
    for s in trio:
        if out.with_suffix(s).exists():
            new.with_suffix(s).write_bytes(out.with_suffix(s).read_bytes())
    return new


def specks(rows, skin=None):
    """width dots in the white of a finished text: `R09 x 169 (17 dots; 16 or 21 need none)`; "face" = on the bare face (`skin` = bare_face), "seen" = it touches no stroke"""
    out = []
    for r, row in enumerate(rows):
        P = M.pieces(row)
        for i, (x, t, g) in enumerate(P[:-1]):
            if g and M.tone_name(t) == "none" and re.search("[.:]", t):
                w = E.width(t)
                near = E.spared(w, not i, 6)[:2]
                seen = "face" if skin is not None and Z.in_face(skin, r, x, t) else "hidden" if i and t[0] in ".:" or t[-1] in ".:" or not i else "seen"
                x += E.width(t[:re.search("[.:]", t).start()]) if seen == "face" else 0
                out.append((seen, f"R{r:02d} x {x} ({'a gap of ' if seen == 'face' else ''}{w} dots" + (f"; {' or '.join(map(str, sorted(near)))} need none" if near else "") + ")"))
    return out


def on_skin(dots, told=()):
    """told = [(row, from, to)] of the gaps another notice has named with both neighbours"""
    spot = lambda s: tuple(map(int, re.match(r"R(\d+) x (\d+)", s).groups()))
    at = [s for kind, s in dots if kind == "face" and not any(r == spot(s)[0] and a <= spot(s)[1] <= b for r, a, b in told)]
    return [f"[FACE DOT] a width dot on the bare face, brow to chin: {'; '.join(at[:10])}{f' and {len(at) - 10} more' if len(at) > 10 else ''}. It is seen there as a speck: a stroke beside it gives way by a dot or two (`T seat --dir` looks for that by itself)"] if at else []


def with_dots(rows):
    """share of the white gaps between two pieces that hold a width dot. Few of them are no fault: ten of 383 finished works have under 8 of 100, nine of these with their strokes on the step"""
    gaps = [t for row in rows for i, (x, t, g) in enumerate(M.pieces(row.rstrip())[:-1]) if i and g and M.tone_name(t) == "none" and re.search("[ 　]", t)]
    if len(gaps) < 40:
        return []
    n = round(100 * sum(bool(re.search("[.:]", t)) for t in gaps) / len(gaps))
    return [f"white gaps with a width dot: {n} of 100 (the diary 24, the master 11)" + (f", and only {on} of 100 strokes on their step: lines were pushed aside to save dots; `T seat` sets both right" if n < 8 and (on := Z.on_step(rows)) < 60 else "")]


def placed(page, rows):
    """(line or piece, number of its part, row, x, text) as it stands in the finished text, a few dots beside where the page had it"""
    for ln in page.lines:
        for k, p in enumerate(ln.parts):
            if not p.on or p.row >= len(rows):
                continue
            t, x, _ = page.now((0, ln, k))
            at = [E.width(rows[p.row][:m.start()]) for m in re.finditer(re.escape(t), rows[p.row])]
            near = min(at, key=lambda v: abs(v - x), default=None)
            yield ln, k, p.row, near if near is not None and abs(near - x) <= 12 else x, t


def standing(page, rows):
    """{name of a line or piece: [(row, x, text)]} as it stands in the finished text"""
    out = {}
    for ln, _, r, x, t in placed(page, rows):
        out.setdefault(ln.name, []).append((r, x, t))
    return out


def own_dots(page, rows, hold, face):
    """The width dots `make` set by itself: ([beside a mark of the face, with both neighbours and by how much a written one moves until none is needed], [beside another `put`], number of those between two lines). hold = what the plan takes out of an older text, face = names of eyes, brows, nose and mouth"""
    every, white = list(placed(page, rows)), {}
    for r, x, w, cls, _ in page.gaps:
        white.setdefault(r, []).append((x, w, cls))
    solid = {}  # row: [(from, to, owner, text)] of all ink, the dots a piece brings along too
    for r, row in enumerate(rows):
        mine, x, cells = sorted((x, x + E.width(t), id(ln), ln.name, t) for ln, _, q, x, t in every if q == r), 0, []
        for ch in row.rstrip():
            to = x + E.width(ch)
            own = next((m for m in mine if m[0] <= x and to <= m[1]), None)
            if own and not (cells and cells[-1][:2] == own[:2]):
                cells.append((*own[:3], f"{own[3]} `{own[4].strip()}`"))
            elif not own and ch not in "　 .:":
                cells.append((x, to, 0, f"`{ch}`"))
            x = to
        solid[r] = cells

    def beside(r, x, to, who, by):
        """the white gaps at both sides of a part that goes `by` dots aside: [needs a dot?], None when it would lie on a neighbour"""
        left = max((c[1] for c in solid[r] if c[1] <= x + 1 and c[2] != who), default=None)
        right = min((c[0] for c in solid[r] if c[0] >= to - 1 and c[2] != who), default=None)
        wide = [(x + by - (left or 0), left is None)] + ([(right - to - by, False)] if right is not None else [])
        return None if min(w for w, _ in wide) < 0 else [not E.spare(w, first) for w, first in wide]

    def way(who, side, gap, first):
        """the least number of dots by which this piece goes aside, all its rows together, so that this gap needs none and fewer of its others do"""
        parts = [(r, x, x + E.width(t)) for ln, _, r, x, t in every if id(ln) == who and r in solid]
        now, best = sum(sum(beside(*p, who, 0) or [0]) for p in parts), None
        for by in (1, -1, 2, -2, 3, -3):
            if not E.spare(gap + by * side, first):
                continue
            then = [beside(*p, who, by) for p in parts]
            if None not in then and (n := sum(map(sum, then))) < (now if best is None else best[0]):
                best = n, by
        return best and best[1]

    puts = {id(ln): ln.name in face for ln in page.lines if isinstance(ln, E.Put)}
    near, other, lines = [], [], 0
    for r, cells in solid.items():
        for a, b in zip([(0, 0, None, "row start"), *cells], cells):
            x0, gap, first, at = a[1], b[0] - a[1], a[2] is None, 0
            text = "".join(ch for ch in rows[r] if x0 <= (at := at + E.width(ch)) - E.width(ch) < b[0])
            if gap <= 0 or not re.search("[.:]", text) or any(r in h["rows"] and (not h["x"] or h["x"][0] <= x0 < h["x"][1]) for h in hold) or min(white.get(r, [(0, 0, "none")]), key=lambda q: abs(q[0] - x0))[2] != "none":
                continue
            if not (puts.get(a[2]) or puts.get(b[2])):
                lines += not (a[2] in puts or b[2] in puts)
                if a[2] in puts or b[2] in puts:
                    other.append(f"R{r:02d} x {x0} {a[3].split(' `')[0]} – {b[3].split(' `')[0]}")
                continue
            moves = [f"{q[3].split(' `')[0]} {by:+d}" for q, side in ((b, 1), (a, -1)) if puts.get(q[2]) and (by := way(q[2], side, gap, first))]
            near.append(f"R{r:02d} x {x0} {a[3]} – {b[3]} {gap} dots ({' or '.join(moves) or ' or '.join(map(str, sorted(E.spared(gap, first)[:2]))) + ' need none'}" + ("; no row begins with a halfwidth blank" if first and E.spare(gap) else "") + ")")
    return near, other, lines


def outside(meta, plan):
    """pieces that lie beyond the canvas: they are not drawn there, and nobody would hear of it"""
    out = []
    for p in plan["put"]:
        x = p["x"]
        rows = []
        for k, (dx, t) in enumerate([(0, p["text"]), *p["more"]]):
            x += dx
            if t.strip() and (not 0 <= p["row"] + k < meta["rows"] or x < 0 or x >= meta["cols"]):
                rows.append(f"R{p['row'] + k:02d} x {x}")
        if rows:
            out.append(f"{p['name']} {', '.join(rows[:3])}{f' and {len(rows) - 3} more' if len(rows) > 3 else ''}")
    foot = meta["rows"] * E.ROW
    for ln in plan["area"]:
        if all(x < 0 or x > meta["cols"] or y < 0 or y > foot for x, y in ln["points"]):
            out.append(f"area {ln['name']} (plan line {ln['n']})")
    for ln in plan["line"]:
        off = [(x, y) for x, y in ln["points"] if x < -9 or x > meta["cols"] + 9 or y < -9 or y > foot + 9]
        if off:
            out.append(f"{ln['name']} {', '.join(f'R{int(y // E.ROW):02d} x {x:.0f}' for x, y in off[:3])}")
    return [f"[OUT] beyond the canvas (R00-{meta['rows'] - 1:02d}, x 0-{meta['cols']}), so not drawn: {'; '.join(out[:8])}{f' and {len(out) - 8} more pieces' if len(out) > 8 else ''}"] if out else []


def bends_said(d, rows):
    """`＼` straight on where the line of the source turns. Finished works have it in one picture of three (9 in 24 with their sources), ours that were sent back three times in each; `|` and `/` over a bend stand as often in finished works and are not named"""
    got = [q for q in bend.against(found(d), without_tone(rows)) if q[3] == "＼"]
    if not got:
        return []
    return [f"[BEND] {'; '.join(f'R{a:02d}-{b:02d} `＼` x {x} (the source turns there by {v:.0f} degrees, {far:.0f} dots beside it)' for a, b, x, _, v, far in got[:6])}: one angle where the line of the source is round, the roundness is cut off. `T curve` with the points of that line gives its angle row by row and the marks that turn with it (lines.md 3)"]


def without_tone(rows):
    """the strokes of a toned text alone, everything in its place: a tone is no line that somebody drew"""
    out = []
    for s in rows:
        t = ""
        for x, piece, gap in M.pieces(s):
            if not gap and piece.strip():
                t += E.filling("none", max(0, x - E.width(t)), not t) + piece
        out.append(t)
    return out


def eye_boxes(meta):
    """both eyes for the checks of one kind of thing, None without two measured ones"""
    e = sorted(meta.get("eyes") or [], key=lambda q: q["x"][0])
    if len(e) != 2:
        return None
    wide = [(min(p[0] for p in q["lash"]), max(p[0] for p in q["lash"])) if q.get("lash") else tuple(q["x"]) for q in e]
    return {"left": wide[0], "right": wide[1], "row": int(max(q["y"][1] for q in e) // E.ROW)}


def dark_beside_dark(plan, meta):
    """two areas of the same tone that touch: as one spot nobody sees that they are two things. Of the dark tones every pair is named; of the others only a pair whose
    headings say two things, for one thing keeps one tone. -> (notices, pairs nobody could judge because no comment names the thing)"""
    size, out, blind = (meta["cols"], meta["rows"] * E.ROW), [], []
    dark = [ar for ar in plan["area"] if ar["name"] != "none"]
    masks = []
    for ar in dark:
        m = Image.new("L", size, 0)
        ImageDraw.Draw(m).polygon([tuple(p) for p in ar["points"]], fill=255)
        masks.append((m, m.filter(ImageFilter.MaxFilter(13))))
    for i, a in enumerate(dark):
        for j in range(i + 1, len(dark)):
            two = (a.get("thing"), dark[j].get("thing"))
            if a["name"] != dark[j]["name"] or all(two) and two[0] == two[1] != "band":
                continue
            both = np.array(masks[i][1]) & np.array(masks[j][1])
            lap = (np.array(masks[i][0]) & np.array(masks[j][0])).astype(bool).sum()
            least = min(np.array(masks[k][0]).astype(bool).sum() for k in (i, j)) or 1
            touch = [r for r in range(meta["rows"]) if both[r * E.ROW:(r + 1) * E.ROW].any()]
            if len(touch) > 2 and lap < .2 * least:  # drawn over each other = one thing in two pieces
                x, y = (sum(v) / len(v) for v in zip(*dark[j]["points"]))
                if a["name"] not in ("dense", "black") and (not all(two) or two[0] == two[1]):
                    blind.append(f"lines {a['n']} and {dark[j]['n']}")
                    continue
                out.append(f"[SAME TONE] two areas of `{a['name']}` touch in {len(touch)} rows from R{touch[0]:02d} (the second round x {x:.0f} R{int(y // E.ROW):02d}). One thing in two pieces: fine. Two things: one of them takes the other dark tone, or a white line parts them (choose.md 2)")
    return out, [f"{len(blind)} pairs of areas that touch in one tone (plan {'; '.join(blind[:5])}{' ..' if len(blind) > 5 else ''}): one thing or two? A comment above each area names it"] if blind else []


def not_black(gaps, src, k=1, limit=115):
    """`:i:i` is for black things (the diary's rule): the places where the source has a colour there. A hint, it stops nothing. src = the COLOUR picture of the frame, k dots of it to one: on its line drawing everything is white"""
    bad = []
    for r, x, w, cls, _ in gaps:
        if cls == "dense" and w > 5 and x * k < src.width:
            px = sorted(np.asarray(src.crop((int(x) * k, (r * 18 + 3) * k, min(int(x + w) * k, src.width), (r * 18 + 15) * k)).convert("RGB")).max(2).ravel().tolist())
            if px and px[len(px) // 2] > limit:
                bad.append(f"R{r:02d} x {int(x)}")
    return [f"[DENSE] `:i:i` where the source is not black: {', '.join(bad[:8])}{f' and {len(bad) - 8} more' if len(bad) > 8 else ''}. Hair keeps one tone (`::::`), inside and behind the neck too; coloured cloth takes `fine` (choose.md 2)"] if bad else []


def cmd_make(a):
    out = Path(a.out or Path(a.dir) / "aa.txt")
    out = out if out.suffix == ".txt" else out.with_name(out.name + ".txt")
    was = out.stat().st_mtime_ns if out.exists() else 0
    try:
        gone = make(a)
    except SystemExit as e:  # a plan that is not drawn leaves the text of the round before where it was, and it looks like the answer
        if e.code and out.exists() and out.stat().st_mtime_ns == was and out.resolve() != Path(a.plan or Path(a.dir) / "plan.txt").resolve():
            print(f"[NOT MADE] {str(e.code).split(':')[0][:160]}. {out} is still {'the text of an earlier round' if out.with_suffix('.raw.txt').exists() else 'the file that lay there'} ({time.strftime('%m-%d %H:%M', time.localtime(was / 1e9))}), not of this plan")
        raise
    if gone:  # said first and last: in the middle of forty notes a missing mouth is not read
        print(gone + ". Their places are empty now, the reasons stand at the top: read the source there, write them anew and make again")


def make(a):
    d, meta, src = load(a.dir)
    out = Path(a.out or d / "aa.txt")
    if out.suffix != ".txt":
        out = out.with_name(out.name + ".txt")
    if out.resolve() == Path(a.plan or d / "plan.txt").resolve():
        raise SystemExit(f"[NOT MADE] {out} is the plan itself, plan and text have one name. The plan is as it was, no text was written. Give the text another name: `--out {out.with_name(out.stem + '_aa').as_posix()}`")
    try:
        plan = read_plan(a.plan or d / "plan.txt", found(d))
    except SystemExit as e:  # the text of the round before still lies there and was opened as the new one, in three stages running
        raise SystemExit(f"{e}\nNOTHING WAS MADE" + (f": {out} and its sheets are still those of {time.strftime('%H:%M', time.localtime(out.stat().st_mtime))}. Mend the plan first" if out.exists() else "")) from None
    bare = getattr(a, "bare", False)
    waits = []
    if bare:
        plan["tone"], plan["area"] = [], []
        waits = [ln["name"] for ln in plan["line"] if "ladder" in ln["opts"] or "open" in ln["opts"]]  # edges of a tone without a stroke: `T tone` sets them
        plan["line"] = [{**ln, "opts": {k: v for k, v in ln["opts"].items() if k not in ("fold", "left", "right")}} for ln in plan["line"] if ln["name"] not in waits]
    jumps = list(JUMPS)  # of this plan; the plan of the round before is read further down and says its own again
    if a.like and not Path(a.like).exists():
        have = [q for q in sorted(Path(a.like).parent.glob("*.txt"), key=lambda q: (q.name.split(".")[0] != Path(a.like).name.split(".")[0], -q.stat().st_mtime)) if q.with_suffix(".raw.txt").exists()] if Path(a.like).parent.exists() else []
        raise SystemExit(f"there is no such text to go on from (--like {a.like}): nothing is drawn" + (f". The newest rounds there: {', '.join(q.name for q in have[:4])}. The last round has no number" if have else ""))
    last = keep_round(out)
    if last and (not a.like and not getattr(a, "fresh", False) or a.like and Path(a.like).resolve() == out.resolve()):
        a.like = str(last)
    if a.like and not Path(a.like).with_suffix(".made.txt").exists():
        print(f"[ROUND] {Path(a.like).name} lies there without its .raw.txt and .made.txt (copied by hand?): more rows than you touched may change")
    like = a.like and next((p for p in (Path(a.like).with_suffix(".raw.txt"), Path(a.like)) if p.exists()), None)  # what stood there before the last glyph shift
    text = Path(a.plan or d / "plan.txt").read_text(encoding="utf-8-sig")
    if bare:  # what was made is this plan without its tones: the next round is compared with that
        text = "\n".join(s for s in text.split("\n") if s.split(" ")[0] not in ("tone", "area"))
    made = Path(a.like).with_suffix(".made.txt") if a.like else None
    page, rows, notes, paths = build(d, meta, src, plan, keep=before(like) if like else None, pale=a.pale, new=(changed(text, made.read_text(encoding="utf-8-sig")), stirred(src, meta, plan, read_plan(made, found(d), loud=False))) if made and made.exists() else None, bare=bare)
    face = known_face(d)
    notes = jumps + outside(meta, plan) + notes
    if bare:
        notes += hanging(d, src, meta, plan) + dotted_edges(page)
        if waits:
            print("edges of a tone without a stroke, they come with `T tone`: " + ", ".join(waits))
    for h in plan["hold"]:
        kept = next((p for p in (d / h["file"], Path(h["file"])) if p.exists()), None)
        if kept is None:
            raise SystemExit(f"hold {h['file']}: there is no such text in {d}")
        old = (kept.read_text(encoding="utf-8-sig").rstrip("\n").split("\n") + [""] * len(rows))[:len(rows)]
        gone = {}
        if h["rows"][-1] >= len(rows):
            notes.append(f"[HOLD] R{max(h['rows'][0], len(rows)):02d}-{h['rows'][-1]:02d} lie beyond the canvas (R00-{len(rows) - 1:02d}): nothing is held there")
        for r in (r for r in h["rows"] if r < len(rows)):
            rows[r], out_, lost = (old[r], [], []) if not h["x"] else splice(rows[r], old[r], *h["x"], [page.now((0, ln, k))[1::-1] for ln in page.lines if getattr(ln, "nail", False) for k, p in enumerate(ln.parts) if p.on and p.row == r])
            if lost:
                notes.append(f"[HOLD] R{r:02d}: the border runs through {', '.join(f'`{t}` at x {x}' for x, t in lost)} of the old text and it is gone: move the border beside it")
            for ln in page.lines:
                for k, p in enumerate(ln.parts):
                    if p.row != r or not p.on:
                        continue
                    t, a0, a1 = page.now((0, ln, k))
                    if (not h["x"] or h["x"][0] <= (a0 + a1) / 2 < h["x"][1]) and not any(abs(E.width(rows[r][:m.start()]) - a0) <= 9 for m in re.finditer(re.escape(t), rows[r])):
                        gone.setdefault(ln.name, []).append(f"R{r:02d} `{t}`")
            if out_:
                notes.append(f"[HOLD] R{r:02d}: {', '.join(f'`{t}` at x {x}' for x, t in out_)} of the new lines found no room beside what is held and is not drawn: put the border of the held part elsewhere, or end the line above")
        if gone:
            notes.append("[HOLD] these lie in the held part, so the old text stands there and not they: " + "; ".join(f"{n} {', '.join(v[:3])}{f' and {len(v) - 3} more rows' if len(v) > 3 else ''}" for n, v in list(gone.items())[:10]) + (f"; and {len(gone) - 10} more" if len(gone) > 10 else ""))
    kept = held(meta, face, d, plan, rows)
    faced = {**plan, "put": plan["put"] + kept}
    named = F.called(meta, face, faced)  # what stands on an eye is asked like an eye, whatever it is called, and also when its rows are held
    called = {p["name"]: q["name"].lower() for p, q in zip(plan["put"], named["put"])}
    notes = eyes_said(meta, named) + Q.bare_corners(meta, named) + notes
    out.with_suffix(".raw.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    fixed = {r for h in plan["hold"] for r in h["rows"] if r < len(rows)}
    if a.like and Path(a.like).with_suffix(".raw.txt").exists() and Path(a.like).exists():  # rows that came out as before, their neighbours too, keep the dots they had
        old, was = ((Path(p).read_text(encoding="utf-8-sig").split("\n") + [""] * len(rows))[:len(rows)] for p in (Path(a.like).with_suffix(".raw.txt"), a.like))
        if any(was):
            same = {-1, len(rows)} | {r for r in range(len(rows)) if rows[r] == old[r]}
            for r in range(len(rows)):
                if {r - 1, r, r + 1} <= same and r not in fixed:
                    rows[r] = was[r]
                    fixed.add(r)
    rows = D.tidy(rows, fixed=fixed, bound=[(p.row, page.now((0, ln, k))[1], page.now((0, ln, k))[0]) for ln in page.lines if isinstance(ln, E.Put) for k, p in enumerate(ln.parts) if p.on], pinned=[(p.row, page.now((0, ln, k))[1], page.now((0, ln, k))[0]) for ln in page.lines if isinstance(ln, E.Put) and ln.slide == 0 for k, p in enumerate(ln.parts) if p.on], nailed=[(p.row, page.now((0, ln, k))[1], page.now((0, ln, k))[0]) for ln in page.lines if getattr(ln, "nail", False) for k, p in enumerate(ln.parts) if p.on], solid=[(r, *h["x"]) for h in plan["hold"] if h["x"] for r in h["rows"]])
    for h in plan["hold"]:
        old = (next(p for p in (d / h["file"], Path(h["file"])) if p.exists()).read_text(encoding="utf-8-sig").split("\n") + [""] * len(rows))[:len(rows)]
        if off := [f"R{r:02d} `{t}` {'is gone' if v is None else f'{v:+d}'}" for r in h["rows"] if r < len(rows) for t, v in strayed(rows[r], old[r], *(h["x"] or (0, 99999)))]:
            notes.append(f"[HOLD] held, and yet not where it stood, to the dot: {', '.join(off[:8])}")
    out.write_text("\n".join(rows) + "\n", encoding="utf-8")
    out.with_suffix(".made.txt").write_text(text, encoding="utf-8")
    stiff, ln_marks = [], {ln["name"]: ln["opts"].get("marks") for ln in plan["line"]}
    E.on_white(bare)  # a step is measured where the pen of the line itself stands: beside tone that of `/∧` lies eleven dots further left
    turns = {id(ln): ln.zigzag()[:2] for ln in page.lines if isinstance(ln, E.Line)}
    E.on_white(False)
    for ln in page.lines:
        off = [p for p in ln.parts if not p.on and not p.shut and (p.row, ln.name) not in {(r, one) for r, _, one, _ in page.joined}]
        if off:
            notes.append(f"[LEFT OUT] {ln.name}: {', '.join(f'R{p.row:02d} x {p.mid:.0f} (' + ('{0} is in the way by {1} dots'.format(*page.lost[p.row, ln.name]) if (p.row, ln.name) in page.lost else 'there stands ' + beside(page, p.row, p.mid, 1)) + ')' for p in off)}")
        if isinstance(ln, E.Put) and ln.parts[0].on:
            moved = [int(p.x[i]) - at for p, i, at in zip(ln.parts, ln.pick, ln.at)]
            if max(map(abs, moved)) >= 3 or re.match("eye|mou|lip|brow|nose|jaw|chin", called.get(ln.name, ln.name.lower())) and (max(map(abs, moved)) >= 2 or max(moved) != min(moved)):
                notes.append(f"[MOVED] {ln.name}: {' '.join(f'{m:+d}' for m in moved)} dots, beside {beside(page, ln.parts[0].row, ln.parts[0].mid, 3, ln.name)} (move that one, or `~0`)")
        far = [(p.row, abs(p.x[i] + p.w[i] / 2 - p.mid)) for p, i in zip(ln.parts, ln.pick) if p.on and p.cand[i][3] and p.cand[i][2] > 4]
        if far:
            notes.append(f"[FAR] {ln.name}: {', '.join(f'R{r:02d} ' + (f'by {v:.0f} dots' if v >= 2 else 'by its slope') for r, v in far)} leaves its path: a real bend of the form is missing there, or the line is two")
        if isinstance(ln, E.Line) and ln.strange:
            notes.append(f"[MARKS] {ln.name}: in {', '.join(f'R{r:02d}' for r in ln.strange)} none of the marks you named lies on the path, another stands there")
        if isinstance(ln, E.Line) and bare and not ln.calm and "|" not in (ln_marks.get(ln.name) or ""):
            stiff += [(ln.name, ln.loose, *q) for q in ln.stiff()]
        if isinstance(ln, E.Line):
            for r0, r1, m in turns[id(ln)]:
                notes.append(f"[ZIGZAG] {ln.name} R{r0:02d}-{r1:02d}: `{m}` grows steeper and flatter by turns. A curve bends one way: look at the source, name its real bends (seldom two within five rows) and leave only those points; a long side of a cape or a skirt is `taut`, an arm or a leg `loose=3`; if something in the row pushes the line aside, move that")
    if page.short:
        notes.append(f"[LEFT OUT] {', '.join(f'{n} R{r:02d} x {a}-{b}' for r, n, a, b in sorted(page.short))}: this stretch of the line only, a stroke of another line takes its room and the rest of it stands")
    if near := [f"{n} R{r:02d} {d:+d}" for (r, n), d in sorted(page.nudged.items()) if d]:
        notes.append(f"[NUDGED] {len(near)} pieces lay on their neighbour by one to three dots and went aside instead of falling out: {', '.join(near[:16])}{f' and {len(near) - 16} more' if len(near) > 16 else ''}")
    if stiff:
        notes.append("[STIFF] " + "; ".join(f"{n} R{r0:02d}-{r1:02d} (the source goes {v} dots aside, loose={lo:g})" for n, lo, r0, r1, v in stiff[:10]) + ": one upright after another where the source is round; several of these beside each other are a grid, no hair. `loose=4` (on white never 6-8, those are for hair with a tone), and a point at the row in which the line bends")
    told = set()
    for r, x, w, cls, miss in page.gaps:
        nail = next((ln for ln in page.lines if getattr(ln, "nail", False) for k, p in enumerate(ln.parts) if p.on and p.row == r and abs(page.now((0, ln, k))[1] - x - w) <= 1), None)
        if abs(miss) > 1 or miss and nail:
            can = [v for v in (w - 3, w - 2, w - 1, w + 1, w + 2, w + 3) if v > 0 and E.fits(cls, v, not x)]
            whole = ""
            if r not in told:  # one piece moved spoils the next gap: the row is told as a whole, once
                told.add(r)
                row = page.by_row[r]
                ways = page.shifts(row, 4, 200.0, nails=False)
                if ways and any(ways):
                    whole = "; the whole row comes out with " + ", ".join(f"{it[1].name} {v:+d}" for it, v in zip(row, ways) if v)
            notes.append(f"[GAP] R{r:02d} x={x}: {w} dots cannot be written, {w + miss} stand there ({' or '.join(map(str, can)) or 'none within three dots'} can): move " + (f"{nail.name} (nailed at {x + w}; {' or '.join(str(x + v) for v in can)} can be written)" if nail else beside(page, r, x + w / 2, 2)) + whole)
    for r, x0, x1 in flooded(page.gaps, page.classes.map, page.classes.names.index("none")):
        notes.append(f"[FLOOD] R{r:02d} x {x0}-{x1}: tone where the plan says blank (`area none`): the line that parts them is missing in this row")
    notes += holes(page, paths) + empty(page, plan, rows)
    for r, s in enumerate(rows):
        if E.width(s.rstrip()) > meta["cols"]:
            notes.append(f"[WIDE] R{r:02d} ends at {E.width(s.rstrip())}, the canvas at {meta['cols']}")
    base = crop(d, meta, src, 0, meta["rows"] - 1, 0, meta["cols"], 1)
    red = red_on(base, rows, 0, meta["rows"] - 1, 0, meta["cols"], 1)
    notes += not_black(page.gaps, src, meta["px"]) + ([] if bare else W.scraps_said(rows))
    ways = Image.blend(base, Image.new("RGB", base.size, "white"), .45)
    q = ImageDraw.Draw(ways)
    colours = [(220, 0, 0), (0, 110, 220), (0, 140, 40), (180, 0, 180), (210, 110, 0)]
    for i, (name, path) in enumerate(paths):
        q.line([tuple(p) for p in path], fill=colours[i % 5], width=1)
        q.text((path[len(path) // 2][0] + 2, path[len(path) // 2][1] - 6), name, fill=colours[i % 5], font=SMALL)
    sheet = side([ruled(t, 0, meta["rows"] - 1, 0, meta["cols"], 1) for t in (ways, red, E.draw(rows, 1, meta["cols"]).convert("RGB"))])
    sheet.save(out.with_suffix(".png"))
    E.draw(rows, 1).save(out.with_suffix(".alone.png"))
    dots = specks(rows, F.within(meta, face, src))
    stand = {}
    for n, v in standing(page, rows).items():  # `a0` and `A0` are one name here: both stay, none covers the other
        stand.setdefault(called.get(n, n), []).extend(v)
    for q in named["put"][len(plan["put"]):]:
        stand.setdefault(q["name"].lower(), []).append((q["row"], q["x"], q["text"]))
    slid = []
    for ln in page.lines:  # `[MOVED]` above is what the page did; evening the edges comes after it
        if isinstance(ln, E.Put) and ln.parts[0].on and (got := stand.get(called.get(ln.name, ln.name))):
            here = {p.row: min((x for r, x, _ in got if r == p.row), key=lambda x: abs(x - at)) for p, at in zip(ln.parts, ln.at) if any(r == p.row for r, _, _ in got)}  # two pieces of one name: each is asked for its own place
            page_ = [int(p.x[i]) - at for p, i, at in zip(ln.parts, ln.pick, ln.at)]
            late = [here[p.row] - at if p.on and p.row in here else 0 for p, at in zip(ln.parts, ln.at)]
            if getattr(ln, "nail", False) and any(late):
                notes.append(f"[NAIL] {ln.name}: nailed (`~!`), and yet it stands {' '.join(f'{m:+d}' for m in late)} dots from its place: the gap before it cannot be written, or it lay on its neighbour ([GAP], [NUDGED]). Give the neighbour or this one another x")
            elif max(map(abs, late)) >= 3 > max(map(abs, page_)):
                slid.append((max(map(abs, late)), f"{ln.name} R{ln.parts[0].row:02d} {' '.join(f'{m:+d}' for m in late)}"))
    if slid:
        notes.append(f"[MOVED] {len(slid)} pieces went three dots and more when the edges were evened out (`~!` nails a piece): {', '.join(s for _, s in sorted(slid, key=lambda q: -q[0])[:12])}{f' and {len(slid) - 12} more' if len(slid) > 12 else ''}")
    inked = {(r, x) for ln in page.lines if not isinstance(ln, E.Put) for r, x, _ in stand.get(ln.name, ())}
    notes += W.text(rows, bare, inked, stand) + W.things(stand, rows, eye_boxes(meta), bare)
    asked = F.coverage(meta, face, faced) if meta.get("eyes") or face or any(F.by_name(q["name"]) not in (None, "the rest") for q in faced["put"]) else []
    if face:
        notes += F.faults(meta, face, faced)
        if not face.get("mouth_ends") and any(F.by_name(q["name"]) == "mouth" for q in faced["put"]):
            notes.append("[MOUTH] a mouth stands there, but its two corners were never read off the source: where it belongs and how wide it is nobody knows. `T face --mouth \"x,row x,row\"` (an open one: eight points and more once round), then `T mouth` (face.md 5)")
    elif {"jaw", "nose", "mouth"} & {F.by_name(q["name"]) for q in faced["put"]} or F.eyes_of(meta) and any(E.ROW * q["row"] > F.eyes_of(meta)["floor"] + 9 for q in faced["put"]):
        notes.append("[FACE] nobody measured where the source has nose, mouth and chin: `T face --nose .. --mouth .. --jaw ..` (face.md 7)")
    mine = [q for q in named["put"][:len(plan["put"])] if not q["name"].lower().startswith("eye")]
    alone = O.strangers(mine)
    if alone:
        notes.append(f"[UNSEEN] stands in hardly any finished work and in none of the texts: {', '.join(alone[:12])}{f' and {len(alone) - 12} more' if len(alone) > 12 else ''}. A known mark does the same (`T find`, glyphs.md 1)")
    new = O.unseen(mine) + O.touching([(n, v) for n, v in stand.items() if not n.startswith("eye")])
    if new:
        notes.append(f"[UNSEEN] side by side in none of the master's works and in fewer than three of the diary: {', '.join(new[:12])}{f' and {len(new) - 12} more' if len(new) > 12 else ''}. Right only where the source forces it; else look the thing up (`T find`)")
    tone = sum(w for _, _, w, c, _ in page.gaps if c != "none")
    print(f"{len(plan['line'])} lines, {len(plan['put'])} pieces; tone {tone} dots; the round before: {Path(a.like).name if a.like else 'none'}")
    for s in asked:
        print(s)
    others = [n for n in stand if F.by_name(n) in (None, "the rest") and W.kind(n) != "eye"]
    if others:
        print(W.spoken(others))
    loud = [s for seen, s in dots if seen == "seen"]
    print("\n".join([f"width dots afloat, they touch no stroke: {'; '.join(loud[:16]) or 'none'}" + (f"; and {len(loud) - 16} more" if len(loud) > 16 else ""), *with_dots(rows)]))
    near, other, between = own_dots(page, rows, plan["hold"], {n for n, v in called.items() if re.match("eye|brow|nose|mou|lip", v)})
    notes += on_skin(dots, [(r, x, x + w) for r, x, w in (map(int, re.match(r"R(\d+) x (\d+) .*? (\d+) dots \(", s).groups()) for s in near)])
    if near:
        notes.append(f"[GAP] {len(near)} width dots beside eyes, brows, nose or mouth, set by `make`, for blanks alone do not make that width: {'; '.join(near)}. A small mark moves by so much, an eye as a whole")
    if other or between:
        print(f"width dots set by `make` that may stay, an edge keeps its step: {between} between two lines, {len(other)} beside written pieces" + (f" ({'; '.join(other[:10])}{' ..' if len(other) > 10 else ''})" if other else ""))
    if a.numbers:  # an alarm for whoever builds the skill; no aim for whoever draws
        table = json.loads((E.RES / "manner.json").read_text(encoding="utf-8-sig"))["pale" if a.pale else "toned" if tone > 2000 else "all"]
        print("made as the master makes it?\n" + "\n".join(M.report(rows, table) + M.words(rows, "pale" if a.pale else "toned")))
        if C:
            missed, lines = C.check(rows, a.pale)
            print(f"as a stranger sees it (choose.md 8): {len(missed)} of seven counted points missed (the master's 0-1; 4 = not the master's hand)\n" + "\n".join("  " + s for s in lines))
    if aside := O.beside(found(d), W.chains(without_tone(rows))):
        notes.append("[BESIDE] farthest from a line of the source: " + ", ".join(f"R{r0:02d}-{r1:02d} x {x} `{m}` {v:+d}" for v, r0, r1, x, m in aside[:4]) + ". One long stroke in ten stands so in finished works too: look whether yours is the line it was meant to be, only pushed aside")
    notes += bends_said(d, rows)
    notes += roofs(rows, meta)
    notes += twins_said(rows)
    miss = Z.loose(rows)
    known, strange = len(C.joins(rows)), C.unknown(rows)
    print((f"strokes that stand to the dot on the master's step under the stroke above: {Z.on_step(rows)} of 100 of {known} joints (the master's 67-92)" if known > 7 else f"only {known} joints of strokes that stand under each other: too few for a share") + (f"; {len(strange)} more have no step on record and nobody judged them ({', '.join(dict.fromkeys(f'`{a}` over `{b}`' for _, _, a, b in strange[:5]))})" if strange else "") + ". `T table` and `T seat` before the hand-over (step 10)")
    broken = broken_lines(miss, rows, stand)
    notes += broken[:10] + ([f"[JOINT] and {len(broken) - 10} more: `T seat` names them all"] if len(broken) > 10 else [])
    if miss and (how := H.share("JOINT", len(miss), len(rows))):
        print(f"strokes that miss the one above by three dots and more: {how}" + passed_by(miss, broken))
    over = [f"{len(v) - n} more {k}" for k, v, n in (("[STAIR]", [q for q in D.stairs(rows) if D.jump(q[3]) > 2], 8), ("[BACK]", D.back(rows, stand), 8), ("[DOTS]", D.dotted(rows)[0], 10)) if len(v) > n]
    if over:
        notes.append(f"[MORE] not all are named below: {', '.join(over)}. `T map` and `T table` show the places")
    bent = D.stairs(rows)
    if bent:
        print(f"slanting lines of four rows and more that change their step: {len(bent)} of {D.slanting(rows)} (the master whose dots are the evenest: 4 of 100). `T seat` lays them all at once; by hand only those named below")
    for r, x, m, s in [q for q in bent if D.jump(q[3]) > 2][:8]:
        notes.append(f"[STAIR] R{r:02d} x {x} {m} goes {' '.join(f'{v:+d}' for v in s)}: a slanting line of four rows and more keeps one step (the master's in 97 of 100 rows) or passes on to the next mark, always bending the same way; mend its path, or move the line beside it that is in the way")
    off, beside_each = D.dotted(rows, 2, 26) if bare else D.dotted(rows)
    for r, x, m, s in off[:10]:
        notes.append(f"[DOTS] R{r:02d} x {x} {m} goes {' '.join(f'{v:+d}' for v in s)}{blocked(rows, r, x, m, s)}: a dotted line holds only by its step (`‘,` 6, `ﾟ｡` 8 or 9, `｀､` 11 or 12, `,ﾞ` -5). Move what stands in its way, straighten its path, or let a solid mark take over")
    for r0, r1, x0, x1 in beside_each[:6]:
        notes.append(f"[PAIR] R{r0:02d}-{r1:02d}: two dotted lines side by side on white (x {x0} and {x1}): one of them goes solid (`V/` `/∧` `＼` `|`, bare.md 2)" if bare else f"[DOTS] R{r0:02d}-{r1:02d}: two dotted lines run side by side (x {x0} and {x1}). Only two rows of that, then one of them goes on solid (`∧ ∨ ＼ |`) or is left out (glyphs.md 1a)")
    stack = stacked(page)
    if stack:
        notes.append(f"[STACK] written mark by mark: {', '.join(stack[:8])}. Where that is one edge, give it as one: a `line`, or one nailed `put` with its steps, `put edge 16 487 ~! ＼ ⏎@+17 ＼ ⏎@+30 ‘,` (closeup.md 1)")
    for r, x, m in D.back(rows, stand)[:8]:
        notes.append(f"[BACK] R{r:02d} x {x}: {m} in one line: it bends for a single row and bends back, the master never does. Take that wobble out of the path (the form keeps its real bends: a limb or a sleeve is no ruler line), or it is the corner of two lines")
    if not any(p.on for ln in page.lines for p in ln.parts) and not plan["hold"]:
        notes.append("[EMPTY] nothing was drawn: the plan holds no line and no piece that came out")
    blind = F.unasked(meta, face, faced) if asked else []
    if others and (dumb := W.unknown(others)):
        blind.append(f"{len(dumb)} of {len(others)} lines and pieces, known as no thing, so none of the checks for hair, bust, hands, arms, legs and sleeves: {', '.join(dumb[:8])}{' ..' if len(dumb) > 8 else ''} (a comment above them names the thing, or the first word of the name; clothes: {W.CLOTHES})")
    if not bare and plan["area"]:
        same, unnamed = dark_beside_dark(plan, meta)
        notes += same
        blind += unnamed
    if strange:
        blind.append(f"{len(strange)} joints whose step no finished work shows")
    print("\n".join(H.ordered(notes)) or ("no notice" if blind else "nothing to mend"))
    print("\n".join(H.unasked(blind)) or "every check had something to look at")
    if off := [n for n, w in (("eyes", r"\[(EYE|GAZE|LID|TWO EYES|CORNER)"), ("jaw", r"\[(JAW|CHIN)|\[FACE\] the chin"), ("nose", r"\[NOSE|\[FACE\] nose"), ("mouth", r"\[MOUTH|\[FACE\] (mouth|the way)")) if (n in ("nose", "mouth") or n == "eyes" and any(s.startswith("[GAZE]") for s in notes)) and any(re.match(w, s) for s in notes)]:
        print(f"NOT YET A FACE TO SHOW: {' and '.join(off)} named above. Such a note is one glyph's work: mend it now, or say at the hand-over why it stays")
    print(f"text: {out}\nopen: {out.with_suffix('.png')} (your paths | over the source | alone)  {out.with_suffix('.alone.png')} (real size)")
    if a.like and Path(a.like).exists() and Path(a.like).resolve() != out.resolve():
        old = Path(a.like).read_text(encoding="utf-8-sig").rstrip("\n").split("\n")
        O.compare(crop(d, meta, src, 0, meta["rows"] - 1, 0, meta["cols"], 1), old, rows, meta["cols"], meta["rows"]).save(out.with_suffix(".change.png"))
        print(f"open: {out.with_suffix('.change.png')} (source | the round before | now, changed rows red at the edge). Fewer notes are no better picture: when the whole looks worse, go back to the plan before")
    if meta.get("eyes") and any(p["name"].lower().startswith("eye") for p in named["put"]):
        eye_sheet(d, meta, src, rows, out.with_suffix(".eyes.png"))
        print(f"open, whenever an eye is new or changed: {out.with_suffix('.eyes.png')} (each eye at ten times). Does every stroke lie on something dark of this eye, and has every dark thing of it its stroke: outer tip, thick lash, both sides of the iris, lower corner? Below them both eyes as half-closed eyes see them: is the iris one dark mass there as in the source, is its light on the same side, does the white stay white? Then the small faces: the same look as the source?")
    whole = {F.by_name(p["name"]) for p in named["put"]}
    if {"jaw", "eye"} <= whole:
        bare_sheet([m for n, v in stand.items() if F.by_name(n) in ("eye", "jaw", "nose", "mouth") for m in v], out.with_suffix(".bare.png"))
        print(f"open, whenever the jaw is new or changed: {out.with_suffix('.bare.png')} (your face without hair among finished ones without theirs, real size; the last ones have a tilted head). Is yours the ugly one? Then it is the form of the whole chin or the tilt, not a joint (face.md 7)")
    return plan["gone"]


def held(meta, face, d, plan, rows):
    """The pieces of the face that stand in held rows, one `put` a row: by the plan the held text was made from (a text out of `T seat` has none: the newest plan of the folder that names some of them), as far as they still stand there; where that names no eye, the eyes by their place."""
    out, names, told = [], dict(W.UNDER), len(JUMPS)
    drawn = [g for p in plan["put"] for g in F.rows_of(p)]
    new = lambda r, x, t: not any(q == r and x < y + E.width(u) - 2 and y < x + E.width(t) - 2 for q, y, u in drawn)  # what the plan draws there itself is counted once
    for h in plan["hold"]:
        kept = next(p for p in (d / h["file"], Path(h["file"])) if p.exists())
        mine = {r: rows[r] for r in h["rows"] if r < len(rows)}
        inside = lambda x, t: not h["x"] or h["x"][0] <= x + E.width(t) / 2 < h["x"][1]
        made = kept.with_suffix(".made.txt")
        got = []
        for f in [made] if made.exists() else sorted(d.glob("*.made.txt"), key=lambda p: -p.stat().st_mtime)[:8]:
            try:
                puts = F.owners(meta, face, read_plan(f, loud=False))
            except (SystemExit, Exception):  # an old plan with a line of today's rules against it
                continue
            for p, places, kinds in puts:
                for (r, x, t), what in zip(places, kinds):
                    there = [E.width(mine[r][:m.start()]) for m in re.finditer(re.escape(t), mine.get(r, ""))]
                    if what != "the rest" and there and abs((x_ := min(there, key=lambda v: abs(v - x))) - x) <= 9 and inside(x_, t) and new(r, x_, t):
                        got.append({"name": f"{what.split()[-1]}:{p['name']}", "row": r, "x": x_, "text": t, "more": []})
            if got:
                break
        if not any(F.by_name(q["name"]) == "eye" for q in got):
            got += [{"name": f"eye:held{r}x{x}", "row": r, "x": x, "text": m.group(), "more": []} for r, s in mine.items() for m in re.finditer(r"\S+", s) for x in [E.width(s[:m.start()])]
                    if m.group().strip(".:") and inside(x, m.group()) and new(r, x, m.group()) and F.part(meta, face, "", r, x, m.group()).endswith(" eye")]
        out += got
    del JUMPS[told:]
    W.UNDER.clear()
    W.UNDER.update(names)
    seen = {}
    for q in out:  # two rows of one piece are two pieces here
        seen[q["name"].lower()] = k = seen.get(q["name"].lower(), 0) + 1
        q["name"] += f".{k}" * (k > 1)
    return out


def broken_lines(joints, rows, named=None):
    """the `[JOINT]`s that speak of one line, the nearest breaks first; two lines that merely pass each other are left out"""
    mine = W.in_one_line(rows, named)
    return sorted((s for s in joints if tuple(map(int, re.match(r"\[JOINT\] R(\d+)-\d+ x (\d+)", s).groups())) in mine), key=Z.passing)


def passed_by(every, broken):
    return f". {len(every) - len(broken)} of them stand between two different lines and are not named" if len(every) > len(broken) else ""


def dotted_edges(page):
    """long dotted stretches of the round without tone, each with the solid line that can take its place"""
    out = []
    for ln in page.lines:
        if isinstance(ln, E.Put) or ln.exact:  # an arm, a leg: `‘,` under itself is the mark of that slope there, up to ten rows in finished works (glyphs.md 1)
            continue
        run = []
        for p, i in [*zip(ln.parts, ln.pick), (None, 0)]:
            mark = p is not None and p.on and p.cand[i][0] in D.DOTTED and (not run or p.row == run[-1][0] + 1)
            if mark:
                run.append((p.row, p.cand[i][0], p.q))
                continue
            if len(run) > 3:
                (r0, _, q0), (r1, _, q1) = run[0], run[-1]
                (xa, ya), (xb, yb) = min((tuple(v) for v in q0), key=lambda v: v[1]), max((tuple(v) for v in q1), key=lambda v: v[1])
                step = (xb - xa) / max(1, (yb - ya) / E.ROW)
                pts = f"{xa:.0f},{ya / E.ROW:.1f} {xb:.0f},{yb / E.ROW:.1f}"
                cure = (f"with open white at its right it is `run {ln.name}S /∧ | {pts}`, with the thing itself or a neighbour there the same with `V/`; end `{ln.name}` above it and go on below" if 5.5 <= step <= 8 else f"it falls {step:.0f} a row: {W.between(max(3, step))}. As `run {ln.name}S /, | {pts}`" if 2 <= step < 5.5 else
                        f"it falls {step:.0f} a row: {W.between(max(8.6, step))}. A long side of cloth that hangs: `taut`" if 8 < step <= 14 else "`＼`, one a row" if step > 14 else
                        f"a solid mark with this step ({step:+.0f}): {W.for_slope(round(step))}, with one bend")
                out.append(f"[DOTTED] {ln.name} R{r0:02d}-{r1:02d} `{run[0][1]}`: {cure}")
            run = []
    if out:
        out.insert(0, f"[DOTTED] {len(out)} lines run dotted through four rows and more; on white that falls apart into specks. Only one thin line alone on wide white may stay so (bare.md 2); the others:")
    return out[:9] + ([f"[DOTTED] and {len(out) - 9} more"] if len(out) > 9 else [])


def hanging(d, src, meta, plan):
    """lines of two rows and more whose lower end meets nothing: on white nothing hides that"""
    one = beyond(ground(d, src).resize((meta["cols"], meta["rows"] * E.ROW), Image.LANCZOS), meta)
    ready, _ = ways(plan, E.edges(one), [])
    tall = {ln["name"]: (min(p[1] for p in path), max(p[1] for p in path)) for ln, _, path, _ in ready}
    own = pieces_as_lines(plan)
    air = [f"{name} R{int(y // E.ROW):02d} x {x:.0f}" for name, word, x, y, who, _ in ends([*own, *ready], plan, meta["cols"], meta["rows"], box=meta.get("box"), quad=meta.get("quad"))[:2 * len(own)] if who is None and word == "ends"]
    out = [f"[HANG] {name}: its foot at R{int(y // E.ROW):02d} x {x:.0f} ends in the air: let it run into its partner in one point, end on a line, a brow, an ear, or leave it out (bare.md 4; `free` when it is right)"
           for name, _, x, y, who, free in ends(ready, plan, meta["cols"], meta["rows"], box=meta.get("box"), quad=meta.get("quad")) if who is None and not free and tall[name][1] - tall[name][0] >= 2 * E.ROW - 6 and y >= tall[name][1] - 4]
    more = [f"[HANG] written pieces whose foot ends in the air: {', '.join(air[:10])}{f' and {len(air) - 10} more' if len(air) > 10 else ''}. Each runs into its partner in one point, ends on a line, or tapers off because the source does so"] if air else []
    return out[:10] + ([f"[HANG] and {len(out) - 10} more"] if len(out) > 10 else []) + more


def tone_edges(d, src, meta, plan, notes):
    """What a tone does at its edges without a stroke, row by row: ({row: [(x, text, name)]} for `ladder` and `open`, {row: [(x of the line, left, right)]} for `fold=`, `left=`, `right=`)"""
    mine = [ln for ln in plan["line"] if {"ladder", "open", "fold", "left", "right"} & set(ln["opts"])]
    if not mine:
        return {}, {}
    one = beyond(ground(d, src).resize((meta["cols"], meta["rows"] * E.ROW), Image.LANCZOS), meta)
    soft, hugs = {}, {}
    for ln, o, path, _ in ways({**plan, "line": mine}, E.edges(one), notes)[0]:
        left, right = o.get("left", "=-" if o.get("fold") == "l" else ""), o.get("right", "-=" if o.get("fold") == "r" else "")
        for r, q in E.portions(path):
            if "ladder" in o:
                t, x, *_ = min(E.ladder_pieces(q), key=lambda c: c[2])
                soft.setdefault(r, []).append((x, t, ln["name"]))
            elif "open" in o:
                soft.setdefault(r, []).append((round(float(q[:, 0].mean())) - E.width(left), left + right, ln["name"]))
            else:
                hugs.setdefault(r, []).append((float(q[:, 0].mean()), left, right))
    return soft, hugs


def cmd_tone(a):
    """The tones of the plan into the finished line-art. Its strokes stay; one gives way by a dot only where a width could not be written."""
    d, meta, src = load(a.dir)
    f, out = Path(a.text), Path(a.out)
    if out.resolve() == f.resolve():
        raise SystemExit("--out is the line-art itself: give the toned one another name")
    old = f.read_text(encoding="utf-8-sig").rstrip("\n").split("\n")
    if len(old) > meta["rows"]:
        raise SystemExit(f"{f} has {len(old)} rows, the frame {meta['rows']}: this text belongs to another frame")
    plan = read_plan(a.plan or d / "plan.txt", found(d))
    if not plan["area"]:
        raise SystemExit("the plan has no `area`: one for every thing, also for those that stay blank (choose.md 2)")
    tones, black = Colours(src, meta, plan), {"dense", "black"}
    still = {(p["row"] + k, x) for p in F.called(meta, known_face(d), plan)["put"] if re.match("eye|brow|nose|mou|jaw|chin", p["name"].lower()) for k, x in enumerate(np.cumsum([p["x"], *(dx for dx, _ in p["more"])]))}
    rows, notes, gave, filled, bare_end = [], [], [], 0, []
    soft, hugs = tone_edges(d, src, meta, plan, notes)
    above, put = [], []
    for r, line in enumerate(old):
        P = [(m.group(), not m.group().strip("　 .:")) for m in re.finditer(r"[　 .:]+|[^　 .:]+", line)]
        x, S, G = 0, [], []  # strokes (x, text), and the gap before each
        gap = ""
        for t, blank in P:
            if blank:
                gap = t
            else:
                S.append((x, t))
                G.append(gap)
                gap = ""
            x += E.width(t)
        loose = set()  # places in S that are no strokes: `-_` of a black edge that steps down, an end of a tone
        for sx, t, name in sorted(soft.get(r, [])):
            k = sum(q <= sx for q, _ in S)
            low, high = S[k - 1][0] + E.width(S[k - 1][1]) if k else 0, S[k][0] if k < len(S) else meta["cols"]
            if high - low < E.width(t) + 2:
                notes.append(f"[LEFT OUT] {name}: R{r:02d} x {sx} (a stroke of the line-art stands there)")
                continue
            loose = {q + (q >= k) for q in loose} | {k}
            S.insert(k, (min(max(sx, low), high - E.width(t)), t))
            G.insert(k, "")
        if not S:
            rows.append(line)
            continue
        hug = [["", ""] for _ in S]  # what stands close to a stroke on its left and right
        for x0, lt, rt in hugs.get(r, []):
            k = min(range(len(S)), key=lambda q: abs(S[q][0] + E.width(S[q][1]) / 2 - x0))
            if abs(S[k][0] + E.width(S[k][1]) / 2 - x0) <= 14 and k not in loose:
                hug[k] = [lt, rt]
        kinds = []
        for k, (sx, t) in enumerate(S):
            a0 = 0 if not k else S[k - 1][0] + E.width(S[k - 1][1])
            share = tones.shares(r, a0, sx) if sx > a0 else {"none": 1.0}
            cls = max(share, key=share.get)
            if cls == "none" or not k and sx - a0 > 0 and cls != "none":
                if cls != "none":
                    notes.append(f"[OPEN] R{r:02d}: `{cls}` begins at the left edge of the canvas without a stroke before it: it stays blank there")
                cls = "none"
            two = sorted(share.items(), key=lambda v: -v[1])[:2]
            if len(two) > 1 and two[1][1] * (sx - a0) > 18:
                notes.append(f"[SPLIT] R{r:02d} x {a0}-{sx}: `{two[0][0]}` and `{two[1][0]}` meet there without a stroke between them; all of it became `{cls}`. A stroke of the thing is missing, or the area is drawn past it")
            near = [h for h in (hug[k][0], hug[k - 1][1] if k else "") if h]
            if near and (sx - a0 < 24 + sum(map(E.width, near)) or cls == "none" and all(h in E.FOLD for h in near)):  # nothing in a strip, no fading of black where nothing is black
                hug[k][0] = ""
                if k:
                    hug[k - 1][1] = ""
            elif any(h not in E.FOLD for h in near):  # a text like `-=ﾆ三` hugs the line, white lies beyond it
                cls = "none"
            kinds.append(cls)
        hug[-1][1] = ""
        between = [E.width(hug[k][0]) + (E.width(hug[k - 1][1]) if k else 0) for k in range(len(S))]
        fixed = [any(q == r and abs(x0 - sx) <= 2 or q == r and sx <= x0 < sx + E.width(t) for q, x0 in still) for sx, t in S]
        best = {0: (0.0, [])}  # shift of the stroke before -> (cost, shifts)
        for k, (sx, t) in enumerate(S):
            a0 = 0 if not k else S[k - 1][0] + E.width(S[k - 1][1])
            new = {}
            for s in sorted(range(-7, 8), key=abs) if k in loose else (0, -1, 1) if kinds[k] != "none" or k + 1 < len(S) and kinds[k + 1] != "none" else (0,):
                if s and (fixed[k] or not k):
                    continue
                for was, (c, q) in best.items():
                    w = sx + s - a0 - was - between[k]
                    same = kinds[k] == "none" and s == was and not {k, k - 1} & loose
                    c1 = c + (.4 if k in loose else 2.5) * abs(s) + (0 if same or w == 0 and s == was else min(E.gap_cost(kinds[k], w, not k), 14 if w < 1 or not E.fits(kinds[k], w, not k) else 2))  # an approved stroke moves for a width that cannot be written, not for a nicer one
                    if k not in loose and (up := next((v for x0, q0, v in above if q0 == t and abs(x0 - sx) <= 19), None)) is not None:
                        c1 += .8 * abs(s - up)  # and then as the same mark above it did
                    if w >= 0 and (s not in new or c1 < new[s][0]):
                        new[s] = c1, q + [s]
            best = new or {0: (0.0, [0] * (k + 1))}
        shifts = min(best.values(), key=lambda v: v[0])[1]
        above = [(sx, t, sh) for (sx, t), sh in zip(S, shifts)]
        s, at = "", 0
        for k, ((sx, t), sh) in enumerate(zip(S, shifts)):
            was = shifts[k - 1] if k else 0
            lt, rt = hug[k][0], hug[k - 1][1] if k else ""
            w = sx + sh - at - between[k]
            g = G[k] if kinds[k] == "none" and sh == was and E.width(G[k]) == w else E.filling(kinds[k], w, not k, rt or (S[k - 1][1] if k else ""), lt or t) if w > 0 else ""
            if lt in E.FOLD and lt and g[-1:] in "-=" or rt in E.FOLD and rt and g[:1] in "-=":  # it fades there by itself already
                w, lt, rt = w + between[k], "", ""
                g = E.filling(kinds[k], w, not k, S[k - 1][1] if k else "", t)
            if E.width(g) != w:
                notes.append(f"[GAP] R{r:02d} x {at}: {w} dots of `{kinds[k]}` cannot be written, {E.width(g)} stand there: `{t}` and what follows it slide; move that stroke")
            if kinds[k] != "none":
                filled += w
                put.append((r, at, w, kinds[k], 0))
            if sh and k not in loose:
                gave.append(f"R{r:02d} `{t}` {sh:+d}")
            if t in D.DOTTED and kinds[k] in black and k + 1 < len(S) and kinds[k + 1] in black:
                notes.append(f"[SUNK] R{r:02d} x {sx}: the dotted `{t}` lies between two dark tones and vanishes: a solid mark with its step there ({W.for_slope(D.DOTTED[t][0])}), and tell the user")
            s += rt + g + lt + t
            at = E.width(s)
        end = max(E.width(line.rstrip()), E.width(s))
        share = tones.shares(r, end, meta["cols"])
        if end < meta["cols"] - 24 and share.get("none", 0) < .5 and tones(r, end, min(meta["cols"], end + 40)) != "none":
            bare_end.append((r, end))
        rows.append(s)
    out.write_text("\n".join(rows) + "\n", encoding="utf-8")
    E.draw(rows, 1).save(out.with_suffix(".alone.png"))
    base = crop(d, meta, src, 0, meta["rows"] - 1, 0, meta["cols"], 1)
    notes += not_black(put, src, meta["px"]) + W.scraps_said(rows) + roofs(rows, meta) + twins_said(rows)
    same, blind = dark_beside_dark(plan, meta)
    notes += same
    notes += [f"[WIDE] R{r:02d} ends at {E.width(s.rstrip())}, the canvas at {meta['cols']}" for r, s in enumerate(rows) if E.width(s.rstrip()) > meta["cols"]]
    was = set(W.text(old, True))
    now = W.text(rows)
    notes += [s for s in now if s not in was and not s.startswith("[ENDS]")]  # what the line-art had was said there
    notes += [s + ". The strokes of the line-art stay as they are: say it at the hand-over" for s in now if s.startswith("[ENDS]")]
    while bare_end:  # one line for the rows that lie under each other
        n = next((k for k in range(1, len(bare_end)) if bare_end[k][0] != bare_end[k - 1][0] + 1 or abs(bare_end[k][1] - bare_end[k - 1][1]) > 24), len(bare_end))
        (r0, x0), (r1, x1) = bare_end[0], bare_end[n - 1]
        notes.append(f"[OPEN] R{r0:02d}{f'-{r1:02d}' if n > 1 else ''} x {x0}{f' to {x1}' if abs(x1 - x0) > 5 else ''}: the tone goes on to the right of the last stroke and nothing closes it: it stays blank there")
        del bare_end[:n]
    pad = lambda q: (q + [""] * meta["rows"])[:meta["rows"]]
    O.compare(crop(d, meta, src, 0, meta["rows"] - 1, 0, meta["cols"], 1), pad(old), pad(rows), meta["cols"], meta["rows"]).save(out.with_suffix(".png"))
    print(f"tone {filled} dots; strokes of the line-art that gave way by a dot: {len(gave)}" + (": " + ", ".join(gave[:24]) + (f" and {len(gave) - 24} more" if len(gave) > 24 else "") if gave else ""))
    print("\n".join(H.ordered(notes)) or "every width came out")
    if blind:
        print("\n".join(H.unasked(blind)))
    print(f"text: {out}\nopen: {out.with_suffix('.png')} (source | line-art | toned)  {out.with_suffix('.alone.png')} (real size)")


def laid_mouths(wanted, edge, rest):
    """`15 ┐ ⏎ ／ ﾉ ⏎ ー` -> the marks on the edge of the opening, joined, then the whole moved until the blanks beside it can be written: [(name, marks)]"""
    out = []
    for n, text in enumerate(wanted, 1):
        got = re.fullmatch(r"\s*R?(\d+)\s+(.*?)\s*", text, re.S)
        rows = [(int(got[1]) + k, re.split(r"[ 　]+", s.strip(" 　\n"))) for k, s in enumerate(re.split("⏎|\n", got[2]))] if got else []
        rows = [(r, [t for t in ts if t]) for r, ts in rows]
        if not any(ts for _, ts in rows):
            raise SystemExit(f'--marks "{text}": first the row, then its marks from left to right, ⏎ before the next row: "15 ┐ ⏎ ／ ﾉ ⏎ ー"')
        if (far := [r for r, ts in rows if ts and not edge[:, 1].min() - E.ROW < r * E.ROW < edge[:, 1].max() + 4]):
            raise SystemExit(f"--marks: row {far[0]} does not touch the mouth, its edge lies in R{int(edge[:, 1].min() // E.ROW):02d}-{int(edge[:, 1].max() // E.ROW):02d}")
        marks = MO.lay(edge, rows)
        moved, stuck = F.seated(rest, marks, 3, loose=True, whole=True) or (None, [])
        if not moved:
            print(f"{n}: {text}: no room, it lies on something beside it")
            continue
        by = moved[0][1] - marks[0][1]
        print(f"{n}: {MO.words(edge, moved)}" + (f". The whole stands {abs(by)} dot{'s' * (abs(by) > 1)} {'right' if by > 0 else 'left'} of its best place, for the blanks beside it" if by else "")
              + (". The blank beside it in " + " ".join(f"R{r:02d}" for r in sorted(set(stuck))) + " cannot be written so: move what stands next to it by a dot or two, not a mark of the mouth" if stuck else ""))
        print("   " + "\n   ".join(f"put mouth{s} {r} {x} ~! {t}" for s, (r, x, t) in zip("ABCDEFGHJK", moved)))
        out.append((str(n), moved))
    return out


def edge_sheet(d, meta, src, edge, read, page, z=7):
    """the opening in the source with the edge that was read | that edge with the marks of each version on it"""
    x0, x1 = int(edge[:, 0].min()) - 14, int(edge[:, 0].max()) + 16
    r0, r1 = max(0, int(edge[:, 1].min() // E.ROW)), min(meta["rows"] - 1, int(edge[:, 1].max() // E.ROW))
    line = [((x - x0) * z, (y - r0 * E.ROW) * z) for x, y in edge]
    by = edge[:, 0].min() - min(x for x, _ in read)
    tiles = []
    im = crop(d, meta, src, r0, r1, x0, x1, z)
    ImageDraw.Draw(im).line([(x - by * z, y) for x, y in line + line[:1]], fill=(230, 90, 60), width=2)
    tiles.append(ruled(im, r0, r1, x0, x1, z))
    for name, marks in page:
        im = Image.new("RGB", ((x1 - x0) * z, (r1 + 1 - r0) * E.ROW * z), "white")
        q = ImageDraw.Draw(im)
        q.line(line + line[:1], fill=(255, 185, 165), width=9)
        for r, x, t in marks:
            for y, u in zip(*E.ink(t)):
                X, Y = (x + u - x0) * z, ((r - r0) * E.ROW + y) * z
                q.rectangle((X, Y, X + z - 1, Y + z - 1), fill=(0, 0, 0))
        tile = ruled(im, r0, r1, x0, x1, z)
        ImageDraw.Draw(tile).text((2, 2), name, fill=(200, 0, 0), font=SMALL)
        tiles.append(tile)
    return stack([side(tiles[k:k + 3]) for k in range(0, len(tiles), 3)])


def cmd_mouth(a):
    """the mouth after the jaw: where it belongs in the drawn face. A closed one: the pairs of marks that lie on its two corners, laid into that face beside the source. An open one: which marks lie on which stretch of its edge, and those that were chosen (`--marks`) joined and laid"""
    d, meta, src = load(a.dir)
    face = known_face(d)
    want = F.places(meta, face)
    if not want and not face.get("mouth_line"):
        raise SystemExit("where the mouth belongs takes two measured eyes and a chin (`T frame --eyes`, `T face --jaw ..`). With one eye or a side face: read its place off the source with `T look` and lay candidates with `T try`; an open one by its edge (`T face --mouth`, eight points and more), that needs no eyes")
    if not face.get("mouth_ends"):
        raise SystemExit('read both corners of the mouth off the source first, at ten times (`T look --dir D --rows .. --x ..`): `T face --dir D --mouth "x,row x,row"`')
    plan = read_plan(Path(a.plan) if a.plan else d / "plan.txt", found(d))
    parts, _ = F.label(meta, face, plan)
    now, rest = parts.get("mouth", []), [g for k, v in parts.items() if k != "mouth" for g in v]
    if not want:  # no eyes to measure by: the mouth stands where the source has it
        (lx, ly), (rx, ry) = face["mouth_ends"]
        chin = face.get("chin") or [(lx + rx) / 2, max(ly, ry) + 3]
        want = {"mouth": (face["mouth"][0], face["mouth"][1] * E.ROW), "chin": (chin[0], chin[1] * E.ROW), "eye": None}
    tip = F.drawn_tip(face, want, parts.get("jaw", [])) if want["eye"] else None
    if not J.covered(face.get("jaw")) and not any(r >= int((want["chin"][1] - 1) // E.ROW) - 1 for r, _, _ in parts.get("jaw", [])):
        print("[ORDER] no chin is drawn yet: the mouth is laid by the chin of the source. Draw the jaw first, then ask again")
    eye, ends = want["eye"], F.ends_of(face, want, tip)[0] if want["eye"] else [(x, y * E.ROW) for x, y in face["mouth_ends"]]
    by = ends[0][0] - face["mouth_ends"][0][0]
    print(f"place: the middle of the mouth belongs at x {(ends[0][0] + ends[1][0]) / 2:.0f}, R{(ends[0][1] + ends[1][1]) / 2 / E.ROW:.1f}, its corners at x {ends[0][0]:.0f} and {ends[1][0]:.0f}" + (f": {abs(by):.0f} dots {'right' if by > 0 else 'left'} of the source, because the chin was drawn {abs(tip[0] - want['chin'][0]):.0f} dots {'right' if tip[0] > want['chin'][0] else 'left'} of its place" if abs(by) >= 1 else ", as in the source"))
    page, laid, edge = [("now", now)] if now else [], [], None
    if low := face.get("mouth_floor"):
        low = (low[0] + by, low[1] * E.ROW + ends[0][1] - face["mouth_ends"][0][1] * E.ROW)
        high = low[1] - min(y for _, y in ends)
        print(f"an open mouth, {ends[1][0] - ends[0][0]:.0f} dots wide and {high:.0f} high" + ("" if face.get("mouth_line") else ". It is one line round its opening: read that at ten times, eight to fourteen points once round, `T face --dir D --mouth \"x,row x,row ...\"`, then this command says which marks lie on it. No finished mouth is copied"))
    else:
        print("two marks are a closed mouth or one a little open. An open one is read by eight to fourteen points once round its opening, `T face --mouth \"x,row x,row ...\"`")
    if face.get("mouth_line"):
        edge = MO.outline([(x + by, r) for x, r in face["mouth_line"]])
        if now:
            print(f"now: {MO.words(edge, now)}")
        laid = laid_mouths(a.marks or [], edge, rest)
        page += laid
        if not laid:
            print("Say first what kind of mouth it is and which edges tell it (face.md 5; `T forms mouth`). Then for each of THESE edges one mark, for its angle and its height in the row; the others stay blank. Marks whose ink lies there (row, x), no choice and no ranking:")
            for name, lean, (x, y), marks in MO.lying(edge):
                print(f"  {name:18} x {x:.0f} R{int(y // E.ROW):02d}, {y % E.ROW:2.0f} dots down in it, " + (f"opens {lean:3.0f} degrees" if "corner" in name else f"{lean:+3.0f} degrees      ") + "  " + ("   ".join(f"{c} R{r:02d} {x}" for c, r, x in marks) or "none"))
            print('then `T mouth --dir D --marks "15 ┐ ⏎ ／ ﾉ ⏎ ー"`: the first row, its marks from left to right (written together = side by side, a blank between = apart), ⏎ the next row. Several `--marks` to compare. It finds the dots: each mark begins where the last one ended')
    elif a.marks:
        raise SystemExit("--marks lays marks on the edge of an opening, and nobody read that: eight to fourteen points once round it, `T face --dir D --mouth \"x,row x,row ...\"`")
    dotted = []
    if edge is not None and low and high <= 14:
        print("so low an opening may also be left to the eye, by its two corners alone:")
    for _, says, marks in F.mouths(ends, 99) if edge is None or low and high <= 14 else []:
        if len(page) - bool(now) - len(laid) >= a.most:
            break
        two = F.seated(rest, marks)
        if not two:
            dotted.append(" ".join(f"`{t}`" for *_, t in marks))
            continue
        n = len(page) + (not now)
        page.append((str(n), two))
        print(f"{n}: {says}\n   " + "\n   ".join(f"put mouth{s} {r} {x} ~! {t}" for s, (r, x, t) in zip("LR", two)))
    if dotted:
        print("left out, for no place near the corners goes without a width dot in the white of the face: " + ", ".join(dotted))
    if len(page) == bool(now) and edge is None:
        print("no pair of marks lies on both corners: one mark in each of two rows, or the picture 4 dots higher or lower")
    every = [g for k, v in parts.items() if k != "the rest" for g in v] + ([g for g in rest if abs(g[0] - want["mouth"][1] / E.ROW) < 6] if not eye else [])
    top = min(e["lid"] for e in meta["eyes"]) - 1 if eye else int(want["mouth"][1] // E.ROW) - 6
    r0, r1 = max(0, top), min(meta["rows"] - 1, max([int(want["chin"][1] // E.ROW), *(g[0] for g in every)]) + 1)
    x0, x1 = max(0, int(min(g[1] for g in every)) - 8), min(meta["cols"], int(max(g[1] + E.width(g[2]) for g in every)) + 8)

    def tile(name, z, marks=None, line=None):
        if marks is None:
            im = crop(d, meta, src, r0, r1, x0, x1, z)
        else:
            im = Image.new("L", (x1 - x0, (r1 + 1 - r0) * E.ROW), 255)
            for r, x, t in [*rest, *marks]:
                im.paste(0, (round(x) - x0, (r - r0) * E.ROW), E.draw([t], 1, E.width(t) + 4).convert("L").point(lambda v: 255 - v))
            im = im.resize((im.width * z, im.height * z), Image.NEAREST).convert("RGB")
        q = ImageDraw.Draw(im)
        if line:
            q.line([((x - x0) * z, (y - r0 * E.ROW) * z) for x, y in ((eye["mid"], eye["from"][1]) if eye else want["mouth"][:2], line)], fill=(230, 0, 0), width=1)
        out = Image.new("RGB", (im.width + 6, im.height + 16), "white")
        out.paste(im, (0, 16))
        ImageDraw.Draw(out).text((2, 1), name, fill=(0, 0, 200), font=SMALL)
        return out

    small = [tile("source", 1)] + [tile(n, 1, m) for n, m in page]
    large = [tile("source: middle of the eyes to the chin", 2, None, want["chin"][:2]), tile("yours now, the same line" if now else "yours, no mouth yet", 2, now, tip or want["chin"][:2])] + [tile(n, 2, m, tip or want["chin"][:2]) for n, m in page if n != "now"]
    stack([side(q[k:k + 4]) for q in (small, large) for k in range(0, len(q), 4)]).save(a.out or str(d / "mouth.png"))
    if laid:
        at = Path(a.out or d / "mouth.png").with_suffix(".edge.png")
        edge_sheet(d, meta, src, edge, face["mouth_line"], [("now", now)] * bool(now) + laid).save(at)
        print(f"open: {at} (the edge you read, and the marks on it): does each one lie on its stretch, and does the eye go from one to the next?")
    print(f"open: {a.out or d / 'mouth.png'} (real size on top). First the place, in the large ones: does the red line cross the mouth where it does in the source, and is it as far from both cheeks? Then, at real size, which pair is the mood of this person? `‘ ’` settles least and the eye finishes it; take it when none is clearly the look. Its two lines go into the plan instead of the mouth there")


def cmd_faces(a):
    d, meta, _ = load(a.dir)
    eyes = Q.eyes_of(meta)
    if not eyes:
        raise SystemExit("this canvas was not framed from two measured eyes: `T eyes`, then `frame --eyes`")
    here = F.eyes_of(meta)
    if here and here["tilt"]:
        print("[TILTED] the eyes stand on different heights: the faces below are level ones, so what they have in a row lies under one eye here and beside the other. Only the marks help, not their rows")
    spans = [f["span"] for f in Q.faces()]
    if not min(spans) <= eyes["span"] <= max(spans):
        print(f"[SIZE] no finished face of the list is as {'large' if eyes['span'] > max(spans) else 'small'} as this one (eyes {min(spans)}-{max(spans)} dots across, here {eyes['span']}): what follows comes from {'smaller' if eyes['span'] > max(spans) else 'larger'} ones")
    near = Q.nearest(eyes)
    out = a.out or str(d / "faces.png")
    Q.face_sheet(near, out)
    try:
        r0, r1 = sorted(int(v) for v in a.rows.split(",")) if a.rows else (1, 5)
    except ValueError:
        raise SystemExit("--rows=1,5 under the eyes, --rows=-3,-1 over them")
    print(f"eyes {eyes['span']} dots across, {eyes['gap']} between, middle x {eyes['cx']}. What faces of this size have in the rows under the lower eye row (token, in how many, x here); a brow stands above: --rows=-3,-1")
    for row, zone, hits in Q.around(eyes, r0, r1):
        print(f"  R{row:02d} {Q.ZONES[zone]}: " + " | ".join(f"`{t}` {n} x{x}" for t, n, x in hits))
    print("open:", out, f"({', '.join(map(Q.number, near))}: the four nearest, twice and at real size): how do cheek, corner, blush and lock meet there? Nothing of them is pasted")


def cmd_forms(a):
    groups = Q.chosen(a.words)
    if not groups:
        raise SystemExit("forms of: " + ", ".join(Q.forms()) + "; also `hair ends`")
    out = a.out or str(Path(tempfile.gettempdir()) / "forms.png")
    print("\n".join(Q.form_lines(groups)))
    if Q.form_sheet(groups, out):
        print("open:", out, "(at real size). The order is no ranking: what does the line of the source do in that place?")


def cmd_steps(a):
    """what lies in the folder of a picture, and the first thing that does not"""
    d = Path(a.dir)
    here = lambda n: (d / n).exists()
    meta = json.loads((d / "frame.json").read_text(encoding="utf-8-sig")) if here("frame.json") else {}
    plans = sorted(d.glob("plan*.txt"), key=lambda p: p.stat().st_mtime)
    plan = plans[-1] if plans else None
    names = [s.split()[1].lower() for s in plan.read_text(encoding="utf-8-sig").split("\n") if s.split(" ")[0] in ("put", "line", "run") and len(s.split()) > 2] if plan else []
    has = lambda *w: any(n.startswith(w) for n in names)
    text = d / "aa.txt"
    late = lambda n, m: here(n) and (d / n).stat().st_mtime >= m.stat().st_mtime if m and m.exists() else here(n)
    words = (d / "lines.md").read_text(encoding="utf-8-sig") if here("lines.md") else ""
    parts = re.findall(r"\[( |x|X)\]\s*([^\[\n|]+)", words)
    over = re.search(r"(?m)^(?!\s*>).*\S > \S|\bover\b|front to back|앞에서 뒤|무엇 위", words)
    open_ = [t.strip()[:30] for v, t in parts if v == " "]
    toned = bool(re.search("::::|:i:i|ﾆﾆ|[.]:[.]:", text.read_text(encoding="utf-8-sig"))) if text.exists() else False
    todo = [
        (here("lineart.png"), "3  line drawing of the source, fitted (`T drawing`, `frame --lineart`; lineart.md)"),
        (bool(meta.get("eyes")) and all(e["side"] in (meta.get("eye_types") or {}) for e in meta["eyes"]), "3  eyes measured, their kind said, framed from them (`T eyes`, `T frame --eyes`)" + ("" if meta else ": nothing is framed yet")),
        (has("eye"), "3  both eyes in the plan, laid on the empty canvas (eyes.md 1-5, `T eyeparts`, `T try`)"),
        (bool(over), "5  lines.md: the things from front to back (`hairpin > side lock > cheek`), then the locks and the long lines in words"),
        (len(parts) > 3, "5  its list of parts, one a line: `- [ ] jaw`, ticked `[x]` when made and looked at"),
        (here("face.json") and (has("jaw", "chin") or J.covered(known_face(d).get("jaw"))), "6  the jaw by itself, measured with `T face` (face.md 7)"),
        (has("nose"), "6  the nose after the jaw, at the height of the source"),
        (has("mou") and bool(known_face(d).get("mouth_ends")), "6  the mouth, a step of its own: its two corners, or the edge of an open one, read off the source (`T face --mouth`), chosen on the sheet of `T mouth` (face.md 5)"),
        (has("brow"), "6  brows (or a word in lines.md why there are none)"),
        (not open_ and bool(parts), "6  every part made and looked at" + (": still open " + ", ".join(open_[:12]) if open_ else "")),
        (text.exists() and late("aa.txt", plan), "7  `T make --bare` with the newest plan" + (f" ({plan.name})" if plan else "")),
        (late("left.png", None), "6  `left.png`: the long lines of the source nobody drew"),
        (late("left2.png", text), "9  `T left --aa` on the finished text"),
        (any(late(p.name, text) for p in d.glob("seat*.txt")), "10 the whole seated (`T table`, `T seat`), every edge read at five times"),
        (here("white.txt") or here("approved.txt"), "10 the finished lines kept as white.txt, before any tone"),
        (here("toned.txt"), "11 `T tone`")]
    for good, what in todo:
        print(("[x] " if good else "[ ] ") + what)
    if toned and not here("white.txt") and not here("approved.txt"):
        print("aa.txt has a tone in it and no white.txt (the finished lines alone) lies here: right only when the user asked for a toned picture from the start")
    first = next((what for good, what in todo if not good), None)
    print("next: " + (first or "nothing is open; the user judges the whole"))
    print("This looks at files only. Whether a part is good, your eye says, at real size.")


def twins_said(rows):
    return [f"[TWIN] R{a:02d}-{b:02d} x {x}: two strokes run beside each other, less than 13 dots apart, through {b - a + 1} rows of hair. One of them goes, or the source has a narrow strand there (hair.md, What decides 2)" for a, b, x in C.twins(rows)[:6]]


def roofs(rows, meta):
    """hair that stops over the forehead without a lower edge"""
    eyes = [e["lid"] for e in meta.get("eyes") or []]
    return [f"[ROOF] R{r:02d}-{r + 1:02d} x {x}-{x + w}: the tone stops over white and nothing closes it. There the hair has a lower edge: read it in the source and draw it (hair.md 3, closeup.md 5)" for r, x, w in C.roofless(rows, max(eyes))[:6]] if eyes else []


def blocked(rows, r, x, marks, steps):
    """which row stands off, where it should stand, and what stands beside it there"""
    marks = marks.split()
    for k, s in enumerate(steps):
        x += s
        if marks[k] == marks[k + 1] and s not in D.DOTTED[marks[k]]:
            want = x - s + min(D.DOTTED[marks[k]], key=lambda v: abs(v - s))
            P = M.pieces(rows[r + k + 1])
            i = next((i for i, (a, t, g) in enumerate(P) if not g and a <= x <= a + E.width(t)), None)
            if i is None:
                return ""
            left = [f"`{t}` ends {x - a - E.width(t)} dots before it" for a, t, g in P[:i] if not g][-1:]
            right = [f"`{t}` begins {a - x - E.width(P[i][1])} dots after it" for a, t, g in P[i + 1:] if not g][:1]
            return f" (R{r + k + 1:02d} should stand at x {want}, stands at {x}; {', '.join(left + right) or 'nothing beside it'})"
    return ""


def stacked(page):
    """edges of four rows and more that stand there as separate pieces with the same mark; pieces nailed one by one (`~!`) on one step are what such an edge should be"""
    at, nailed = {}, {ln.name for ln in page.lines if getattr(ln, "nail", False)}
    for ln in page.lines:
        if isinstance(ln, E.Put) and not re.match("jaw|chin", ln.name.lower()):  # a jaw is written mark by mark (face.md 7)
            for k, p in enumerate(ln.parts):
                t, x0, x1 = page.now((0, ln, k)) if p.on else ("", 0, 0)
                for x, _, _, m in D.strokes(t):
                    at.setdefault(p.row, []).append((x0 + x, m, ln.name))
    out, used = [], set()
    for r in sorted(at):
        for x, m, name in at[r]:
            q = [(r, x, name)]
            while True:  # the next mark of the same line: near its own step first, near the step before it from then on; the strand beside it is another line
                due = q[-1][1] + (q[-1][1] - q[-2][1] if len(q) > 1 else E.PACE.get(m, 0))
                near = [(abs(x1 - due), x1, n1) for x1, m1, n1 in at.get(q[-1][0] + 1, []) if m1 == m and abs(x1 - due) <= 6 and (q[-1][0] + 1, x1) not in used]
                if not near:
                    break
                q.append((q[-1][0] + 1, *min(near)[1:]))
            go = [round(b[1] - a[1]) for a, b in zip(q, q[1:])]
            if len(q) > 3 and len({n for _, _, n in q}) > 2 and (r, x) not in used and not (all(n in nailed for _, _, n in q) and max(go) - min(go) <= 2):
                out.append(f"{m} R{r:02d}-{q[-1][0]:02d} from x {x:.0f} ({' '.join(f'{v:+d}' for v in go)})")
            used.update((a, b) for a, b, _ in q)
    return out


def told_apart(row):
    """[(x, text, None for characters or the name of the tone; "none" = blank)]: `-` and `=` belong to the characters they touch, though a gap between two strokes may be filled with them"""
    out, x = [], 0
    for t in re.split(r"([ 　]{2,}|　|(?:[.:] ){2,}[.:]?|[.:;iｉ]{3,}|[ﾆニ二三]{2,})", row):
        if t:
            out.append((x, t, "none" if not t.strip(" 　") else M.tone_name(t) if re.fullmatch("[.:;iｉﾆニ二三 ]{2,}", t) else None))
            if out[-1][2] == "none" and len(out) > 1 and out[-2][2] == "none":
                a, b = out.pop(-2), out.pop()
                out.append((a[0], a[1] + b[1], "none"))
        x += E.width(t)
    return out


def cmd_cells(a):
    """where every piece of some rows of a text stands: x and glyphs, tones and wide blanks as their width"""
    rows = Path(a.aa).read_text(encoding="utf-8-sig").split("\n")
    m = re.fullmatch(r"R?(\d+)(?:\s*[-,]\s*R?(\d+))?", a.rows)
    if not m:
        raise SystemExit("--rows takes 12 or 12,18")
    lo, hi = map(int, a.x.split(",")) if a.x else (0, 10 ** 6)
    for r in range(int(m[1]), min(len(rows), int(m[2] or m[1]) + 1)):
        out = [(f"{x} `{t}`" if tone is None else f"({tone} {E.width(t)})") for x, t, tone in told_apart(rows[r]) if x + E.width(t) > lo and x < hi]
        print(f"R{r:02d}  " + "  ".join(out))


def cmd_widths(a):
    """which widths a tone or a white gap comes out at; with numbers: these, and the nearest ones that do"""
    tone, asked = "none", []
    for q in a.what:
        if q in TONES:
            tone = q
        elif q.isdigit():
            asked.append(int(q))
        else:
            sys.exit(f"`{q}` is neither a tone ({' '.join(TONES)}) nor a width in dots: `widths 19 85`, `widths hair 17`")
    if tone != "none":
        free = [w for w in range(1, max([89, *asked]) + 9) if E.gap_cost(tone, w) < .5]
        for w in asked:
            print(f"{w}: `{tone}` " + ("comes out without a leftover" if w in free else f"leaves something over; {' or '.join(map(str, sorted(sorted(free, key=lambda v: (abs(v - w), v))[:2])))} does not"))
        if not asked:
            print("free:", [w for w in free if w < 90])
            print("avoid:", [w for w in range(1, 90) if E.gap_cost(tone, w) >= 2])
        return
    for w in asked:
        near = lambda first: " or ".join(map(str, sorted(E.spared(w, first)[:2])))
        inside, head = E.spare(w), E.spare(w, True)
        print(f"{w}: " + ("blanks alone make it, at the start of a row too" if inside and head else f"inside a row blanks alone make it; at the start of a row it needs a width dot, there {near(True)} needs none" if inside else
                          f"needs a width dot; {near(False)} needs none" + (f", at the start of a row {near(True)}" if near(True) != near(False) else "")))
    if not asked:
        print("blanks alone make:", *(w for w in range(1, 90) if E.spare(w)))
        print("only with a width dot (`:` `.` right before the next stroke):", *(w for w in range(1, 90) if not E.spare(w)))
        print("not at the start of a row, for no halfwidth blank begins one:", *(w for w in range(1, 130) if E.spare(w) and not E.spare(w, True)))


def unmangled(texts):
    """Git Bash turns an argument that begins with `/` into a path of its own: take that back"""
    out = [re.sub(r"[A-Za-z]:[/\\](?:[^/\\]+[/\\])*?Git[/\\]", "/", t) for t in texts]
    if texts and not any(t.strip() for t in out):
        raise SystemExit("the piece is empty: write the characters behind the command, in quotes")
    return out


def cmd_size(a):
    """width of pieces, and the dots between which their ink lies"""
    for t in unmangled(a.text):
        ink = np.flatnonzero((np.array(E.draw([t], 1, E.width(t) + 4).convert("L"))[:, :E.width(t)] < 128).any(0))
        print(f"{t}  {E.width(t)} dots" + (f", ink {ink[0]}-{ink[-1]}" if len(ink) else ", blank"))
        if bad := L.refused([{"name": "", "row": 0, "text": t, "more": []}]):
            print("   no finished work writes that, and in a plan it is left out: " + bad[0][1].split(": ", 1)[1])
        elif bad := N.refused([{"name": "", "row": 0, "text": t, "more": []}]):
            print("   the old manner of the boards, and in a plan it is left out; finished works have there: " + bad[0][1].split(": ", 1)[1])


def pieces_of(ch):
    """The strokes of a character: [(points, box)], points = where the ink runs from top to bottom (or left to right when it lies flat)"""
    ink = np.array(E.draw([ch], 1, E.width(ch) + 4).convert("L"))[:, :E.width(ch) + 2] < 128
    left, out = {(x, y) for y, x in zip(*np.nonzero(ink))}, []
    while left:
        todo, one = [left.pop()], []
        while todo:
            x, y = todo.pop()
            one.append((x, y))
            for q in [(x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]:
                if q in left:
                    left.remove(q)
                    todo.append(q)
        xs, ys = [p[0] for p in one], [p[1] for p in one]
        rows = {y: sorted(x for x, v in one if v == y) for y in set(ys)}
        cols = {x: sorted(y for v, y in one if v == x) for x in set(xs)}
        solid = lambda lines: all(v[-1] - v[0] == len(v) - 1 for v in lines.values())
        flat = max(xs) - min(xs) > max(ys) - min(ys)
        way = None
        lying = flat and solid(cols) or not solid(rows) and solid(cols)
        if lying or solid(rows):
            runs = cols if lying else rows
            k = sorted(runs)
            way = [(v, sum(runs[v]) / len(runs[v])) for v in k]
            for end, near in ((0, 1), (-1, -2)):  # a run at an end is a stroke of its own: `┐`
                run = runs[k[end]]
                if len(run) > 2 and len(k) > 1:
                    far, close = sorted((run[0], run[-1]), key=lambda v: -abs(v - way[near][1]))
                    two = [(k[end], far), (k[end], close)]
                    way[end:end + 1 or None] = two if end == 0 else two[::-1]
            if not lying:
                way = [(x, y) for y, x in way]
        if way:
            (ax, ay), (bx, by) = way[0], way[-1]
            off = [abs((x - ax) * (by - ay) - (y - ay) * (bx - ax)) / max(1, np.hypot(bx - ax, by - ay)) for x, y in way]
            m = int(np.argmax(off))
            way = [way[0], *([way[m]] if off[m] >= 1.6 else []), way[-1]]
        out.append((way, (min(xs), min(ys), max(xs), max(ys))))
    return sorted(out, key=lambda q: (q[1][0], q[1][1]))


def ink_words(ch):
    say = []
    for way, (a, b, c, d) in pieces_of(ch):
        if (c - a) <= 2 and (d - b) <= 2:
            say.append(f"dot {a},{b}")
        elif way:
            say.append(" > ".join(f"{x:.0f},{y:.0f}" for x, y in way))
        else:
            say.append(f"[{a}-{c}, {b}-{d}]")
    return "; ".join(say)


HERS = {  # the master's characters for edges, by what they do
    "falls to the left": "／/ﾉノ√厂アｱ",
    "stands": "|l│{}()〔〕[]iⅥ",
    "falls to the right": "＼ヽﾔ丶､、｀‘ﾟ",
    "lies": "＿_-‐─ｰー=≧≦~～￣´^⌒\"'¨",
    "corner or point": "┌┐└┘r｢｣「￢L∠7ﾌｧﾚト丁<>〈〉＜＞く",
    "two edges in one": "∧∨VvﾊハΥY八人乂∥从公介",
    "folds, ornaments": "辷ミ彡イィｲｨfx迄必匂沁癶抖火",
}


def cmd_ink(a):
    """where the ink of a character runs inside its cell: so it is picked by the edge you read, not by habit"""
    sets = {"": [c for t in unmangled(a.chars) for c in t if c.strip()]} if a.chars else HERS
    z, cells, first = 8 if a.chars else 5, [], {t[0]: name for name, t in sets.items()}
    for ch in (c for t in sets.values() for c in t):
        if first.get(ch):
            print(f"-- {first[ch]}")
        w = E.width(ch)
        print(f"{ch}  {w}: {ink_words(ch)}")
        pic = E.draw([ch], 1, w + 2).convert("L").crop((0, 0, w + 1, E.ROW)).resize(((w + 1) * z, E.ROW * z), Image.NEAREST).convert("RGB")
        q = ImageDraw.Draw(pic)
        for x in range(0, w + 1, 5):
            q.line((x * z, 0, x * z, pic.height), fill=(190, 215, 255))
        for y in (0, 9):
            q.line((0, y * z, pic.width, y * z), fill=(120, 170, 255) if not y else (205, 225, 255))
        q.rectangle((0, 0, w * z, pic.height - 1), outline=(120, 170, 255))
        cell = Image.new("RGB", (max(pic.width, 44), pic.height + 14), "white")
        cell.paste(pic, (0, 14))
        ImageDraw.Draw(cell).text((1, 1), f"{w}", fill=(200, 0, 0), font=SMALL)
        cells.append(cell)
    if a.out:
        lines, now, wide = [], [], 0
        for c in cells:
            if wide + c.width + 8 > SHEET:
                lines, now, wide = [*lines, side(now)], [], 0
            now.append(c)
            wide += c.width + 8
        stack([*lines, side(now)]).save(a.out)
        print("open:", a.out)


def cmd_colour(a):
    d, meta, src = load(a.dir)
    k = meta["px"]
    for w in a.points.split():
        if not re.fullmatch(r"-?\d+(\.\d+)?,-?\d+(\.\d+)?", w):
            raise SystemExit(f"`{w}` is no point: x,row with its fraction, `154,9.7`")
        x, y = (float(v) for v in w.split(","))
        if not (0 <= x < meta["cols"] and 0 <= y < meta["rows"]):
            print(f"{w}: beside the canvas ({meta['cols']} dots, {meta['rows']} rows): the second number is the row with its fraction, not dots")
            continue
        box = src.crop((round((x - a.w / 2) * k), round((y * E.ROW - a.h / 2) * k), round((x + a.w / 2) * k), round((y * E.ROW + a.h / 2) * k)))
        r, g, b = np.median(np.array(box).reshape(-1, 3), 0)
        print(f"{w}: rgb {r:.0f} {g:.0f} {b:.0f}  light {lab(np.array([[[r, g, b]]], np.uint8))[0, 0, 0]:.0f}  red-green {r - g:.0f}")


def cmd_find(a):
    if a.words and not re.search("[A-Za-z]", " ".join(a.words)):
        sys.exit("`find` looks for things by their English names (`hand holding cup`). For a group of characters: `T flat --like '..'` (does it stand in finished works, and what lies there instead), `T corner --strokes` (what lies on these strokes)")
    size = tuple(float(v) for v in a.size.split(",")) if a.size else None
    found = A.search([w.lower() for w in a.words], size, a.n)
    asked = A.near(re.findall("[a-z]+", " ".join(a.words).lower() + " ")[0]) if a.words and re.search("[a-z]", " ".join(a.words).lower()) else set()
    if found and (none := A.unheard(a.words)):
        print(f"no finished work here has a {' or a '.join(f'`{w}`' for w in none)}: what follows only answers the other words. Its form is then yours to read out of the source: outline, middle, ends")
    elif found and not any(asked & A.words(e["part"]) for e in found):
        print(f"no part is called `{a.words[0]}`: what follows only has the word among its tags")
    if not found:
        sys.exit("nothing found; the parts are named: " + " ".join(sorted({e["part"] for e in json.loads((A.HOME / "parts.json").read_text(encoding="utf-8-sig"))})))
    a.out = a.out or str(Path(tempfile.gettempdir()) / "find.png")
    A.sheet(found, a.out)
    for k, e in enumerate(found, 1):
        print(f"{k} {e['work']} R{e['rows'][0]:02d}-R{e['rows'][1]:02d} x {e['x'][0]}-{e['x'][1]} {e['part']} ({e['tags']}): {e['how']}")
        if k <= a.text:
            for r, x, s in A.piece(e)[2]:
                print(f"    R{r:02d} x{x:4d} {s}")
    print("open:", a.out, "(source | the master's text)" if all(A.picture("works", e["work"] + ".jpg") for e in found) else "(the master's text)")


def study_(r):
    """what was written down about a work, with its sheet when there is one"""
    png = A.picture("study", r.stem + ".png")
    if png:
        print("open too:", png, "(red = the master's strokes on the pale source; green with a number = a line of the source that the master did not draw)")
    print("\n" + r.read_text(encoding="utf-8-sig"))
    if not png:
        print("(`#12` and bare numbers of lines not drawn count lines of the source picture, which is not handed on: read there which KIND of line goes.)")


def cmd_show(a):
    a.out = a.out or str(Path(tempfile.gettempdir()) / "show.png")
    a.work = re.sub(r"^([OL])(\d)$", r"\g<1>0\2", (a.work or "").strip("[]").upper())
    if not a.work:
        for w, parts in sorted(A.whole("").items()):
            print(w, " ".join(sorted(set(parts))))
        print("of the diary (`#467` in the text; type `T show 467`, a shell drops what begins with `#`):", " ".join(map(str, Q.works())))
        return
    if re.fullmatch(r"#?\d+", a.work):
        got = Q.work_sheet(a.work.strip("#"), a.out)
        if not got:
            sys.exit(f"#{a.work.strip('#')} is a work of the diary of which nothing is handed on here: what the text says of it is all there is. These can be seen: " + " ".join(map(str, Q.works())))
        print("\n".join(f"{name}  {told}".rstrip() for name, told in got) + f"\nopen: {a.out} (twice enlarged)")
        return
    if not (A.HOME / "works" / f"{a.work}.txt").exists():
        r = A.HOME / "study" / f"{a.work}.md"
        if not r.exists():
            sys.exit(f"no work {a.work} here; `show` alone lists them")
        study_(r)
        return
    e = A.whole(a.work)
    if a.alone:
        E.draw((A.HOME / "works" / f"{a.work}.txt").read_text(encoding="utf-8-sig").rstrip("\n").split("\n"), 1).save(a.out)
    else:
        A.sheet([e], a.out)
    print("open:", a.out, "(real size)" if a.alone else "(source | the master's text)" if A.picture("works", a.work + ".jpg") else "(the master's text)")
    r = A.HOME / "study" / f"{a.work}.md"
    if r.exists() and not a.alone:
        study_(r)


def cmd_tidy(a):
    f = Path(a.text)
    rows = f.read_text(encoding="utf-8-sig").rstrip("\n").split("\n")
    new = D.tidy(rows)
    out = Path(a.out or f.with_name(f.stem + ".tidy.txt"))
    out.write_text("\n".join(new) + "\n", encoding="utf-8")
    E.draw(new, 1).save(out.with_suffix(".alone.png"))
    say = lambda q: f"{C.count(q)[0]['even'] or 0:.0f} % of the strokes on the master's step, {M.measure(q)['dots in white']:.0f} width dots in white per 1000"
    print("\n".join(W.text(new)) or "nothing in the text by itself")
    print(f"before: {say(rows)}\nafter:  {say(new)}\nrows changed: {' '.join(f'R{i:02d}' for i, (x, y) in enumerate(zip(rows, new)) if x != y)}\ntext: {out}\nopen: {out.with_suffix('.alone.png')} (real size)")


def cmd_check(a):
    """everything that can be seen in a text alone, wherever it comes from"""
    rows = Path(a.text).read_text(encoding="utf-8-sig").rstrip("\n").split("\n")
    said = W.text(rows, not a.toned)
    off, _ = D.dotted(rows, 2, 26)
    said += [f"[STAIR] R{r:02d} x {x} {m} goes {' '.join(f'{v:+d}' for v in s)}" for r, x, m, s in D.stairs(rows) if D.jump(s) > 2][:8]
    said += [f"[DOTS] R{r:02d} x {x} {m} goes {' '.join(f'{v:+d}' for v in s)}" for r, x, m, s in off[:8]]
    said += [f"[BACK] R{r:02d} x {x}: {m}" for r, x, m in D.back(rows)[:8]]
    if a.dir:
        said += bends_said(a.dir, rows)
    if a.toned:
        said += W.scraps_said(rows)
    if a.toned and (blank := W.tone_holes(rows)):  # a question: one finished work in seven has such a place on purpose
        said.append(f"[TONE HOLE] {', '.join(f'R{r:02d} x {x}-{y}' for r, x, y, _ in blank[:6])}: blank, with the same tone above and below. Light the source has there, or a row that was forgotten?")
    if alone := O.strangers([{"name": "", "row": r, "text": t, "more": []} for r, t in enumerate(rows)]):
        said.append(f"[UNSEEN] stands in hardly any finished work: {', '.join(q.replace('  ', ' ') for q in alone[:12])}{f' and {len(alone) - 12} more' if len(alone) > 12 else ''}. A known mark does the same (`T find`, glyphs.md 1)")
    dots = specks(rows, bare_face(a.dir))
    said += on_skin(dots)
    loud = [t for seen, t in dots if seen == "seen"]
    every, bent = Z.loose(rows), D.stairs(rows)
    miss = broken_lines(every, rows)
    if how := H.share("JOINT", len(every), len(rows)):
        print(f"strokes that miss the one above by three dots and more: {how}" + passed_by(every, miss))
    if bent:
        print(f"slanting lines of four rows and more that change their step: {len(bent)} of {D.slanting(rows)} (the master whose dots are the evenest: 4 of 100); `T seat --text` lays them all at once")
    print("\n".join(H.ordered(said + miss[:10])) or "nothing in the text by itself")
    print("\n".join([f"width dots afloat, they touch no stroke: {'; '.join(loud[:16]) or 'none'}" + (f"; and {len(loud) - 16} more" if len(loud) > 16 else ""), *with_dots(rows), N.count(rows)]))
    if W.unclosed(rows) is None:
        print("\n".join(H.unasked([f"whether the ends are closed: fewer than {W.ENOUGH} drawn rows"])))
    print("What only the source can tell (eyes, jaw, hair, bust, hands, tone) this does not see: `T make`, `T tone`")


def cmd_plain(a):
    """only when the user asks for it: the thin Unicode blanks of a finished text replaced by ordinary ones and a few dots"""
    import plain, scene
    f = Path(a.text)
    rows = f.read_text(encoding="utf-8-sig").replace("\r\n", "\n").rstrip("\n").split("\n")
    out = Path(a.out or f.with_name(f.stem + ".plain.txt"))
    if out.exists() and not a.over:
        sys.exit(f"{out} is there already: another --out, or --over")
    calm = [box(b, "--calm") for b in a.calm or []]
    new, got = plain.write(rows, a.seconds, calm)
    out.write_text("\n".join(new), encoding="utf-8", newline="\n")
    bare = [[re.sub(r"\[/?(?:clr[^\]]*|aa|bld)\]", "", r) for r in q] for q in (rows, new)]
    print("\n".join(plain.said(rows, new, got)))
    for name, q in zip(("before", "after"), bare):
        if how := H.share("JOINT", len(Z.loose(q)), len(q)):
            print(f"{name}: strokes that miss the one above by three dots and more: {how}")
    print("\n".join(scene.report(out)))


def box(t, option):
    """\"12-18 x 330-480\" -> (12, 18, 330, 480)"""
    if not (m := re.fullmatch(r"\s*(\d+)(?:-(\d+))?\s*x\s*(\d+)-(\d+)\s*", t)):
        sys.exit(f"{option} {t}: rows and dots of the box, as behind `hold`: \"12-18 x 330-480\"")
    return int(m[1]), int(m[2] or m[1]), int(m[3]), int(m[4])


def cmd_same(a):
    """after a place was mended: did anything outside it change? The eye does not find a mark that is gone"""
    old, new = ([re.sub(r"\[/?(?:clr[^\]]*|aa|bld)\]", "", s) for s in Path(f).read_text(encoding="utf-8-sig").replace("\r\n", "\n").rstrip("\n").split("\n")] for f in (a.old, a.new))
    if len(old) != len(new):
        print(f"{len(old)} rows before, {len(new)} now: rows are compared by their number, so take a row away at the end only")
    gone, come = O.strayed(old, new, [box(b, "--but") for b in a.but or []], a.slack)
    for name, q in (("gone", gone), ("new", come)):
        print(f"{name}: {len(q)}" + "".join(f"\n  R{r:02d} x {x} `{t}`" for r, x, t in q[:40]) + (f"\n  and {len(q) - 40} more" if len(q) > 40 else ""))
    print("nothing changed outside the places named" if not gone and not come else "ask of each one: was that meant? What was not goes back in from the old text (`hold`, or `T table`)")


def cmd_tint(a):
    """a finished text in colour: each thing its own, no character moved"""
    import scene
    areas = []
    for n, line in enumerate(Path(a.areas).read_text(encoding="utf-8-sig").splitlines(), 1):
        if not (line := line.split("//")[0].strip()):
            continue
        m = re.fullmatch(r"(\S+)\s+((?:#[0-9a-fA-F]{3,6}\s*){1,2})(?:only=(\S+)\s*)?\|\s*(.*)", line)
        if not m:
            sys.exit(f"{a.areas} line {n}: `name #colour | dot,row dot,row ..` (two points = a box, none = everywhere; `#e40 #f90` = letter and glow; `only=二三` before the bar)")
        spots = [tuple(map(float, q.split(","))) for q in m[4].split()]
        if len(spots) == 1:
            sys.exit(f"{a.areas} line {n}: one point is no area")
        areas.append((m[1], m[2].strip(), spots, m[3] or ""))
    scene.tint(a.text, a.out, areas, a.base, not a.thin, a.over)


def cmd_sweep(a):
    """a long shallow line as a chain of groups whose height goes one way"""
    d, meta, src = load(a.dir) if a.dir else (None, {"rows": 10 ** 6}, None)
    lines, taken, out = [], {}, []
    for n, t in enumerate(a.points):
        m = re.match(r"([A-Za-z]\w*)=", t)
        lines.append((m[1] if m else f"sweep{n + 1}" if len(a.points) > 1 else "sweep", t[m.end():] if m else t))
    if a.aa:
        held_ = [box(b, "--off") for b in a.off or []]
        for r, s in enumerate(Path(a.aa).read_text(encoding="utf-8-sig").rstrip("\n").split("\n")):
            x = 0
            for c in s:
                w = E.char_width(c)
                if c.strip() and not any(p <= r <= q and i <= x + w / 2 <= j for p, q, i, j in held_):
                    taken.setdefault(r, []).append((x, x + w))
                x += w
    for name, t in lines:
        q = points(t, 0, t, found(d) if d else [])[0]
        if len(q) < 2:
            sys.exit(f"{name}: a line runs from one point to another, `x,row x,row ..`")
        k = 0
        for shallow, part in V.parts(E.smooth(q)):
            ends = f"x {part[0][0]:.0f}, R{part[0][1] / E.ROW:.1f} to x {part[-1][0]:.0f}, R{part[-1][1] / E.ROW:.1f}"
            if not shallow:
                if np.ptp(part[:, 1]) > E.ROW * .6:
                    print(f"{name}: {ends} is steeper than a slash: a `line` of the plan, or `T curve`")
                continue
            got = V.lay(part, taken, meta["rows"], a.thin)
            if got is None:
                print(f"{name}: {ends}: nothing lies there; another thing holds the place, or it is too short")
                continue
            for r, x, s in got:
                k += 1
                taken.setdefault(r, []).append((x, x + E.width(s)))
                out.append(f"put {name}_{k} {r} {x} ~1 {s}")
    print("\n".join(out))
    if a.out:
        Path(a.out).write_text("\n".join(out) + "\n", encoding="utf-8")
        print(f"first over the source: `T try --dir D --aa D/aa.txt --puts {a.out} --out D/sweep.png`")


def cmd_board(a):
    """a finished text (or several) as the board will read it: length, tags, characters that slide, its picture; one page to copy them from"""
    import scene
    for f in a.text:
        print("\n".join(scene.report(f)))
    if a.page:
        out = Path(a.page)
        if out.exists() and not a.over:
            sys.exit(f"{out} is there already: another --page, or --over")
        got = scene.page(a.text, out, a.title or Path(a.text[0]).stem)
        print(f"page: {out} ({len(got)} text{'s' * (len(got) > 1)}, a button for each; the button copies the text to the letter). A real paste on the board is still untried: say so at the hand-over")


def face_fixed(folder, f, rows, table):
    """a table with `#FIX` on every piece of the face its plan names: `T seat` knows an eye by its kanji, but jaw, nose and mouth are strokes like any other and went a dot or two aside with their neighbours"""
    d, meta, _ = load(folder)
    mine = {}
    for q in held(meta, known_face(d), d, {"put": [], "hold": [{"file": str(Path(f).resolve()), "rows": range(len(rows)), "x": None}]}, rows):
        mine.setdefault(q["row"], []).append((q["x"], q["x"] + E.width(q["text"]), q["text"]))
    out, n = [], 0
    for line in table.split("\n"):
        words = line.split(" ")
        for i, w in enumerate(words[1:], 1):
            if m := re.fullmatch(r"(-?\d+)@([^#]+)", w):
                x, t = int(m[1]), m[2].replace("␣", " ").replace("▭", "　")
                if any(x < b - 1 and a < x + E.width(t) - 1 and set(t) & set(u) for a, b, u in mine.get(int(words[0]), ())):
                    words[i] += "#FIX"
                    n += 1
        out.append(" ".join(words))
    return "\n".join(out), n


def bare_face(folder):
    """where the bare face of this frame lies, `mask[row, x]`; None without a folder, two measured eyes and a chin"""
    if not folder:
        return None
    d, meta, src = load(folder)
    return F.within(meta, known_face(d), src)


def boxed_in(folder, table, box):
    """a table with `#FIX` on everything between brow and chin, hair over the forehead too, or on all that stands in a box written as behind `hold`: `12-18 x 330-480`"""
    if box:
        if not (m := re.fullmatch(r"\s*(\d+)(?:-(\d+))?\s*x\s*(\d+)-(\d+)\s*", box)):
            sys.exit(f"--face {box}: rows and dots of the box, as behind `hold`: \"12-18 x 330-480\"; nothing = from the brow to the chin")
        r0, r1, x0, x1 = int(m[1]), int(m[2] or m[1]), int(m[3]), int(m[4])
        inside = lambda r, x: r0 <= r <= r1 and x0 <= x < x1
    else:
        _, meta, _ = load(folder)
        mask = F.within(meta, known_face(folder))
        if mask is None:
            sys.exit("--face: this frame knows no two eyes or no chin yet (`T face`): give the box, \"12-18 x 330-480\"")
        inside = lambda r, x: r < len(mask) and mask[r][max(0, int(x) - 9):max(0, int(x) + 10)].any()  # the line of the cheek itself stands on the border
    out, n = [], 0
    for line in table.split("\n"):
        words = line.split(" ")
        for i, w in enumerate(words[1:], 1):
            if (m := re.fullmatch(r"(-?\d+)@([^#]+)", w)) and inside(int(words[0]), int(m[1]) + E.width(m[2].replace("␣", " ").replace("▭", "　")) / 2):
                words[i] += "#FIX"
                n += 1
        out.append(" ".join(words))
    return "\n".join(out), n


def cmd_table(a):
    if a.face == "" and not a.dir:
        sys.exit("--face takes the eyes and the chin from --dir, or a box: --face \"12-18 x 330-480\"")
    f = Path(a.text)
    out = Path(a.out or f.with_suffix(".tab"))
    if out.exists() and not a.over:
        sys.exit(f"{out} is there already, with what you changed in it: another --out, or --over")
    rows = f.read_text(encoding="utf-8-sig").rstrip("\n").split("\n")
    text, n = face_fixed(a.dir, f, rows, Z.table(rows)) if a.dir else (Z.table(rows), None)
    if a.face is not None:
        text, more = boxed_in(a.dir, text, a.face)
        print(f"{more} pieces more in {f'the box {a.face}' if a.face else 'the face, from the brow to the chin,'} are `#FIX`")
    out.write_text(text, encoding="utf-8")
    if n is None:
        print("only the kanji of the eyes are `#FIX`: with `--dir D` jaw, nose, mouth and the small marks of the eyes are too")
    else:
        print(f"the face stays to the dot: {n} pieces of it are `#FIX`" if n else "no plan in this folder names a piece of the face that stands in this text: only the kanji of the eyes are `#FIX`")
    print(f"table: {out}\na row: `07 _ 153@＼_ h 204@|#edge`: the tone of the gap (_ white, h hair, d dense, b black, f fine), then x@glyphs#line. `#FIX` stays to the dot; `120@` is a border between tones; ` // ` begins a remark")


def cmd_seat(a):
    """every stroke of a table (or of a finished text) on the master's step under the stroke above it, all rows at once"""
    f = Path(a.table or a.text)
    text = f.read_text(encoding="utf-8-sig")
    was = text.rstrip("\n").split("\n") if a.text else None
    if a.text:
        text = Z.table(was)
        if a.dir:
            text = face_fixed(a.dir, f, was, text)[0]
    out = Path(a.out)
    if out.exists() and not a.over:
        sys.exit(f"{out} is there already: another --out keeps the round before")
    only = None
    if a.rows:
        try:
            only = {r for q in a.rows.split(",") for r in range(int(q.split("-")[0]), int(q.split("-")[-1]) + 1)}
        except ValueError:
            sys.exit(f"--rows {a.rows}: the rows that may move, `18-21` or `4,18-21`")
    try:
        before = Z.Seat(Z.read(text)).text()
        rows, notes = Z.seat(text, hold=a.hold, tries=a.tries, only=only, face=bare_face(a.dir))
        if only is not None and was:
            rows = [new if r in only else old for r, (new, old) in enumerate(zip(rows + [""] * len(was), was))]
    except ValueError as e:
        sys.exit(str(e))
    out.write_text("\n".join(rows) + "\n", encoding="utf-8")
    E.draw(rows, 1).save(out.with_suffix(".alone.png"))
    print(f"strokes on the master's step to the dot: {Z.on_step(before)} -> {Z.on_step(rows)} of 100 (the master's 67-92)")
    if how := H.share("JOINT", len(Z.loose(rows)), len(rows)):  # a picture with 92 on step was sent back as untidy for these
        print(f"strokes that miss the one above by three dots and more: {how}")
    print("\n".join(with_dots(rows)) or "too few white gaps to count their width dots")
    print("\n".join(H.ordered(sorted(notes, key=lambda s: Z.passing(s) if s.startswith("[JOINT]") else (False, 0)) + W.text(rows))) or "no joint is off by three dots and more")
    print(f"text: {out}\nopen: {out.with_suffix('.alone.png')} (real size)")
    if a.dir:
        d, meta, src = load(a.dir)
        O.compare(crop(d, meta, src, 0, meta["rows"] - 1, 0, meta["cols"], 1), (before + [""] * meta["rows"])[:meta["rows"]], (rows + [""] * meta["rows"])[:meta["rows"]], meta["cols"], meta["rows"]).save(out.with_suffix(".change.png"))
        print(f"open: {out.with_suffix('.change.png')} (source | as the table says | seated). Then every edge at five times (`T look --aa`): where does the stroke leave its row, where does the next one enter?")


def cmd_corner(a):
    """Groups of the master's that do the work of all strokes that meet in a place"""
    if Path(a.out).suffix.lower() not in (".png", ".jpg", ".webp"):
        sys.exit(f"--out is a picture, the candidates over the source: {Path(a.out).stem}.png")
    d, meta, src = load(a.dir)
    strokes = [[tuple(q) for q in points(t, 0, t)[0]] for t in a.strokes.split(";") if t.strip()]
    every = [q for s in strokes for q in s]
    if max(y for _, y in every) > meta["rows"] * E.ROW:
        sys.exit(f"a stroke lies below the picture ({meta['rows']} rows): the second number is the row with its fraction, `154,9.7`, not dots")
    if not every or max(x for x, _ in every) < 0 or min(x for x, _ in every) > meta["cols"] or max(y for _, y in every) < 0:
        sys.exit("--strokes wants strokes inside the canvas: `x,row x,row; x,row x,row`")
    r0, r1 = max(0, int(min(y for _, y in every) // E.ROW)), int((max(y for _, y in every) - 1) // E.ROW)
    x0, x1 = int(max(0, min(x for x, _ in every) - 12)), int(min(meta["cols"], max(x for x, _ in every) + 12))
    z, sheet = a.zoom or max(4, min(10, int(SHEET / 4 / (x1 - x0)))), []
    many = max(1, int(SHEET // ((x1 - x0) * z + 8)))
    for r in range(r0, r1 + 1):
        found = C2.fit(strokes, r, keep=a.keep)
        if not found:
            continue
        print(f"R{r:02d}", "  ".join(f"{t} x={x} ({c:.1f}, {w} works)" for c, t, x, w, n in found))
        base = crop(d, meta, src, r, r, x0, x1, z)
        way = Image.blend(base, Image.new("RGB", base.size, "white"), .4)
        q = ImageDraw.Draw(way)
        for s in strokes:
            q.line([((x - x0) * z, (y - r * E.ROW) * z) for x, y in s], fill=(0, 140, 0), width=2)
        row = [way]
        for k, (c, t, x, w, n) in enumerate(found):
            ink = Image.new("L", ((x1 - x0), E.ROW), 255)
            ink.paste(E.draw([t], 1).convert("L").crop((0, 0, E.width(t), E.ROW)), (x - x0, 0))
            big = Image.blend(base, Image.new("RGB", base.size, "white"), .6)
            big.paste((0, 0, 210), (0, 0), ink.resize(base.size, Image.NEAREST).point(lambda v: 255 - v))
            cell = Image.new("RGB", (base.width, base.height + 14), "white")
            cell.paste(big, (0, 14))
            ImageDraw.Draw(cell).text((2, 0), f"{k + 1}  x={x}", fill=(0, 0, 200), font=SMALL)
            row.append(cell)
        sheet += [side(row[k:k + many]) for k in range(0, len(row), many)]
    if not sheet:
        sys.exit("no stroke long enough in any row: give `x,row x,row; x,row x,row`")
    out = Image.new("RGB", (max(i.width for i in sheet), sum(i.height + 8 for i in sheet)), "white")
    y = 0
    for i in sheet:
        out.paste(i, (0, y))
        y += i.height + 8
    out.save(a.out)
    print("open:", a.out, "(green = your strokes over the source, then the master's groups in the order above)")


def cmd_joints(a):
    """every joint, fork and sharp turn of the plan with those of the master's groups that lie on all its strokes at once"""
    d, meta, src = load(a.dir)
    plan = read_plan(a.plan or d / "plan.txt", found(d))
    one = beyond(ground(d, src).resize((meta["cols"], meta["rows"] * E.ROW), Image.LANCZOS), meta)
    ready, _ = ways(plan, E.edges(one), [])
    taken = []
    for p in plan["put"]:
        x = p["x"]
        for k, (dx, t) in enumerate([(0, p["text"]), *p["more"]]):
            x += dx
            taken.append((p["row"] + k, x, x + E.width(t)))
    r0, r1 = pair(a.rows, 0, meta["rows"] - 1, one=True)
    x0, x1 = pair(a.x, 0, meta["cols"])
    spots = [s for s in C2.places([(ln["name"], path) for ln, _, path, _ in ready], taken, meta["rows"]) if r0 <= s[0] <= r1 and s[2] >= x0 and s[1] <= x1]
    z, cells = 3, []
    for n, (r, u, v, names, cut) in enumerate(spots):
        hits = C2.fit(cut, r, keep=a.keep + 6)
        plain = len(cut) == 1 or not hits or hits[0][1].strip("_,､") in E.STEEP  # one stroke: the engine writes that by itself
        hits = [h for h in hits if h[1].strip("_,､") not in E.STEEP][:a.keep]
        if plain or not hits:
            continue
        print(f"J{n} R{r:02d} x {u:.0f} {' + '.join(names)}: " + "  ".join(f"{t} x={x}" for _, t, x, *_ in hits))
        a0, a1 = int(max(0, u - 45)), int(min(meta["cols"], v + 45))
        base = crop(d, meta, src, max(0, r - 1), min(meta["rows"] - 1, r + 1), a0, a1, z)
        top = max(0, r - 1) * E.ROW
        lines = Image.blend(base, Image.new("RGB", base.size, "white"), .45)
        q = ImageDraw.Draw(lines)
        for name, path in ((ln["name"], path) for ln, _, path, _ in ready):
            if name in names:
                q.line([((x - a0) * z, (y - top) * z) for x, y in path], fill=(0, 140, 0), width=2)
        row = [lines]
        for k, (c, t, x, w, m) in enumerate(hits):
            pic = Image.blend(base, Image.new("RGB", base.size, "white"), .65)
            ink = E.draw([t], 1).convert("L").crop((0, 0, E.width(t), E.ROW))
            pic.paste((0, 0, 210), ((x - a0) * z, r * E.ROW * z - top * z), ink.resize((ink.width * z, ink.height * z), Image.NEAREST).point(lambda v: 255 - v))
            ImageDraw.Draw(pic).text((2, 1), f"{k + 1}", fill=(0, 0, 200), font=SMALL)
            row.append(pic)
        cell = side(row)
        named = Image.new("RGB", (cell.width, cell.height + 16), "white")
        named.paste(cell, (0, 16))
        ImageDraw.Draw(named).text((2, 1), f"J{n}  R{r:02d} x {u:.0f}  {' + '.join(names)}", fill=(0, 0, 0), font=SMALL)
        cells.append(named)
    if not cells:
        sys.exit("no joint there (only where `line`s meet each other; what is written with `put` has its joints in it: `corner`, `find`)")
    out = Image.new("RGB", (max(c.width for c in cells), sum(c.height + 6 for c in cells)), "white")
    y = 0
    for c in cells:
        out.paste(c, (0, y))
        y += c.height + 6
    out.save(a.out)
    print("open:", a.out, "(green = your lines, blue = the master's groups on them, in the order above). Take one only when it draws both edges as they are in the source: `put j3 12 214 ~1 √￣＼`, and end the lines before it")


def settled(q, least=3.0):
    """a shallow line that dips over the border of its row by less than three dots stays in the row: cut there, one arch falls into three"""
    q, rows = q.copy(), np.floor(q[:, 1] / E.ROW).astype(int)
    for r in set(rows.tolist()):
        out = rows != r
        if (rows == r).sum() > .5 * len(q) and np.abs(q[out, 1] - np.clip(q[out, 1], r * E.ROW, (r + 1) * E.ROW)).max(initial=0) < least:
            q[:, 1] = np.clip(q[:, 1], r * E.ROW + .01, (r + 1) * E.ROW - .01)
    return q


def cmd_flat(a):
    """what lies on a nearly level stretch: first the groups that finished works have as a whole, then what the engine puts together"""
    if a.like:
        t = unmangled([a.like])[0]
        print(f"`{t}` {L.stands(t)}")
        print(f"`{t}` ({E.width(t)} dots); at its height and slope finished works have: {L.said(L.instead(t)) or 'nothing in one piece. Two groups end to end, or a `line`'}")
        return
    got = points(a.points, 0, a.points)[0] if a.points else []
    if len(got) < 2:
        sys.exit("a flat line runs from one point to another: `flat \"100,4.2 180,4.8\"`; or `flat --like` and a group: what do finished works write there?")
    q = E.smooth(got)
    wide, high = abs(q[-1, 0] - q[0, 0]), abs(q[-1, 1] - q[0, 1]) / E.ROW
    if high > .9 and wide / high < 19:
        sys.exit(f"it moves {wide / high:.0f} dots a row: that is no flat line. Write it as a `line`; marks with this step: {W.for_slope(round((q[-1, 0] - q[0, 0]) / (q[-1, 1] - q[0, 1]) * E.ROW))}")
    above, puts = "", []
    E.on_white(getattr(a, "bare", False))
    for r, part in E.portions(settled(q)):
        x0, x1 = int(part[:, 0].min()), int(part[:, 0].max())
        level = L.smooth(inner := sorted((x, y - r * E.ROW) for x, y in part)) if x1 - x0 > 11 else None
        whole = L.long_ones(level, x1 - x0 + 1) + L.fitting(level, x1 - x0 + 1, 5) if x1 - x0 > 11 else []
        print(f"R{r:02d} x {x0}-{x1} ({x1 - x0 + 1} dots)")
        for _, t, ink, diary, master in whole:
            x = max(0, round((x0 + x1 - ink - L.shape(t)[2]) / 2))
            print(f"    `{t}`{L.counted(t)} x={x} ({E.width(t)} dots; {diary} works of the diary, {master} of the master{'; two lines thick on white' if E.WHITE.on and re.search('[=ﾆ]', t) else ''})")
            puts.append(f"= {len(puts) + 1}\nput flat{len(puts) + 1} {r} {x} ~0 {t}")
        one = E.level(np.array([y - r * E.ROW for _, y in part]))
        if one is not None and x1 - x0 + 1 >= E.LONG_LEVEL and not any(len(set(t)) == 1 for _, t, *_ in whole):
            print(f"    level: one mark over and over, `{ {h: c for c, h in E.LEVEL.items()}[one] }`; finished works lay such a line at the top, the middle or the floor of the row")
        elif not whole and x1 - x0 > 30:
            cut = L.two(inner)
            print("    no group of finished works lies on the whole of it: " + (f"two end to end, `{cut[0][0]}` x={cut[0][1]} and `{cut[1][0]}` x={cut[1][1]}" if cut else "two groups end to end, cut where it bends") + "; or it is a `line` of several rows")
        found = E.flat_pieces(part)
        found.sort(key=lambda v: "＼_" in v[0] and "＼_" in above)  # one over the other is a stair (face.md 6)
        above = found[0][0] if found else ""
        print(f"    put together by the engine{'' if E.WHITE.on else ', `ｈ iト ｡` only beside a tone (without tone: `--bare`)'}: " + " | ".join(f"{t} x={x} ({c:.1f})" for t, x, c in found[:5]))
    E.on_white(False)
    if a.out and puts:
        Path(a.out).write_text("\n".join(puts) + "\n", encoding="utf-8")
        print(f"on the source: `T try --dir D --aa D/aa.txt --puts {a.out} --out D/flat.png`")


def cmd_curve(a):
    """a round line before any mark: its angle row by row, how much it turns, then the marks whose own stroke turns with it"""
    d, meta, src = load(a.dir)
    got = points(a.points, 0, a.points, found(d))[0]
    if len(got) < 3:
        sys.exit("a curve wants three points and more, read off the line drawing at ten times where it bends: `curve --dir D \"108,33.8 119,35 136,36 154,36.8\"`")
    q, rest = bend.falling(bend.path([(x, y / E.ROW) for x, y in got]))
    line, low = bend.rows(q), bend.flats(q)
    if not line:
        sys.exit("this line stays inside one row: `T flat` has the pieces for it")
    said, back = bend.shape(line)
    print("angles from level: under 90 it falls to the right (`＼` 45), 90 stands, over 90 to the left (`／` 135)")
    print(f"1  the line: {said}" + (f". In {', '.join(f'R{r:02d}' for r in back)} it begins to turn THE OTHER WAY: is that one line? A waist that runs into a hip does it. Otherwise two part there (the outer side of a breast runs on into its underside, the side of the waist begins under it): then read each by itself, both from that place" if back else ""))
    for p in rest:
        print(f"   x {p[0, 0]:.0f}, R{p[0, 1] / E.ROW:.1f} to x {p[-1, 0]:.0f}, R{p[-1, 1] / E.ROW:.1f} is not in it: there the line goes up again. By itself: `{'T flat' if np.ptp(p[:, 1]) < E.ROW else 'T curve --dir ' + a.dir} \"{' '.join(f'{x:.0f},{y / E.ROW:.2f}' for x, y in p[np.linspace(0, len(p) - 1, 5).astype(int)])}\"`")
    if low:
        for k, j in low:
            pts = " ".join(f"{q[i, 0]:.0f},{q[i, 1] / E.ROW:.2f}" for i in np.linspace(k, j, 5).astype(int))
            ends = [90 - abs(90 - v) if v <= 90 else -(180 - v) for v in bend.angles(q)[[k, j]]]
            print(f"   x {q[k, 0]:.0f} to {q[j, 0]:.0f} lies nearer to level ({ends[0]:+.0f} to {ends[1]:+.0f} degrees, + = falls to the right) than any single mark: one flat piece for the whole of it, `T flat \"{pts}\" --bare`; the marks below are for the rest")
    can, own = bend.marks(q, a.solid, a.bare), bend.draw(q, a.solid, a.bare)
    print("2  row by row, and the marks whose own stroke comes in and goes out like that (x, dots beside the line):")
    for w in line:
        best = {}
        for v, x, m, g in can.get(w["row"], []):
            best.setdefault(m, f"`{m}` x {x} ({g['far']:.0f}{', dotted' if m in bend.DOTS else ''}{', its other leg wants a line too' if m in bend.TWO else ''})")
        print(f"   R{w['row']:02d}  x {w['from']:.0f} -> {w['to']:.0f}  {w['enter']:.0f}° -> {w['leave']:.0f}°, turns {w['leave'] - w['enter']:+.0f}   " + ("  ".join(list(best.values())[:5]) or "no single mark lies here"))
    print("3  one way through them, each mark on the line and the drawn line turning with it (compare with yours, change one mark at a time):")
    print("  " + "\n  ".join(f"put {a.name}{r} {r} {x} ~0 {m}" for r, x, m, _ in own))
    ink = None
    if a.aa:
        ink = Path(a.aa).read_text(encoding="utf-8-sig").rstrip("\n").split("\n")
        had, bad = bend.drawn(q, ink), bend.stiff(q, bend.drawn(q, ink))
        print("4  what stands there now: " + "; ".join(f"R{r:02d} `{m}` " + " -> ".join(dict.fromkeys(f"{v:.0f}°" for v in g["own"])) + f", {g['far']:.0f} beside it" for r, _, m, g in had))
        for r0, r1, m, v in bad:
            print(f"[BEND] R{r0:02d}-{r1:02d} `{m}` keeps one angle while the line turns by {v:.0f} degrees: the roundness is gone there")
    if a.out:
        show_curve(d, meta, src, q, line, own, ink, a.name, a.out)
        print(f"open: {a.out} (the line on the source with its angles | the line alone: is that the roundness of the form? | the marks on it | the marks alone at real size" + (" | what stands there now)" if ink else ")"))


def show_curve(d, meta, src, q, line, own, ink, name, out):
    r0, r1 = max(0, line[0]["row"] - 1), min(meta["rows"] - 1, line[-1]["row"] + 1)
    x0, x1 = max(0, int(q[:, 0].min()) - 34), min(meta["cols"], int(q[:, 0].max()) + 34)
    z = max(3, min(9, int(1700 / (3.4 * (x1 - x0)))))
    base = crop(d, meta, src, r0, r1, x0, x1, z)
    alone, face = Image.new("RGB", base.size, "white"), ImageFont.load_default(15)
    at = [((x - x0) * z, (y - r0 * E.ROW) * z) for x, y in q]
    page = Image.blend(base, alone, .45)
    for im in (page, alone):
        pen = ImageDraw.Draw(im)
        pen.line(at, fill=(215, 0, 0), width=max(2, z // 2))
        for w in line:
            k = int(np.argmin(np.abs(q[:, 1] - (w["row"] + .5) * E.ROW)))
            pen.text((at[k][0] + 12, at[k][1] - 9), f"R{w['row']} {w['enter']:.0f}-{w['leave']:.0f}", fill=(0, 60, 190), font=face)
    rows = [""] * meta["rows"]
    for r, x, m, _ in own:
        rows[r] = next(b for n in range(4) if (b := E.blanks(x + n)) is not None) + m
    tiles = [page, alone, red_on(base, rows, r0, r1, x0, x1, z), E.draw(rows, 1, x1 + 1).crop((x0, r0 * E.ROW, x1, (r1 + 1) * E.ROW)).convert("RGB")]
    if ink:
        tiles.append(red_on(base, (ink + [""] * meta["rows"])[:meta["rows"]], r0, r1, x0, x1, z))
    sheet = Image.new("RGB", (sum(t.width for t in tiles) + 10 * (len(tiles) - 1), max(t.height for t in tiles)), "white")
    x = 0
    for t in tiles:
        sheet.paste(t, (x, 0))
        x += t.width + 10
    sheet.save(out)


HIDDEN = "\ue000"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("eyes", help="first with boxes: both eyes large, with a ruler; then with what you read there: the turn, size and height at which they fit the rows")
    c.add_argument("--image", help="needed in the first call only")
    c.add_argument("--lineart", help="the fitted line drawing (`T drawing`): shown under the colour picture with the same ruler; the lash is read off it")
    c.add_argument("--mood", help="who this is and what the eyes show of it, in one sentence")
    for n in "lr":
        c.add_argument(f"--box-{n}", help="x0,y0,x1,y1 round this eye, pixels of the source")
        c.add_argument(f"--is-{n}", help="what kind of eye this is: open=.. corner=.. gaze=.. lean=.. lash=.. under=.. iris=.. shine=.. rows=.. job=.. => why")
        c.add_argument(f"--lash-{n}", help="the dark lash, left to right, its upper and lower edge: x,top,bottom x,top,bottom ...")
        c.add_argument(f"--iris-{n}", help="outline of the iris from the upper left round the floor to the upper right: x,y x,y ...")
    c.add_argument("--lines", type=int, choices=(1, 2, 3, 4), help="rows for one eye; without it as answered with rows=, else 2")
    c.add_argument("--scales", help="smallest,largest")
    c.add_argument("--turns", help="degrees clockwise, e.g. 0,4.5; without it: unturned, and the smallest turns that bring the eyes level or whole rows apart")
    c.add_argument("--move", type=int, metavar="N", help="with --save: place N again, 4 and 2 dots higher and lower; the new places get numbers of their own")
    c.add_argument("--also", help="more points of the source, to see on which rows they fall: \"mouth=x,y chin=x,y\"")
    c.add_argument("--save", help="the file all calls of eyes share; without it eyes.json beside --out")
    c.add_argument("--out")
    c.set_defaults(f=cmd_eyes)
    c = sub.add_parser("eyeparts", help="after frame: angles of lid and iris place by place, with the single glyphs that lie there")
    c.add_argument("--dir", required=True)
    c.add_argument("--all", action="store_true", help="every glyph that reaches the place")
    c.set_defaults(f=cmd_eyeparts)
    c = sub.add_parser("lash", help="angle, height and outer points of every glyph of an eye string")
    c.add_argument("text", nargs="*")
    c.add_argument("--dir", help="also the distance from the lid of this canvas")
    c.set_defaults(f=cmd_lash)
    c = sub.add_parser("drawing")
    c.add_argument("--image", required=True, help="the picture")
    c.add_argument("--lineart", help="the line drawing an image tool made of it")
    c.add_argument("--own", action="store_true", help="instead of --lineart, when no image tool answers: the outlines the picture itself has")
    c.add_argument("--save", required=True, help="the drawing, fitted: this one goes to `frame --lineart`")
    c.add_argument("--out", required=True, help="the drawing in blue on the pale picture")
    c.set_defaults(f=cmd_drawing)
    c = sub.add_parser("frame")
    c.add_argument("--eyes", help="the file `eyes` saved: size, turn and height come from there")
    c.add_argument("--take", type=int)
    c.add_argument("--down", type=int, default=0, help="rows to move down, with --eyes")
    c.add_argument("--turn", type=float, default=0, help="degrees clockwise")
    c.add_argument("--image")
    c.add_argument("--lineart", help="a clean line drawing of the same picture, the same to the pixel: the lines are taken from it, the colours from the picture")
    c.add_argument("--scale", type=float, help="dots per pixel of the source")
    c.add_argument("--x", type=float, default=0, help="dots from the left edge of the canvas to the picture (may be negative)")
    c.add_argument("--y", type=float, default=0)
    c.add_argument("--cols", type=int)
    c.add_argument("--rows", type=int)
    c.add_argument("--dir", required=True)
    c.add_argument("--scene", action="store_true", help="the picture is a place (scene.md): only canvas and ruler, no line drawing, no eyes, no found lines")
    c.set_defaults(f=cmd_frame)
    c = sub.add_parser("look")
    c.add_argument("--dir", required=True)
    c.add_argument("--rows")
    c.add_argument("--x")
    c.add_argument("--zoom", type=float, default=0, help="nothing = as large as one sheet allows")
    c.add_argument("--aa", "--text", dest="aa", help="a finished text: shown over the source and alone")
    c.add_argument("--lines", action="store_true", help="also the found lines with their numbers")
    c.add_argument("--out", required=True)
    c.add_argument("--colour", action="store_true", help="over the colour picture instead of the line drawing: for tones, never for lines")
    c.set_defaults(f=cmd_look)
    c = sub.add_parser("cross", help="where every line of the source crosses each row, at head, middle and foot: numbers for strokes that are set by hand")
    c.add_argument("--dir", required=True)
    c.add_argument("--rows")
    c.add_argument("--x")
    c.add_argument("--colour", action="store_true", help="read the colour picture instead of the line drawing")
    c.set_defaults(f=cmd_cross)
    c = sub.add_parser("try")
    c.add_argument("--dir", required=True)
    c.add_argument("--aa", "--text", dest="aa", help="the finished text of the last round, when there is one")
    c.add_argument("--puts", required=True, help="a file with the `put` lines of the place as in the plan: they are laid over the source, large. Several candidates: `= name` above each")
    c.add_argument("--rows")
    c.add_argument("--x")
    c.add_argument("--zoom", type=float, default=0, help="nothing = as large as one sheet allows")
    c.add_argument("--out", required=True)
    c.add_argument("--colour", action="store_true", help="over the colour picture instead of the line drawing: for tones, never for lines")
    c.set_defaults(f=cmd_try)
    c = sub.add_parser("make")
    c.add_argument("--dir", required=True)
    c.add_argument("--plan")
    c.add_argument("--out")
    c.add_argument("--like", help="another text than the one of the round before: what need not change stays as it is there")
    c.add_argument("--fresh", action="store_true", help="look at no round before: every line is chosen anew")
    c.add_argument("--pale", action="store_true", help="white or very light hair")
    c.add_argument("--bare", action="store_true", help="lines only: the tones and areas of the plan stay blank")
    c.add_argument("--numbers", action="store_true", help="also print how the text compares with the counts of the master's works; never draw towards these")
    c.set_defaults(f=cmd_make)
    c = sub.add_parser("tone", help="the tones of the plan into the finished line-art")
    c.add_argument("--dir", required=True)
    c.add_argument("--text", "--aa", dest="text", required=True, help="the finished line-art, D/white.txt")
    c.add_argument("--plan")
    c.add_argument("--out", required=True)
    c.set_defaults(f=cmd_tone)
    c = sub.add_parser("steps", help="what is there and what is still open")
    c.add_argument("--dir", required=True)
    c.set_defaults(f=cmd_steps)
    c = sub.add_parser("mouth", help="after the jaw: where the mouth belongs in the drawn face, and the pairs that lie on its corners, laid into it")
    c.add_argument("--dir", required=True)
    c.add_argument("--plan", help="another plan than D/plan.txt")
    c.add_argument("--marks", action="append", help="the marks you chose for an open mouth, to be joined and laid on its edge: \"15 ┐ ⏎ ／ ﾉ ⏎ ー\" (first row, marks from left to right, ⏎ = next row); several times to compare")
    c.add_argument("--most", type=int, default=6, help="how many pairs")
    c.add_argument("--out")
    c.set_defaults(f=cmd_mouth)
    c = sub.add_parser("faces", help="finished faces of the diary whose eyes stand like these, row by row")
    c.add_argument("--dir", required=True)
    c.add_argument("--rows", help="first,last row under the lower eye row (1,5); above: --rows=-3,-1")
    c.add_argument("--out")
    c.set_defaults(f=cmd_faces)
    c = sub.add_parser("forms", help="how the diary closes a chin, ends a lock, turns a bust, closes a finger: jaw | hair ends | hair crown | bust | hand")
    c.add_argument("words", nargs="+")
    c.add_argument("--out")
    c.set_defaults(f=cmd_forms)
    c = sub.add_parser("map")
    c.add_argument("--dir", required=True)
    c.add_argument("--bare", action="store_true", help="the marks of the round without tone")
    c.add_argument("--plan")
    c.add_argument("--rows")
    c.add_argument("--x")
    c.add_argument("--zoom", type=float, default=0, help="nothing = as large as one sheet allows")
    c.add_argument("--out", required=True)
    c.add_argument("--colour", action="store_true", help="over the colour picture instead of the line drawing: for tones, never for lines")
    c.set_defaults(f=cmd_map)
    c = sub.add_parser("cells", help="x of every piece in some rows of a text, to set the next piece to the dot")
    c.add_argument("--aa", "--text", dest="aa", required=True)
    c.add_argument("--rows", required=True, help="12 or 12,18")
    c.add_argument("--x", help="only between two places: 120,260")
    c.set_defaults(f=cmd_cells)
    c = sub.add_parser("face", help="eyes, nose, mouth, chin and jaw: proportions of the source, their places here, the marks that lie there")
    c.add_argument("--dir", required=True)
    for n in ("nose", "mouth", "chin"):
        c.add_argument(f"--{n}", help="x,row in the source, off the ruler of `look`" + ("; the mouth by its two corners, an open one by 8-14 points once round its opening: \"x,row x,row ...\"" if n == "mouth" else ""))
    c.add_argument("--jaw", help="both sides from beside the eye down: \"x,row x,row .. | x,row x,row ..\"; `-` for a side that is not seen, h behind a row for a hidden point: 222,15.4h")
    c.add_argument("--under", help="the line under the chin, left to right, when the cheeks do not meet in a point: a head seen from below, a nearly level chin")
    c.add_argument("--plan", help="compare the nose, mouth, jaw of this plan")
    c.add_argument("--aa", "--text", dest="aa", help="show this text beside the source")
    c.add_argument("--out")
    c.set_defaults(f=cmd_face)
    c = sub.add_parser("left", help="long lines of the source that nobody drew")
    c.add_argument("--dir", required=True)
    c.add_argument("--plan")
    c.add_argument("--aa", "--text", dest="aa", help="a finished text: lines that none of its strokes follows")
    c.add_argument("--rows")
    c.add_argument("--x")
    c.add_argument("--out", required=True)
    c.set_defaults(f=cmd_left)
    c = sub.add_parser("size", help="width of pieces in dots, and where their ink begins and ends")
    c.add_argument("text", nargs="*")
    c.set_defaults(f=cmd_size)
    c = sub.add_parser("ink", help="where the ink of characters runs inside their cell: points x,y in dots, y from the top of the row")
    c.add_argument("chars", nargs="*", help="nothing = all the master's characters for edges, by what they do")
    c.add_argument("--out", help="also a sheet")
    c.set_defaults(f=cmd_ink)
    c = sub.add_parser("widths", help="can a gap of so many dots be written without a width dot? `widths 19 85`; with a tone, `widths hair 17`: does it come out without a leftover; without a number the whole list")
    c.add_argument("what", nargs="*", help="widths in dots, and a tone: " + " ".join(TONES))
    c.set_defaults(f=cmd_widths)
    c = sub.add_parser("colour")
    c.add_argument("--dir", required=True)
    c.add_argument("points", help='"x,row x,row"')
    c.add_argument("--w", type=float, default=8, help="width of the patch in dots (blush: 30)")
    c.add_argument("--h", type=float, default=8, help="height of the patch in dots (blush: 14)")
    c.set_defaults(f=cmd_colour)
    c = sub.add_parser("find")
    c.add_argument("words", nargs="+", help="the thing first, then pose, direction, material: hand holding cup")
    c.add_argument("--size", help="dots,rows of the thing in your picture")
    c.add_argument("--n", type=int, default=6)
    c.add_argument("--dir", help="not needed here, taken so that all commands read alike")
    c.add_argument("--text", type=int, default=2, help="print the text of the first so many pieces")
    c.set_defaults(f=cmd_find)
    c.add_argument("--out", help="nothing = find.png in the folder for temporary files")

    c = sub.add_parser("tidy")
    c.add_argument("--text", "--aa", dest="text", required=True)
    c.add_argument("--out")
    c.set_defaults(f=cmd_tidy)

    c = sub.add_parser("check", help="faults that can be seen in a finished text alone: characters that slide, stairs, fences, thrown curves, uneven lines, loud width dots")
    c.add_argument("--text", "--aa", dest="text", required=True)
    c.add_argument("--toned", action="store_true", help="it has its tones: what vanishes among them is not said")
    c.add_argument("--dir", help="folder of the framed picture: its found lines beside the text, `[BEND]`")
    c.set_defaults(f=cmd_check)

    c = sub.add_parser("board", help="before a text is pasted somewhere: is it short enough for one post, are its colour tags closed, what does it look like there; --page = one HTML page with its picture and a button that copies it")
    c.add_argument("--text", nargs="+", required=True)
    c.add_argument("--page", help="the HTML file")
    c.add_argument("--title")
    c.add_argument("--over", action="store_true")
    c.set_defaults(f=cmd_board)
    c = sub.add_parser("plain", help="only when the user asks for it: a finished text without thin Unicode blanks, written with the two ordinary ones and a few dots; strokes that run on into each other stay together")
    c.add_argument("--text", "--aa", dest="text", required=True)
    c.add_argument("--out", help="nothing = NAME.plain.txt beside it")
    c.add_argument("--calm", action="append", metavar="BOX", help="as few dots as can be in here, a face or a hand: \"12-18 x 330-480\"; may be given several times")
    c.add_argument("--seconds", type=float, default=25, help="how long whole columns are tried in other places; four starts run beside each other")
    c.add_argument("--over", action="store_true")
    c.set_defaults(f=cmd_plain)

    c = sub.add_parser("same", help="after a place was mended: which strokes outside it are gone or new?")
    c.add_argument("--old", required=True)
    c.add_argument("--new", required=True)
    c.add_argument("--but", action="append", metavar="BOX", help="the place that was to change: \"14-44 x 540-1270\"; may be given several times")
    c.add_argument("--slack", type=int, default=3, help="a stroke moved by so many dots is the same one")
    c.set_defaults(f=cmd_same)

    c = sub.add_parser("tint", help="a finished text in colour, a colour for each thing, no character changed")
    c.add_argument("--text", "--aa", dest="text", required=True)
    c.add_argument("--areas", required=True, help="a file, one thing a line, later ones win: `cape #a70 | 100,3 200,4 180,20` (dot,row; two points = a box, none = everywhere); `#e40 #f90` = letter and glow; `only=二三` before the bar = these characters alone; `//` begins a comment")
    c.add_argument("--base", default="#ccc", help="the colour of all the rest")
    c.add_argument("--out", required=True, help="name without ending: NAME.txt and its picture")
    c.add_argument("--thin", action="store_true", help="without bold")
    c.add_argument("--over", action="store_true")
    c.set_defaults(f=cmd_tint)

    c = sub.add_parser("sweep", help="long shallow lines (train, cape, blown hair, water): chains of groups whose height only climbs or only falls, as `put`s for the plan")
    c.add_argument("points", nargs="+", help="one line each, \"x,row x,row ..\" or \"name=x,row ..\"; laid in this order, a later one goes round the earlier")
    c.add_argument("--dir", help="then `@12` (a found line) can stand among the points")
    c.add_argument("--aa", help="a text whose strokes keep their places")
    c.add_argument("--off", action="append", metavar="BOX", help="but not these, they are to be replaced: \"14-30 x 540-900\"")
    c.add_argument("--thin", action="store_true", help="the text may hold thin Unicode blanks (a scene): any gap")
    c.add_argument("--out", help="a file of them for `try --puts`")
    c.set_defaults(f=cmd_sweep)

    c = sub.add_parser("table", help="a finished text as a table of places, one line a row, to mend edges by hand and seat it again")
    c.add_argument("--text", "--aa", dest="text", required=True)
    c.add_argument("--out")
    c.add_argument("--dir", help="folder of the framed picture: the pieces of the face its plan names get `#FIX`")
    c.add_argument("--face", nargs="?", const="", metavar="BOX", help="with --dir: everything between brow and chin gets `#FIX`, the hair over the forehead too; or all in a box, \"12-18 x 330-480\"")
    c.add_argument("--over", action="store_true")
    c.set_defaults(f=cmd_table)

    c = sub.add_parser("seat", help="every stroke on the master's step under the stroke above, all rows at once, different marks too; names the breaks that are left")
    g = c.add_mutually_exclusive_group(required=True)
    g.add_argument("--table")
    g.add_argument("--text", "--aa", dest="text")
    c.add_argument("--out", required=True)
    c.add_argument("--dir", help="folder of the framed picture: source | before | after")
    c.add_argument("--hold", type=int, help="places chosen by hand: no mark leaves its place in the table by more than so many dots (3 or 4; 0 = write the table as a text, just as it stands)")
    c.add_argument("--rows", help="only these rows may move, `18-21` or `4,18-21`: after a repair, everything else stays to the dot")
    c.add_argument("--over", action="store_true")
    c.add_argument("--tries", type=int, default=6, help="how often the places are shaken loose and laid again, the best stays (2 seconds each; 0 = the first that holds)")
    c.set_defaults(f=cmd_seat)

    c = sub.add_parser("show")
    c.add_argument("work", nargs="?", help="a work, such as O13, or the number of one of the diary, 467 (`#467` in the text); nothing = the list of works and what is in them")
    c.add_argument("--alone", action="store_true", help="the text only, at real size")
    c.add_argument("--out", help="nothing = show.png in the folder for temporary files")
    c.set_defaults(f=cmd_show)

    c = sub.add_parser("corner", help="where lines meet, turn or end: the master's groups of characters that lie on all strokes of the place at once")
    c.add_argument("--dir", required=True)
    c.add_argument("--strokes", required=True, help="the strokes as you read them, `x,row x,row; x,row x,row` (rows with fraction)")
    c.add_argument("--out", required=True)
    c.add_argument("--keep", type=int, default=8)
    c.add_argument("--zoom", type=int, default=0)
    c.set_defaults(f=cmd_corner)
    c = sub.add_parser("joints", help="all joints, forks and sharp turns of the plan, each with the master's groups that fit it")
    c.add_argument("--dir", required=True)
    c.add_argument("--plan")
    c.add_argument("--rows", help="a,b")
    c.add_argument("--x", help="a,b")
    c.add_argument("--keep", type=int, default=5)
    c.add_argument("--out", required=True)
    c.set_defaults(f=cmd_joints)
    c = sub.add_parser("curve", help="a round line (breast, hip, calf, shoulder, sleeve): its angle row by row and how much it turns, then the marks that turn with it")
    c.add_argument("points", help="x,row x,row ... from top to bottom, read at ten times; also @12:3-9 (a found line)")
    c.add_argument("--dir", required=True)
    c.add_argument("--name", default="curve", help="the thing: bust, hip, calfL ...")
    c.add_argument("--aa", help="a text: what stands on this line now, and where it goes straight on although the line turns")
    c.add_argument("--solid", action="store_true", help="no dotted marks")
    c.add_argument("--bare", action="store_true", help="for the round without tone: no dotted marks, and none that needs a dark gap beside it (`√ 叭 /∧`)")
    c.add_argument("--out")
    c.set_defaults(f=cmd_curve)
    c = sub.add_parser("flat", help="what lies on a nearly level stretch of a line: groups that finished works have, so that it is never spelled mark by mark")
    c.add_argument("points", nargs="?", help="x,row x,row ...")
    c.add_argument("--like", help="a group instead of points: what finished works have at its height and slope")
    c.add_argument("--bare", action="store_true", help="for the round without tone: nothing that needs a tone beside it")
    c.add_argument("--dir", help="not needed, the points say it all; taken so that the call looks like the others")
    c.add_argument("--out", help="also a file of candidates for `try --puts`")
    c.set_defaults(f=cmd_flat)
    a, rest = p.parse_known_args([re.sub(r"^-(?=[^\x00-\x7f]|[=_.,'\"`~^|/ ])", HIDDEN, v) for v in sys.argv[1:]])  # a piece that begins with `-` is no option
    shown = lambda v: v.replace(HIDDEN, "-") if isinstance(v, str) else [shown(q) for q in v] if isinstance(v, list) else v
    rest = shown(rest)
    for k, v in list(vars(a).items()):
        setattr(a, k, shown(v))
    own = {cmd_size: "text", cmd_lash: "text", cmd_ink: "chars"}.get(a.f)
    if rest and not own:  # a piece such as `-_` looks like an option
        p.error("unrecognized arguments: " + " ".join(rest))
    if a.f is cmd_lash and not a.text and not rest:
        p.error("lash wants a piece: T lash 'xf宍ﾐx､'")
    if rest:
        setattr(a, own, [*getattr(a, own), *rest])
    globals()["COLOUR"] = getattr(a, "colour", False)
    try:
        a.f(a)
    except FileNotFoundError as e:
        raise SystemExit(f"there is no file {e.filename}")
    except UnicodeDecodeError as e:
        raise SystemExit(f"a text is not saved as UTF-8 ({e.reason} at byte {e.start}): save it again as UTF-8")


if __name__ == "__main__":
    main()
