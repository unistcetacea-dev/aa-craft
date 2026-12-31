"""`T plain`: no thin blanks left, nothing a board swallows, no stroke, word or tag lost, edges and frames still in one line, and nobody calls it unasked."""
import contextlib, io, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "skills" / "aa-maker" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import aa_tool as T, plain as P, scene as S

ok = bad = 0
tmp = Path(tempfile.mkdtemp())


def check(name, good, what=""):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    if not good:
        print("FAIL", name, "|", str(what)[:700])


def call(*words):
    out = io.StringIO()
    old, sys.argv = sys.argv, ["aa_tool.py", *map(str, words)]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            T.main()
    except SystemExit as e:
        out.write(f"\nSTOP {e}" if e.code else "")
    finally:
        sys.argv = old
    return out.getvalue()


def text(rows):
    """rows of (x, signs) written with thin blanks, to the dot"""
    out = []
    for row in rows:
        x, t = 0, ""
        for at, signs in row:
            t += S.gap(at - x) + signs
            x = at + sum(map(S.adv, signs))
        out.append(t)
    return out


def places(line, signs):
    return [x for x, c, _ in P.cells(line)[0] if c in signs]


def bare(t):
    return P.BARE.sub("", re.sub(r"\[[^\]]*\]", "", t))


# gaps
check("a gap of 1, 2, 4 or 7 dots has no ordinary writing", all(P.blanks(w) is None for w in (1, 2, 4, 7)))
for w in range(5, 90):
    if q := P.blanks(w):
        check(f"{w} dots of blanks are {w} wide, no two halfwidth together", sum(map(S.adv, q[1])) == w and "  " not in q[1], q)
    for a, b in ((None, "stroke"), ("stroke", "stroke"), ("kanji", "run")):
        if q := P.fill(w, w, a, b):
            check(f"a gap of {w} between {a} and {b} comes out", sum(map(S.adv, q[1])) == w and not re.search("  |[^ .　]", q[1]) and not (a is None and q[1][:1] == " "), q)
check("what touched stays together", P.fill(3, 0, "stroke", "stroke") is None and P.fill(0, 0, "stroke", "stroke")[1] == "")
check("in a calm box a dot costs three times as much", P.fill(8, 8, "stroke", "stroke", True)[0] > P.fill(8, 8, "stroke", "stroke")[0] * 2)

# reading
row = P.cells("[clr red red]｜[/clr]　그 말이 맞다.　:::　. . . .")[0]
check("a tag stays with the sign behind it", row[0] == (0, "｜", "[clr red red]") and row[1][2] == "[/clr]", row[:2])
check("the blank between two words is kept as it is", [c for _, c, _ in row[1:9]] == list("그 말이 맞다."), row)
kinds = [(q.kind, q.n) for q in P.items(row)]
check("a tone is one piece, close or spaced", kinds[-2:] == [("run", 0), ("dots", 4)], kinds)
check("so is one of spaced colons", [(q.kind, q.t, q.n) for q in P.items(P.cells(": : : : :")[0])] == [("dots", ":", 5)])

# a figure: two walls, a slope, a frame, a tone, a speech
rows = [[(33, "┏"), (257, "┓")]] + [[(33, "┃"), (62 + 17 * k, "＼"), (229 + k % 2, ":::::"), (257, "┃"), (283, "|"), (311, "|"), (401 - 8 * k, "/")] for k in range(9)] + [[(33, "┗"), (257, "┛")], [(41, "아니, 그건 아니다")]]
thin = text(rows)
new, got = P.write(thin, 1.5, starts=1)
check("no thin blank is left", not P.THIN & set("".join(new)), new)
check("nothing a board swallows", not [t for t in new if "  " in t or t.startswith(" ")], new)
check("strokes and words are the same", [bare(t) for t in new] == [bare(t) for t in thin])
check("the speech keeps its blanks", new[-1].strip(" 　.") == "아니, 그건 아니다", new[-1])
for name, sign, n in (("the frame", "┃", 2), ("the walls", "|", 2)):
    q = [places(t, sign) for t in new if sign in t]
    check(f"{name} stands in one line", all(len({p[k] for p in q}) == 1 for k in range(n)), q)
