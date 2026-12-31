"""What the diary (works of Tera) puts beside and under a pair of eyes, and how it closes a chin, ends a lock, turns a bust, closes a fingertip.
Offers to look at, never to paste."""
import functools
import json
import re

from PIL import Image, ImageDraw

import engine as E

ZONES = {"LL": "left of the left eye", "le": "under the left eye", "mid": "between", "re": "under the right eye", "RR": "right of the right eye"}


def faces():
    return json.loads((E.RES / "diary_faces.json").read_text(encoding="utf-8"))["faces"]


def forms():
    return json.loads((E.RES / "diary_forms.json").read_text(encoding="utf-8"))["forms"]


def eyes_of(meta):
    """the measured eyes in the measures of `diary_faces.json`"""
    e = sorted(meta.get("eyes") or [], key=lambda q: q["x"][0])
    if len(e) != 2:
        return None
    (l0, l1), (r0, r1) = ([round(q["lash"][0][0]), round(q["lash"][-1][0])] for q in e)
    return {"le": (l0, l1), "re": (r0, r1), "cx": round((l1 + r0) / 2), "row": max(q["iris"] for q in e), "top": min(q["lid"] for q in e), "gap": r0 - l1, "span": r1 - l0, "stagger": e[1]["iris"] - e[0]["iris"]}


def nearest(eyes, n=4):
    """the faces whose eyes stand most like these: gap, outer span, how far one stands lower"""
    far = lambda f: abs(f["gap"] - eyes["gap"]) / max(eyes["gap"], 20) + 1.5 * abs(f["span"] - eyes["span"]) / max(eyes["span"], 60) + .5 * min(2, abs(f["stagger"] - eyes["stagger"]))
    return sorted(faces(), key=far)[:n]


