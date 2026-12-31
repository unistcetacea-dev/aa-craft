"""What a notice may say, and of what: two things are never read as one line, a limb is a limb, an answer names the thing that is missing. Run: py -3 -X utf8 tests/notice.py"""
import contextlib, io, json, re, shutil, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent / "skills" / "aa-maker"
sys.path.insert(0, str(SKILL / "scripts"))
import numpy as np
import aa_tool as T, engine as E, watch as W
from PIL import Image, ImageDraw

ok = bad = 0


def check(name, good, what=""):
    global ok, bad
    try:
        good, what = good() if callable(good) else good, what() if callable(what) else what
    except Exception as e:
        good, what = False, f"{type(e).__name__}: {e}"
    ok, bad = ok + bool(good), bad + (not good)
    if not good:
        print("FAIL", name, "|", str(what)[:600])


def call(*words):
    out = io.StringIO()
    old, sys.argv = sys.argv, ["aa_tool.py", *map(str, words)]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            T.main()
    except SystemExit as e:
        out.write(f"\nSTOP {e}" if e.code else "")
    except Exception as e:
        out.write(f"\nBROKEN {type(e).__name__}: {e}")
    finally:
        sys.argv = old
    return out.getvalue()


def page(pieces, n=24):
    """[(row, x, text)] -> the rows of a text"""
    rows = []
    for r in range(n):
        s = ""
        for _, x, t in sorted(p for p in pieces if p[0] == r):
            s += E.filling("none", x - E.width(s), not s) + t
        rows.append(s)
    return rows


def down(row, x, *blocks):
    """(mark, step, how often) one under the other"""
    out = []
    for t, d, n in blocks:
        for _ in range(n):
            out.append((row, x, t))
            row, x = row + 1, x + d
    return out


def tags(notes, tag):
    return [s for s in notes if s.startswith(f"[{tag}]")]


tmp = Path(tempfile.mkdtemp())
d = tmp / "d"
d.mkdir()
im = Image.new("RGB", (800, 864), "white")
ImageDraw.Draw(im).rectangle([200, 180, 340, 500], fill=(150, 150, 160))
im.save(d / "source.png")
(d / "frame.json").write_text(json.dumps({"cols": 400, "rows": 24, "px": 2}), encoding="utf-8")
(d / "lines.json").write_text("[]", encoding="utf-8")


def made(plan, *more):
    (d / "plan.txt").write_text(plan + "\n", encoding="utf-8")
    return call("make", "--dir", d, "--bare", "--fresh", "--out", d / "o.txt", *more)


# two things that stand near each other are two things
for t in ("'￣｀ ヽ", "￣￣｀ヽ =''^｀", "_､-─､ ,-─-､_"):  # a brow and a lock, a lock and the arch of a frill
    got = W.text(page([(2, 60, t)]), True)
    check(f"`{t}`: a blank nobody writes across parts two groups", not [s for s in got if "[MADE UP]" in s or "[RARE]" in s or t in s and "HABIT" not in s], got)
