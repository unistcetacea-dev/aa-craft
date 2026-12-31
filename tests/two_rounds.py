"""Checks of what belongs to the round without tone and to the diary: run, --bare, tone, forms, faces, large eyes, steps. Run: py -3 -X utf8 tests/two_rounds.py"""
import contextlib, io, json, re, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "skills" / "aa-maker" / "scripts"))
import engine as E
import tidy as D
import diary as Q
import proportion as F
import jaw as J
import eyekind as Y
import aa_tool as T

ok = bad = 0


def check(name, good, say=""):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    if not good:
        print("FAIL", name, say)


def canvas(text, cols=300, rows=12, **meta):
    d = Path(tempfile.mkdtemp())
    im = Image.new("RGB", (cols * 3, rows * 54), "white")
    im.save(d / "source.png")
    (d / "frame.json").write_text(json.dumps({"cols": cols, "rows": rows, "px": 3, **meta}), encoding="utf-8")
    (d / "plan.txt").write_text(text, encoding="utf-8")
    T.JUMPS.clear()
    return d


def call(*words):
    out = io.StringIO()
    T.JUMPS.clear()
    was = sys.argv
    sys.argv = ["aa_tool.py", *map(str, words)]
    try:
        with contextlib.redirect_stdout(out):
            T.main()
    except SystemExit as e:
        out.write(f"\nSTOP {e}")
    finally:
        sys.argv = was
    return out.getvalue()


def at(rows, mark):
    return [E.width(s[:s.index(mark)]) for s in rows if mark in s]


read = lambda p: Path(p).read_text(encoding="utf-8").rstrip("\n").split("\n")

# where the edge of a cloth turns from `/∧` into `＼` the outer stroke runs on (measured on finished works: 21-25 dots), it does not fall back under it
E.on_white(True)
page = E.Page(700, 24)
bend = E.Line("capeR", E.smooth([(200, 18), (284, 12 * 18), (400, 19 * 18)]), 5, taut=True)
page.add(bend)
page.solve()
E.on_white(False)
row = [(p.cand[i][0], int(p.x[i])) for p, i in zip(bend.parts, bend.pick)]
turn = [b[1] - a[1] for a, b in zip(row, row[1:]) if (a[0], b[0]) == ("/∧", "＼")]
check("a taut edge turns once from `/∧` into `＼` and the outer stroke runs on", len(turn) == 1 and 20 <= turn[0] <= 26, row)
check("a jaw read as hidden in every row asks for no mark", J.covered({"left": [[1, 2, True]], "right": [[1, 2, True]]}) and not J.covered({"left": [[1, 2, True]], "right": [[1, 2, False]]}) and not J.covered(None))

# one group, one step
d = canvas("run a V/ | 100,1 170,11\nrun b /∧ step=7 | 200,1 270,11\n")
said = call("make", "--dir", d, "--bare")
rows = read(d / "aa.txt")
for m in ("V/", "/∧"):
    xs = at(rows, m)
    check(f"`run` sets {m} in every row with one step", len(xs) == 10 and len(set(b - a for a, b in zip(xs, xs[1:]))) == 1, xs)
for m, x in (("V/", 100), ("/∧", 200)):  # the outer stroke is the edge, not the middle of the two
    check(f"the outer stroke of {m} lies on the path of its `run`", max(abs(v + E.edge(m) - (x + 7 * (k + .5))) for k, v in enumerate(at(rows, m))) < 6, at(rows, m))
d = canvas("run a V/ | 100,1 220,11\n")
check("a group outside its step is named", "[RUN]" in call("make", "--dir", d, "--bare"))
d = canvas("run a V/ | 100,9 220,1 100,3\n")
check("a run that turns back is refused", "goes down from row to row" in call("make", "--dir", d, "--bare"))

