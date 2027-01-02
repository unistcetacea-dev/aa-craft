"""What the four pictures of 2026-12-29 ran into: tables that rewrote a finished text, pieces that fell out over one dot, made-up marks, round hair drawn as uprights. Each had a wrong result before. Run: py -3 -X utf8 tests/lines.py"""
import contextlib, io, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent / "skills" / "aa-maker"
sys.path.insert(0, str(SKILL / "scripts"))
import numpy as np
from PIL import Image, ImageDraw
import aa_tool as T, bend, corner as C, engine as E, flat as F, seat as Z, small as N

ok = bad = 0


def check(name, good, what=""):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    if not good:
        print("FAIL", name, "|", str(what)[:600])


def call(*words):
    out, old = io.StringIO(), sys.argv
    sys.argv = ["aa_tool.py", *map(str, words)]
    try:
        with contextlib.redirect_stdout(out):
            T.main()
    except SystemExit as e:
        out.write(f"\nSTOP {e}" if e.code else "")
    finally:
        sys.argv = old
    return out.getvalue()


# --- the table: a finished text comes back as it was
flat = "　　　　_ -=ﾆ￣　　　／"
dots = "　　　　　　/_,,..､､..,,_＼"
tone = "　　　　　|ﾆﾆﾆﾆﾆ|:i:i:ｉ:|.: .: |"
for name, row in (("a flat group with `-=ﾆ` in it", flat), ("a round foot with dots in it", dots), ("tones and what fills them", tone)):
    got = Z.Seat(Z.read(Z.table([row]))).text()[0]
    check(f"the table gives back {name}", got == row, (row, got))
works = sorted((Path(E.RES) / "works").glob("*.txt"))[::3]
rows = [(f.stem, r) for f in works for r in f.read_text(encoding="utf-8").rstrip("\n").split("\n") if r.strip()]
ink = lambda s: [(E.width(s[:m.start()]), m.group()) for m in re.finditer("[^ 　.:]", s)]  # which dot fills a white gap is the seat's business
same = [ink(Z.Seat(Z.read(Z.table([r]))).text()[0]) == ink(r) for _, r in rows]
check("nine of ten rows of finished works come back with every mark in its place", sum(same) >= .9 * len(same) > 100, (sum(same), len(same)))
wide = Z.read(Z.table([tone]))
wide[0][1] = (wide[0][1][0], wide[0][1][1] + 7, *wide[0][1][2:])
got = Z.Seat(wide).text()[0]
check("a tone whose width changed is written anew", E.width(got[:got.index("|", got.index("|") + 1)]) == E.width(tone[:tone.index("|", tone.index("|") + 1)]) + 7 and "ﾆﾆﾆﾆﾆ|" not in got, got)
got = Z.read("3 _ 100@| 40@/ _ 70@＼\n")[3]
check("the pieces of a row may come in any order", [q[1] for q in got if q[1] is not None] == [40, 70, 100], got)
try:
    Z.read("3 _ 100@| h 40@/\n")
    said = ""
except ValueError as e:
    said = str(e)
check("with a tone between them the order is asked for", "left to right" in said, said)

# --- the seat: rows that stay, dots beside the face, three dots
crooked = [" " * 0 + E.filling("none", x, True) + "|" for x in (60, 63, 58, 62, 57, 61, 60, 64, 58, 60)]
was = [E.width(r[:-1]) for r in crooked]
got, _ = Z.seat(Z.table(crooked), only={6, 7, 8})
now = [E.width(r[:r.index("|")]) for r in got]
check("rows nobody named stay to the dot", [now[r] for r in (0, 1, 2, 3, 4, 5, 9)] == [was[r] for r in (0, 1, 2, 3, 4, 5, 9)] and now[6:9] != was[6:9], (was, now))
q = Z.Seat(Z.read("0 _ 60@| _ 83@込#eyeL\n"))
free = Z.Seat(Z.read("0 _ 60@| _ 83@込#x\n"))
gap = lambda s, w: s.gap(0, 1, s.X[0, 0] + E.width("|") + w, s.X[0, 0])
w = next(w for w in range(12, 40) if "." in gap(free, w)[1] or ":" in gap(free, w)[1])
check("a width dot beside an eye costs more than elsewhere", gap(q, w)[0] > gap(free, w)[0], (w, gap(q, w), gap(free, w)))
check("an ellipsis is the last thing a gap is filled with", Z.fill("none", 9, False, "|", "|")[0] > Z.fill("none", 6, False, "|", "|")[0] + 4, (Z.fill("none", 9, False, "|", "|"), Z.fill("none", 6, False, "|", "|")))