crease, end = [(r, 60, "_､-─､") for r in (3, 6, 9)], [(r, 60 + E.width("_､-─､"), ",-─-､_") for r in (3, 6, 9)]
near = lambda a, b: [s for s in tags(W.text(page(crease + end), True, (), {a: crease, b: end}), "RARE") if "､,-" in s]
check("two groups that touch are two where the plan has two names", lambda: not near("crease", "frillEnd") and near("crease", "crease2"), lambda: near("crease", "frillEnd"))
check("a made-up group beside another one is still named", tags(W.text(page([(2, 60, "｀''‐-､_ ⌒")]), True), "MADE UP"))
arm = down(2, 200, ("／", -17, 1), ("|", 0, 5), ("/", -8, 6), ("|", 0, 2))
check("back of the hand, wrist, forearm, elbow are no stair", not tags(W.text(page(arm), True), "TREADS"), tags(W.text(page(arm), True), "TREADS"))
stair = down(2, 200, ("|", 0, 3), ("/", -8, 3), ("|", 0, 3), ("/", -8, 3))
check("a line that stands up and leans twice is one", tags(W.text(page(stair), True), "TREADS"))
hem = [*down(2, 200, ("|", 0, 6)), (8, 200, "＼_|"), (9, 218, "|")]
check("a closed end `＼_|` is no line that turns back", not tags(W.text(page(hem), True), "TURNS"), tags(W.text(page(hem), True), "TURNS"))
wave = down(2, 200, ("＼", 16, 3), ("|", 0, 2), ("＼", 16, 3))
check("`＼ | ＼` on one line still is", tags(W.text(page(wave), True), "TURNS"))
two = {"hairL": wave[:4], "neckL": wave[4:]}
check("the same strokes under two names of a plan are two lines", lambda: not tags(W.text(page(wave), True, (), two), "TURNS") and tags(W.text(page(wave), True, (), {"hairL": wave[:4], "hairL2": wave[4:]}), "TURNS"))
tall = [(r, x, "|") for r in range(24) for x in (100, 160, 220)]
foot = lambda x, t: " ".join(tags(W.text(page([*tall, (7, 300, "|"), (8, 300, "|"), (9, x, t), (8, 360, "|"), (9, 360, "|")])), "ENDS"))
check("an end that its strokes close is not named as a line that stops, an open one is", "R09 x 300" not in foot(284, "＼|") and "R09 x 300" in foot(300, "|") and "R09 x 360" in foot(284, "＼|"), foot(284, "＼|"))
plan = lambda a, b: "\n".join([*(f"put {a} {r} 100 ~! |" for r in range(2, 6)), *(f"put {b} {r} 106 ~! |" for r in range(6, 10)), *(f"put side {r} 200 ~! |" for r in range(2, 10))])
one, other = made(plan("lockA", "lockA2")), made(plan("lockA", "neckL"))
check("a break of six dots inside one line is a joint, between a lock and a neck it is none", "[JOINT] R05-06" in one and "[JOINT]" not in other and "between two different lines" in other, (one, other))
f = tmp / "t.txt"
f.write_text("\n".join(page([(r, 100 + 8 * (r > 5) + 40 * k, "|") for k in range(4) for r in range(2, 18)])) + "\n", encoding="utf-8")
check("in a text alone two lines eight dots apart pass each other", "[JOINT]" not in (said := call("check", "--text", f)) and "between two different lines" in said, said)

# arms, legs, shoulders
for name, want in (("armLout", "limb"), ("armrunder", "limb"), ("shoulderL", "limb"), ("legR", "limb"), ("neckL", "limb"), ("왼팔", "limb"), ("armholeL", None), ("necklace", None), ("armor", None), ("sleeveL", "band"), ("armbandL", None)):
    check(f"`{name}` is {want}", lambda: W.kind(name) == want, lambda: W.kind(name))
said = made("# left arm\nput a1 3 100 ~! |\nput a2 4 100 ~! |")
check("a comment `# left arm` says what stands under it", "limb 2" in said and "known as no thing" not in said, said)
speck = [(3 + k, 100 + 6 * k, "‘,") for k in range(10)]
check("`‘,` at its own step through ten rows is right on a bare arm", not tags(W.text(page(speck), True), "DOTTED"))
steep = [(2 + k, 60 + 14 * k, "＼") for k in range(8)]
got = lambda: tags(W.text(page(steep), True, (), {"armL": steep}), "SQUEEZED")
check("squeezed slashes on an arm: the advice is for an arm", lambda: any("arm" in s and "cloth" not in s and "‘," in s for s in got()), got)
said = made("line armL taut | 100,2.5 120,8 190,14.5\nline capeL taut | 200,2.5 220,8 290,14.5")
check("`taut` on an arm is named, on a cape it is not", "[TAUT] armL" in said and "[TAUT] capeL" not in said, said)
source = Path(T.__file__).read_text(encoding="utf-8")
check("a zigzag is measured with the pen of the round without tone", re.search(r"E\.on_white\(bare\)[^\n]*\n[^\n]*\.zigzag\(\)", source), "")