def around(eyes, r0, r1, many=5):
    """what the faces of this size have in each row (+n under the lower eye row, -n over the upper one) at each side: [(row on the canvas, zone, [(token, how often, x)])]"""
    table = {}
    for f in faces():
        if (f["span"] >= 130) != (eyes["span"] >= 130):
            continue
        (la, lb), (ra, rb) = f["le"], f["re"]
        for q in f["rows"]:
            row = q["dr"] if q["dr"] >= 1 else q["dr"] - f["top"]
            if q["dr"] < 1 and row >= 0 or not r0 <= row <= r1:
                continue
            near = {}
            for dx, t, is_eye in q["cl"]:
                if is_eye or set(t) <= set(".:;iｉ"):
                    continue
                w = E.width(t)
                c = dx + w / 2
                if dx + w <= la + 2 or c < la - 4:
                    if dx + w >= la - 160 and ("LL" not in near or dx + w > near["LL"][0]):
                        near["LL"] = dx + w, t[-4:], dx + w - la
                elif dx >= rb - 2 or c > rb + 4:
                    if dx <= rb + 160 and ("RR" not in near or dx < near["RR"][0]):
                        near["RR"] = dx, t[:4], dx - rb
                else:
                    zone, off = ("le", dx - la) if c <= lb + 4 else ("re", dx - ra) if c >= ra - 4 else ("mid", c)
                    table.setdefault((row, zone), {}).setdefault(t[:8], []).append(round(off))
            for zone, (_, t, off) in near.items():
                table.setdefault((row, zone), {}).setdefault(t, []).append(round(off))
    at = {"LL": eyes["le"][0], "le": eyes["le"][0], "mid": eyes["cx"], "re": eyes["re"][0], "RR": eyes["re"][1]}
    out = []
    for (row, zone), hits in sorted(table.items(), key=lambda v: (v[0][0], list(ZONES).index(v[0][1]))):
        best = sorted(hits.items(), key=lambda v: -len(v[1]))[:many]
        x = lambda t, off: round(at[zone] + sorted(off)[len(off) // 2] - {"LL": E.width(t), "mid": E.width(t) / 2}.get(zone, 0))
        out.append(((eyes["row"] if row > 0 else eyes["top"]) + row, zone, [(t, len(off), x(t, off)) for t, off in best]))
    return out


def number(face):
    """the work a stored face stands in, by the number `T forms` and the text use"""
    return f"#{face['work']}" if "work" in face else f"page {face['page']} of the diary"


def face_sheet(found, out, up=5, down=8, cols=300):
    """four finished faces side by side, twice enlarged, each once more at real size below"""
    tall, cells = (up + down + 3) * E.ROW + 16, []
    for f in found:
        im = Image.new("RGB", (cols - 6, tall), "white")
        q = ImageDraw.Draw(im)
        for r in f["rows"]:
            y = 16 + (r["dr"] - f["top"] + up) * E.ROW
            if 16 <= y <= tall - E.ROW:
                for dx, t, _ in r["cl"]:
                    x = cols // 2 + dx
                    for c in t:
                        q.text((x, y + 1), c, fill=0, font=E.FONT)
                        x += E.char_width(c)
        cells.append((f"{number(f)}: eyes {f['span']} across, {f['gap']} between", im))
    page = Image.new("RGB", (2 * 2 * cols, 2 * (2 * tall + 6)), (200, 200, 200))
    for k, (name, im) in enumerate(cells):
        big = im.resize((im.width * 2, im.height * 2), Image.NEAREST)
        ImageDraw.Draw(big).text((4, 4), name, fill=(200, 0, 0), font=E.FONT)
        page.paste(big, (k % 2 * 2 * cols, k // 2 * (2 * tall + 6)))
    small = Image.new("RGB", (page.width, page.height + tall + 6), (200, 200, 200))
    small.paste(page, (0, 0))
    for k, (_, im) in enumerate(cells):
        small.paste(im, (k * cols, page.height + 3))
    small.save(out)


def chosen(words):
    """the groups of forms meant by some words: `jaw`, `hair ends`, `bust`, `hand`, `hair crown`"""
    F = forms()
    w = [{"hand": "hands", "finger": "hands", "fingers": "hands", "chin": "jaw"}.get(q, q) for q in words]
    if "ends" in w:
        got = ["hair bangs", "hair side", "hair flow"]
    else:
        got = [k for k in F if all(q in k.split() for q in w)] or [k for k in F if w and w[0] in k.split()]
    return {k: F[k] for k in got}


def works():
    """the works of the diary of which something is handed on, as a face or as pieces"""
    return sorted({int(f["work"]) for f in faces() if "work" in f} | {int(p["work"]) for v in forms().values() for f in v for p in f["pieces"]})


def work_sheet(n, out):
    """what is handed on of one work of the diary, at twice its size: its face, its pieces. [(what, how it is told)]"""
    cells = []
    for f in faces():
        if str(f.get("work")) == str(n):
            left = -190  # dots beside the middle of the eyes: the face and the hair at it
            im = Image.new("RGB", (-2 * left, (f["rows"][-1]["dr"] - f["rows"][0]["dr"] + 1) * E.ROW), "white")
            for r in f["rows"]:
                for dx, t, _ in r["cl"]:
                    for c in t:
                        ImageDraw.Draw(im).text((dx - left, (r["dr"] - f["rows"][0]["dr"]) * E.ROW + 1), c, fill=0, font=E.FONT)
                        dx += E.char_width(c)
            cells.append((f"face, eyes {f['span']} across", "", im))
    cells += [(f"{name} {k}", f"{f['show']}  {f['note']}", E.draw(p["rows"], 1).convert("RGB")) for name, v in forms().items() for k, f in enumerate(v, 1) for p in f["pieces"] if str(p["work"]) == str(n)]
    if cells:
        page = Image.new("RGB", (2 * max(max(im.width for *_, im in cells), 160), sum(2 * im.height + 26 for *_, im in cells)), "white")
        y = 0
        for name, _, im in cells:
            ImageDraw.Draw(page).text((4, y + 4), f"#{n}  {name}", fill=(200, 0, 0), font=E.FONT)
            page.paste(im.resize((im.width * 2, im.height * 2), Image.NEAREST), (0, y + 24))
            y += 2 * im.height + 26
        page.save(out)
    return [(name, told) for name, told, _ in cells]


def form_lines(groups):
    out = []
    for name, v in groups.items():
        out.append(name)
        for k, f in enumerate(v, 1):
            out.append(f"  {k}  {f['show']}" + (f"  ({f['works']} works)" if f["works"] else "") + (f"  {f['note']}" if f["note"] else "") + ("  on the sheet: " + " ".join(f"#{p['work']}" for p in f["pieces"]) if f["pieces"] else ""))
    return out


def form_sheet(groups, out, numbers=None):
    cells = [(f"{name} {k}   #{p['work']}", p["rows"]) for name, v in groups.items() for k, f in zip(numbers or range(1, 99), v) for p in f["pieces"]]
    if not cells:
        return False
    w = max(E.width(r) for _, rows in cells for r in rows) + 20
    many = max(1, min(4, 1500 // w))
    lines = [cells[i:i + many] for i in range(0, len(cells), many)]
    tall = [max(len(rows) for _, rows in line) * E.ROW + 28 for line in lines]
    im = Image.new("RGB", (many * w, sum(tall)), "white")
    q, y = ImageDraw.Draw(im), 0
    for line, h in zip(lines, tall):
        for k, (name, rows) in enumerate(line):
            q.rectangle((k * w, y, k * w + w - 1, y + h - 1), outline=(205, 205, 205))
            q.text((k * w + 6, y + 3), name, fill=(200, 0, 0), font=E.FONT)
            im.paste(E.draw(rows, 1).convert("RGB"), (k * w + 8, y + 22))
        y += h
    im.save(out)
    return True


def large_eyes(kinds):
    """how an eye of three rows and more is put together"""
    t = kinds["three_rows"]
    out = [f"  three rows and more: {t['say']}"] + [f"   {a}: {b}: {c}" for a, b, c in t["rows"]]
    return out + ["   the kanji of the lash row by where the dark band lies:"] + [f"    {a}: {b}" for a, b in t["band"]] + [f"   {t['light']}", f"   {t['joins']}"]


CORNER = re.compile("[込〃ヾﾉノ狄､、ソｿ>〉)｝]")


RIMS = ("Vvｖ", "ﾋヒ匕", "{｛(（〈", "りリﾘ", "ｿソﾉノﾝ)）}｝", "ツﾂシｼ", "沁汐沙", "代弋")
NO_RIM = ";:.,､、。｡´｀`'\"‐-_＿^・･ﾞ込圦彡"
LONE = re.compile("(?![込圦弌狄乂彡八人丶厂冖一二])[\u4e00-\u9fff]")


def rim(c):
    """marks that draw the same side of an iris"""
    return next((g for g in RIMS if c in g), c)


def closed(ring):
    """the marks of an iris row from the bracket that opens it to the one that closes it: what stands behind that belongs to the corner"""
    end = next((i for i, c in enumerate(ring) if c in ")）}｝"), len(ring) - 1)
    start = max((i for i, c in enumerate(ring[:end]) if c in "(（{｛"), default=0)
    return ring[start:end + 1]


def two_builds(one, two):
    """do two irises, each (left mark, right mark), have neither side in common?"""
    return all(rim(a) != rim(b) for a, b in zip(one, two))


@functools.lru_cache(4096)
def ink(c):
    """columns of a character that carry ink"""
    pt = E.draw([c], 1).convert("L").load()
    return tuple(x for x in range(E.char_width(c)) if any(pt[x, y] > 127 for y in range(E.ROW))) if not c.isspace() else ()


OFF, PAPER = 4.5, 9  # 24 finished eyes over their sources: the middle of the iris 0 to 3.7 dots beside that of the source, 6 dots of paper at most between its two sides


def gaze(e, at):
    """where the drawn iris stands against that of the source: the notice, and how far it is off (None = none drawn). at = [(row, x, end, character, name)]"""
    a, b = e["x"]
    row = sorted((u, c) for r, u, v, c, n in at if r == e["iris"] and n.startswith("eye"))
    ring = [(u, c) for u, c in row if u + E.char_width(c) > a - 4 and u < b + 4 and c not in NO_RIM]
    if not ring:
        return f"[GAZE] {e['side']} eye without an iris: it belongs in R{e['iris']:02d}, x {a:.0f} to {b:.0f}. Only where the source hides it, or in a closed eye, nothing stands there", None
    every, keep = ring, closed([c for _, c in ring])
    k = next(i for i in range(len(ring)) if [c for _, c in ring[i:i + len(keep)]] == keep)
    ring = ring[k:k + len(keep)]
    text = "".join(keep)
    dark = {round(u) + i for u, c in row for i in ink(c)}
    sides = lambda q: (min(q[0][0] + i for i in ink(q[0][1])), max(q[-1][0] + i for i in ink(q[-1][1])))
    inner = ring[1:] if e["side"] == "left" else ring[:-1]  # `〃vリ`, `Vrソ)`: the outermost mark is the corner when the next one is a side too
    ways = [ring, every] + [inner] * (len(inner) > 1 and inner[0 if e["side"] == "left" else -1][1] in "VvｖＶ{｛(（弋代ソｿリﾘ)）}｝")
    lo, hi = min(map(sides, ways), key=lambda s: abs(sum(s) - a - b))  # a mark beside the bracket may be its side as well as its corner
    off = (lo + hi) / 2 - (a + b) / 2
    if abs(off) > (OFF if lo < a - 3 or hi > b + 3 else OFF + 1.5):  # a narrower iris that stays inside that of the source turns the look less
        return f"[GAZE] {e['side']} eye: the iris `{text}` stands {abs(off):.0f} dots too far {'right' if off > 0 else 'left'} (its middle x {(lo + hi) / 2:.0f}, the source's {(a + b) / 2:.0f}), so the eye looks elsewhere. Move the iris alone, as a piece of its own; lash and outer corner stay", off
    wide = most = 0
    for x in range(round(max(lo, a)), round(min(hi, b))):
        wide = 0 if x in dark else wide + 1
        most = max(most, wide)
    return (f"[GAZE] {e['side']} eye: `{text}` has {most} dots of bare paper inside, an iris without a filling: `;;;`, or a kanji between its two sides (eyes.md 3)" if most > PAPER else ""), off


def glyphs_at(plan):
    """[(row, x, end, character, name)] of everything that is put"""
    at = []
    for p in plan["put"]:
        x = p["x"]
        for k, (dx, t) in enumerate([(0, p["text"]), *p["more"]]):
            x += dx
            u = x
            for c in t:
                if not c.isspace():
                    at.append((p["row"] + k, u, u + E.char_width(c), c, p["name"].lower()))
                u += E.char_width(c)
    return at


def looks_of(meta, plan):
    """{side: how many dots the drawn iris stands right (+) or left (-) of that of the source}; said always: finished eyes that were let through are up to 7 off, so no number alone is a fault"""
    at, out = glyphs_at(plan), {}
    for e in meta.get("eyes") or []:
        if e.get("iris") not in (None, e.get("lid")) and e.get("x"):
            out[e["side"]] = gaze(e, at)[1]
    return {s: v for s, v in out.items() if v is not None}


def bare_corners(meta, plan):
    """eyes of two rows and more without a mark outside the iris, or without anything under it; a kanji alone in the outer corner; two irises that have no side in common"""
    out = []
    eyes = sorted(meta.get("eyes") or [], key=lambda q: q["x"][0])
    at = glyphs_at(plan)
    if not any(n.startswith("eye") for *_, n in at):
        return []
    rims, looks = [], {}
    for e in eyes:
        kind = (meta.get("eye_types") or {}).get(e["side"], {})
        if e["iris"] == e["lid"] or kind.get("open") == "closed":
            continue
        a, b = e["x"]
        said, looks[e["side"]] = gaze(e, at)
        out += [said] if said else []
        lo, hi = e["lash"][0][0], e["lash"][-1][0]
        outer = (lambda u, v: v <= a + 3 and u >= lo - 30) if e["side"] == "left" else (lambda u, v: u >= b - 3 and v <= hi + 30)
        ring = [c for r, u, v, c, n in sorted(at) if r == e["iris"] and n.startswith("eye") and v > a - 4 and u < b + 4 and c not in NO_RIM]
        ring = closed(ring)
        if len(ring) > 1:
            rims.append((ring[0], ring[-1]))
        out += [f"[CORNER] R{r:02d} `{c}` stands alone in the outer corner of the {e['side']} eye and is read as a letter: the diary has one stroke or `込` there (eyes.md 3)"
                for r, u, v, c, n in at if r == e["iris"] and n.startswith("eye") and LONE.match(c) and (v <= a - 3 if e["side"] == "left" else u >= b + 3)]
        miss = []
        if not any(e["lid"] < r <= e["iris"] + 1 and n.startswith("eye") and outer(u, v) for r, u, v, c, n in at):
            miss.append("outer corner (`込､` left of the left iris, `ﾉ` `ノ` right of the right one)")
        if not any(r == e["iris"] + 1 and v > lo - 6 and u < hi + 6 for r, u, v, c, n in at):
            miss.append("lower lash (`´´` `｀｀`, or a blush, in the row under the iris)")
        if miss:
            out.append(f"[CORNER] {e['side']} eye without {' and without '.join(miss)}: does the source have one there, at ten times? A third of the diary's eyes have nothing under the iris; what the source shows is drawn (eyes.md 3)")
    if len(looks) == 2 and None not in looks.values() and abs(apart := looks["right"] - looks["left"]) > 7 and max(map(abs, looks.values())) <= OFF:
        out.append(f"[GAZE] the two irises stand {abs(apart):.0f} dots {'farther apart' if apart > 0 else 'closer together'} than in the source: the eyes look {'apart' if apart > 0 else 'crossed'}")
    if len(rims) == 2 and two_builds(*rims):
        out.append(f"[TWO EYES] the irises share neither side (`{rims[0][0]} {rims[0][1]}` | `{rims[1][0]} {rims[1][1]}`): in 36 of 40 pairs of the diary they do. Unless the source shows two different eyes, build both from the same marks (eyes.md 3)")
    return out