# --- a plan on an empty canvas
tmp = Path(tempfile.mkdtemp())
Image.new("RGB", (460, 24 * E.ROW), "white").save(tmp / "p.png")
said = call("frame", "--image", tmp / "p.png", "--scale", "1", "--x", "0", "--y", "0", "--cols", "460", "--rows", "24", "--dir", tmp / "D")


def make(text, *more):
    (tmp / "D" / "plan.txt").write_text(text, encoding="utf-8")
    said = call("make", "--bare", "--dir", tmp / "D", "--out", tmp / "D" / "t.txt", *more)
    return (tmp / "D" / "t.txt").read_text(encoding="utf-8").split("\n") if (tmp / "D" / "t.txt").exists() else [], said


rows, said = make("put a 5 100 ~! ＼\nput b 5 115 ~1 /\nput c 5 122 ~! |\n")
check("three pieces that overlap by a dot or three all stand", all(g in rows[5] for g in "＼/|") and "[LEFT OUT]" not in said and "[NUDGED]" in said, (rows[5:6], said[-900:]))
rows, said = make("run edge i, | 100,3 124,11\n", "--fresh")
check("`run` lays `i,` under itself with one step", len(got := [E.width(s[:s.index("i,")]) for s in rows if "i," in s]) >= 7 and len({b - a for a, b in zip(got, got[1:])}) == 1, (got, said[-400:]))
art = Image.new("RGB", (460, 24 * E.ROW), "white")
ImageDraw.Draw(art).line([(100, 2 * E.ROW), (200, 12 * E.ROW)], fill="black", width=2)
art.save(tmp / "art.png")
call("frame", "--image", tmp / "art.png", "--scale", "1", "--x", "0", "--y", "0", "--cols", "460", "--rows", "24", "--dir", tmp / "X")
said = call("cross", "--dir", tmp / "X", "--rows", "4,6", "--x", "60,300")
got = [int(w) for s in said.split("\n") if "middle" in s for w in s.split()[2:] if w.isdigit()]
check("`cross` says where a line of the source crosses each row", len(got) == 3 and all(abs(x - (125 + 10 * k)) <= 2 for k, x in enumerate(got)), said)
rows, said = make("put a 5 100 ~2 ￣￣￣\nput b 5 110 ~2 ￣￣\n")
check("pieces that lie on each other by ten dots and more: one is left out and named", "[LEFT OUT]" in said, said[-700:])
rows, said = make("line arm | 180,3.2 184,3.5 202,4.5 224,5.5 234,5.9\n")
check("a falling line gets nothing that rises", "丶｀" not in rows[5] and "､｀" not in rows[5] and rows[5].strip(), rows[3:6])