# the frame: another line drawing is no other frame
pic, art, f2 = tmp / "pic.png", tmp / "art.png", tmp / "f2"
im.save(pic)
q = Image.new("RGB", im.size, "white")
ImageDraw.Draw(q).rectangle([200, 180, 340, 500], outline=(0, 0, 0), width=4)
q.save(art)
first = call("frame", "--image", pic, "--scale", "0.5", "--dir", f2)
(f2 / "plan.txt").write_text("line edge | @0\nput a 3 60 ~! |\n", encoding="utf-8")
(f2 / "face.json").write_text("{}", encoding="utf-8")
said = call("frame", "--image", pic, "--scale", "0.5", "--lineart", art, "--dir", f2)
check("the same numbers with a line drawing go on in the same folder", "STOP" not in said and (f2 / "lineart.png").exists() and (f2 / "face.json").exists(), said)
check("a plan that speaks of found lines by number is told that they are new", "[LINES]" in said and "plan.txt line 1" in said and (f2 / "lines.old.json").exists(), said)
said = call("frame", "--image", pic, "--scale", "0.5", "--dir", f2)
check("once more without naming the drawing: it still belongs to the frame", (f2 / "lineart.png").exists() and "[NO DRAWING]" not in said, said)
said = call("frame", "--image", pic, "--scale", "0.6", "--lineart", art, "--dir", f2)
check("another size is refused as before, and what differs is named", "STOP" in said and "scale 0.5 -> 0.6" in said, said)
source = Path(T.__file__).read_text(encoding="utf-8")
heads = {p.name: re.findall(r"(?m)^## (\d+[a-z]?)\.", p.read_text(encoding="utf-8")) for p in (SKILL / "references").glob("*.md")}
lost = [(m[1], m[2]) for p in (SKILL / "scripts").glob("*.py") for m in re.finditer(r"\b([a-z]+\.md) (\d+)", p.read_text(encoding="utf-8")) if m[1] in heads and heads[m[1]] and m[2] not in heads[m[1]]]
check("every chapter the tool points to exists, and the eyes are in eyes.md", not lost and "eyeparts --dir {d} (eyes.md" in source, lost)

# no image tool answers: the outlines the picture itself has
face_ = Image.new("RGB", (700, 700), (250, 225, 205))
q = ImageDraw.Draw(face_)
q.ellipse([120, 100, 580, 640], fill=(255, 240, 225), outline=(60, 40, 40), width=4)
q.line([(120, 300), (260, 180), (350, 330), (480, 170), (580, 330)], fill=(60, 40, 40), width=4)
q.rectangle([0, 0, 90, 700], fill=(120, 150, 220))
face_.save(tmp / "cel.png")
said = call("drawing", "--image", tmp / "cel.png", "--own", "--save", tmp / "own.png", "--out", tmp / "over.png")
got = np.asarray(Image.open(tmp / "own.png").convert("L")) < 128 if (tmp / "own.png").exists() else np.zeros((700, 700), bool)
near = lambda x, y: got[y - 4:y + 5, x - 4:x + 5].any()
check("crisp outlines are pulled out of the picture where they stand, a border of two colours is not", near(350, 101) and near(122, 370) and near(350, 328) and not near(90, 500) and "[BROKEN]" not in said, said)
from PIL import ImageFilter
soft = Image.effect_noise((700, 700), 60).filter(ImageFilter.GaussianBlur(5)).point(lambda v: max(0, min(255, (v - 128) * 6 + 128))).convert("RGB")
soft.save(tmp / "soft.png")
said = call("drawing", "--image", tmp / "soft.png", "--own", "--save", tmp / "own2.png", "--out", tmp / "over.png")
check("a picture without outlines is not passed off as a line drawing", "[BROKEN]" in said, said)
check("a drawing is one of the two", "STOP" in call("drawing", "--image", tmp / "cel.png", "--save", tmp / "own2.png", "--out", tmp / "over.png"))

# nearly level lines
flat = lambda *w: call("flat", *w)
for y, mark in ((3.05, "￣"), (3.45, "―"), (3.92, "＿")):
    said = flat(f"100,{y} 240,{y + .02}")
    check(f"a level line of 140 dots at height {y} is `{mark}` over and over", f"`{mark * 9}`" in said and "no group" not in said, said)
