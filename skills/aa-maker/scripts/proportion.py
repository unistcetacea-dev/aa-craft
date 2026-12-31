"""Eyes, nose, mouth and chin against each other: how the source has them (0 = floor of the iris, 1 = tip of the chin), where that is on the canvas, and how far the drawing is off. And the jaw row by row: which marks lie on the line that was read."""
import itertools
import math
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import diary as D
import engine as E
import jaw as J
import mouth as MO
import watch as W
from jaw import LEFT, RIGHT
from strokes import lab

USUAL = {"nose": .29, "mouth": .57}  # where a face of the usual build has them, when the source shows none
REACH = {"nose": 8, "mouth": 5}  # dots a mark may sit from its place; for the nose the plain mark comes first
JAWS = LEFT + RIGHT + ["＞", "＜", "⌒＞", "＜⌒", "⌒)ｈ､", "|⌒", "／ｲ", "个", ".ィi｢", "＞--＜⌒", "⌒≧=≦{", "≧=≦⌒", "≧≦", "‘,＼", "‘, _)ｈ､_", "人「", "丶、", "｀丶=‐-<", "〕iト-、", "介", "__／", "〕ｈ｡,,_,,ｨf{", "≧=--＜_", ".,,_", "＞-=≦", "≧=≦--=ﾆ|", "/こ〕〔-ﾆ{", "_,,..|", "{-＜", "｀､", "く", "-く", "-＜", "＞く", "＞―＜", "＞＜", ")>＜", "＞.", ".　_／", "＿／", "＼＿", "__　＜", "ﾊ", "込,_", "￣~\"''丶--‐=''^｀"]  # the jaws of face.md 7, piece by piece
PAIRS = {a + b for t in JAWS for a, b in zip(t, t[1:])}
SINGLE = set("".join(JAWS)) | set("li")  # `|` moved by a dot
ORDER = ["left eye", "right eye", "left brow", "right brow", "jaw", "nose", "mouth"]  # one is chosen before the next is laid


def middle(text):
    ys, xs = E.ink(text)
    return (ys.min() + ys.max()) / 2, xs.min(), xs.max()


NAMED = [(k, re.compile(w)) for k, w in (("brow", "(eye)?brow|crease"), ("jaw", "jaw|chin|cheek"), ("nose", "nose"), ("mouth", "mou|lip"), ("eye", "eye|lash|iris"),
                                                ("the rest", "hair|lock|fringe|bang|strand|ear|neck|throat|collar|hand|finger|thumb|ribbon|hat|hood|horn|crown|scarf|shoulder|arm"))]


def eyes_of(meta):
    """floor of the lower iris, middle between the eyes, span from outer to outer end, and the way down the face: straight down, on a tilted head square to the line through both eyes; None without two measured eyes"""
    e = sorted(meta.get("eyes") or [], key=lambda q: q["x"][0])
    if len(e) != 2:
        return None
    if e[0].get("shut") != e[1].get("shut"):  # a wink: the closed eye is one line; the open one says how far down eyes reach
        awake = e[1] if e[0].get("shut") else e[0]
        high = awake["y"][1] - awake["y"][0]
        e = [{**q, "y": [(a := sum(p[1] for p in q["lash"]) / len(q["lash"]) - high / 2), a + high]} if q.get("shut") else q for q in e]
    feet = [((q["x"][0] + q["x"][1]) / 2, q["y"][1]) for q in e]
    out = {"floor": max(q["y"][1] for q in e), "mid": (sum(e[0]["x"]) + sum(e[1]["x"])) / 4, "span": max(p[0] for p in e[1]["lash"]) - min(p[0] for p in e[0]["lash"]),
           "tilt": abs(sum(e[0]["y"]) - sum(e[1]["y"])) / 2 > 9, "down": (0.0, 1.0)}
    out["from"] = (out["mid"], out["floor"])
    if out["tilt"]:
        dx, dy = feet[1][0] - feet[0][0], feet[1][1] - feet[0][1]
        n = math.hypot(dx, dy)
        out["down"], out["from"] = (-dy / n, dx / n), ((feet[0][0] + feet[1][0]) / 2, (feet[0][1] + feet[1][1]) / 2)
    return out


def share(eye, chin, x, y):
    """how far down the face a point lies: 0 = floor of the iris, 1 = the chin, measured along the face, not along the page"""
    h = lambda a, b: (a - eye["from"][0]) * eye["down"][0] + (b - eye["from"][1]) * eye["down"][1]
    return h(x, y) / (h(*chin) or 1)