# no tone in the first round, the same plan with it
box = "area hair | 60,1 240,1 240,11 60,11\nline a straight marks=| | 60,1 60,11\nline b straight marks=| | 240,1 240,11\nline c straight marks=| | 150,1 150,11\n"
d = canvas(box)
call("make", "--dir", d, "--bare", "--out", d / "bare.txt")
call("make", "--dir", d, "--out", d / "full.txt")
bare, full = read(d / "bare.txt"), read(d / "full.txt")
check("--bare leaves every tone blank", not any("::" in s for s in bare) and sum(s.count("|") for s in bare) == 30, bare)
check("without it the plan's tones are there", sum("::::" in s for s in full) >= 9, full)
said = call("make", "--dir", d, "--bare", "--out", d / "bare.txt")
check("a second bare round keeps the first", read(d / "bare.txt") == bare, said)

# the tone into the finished lines
said = call("tone", "--dir", d, "--text", d / "bare.txt", "--out", d / "toned.txt")
toned = read(d / "toned.txt")
check("the tone fills from stroke to stroke", all("::::" in s and not re.search(r"\|　|　\|", s.strip("　 .")) for s in toned[1:11]), toned)
check("no stroke of the line-art moves by more than a dot", all(abs(x - y) <= 1 for s, t in zip(bare, toned) for x, y in zip([E.width(s[:m.start()]) for m in re.finditer(r"\|", s)], [E.width(t[:m.start()]) for m in re.finditer(r"\|", t)])), said)
check("no stroke is lost or added", [re.sub("[　 .:]", "", s) for s in bare] == [re.sub("[　 .:]", "", s) for s in toned])
check("the line-art is never overwritten", "another name" in call("tone", "--dir", d, "--text", d / "bare.txt", "--out", d / "bare.txt"))
(d / "face.txt").write_text(box + "area none | 60,4 150,4 150,8 60,8\nput eyeL 5 80 ~0 斗劣ミ ⏎@8 Vり\n", encoding="utf-8")
call("make", "--dir", d, "--bare", "--plan", d / "face.txt", "--out", d / "f1.txt")
said = call("tone", "--dir", d, "--plan", d / "face.txt", "--text", d / "f1.txt", "--out", d / "f2.txt")
a, b = read(d / "f1.txt"), read(d / "f2.txt")
check("eyes on skin keep their place and get no tone", at(a, "斗劣ミ") == at(b, "斗劣ミ") and at(a, "Vり") == at(b, "Vり") and "::" not in b[5][:b[5].index("ミ")], b[4:8])
two = canvas("area hair | 60,1 150,1 150,11 60,11\narea black | 150,1 240,1 240,11 150,11\nline a straight marks=| | 60,1 60,11\nline b straight marks=| | 240,1 240,11\n")
call("make", "--dir", two, "--bare", "--out", two / "b.txt")
check("two tones that meet without a stroke are named", "[SPLIT]" in call("tone", "--dir", two, "--text", two / "b.txt", "--out", two / "t.txt"))
dark = canvas("area black | 60,1 240,1 240,11 60,11\nline a straight marks=| | 60,1 60,11\nline b straight marks=| | 240,1 240,11\nput c 3 120 ~0 ‘, ⏎6 ‘,\n")
call("make", "--dir", dark, "--bare", "--out", dark / "b.txt")
check("a dotted mark inside black is named", "[SUNK]" in call("tone", "--dir", dark, "--text", dark / "b.txt", "--out", dark / "t.txt"))
none = canvas("line a straight marks=| | 60,1 60,11\n")
call("make", "--dir", none, "--bare")
check("a plan without areas gives no tone", "no `area`" in call("tone", "--dir", none, "--text", none / "aa.txt", "--out", none / "t.txt"))

# on white nothing hangs, no two dotted lines side by side
d = canvas("line roof straight | 60,2.5 240,2.5\nline a straight nosnap | 150,2.6 150,8\nline b straight nosnap free | 200,2.6 200,8\n")
said = call("make", "--dir", d, "--bare")
check("a thread that ends in the air is named, one marked `free` is not", "[HANG] a:" in said and "[HANG] b:" not in said, said)
check("with tones nobody asks that", "[HANG]" not in call("make", "--dir", d, "--out", d / "t.txt"))
d = canvas("put a 2 100 ~0 ‘, ⏎6 ‘, ⏎6 ‘,\nput b 2 122 ~0 ‘, ⏎6 ‘, ⏎6 ‘,\n")
check("two dotted lines side by side", "[PAIR]" in call("make", "--dir", d, "--bare"))

