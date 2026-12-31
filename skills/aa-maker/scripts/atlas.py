"""Look-up: how did the master draw this kind of thing? Pieces of the master's works, found by words. The pictures they were made after belong
to others and are not handed on; where a folder `resources/local` holds them, they stand beside the text."""
import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import engine as E

HOME = Path(__file__).resolve().parent.parent / "resources"
SMALL = ImageFont.load_default()
SAME = [{"hand", "fingers", "fist", "glove", "palm"}, {"hold", "holding", "grip", "gripping", "grab"}, {"shoe", "boot", "foot", "feet", "shoes", "boots"}, {"bow", "ribbon"}, {"frill", "lace", "ruffle"},
        {"cape", "cloak", "mantle"}, {"flower", "rose", "blossom"}, {"trousers", "pants", "jeans"}, {"stocking", "stockings", "tights", "leg", "thigh"}, {"bust", "breast", "breasts", "chest"}, {"thing", "weapon", "tool", "object"},
        {"fringe", "bangs"}, {"braid", "plait"}, {"side", "profile"}, {"back", "behind"}, {"closed", "shut"}, {"hat", "cap"}, {"crown", "tiara", "headdress"}, {"jaw", "chin", "cheek", "face"}, {"horn", "horns"}, {"wing", "wings"}, {"coat", "jacket"}, {"skirt", "dress"}, {"sleeve", "cuff", "armlet", "armband", "band"}, {"mouth", "lips"}, {"collar", "choker", "neckband"}, {"clasp", "buckle", "brooch"}, {"end", "tip", "tips"},
        {"necklace", "earring", "pendant", "locket", "jewellery", "jewelry"}, {"twintail", "twintails", "ponytail", "pigtail", "braid", "long"}, {"hood", "cape", "hat"}, {"ear", "ears", "animal"}, {"boots", "shoe"}]


def words(text):
    return set(re.findall(r"[a-z]+", text.lower()))


def near(w):
    out = {w, w[:-1] if w.endswith("s") else w + "s"}
    for q in SAME:
        if w in q:
            out |= q
    return out


def unheard(want):
    """the words of a question that stand with no entry, neither as part nor as tag nor in what is told of it"""
    named = {w for e in json.loads((HOME / "parts.json").read_text(encoding="utf-8-sig")) for w in words(e["part"]) | words(e["tags"]) | words(e["how"])}
    return [w for q in want for w in re.findall("[a-z]+", q.lower()) if len(w) > 2 and not near(w) & named]


def search(want, size=None, n=6):
    """entries by how well they answer the words; size = (dots, rows) of the thing in your picture"""
    found, all_ = [], json.loads((HOME / "parts.json").read_text(encoding="utf-8"))
    want = [w for q in want for w in re.findall(r"[a-z]+", q.lower())]
    named = {w for e in all_ for w in words(e["part"]) | words(e["tags"])}
    first = next((k for k, w in enumerate(want) if near(w) & named), 0)  # a word nobody used says nothing
    want = want[first:] + want[:first]
    for i, e in enumerate(all_):
        part, tags, how = words(e["part"]), words(e["tags"]), words(e["how"])
        s = 0.0
        if want and not near(want[0]) & (part | tags):
            continue
        for k, w in enumerate(want):
            v = near(w)
            s += (6 if k == 0 else 3) if w in part else (4 if k == 0 else 3) if w in tags else (3 if k == 0 else 1.5) if v & (part | tags) else .5 if v & how else 0
        if not s:
            continue
        s += 20 * (set(want) == part)  # asked by its own name, `hair-side`
        w, h = e["x"][1] - e["x"][0], e["rows"][1] - e["rows"][0] + 1
        if size:
            s -= 1.5 * abs(w / size[0] - 1) + 1.5 * abs(h / size[1] - 1) if w and h else 0
        found.append((s, i, e))
    found.sort(key=lambda q: (-q[0], q[1]))
    out, per = [], {}
    for s, i, e in found:
        if per.get(e["work"], 0) < 2:
            per[e["work"]] = per.get(e["work"], 0) + 1
            out.append(e)
        if len(out) == n:
            break
    return out


def picture(kind, name):
    """a sheet of `examples`, `readings`, `study` or the source of a work: the local one with the source in it, else the one that is handed on, else None"""
    return next((p for p in (HOME / "local" / kind / name, HOME / kind / name) if p.exists()), None)


def piece(e):
    """(source or None, text) of an entry, two pixels a dot, and the rows of the text cut to it"""
    f = HOME / "works" / e["work"]
    r0, r1 = e["rows"]
    x0, x1 = e["x"]
    rows = f.with_suffix(".txt").read_text(encoding="utf-8").rstrip("\n").split("\n")
    box = (x0 * 2, r0 * E.ROW * 2, x1 * 2, (r1 + 1) * E.ROW * 2)
    jpg = picture("works", e["work"] + ".jpg")
    src = Image.open(jpg).convert("RGB").crop(box) if jpg else None
    aa = E.draw(rows, 4, x1 + 4).crop(tuple(v * 2 for v in box)).resize((box[2] - box[0], box[3] - box[1]), Image.LANCZOS).convert("RGB")
    cut = []
    for r in range(r0, min(r1 + 1, len(rows))):
        x, s, at = 0, "", None
        for ch in rows[r]:
            w = E.char_width(ch)
            if x + w > x0 and x < x1:
                at = x if at is None else at
                s += ch
            x += w
        cut.append((r, at or x0, s))
    return src, aa, cut


def whole(work):
    """a whole work as an entry; without a name the list of them"""
    if not work:
        got = {}
        for e in json.loads((HOME / "parts.json").read_text(encoding="utf-8")):
            got.setdefault(e["work"], []).append(e["part"])
        return got
    rows = (HOME / "works" / f"{work}.txt").read_text(encoding="utf-8").rstrip("\n").split("\n")
    return {"work": work, "rows": [0, len(rows) - 1], "x": [0, max(map(E.width, rows)) + 2], "part": "whole", "tags": ""}


def sheet(entries, out):
    tiles = []
    for k, e in enumerate(entries, 1):
        src, aa, _ = piece(e)
        left_ = src.width + 8 if src else 0
        t = Image.new("RGB", (left_ + aa.width + 26, aa.height + 20), "white")
        d = ImageDraw.Draw(t)
        d.text((4, 4), f"{k}  {e['work']} R{e['rows'][0]:02d}-R{e['rows'][1]:02d} x {e['x'][0]}-{e['x'][1]}  {e['part']}: {e['tags']}"[:max(20, t.width // 6)], fill=(0, 0, 200), font=SMALL)
        for r in range(e["rows"][0], e["rows"][1] + 1):
            d.text((2, 20 + (r - e["rows"][0]) * E.ROW * 2 + 12), f"{r:02d}", fill=(0, 90, 200), font=SMALL)
        if src:
            t.paste(src, (22, 20))
        t.paste(aa, (22 + left_, 20))
        tiles.append(t)
    # two columns, the next tile goes where there is more room
    wide = max(t.width for t in tiles)
    left = 1 if wide > 900 or len(tiles) == 1 else 2
    y, spots = [0] * left, []
    for t in tiles:
        c = y.index(min(y))
        spots.append((c * (wide + 10), y[c]))
        y[c] += t.height + 10
    big = Image.new("RGB", (left * (wide + 10), max(y)), (130, 130, 130))
    for t, s in zip(tiles, spots):
        big.paste(t, s)
    big.save(out)