def axis(eye, chin, y):
    """middle of the face at a height: under the middle of the eyes, on a tilted head on the way from there to the tip"""
    if not eye["tilt"] or not chin:
        return eye["mid"]
    top = eye["from"][1] - 14
    return eye["mid"] + (chin[0] - eye["mid"]) * min(1, max(0, (y - top) / ((chin[1] - top) or 1)))


def shift(eye, chin, tip, y):
    """how far nose and mouth go sideways with a chin that was drawn well beside its place in the source: the way between the two lines from the middle of the eyes to the chin, at this height. A few dots are what the marks of a chin need, there the face stays the one of the source"""
    if not tip or not chin or abs(tip[0] - chin[0]) <= 12:
        return 0
    way = lambda q: eye["mid"] + (q[0] - eye["mid"]) * min(1, max(0, (y - eye["from"][1]) / ((q[1] - eye["from"][1]) or 1)))
    return way(tip) - way(chin)


def places(meta, face):
    """{nose, mouth: (x, y, share, from the source?)}, chin (x, y); y in dots; `odd` = what cannot be read so"""
    eye = eyes_of(meta)
    if not eye or not face.get("chin"):
        return None
    chin = (face["chin"][0], face["chin"][1] * E.ROW)
    out = {"chin": chin, "eye": eye, "odd": []}
    for n, usual in USUAL.items():
        if face.get(n):
            x, y = face[n][0], face[n][1] * E.ROW
            out[n] = (x, y, share(eye, chin, x, y), True)
        elif eye["tilt"]:
            x, y = (eye["from"][k] + usual * (chin[k] - eye["from"][k]) for k in (0, 1))
            out[n] = (x, y, usual, False)
        else:
            y = eye["floor"] + usual * (chin[1] - eye["floor"])
            out[n] = (axis(eye, chin, y), y, usual, False)
    if not 0 < out["nose"][2] < out["mouth"][2] < 1:
        out["odd"] = [f"[FACE] down the face come the floor of the iris (0), nose ({out['nose'][2]:.2f}), mouth ({out['mouth'][2]:.2f}) and chin (1, R{face['chin'][1]:.1f}): these do not follow each other. Read them again (x in dots, the row with its tenths); on a head seen far from below or above it may be true, then place them by the source and leave the shares alone"]
    return out


BROW = 1.35  # how far above the floor of the irises a forehead can be bare, in ways from there to the chin