for sign, step in ("＼", 17), ("/", -8):
    q = [places(t, sign)[0] for t in new if sign in t]
    check(f"a slope of {sign} keeps its step but for a dot or two", all(abs(b - a - step) <= 2 for a, b in zip(q, q[1:])) and sum(b - a == step for a, b in zip(q, q[1:])) >= 5, q)
check("nothing goes further than it may", all(abs(d) <= P.FAR for row in got.d for d in row))
check("the words about it count every stroke", re.match(r"strokes and kanji: \d+ of \d+ where they were", P.said(thin, new, got)[0]), P.said(thin, new, got))
again, _ = P.write(new, .3, starts=1)
check("a text that is plain already stays to the letter", again == new, [q for q in zip(new, again) if q[0] != q[1]])
far = ["／￣￣＼"] + text([[(97, "/"), (180, "＼")], [(89, "/"), (197, "＼")], [(81, "/")]])
new1, cut = P.write(far, .3, starts=1)
check("a first row whose blanks were swallowed is said", any("[FIRST ROW]" in t for t in P.said(far, new1, cut)))

# colour
tags = [f"[clr #d11 #d11]{t}[/clr]" if k == 0 else t.replace("＼", "[clr #06c #06c]＼[/clr]") for k, t in enumerate(thin)]
new2, _ = P.write(tags, .3, starts=1)
check("colour places stay round their signs", all(re.search(r"\[clr #06c #06c\]\.*＼\.*\[/clr\]", a) for a, b in zip(new2, tags) if "＼" in b) and new2[0].strip(" 　.").startswith("[clr #d11 #d11]┏"), new2[:3])

check("a dot takes the colour of its stroke", P.joined(".　.", "[/clr][clr a a]／") == ".[/clr]　[clr a a]./" .replace("/", "／").replace("[／clr]", "[/clr]") and P.joined("　", "[/clr]／") == "[/clr]　／" and P.joined("　.", "[") == "　.[")

# the command
f = tmp / "a.txt"
f.write_text("\n".join(thin), encoding="utf-8")
out = call("plain", "--text", f, "--seconds", ".5", "--calm", "3-5 x 60-120")
made = tmp / "a.plain.txt"
check("the command writes beside the text and draws the board", made.exists() and (tmp / "a.plain.board.png").exists() and "as before" in out and "STOP" not in out, out)
check("the text it came from is untouched", f.read_text(encoding="utf-8") == "\n".join(thin))
check("four starts lose nothing either", [bare(t) for t in made.read_text(encoding="utf-8").split("\n")] == [bare(t) for t in thin])
check("it writes over nothing unasked", "STOP" in call("plain", "--text", f, "--seconds", ".2"))
check("a box it cannot read is refused", "STOP" in call("plain", "--text", f, "--out", tmp / "b.txt", "--calm", "the face") and not (tmp / "b.txt").exists())

# only when the user asks
callers = [p.name for p in SCRIPTS.glob("*.py") if p.name != "plain.py" and re.search(r"^\s*(?:import|from)\b.*\bplain\b|plain\.write", p.read_text(encoding="utf-8"), re.M)]
check("nothing but its own command calls it", callers == ["aa_tool.py"], callers)
check("scenes still come with thin blanks", S.gap(7) and set(S.gap(7)) & P.THIN, S.gap(7))
for doc in (HERE.parent / "skills/aa-maker").rglob("*.md"):
    for line in doc.read_text(encoding="utf-8").split("\n"):
        if "`T plain" in line:
            check(f"{doc.name} says that it waits for the user's word", "only when the user asks" in line, line)

print(f"{ok} passed, {bad} failed")
sys.exit(bool(bad))
