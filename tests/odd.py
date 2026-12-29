"""Unusual inputs: closed eyes, a wink, ranges the wrong way round, sixteen bits, an empty drawing, points beside the picture, texts of another editor. Every one gave a wrong answer without a word once. Run: py -3 -X utf8 tests/odd.py"""
import contextlib, io, json, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "aa-maker" / "scripts"))
import aa_tool as T, engine as E, watch as W
import numpy as np
from PIL import Image, ImageDraw

ok = bad = 0


def check(name, good, what=""):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    if not good:
        print("FAIL", name, "|", str(what)[:700])


def call(*words):
    out = io.StringIO()
    old, sys.argv = sys.argv, ["aa_tool.py", *map(str, words)]
    T.JUMPS.clear()
    T.GROUND.clear()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            T.main()
    except SystemExit as e:
        out.write(f"\nSTOP {e}" if e.code else "")
    finally:
        sys.argv = old
    return out.getvalue()


tmp = Path(tempfile.mkdtemp())
im = Image.new("RGB", (800, 700), "white")
q = ImageDraw.Draw(im)
q.ellipse((150, 60, 650, 640), outline="black", width=5)
q.line([(230, 330), (270, 305), (320, 300), (350, 312)], fill="black", width=10)
q.ellipse((265, 305, 325, 375), outline="black", width=6)
q.line([(450, 345), (480, 325), (520, 322), (565, 345)], fill="black", width=9)
im.save(tmp / "p.png")
OPEN = ("230,325,335 270,300,310 320,295,305 350,307,317", "265,325 266,350 280,372 295,375 312,370 324,350 325,325")
SHUT = "450,340,350 480,320,330 520,317,327 565,340,350"
LOOK = "open=usual corner=level gaze=middle lean=upright lash=usual under=dark iris=mid shine=none rows=2 job=2 => wide awake and calm, so job two"
DOWN = "open=closed corner=level bend=up lash=thin => she winks at the viewer with it, light"


def eyes(tag, *more, sides=("--is-l", LOOK, "--is-r", DOWN)):
    d = tmp / tag
    d.mkdir()
    call("eyes", "--image", tmp / "p.png", "--box-l", "210,270,370,400", "--box-r", "430,290,590,380", "--save", d / "e.json", "--out", d / "a.png")
    if sides:
        call("eyes", "--save", d / "e.json", "--mood", "a cheerful girl who winks", *sides)
    return d, call("eyes", "--save", d / "e.json", *more, "--out", d / "b.png")


# a wink
d, said = eyes("wink", "--lash-l", OPEN[0], "--iris-l", OPEN[1], "--lash-r", SHUT, "--lines", "2")
check("a wink is measured", "closed, its band" in said and "STOP" not in said and "[EYES]" not in said, said)
said = call("frame", "--eyes", d / "e.json", "--take", "1", "--down", "1", "--dir", d / "D")
meta = json.loads((d / "D" / "frame.json").read_text(encoding="utf-8")) if "STOP" not in said else {"eyes": []}
check("both eyes of a wink stand in the frame", [e.get("shut", False) for e in meta["eyes"]] == [False, True], said)
said = call("eyeparts", "--dir", d / "D")
check("the closed eye gets its own list", "right eye, closed: one line" in said and "left eye:" in said and (d / "D" / "eyeparts.right.png").exists(), said[-600:])
shut = next(e for e in meta["eyes"] if e.get("shut"))
r, x = shut["lid"], round(shut["lash"][0][0])
(d / "D" / "plan.txt").write_text(f"put eyeR {r} {x} ~! 乂;;;;;ノ\n", encoding="utf-8")
said = call("make", "--dir", d / "D", "--bare", "--fresh")
check("a closed eye that bends the other way is named", "[EYE TYPE] closed right eye" in said, said)
check("a closed eye is not asked for an outer corner", "[CORNER] right" not in said, said)
check("the faces of the list come for a wink too", "STOP" not in call("faces", "--dir", d / "D"))
# both closed; an iris that was forgotten
d, said = eyes("shut", "--lash-l", OPEN[0], "--lash-r", SHUT, sides=("--is-l", DOWN, "--is-r", DOWN))
check("two closed eyes give a size", said.count("closed, its band") >= 2 and "STOP" not in said, said)
said = call("frame", "--eyes", d / "e.json", "--take", "1", "--down", "1", "--dir", d / "D")
long = [e["lash"][-1][0] - e["lash"][0][0] for e in json.loads((d / "D" / "frame.json").read_text(encoding="utf-8"))["eyes"]]
check("their lines are as long as eyes of two rows", all(38 <= v <= 60 for v in long), long)
d, said = eyes("forgot", "--lash-l", OPEN[0], "--iris-l", OPEN[1], "--lash-r", SHUT, sides=("--is-l", LOOK))
check("a lash without an iris is asked about", "has a lash and no iris" in said, said)
# points that cannot be
both = ("--lash-l", OPEN[0], "--iris-l", OPEN[1])
check("eyes changed over", "changed over" in eyes("swap", "--lash-l", SHUT, "--lash-r", OPEN[0], "--iris-r", OPEN[1], sides=None)[1])
check("points beside the picture", "beside the picture" in eyes("far", "--lash-l", "9000,5,6 9100,5,6 9200,5,6", "--iris-l", OPEN[1], sides=None)[1])
check("an iris without height", "no height" in eyes("flat", "--lash-l", OPEN[0], "--iris-l", "265,325 280,325 325,325", sides=None)[1])
said = eyes("back", "--lash-l", " ".join(OPEN[0].split()[::-1]), "--iris-l", OPEN[1], sides=None)[1]
check("a lash read from right to left", "STOP" not in said and "left eye: iris" in said, said)
said = eyes("rows", *both, "--lines", "3", sides=("--is-l", LOOK))[1]
check("rows answered and rows measured differ", "answered was rows=2" in said, said)
# the frame
d, _ = eyes("frame", *both, sides=("--is-l", LOOK))
f = lambda *more: call("frame", "--eyes", d / "e.json", "--take", "1", "--dir", d / "D", *more)
check("--y with --eyes does not vanish", "STOP --scale, --turn and --y" in f("--y", "54"))
check("an eye above the canvas", "--down" in f("--down", "-14") and "STOP" in f("--down", "-14"))
check("an eye under the canvas", "outside the canvas" in f("--rows", "2"))
check("an eye right of the canvas", "--cols" in f("--cols", "20"))
(d / "boxes.json").write_text(json.dumps({"image": str(tmp / "p.png"), "boxes": {}}), encoding="utf-8")
check("a file without places", "holds no places yet" in call("frame", "--eyes", d / "boxes.json", "--take", "1", "--dir", d / "D"))
f("--down", "1", "--lineart", tmp / "p.png")
(d / "D" / "plan1.txt").write_text("put a 3 60 ~! |\n", encoding="utf-8")
check("a folder with any plan is not framed over", "already holds a plan" in f("--down", "2"))
# ranges and points of the commands
D = d / "D"
for word in ("12,9", "90,99", "9,9x"):
    check(f"--rows {word} is refused", "STOP" in call("left", "--dir", D, "--plan", D / "plan1.txt", "--rows", word, "--out", D / "l.png"))