def within(meta, face, source=None):
    """The face from the forehead to the chin, `mask[row, x]` = bare face there: between the outer ends of the eyes, the lines of the jaw and the hair. With the colour picture (one pixel a dot) only what has the colour of its skin, so that a lock over the forehead is none of it; None when no two eyes are measured or no chin"""
    eye = eyes_of(meta)
    if not eye or not face.get("chin"):
        return None
    e = sorted(meta["eyes"], key=lambda q: q["x"][0])
    (fx, fy), (vx, vy), chin = eye["from"], eye["down"], (face["chin"][0], face["chin"][1] * E.ROW)
    full = (chin[0] - fx) * vx + (chin[1] - fy) * vy
    ends = min(e[0]["lash"], key=lambda p: p[0])[:2], max(e[1]["lash"], key=lambda p: p[0])[:2]
    up = [(x - vx * h, y - vy * h) for x, y in ends for h in [BROW * full + (x - fx) * vx + (y - fy) * vy]]
    jaw, low = face.get("jaw") or {}, []
    for side in ("left", "under", "right"):
        q = [p[:2] for p in J.way(jaw[side])] if jaw.get(side) else []
        low += q[::-1] if side == "right" else q
    shape = Image.new("1", (meta["cols"], meta["rows"] * E.ROW), 0)
    ImageDraw.Draw(shape).polygon([tuple(p) for p in (up[0], ends[0], *(low or [chin]), ends[1], up[1])], fill=1)
    shape = np.array(shape)
    if source is not None:
        px = lab(np.array(source.convert("RGB").resize((meta["cols"], meta["rows"] * E.ROW), Image.LANCZOS)))
        yy, xx = np.nonzero(shape)
        cheek = ((xx - fx) * vx + (yy - fy) * vy > .1 * full)  # under the eyes: there most of the face is skin
        if cheek.sum() > 60:
            skin = np.median(px[yy[cheek], xx[cheek]], 0)
            far = np.abs(px - skin)
            shape &= (far[..., 0] < 26) & (np.hypot(far[..., 1], far[..., 2]) < 14)
    rows = shape.reshape(meta["rows"], E.ROW, meta["cols"]).mean(1)
    soft = np.apply_along_axis(np.convolve, 1, rows, np.ones(9) / 9, "same")
    mask = soft >= .5
    for q in e:  # the white and the iris of an eye have other colours and are face all the same
        x0, x1 = min(p[0] for p in q["lash"]), max(p[0] for p in q["lash"])
        for r in range(int(min(p[1] for p in q["lash"]) // E.ROW), int(q["y"][1] // E.ROW) + 1):
            mask[max(0, r):r + 1, max(0, int(x0)):int(x1) + 1] = True
    for r in range(int(eye["floor"] // E.ROW) + 1, meta["rows"]):  # an open mouth, a strand across the cheek
        if len(at := np.flatnonzero(mask[r])):
            mask[r, at[0]:at[-1] + 1] = True
    return mask


def words(name):
    """`tipNeck` -> tipneck, neck: the whole name first, then every word in it but the first"""
    return [name.lower(), *(w.lower() for w in re.findall("[A-Z]?[a-z]+|[A-Z]+", name)[1:])]


WORD = re.compile("(?!face)[a-z]{4}")  # `stud`, `chokB`, `sideTip`: a word that is none of the face is the name of another thing; `jL1`, `m3`, `out2` are codes


def by_name(name):
    """the part a name says, None when it says nothing (`jL1`, `p0`, `ch`)"""
    return next((k for q in words(name) for k, w in NAMED if w.match(q)), None)


def says(name):
    """what a piece is by its name, else by the comment above it (`# left eye`, `# pins`); None when neither says anything and only its place is left"""
    if what := by_name(name):
        return what
    under = W.UNDER.get(name.lower(), "").lstrip("=")
    if (under or name.lower()).startswith("face"):  # `# face` and `faceR` leave open which part of it
        return None
    return by_name(under) or ("the rest" if under or W.kind(name) or W.plain(name) else None)


def on_jaw(face, r, x, text):
    return bool(face.get("jaw")) and J.near(face["jaw"], r, x, text, 7)


def part(meta, face, name, r, x, text):
    """Which part of the face a piece is: by what name or comment say, else by where it stands. By its place alone only a piece with a code for a name is a jaw: ear-rings, chokers and the tips of side locks stand just as near to its line."""
    y, middle_, mid = r * E.ROW + 9, x + E.width(text) / 2, (eyes_of(meta) or {}).get("mid", 0)
    side = "left " if middle_ < mid else "right "
    what = says(name)
    if what:
        return side + what if what in ("brow", "eye") else what
    for e in meta.get("eyes") or ():  # inside the measured eye it is the eye, also where the cheek passes close by
        if min(p[0] for p in e["lash"]) <= middle_ <= max(p[0] for p in e["lash"]) and int(min(p[1] for p in e["lash"]) // E.ROW) <= r <= int(e["y"][1] // E.ROW) + (not text.strip("´｀`'\"~, 　")):
            return side + "eye"
    if on_jaw(face, r, x, text) and not WORD.match(name.lower()):
        return "jaw"
    for e in meta.get("eyes") or ():
        lo, hi = min(p[0] for p in e["lash"]) - 12, max(p[0] for p in e["lash"]) + 12
        if lo < x + E.width(text) / 2 < hi:
            top = int(min(p[1] for p in e["lash"]) // E.ROW)
            if top <= r <= int(e["y"][1] // E.ROW) + (not text.strip("´｀`'\"~, 　")):
                return side + "eye"
            if top - 5 <= r < top:  # a kanji of the lash one row too high is still the eye
                return side + ("eye" if r == top - 1 and re.search("[\u4e00-\u9fff]", text) else "brow")
    if face.get("mouth") and abs(y - face["mouth"][1] * E.ROW) < 22 and abs(x + E.width(text) / 2 - face["mouth"][0]) < 30:
        return "mouth"
    if face.get("nose") and abs(y - face["nose"][1] * E.ROW) < 22 and abs(x + E.width(text) / 2 - face["nose"][0]) < 14:
        return "nose"
    if face.get("jaw") and not WORD.match(name.lower()) and (J.near(face["jaw"], r, x, text) or any(c in "＞＜≧≦" for c in text) and abs(y - face["chin"][1] * E.ROW) < 20):
        return "jaw"
    return "the rest"


def rows_of(p):
    """[(row, x, text)] of a `put`, row by row"""
    x, got = p["x"], []
    for k, (dx, t) in enumerate([(0, p["text"]), *p["more"]]):
        x += dx
        if t.strip():
            got.append((p["row"] + k, x, t))
    return got


def owners(meta, face, plan):
    """[(piece, [(row, x, text)], [the part each row belongs to])] of all `put`s that draw something"""
    return [(p, got, [part(meta, face, p["name"], *g) for g in got]) for p in plan["put"] if (got := rows_of(p))]


def most(kinds):
    """the part a piece of several rows belongs to"""
    return max(dict.fromkeys(kinds), key=lambda k: (kinds.count(k), k != "the rest"))


def label(meta, face, plan):
    """{part: [(row, x, text)]} of all `put`s, and those neither name nor comment say anything about: {part: [names]}"""
    out, blind = {}, {}
    for p, got, kinds in owners(meta, face, plan):
        what = most(kinds)
        out.setdefault(what, []).extend(got)
        if says(p["name"]) is None and what != "the rest":
            blind.setdefault(what.split()[-1], []).append(p["name"])
    return out, blind


def called(meta, face, plan):
    """The plan for the checks that go by name: a piece whose own name does not say to which part of the face it belongs gets that part in front of it, and so does an eye piece that is not called `eye..` (`irisL`, `lashR`) and a brow that is."""
    part_of = {id(p): most(kinds).split()[-1] for p, _, kinds in owners(meta, face, plan)}
    told = lambda p, k: k == "rest" or by_name(p["name"]) == k and (k not in ("eye", "brow") or p["name"].lower().startswith("eye") == (k == "eye"))
    return {**plan, "put": [p if told(p, k := part_of.get(id(p), "rest")) else {**p, "name": f"{k}:{p['name']}"} for p in plan["put"]]}


def jaw_words(face, pieces):
    """[(r, x, text)] of a jaw -> (marks no finished jaw has, the mark that lies farthest from the line). Along the underside a level stroke is the line itself; a double one (`=`, `ﾆ`) never"""
    new, far = [], []
    for r, x, t in J.groups(face["jaw"], pieces)[1] if face.get("jaw") else [(r, x, g) for r, x, t in pieces for g in J.incline.SPLIT.split(t) if g.strip(" 　")]:
        got = J.marks(face["jaw"], [(r, x, t)]) if face.get("jaw") else []
        floor = {g["mark"] for g in got if (g["side"] == "under" or set(g["mark"]) <= set("_＿￣")) and g["far"] <= 9 and not re.search("[=ﾆ]", g["mark"])}
        if floor:
            new += [f"{q} R{r:02d}" for g in dict.fromkeys(g["mark"] for g in got) if g not in floor for q in strange(g)]
        else:
            new += [f"{q} R{r:02d}" for q in strange(t)]
        if face.get("jaw") and not re.fullmatch("[＞＜≧≦=⌒ 　-]+", t):
            far.append((max((g["far"] for g in got), default=99), f"`{t}` R{r:02d}"))
    return new, max(far, default=None)


def coverage(meta, face, plan):
    """one line that says which part of the face was asked at all, and why another was not"""
    parts, blind = label(meta, face, plan)
    eyes, say = eyes_of(meta), []
    n = lambda k: sum(len(v) for q, v in parts.items() if q.endswith(k))
    looks = D.looks_of(meta, called(meta, face, plan)) if eyes else {}
    say.append(f"eyes {n('eye')} rows" + (" (iris " + ", ".join(f"{s} {v:+.0f}" for s, v in sorted(looks.items())) + " dots beside the source's)" if looks else "") if eyes and n("eye") else "eyes NOT: " + ("this frame knows no two eyes (`T frame --eyes`)" if not eyes else "no piece stands there"))
    say.append(f"jaw {n('jaw')} pieces" if n("jaw") and face.get("jaw") else "jaw NOT: " + ("its line was not read (`T face --jaw`)" if not face.get("jaw") else "no piece is called `jaw..` or `chin`" + (f"; {', '.join(f'`{q}`' for q in stray[:6])} on its line would be asked under such a name" if (stray := [p["name"] for p, got, kinds in owners(meta, face, plan) if says(p["name"]) is None and set(kinds) == {"the rest"} and any(on_jaw(face, *g) for g in got)]) else " and none lies on its line")))
    for k in ("nose", "mouth"):
        say.append(f"{k} {n(k)}" if n(k) and face.get("chin") and eyes else f"{k} NOT: " + ("the face was not measured (`T face`)" if not (face.get("chin") and eyes) else "no piece is called so" + (" or stands there" if face.get(k) else f", and its place was not read (`T face --{k}`)")))
    out = ["checked on the face: " + " | ".join(say)]
    if blind:
        out.append("[NAMES] read by their place, for their names say nothing: " + "; ".join(f"{k}: {', '.join(v[:8])}" for k, v in blind.items()) + ". Call them eyeL, eyeLiris, eyeLcor, eyeLlow, eyeR .., jawL, jawR, chin, nose, mouth: other checks and the tone go by the name")
    return out


def unasked(meta, face, plan):
    """what of the face nobody could check, and why: silence about it is no pass"""
    parts, _ = label(meta, face, plan)
    drawn, out = {k.split()[-1] for k in parts}, []
    if "eye" in drawn and not meta.get("eyes"):
        out.append("eyes: the frame knows none (`T eyes`, `T frame --eyes`)")
    for e in meta.get("eyes") or []:
        kind = (meta.get("eye_types") or {}).get(e["side"], {})
        if "eye" in drawn and not kind:
            out.append(f"{e['side']} eye: nobody said what kind it is (`T eyes --is-{e['side'][0]}`)")
    if drawn & {"nose", "mouth", "jaw"} and not eyes_of(meta):
        out.append("places of nose, mouth and chin: that takes two measured eyes; compare with the source by eye")
    if "jaw" in drawn and not face.get("jaw"):
        out.append("jaw: its line was never read (`T face --jaw`)")
    for k in ("nose", "mouth"):
        if k in drawn and not face.get(k):
            out.append(f"{k}: its place was never read (`T face --{k}`)")
    if "mouth" in drawn and not face.get("mouth_ends"):
        out.append("corners and width of the mouth (`T face --mouth \"x,row x,row\"`)")
    for side, q in (face.get("jaw") or {}).items():
        if "jaw" in drawn and (hid := [p for p in q if p[2:] == [True]]):
            out.append(f"jaw {side}: {len(hid)} of its {len(q)} points were read as hidden")
    return out


def faults(meta, face, plan):
    """what is off about nose, mouth and jaw of the plan"""
    parts, _ = label(meta, face, plan)
    jaw, want = parts.get("jaw", []), places(meta, face)
    new = jaw_words(face, jaw)[0]
    out = [f"[JAW] in no jaw on record here: {', '.join(new)}. Take the marks `T face` prints for these rows"] if new else []
    out += J.faults(face.get("jaw"), jaw, [q for p, v in parts.items() if p.split()[-1] == "rest" for q in v])
    if not want:
        return out
    chin, eye = want["chin"], want["eye"]
    tip = drawn_tip(face, want, jaw)
    if tip and (abs(tip[0] - chin[0]) > 10 or abs(tip[1] - chin[1]) > 5):
        out.append(f"[FACE] the chin tip comes out at x {tip[0]:.0f}, R{tip[1] / E.ROW:.1f}; the source has it at x {chin[0]:.0f}, R{chin[1] / E.ROW:.1f}" + (": the halves stand too close together, the chin is blunt" if tip[1] < chin[1] - 5 else ""))
    at = {}
    for n in ("nose", "mouth"):
        got = [(x + a, x + b, r * E.ROW + y) for r, x, t in parts.get(n, []) for y, a, b in [middle(t)]]
        if not got:
            continue
        x, y = (min(g[0] for g in got) + max(g[1] for g in got)) / 2, sum(g[2] for g in got) / len(got)
        at[n] = share(eye, chin, x, y)
        wx, wy, part_, seen = want[n]
        if abs(y - wy) > REACH[n]:
            low = y > wy
            out.append(f"[FACE] {n} {abs(y - wy):.0f} dots too {'low' if low else 'high'}: it stands at {at[n]:.2f} of the way from the eyes to the chin, {'the source has it' if seen else 'usual is'} {part_:.2f}. A mark whose ink sits {'higher' if low else 'lower'} in the row, or the row {'above' if low else 'below'} (`T face`)")
        if n == "mouth" and (ends := face.get("mouth_ends")):
            wide, true = max(g[1] for g in got) - min(g[0] for g in got), ends[1][0] - ends[0][0]
            if abs(wide - true) > max(8, .3 * true):
                out.append(f"[FACE] mouth {wide:.0f} dots wide, the source {true:.0f}. " + ("Its outermost ink stands on the two corners (`T mouth --marks`)" if face.get("mouth_floor") else "One mark on each corner, nothing between them: `T mouth` lays the pairs") + " (face.md 5)")
        by = shift(eye, chin, tip, wy)
        if n == "mouth" and face.get("mouth_line"):
            line = MO.outline([(px + by, r) for px, r in face["mouth_line"]])
            here = [(r, x, t) for r, x, t in parts[n]]
            if broken := MO.bad(line, here):
                out.append("[MOUTH JOIN] " + ", ".join(f"`{a[2]}` R{a[0]:02d} x {a[1]} and `{b[2]}` R{b[0]:02d} x {b[1]} miss each other by {j:.0f} dots" for a, b, j in broken[:3]) + ": the mouth reads as single marks there. `T mouth --marks` lays them again so that each begins where the last one ended; move the whole mouth, never one mark (face.md 5)")
        side = [x - wx - by] + ([x - axis(eye, tip or chin, y)] if n == "mouth" and not seen else [])
        if min(map(abs, side)) > (5 if n == "mouth" else 8):
            out.append(f"[FACE] {n} {abs(side[0]):.0f} dots too far {'right' if side[0] > 0 else 'left'}: its middle belongs at x {wx + by:.0f}" + (f" ({wx:.0f} in the source, but the chin was drawn {abs(tip[0] - chin[0]):.0f} dots {'right' if tip[0] > chin[0] else 'left'} of its place, and the {n} goes with it)" if abs(by) > 2 else ""))
    if len(at) == 2 and at["mouth"] < 1 and at["mouth"] - at["nose"] > (1 - at["mouth"]) * max(1.0, 1.15 * (want["mouth"][2] - want["nose"][2]) / ((1 - want["mouth"][2]) or 1)):
        out.append("[FACE] the way from the nose to the mouth is longer than from the mouth to the chin: the upper lip looks long")
    return out + want["odd"]


def tip_of(puts):
    """(x, y) of the drawn tip: the floor mark `__` between the two halves where there is one; else the place at which `＞  ＜` would meet, for they point at each other and the eye goes on along their upper legs"""
    here = []
    for p in puts:
        x = p["x"]
        for k, (dx, t) in enumerate([(0, p["text"]), *p["more"]]):
            x += dx
            here += [(p["row"] + k, x + E.width(t[:i]) + (12 if c == "＞" else 2), c) for i, c in enumerate(t) if c in "＞＜"]
    if not here:
        return None
    r = max(q[0] for q in here)
    a, b = [q[1] for q in here if q[0] == r and q[2] == "＞"], [q[1] for q in here if q[0] == r and q[2] == "＜"]
    if not a or not b:
        return None
    gap = max(0, min(b) - max(a))
    floor = []
    for p in puts:
        x = p["x"]
        for k, (dx, t) in enumerate([(0, p["text"]), *p["more"]]):
            x += dx
            floor += [(x + E.width(t[:i]), x + E.width(t[:i + 1])) for i, c in enumerate(t) if c in "_＿" and p["row"] + k in (r, r + 1) and max(a) - 14 < x + E.width(t[:i]) < min(b)]
    if floor:
        return (min(f[0] for f in floor) + max(f[1] for f in floor)) / 2, r * E.ROW + 8 + gap / 4
    return (max(a) + min(b)) / 2, r * E.ROW + 8 + gap / 4


def drawn_tip(face, want, jaw):
    """the tip of the drawn chin, (x, y): beside the tip of the source by as much as its halves stand beside the jaw line that was read"""
    t = tip_of([{"row": r, "x": x, "text": s, "more": []} for r, x, s in jaw])
    by = J.beside(face["jaw"], jaw) if t and want and face.get("jaw") else None
    return t if by is None else (want["chin"][0] + by, t[1])


def offers(want, face=None):
    """the marks whose ink lies at the height of nose and mouth"""
    out = []
    x, y, share, seen = want["nose"]
    r = int(y // E.ROW)
    t = min("',", key=lambda c: abs(middle(c)[0] - (y - r * E.ROW)))
    out.append(f"nose:  {share:.2f} of the way{'' if seen else ' (usual, the source was not read)'}, x {x:.0f}, R{y / E.ROW:.1f}: `{t}` in R{r:02d} at x {x - middle(t)[1]:.0f}")
    x, y, share, seen = want["mouth"]
    ends, read = ends_of(face or {}, want)
    got = [f"`{a[2]}` R{a[0]:02d} x {a[1]} and `{b[2]}` R{b[0]:02d} x {b[1]} ({says})" for _, says, (a, b) in mouths(ends, 4)]
    usual = "" if read else ' (the usual width; read both corners: `--mouth "x,row x,row"`)'
    out.append(f"mouth: {share:.2f} of the way{'' if seen else ' (usual, the source was not read)'}, corners x {ends[0][0]:.0f}, R{ends[0][1] / E.ROW:.1f} and x {ends[1][0]:.0f}, R{ends[1][1] / E.ROW:.1f}{usual}: " + (" | ".join(got) or "no pair lies on both corners") + ". When the jaw stands, `T mouth --dir D` lays them into your face, beside the source")
    return out


CORNERS = {("‘", "’"): "undecided, a little open: the eye finishes it", ("‘", "'"): "undecided", ("’", "’"): "neutral", ("｀", "´"): "smile", ("´", "｀"): "corners down, sulky",
           ("､", ","): "calm, a faint smile", (",", "､"): "small and quiet", ("，", "､"): "quiet", ("，", "，"): "neutral", ("，", ","): "neutral", ("､", "'"): "a smile, the right corner up", ("，", "'"): "the right corner up",
           ("‘", "､"): "the left corner up", ("‘", ","): "the left corner up", ("ー", "’"): "one corner up, the left side a line", ("‘", "ー"): "one corner up, the right side a line", ("､", "ー"): "a slight smile, the right side a line",
           ("ー", "､"): "a line that drops at its end", ("_", "’"): "the right corner well up", ("‘", "_"): "the left corner well up", ("_", "_"): "a level line with its middle left out", ("_", "ノ"): "one corner up, heavy",
           ("、", "´"): "level smile", ("c", ","): "the right side lower, uneasy", ("r", ","): "small, a little open", ("‐", "("): "a pout"}


def ends_of(face, want, tip=None):
    """the two corners of the mouth [(x, y in dots)] and whether the source was read for them; else the usual width of a finished face round its middle. With the tip of the drawn chin they stand where they belong in the drawn face"""
    x, y = want["mouth"][:2]
    by, half = shift(want["eye"], want["chin"], tip, y), .17 * want["eye"]["span"] / 2
    if face.get("mouth_ends"):
        return [(x + by, y * E.ROW) for x, y in face["mouth_ends"]], True
    return [(x + by - half, y), (x + by + half, y)], False


def mouths(ends, most=6, reach=5):
    """the pairs of a finished face whose two marks lie on the two corners: [(off in dots, what it says, [(row, x, mark), (row, x, mark)])], the nearest first. Each mark is set by its own ink: its outer edge on the corner"""
    got = []
    for pair_, says in CORNERS.items():
        way = []
        for t, (x, y), k in zip(pair_, ends, (0, 1)):
            m, a, b = middle(t)
            r = round((y - m) / E.ROW)
            way.append((abs(r * E.ROW + m - y), r, round(x - a if k == 0 else x - b), t))
        if way[0][1] != way[1][1]:  # in two rows the marks no longer say what they say side by side
            up = way[0][1] * E.ROW + middle(pair_[0])[0] - way[1][1] * E.ROW - middle(pair_[1])[0]
            says = "level, in two rows" if abs(up) < 3 else f"the {'right' if up > 0 else 'left'} corner {abs(up):.0f} dots higher"
        if max(w[0] for w in way) <= reach and way[0][2] + E.width(way[0][3]) + 4 < way[1][2]:
            got.append((sum(w[0] for w in way) + (5 if way[0][1] != way[1][1] else 0) + (2 if "ノ" in pair_ or pair_ == ("´", "｀") else 0), says, [w[1:] for w in way]))
    return sorted(got, key=lambda g: g[0])[:most]


def seated(pieces, marks, slide=5, loose=False, whole=False):
    """the marks moved by a few dots, alike when it goes, until every blank beside them can be written with blanks alone, without a width dot that would stand in the white of the face; None when nothing near does, or, `loose`, (where the fewest cannot, the rows of those blanks). Two marks move one by one; an open mouth is one line and goes as one piece, never mark by mark"""
    def bad(two):
        out = []
        for r in {m[0] for m in two}:
            at, last, q0, ends = 0, None, r, {(q, x) for q, x, _ in two}
            for x, t in sorted([(x, t) for q, x, t in pieces if q == r] + [(x, t) for q, x, t in two if q == r]):
                if x < at:
                    return None
                if x > at and ((q0, x, t) in two or (q0, last) in ends) and (set(s := E.blanks(x - at, not at)) - set("　 ") or E.width(s) != x - at):
                    out.append(r)
                at, last = x + E.width(t), x
        return out

    part = [0] * len(marks) if whole or len(marks) > 2 else list(range(len(marks)))
    way = [(sum(map(abs, q)) + sum(abs(a - b) for a, b in zip(q, q[1:])) * .8, q) for q in itertools.product(range(-slide, slide + 1), repeat=max(part) + 1)]
    best = None
    for _, q in sorted(way):
        two = [(r, x + q[k], t) for (r, x, t), k in zip(marks, part)]
        not_ = bad(two)
        if not_ == []:
            return (two, []) if loose else two
        if not_ and (best is None or len(not_) < len(best[1])):
            best = (two, not_)
    return best if loose else None


def strange(text):
    """what in a jaw piece stands in no finished jaw: single marks, or two of them side by side"""
    t = text.strip()
    return [f"`{c}`" for c in dict.fromkeys(t) if not c.isspace() and c not in SINGLE] or [f"`{a}{b}`" for a, b in zip(t, t[1:]) if not (a + b).count("　") and " " not in a + b and a + b not in PAIRS]


def sheet(source, ink, meta, face, want, out, z=5):
    """the source with the lines of the face on it | the jaw alone as one line, with the eyes where the source has them | the drawing with the same lines; below all of them at real size"""
    pts = [p for q in (face.get("jaw") or {}).values() for p in q]
    if want:
        eye, chin = want["eye"], want["chin"]
        x0, x1 = int(eye["mid"] - eye["span"] * .75), int(eye["mid"] + eye["span"] * .75)
        y0, y1 = int(eye["floor"] - 60), int(chin[1] + 30)
    else:
        x0, x1, y0, y1 = 9999, 0, int(min(p[1] for p in pts) * E.ROW - 60), int(max(p[1] for p in pts) * E.ROW + 30)
    if pts:
        x0, x1 = min(x0, int(min(p[0] for p in pts)) - 12), max(x1, int(max(p[0] for p in pts)) + 12)
        y1 = max(y1, int(max(p[1] for p in pts) * E.ROW) + 24)
    size = (round((x1 - x0) * z), round((y1 - y0) * z))
    k = meta["px"]
    pics = [source.crop((x0 * k, y0 * k, x1 * k, y1 * k)).convert("RGB")]
    if ink is not None:
        pics.append(ink.crop((x0, y0, x1, y1)).convert("RGB"))
    big = []
    for n, p in enumerate(pics):
        q = p.resize(size, Image.LANCZOS if n == 0 else Image.NEAREST)
        d = ImageDraw.Draw(q)
        at = lambda x, y: ((x - x0) * z, (y - y0) * z)
        if want:
            (fx, fy), (vx, vy) = eye["from"], eye["down"]
            full = (chin[0] - fx) * vx + (chin[1] - fy) * vy
            d.line([at(axis(eye, chin, y), y) for y in range(int(eye["floor"] - 40), int(chin[1]) + 1)], fill=(0, 140, 60), width=1)
            for name, s in (("0", 0), ("nose", want["nose"][2]), ("mouth", want["mouth"][2]), ("1", 1)):  # square to the way down the face
                a, b = ((x, fy + (s * full - (x - fx) * vx) / (vy or 1)) for x in (x0, x1))
                d.line([at(*a), at(*b)], fill=(40, 90, 240), width=1)
                d.text((3, at(*a)[1] - 11), name, fill=(200, 0, 0))
        for h in (J.ways(face["jaw"]) if face.get("jaw") else {}).values():
            for a, b in zip(h, h[1:]):
                d.line([at(*a[:2]), at(*b[:2])], fill=(0, 170, 210) if a[2] or b[2] else (230, 170, 0), width=2)
        big.append(q)
    small = [p.resize((x1 - x0, y1 - y0), Image.LANCZOS) for p in pics]
    if face.get("jaw"):
        q = Image.new("RGB", size, "white")
        d, at = ImageDraw.Draw(q), lambda p: ((p[0] - x0) * z, (p[1] - y0) * z)
        for e in meta.get("eyes") or []:
            if len(e.get("lash") or []) > 1:
                d.polygon([at(p) for p in e["lash"]] + [at(p) for p in (e.get("low") or [[a, b + 3] for a, b in e["lash"]])[::-1]], fill="black")
            if len(e.get("ring") or []) > 2:
                d.line([at(p) for p in e["ring"]], fill="black", width=z)
        for n, half in (("nose", 1), ("mouth", 9)):
            if face.get(n):
                x, y = face[n][0], face[n][1] * E.ROW
                d.line([at((x - half, y)), at((x + half, y))], fill=(120, 120, 120), width=z)
        for h in J.ways(face["jaw"]).values():
            for a, b in zip(h, h[1:]):
                d.line([at(a), at(b)], fill=(170, 170, 170) if a[2] or b[2] else (0, 0, 0), width=z + 1)
        for a, b, c, e, tilt in J.incline.stretches(J.underside(face["jaw"])):  # how steep the low part is, right under it
            if c - a >= 12:
                u = at(((a + c) / 2, (b + e) / 2))
                d.text((u[0] - 12, u[1] + 10), f"{tilt:+.0f}", font=ImageFont.truetype(str(E.RES / "HeadKasen-Web.ttf"), 26), fill=(200, 0, 0))
        big.insert(1, q)
        small.insert(1, q.resize((x1 - x0, y1 - y0), Image.LANCZOS))
    page = Image.new("RGB", (sum(q.width + 8 for q in big), size[1] + (y1 - y0) + 8), "white")
    x = 0
    for q, s in zip(big, small):
        page.paste(q, (x, 0))
        page.paste(s, (x, size[1] + 8))
        x += q.width + 8
    page.save(out)