# --- a level line and a stroke in one row: the level one gives way by its length, not as a whole
rows, said = make("line rod | 150,3 150,9\nline bar | 96,6.8 214,6.8\n", "--fresh")
check("a level line goes on behind the stroke it crosses", re.search(r"＿＿.{0,2}[|│｜].{0,2}＿＿", rows[6]) and "[LEFT OUT]" not in said, (rows[3:9], said[-500:]))
rows, said = make("line slope | 140,4 200,8\nline bar | 120,5.1 214,5.1\n", "--fresh")
check("at the rim of its row the rest of it stands in the row beside", re.search("[＼|]＿＿", rows[4]) and "￣￣＼" in rows[5] and "[LEFT OUT]" not in said, (rows[3:8], said[-500:]))
rows, said = make("# body\nline far | 274,9.97 320,9.97 332,10.9 340,11.4 345,12\nline strapA | 252,10.2 270,10.35 285,11 290,11.7 285,12.3 270,12.75\nline strapB | 289,10.2 304,11 319,12\nline strap | 131,11.95 138,11.65 148,11.35 158,11.15 168,11.2 180,11.4 190,11.75 197,12 220,12.75 232,12.98 260,12.98 298,12.95\n", "--fresh")
check("the lower edge of a strap under two others does not fall out", re.search("＿＿", rows[12]) or re.search("￣￣", rows[13]), (rows[9:14], said[-500:]))
check("and nothing else does", "[LEFT OUT]" not in said, said[-500:])
rows, said = make("# body\nline dome | 131,12 119,12.5 112,13 106,14 106,15\nline under | 105,14.95 130,14.95 152,15.05 172,15.6 192,16.3\n", "--fresh")
check("an upright that made room for a corner stands again when no corner came", re.search(r"[|│｜l└L].?＿", rows[14]) and "[LEFT OUT]" not in said, (rows[12:16], said[-500:]))
rows, said = make("line a | 100,5.5 210,5.5\nline b | 100,5.6 210,5.6\n", "--fresh")
check("of two level lines in one place one is left out, and it is named", "[LEFT OUT]" in said, (rows[4:7], said[-500:]))

# --- a loop above the outline of the hair: one arch, and no line from its foot to its foot
rows, said = make("# hair\nline loop | 163,8 165,6 170,4 176,3.4 183,3.3 190,3.6 194,4.2 196,5 196,5.9\nline outR | 196,3.7 210,3.4 226,3.25 240,3.3 256,3.6 270,4 290,4.9 320,6.6\n", "--fresh")
loop = re.search("[/／(〈ノ][￣⌒^]+[＼)〉丶]", rows[3])
check("a loop stays a loop", loop and not re.search("[-ー‐─]", rows[3][:loop.end()]), rows[2:8])
rows, said = make("# hair\nline outR | 131,3.7 145,3.4 163,3.25 180,3.36 200,3.67 217,4 237,5 255,6 271,7 282,8 290,8.9\nline loop | 102,4.6 106,4.1 113,3.6 121,3.3 128,3.5 133,4.1 136,4.7\n", "--fresh")
check("no level piece leaps into an arch in the middle of a crown", not re.search("[-ー‐─]⌒", rows[3]), rows[3:5])
ink = np.flatnonzero(~np.isnan(E.shape(rows[3])))
holes = [x for x in range(140, 217) if abs(ink - x).min() > 2]
check("where the outline makes room for the loop, the rest of it is one line as far as the next row's mark", len(holes) < 9 and ink.max() > 212, (rows[3:5], holes))

rows, said = make("# hair\nline outer loose=6 nojoin | 333,5.57 324,5.06 315,5.48 308,6.1 304,6.77 301,7.41 299,8.09 299,8.83 301,9.44 308,10.77 314,11.37 329,12.4\nline innerL loose=5 nojoin | 335,6.27 328,5.86 321,6.27 318,6.78 315,7.34 313,8.48 312,9.03 312,9.66 313,10.37 320,11.45 328,12.42\nline innerR loose=5 nojoin | 335,6.26 340,6.58 343,6.89 346,7.72 346,8.45 344,9.61 340,10.32 334,10.95\n", "--fresh")
check("two arches one within the other are no loop: both left sides stand", "_￣" in rows[5] and not re.search("[/／(〈ノ][￣⌒^]+[＼)〉丶]", rows[5]) and re.search("/.{0,3}/", rows[6]), rows[4:9])
check("and the right shoulder of the inner one begins beside its left side", "..." not in rows[6] and "[LEFT OUT]" not in said, (rows[5:8], said[-500:]))