# where an iris ends
import diary as DY
check("the corner behind a closed iris is not taken for its side", DY.closed(list("(沙)ミ")) == list("(沙)") and DY.closed(list("込(少)")) == list("(少)"), DY.closed(list("(沙)ミ")))
check("an iris without brackets stays whole", DY.closed(list("Vrり")) == list("Vrり"))
check("two irises of one build are let be", not DY.two_builds("()", "()") and DY.two_builds("V)", "(り"))

# jaws of the diary
gone = [t for t in ("込､", ")>｡", "＼__　＜", "＞＜", "＞　-く", "ｲ", ".ｲ", "イ", "_､イ", "＿_／", "＞.　_／", "＞　 -＜", ")>｡ 　＜", "＞　 __ 　＜") if F.strange(t)]
check("the jaws of the diary may be laid", not gone, gone)
check("bands and habit marks may not", all(F.strange(t) for t in ("-=ﾆ￣", "｀丶､", "_,.ィ´", "_,,.-‐´")))
off = [t for t in F.LEFT + F.RIGHT if F.strange(t)]
check("everything `T face` offers may be laid", not off, off)

# diary faces and forms
eye = lambda side, x, lines=2, row=4: {"side": side, "lid": row, "iris": row + lines - 1, "x": [x + 12, x + 36], "y": [row * 18 + 4, (row + lines) * 18 - 2], "lash": [[x, row * 18 + 5], [x + 22, row * 18 + 2], [x + 45, row * 18 + 5]], "low": [[x, row * 18 + 9], [x + 22, row * 18 + 7], [x + 45, row * 18 + 9]],
                                  "ring": [[x + 12, row * 18 + 6], [x + 12, (row + lines) * 18 - 8], [x + 24, (row + lines) * 18 - 3], [x + 36, (row + lines) * 18 - 8], [x + 36, row * 18 + 6]]}
kind = lambda rows, job: Y.read_type(f"open=usual corner=level gaze=middle lean=round lash=thick under=apart iris=mid shine=none rows={rows} job={job} => a calm eye with a plain lid, wide awake")
try:
    kind("2", 2)
except SystemExit as e:
    print("the kind of eye in this test is written wrongly:", e)
    raise
types = {"mood": "calm", "left": kind("2", 2), "right": kind("2", 2)}
d = canvas("put eyeL 4 100 ~0 斗劣ミ ⏎@10 Vり\nput eyeR 4 166 ~0 斗劣ミ ⏎@10 Vり ⏎@8 ´´\n", eyes=[eye("left", 100), eye("right", 166)], eye_types=types)
said = call("faces", "--dir", d)
check("four finished faces and what stands beside the eyes", (d / "faces.png").exists() and "under the left eye" in said and "left of the left eye" in said, said[:300])
said = call("faces", "--dir", d, "--rows=-3,-1")
check("rows over the eyes as well", re.search(r"R0[123] ", said) and not re.search(r"R0[6-9] ", said), said[:300])
said = call("make", "--dir", d, "--bare")
check("a missing corner and a missing lower lash are named, each at its eye", re.search(r"\[CORNER\] left eye without outer corner[^|\n]*lower lash", said) and re.search(r"(\| |\[CORNER\] )right eye without outer corner", said) and "lower lash" not in re.split(r"right eye without outer corner", said)[1].split(":")[0], said)
(d / "plan.txt").write_text("put eyeL 4 100 ~0 斗劣ミ ⏎@-12 込､ ⏎@20 ´´\nput irisL 5 110 ~0 Vり\nput eyeR 4 166 ~0 斗劣ミ ⏎@10 Vり　ﾉ ⏎@8 ´´\n", encoding="utf-8")
check("with both there is no such note", "[CORNER]" not in call("make", "--dir", d, "--bare", "--out", d / "b.txt"), call("make", "--dir", d, "--bare", "--out", d / "b.txt"))
(d / "plan.txt").write_text("put eyeL 4 100 ~0 斗劣ミ ⏎@-14 爻 ⏎@20 ´´\nput irisL 5 110 ~0 《沙\nput eyeR 4 166 ~0 斗劣ミ ⏎@10 代;;)　ﾉ ⏎@8 ´´\n".replace("irisL", "eyeLiris"), encoding="utf-8")
said = call("make", "--dir", d, "--bare", "--out", d / "c.txt")
check("a kanji alone in the outer corner is named", "`爻` stands alone in the outer corner of the left eye" in said, said)
check("two irises without a common side are named", "[TWO EYES]" in said and "`《 沙` | `代 )`" in said, said)
(d / "plan.txt").write_text("put eyeL 4 100 ~0 斗劣ミ ⏎@-12 込､ ⏎@20 ´´\nput eyeLiris 5 110 ~0 代;ｿ\nput eyeR 4 166 ~0 斗劣ミ ⏎@10 代;;)　ﾉ ⏎@8 ´´\n", encoding="utf-8")
said = call("make", "--dir", d, "--bare", "--out", d / "c.txt")
check("a pair of irises with one side in common is not, nor is `込`", "[TWO EYES]" not in said and "stands alone" not in said, said)
for words, need in ((["jaw"], "jaw chin"), (["hair", "ends"], "hair side"), (["bust"], "bust under"), (["hand"], "hands tip"), (["hair", "crown"], "hair crown")):
    said = call("forms", *words, "--out", d / "forms.png")
    check(f"forms {' '.join(words)}", need in said and "STOP" not in said, said[:200])
