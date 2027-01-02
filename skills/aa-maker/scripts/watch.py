"""Faults that the texts of the skill name, looked for in what was drawn. Notices, never refusals: where the source really has it, it stays.

text(rows)    what can be seen in a finished text alone, whoever wrote it: `make`, `tone`, `table`, `seat`, `tidy`, `check`
things(put)   what is a fault only in one kind of thing: hair, bust, hand, ribbon and sleeve, frill, nose, mouth, eyes. The kind is read off the NAME of a line or piece
"""
import json
import re
from functools import lru_cache

import checks as C
import engine as E
import flat as L
import sweep as V
import small as N
import manner as M
import overlook as O

ROW = E.ROW
SLOPES = json.loads((E.RES / "diary_slopes.json").read_text(encoding="utf-8"))["groups"]  # group -> [step, step, works, works that repeat it, longest run]
SLOPES |= {"｀丶､": [27, 30, 36, 18, 3], "_､-''~": [-34, -32, 31, 10, 3], "ﾔ": [3, 3, 39, 27, 9]}
LEAN = {"|": 0, "l": 0, "√": -3, "/": -8, "／": -17, "‘,": 6, "V/": 6, "/∧": 7, "‘i,": 8, "`､": 11, "｀､": 11, "＼": 17}
UP = str.maketrans("lｌ", "||")

# what a name says: the first letters, or the word behind a `:`
KINDS = {"hair": r"hair|bang|fringe|lock|strand|crown|tail|braid|curl|ahoge|tuft|parting", "bust": r"bust|breast|chest|boob", "hand": r"hand|finger|fing|thumb|palm|fist",
         "band": r"rib(?!cage)|bow(?!l)|sleeve|cuff|collar|lapel", "frill": r"frill|lace|ruffle|hem", "nose": r"nose", "mouth": r"mou|lip", "eye": r"eye",
         "limb": r"((up|upper|fore|low|lower)?(arm(?!ou?r|hole|band|let)|leg|thigh|calf|shin|knee|elbow|ankle|wrist|neck(?!lace|line|tie|er))|shoulder)(?!.*(strap|band|lace|cuff|ring|sock))"}


OTHER = r"face|jaw|chin|cheek|neck|shoulder|arm|leg|knee|thigh|foot|feet|skirt|dress|body|ear|horn|hat|cap|crystal|tone|ornament|pin|belt|strap|choker|waist|coat|shirt|cloth|fold|eye|brow"
CLOTHES = "shirt collar sleeve cuff coat skirt cloth fold strap belt hem"  # told to whoever has a piece that is known as nothing
KOREAN = {"hair": "머리(?!띠)|앞머리|가닥|땋은|정수리", "bust": "가슴", "hand": "손(?!목)|손가락", "band": "리본|소매|옷깃", "frill": "프릴|레이스", "nose": "코", "mouth": "입",
          "limb": "팔(?!찌)|다리|어깨(?!끈)|허벅지|종아리|정강이|무릎|손목|발목|(?<![가-힣])목(?![가-힣]*(?:걸이|둘레|선|띠|록))"}
UNDER = {}  # name of a piece in small letters -> the thing the comment above it names: one of KINDS, or `=neck`, a word for one without rules of its own


def headed(line):
    """the one thing a comment line of a plan names (`# ---- side locks left`, `# left hand`), None when it names two things or none"""
    words = re.findall(r"[a-z]+", line.lower())
    found = {k for k, p in KINDS.items() for w in words if re.match(p, w)} | {k for k, p in KOREAN.items() if re.search(p, line)}
    return found.pop() if len(found) == 1 and not any(re.match(OTHER, w) and not any(re.match(p, w) for p in KINDS.values()) for w in words) else None


def called(name):
    """the thing a name says by itself"""
    for part in [name, *re.split(r"[:_.]", name)[1:]]:
        for k, p in KINDS.items():
            if re.match(p, part.lower()):
                return k
    return headed(name) if re.search("[가-힣]", name) else None


def kind(name):
    under = UNDER.get(name.lower())
    return called(name) or (under if under in KINDS else None)


def heading(line):
    """what a comment line says of the pieces under it: one of KINDS, `=neck` for another thing, None when it names two things or none"""
    words = re.findall(r"[a-z]+", line.lower())
    other = next((w for w in words if re.match(OTHER, w)), None)
    return headed(line) or ("=" + other if other and not any(re.match(p, w) for p in KINDS.values() for w in words) else None)


def plain(name):
    """a jaw, a skirt, a hat: name or comment say what it is, and there are no rules for it beside those of every line"""
    return kind(name) is None and (name.lower() in UNDER or any(re.match(OTHER, p.lower()) for p in [name, *re.split(r"[:_.]", name)[1:]]))


def limb(name):
    """an arm, a leg, a neck: without a word about `loose` its line stands exactly (3), so that the swell of the form stays. A shoulder is asked like them, but its line may be cloth"""
    return kind(name) == "limb" and not re.match("shoulder|어깨", name.lower())


def whose(named):
    """(row, x) -> the name of the plan that stands there, None = nobody knows. named = {name: [(row, x, text)]}"""
    at = {}
    for n, v in (named or {}).items():
        for r, x, t in v:
            at.setdefault(r, []).append((x, x + E.width(t), n))
    return lambda r, x: next((n for a, b, n in at.get(r, ()) if a <= x < b), None)


def one_edge(a, b):
    """do two names of a plan mean one edge? `hairMid` and `hairMidLow`, `rib` and `rib2`; the pieces of a jaw. None = nobody knows"""
    if a is None or b is None:
        return None
    s, t = (re.sub(r"[\d'_]+$", "", n.lower()) for n in (a, b))
    return s.startswith(t) or t.startswith(s) or all(re.match("jaw|chin|cheek", n) for n in (s, t))


def soft(name):
    """hair, ribbon, bow and sleeve: their corners take no `＞ ＜`"""
    return kind(name) in ("hair", "band")


# --- a text by itself ---------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def glyphs(row):
    """[(character, x)] without blanks and tone"""
    out, x = [], 0
    for ch in row:
        if ch not in " 　.:;ｉi・":
            out.append((ch, x))
        x += E.width(ch)
    return out


@lru_cache(maxsize=None)
def pens(ch):
    """where the pen touches the top and the bottom of a glyph: every leg by itself, `八` has two of each"""
    ys, xs = E.ink(ch)
    out = []
    for y in (ys.min(), ys.max()) if len(ys) else ():
        legs = []
        for x in sorted(xs[ys == y].tolist()):
            if legs and x - legs[-1][-1] <= 2:
                legs[-1].append(x)
            else:
                legs.append([x])
        out.append(tuple(sum(q) / len(q) for q in legs))
    return tuple(out) or ((), ())


GROUP = re.compile(r"[_＿\-－‐￣ｰ=ﾆ／＼/～~､丶｀`'\"´^⌒〕iｉトｯ｡,<＜)>＞≧s]+(?: [_＿\-－‐￣=ﾆ'～､|]+)*")
MADE_STEP = re.compile(r"[_＿]+ ?[／/]|[／/]￣+|￣{2,}[-‐_＿]+|￣[-‐]＿+|[-‐_＿]+￣{2,}|＼ ?[_＿]+|￣{2,}＼")  # a flat piece glued to a slash or to another flat piece