E.on_white(False)
t, x, _ = E.flat_pieces(E.portions(E.smooth([(422, 23 * 18), (412, 23.4 * 18), (393, 23.6 * 18), (316, 24 * 18)]))[0][1])[0]
check("a level line with all its room goes as far as its path, also over a step between two units", x + E.width(t) >= 422, (t, x, x + E.width(t)))

# --- pieces that rise where the line falls
E.on_white(True)
wrong = []
for w in range(14, 60, 3):
    for a, b in ((1, 16), (2, 12), (5, 16), (16, 1), (12, 2), (16, 5)):
        for t, x, c in E.flat_pieces(np.stack([np.linspace(0, w, 80), np.linspace(a, b, 80)], 1))[:6]:
            h = F.shape(t)[0]
            if (h[-1] - h[0]) * (b - a) < -6 * abs(b - a):
                wrong.append((w, a, b, t))
check("no flat piece leans against its line", not wrong, wrong[:6])
E.on_white(False)

# --- round hair
lock = "| 195,4.05 184,4.9 174,6.3 167,8 165.5,9.5 168,11 173,12.7 180,13.9 189,15 198,15.7 210,16.1 216,16.7\n"
rows, said = make("# hair\nline hairA loose=8 " + lock)
check("a round lock drawn as a row of uprights is named", "[STIFF] hairA" in said, (rows[4:17], said[-600:]))
rows, said = make("# hair\nline hairA " + lock)
stay = [r for r in range(4, 17) if re.search("[|l│]", rows[r])]
check("without a word a lock keeps its bend on white", "[STIFF]" not in said and len(stay) <= 7, (rows[4:17], stay))

# --- the side of a body that goes in and out again
rows, said = make("# body\nline topSideE | 198,5.3 208,6 217,7 220,8 217,9 211,10 202,11 198,12 197,12.6 199,13 204,14 208,15 212,16 213,16.3\nline topSideW | 66,8.4 70,9 79,10 89,11 86,11.6 87,12 81,13 76,14\n", "--fresh")
stand = lambda r, a, b: next(((E.width(rows[r][:m.start()]), m.group()) for m in re.finditer(r"[^ 　.:]+", rows[r]) if a <= E.width(rows[r][:m.start()]) <= b), (0, ""))
side = [stand(r, 185, 225) for r in range(11, 16)]
check("it does not stand as five uprights in one column", len({x for x, _ in side}) > 2 and "[STIFF]" not in said, (side, said[-600:]))
check("the short side leaves its column where it turns back", len({stand(r, 60, 95) for r in range(10, 14)}) > 1, rows[8:14])
said = make("# body\nline armFore | 232,3.5 234,4 237,5 240,6 242,7 242,8 244,9 250,10 257,10.6\n", "--fresh")[1]
check("uprights that step along with their line are not called stiff", "[STIFF]" not in said, said[-600:])
rows, said = make("# cloak\nline edge | 120,3 180,20\n", "--fresh")
marks = [rows[r].strip(" 　.:") for r in range(3, 20)]
check("a straight side stays in blocks of one mark", sum(a != b for a, b in zip(marks, marks[1:])) <= 3 and not [m for m in marks if m in ("‘,", "`､")][8:], marks)

# --- two solid edges close beside each other
rows, said = make("line panelR taut | 168,9.5 174,10.2 182,11.5 201,15 220,19 230,21.2\nline skirtR taut | 191,8.1 196,8.6 205,10.3 227,15 246,19 254,20.9\n")
check("`V/` and `/∧` do not run beside each other as a net", sum("V/" in r and "/∧" in r for r in rows) <= 2 and sum("/∧" in r for r in rows) >= 4, rows[8:21])

# --- made-up marks
check("two groups that are strange through and through are refused", len(N.refused([{"name": "crown", "row": 1, "text": "-─､_", "more": [(0, "_､-─､,")]}])) == 2, N.refused([{"name": "crown", "row": 1, "text": "-─､_", "more": [(0, "_､-─､,")]}]))
check("one alone may stand", not N.refused([{"name": "crown", "row": 1, "text": "ﾞｰ-く_ﾉ", "more": []}]) or N.strange("ﾞｰ-く_ﾉ")[0], N.strange("ﾞｰ-く_ﾉ"))