check("no Korean in what the forms print", not re.search("[가-힣]", "\n".join(Q.form_lines(Q.forms()))))
check("forms of something else", "forms of:" in call("forms", "wheel"))

# eyes of three rows
big = {"mood": "calm", "left": kind("3", 2), "right": kind("3", 2)}
d = canvas("put eyeL 4 100 ~0 ,,x劣芯ﾐx､ ⏎@10 んう沙 ⏎@8 乂;;ソ\n", eyes=[eye("left", 100, 3), eye("right", 166, 3)], eye_types=big)
said = call("eyeparts", "--dir", d)
check("an eye of three rows is explained, and marked as not confirmed", "NOT CONFIRMED" in said and "upper iris" in said and "STOP" not in said, said[-600:])
said = call("make", "--dir", d, "--bare")
check("only its lash row is asked for its job", not re.search(r"\[EYE TYPE\] R05", said), said)
high = Image.open(d / "aa.eyes.png").height
check("its sheet shows the row under the iris", high > 5 * 18 * 3, high)

# what is open
d = canvas("put eyeL 4 100 ~0 斗劣ミ\nline hairL | 40,1 40,8\n")
(d / "lines.md").write_text("- [x] eyes\n- [ ] jaw\n- [ ] hair\n- [ ] neck\n", encoding="utf-8")
said = call("steps", "--dir", d)
check("steps names the first thing that is missing and the open parts", "next: 3  line drawing" in said and "still open jaw, hair, neck" in said and "[x] 3  both eyes in the plan" in said, said)