check("--x the wrong way round", "smaller number first" in call("left", "--dir", D, "--plan", D / "plan1.txt", "--x", "300,100", "--out", D / "l.png"))
said = call("look", "--dir", D, "--rows", "9", "--out", D / "l.png")
check("one row is a range", "STOP" not in said and "Traceback" not in said, said)
check("a colour beside the canvas", "beside the canvas" in call("colour", "--dir", D, "9000,3"))
check("a point that is none", "is no point" in call("colour", "--dir", D, "100"))
check("a file that is not there", "there is no file" in call("cells", "--aa", D / "none.txt", "--rows", "1"))
# texts of another editor
text = "　　＼\n　　＼\n"
(D / "bom.txt").write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
said = call("cells", "--aa", D / "bom.txt", "--rows", "0,1")
check("a byte order mark moves no row", "\ufeff" not in said and said.count("22") >= 2, said)
(D / "jis.txt").write_bytes(text.encode("cp932"))
check("a text that is not UTF-8", "save it again as UTF-8" in call("cells", "--aa", D / "jis.txt", "--rows", "0,1"))
# pictures
g = np.asarray(im.convert("L")).astype(np.uint16) * 257
Image.fromarray(g).save(tmp / "deep.png")
check("sixteen bits stay grey", abs(np.asarray(T.picture(tmp / "deep.png")).astype(int) - np.asarray(im.convert("L").convert("RGB")).astype(int)).max() <= 1)
Image.new("L", im.size, 255).save(tmp / "white.png")
check("an empty drawing", "no dark line" in call("drawing", "--image", tmp / "p.png", "--lineart", tmp / "white.png", "--save", tmp / "fit.png", "--out", tmp / "o.png"))
check("a frame without a line says so", "no line at all" in call("frame", "--image", tmp / "p.png", "--lineart", tmp / "white.png", "--scale", ".3", "--dir", tmp / "empty"))
# the plan
def plan(text):
    (D / "p.txt").write_text(text, encoding="utf-8")
    return call("make", "--dir", D, "--plan", D / "p.txt", "--bare", "--fresh", "--out", D / "o.txt")


for text, word in (("line a losse=3 | 60,3.1 60,8.9", "`losse` (`loose`?)"), ("line a loose=x | 60,3.1 60,8.9", "wants a number"), ("area hair | 10,3 60,3", "three points"), ("line a | 60,72 60,162", "[OUT]"), ("leave @900 | the source has it, nobody needs it", "no found line @900"),
                   ("put a 3 60 ~0", "without a character"), ("put a 3 60 ~0 | ⏎@30", "without a character")):
    said = plan(text + "\n")
    check(f"`{text}` is answered", word in said, said)
(D / "face.json").write_text("{x", encoding="utf-8")
check("a broken face.json", "cannot be read" in plan("put a 3 60 ~! |\n"))
(D / "face.json").unlink()
# what one part of the tool offers another does not blame
said = call("eyeparts", "--dir", D)
check("eyeparts has offers", "left eye:" in said, said)
check("eyeparts says how lash and iris share the row", "over the iris: the lash ends" in said and "dots of iris under it" in said, said)
said = call("flat", "100,4 160,8")
check("a slope is no flat line", "STOP" in said and "`line`" in said, said)
check("a flat line stays one", "R04" in call("flat", "100,4.3 180,4.8"))
rows = "\n".join(plan("put edge 16 87 ~! ＼ ⏎@+17 ＼ ⏎@+30 ‘,\n").split("\n"))
check("the example of [STACK] stands to the dot", "[JOINT]" not in rows, rows)
check("a mark for a slope falls to the right side", "/`" not in W.for_slope(12).replace("V/`", "").replace("//", "") and "`＼`" in W.for_slope(17) and "`/`" in W.for_slope(-8), (W.for_slope(12), W.for_slope(17), W.for_slope(-8)))
print(f"{ok} passed, {bad} failed")
sys.exit(bool(bad))