# --- a long level line
for white in (False, True):
    E.on_white(white)
    odd = [(n, h, t) for n in (70, 110, 160) for h in (1, 4, 6, 8, 11, 13, 16) for t in [E.flat_pieces(E.smooth([(100, 72 + h), (100 + n, 72.3 + h)]))[0][0]] if len(set(t.translate(str.maketrans("─ー－-‐_", "―――――＿")))) > 1]
    check(f"a long level line is one mark over and over, wherever it lies in the row ({'white' if white else 'toned'})", not odd, odd)
E.on_white(False)

# --- a piece with an empty row in it
(tmp / "hole.txt").write_text("put a 3 50 ~! | ⏎ ⏎ ⏎@8 |\n", encoding="utf-8")
got = T.read_plan(tmp / "hole.txt")["put"][0]
check("one edge with rows hidden behind something is one piece", [t for _, t in got["more"]] == ["", "", "|"] and sum(d for d, _ in got["more"]) == 8, got)

# --- commands that take a piece
said = call("flat", "--like", "-─-､_")
check("a piece that begins with a dash is a piece, and `flat --like` says that no work has it", "stands in no finished work" in said and "-─-､_" in said, said)
said = call("flat", "--like", "-=ﾆ￣")
check("`flat --like` says in how many works the group itself stands", "stands in finished works" in said, said)
said = call("find", "-─-､_")
check("`find` with a group of characters says where to ask", "flat --like" in said, said)
said = call("size", "-=ﾆ", "/＼")
check("`size` takes pieces with a dash as before", said.startswith("-=ﾆ") and "/＼" in said, said)

# --- what the diary has is not called unseen, and a text alone is asked too
import overlook as O
check("neighbours that stand in the diary are known", not O.unseen([{"name": "a", "row": 1, "text": "八／", "more": []}]), O.unseen([{"name": "a", "row": 1, "text": "八／", "more": []}]))
(tmp / "odd.txt").write_text("　　　　|　▽　|\n　　　　|　Ψ　|\n", encoding="utf-8")
said = call("check", "--text", tmp / "odd.txt")
check("the number of small groups no work has is always said", "small groups that stand in none of 400 finished works: 0 of" in said, said)
check("a character no finished work has is named in a text from elsewhere", "[UNSEEN]" in said and "▽" in said and "Ψ" in said, said)

# --- the corner finder: shape before fame
first = lambda strokes, n=3: [t for _, t, *_ in C.fit([[tuple(map(float, q)) for q in s] for s in strokes], 0)][:n]
got = first([[(107, 1), (101, 17)], [(107, 1), (115, 17)]])
check("two legs from one top are `∧`, not the group that is common", got[0] == "∧", got)
got = first([[(100, 1), (108, 9)], [(108, 9), (100, 17)]])
check("a point to the right in one row is found", any(set(t) & set(">〉＞") for t in got[:2]), got)
got = first([[(100, 16), (116, 16)], [(116, 0), (116, 17)]])
check("a level line closed on an upright is found", got[0][-1] == "|" and got[0][0] in "_＿", got)