# round 1: what is made of tone alone waits, long dotted edges get their solid line; round 2 sets it
d = canvas("area black | 60,1 200,1 200,11 60,11\nline a straight nosnap free | 60,1 60,11\nline b straight nosnap free fold=l | 200,1 200,11\nline c ladder nosnap | 100,2.5 150,5.5\nline d nosnap free loose=4 | 210,1 264,10\n")
said = call("make", "--dir", d, "--bare")
rows = read(d / "aa.txt")
check("a ladder waits for its tone", "come with `T tone`: c" in said and not any("-_" in s for s in rows), said[:400])
check("no fold on white", not any("=-" in s for s in rows), rows)
check("a long dotted edge is named with its solid line", re.search(r"\[DOTTED\] d R0\d-\d\d.*run dS /∧ \| 2\d\d,", said), said)
line = re.search(r"`(run dS /∧ \| [^`]+)`", said)
(d / "plan3.txt").write_text(line[1] + "\n", encoding="utf-8")
call("make", "--dir", d, "--bare", "--plan", d / "plan3.txt", "--out", d / "run.txt", "--fresh")
span = [int(v) for v in re.search(r"\[DOTTED\] d R(\d+)-(\d+)", said).groups()]
check("and that line can be made as it is printed", len(at(read(d / "run.txt"), "/∧")) >= span[1] - span[0], read(d / "run.txt"))
(d / "white.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
said = call("tone", "--dir", d, "--text", d / "white.txt", "--out", d / "toned.txt")
toned = read(d / "toned.txt")
check("the ladder comes with the tone", sum("-_" in s or "- _" in s for s in toned) >= 2, (said, toned))
check("the fold too, against its line, and once", sum("=-|" in s for s in toned) >= 4 and not any("=-=-" in s for s in toned), toned)
check("black is there", sum(bool(re.search("[ﾆニ]{4}", s)) for s in toned) >= 9, toned)
moved = [abs(p - q) for p, q in zip(at(rows, "|"), at(toned, "|"))]
check("the strokes of the line-art stay", max(moved) <= 1, moved)

# an end of a tone without a stroke
d = canvas("area black | 60,1 180,1 180,9 60,9\nline a straight nosnap free | 60,1 60,9\nline e open left=ﾆ=- nosnap | 180,1 180,9\n")
call("make", "--dir", d, "--bare")
(d / "white.txt").write_text((d / "aa.txt").read_text(encoding="utf-8"), encoding="utf-8")
call("tone", "--dir", d, "--text", d / "white.txt", "--out", d / "toned.txt")
toned = read(d / "toned.txt")
check("an open end closes the tone by fading", sum(s.endswith("ﾆ=-") for s in toned) >= 6 and all(E.width(s) <= 190 for s in toned), toned)

# hold: beside the plan or by its path, no row beyond the canvas; free for one end
d = canvas("put a 2 60 ~! ＼ ⏎@17 ＼\n")
call("make", "--dir", d, "--bare", "--out", d / "old.txt")
for name in ("old.txt", str(d / "old.txt")):
    (d / "plan2.txt").write_text(f"hold {name} 0-40\n", encoding="utf-8")
    said = call("make", "--dir", d, "--bare", "--plan", d / "plan2.txt", "--out", d / "new.txt", "--fresh")
    check("hold takes the file and stops at the last row", at(read(d / "new.txt"), "＼") == [60, 77], (said[-300:]))
d = canvas("line a straight nosnap free=top | 100,2 100,9\nline b straight nosnap free=foot | 200,2 200,9\n")
said = call("make", "--dir", d, "--bare")
check("free=top still names a foot in the air, free=foot does not", "[HANG] a:" in said and "[HANG] b:" not in said, said)

# the eyes over the line drawing
d = canvas("")
pic, art = d / "p.png", d / "l.png"
Image.new("RGB", (400, 300), (240, 200, 180)).save(pic)
Image.new("RGB", (800, 600), "white").save(art)
call("eyes", "--image", pic, "--lineart", art, "--box-l", "50,50,120,100", "--save", d / "eyes.json", "--out", d / "e1.png")
one = Image.open(d / "e1.png").size
call("eyes", "--image", pic, "--box-l", "50,50,120,100", "--save", d / "eyes2.json", "--out", d / "e2.png")
check("the drawing stands under the colour picture", one[1] > 1.3 * Image.open(d / "e2.png").size[1] and json.loads((d / "eyes.json").read_text(encoding="utf-8"))["image"].endswith("p.png"), one)

# what is left over of an eye: the floor under its rows, the lash over them
def planted(top, floor, cx=210, L=7, H=18):
    lid, y0, y1 = [(cx + dx, L * H + top + dy) for dx, dy in ((-24, 7), (-12, 1), (0, 0), (15, 2), (30, 9))], L * H + 10, (L + 2) * H + floor
    ring = [(cx - 14, y0), (cx - 17, (y0 + y1) / 2), (cx - 11, y1 - 5), (cx, y1), (cx + 11, y1 - 5), (cx + 17, (y0 + y1) / 2), (cx + 14, y0)]
    move = lambda ps, by: [(x + by, y) for x, y in ps]
    return {"eyes": [{"side": n, "lash": move(lid, by), "low": move([(x, y + 9) for x, y in lid], by), "ring": move(ring, by), "iris": [0, 0, 0, 0]} for n, by in (("left", -120), ("right", 0))]}


piece = lambda r, x, t, n="eye.r": {"name": n, "row": r, "x": x, "text": t, "more": []}
two = [piece(7, 186, ",ｨf羔ﾐx､"), piece(8, 193, "乂;;;ﾉ")]
said = lambda top, floor, more=(): [q for q in T.eye_glyphs(planted(top, floor), two + list(more)) if "[EYE REST]" in q]
check("rest: an eye inside its rows says nothing", not said(2, -2), said(2, -2))
check("rest: a floor of one or two dots says nothing", not said(2, 2), said(2, 2))
check("rest: a hanging floor is named", len(said(2, 5)) == 1 and "R09" in said(2, 5)[0], said(2, 5))
check("rest: a rising lash is named", len(said(-6, -2)) == 1 and "R06" in said(-6, -2)[0], said(-6, -2))
check("rest: both written, silent", not said(-6, 5, [piece(6, 190, "_,,二,,_"), piece(9, 200, "`'''")]))
check("rest: bangs in the row above serve too", not said(-6, -2, [piece(6, 180, "／￣￣￣＼", "bangs")]))
check("rest: a third row of the iris is no rest", not said(2, 14), said(2, 14))
check("rest: a lash row of its own is no rest", not said(-14, -2), said(-14, -2))
check("rest: the other eye, not drawn yet, is not named", all("(right)" in q for q in said(-6, 5)))
offers = Y.rest_offers(Y.FONT, [(x, 8 - abs(x - 20) / 2.5) for x in range(0, 41)], Y.REST_LOW)
check("rest: a deep floor gets deep marks, its ends high ones", offers[len(offers) // 2][4][0] in "ｰ冖ﾞ'" and offers[0][4][0] in "￣｀`~´\"", offers)

# how the lash row is shared between lash and iris
mix = lambda top: Y.lash_mix(Y.FONT, T.eye_points(planted(top, 0))[1])
got = {top: mix(top) for top in (6, 2, -2, -6, -7, -9)}
check("mix: where the lash ends, counted from its row", [round(got[t]["iris"]) for t in (6, 2, -2, -6)] == [3, 7, 11, 15] and all(got[t]["row"] == 7 for t in (6, 2, -2, -6)), got)
check("mix: four kinds, one after the other", len({got[t]["name"] for t in (6, 2, -2, -6)}) == 4, got)
check("mix: low strokes for a low lash, high ones for a high lash", got[6]["glyphs"][0] in "斧羔劣尖竿弃" and got[-2]["glyphs"][0] in "示勿芯", (got[6], got[-2]))
check("mix: no lash kanji for a row that is all iris", got[-6]["glyphs"] == [], got[-6])
check("mix: a lash that only touches the row belongs to the row above", got[-9]["row"] == 6 and got[-9]["iris"] == 0, got[-9])
check("mix: last level stroke of a kanji", [Y.last_bar(Y.FONT, g) for g in "芥示宍尖斧う"] == [2, 6, 8, 10, 11, None])
thin = planted(9, 0)
for q in thin["eyes"]:
    q["low"] = [(x, y + 7) for x, y in q["lash"]]
thin = Y.lash_mix(Y.FONT, T.eye_points(thin)[1])
check("mix: over a low thin lash no high level stroke", round(thin["top"]) == 9 and thin["glyphs"] and {"劣", "尖"} <= set(thin["glyphs"]) and not set("芥示宍羔竿") & set(thin["glyphs"]), thin)
order = Y.lash_mix(Y.FONT, T.eye_points(planted(1, 0))[1])["glyphs"]
check("mix: what fits both edges is named before what hangs from the lower one", order.index("羔") < order.index("劣"), order)
check("mix: a lash at the top of its row keeps them", got[2]["top"] <= Y.LOW_LASH and "羔" in got[2]["glyphs"], got[2])

print(f"{ok} passed, {bad} failed")
sys.exit(bool(bad))