def steps(rows):
    """[(first row, x, group, rows, dots a row)]: one shallow group row under row at a slope it does not have"""
    at = [[(E.width(s[:m.start() + m.group().index(g)]), g) for m in GROUP.finditer(s) for g in [m.group().strip(" .,")] if len(g) > 1 and re.search("[_＿￣～⌒丶＜=]", g)] for s in rows]
    used, out = set(), []
    for r, row in enumerate(at):
        for x, g in row:
            own = SLOPES.get(g)
            if (r, x) in used or not (own or MADE_STEP.fullmatch(g)):
                continue
            wide, q, z, run = E.width(g), r, x, []
            while q + 1 < len(at):
                near = [y for y, h in at[q + 1] if h == g and 4 < abs(y - z) <= wide + 12 and (not run or (y - z) * run[-1] > 0 and abs(y - z - run[-1]) <= max(6, wide // 4))]
                if not near:
                    break
                y = min(near, key=lambda y: abs(y - z))
                run.append(y - z)
                q, z = q + 1, y
                used.add((q, z))
            if len(run) > 1:
                d = sorted(run)[len(run) // 2]
                if not own or not min(own[:2]) - 3 <= d <= max(own[:2]) + 3:
                    out.append((r, x, g, len(run) + 1, d))
    return out


BOXED = re.compile(r"[|｜][_＿]+|[_＿]+[|｜]|￣+[|｜]|[|｜]￣+")


def boxes(rows):
    """[(first row, x, piece, rows, dots a row)]: `|＿` or `￣|` three rows and more, each one further aside: a slope built of steps with right angles"""
    at = [[(E.width(s[:m.start()]), m.group()) for m in BOXED.finditer(s)] for s in rows]
    used, out = set(), []
    for r, row in enumerate(at):
        for x, t in row:
            run = [x]
            while (r + len(run) - 1, run[-1]) not in used and r + len(run) < len(at):
                near = [y for y, u in at[r + len(run)] if u == t and 4 < abs(y - run[-1]) <= E.width(t) + 9 and (len(run) < 2 or abs(y - 2 * run[-1] + run[-2]) <= 5)]
                if not near:
                    break
                used.add((r + len(run) - 1, run[-1]))
                run.append(min(near, key=lambda y: abs(y - run[-1])))
            if len(run) > 2:
                out.append((r, x, t, len(run), round((run[-1] - run[0]) / (len(run) - 1))))
    return out


def for_slope(d, solid=False):
    """groups with this step, those whose own step it is before those one dot off, the most used first; solid = without those that are made of dots"""
    if abs(d) < 3:
        return "`|`" if abs(d) < 1 else "`|` in one block on one x, then one turn"
    fit = sorted((not min(v[:2]) <= d <= max(v[:2]), -v[2], g) for g, v in SLOPES.items() if min(v[:2]) - 1 <= d <= max(v[:2]) + 1 and v[2] >= 8 and not (solid and set(g) & set("‘｀`､ﾟ｡′ﾞ丶、")))
    side = " (`V/` for the left edge of a thing, `/∧ ∧ /,` for the right one)" if any(g in ("V/", "/∧", "∧", "/,") for *_, g in fit[:5]) else ""
    return " ".join(f"`{g}`" for *_, g in fit[:5]) + side or "none: split the line with one row of another slope"


# How finished pictures take a line of five rows and more, on white, whose slope lies between two plain marks (244 lines of the diary and 37 of the master; seven of eight never come back to a mark they left)
GENTLE = "no chain of `l`. `|` in one block on one x and the lean into ONE turn, {} (the line may leave the source by 8 dots in the middle of a block); an arm, a leg, bare skin: blocks of `|` with one `l` or two between them, `| | | l l | | l l |`"
BETWEEN = ((1.2, 2.99, GENTLE.format("`| | | | ＼ |` or `‘, ‘, | | | |`")),
           (-3.59, -1.2, GENTLE.format("`/ / / | | | | |` or `| | | | | / /`") + "; 3 a row with a tone of 16 dots at its right: `√` under `√`"),
           (3, 6.4, "the right edge of a thing, straight and long: `/,` at 5 a row, up to 14 rows (toothed: no stroke of it lies along the line); a thin line alone on white: `‘,` at 6. It bends: one turn, `＼ ‘, |` or `| 八 ＼`"),
           (8.6, 14, "no solid mark lies so in any work. One turn, each mark in one block: `＼ ＼ ‘, |`, `` ＼ ＼ `､ | ``, `| 八 ＼ ＼`; dead straight and alone on wide white `` `､ `` at 11, the same in every row to the dot"),
           (-6.4, -3.6, "straight, with open white at its left: `_7` at 5 a row, solid, up to 11 rows; 3 to 4 a row `√`. It bends, or lines cross it: one turn, `/ / |`, `/ / ′ |` or `| / /`"),
           (-14, -9.4, "no mark lies so in any work. One turn, each mark in one block: `／ ／ / / /` when it grows steeper downwards, `/ / / ／ ／` when it opens"))


def between(d):
    """what finished pictures do with a line of d dots a row on white, when no plain mark has this slope; empty when one has"""
    return next((say for a, b, say in BETWEEN if a <= d <= b), "")


def chains(rows, named=None):
    """lines that run down the rows, whatever they are made of: [[(row, x, mark)]]; with the names of a plan none goes on from one of its edges into another"""
    import tidy as D  # tidy imports the counting modules; late, so that this one stays light
    marks, name = [D.Row(s).marks() for s in rows], whose(named)
    down = {(r, i): j for (r, i), j in D.links(marks).items() if not named or one_edge(name(r, marks[r][i][0]), name(r + 1, marks[r + 1][j][0])) is not False}
    low = {(r + 1, j) for (r, i), j in down.items()}
    out = []
    for r, row in enumerate(marks):
        for i in range(len(row)):
            if (r, i) not in low:
                q = [(r, i)]
                while (j := down.get(q[-1])) is not None:
                    q.append((q[-1][0] + 1, j))
                out.append([(a, marks[a][b][0], marks[a][b][3]) for a, b in q])
    return out


def turned_back(run):
    """`＼ | ＼` or `| ＼ |` (`／` as well): up to three rows of one mark between two blocks of the other, five rows of it together, two at each side: a single mark at the foot is the next line or a closed end (`＼_|`). 26 of 362 works of the diary have one such line, none of the master's.
    Or two rulers with a knee: five rows and more of `|` right on five and more of `＼`, 5 of 268 such lines. (first row, last row, x, marks, which)"""
    blocks = []
    for r, x, t in run:
        t = t.translate(UP)
        if blocks and blocks[-1][0] == t:
            blocks[-1][3] += 1
        else:
            blocks.append([t, r, x, 1])
    for a, b, c in zip(blocks, blocks[1:], blocks[2:]):
        if a[0] == c[0] and {a[0], b[0]} in ({"|", "＼"}, {"|", "／"}) and b[3] <= 3 and a[3] + c[3] >= 5 and min(a[3], c[3]) > 1:
            return a[1], c[1] + c[3] - 1, a[2], " ".join(f"{t} x{n}" for t, _, _, n in (a, b, c)), "back"
    for a, b in zip(blocks, blocks[1:]):
        if {a[0], b[0]} in ({"|", "＼"}, {"|", "／"}) and min(a[3], b[3]) >= 5:
            return a[1], b[1] + b[3] - 1, a[2], " ".join(f"{t} x{n}" for t, _, _, n in (a, b)), "knee"
    return None


def treads(run):
    """`| / | /`: one line that stands up and leans to the same side twice. (first row, last row, x, blocks). Two inner blocks of five rows and more are no treads: a wrist, a forearm, an elbow bend so"""
    blocks = []
    for r, x, t in run if len(run) >= 8 else ():
        t = t.translate(UP)
        if blocks and blocks[-1][0] == t:
            blocks[-1][3] += 1
        elif t != "八":  # it only softens a turn
            blocks.append([t, r, x, 1])
    for i in range(len(blocks) - 3):
        four = blocks[i:i + 4]
        lean = [LEAN.get(b[0]) for b in four]
        if None in lean or min(lean) < 0 < max(lean) or not 1 < min(four[1][3], four[2][3]) < 5:
            continue
        a, b, c = (q - p for p, q in zip(lean, lean[1:]))
        if a * b < 0 and b * c < 0:
            return four[0][1], four[3][1] + four[3][3] - 1, four[0][2], " ".join(f"{t} x{n}" for t, _, _, n in four)
    return None


KNEE = re.compile(r"￣+＼|＼")


def knees(rows):
    """[(first row, x, pieces)] of every line falling right that goes flat and steep twice and more"""
    at = [[(E.width(s[:m.start()]), m.group()) for m in KNEE.finditer(s)] for s in rows]
    used, out = set(), []
    for r, row in enumerate(at):
        for x, t in row:
            if (r, x) in used:
                continue
            q, end, run = r, x + E.width(t), [t]
            while q + 1 < len(at):
                near = [(abs(y - end - 1), y, u) for y, u in at[q + 1] if abs(y - end) <= 8 and (q + 1, y) not in used]
                if not near:
                    break
                _, y, u = min(near)
                q, end = q + 1, y + E.width(u)
                used.add((q, y))
                run.append(u)
            if sum(len(u) > 1 for u in run) > 1:
                out.append((r, x, run))
    return out


BESIDE = {("V/", "V/"): (5, 8), ("V/", "|"): (3, 5), ("V/", "＼"): (7, 9), ("V/", "‘,"): (3, 8)}  # `V/` is ONE mark: dots from its V to the mark below


def as_group(rows, r, x, a, b):
    """is this joint right when `V/` is read as the one mark it is?"""
    if a != "/" or r + 1 >= len(rows):
        return False
    v = [z for (c, z), (d, y) in zip(glyphs(rows[r]), glyphs(rows[r])[1:]) if c == "V" and d == "/" and abs(y - x) <= 1]
    return any(lo <= y - z <= hi for z in v for (up, low), (lo, hi) in BESIDE.items() if low in (b, b + "/", "V/") for y in [E.width(rows[r + 1][:m.start()]) for m in re.finditer(re.escape(low), rows[r + 1])])


def in_one_line(rows, named=None):
    """{(row, x of the upper stroke)} of all strokes under each other that belong to ONE line: by the names of the plan, else by the distance. Seven dots and more beside the step are two lines that pass (29 and 38 of 100 loose joints in finished works, 15 in ours)"""
    name = whose(named)
    return {(r, x) for r, x, _, _, o, y in C.joins(rows, both=True) if (abs(o) < 7 if (said := one_edge(name(r, x), name(r + 1, y))) is None else said)}


def aslant(rows, lines=None):
    """[(first row, x, steps)]: `|` under `|` pushed aside twice and more in one line, by one to four dots each time. Shifts in which one of the two is an `l` do not count"""
    out = []
    for run in lines or chains(rows):
        q = []
        for r, x, m in [*run, (0, 0, "")]:
            if m.translate(UP) == "|" and (not q or abs(x - q[-1][1]) < 5):
                q.append((r, x, m))
                continue
            s = [b[1] - a[1] for a, b in zip(q, q[1:])]
            bad = [k for k, d in enumerate(s) if d and q[k][2] == q[k + 1][2] == "|"]
            if len(bad) > 1:
                a, b = bad[0], bad[-1]
                out.append((q[a][0], q[a][1], s[a:b + 1]))
            q = [(r, x, m)] if m.translate(UP) == "|" else []
    return sorted(out)


def slipping(rows, lines=None, least=3):
    """[(first row, x, steps)]: three `l` and more under each other, each pushed aside the same way. 16 lines in 362 works of the diary, none in 89 works of machines; ours came out so from end to end"""
    out = []
    for run in lines or chains(rows):
        q = []
        for r, x, m in [*run, (0, 0, "")]:
            d = x - q[-1][1] if q else 0
            if m in ("l", "ｌ") and q and 0 < abs(d) < 6 and (len(q) < 2 or d * (q[-1][1] - q[-2][1]) > 0):
                q.append((r, x))
                continue
            if len(q) >= least:
                out.append((q[0][0], q[0][1], [b[1] - a[1] for a, b in zip(q, q[1:])]))
            q = [q[-1], (r, x)] if m in ("l", "ｌ") and q and 0 < abs(d) < 6 else [(r, x)] if m in ("l", "ｌ") else []
    return sorted(out)


def squeezed(rows, lines=None):
    """[(first row, x, mark, steps)]: `＼` (`／`) under itself nearer than its own step, three joints and more at 15 dots or two at 14, in one line. One line of 5,364 in the diary, none of 508 of the master's"""
    out = []
    for run in lines or chains(rows):
        k = 0
        while k < len(run) - 1:
            g, j = run[k][2], k
            while j < len(run) - 1 and run[j + 1][2] == g:
                j += 1
            s = [abs(b[1] - a[1]) for a, b in zip(run[k:j + 1], run[k + 1:j + 1])]
            if g in ("＼", "／") and (sum(5 < v < 16 for v in s) > 2 or sum(5 < v < 15 for v in s) > 1):
                out.append((run[k][0], run[k][1], g, s))
            k = max(j, k + 1)
    return sorted(out)


def wobbles(rows, mark="V/", least=2, most=11, own=6, slack=2):
    """[(first row, x, steps)]: a run of `V/` (or of `i,`, which no table of steps knows) that slides to and fro. Nailed pieces are not put right by `tidy`"""
    out = []
    at = [[E.width(s[:m.start()]) for m in re.finditer(("(?<![‘iｉ:.])" if mark[0] == "i" else "") + re.escape(mark), s)] for s in rows]
    used, runs = set(), []
    for r, xs in enumerate(at):
        for x in xs:
            if (r, x) in used:
                continue
            q = [(r, x, mark)]
            while q[-1][0] + 1 < len(at) and (n := [y for y in at[q[-1][0] + 1] if least <= y - q[-1][1] <= most]):
                q.append((q[-1][0] + 1, min(n, key=lambda y: abs(y - q[-1][1] - own)), mark))
                used.add(q[-1][:2])
            runs.append(q)
    for q in runs:
        s = [b[1] - a[1] for a, b in zip(q, q[1:])]
        if len(s) > 2 and max(s) - min(s) > slack:
            out.append((q[0][0], q[0][1], s))
    return out


SINGLE = {"|": (0, 1, -1), "/": (-8, -7, -9), "＼": (17, 16, 18), "／": (-17, -18, -16), "√": (-3, -4), "‘,": (6, 7), "V/": (6, 7), "/∧": (7, 8), "｀､": (11, 12)}  # mark -> its steps


FRAMED = re.compile(r"┌[^┌┐]{0,12}┐"), re.compile(r"└[^└┘]{0,12}┘")


def halves(rows):
    """a small frame in two rows whose halves miss each other: [(row of the lower, its x, lower, upper, x where it belongs)]. The three of 400 finished works stand to the dot"""
    out = []
    for r, (up, low) in enumerate(zip(rows, rows[1:])):
        for a in FRAMED[0].finditer(up):
            x, w = E.width(up[:a.start()]), E.width(a.group())
            for b in FRAMED[1].finditer(low):
                y, v = E.width(low[:b.start()]), E.width(b.group())
                if y < x + w and x < y + v and abs(v - w) <= 12 and (y != x or v != w):
                    out.append((r + 1, y, b.group(), a.group(), x))
    return out


def sprung(rows):
    """[(row, x, mark, dots)]: a straight line of one mark whose stroke stands ten dots and more aside in ONE row, or that goes on that far aside from some row on. Nearer than that the joints see it; beyond it they take it for another line"""
    out = []
    for m, steps in SINGLE.items():
        at = [{E.width(s[:k.start()]) for k in re.finditer(re.escape(m), s.translate(UP) if m == "|" else s)} for s in rows]
        ink = [[(x, x + E.width(c)) for c, x in glyphs(s)] for s in rows]
        d = steps[0]
        on = lambda r, x, slack=2: 0 <= r < len(at) and any(abs(y - x) <= slack for y in at[r])
        for r in range(2, len(rows) - 1):
            for x in at[r - 1]:
                if not on(r - 2, x - d) or on(r, x + d, 5):
                    continue
                want = x + d
                far = [y for y in at[r] if 9 < abs(y - want) <= 24 and not on(r - 1, y - d, 4)]
                if any(a - 5 <= want + E.width(m) / 2 <= b + 5 and a not in far for a, b in ink[r]):  # something else stands in its place: it ends or turns there
                    continue
                if not far:
                    continue
                y = min(far, key=lambda v: abs(v - want))
                if on(r + 1, want + d):
                    out.append((r, y, m, y - want, 1))
                elif r + 2 < len(rows) and on(r + 1, y + d) and on(r + 2, y + 2 * d, 3) and on(r - 3, x - 2 * d, 3):
                    out.append((r, y, m, y - want, 9))
    return sorted(out)


def dots_run(rows, least=5):
    """[(first row, x, mark, rows, steps, alone)] of one dotted mark under itself, five rows and more. A line that keeps ONE step to the dot and has no second dotted line within 34 dots is left out: so finished pictures draw a thin straight line on wide white (Tera on a bare thigh). Not so `‘i,`, the palest: 86 of its 91 runs on white end within three rows"""
    out, every = [], {}
    for m, d in (("‘,", (5, 6, 7)), ("｀､", (10, 11, 12, 13)), ("`､", (10, 11, 12, 13)), ("‘i,", (7, 8, 9)), ("ﾟ｡", (7, 8, 9))):
        at = [{E.width(s[:k.start()]) for k in re.finditer(re.escape(m), s)} for s in rows]
        for r, xs in enumerate(at):
            every.setdefault(r, []).extend(xs)
            for x in xs:
                if r and any(x - v in at[r - 1] for v in d):
                    continue
                n, y, go = 1, x, []
                while r + n < len(at) and (more := [y + v for v in d if y + v in at[r + n]]):
                    y0 = go[-1] if go else 0
                    z = next((v for v in more if v - y == y0), more[0])
                    go.append(z - y)
                    n, y = n + 1, z
                if n >= least:
                    out.append((r, x, m, n, go))

    def alone(r, x, go):
        y = x
        for k, v in enumerate([*go, 0]):
            if any(0 < abs(q - y) <= 34 for q in every.get(r + k, [])):
                return False
            y += v
        return True
    out = [(*q, alone(q[0], q[1], q[4])) for q in out]
    return sorted(q for q in out if len(set(q[4])) > 1 or not q[5] or q[2] == "‘i,")


def no_join(rows):
    """[(row, x, X of the right mark)]: `ﾉ` that goes on in `/`; a fullwidth `／` belongs there"""
    out = []
    for run in chains(rows):
        for (r, x, a), (_, z, b) in zip(run, run[1:]):
            if a == "ﾉ" and b == "/" and not re.search("[_＿]ﾉ", rows[r]) and abs(z - x + 8) <= (6 if len(run) > 3 else 4):
                out.append((r + 1, z, max(0, x - 18)))
    return out


RISE = re.compile(r"_[ 　]?(?:[-=ﾆニ‐ 　○()]|(?<=[-=ﾆニ‐])\()*[-=ﾆニ‐]￣+"), re.compile(r"_[ 　]?[-=ﾆニ‐]")
FALL = re.compile(r"￣+[-=ﾆニ‐][-=ﾆニ‐ 　]*[_＿]+"), re.compile(r"￣+[-=ﾆニ‐]")


def laps(rows):
    """[(row, piece, x, overlap)]: a band that goes on in the next row with a gap or with too much on each other"""
    out = []
    for r in range(1, len(rows)):
        for left, right, (end, start) in ((r, r - 1, RISE), (r - 1, r, FALL)):
            begins = [(E.width(rows[right][:m.start()]), m.group()) for m in start.finditer(rows[right])]
            for m in end.finditer(rows[left]):
                x = E.width(rows[left][:m.start()])
                stop = x + E.width(m.group())
                near = [(stop - y, t, y) for y, t in begins if y > x + 4 and -12 <= stop - y <= 45]
                if near:
                    lap, t, y = min(near, key=lambda q: abs(q[0] - 12))
                    if not 2 <= lap <= 19:
                        out.append((right, t, y, lap))
    return out


def thrown(rows):
    """[(row, x, glyph)]: `)` `(` `ノ` on or beside a straight slanted stroke where nothing turns"""
    out, at = [], [[(c, x) for c, x in glyphs(s) if c in "|lｌ/／＼ノﾉ√八V人乂)({}[]┐┘厂└┌L〈〉"] for s in rows]
    for r, s in enumerate(rows):
        x = 0
        for i, ch in enumerate(s):
            x += E.width(s[i - 1]) if i else 0
            if ch not in ")(ノ":
                continue
            head, foot = pens(ch)
            before, after = s[i - 1:i] or " ", s[i + 1:i + 2] or " "

            def meets(other, end, side):
                near = min(((abs(z + leg - x - end), c) for c, z in (at[other] if 0 <= other < len(at) else ()) for leg in pens(c)[side]), default=(9, ""))
                return near[1] if near[0] <= 5 else ""

            above = meets(r - 1, head[-1], 1)
            if ch == "ノ":
                bad = before not in "_＿" and s[max(0, i - 2):i] != "L/" and (above in ("/", "／", "ノ") or not above and before in "/／|")
            elif ch == ")":
                bad = above not in tuple("＼八乂|)(") and before not in "⌒_＿(＼,､>＞つ" and after not in ">＞_⌒(" and (above in ("/", "／", "ノ") or before in "/／")
            else:
                bad = above in ("/", "／") and meets(r + 1, foot[0], 0) in ("/", "／")
            if bad:
                out.append((r, x, ch))
    return out


FENCE = (("|lｌ", 0, 1, 40), ("/", -8, 2, 80), ("＼", 17, 2, 80), ("／", -18, 2, 80))  # marks, step a row, slack, how far the next one may stand


def fence(rows, tall=6):
    """the largest group of like strokes beside each other that all run six rows and more with nothing happening: [(mark, first row, x, rows)]"""
    best = []
    for marks, step, slack, reach in FENCE:
        at, runs, used = [[x for c, x in glyphs(s) if c in marks] for s in rows], [], set()
        for r, xs in enumerate(at):
            for x in xs:
                q, z = r, x
                while (q, z) not in used:
                    used.add((q, z))
                    low = [y for y in (at[q + 1] if q + 1 < len(at) else ()) if abs(y - z - step) <= slack]
                    if not low:
                        break
                    q, z = q + 1, low[0]
                if q - r + 1 >= tall:
                    runs.append((x - step * r, r, q, x))
        for one in runs:
            group = [one]
            for a in group:
                group += [b for b in runs if b not in group and abs(a[0] - b[0]) <= reach and min(a[2], b[2]) - max(a[1], b[1]) >= 3]
            if len(group) > len(best):
                best = [(marks[0], r, x, q - r + 1) for _, r, q, x in sorted(group)]
    return best


SEEN = [(re.compile(r"[~～]''[＜<]_"), "stands in one work of 309: another group has this slope"),
        (re.compile(r"[●◉◎★♥♡■□▲▼◆]"), "a filled sign reads as a sign, not as a form"),
        (re.compile(r"<=>|<=|=>|<\+=＼|/=\+>"), "an arrow"), (re.compile(r">r<"), "a sign for a bow, not its form"), (re.compile(r"\(:\)"), "reads as a face"),
        (re.compile(r"_　-　￣|￣　-　_"), "a line with wide gaps falls apart into dust"), (re.compile(r"\{_+[／/]|[＜<]／"), "a blunt end"),
        (re.compile(r"(?:l[iｉ]){2,}l?|[|│]{4,}"), "a dark cell out of uprights reads as bars, and no work of 489 has it: `;;;;` fits every width")]
SCARCE = {6}  # places in SEEN: 11 of 38 toned works have it, so it is said only of a line-art by itself


def walking(rows, low=4, high=11, least=3):
    """[(row, [x, x, ..])]: uprights that walk aside row by row, `|` where `/` belongs. Finished works: 2 in 1834 rows; of slants turned into them 54 of 55 are found"""
    up = []
    for s in rows:
        x, q = 0, []
        for c in s:
            q += [x] if c in "|│ｌl" else []
            x += E.char_width(c)
        up.append(q)
    out, used = [], set()
    for r, q in enumerate(up):
        for x, way in ((x, way) for x in q for way in (-1, 1)):
            run = [x]
            while (r, x, way) not in used and r + len(run) < len(up):
                k = r + len(run)
                if any(abs(z - run[-1]) <= 2 for z in up[k]):  # an upright goes on under it
                    break
                to = min((z for z in up[k] if low <= way * (z - run[-1]) <= high), key=lambda z: abs(z - run[-1]), default=None)
                if to is None or any(abs(z - to) <= 2 for z in up[k - 1]):
                    break
                run.append(to)
                used.add((k, to, way))
            if len(run) >= least:
                out.append((r, run))
    lines = chains(rows) if out else []
    return [(r, run) for r, run in out if not any(speeding(q, r, run) for q in lines)]


def speeding(line, r, run):
    """do these uprights belong to one curve, `| l l l /` going 2 3 4 5 8: it leaned before them already, goes on steeper after them (or the other way round), and no step falls back by more than two dots (a change of mark costs one)? No mark lies between `|` and `/` there, and a stair begins and ends in one jump"""
    mid = lambda x, m: x + sum(sum(q) / len(q) for q in pens(m)) / 2 if all(pens(m)) else x + E.width(m) / 2
    k = next((i for i, (a, x, _) in enumerate(line) if a == r and abs(x - run[0]) <= 2), None)
    if k is None:
        return False
    go = [mid(x, m) - mid(y, n) for (_, y, n), (_, x, m) in zip(line, line[1:])]
    way = 1 if run[-1] > run[0] else -1
    before, inside, after = ([way * v for v in q] for q in (go[max(0, k - 2):k], go[k:k + len(run) - 1], go[k + len(run) - 1:k + len(run) + 1]))
    for slow, fast in ((before[::-1], after), (after, before[::-1])):  # both counted from the run outwards
        steps = [*slow[::-1], *(inside if fast is after else inside[::-1]), *fast]
        if slow and fast and min(slow) >= 1.5 and max(slow) <= min(inside) and max(fast) >= max(inside) + 2 and all(b >= a - 2 for a, b in zip(steps, steps[1:])):
            return True
    return False


def tone_holes(rows, least=26, cover=.6):
    """[(row, x0, x1, tone)]: a blank gap inside a row that has one tone above and below it. Finished works: 5 in 1000 rows"""
    gaps = [[(x, x + E.width(t), M.tone_name(t)) for x, t, g in M.pieces(s.rstrip()) if g] for s in rows]

    def over(r, a, b):
        n = {}
        for x, y, c in gaps[r]:
            n[c] = n.get(c, 0) + max(0, min(b, y) - max(a, x))
        c = max((k for k in n if k != "none"), key=n.get, default=None)
        return (c, n[c] / (b - a)) if c else (None, 0)
    out = []
    for r in range(1, len(rows) - 1):
        for x, y, c in gaps[r]:
            if c == "none" and x > 0 and y - x >= least:
                (up, p), (low, q) = over(r - 1, x, y), over(r + 1, x, y)
                if up and up == low and min(p, q) >= cover:
                    out.append((r, x, y, up))
    return out


SCRAPS = 3  # so many single scraps of tone nine of ten toned works do not exceed (289 counted; the 27 of the master have 0 to 2)


def scraps(rows, low=11, high=18):
    """[(row, x, dots, text)]: gaps between two strokes that hold two dots of tone and a blank (`:: ` ` :. `) while no fuller tone lies above or below them: no tone, a speck in a narrow thing. (A `.:` right before a stroke makes a width)"""
    gaps = [[(x, x + E.width(t), t) for x, t, g in ps[1:-1] if g] for s in rows for ps in [M.pieces(s.rstrip())]]
    full = lambda t: M.tone_name(t) != "none" and len(t.strip(" 　")) > 2
    return [(r, x, y - x, t) for r, row in enumerate(gaps) for x, y, t in row if low <= y - x <= high and re.fullmatch("[:.]{2}", t.strip(" 　")) and (t[-1] in " 　" or t.endswith("::"))
            and not any(full(u) for k in (r - 1, r + 1) if 0 <= k < len(gaps) for a, b, u in gaps[k] if a < y and b > x)]


def scraps_said(rows):
    q = scraps(rows)
    return [f"[SCRAP] {len(q)} gaps hold two dots of tone and a blank, with no fuller tone above or below ({' | '.join(f'R{r:02d} x {x} {w} dots' for r, x, w, _ in q[:14])}{' ..' if len(q) > 14 else ''}): specks, no tone; finished works have 0 to {SCRAPS}. A thing that narrow stays blank (choose.md 2), or a stroke beside it gives way until the tone fills the gap (`T widths fine`)"] if len(q) > SCRAPS else []


TIP, CORNER = set("八人乂从彡"), set("└┘┐┌〈〉〔〕厂L")
SHUT = re.compile(r"[＼|｜lV〈{(][_＿]+[/／|｜lﾉノ)〉}]|[/／|｜l(〈{]￣+[＼|｜l)〉}/]|＼[/／|｜]|[|｜]／")  # two strokes that close an end between them: `＼_|` `/￣/` `＼/`
ENOUGH, NO_END, NO_CORNER = 20, 15, 21  # drawn rows below which nothing is said; rows without a tip and without a corner, rows without a corner. Counted on 374 finished works: 362 stay below both
CLOSING, FEW, SHADE = TIP | CORNER | set("叭へ∟レ"), 1.7, set(" 　.:=-iﾆニ二こ")  # closing marks in 100 marks of line: of 337 finished works 333 have 2 and more, the middle one 5.3, of the master's 38 the lowest 1.74 and 2.0; our drawings had 0.3 to 1.7, and the artist's own redrawing of two of them 5 and 7.5
REST = set("_＿￣─―-‐=ﾆー~～⌒^､丶｀`´ﾟ") | set("く＜＞<>∧∨{}｛｝")  # a line that comes down on one of these in its own row does not stop there


def stops(rows, r0, r1):
    """[(row, x, mark)]: lines of two rows and more that stop between these rows with nothing under their foot and no stroke that closes them (`＼_|`); those whose feet come near each other first: there a lock or a fold ends"""
    at, out = [glyphs(s) for s in rows], []
    foot = lambda c, x: x + sum(pens(c)[1]) / max(1, len(pens(c)[1]))
    shut = [[(E.width(s[:k.start()]), E.width(s[:k.end()])) for k in SHUT.finditer(s)] for s in rows]
    for run in chains(rows):
        r, x, m = run[-1]
        if len(run) < 2 or not r0 <= r <= r1 or r + 1 >= len(at) or m not in RUN_MARKS or any(a <= x < b for a, b in shut[r]):
            continue
        f = foot(m, x)
        if not any(y - 6 <= f <= y + E.width(c) + 6 for q in (r, r + 1) for c, y in at[q] if (q, y) != (r, x) and (q > r or c in REST or c in TIP | CORNER)):
            out.append((r, x, m, f))
    near = lambda q: min([abs(q[3] - p[3]) + 9 * abs(q[0] - p[0]) for p in out if p is not q and abs(q[0] - p[0]) < 2] or [999])
    return [q[:3] for q in sorted(out, key=lambda q: (near(q) > 30, q[0], q[1]))]


def unclosed(rows):
    """(stretches without a tip and without a corner, stretches without a corner) as [(first row, last row)]; None for a picture too small to say.
    One open end says nothing, finished works have them everywhere (and a `＼` that runs towards a `/` stays open in them as often): a long stretch in which no end at all is closed is what they do not have"""
    drawn = [r for r, s in enumerate(rows) if len(glyphs(s)) > 2]
    if len(drawn) < ENOUGH:
        return None

    def bare(marks, least):
        out, run = [], []
        for r in [*drawn, None]:
            if r is not None and not any(c in marks for c, _ in glyphs(rows[r])):
                run.append(r)
                continue
            if len(run) >= least:
                out.append((run[0], run[-1]))
            run = []
        return out
    none = bare(TIP | CORNER, NO_END)
    return none, [q for q in bare(CORNER, NO_CORNER) if not any(a <= q[0] and q[1] <= b for a, b in none)]


def few_ends(rows):
    """closing marks in 100 marks of line over the whole picture; None for a picture too small to say"""
    drawn = [s for s in rows if len(glyphs(s)) > 2]
    line = [c for s in drawn for c in s if c not in SHADE]
    return 100 * sum(c in CLOSING for c in line) / len(line) if len(drawn) >= ENOUGH and line else None


def ends_said(rows):
    out = []
    none, square = unclosed(rows) or ([], [])
    few = few_ends(rows)
    if few is not None and few < FEW:
        at = [spot(*q) for q in stops(rows, 0, len(rows) - 1)][:12]
        shut = sum(len(SHUT.findall(s)) for s in rows)
        out.append(f"[ENDS] {few:.1f} of 100 marks in the whole picture are a tip or a corner (`八 人 へ └ ┘ 〈 〉` ..), finished works have 2 and more, the middle one 5" + (f"; {shut} ends are closed by their strokes (`＼_|` `/￣/`), those are right" if shut else "") + ". Go once along the tips of the fringe and the locks, the gaps between them, the places where one edge leaves another, cut ends, notches of collar and lapel, tails of ribbons, and read at ten times which of them has a tip or a corner in the source (hair.md 6, closeup.md 5)" + (f". Lines that stop with nothing under their foot: {', '.join(at)}" if at else "") + ". Not a number to fill up: what runs on in the source runs on")
    for a, b in none:
        at = [spot(*q) for q in stops(rows, a, b)][:8]
        out.append(f"[ENDS] R{a:02d}-{b:02d}: no glyph that closes an end in all these rows, no tip (`八 人 乂 彡`) and no corner (`└ ┘ ┌ ┐ 〈 〉 〔 〕`); one closed by its strokes (`＼_|` `/￣/`) is right as it is" + (f". Lines that stop there: {', '.join(at)}" if at else "")
                   + ". Look at the source where a lock, a ribbon, a hem, a strap ends there: each has a form of its own (hair.md 6, closeup.md 3). One it does not have stays out")
    for a, b in square:
        out.append(f"[ENDS] R{a:02d}-{b:02d}: tips, but not one corner (`└ ┘ ┌ ┐ 〈 〉 〔 〕`) in all these rows. What is made has them: collar, cuff, belt, strap, clasp, tassel, hem. Which of them does the source show there? (closeup.md 3)")
    return out


def text(rows, bare=False, told=(), named=None):
    """notices on a text. bare = a line-art without tone: then some things count that vanish among tones. told = {(row, x)} of dotted marks that were named already.
    named = what stands where under which name of the plan: two edges are never taken for one line, and an arm is asked like an arm"""
    out, lines, name = O.breaks(rows) + ends_said(rows), chains(rows, named), whose(named)
    skin = lambda r, x: kind(name(r, x) or "") == "limb"
    for r, x, g, n, d in steps(rows)[:6]:
        own = SLOPES.get(g)
        out.append(f"[STEPS] R{r:02d}-{r + n - 1:02d} x {x}: `{g}` {n} rows under each other, {d:+d} dots a row; " + (f"its own step is {own[0]:+d} to {own[1]:+d}" if own else "no work repeats this group")
                   + f": a line like that reads as stairs. Groups with this step: {for_slope(d)} (bare.md 2)")
    for r, x, t, n, d in boxes(rows)[:4]:
        out.append(f"[STEPS] R{r:02d}-{r + n - 1:02d} x {x}: `{t}` {n} rows under each other, {d:+d} dots a row: right angles, a staircase. Marks with this step: {for_slope(d)}")
    for r, run in walking(rows)[:6]:
        d = round((run[-1] - run[0]) / (len(run) - 1))
        out.append(f"[STEPS] R{r:02d}-{r + len(run) - 1:02d} x {run[0]}: `|` {len(run)} rows, each {d:+d} dots beside the one above: uprights that walk aside are a staircase. " + (between(d) or f"Marks with this step: {for_slope(d)}") + " (bare.md 2)")
    for r, x, m, d, n in sprung(rows)[:6]:
        out.append(f"[SPRUNG] R{r:02d} x {x} `{m}`: " + (f"in this one row the line stands {abs(d)} dots further {'right' if d > 0 else 'left'} than above and below: its place is x {x - d}" if n == 1 else f"from here on the line goes on {abs(d)} dots further {'right' if d > 0 else 'left'} (its place would be x {x - d}). One line: join it; two lines: close the upper one"))
    for r, x, low, up, own in halves(rows)[:4]:
        out.append(f"[SPRUNG] R{r:02d} x {x} `{low}`: the lower half of the frame `{up}` stands {abs(x - own)} dots to the {'right' if x > own else 'left'} of the upper: its place is x {own}" if x != own else
                   f"[SPRUNG] R{r:02d} x {x} `{low}`: the lower half of the frame `{up}` has another width: its right corner misses the upper one")
    for r, x, run in [k for k in [knees(rows)] if len(k) > 1 or any(sum(len(u) > 1 for u in q[2]) > 2 for q in k) for k in k][:4]:
        out.append(f"[KNEE] R{r:02d}-{r + len(run) - 1:02d} x {x}: {' '.join(run)}: flat and steep by turns. `￣＼` is the ONE place where a flat line turns down (bare.md 2)")
    for hit in [t for t in map(treads, lines) if t][:4]:
        out.append(f"[TREADS] R{hit[0]:02d}-{hit[1]:02d} x {hit[2]}: {hit[3]}: it stands up and leans twice, which reads as stairs. Turn once and stay there: for a lean of 3 to 5 dots `√`, of 5 to 7 `/∧` (`V/` with the thing at its right), on an arm `‘,`")
    for hit in [t for t in map(turned_back, lines) if t][:4]:
        say = "the line turns and turns back, which is a stair. Its slope changes ONE way: the marks in the order of their slopes, each in one block" if hit[4] == "back" else "two rulers with a knee. Let the mark between them carry the slope"
        out.append(f"[TURNS] R{hit[0]:02d}-{hit[1]:02d} x {hit[2]}: {hit[3]}: {say}; on an arm or a leg `loose=3`; on a long side of cloth `taut`: 5-10 dots a row to the right is `/∧` (an outline) or `V/` (the thing lies at its right), to the left `/` (glyphs.md 1)")
    for r, t, x, lap in laps(rows)[:6]:
        out.append(f"[LAP] R{r:02d} x {x} `{t}`: the band goes on with {'a gap of ' + str(-lap) if lap < 0 else 'an overlap of ' + str(lap)} dots; it runs on for the eye with 12 (9 to 15)")
    for r, x, s in wobbles(rows)[:6]:
        out.append(f"[SLIDES] R{r:02d}-{r + len(s):02d} x {x} `V/` goes {' '.join(f'{v:+d}' for v in s)}: it keeps one step, 6 or 7. A nailed piece (`~!`) nobody puts right but you")
    for r, x, s in wobbles(rows, "i,", 1, 8, 5, 1)[:6]:
        out.append(f"[SLIDES] R{r:02d}-{r + len(s):02d} x {x} `i,` goes {' '.join(f'{v:+d}' for v in s)}: one step, 3 to 6, the same in every row; `run NAME i, | ..` writes it so")
    for r, x, s in slipping(rows, lines)[:8]:
        d = sum(s) / len(s)
        out.append(f"[SLIDES] R{r:02d}-{r + len(s):02d} x {x}: `l` goes {' '.join(f'{v:+d}' for v in s)}: a chain of them is thin, and every piece stands a little beside the last. One `l`, two at the most, carry a shift between two blocks of `|`. The line itself: `|` in ONE block on one x, then it turns once, "
                   + ("into `/`; or `√` under `√` (-3) where a tone fills 16 dots at its right" if d < 0 else "into `‘,` or `＼`" + ("; straight and long, 3 to 6 a row: `i,` under itself" if d >= 2.5 else "")) + " (glyphs.md 1)")
    for r, x, g, s in squeezed(rows, lines)[:8]:
        arm = skin(r, x)
        own, solid = (8, "/") if g == "／" else (6, "‘,") if arm else (7, "/∧")
        k = min(len(s), max(0, round((sum(s) - own * len(s)) / (17 - own))))
        out.append(f"[SQUEEZED] R{r:02d}-{r + len(s):02d} x {x}: `{g}` goes {' '.join(map(str, s))}: it holds together at 17 only, pressed nearer it is crumpled. The line falls {sum(s)} dots in {len(s)} rows: "
                   + (f"on {'an arm or a leg' if arm else 'a long side of cloth'} {f'{len(s) - k} of them `{solid}` ({own} a row) and {k} `{g}`, each in ONE block, the steeper mark where the source is steeper' if k else f'`{solid}` in all of them'}; else the mark of the slope in each row" if k < len(s) else "keep 17 and let its far end lie beside the source") + " (glyphs.md 1)")
    for r, x, s in aslant(rows, lines)[:8]:
        out.append(f"[SLIDES] R{r:02d}-{r + len(s):02d} x {x}: `|` goes {' '.join(f'{v:+d}' if v else '0' for v in s)}: it fills its row and only stands; pushed aside it is a slant built of steps. One x for all of them, "
                   + ("and one slanting mark where the line really turns away" if abs(sum(s)) > 4 else "the source is that straight") + "; where it has to give way by a dot or two, `l`: the white above and below hides it (glyphs.md 1)")
    if bare:
        for r, x, m, n, go, lone in dots_run(rows)[:6]:
            if (r, x) not in told and not (lone and len(set(go)) == 1 and skin(r, x)):
                own = max(set(go), key=go.count)
                say = (f"its step goes {' '.join(map(str, go))}. Straight and alone on wide white it may stay, but then {own} in every row, to the dot" if len(set(go)) > 1 else "four rows at most, longer it falls apart into specks" if lone else "a second dotted line runs within 34 dots of it: one of the two goes solid")
                out.append(f"[DOTTED] R{r:02d}-{r + n - 1:02d} x {x}: `{m}` through {n} rows: {say}. A line that bends or that has to hold a form is solid: {between(11) if m in ('`､', '｀､') else for_slope({'‘,': 6}.get(m, 8), True)} (bare.md 2)")
        for r, x, z in no_join(rows)[:6]:
            out.append(f"[NO JOIN] R{r:02d} x {x} `/` under `ﾉ`: on white this pair does not run on. `ﾉ` ends the line, or `／` at x {z} goes on (bare.md 3)")
    dips = V.creased(rows)
    if len(dips) > V.MOST:
        out.append(f"[CREASE] {', '.join(f'R{r:02d} x {x} `{t}`' for r, x, t in dips[:10])}{f' and {len(dips) - 10} more' if len(dips) > 10 else ''}: the line falls at 45 degrees, lies level and dips back, over and over (finished works have {V.MOST} such places at the most). A long shallow edge is a chain of groups whose height goes one way: `T sweep` lays it (bare.md 2)")
    row = fence(rows)
    if len(row) > 3:
        out.append(f"[FENCE] {len(row)} times `{row[0][0]}` side by side for six rows and more: " + ", ".join(f"R{r:02d} x {x} ({n})" for _, r, x, n in row[:8]) + ": a fence, no strands and no folds. Let each fork, bend or end in a row of its own")
    bad = thrown(rows)
    if len(bad) > 2:
        out.append(f"[CURVE] {', '.join(f'R{r:02d} `{c}` x {x}' for r, x, c in bad[:8])}: a curved mark beside a straight slanted stroke, where no line turns. Draw the slope the source has there")
    for i, (p, why) in enumerate(SEEN):
        hits = [f"R{r:02d} x {E.width(s[:m.start()])} `{m.group()}`" for r, s in enumerate(rows) for m in p.finditer(s)] if bare or i not in SCARCE else []
        if hits:
            out.append(f"[SHAPE] {', '.join(hits[:5])}: {why}")
    return out + L.notes(rows, lambda r, x, y: one_edge(name(r, x), name(r, y))) + N.notes(rows, L.NEVER)


# --- one kind of thing --------------------------------------------------------------------------------------------

RUN_MARKS, FORKS = set("|lｌ/／＼√∧V∨"), set("八人乂叭")


def strands(rows, own, last):
    """(long, loose) of the hair down to row `last`: (first row, x, rows) of lines of eight rows and more without a fork, (row, x, mark) of ends with nothing under or beside them"""
    at = [glyphs(s) for s in rows[:last + 3]]
    after, before = {}, {}
    for r in range(min(last, len(at) - 1)):
        near = sorted((min(abs(x + a - y - b) for a in pens(c)[1] for b in pens(d)[0]), i, j) for i, (c, x) in enumerate(at[r]) if c in RUN_MARKS | FORKS for j, (d, y) in enumerate(at[r + 1]) if d in RUN_MARKS | FORKS and abs(x - y) < 40)
        for d, i, j in near:
            if d <= 5 and (r + 1, j) not in before and (r, i) not in after:
                after[r, i], before[r + 1, j] = j, i
    long, loose = [], []
    for r, row in enumerate(at[:last + 1]):
        for i, (c, x) in enumerate(row):
            if c not in RUN_MARKS or not any(a <= x < b for a, b in own.get(r, ())) or (r, i) in before and at[r - 1][before[r, i]][0] in RUN_MARKS:
                continue
            q, k, n = r, i, 1
            while (q, k) in after and at[q + 1][after[q, k]][0] in RUN_MARKS:
                q, k, n = q + 1, after[q, k], n + 1
            if n >= 8:
                long.append((r, x, n))
            c, x = at[q][k]
            if n < 2 or q < 3 or q >= last or (q, k) in after:
                continue
            foot, step = x + sum(pens(c)[1]) / len(pens(c)[1]), E.PACE.get(c, 0)
            spans = [[(y, y + E.width(d)) for j, (d, y) in enumerate(at[p]) if (p, j) != (q, k)] if p < len(at) else [] for p in (q, q + 1, q + 2)]
            if not (any(a <= foot <= b or min(abs(a + 2 - foot), abs(b - 2 - foot)) <= 12 for a, b in spans[0]) or any(a - 6 <= foot + step / 2 <= b + 6 for a, b in spans[1])
                    or any(a - 12 <= foot + step * 1.5 <= b + 12 for a, b in spans[2])):
                loose.append((q, x, c))
    return long, loose


def spot(r, x, t):
    return f"R{r:02d} x {x} `{t}`"


def places(put, pattern):
    return [spot(r, x + E.width(t[:m.start()]), m.group()) for r, x, t in put for m in re.finditer(pattern, t)]


FOOT = re.compile(r"[∨VＶ]|[|/／＼(〈{L└][ .]?[_＿][_＿. ]*[/／|ﾉノ)〉}」┘]")


def fingers(hand):
    """hanging fingers whose two sides are no pair: the marks above the tip lean differently, or the strip loses 8 dots and more in one row. The root of a gap in a raised hand (`∨` with the palm under it) is none"""
    side, feet, out = {}, [], []
    for r, x, t in hand:
        for i, ch in enumerate(t):
            if ch.translate(UP) in "|√/／＼":
                side.setdefault(r, []).append((x + E.width(t[:i]), ch.translate(UP)))
        for m in FOOT.finditer(t):
            a, b = x + E.width(t[:m.start()]), x + E.width(t[:m.end() - 1])
            feet.append((r, a, m.group(), a + pens(m.group()[0])[0][0], b + pens(m.group()[-1])[0][-1]))

    def pair(r, lo, hi):
        """the two strokes of row r whose feet stand on this strip"""
        row = sorted(set(side.get(r, [])))
        return next(((a, b) for a, b in zip(row, row[1:]) if b[0] - a[0] >= 3 and abs(a[0] + pens(a[1])[1][0] - lo) <= 9 and abs(b[0] + pens(b[1])[1][0] - hi) <= 12), None)

    for r, x, t, lo, hi in feet:
        if len({q for q, y, _ in hand if q > r and abs(y - x) <= 60}) > 2:
            continue
        low = pair(r - 1, lo, hi)
        high = pair(r - 2, low[0][0] + pens(low[0][1])[0][0], low[1][0] + pens(low[1][1])[0][0]) if low else None
        split = [p for p in (high, low) if p and abs(LEAN[p[0][1]] - LEAN[p[1][1]]) >= 8]
        if split or high and high[1][0] - high[0][0] - low[1][0] + low[0][0] >= 8:
            out.append(spot(r, x, " over ".join([f"{p[0][1]} {p[1][1]}" for p in (high, low) if p] + [t])))
    return out


def things(named, rows, eyes=None, bare=True):
    """named = {name: [(row, x, text)]} of everything that stands on the page. eyes = {"left": (x0, x1), "right": .., "row": lowest row}"""
    of = {k: sorted(q for n, v in named.items() if kind(n) == k for q in v) for k in KINDS}
    out = []
    say = lambda head, hits, why: out.append(f"[{head}] {', '.join(hits[:6])}{' and more' if len(hits) > 6 else ''}: {why}") if hits else None

    hair = of["hair"]
    say("ANGLE", places(hair + of["band"], r"[＞＜≧≦]"), "a corner sign in hair, ribbon or sleeve reads as a sign. The two strokes meet there, or `〉` `〈` `八` close them (bare.md 4)")
    if hair and bare:
        own = {}
        for r, x, t in hair:
            own.setdefault(r, []).append((x - 2, x + E.width(t) + 2))
        long, loose = strands(rows, own, eyes["row"] + 8 if eyes else len(rows) - 1)
        if len(long) > 5:
            out.append(f"[UNDIVIDED] {len(long)} lines of the hair run eight rows and more without a fork: {', '.join(f'R{r:02d} x {x} ({n})' for r, x, n in long[:8])}. A head has 0 to 2 such lines: fork them (`八`), or stop them and begin the next one a row earlier, 8 to 16 dots aside")
        if len(loose) > 3:
            say("HANG", [spot(*q) for q in loose], "these end with nothing under or beside their foot, like threads hung on the head (a head has 0 to 2). Let it meet a second line in one point, fork it, rest it on a strand, brow or ear, or leave it out")
    if hair and eyes and "left" in eyes and "right" in eyes:
        near = [(eyes["left"][0] - 45, eyes["left"][1] + 15), (eyes["right"][0] - 15, eyes["right"][1] + 45)]
        hits = [spot(r, z, m.group()) for r, x, t in hair if eyes["row"] < r < eyes["row"] + 6 for m in re.finditer(r"[_＿]*彡|乂[_＿]+[ノﾉ]", t) for z in [x + E.width(t[:m.start()])] if any(a <= z <= b for a, b in near)]
        say("BLUNT", hits, "a brush or a bowl over the cheek; the lock of the source ends in a point there. Left `＼` with `￣￣` in the next row whose right end passes its foot by 0 to 20 dots, right `＿_／`; or `八`")
        walls = [[(gap, spot(r, x, t)) for r, x, t in hair if t in "|l│" and eyes["row"] - 1 <= r <= eyes["row"] for gap in [eyes["left"][0] - x - E.width(t) if side else x - eyes["right"][1]] if -3 <= gap <= 6] for side in (1, 0)]
        if all(walls) and max(b - a for a, b in (eyes["left"], eyes["right"])) < 70:
            say("BOX", [min(w)[1] for w in walls], "an upright of the hair close beside each eye: both eyes are shut in as in a frame. End one a row above the lash, or give it 8 dots of white (eyes.md)")

    bust = of["bust"]
    say("BUST FLOOR", places(bust, r"＼[ 　.]?＿{2,}|＿{3,}|_{6,}"), "a ruler floor under the breast. It hangs and rises: `､丶｀`, `｀~､、`, `_､ ''｀` by their height (body.md 2)")
    if bust:
        half = (min(r for r, *_ in bust) + max(r for r, *_ in bust)) / 2
        say("BUST DOME", places([q for q in bust if q[0] > half], r"､丶｀|_､ ''｀|_､＜⌒"), "these bulge upwards, and stand in the lower half: the underside bulges down (body.md 2)")
        band = {r for r, x, t in bust if "_ -￣" in t}
        say("BUST STAIRS", [f"R{r:02d}-{r + 2:02d}" for r in sorted(band) if {r + 1, r + 2} <= band and r - 1 not in band], "`_ -￣` three rows under each other: a ramp, not a round form (body.md 2)")
        box = [spot(r + 1, y, u) for r, x, t in bust if t in "|l" for q, y, u in bust if q == r + 1 and u[0] in "＼／" and abs(y + (16 if u[0] == "／" else 0) - x) <= 6]
        say("BUST CORNER", box, "`|` snaps straight into the slope: a box. One row between them takes `‘,`, `V/`, `/` or `八` (body.md 2)")
        say("BUST CLIFF", [spot(r, x, t) for r, x, t in bust if re.search(r"(?:^|[ 　.])〕I", t)], "`〕I` begins with a wall: `⌒` or `√` in front of it (body.md 2)")

    hand = of["hand"]
    say("FINGERTIP", places(hand, r"(?<![┌厂])[rf](?=[ 　.:]|$)|ﾔ(?=[ 　.:]|$)"), "a fingertip stays open there: it closes with `⌒`, `ヽ`, `〉` or the next finger's line (closeup.md 2)")
    say("FINGER LINE", [spot(r, x, t) for r, x, t in hand if re.match(r"[-‐]+''", t) and any(q == r - 1 and y < x + E.width(t) + 8 and y + E.width(u) > x - 8 for q, y, u in hand)], "the line between two fingers is solid from its first glyph (closeup.md 2)")
    say("FINGER SIDES", fingers(hand), "a finger drawn as two edges grows into a wedge. One finger is one strip: the same mark on both sides, one width and one step down to the tip (closeup.md 2, 13)")
    twins = {r for r, x, t in hand for q, y, u in hand if q == r and 8 < y - x <= 44 and t[:2] in ("V/", "V∧") and u[:2] in ("V/", "V∧")}
    say("FINGER LINE", [f"R{r:02d}-{r + 1:02d}" for r in sorted(twins) if r + 1 in twins], "two rows of `V/` side by side read as a band, not as fingers")

    say("EYE SIGN", places(of["eye"], "[冗云巧气]"), "taken out of the list by the artist, no eye of the diary has it: `eyeparts` names others for that place")
    say("EYE SIGN", places(of["eye"], "[Y∥]"), "another width on old boards: `Ｙ` or `Υ`, `][` or `｝`")
    say("NOSE", places(of["nose"], "[､丶ヽ]"), "falling marks can read as a turned-up nose. `,` or `'` by its height; `;` only for a doubtful one (face.md 4)")
    mouth = of["mouth"]
    say("MOUTH LINE", places(mouth, r"[､、,，][ 　]*[-‐ｰー_＿]+[ 　]*[､、,，](?=[ 　]|$)"), "two specks and a line between them hang like a frown and shrink the mouth. Only the two marks, each on its corner of the source (face.md 5)")
    if len(mouth) == 1 and re.fullmatch(r"[-－‐ｰー─_＿]{2,}", mouth[0][2]):
        say("MOUTH LINE", [spot(*mouth[0])], "one closed line has no corners and no mood. Two corners with white between them, by the height of the source (face.md 5)")
    return out


def unknown(named):
    """names and headings that say no thing: hair, bust, hand and sleeve under them were never asked"""
    return [q for q in dict.fromkeys(named) if kind(q) is None and not plain(q)]


def spoken(named):
    """which things were looked at under their own rules, and which names say nothing"""
    n = {k: sum(kind(q) == k for q in named) for k in ("hair", "bust", "hand", "band", "limb")}
    n["others, without rules of their own"] = sum(map(plain, named))
    dumb = sum(kind(q) is None and not plain(q) for q in named)
    return "known as things, by name or by the comment above them: " + " | ".join(f"{k} {v or '-'}" for k, v in n.items()) + (f". {dumb} lines and pieces are known as nothing and get no check of their own: write `# hair`, `# bust`, `# left hand`, `# left arm` above them in the plan, one thing a comment; clothes: {CLOTHES}" if dumb else "")