# --- the seat leaves the face alone
d = tmp / "face"
src = Image.new("RGB", (300, 360), "white")
src.save(tmp / "white.png")
call("frame", "--image", tmp / "white.png", "--scale", 1, "--x", 0, "--y", 0, "--cols", 300, "--rows", 20, "--dir", d)
(d / "plan.txt").write_text("# jaw\nput cheekL 9 101 ~0 ＼\nput tip 10 120 ~0 ＞＿＜\n# mouth\nput lips 7 133 ~0 く＿\n# hair\nput lockA 9 60 ~0 ＼ ⏎+13 ＼\n", encoding="utf-8")
call("make", "--dir", d, "--bare")
said = call("table", "--text", d / "aa.txt", "--dir", d, "--out", tmp / "f.tab")
got = (tmp / "f.tab").read_text(encoding="utf-8") if (tmp / "f.tab").exists() else ""
check("`T table --dir` nails jaw and mouth by the names of the plan, not the hair", got.count("#FIX") == 3 and all(re.search(t + "#FIX", got) for t in ("@＼", "＜", "く＿")) and "3 pieces" in said, said + got)
call("seat", "--text", d / "aa.txt", "--dir", d, "--out", tmp / "f.txt")
rows, now = ((p.read_text(encoding="utf-8").split("\n") if p.exists() else [""] * 20) for p in (d / "aa.txt", tmp / "f.txt"))
at = lambda q, r, t: E.width(q[r][:q[r].rindex(t)]) if t in q[r] else None
check("`T seat --dir` moves none of them", all(at(rows, r, t) == at(now, r, t) is not None for r, t in ((9, "＼"), (10, "＞"), (7, "く"))), [rows[7:11], now[7:11]])
check("without a folder it is said that only the eyes are held", "only the kanji" in call("table", "--text", d / "aa.txt", "--out", tmp / "g.tab"))

# --- `√|` over `√|` is a ladder, `√` over `√` before white is not
LOCKS = """# hair
line rail marks=| | 225,3 225,10
line lock loose=3 | 219,4.1 213,5.5 209,6.5 201,7.5 185,9.5
"""
closed = lambda q: [E.width(q[:m.start()]) for m in re.finditer(r"√(?=[ .:]?[|l│/])", q)]


def rungs(cost):
    old, E.SET["rungs"] = E.SET["rungs"], cost
    p, out = tmp / "locks.txt", tmp / f"locks{cost}"
    p.write_text(LOCKS, encoding="utf-8")
    call("make", "--dir", tmp / "face", "--plan", p, "--bare", "--out", f"{out}.txt")
    E.SET["rungs"] = old
    q = Path(f"{out}.txt").read_text(encoding="utf-8").split("\n")
    return [r for r in range(len(q) - 1) if any(-6 <= y - x <= 0 for x in closed(q[r]) for y in closed(q[r + 1]))], q


got, bare = rungs(E.SET["rungs"]), rungs(0)
check("no ladder of `√|` in a lock beside an upright", not got[0], got[1])
check("the lines of that test make one when nothing speaks against it", bare[0], bare[1])