said = flat("100,5.9 180,5.5 240,5.1")
check("a long one that rises: level, one band, level", "＿_ -=ﾆ￣￣" in said, said)
said = flat("268,3.55 276,3.1 292,3.0 310,3.2 328,3.9")
check("one shallow arch that touches the row above stays one stretch", said.count(" dots)\n") == 1 or len(re.findall(r"(?m)^R\d+ x", said)) == 1, said)
said, beside = flat("390,8.4 400,8.5 410,8.7 419,8.95", "--bare"), flat("390,8.4 400,8.5 410,8.7 419,8.95")
check("a band says on white that it is two lines thick", re.search(r"`ﾆ=- _`.*two lines thick", said) and "two lines" not in beside, said)
check("`--bare` offers nothing that needs a tone", "ｈ" not in said and "STOP" not in said and "ｈ" in beside, said)
said = flat("100,5.05 180,5.4 260,5.95")
check("where no group lies on the whole the cut is named", re.search(r"two end to end, `[^`]+(`[^`]*)?` x=\d+ and", said), said)

# a small frame in two rows
said = "\n".join(W.text(["　　　　┌‐┐", "　　　 └‐┘"]))
check("the lower half of a frame that stands six dots aside is named with its place, a frame to the dot is not", "its place is x 44" in said and "[SPRUNG]" not in "\n".join(W.text(["　　　　┌‐┐", "　　　　└‐┘"])), said)

# few width dots
even = ["　" * (k % 3 + 1) + "|　　　|　　　|　　　|" for k in (0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1)]
crooked = [("　", "　 ")[k % 2] + "|　　　|　　　|　　　|" for k in range(16)]
check("few width dots are no fault while the strokes keep their step, and are one where they do not", "pushed aside" not in "".join(T.with_dots(even)) and "0 of 100" in "".join(T.with_dots(even)) and "pushed aside" in "".join(T.with_dots(crooked)), (T.with_dots(even), T.with_dots(crooked)))

# small commands
(tmp / "c.txt").write_text("　　　-''\"~　　|:::::::::|　　.　 l　_ -=ﾆ￣　:i:i:i:/ .\n　　_､-''~　　=- _|ﾆﾆﾆﾆ|\n", encoding="utf-8")
said = call("cells", "--aa", tmp / "c.txt", "--rows", "0,1")
check("`T cells` leaves no `-` out and still names the tones", all(v in said for v in ("33 `-''\"~`", "(hair 27)", "`_ -=ﾆ￣`", "(dense", "22 `_､-''~`", "`=- _|`", "(black")), said)
check("`T show O1` is O01", "no work" not in call("show", "O1", "--out", tmp / "s.png") and "no work" not in call("show", "[O1]", "--out", tmp / "s.png"))
check("`T find` takes --dir like the others", "unrecognized" not in call("find", "hand", "--dir", tmp, "--out", tmp / "s.png"))
e = tmp / "steps"
e.mkdir()
(e / "lines.md").write_text("The mouth is missing in the line drawing.\n", encoding="utf-8")
said = call("steps", "--dir", e)
check("a word about the line drawing is no reading of the picture", "[ ] 5  lines.md" in said and "[ ] 5  its list" in said, said)
(e / "lines.md").write_text("[x] jaw [ ] hair | [ ] neck [ ] arm\n\nhairpin > side lock > cheek\n", encoding="utf-8")
said = call("steps", "--dir", e)
check("parts in one line are parts, and the order of the things is seen", "[x] 5  lines.md" in said and "[x] 5  its list" in said and "still open hair, neck, arm" in said, said)

# the reading of a stage holds what its job asks for
stages = HERE.parent / "project" / "build.py"
if stages.exists():  # a setup of its own beside the skill, not handed on with it
    import importlib.util
    spec = importlib.util.spec_from_file_location("build", stages)
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    check("who names the marks of the first round has the table for white", "## 2. Which mark, on white" in build.packs()["2-read"])

# a piece nobody writes is left out whole, the rest is drawn, and that is said first and last
old = "put a 3 60 ~! |\nput a2 4 60 ~! |"
made(old)
said = made("put a 3 60 ~0 `ー-､ ⏎+0 ＼\nput b 5 60 ~0 ｀''‐-､_\nput c 7 60 ~! |")
drawn = (d / "o.txt").read_text(encoding="utf-8").split("\n")
first, last = (said.strip().split("\n")[k] for k in (0, -1))
check("one made-up group does not keep the plan from being drawn", "|" in drawn[7] and "[NOT MADE]" not in said, (drawn[3:8], said))
check("nothing of its piece is drawn, not the good row either", not "".join(drawn[3:7]).strip(" 　.:"), drawn[3:8])
check("what is left out is said in the first line and in the last", all("[NOT DRAWN]" in v and "a R03-04" in v and "b R05" in v and "c R07" not in v for v in (first, last)), (first, last))
check("all of them are named at once, with the marks nobody writes", all(f"\n{n} R" in said for n in "ab") and "\nc R07" not in said and "(`ー-､`)" in said, said)
check("a plan of finished groups says nothing of it", "[NOT DRAWN]" not in made("put c 7 60 ~! |"))
said = made("put a 3")
check("a plan that cannot be read says that the text lying there is the old one", "[NOT MADE]" in said and "o.txt" in said and "earlier round" in said, said)
same = d / "same.txt"
same.write_text("put c 7 60 ~! |\n", encoding="utf-8")
said = call("make", "--dir", d, "--plan", same, "--out", same.with_suffix(""))
check("plan and text of one name: told so, not that an old text lies there", "[NOT MADE]" in said and "the plan itself" in said and "earlier round" not in said and same.read_text(encoding="utf-8") == "put c 7 60 ~! |\n", said)
said = made(old, "--like", d / "o.9.txt")
check("`--like` with a text that is not there: it says so loudly, and which rounds there are", "[NOT MADE]" in said and "o.txt" in said.split("newest rounds there:")[-1], said)
(d / "o.txt").unlink()
check("without an old text nothing is said about one", "[NOT MADE]" not in made("put a 3"))

# the width dots `make` sets by itself: beside a small mark of the face each is named, with the way out; beside an edge they are counted
gap = lambda said: next((v for v in said.split("\n") if v.startswith("[GAP]") and "set by `make`" in v), "")
plan = "put lash 3 60 ~! |\nput nose 3 {} ~! '\nput lock 3 160 ~! |"
said = made(plan.format(82))
got = gap(said)
check("a silent width dot beside the nose is named with both neighbours", ":" in (d / "o.txt").read_text(encoding="utf-8") and "R03 x 64 lash `|` – nose `'` 19 dots" in got, (got, said))
moved = re.search(r"nose ([+-]\d)\b", got)
check("the move it names leaves no dot", bool(moved) and not gap(made(plan.format(82 + int(moved[1])))), (got, moved and gap(made(plan.format(82 + int(moved[1]))))))
got = gap(made("put nose 3 85 ~! '"))
check("85 goes inside a row and not at its start, and it says why", "row start" in got and "85 dots" in got and "no row begins with a halfwidth blank" in got and E.spare(85) and not E.spare(85, True), got)
said = made("line one | 60,2 60,8\nline two | 90,2 90,8")
check("between two lines the dot stays: counted, no notice", not gap(said) and re.search(r"an edge keeps its step: [1-9]\d* between two lines", said), said)

# the map: a line is asked stretch by stretch, with the marks of its round
(d / "plan.txt").write_text("line armLout | 137,2.05 140,2.5 148,3.5 155,4.5 162,5.5 174,6.5 190,7.5 198,7.9\nline armRout | 300,2 303,3 306,4 310,5 314,6 316,7 314,8 309,9 302,10\nline fold | 60,12.1 82,13.9\n", encoding="utf-8")
white, toned = call("map", "--dir", d, "--bare", "--out", tmp / "map.png"), call("map", "--dir", d, "--out", tmp / "map.png")
row = lambda said, name: next((s.split(" = ")[1] for s in said.split("\n") if s.startswith(f"  {name} ")), "")
check("four rows at 7 and two at 15 are two stretches, not one slope of 10", "‘, ‘, ‘, " in row(white, "armLout") and "＼ ＼" in row(white, "armLout") and not re.search(r"between two marks[^:]*armLout", white), white)
check("on white the map offers no `ﾔ`, and beside tone it does", row(white, "armRout") and "ﾔ" not in white and "ﾔ" in row(toned, "armRout"), (white, toned))
check("a line of two rows has its dots a row as well", re.search(r"  fold R12-13: 12 12 = ", white), white)
check("no lone `√` before open white on the edge of cloth", "√" not in row(call("map", "--dir", d, "--bare", "--out", tmp / "map.png") if (d / "plan.txt").write_text("line capeR | 316,3 314,4 309,5 302,6 294,7\n", encoding="utf-8") else "", "capeR"))

print(f"{ok} passed, {bad} failed")
sys.exit(bool(bad))