# --- a round line: its angle row by row first, then the marks
arc = [(100 + 90 * np.sin(t), 2 + 5 * (1 - np.cos(t))) for t in np.linspace(.25, 1.35, 12)]  # a quarter of a round thing, from nearly level to nearly upright
quarter = bend.path(arc)
turn = bend.rows(quarter)
check("the angle of an even curve grows from row to row", all(a["leave"] < b["leave"] + 1 for a, b in zip(turn, turn[1:])) and turn[0]["enter"] < 45 < 70 < turn[-1]["leave"], [(q["row"], round(q["enter"]), round(q["leave"])) for q in turn])
check("a straight line is called straight", "nearly straight" in bend.shape(bend.rows(bend.path([(100, 2), (108, 5), (116, 8)])))[0])
OUTER = [(103.5, 33.4), (108, 33.85), (113, 34.46), (119.1, 35.03), (126.9, 35.54), (135.8, 35.98), (144.9, 36.42), (154.3, 36.83)]  # the outer side of a breast under a jacket and its way into the underside, as read off a source
outer = bend.path(OUTER)
check("it lies down in one sense", not bend.shape(bend.rows(outer))[1] and "lies down" in bend.shape(bend.rows(outer))[0], bend.shape(bend.rows(outer)))
laid = {r: (x, m) for r, x, m, _ in bend.draw(outer)}
check("the steep beginning gets a steep mark, on the line to a dot", laid[34][1] in ("∧", "/∧", "八") and bend.lies(outer, bend.angles(outer), laid[34][1], laid[34][0], 34)["far"] < 1.5, laid)
check("no mark twice where it turns", all(laid[r][1] != laid[r + 1][1] for r in laid if r + 1 in laid), laid)
check("every mark it names lies on the line", all(g["far"] <= bend.CLOSE for can in bend.marks(outer).values() for _, _, _, g in can))
at = lambda *q: [next((E.blanks(x + n) + m for r, x, m in q if r == k for n in range(4) if E.blanks(x + n) is not None), "") for k in range(40)]
own, stiff_ = at((34, 95, "/∧"), (35, 118, ")>｡"), (36, 140, ")>｡")), at((34, 113, "＼"), (35, 130, "＼"), (36, 141, "‘,"))
check("two slashes in a line that lies down are named", [q[:3] for q in bend.stiff(outer, bend.drawn(outer, stiff_))] == [(34, 35, "＼")], bend.stiff(outer, bend.drawn(outer, stiff_)))
check("the artist's own marks there are not", not bend.stiff(outer, bend.drawn(outer, own)))
source = [{"path": [[x, r * E.ROW] for x, r in OUTER]}]
check("the same against the found lines of a source", [q[3] for q in bend.against(source, stiff_)] == ["＼"] and not bend.against(source, own), (bend.against(source, stiff_), bend.against(source, own)))
check("two slashes on a straight line are right", not bend.against([{"path": [[100 + 17 * k / 2, 180 + 9 * k] for k in range(10)]}], at(*[(10 + k, 100 + 17 * k, "＼") for k in range(5)])))
two = [(103.5, 33.4), (113, 34.46), (126.9, 35.54), (138, 36.15), (146, 37), (151.5, 37.5), (149, 38), (140, 39), (133, 39.9)]
check("a line that is really two says where the second begins", bend.shape(bend.rows(bend.path(two)))[1] == [36], bend.shape(bend.rows(bend.path(two))))
under = bend.path([(158, 37.0), (165, 37.3), (173, 37.5), (189, 37.8), (205, 38.1), (229, 38.3), (245, 38.3), (261, 38.2), (269, 38.1)])
check("the flat bow under it is left to the flat pieces", bend.flats(under) and not bend.marks(under).get(38), bend.flats(under))
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    Image.new("RGB", (400, 800), "white").save(d / "p.png")
    call("frame", "--image", d / "p.png", "--scale", 1, "--x", 0, "--y", 0, "--cols", 400, "--rows", 42, "--dir", d / "D")
    (d / "D" / "lines.json").write_text(__import__("json").dumps(source), encoding="utf-8")
    (d / "aa.txt").write_text("\n".join(stiff_), encoding="utf-8")
    said = call("curve", "--dir", d / "D", " ".join(f"{x},{r}" for x, r in OUTER), "--name", "bust", "--aa", d / "aa.txt", "--out", d / "c.png")
    check("`T curve` prints angles, marks, one way through them, and what stands there", all(w in said for w in ("R34 ", "put bust34 34 ", "[BEND] R34-35", "it lies down by")) and (d / "c.png").exists(), said)
    check("`T check --dir` says it of a finished text", "[BEND] R34-35 `＼`" in (said := call("check", "--text", d / "aa.txt", "--dir", d / "D")), said)
    check("two points are no curve", "three points" in call("curve", "--dir", d / "D", "100,3 120,6"))

# --- three hands mended this tool at once and two of them called different things `LONG`
import ast
twice = []
for f in sorted((SKILL / "scripts").glob("*.py")):
    names = [z.id for n in ast.parse(f.read_text(encoding="utf-8")).body if isinstance(n, ast.Assign) for q in n.targets for z in (q.elts if isinstance(q, ast.Tuple) else [q]) if isinstance(z, ast.Name)]
    names += [n.name for n in ast.parse(f.read_text(encoding="utf-8")).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    twice += [f"{f.name} {n}" for n in set(names) if names.count(n) > 1]
check("no script gives one name to two things", not twice, twice)
print(f"{ok} passed, {bad} failed")
sys.exit(bool(bad))
