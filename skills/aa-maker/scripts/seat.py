"""The picture as a table, and every stroke on its step under the stroke above it, all rows at once.

table(rows) writes a finished text as a table, one line a row: `07 _ 153@＼_ h 204@|#edge` = tone of the gap (`_` white, `h` hair, `d` dense,
`b` black, `f` fine, `s` sheer), then x@glyphs#line. A line name is needed only where the marks of one edge stand far from each other or where
the edge has to hold; `#FIX` stays to the dot (eyes, mouth). An empty mark, `120@`, is the border between two tones or tone and white.
seat(text of a table) -> (rows, notes): which glyphs stand there stays (only a `|` may come out as `l`, where its line gives way by a dot or two); where they stand is chosen for the whole picture together: the master's steps between
the two marks (steps.json, also between different ones), one step through a whole line, gaps that can be written, with a width dot before the next stroke wherever a line needs it to stay on its step.
tidy.py looks at equal marks only; the joint between two different marks, a dotted run that passes on to a solid one, the two-row beat
of a braid are seen here.
"""
import math
import random
import re
from functools import lru_cache

import checks as C
import engine as E
import flat as FL
import manner as M
import tidy as D
import watch

LETTER = {"_": "none", "h": "hair", "d": "dense", "b": "black", "f": "fine", "s": "sheer"}
NAME = {v: k for k, v in LETTER.items()}
OFF = (0, 6, 12, 24, 38, 55, 75, 99, 130)  # dots beside the master's step
ASIDE = (0, 20, 24)  # `|` one and two dots beside the `|` above it: they fill their rows, so the eye sees the step
THIN = (0, 2, 5, 10)  # the same with an `l` among the two: seven dots of white above and below it hide the step (in the diary half of such steps have one)
ROOM = {"V/": .6, "V": .6, "/,": .6, "/∧": .75, "‘,": 1.6, "`､": 1.4, "｀､": 1.4, "ﾟ｡": 1.4}  # how dear a dot beside the step is, a plain slash = 1: marks with a side stroke and much white between two rows hide it (diary: two dots aside 3-4 of 100), a dotted line has nothing but its step (`‘,` two dots aside: 0 of 274). So in a tight row the first ones give way
SWAP = 8.0  # what an `l` costs where the table says `|`; at 4 every second upright of a head became one
CROSS = 14.0  # two strokes that merely stand near each other: more than this no joint may cost
FAR = 9
OFFER = "| / ／ ＼ l ‘, `､ √ ﾉ ノ 〈 〉 V/ /∧ /, ′".split()  # what may stand for one another inside a line
CLOSE = "八 乂 人 V ∧".split()  # what closes or forks one: offered only for each other
HCROSS, HGAP = 60.0, 2.0  # places chosen by hand (`hold`): what stands near each other there is meant to join, and a width dot costs twice
DOT, MARK, AFLOAT = 2.0, 5.0, 8.0  # a width dot beside a stroke; beside a small mark (nose, mouth, `､`, a kanji), where it reads as part of it; in the middle of the white. The first is cheaper than any line off its step: at 14 and 30 the seat pushed lines aside to save dots, and 0-4 white gaps of 100 held one (the diary 24, the master 11)
FACE = re.compile("FIX|eye|iris|lash|brow|nose|mouth|jaw|cheek|chin")  # beside these a width dot reads as part of the face: the neighbour gives way by a dot or two before one is set there
SKIN = 40.0  # a width dot inside the face (`proportion.within`, brow to chin): dearer than a stroke beside it that gives way by two dots, cheaper than one that gives way by four
STRIP = {5: "_", 8: "-", 10: "ﾆ", 13: "-_", 15: "ニ", 18: "ﾆ-", 20: "ﾆﾆ"}
PALE = {5: 2, 8: 4, 13: 9, 18: 4}
W = E.width


AGAIN = {"hair": ":ｉ", "dense": ":iｉ", "black": "ニﾆ=-_", "fine": ".:"}  # a tone made of nothing else can be written again at any width


class Tone(str):
    """the tone of a gap, with the text it had in the finished picture: as long as the gap keeps its width, it keeps that text"""
    was = None


def split(row):
    """pieces() of a row, but a flat group written with tone marks or dots in it (`_ -=ﾆ￣`, `_,,..､､..,,_`) stays one piece: its marks are a line, no tone"""
    at = []
    for m in FL.RUN.finditer(row):
        t = m.group().lstrip(" .")
        a, t = m.end() - len(t), t.rstrip(" .")
        if re.search("[ .=ﾆ-]", t) and set(t) - set("ﾆ= -.") and "ﾆﾆ" not in t and "ニ" not in row[max(0, a - 1):a + len(t) + 1]:
            at.append((a, a + len(t)))
    out, i = [], 0
    for a, b in [*at, (len(row), None)]:
        out += [(W(row[:i]) + x, t, gap) for x, t, gap in M.pieces(row[i:a])]
        if b:
            out.append((W(row[:a]), row[a:b], False))
            i = b
    return out


def table(rows):
    kept = lambda t: t.replace(" ", "␣").replace("　", "▭")
    out = []
    for r, row in enumerate(rows):
        line, weld = [], False
        parts = split(row.rstrip())
        for n, (x, t, gap) in enumerate(parts):
            if not gap and line and line[-1] not in LETTER and line[-1][1:2] != ":" and n and not parts[n - 1][2] and not D.KANJI.search(t) and "#" not in line[-1]:
                line[-1] += kept(t)
                continue
            if not gap and weld and not D.KANJI.search(t):
                line[-1] += kept(t)
                weld = False
                continue
            weld = False
            if not gap:
                line.append(f"{x}@{kept(t)}" + ("#FIX" if D.KANJI.search(t) else ""))
                continue
            cls = M.tone_name(t)
            a, b, c = re.match("^([ 　]*)(.*?)([ 　]*)$", t).groups()
            if cls == "none" and not b.strip(".: 　"):
                line.append("_")
                continue
            if cls not in AGAIN or b.strip(AGAIN[cls] + " 　") or len(re.findall("[ 　]", b)) > 1 or cls == "dense" and "::" in b:  # `: : :`, `三三`, `_､=-`: stays as it is written
                if a or not line or line[-1] in LETTER or line[-1][1:2] == ":" or "#" in line[-1]:
                    line += ["_", f"{x + W(a)}@{kept(b)}"]
                else:
                    line[-1] += kept(b)
                weld = not c
                continue
            if W(a) >= 11 or not line and a:
                line += ["_", f"{x + W(a)}@"]
            whole = b if W(a) >= 11 or not line[:-1] and a else a + b
            whole += "" if W(c) >= 11 else c
            again = fill(cls, W(whole), n == 0, parts[n - 1][1] if n and W(a) < 11 else "", parts[n + 1][1] if n + 1 < len(parts) and W(c) < 11 else "")[1]
            line.append(NAME[cls] + ("" if again == whole else ":" + kept(whole)))
            if W(c) >= 11:
                line += [f"{x + W(a + b)}@", "_"]
        if line and (line[-1] in LETTER or line[-1][1:2] == ":"):  # what a row ends with needs an end
            line = line[:-1] if line[-1] == "_" else line + [f"{W(row.rstrip())}@"]
        if line:
            out.append(f"{r:02d} " + " ".join(line))
    return "\n".join(out) + "\n"


def named(c):
    t = Tone(LETTER[c])
    t.was = getattr(c, "was", None)
    return t


def read(text):
    """rows of a table: `h` is a tone, `h:␣:::` a tone with the text it has as long as its width stays"""
    rows = {}
    for n, l in enumerate(text.lstrip("\ufeff").split("\n"), 1):
        l = [t for t in re.split("[ \t\r]+", re.split(r"(?:^|[ \t])//\s", l)[0]) if t]  # not at the thin blanks some works are written with
        if not l:
            continue
        if not l[0].isdigit() or int(l[0]) in rows:
            raise ValueError(f"line {n}: a row begins with its number, each row once: {' '.join(l)[:60]}")
        row, c = [], "_"
        for t in l[1:]:
            if t in LETTER or t[:1] in LETTER and t[1:2] == ":":
                c = Tone(t[0])
                c.was = t[2:].replace("␣", " ").replace("▭", "　") or None
                continue
            m = re.fullmatch(r"(-?\d+)@([^#]*)(?:#(.+))?", t)
            if not m and row and c == "_" and not re.search("[A-Za-z0-9@#]", t):  # `_､ ''｀`: a piece with a blank in it, written as it is
                q = row.pop()
                row.append((*q[:2], q[2] + " " + t, q[3]))
                continue
            if not m:
                raise ValueError(f"row {l[0]}: `{t}` is neither a tone ({' '.join(LETTER)}) nor x@glyphs#line")
            row.append((named(c), int(m[1]), m[2].replace("␣", " ").replace("▭", "　"), m[3] or ""))
            c = "_"
        if c != "_":
            row.append((named(c), None, "", ""))
        at = [q[1] for q in row if q[1] is not None]
        if at != sorted(at):  # parts of a picture put together: from left to right, or everything behind the first one would be pushed along
            if any(q[0] != "none" for q in row):
                n = next(i for i, (a, b) in enumerate(zip(at, at[1:])) if b < a)
                raise ValueError(f"row {l[0]}: `{row[n + 1][2]}` at {at[n + 1]} stands behind `{row[n][2]}` at {at[n]}: write a row from left to right (with tones in it nothing is sorted by itself)")
            row.sort(key=lambda q: q[1])
        rows[int(l[0])] = row
    return rows


@lru_cache(maxsize=None)
def fill(cls, w, first, before, after):
    """(cost, text) of a gap between two marks"""
    if w < 0:
        return 900 - 20 * w, ""
    if w == 0:
        return 0, ""
    if cls == "black":
        if w in STRIP:
            return PALE.get(w, 0), STRIP[w]
        best = min((abs(w - 15 * n - 10 * m - 8 * q) * 999 + .3 * m + 2.5 * q, "ニ" * n + "ﾆ" * m + "-" * q) for n in range(w // 15 + 1) for m in range(5) for q in range(2))
        return (best if best[0] < 900 else (500, E.filling("black", w)))
    s = E.filling(cls, w, first, before, after) if cls == "none" else E.filling(cls, w, first)
    if cls == "none" and first and w < 69 and w % 11 == 0:
        s = "　" * (w // 11)
    if W(s) != w:
        return 500, s
    if cls == "none":
        k = len(re.findall("[.:]", s))
        by = after[:1] if after and s[-1:] in ".:" else before[-1:] if before and s[:1] in ".:" else ""
        k += 2 * s.count("...")  # three dots beside each other are read as an ellipsis
        return (0 if not k else k if first else (DOT if by and by in "|l│/／＼√八乂人∧V(){}[]〈〉" else MARK if by else AFLOAT) + 2 * DOT * (k - 1)), s
    k = len(re.findall("[ 　]", s))
    return 1.4 * k + 18 * k / w + 12 * s.count("ｉ") * (cls != "dense"), s


@lru_cache(maxsize=None)
def strokes(t):
    out = []
    for m in C.STROKE.finditer(t):
        p, o = E.pen(m.group())[0], W(t[:m.start()])
        out.append((o, o + p[1], o + p[16], m.group()))
    return out


@lru_cache(maxsize=None)
def off(dx, steps, want, held, most=CROSS, room=1.0):
    c = min(room * OFF[min(8, abs(dx - s))] + .12 * (s - want) ** 2 for s in steps)
    return c if held else min(c, most)


def upright(dx, thin, held, most=CROSS):
    """what it costs when an upright stands dx dots beside the upright above it; thin: one of the two is an `l`"""
    n, t = abs(dx), THIN if thin else ASIDE
    return t[n] if n < len(t) else max(t[-1], off(n, (0,), 0, held, most))


class Seat:
    def __init__(self, rows, hold=None, only=None, face=None):
        """hold = so many dots at most a mark may leave the place it has in the table: for places chosen by hand, whose form shall stay
        only = the rows that may move; every other one stands as it is and the new ones are laid on it
        face = mask[row, x] of the bare face: no width dot is set there as long as a stroke beside it can give way"""
        self.face = face
        self.far, self.own, self.most, self.dear = (FAR, .05, CROSS, 1) if hold is None else (hold, .5, HCROSS, HGAP)
        self.R, self.tail = {}, {}
        for r, q in rows.items():
            if q and q[-1][1] is None:
                raise ValueError(f"row {r}: a tone stands at the end; close it with an empty mark, `180@`")
            self.R[r] = q
        self.rows = sorted(self.R)
        self.move = {r for r in self.rows if only is None or r in only}
        self.X = {(r, i): a[1] for r in self.rows for i, a in enumerate(self.R[r])}
        self.X0 = dict(self.X)
        self.thin = dict.fromkeys(self.X, False)  # a single `|` may come out as `l` where the line has to give way by a dot or two
        self.link, self.down, self.bends = {}, {}, {}
        self.join()

    def join(self):
        for r in self.rows:
            if r + 1 not in self.R:
                continue
            up, low = ([(i, *s) for i, a in enumerate(self.R[q]) for s in strokes(a[2])] for q in (r, r + 1))
            near = []
            for i, a in enumerate(up):
                for j, b in enumerate(low):
                    m = self.R[r][a[0]][3] == self.R[r + 1][b[0]][3] != ""
                    d = abs(self.X0[r + 1, b[0]] + b[2] - self.X0[r, a[0]] - a[3])
                    if d <= (16 if m else 7):
                        near.append((d + .3 * abs(b[3] - b[2] - a[3] + a[2]) - 8 * m, i, j, m))
            done, used = set(), set()
            for _, i, j, m in sorted(near):
                a, b = up[i], low[j]
                if i in done or j in used or self.R[r][a[0]][3] == "FIX" == self.R[r + 1][b[0]][3]:
                    continue
                done.add(i)
                used.add(j)
                d = self.X0[r + 1, b[0]] + b[1] - self.X0[r, a[0]] - a[1]
                steps = tuple(s for s in C.STEPS.get(f"{a[4]} {b[4]}", []) if abs(s - d) <= (7 if m else 4))
                if not steps and not m:
                    continue
                k, q, o = (r, a[0]), (r + 1, b[0]), b[1] - a[1]
                steps = steps or (d,)
                up_ = a[4] in "|l" and b[4] in "|l" and a[4] + b[4] != "ll" and (abs(d) < 3 or m)  # three dots and more aside in the table: that may be another line
                stands = ("l" in (a[4], b[4]),) if up_ else ()
                room = (ROOM.get(a[4], 1.0) + ROOM.get(b[4], 1.0)) / 2
                self.link.setdefault(k, []).append((q, o, steps, d, m, stands, room))
                self.link.setdefault(q, []).append((k, -o, tuple(-s for s in steps), -d, m, stands, room))
                self.down[(*k, a[1])] = (*q, b[1]), a[4] == b[4], a[4]
        for k, (q, same, mark) in self.down.items():
            n = self.down.get(q)
            if n and same and n[1] and mark not in "|│":  # an upright has no slope to keep: `upright` holds it
                for z in (k, q, n[0]):
                    self.bends.setdefault(z[:2], []).append((k, q, n[0], mark == "l", ROOM.get(mark, 1.0)))
        self.chains, seen = [], set()
        for k in sorted(self.down):
            q = [k[:2]]
            while k in self.down and k not in seen:
                seen.add(k)
                k = self.down[k][0]
                q.append(k[:2])
            if len(q) > 1:
                self.chains.append(list(dict.fromkeys(q)))
        named = {}
        for k in self.X:
            n = self.R[k[0]][k[1]][3]
            if n not in ("", "FIX"):
                named.setdefault(n, []).append(k)
        self.chains += named.values()

    def mark(self, r, i, thin=None):
        return "l" if (self.thin[r, i] if thin is None else thin) else self.R[r][i][2]

    def forms(self, r, i):
        return (False, True) if self.R[r][i][2] == "|" and not re.match("FIX|jaw|cheek", self.R[r][i][3]) and any(q[5] for q in self.link.get((r, i), ())) else (False,)

    def gap(self, r, i, x, before, was=None):
        """was = is the mark before it an `l` in place of `|`? As it stands now, when nothing is said"""
        cls, _, t, _ = self.R[r][i]
        p = self.mark(r, i - 1, was) if i else ""
        if (old := getattr(cls, "was", None)) and W(old) == x - before - W(p):
            return 0, old
        c, s = fill(cls, x - before - W(p) if i else x, not i, p, t)
        if cls == "none" and i and s.strip(" 　") and (FACE.match(self.R[r][i][3]) or FACE.match(self.R[r][i - 1][3])):
            c += 5 * DOT * len(s.replace(" ", "").replace("　", ""))
        if cls == "none" and self.face is not None and in_face(self.face, r, x - W(s), s):
            c += SKIN
        return c * self.dear, s

    def pull(self, k, x, part=1.0, thin=None):
        thin = self.thin[k] if thin is None else thin
        c = (60 if self.R[k[0]][k[1]][3] == "FIX" else self.own) * (x - self.X0[k]) ** 2 + SWAP * thin
        for q, o, steps, d, m, stands, room in self.link.get(k, ()):
            dx = self.X[q] + o - x
            c += part * (upright(dx, thin or self.thin[q] or stands[0], m, self.most) if stands else off(dx, steps, d, m, self.most, room))
        return c

    def bend(self, k, x):
        c = 0
        for line in self.bends.get(k, ()):
            a, b, d = ((x if q[:2] == k else self.X[q[:2]]) + q[2] for q in line[:3])
            e = abs(d - 2 * b + a)
            if e:  # one slanting line, one step: dearer than a speck, or the lines stand on step more often and get twice as many stairs. `l` may give by a dot, white hides it
                c += 1 + .8 * e if line[3] and e <= 2 else line[4] * (20 + 6 * min(e, 6))
        return c

    def row(self, r, shake=0):
        """the best places of a whole row, the rows beside it as they stand; `shake` = by how much chance may outweigh the cost"""
        n, T = len(self.R[r]), []
        if not n or r not in self.move:
            return
        for i in range(n):
            here = range(self.X0[r, i] - self.far, self.X0[r, i] + self.far + 1)
            own = {(x, t): self.pull((r, i), x, thin=t) + self.bend((r, i), x) + (shake * math.log(-math.log(random.random() + 1e-12) + 1e-12) if shake else 0) for t in self.forms(r, i) for x in here}
            if i == 0:
                T.append({v: (self.gap(r, 0, v[0], 0)[0] + c, None) for v, c in own.items()})
                continue
            way = {x: min((T[-1][p][0] + self.gap(r, i, x, *p)[0], p) for p in T[-1]) for x in here}
            T.append({v: (way[v[0]][0] + c, way[v[0]][1]) for v, c in own.items()})
        v = min(T[-1], key=lambda v: T[-1][v][0])
        for i in range(n - 1, -1, -1):
            (self.X[r, i], self.thin[r, i]), v = v, T[i][v][1]

    def cost(self, rows):
        return sum(self.gap(r, i, self.X[r, i], self.X.get((r, i - 1), 0))[0] + self.pull((r, i), self.X[r, i], .5) + self.bend((r, i), self.X[r, i]) / 3
                   for r in rows for i in range(len(self.R[r])))

    def slide(self):
        """a whole line, or a stretch of its rows, moves together"""
        for q in self.chains:
            n = len(q)
            for u in range(n):
                for v in range(u + 1, n + 1):
                    if n > 9 and 4 < v - u < n and u and v < n:
                        continue
                    part = q[u:v]
                    if any(r not in self.move for r, _ in part):
                        continue
                    rows = sorted({z for r, _ in part for z in (r - 1, r, r + 1) if z in self.R})
                    old, best = [self.X[k] for k in part], (self.cost(rows), 0)
                    for d in (-3, -2, -1, 1, 2, 3):
                        if any(abs(o + d - self.X0[k]) > self.far for k, o in zip(part, old)):
                            continue
                        for k, o in zip(part, old):
                            self.X[k] = o + d
                        best = min(best, (self.cost(rows), d))
                    for k, o in zip(part, old):
                        self.X[k] = o + best[1]
            self.lean(q)

    def lean(self, q):
        """a line that stands one dot a row too steep or too flat, evenly: no single row and no stretch can better that, each breaks the even step first. So the whole of it, or its part above or below a mark, leans by one dot a row"""
        n = len(q)
        if n < 3 or any(r not in self.move for r, _ in q):
            return
        rows = sorted({z for r, _ in q for z in (r - 1, r, r + 1) if z in self.R})
        old = [self.X[k] for k in q]
        best = self.cost(rows), old
        for u in range(0, n - 1):
            for v in ((n - 1,) if u else range(2, n)):  # what lies outside u..v goes along as it is
                for fast in {u, (u + v) // 2, v}:
                    for d in (-1, 1):
                        new = [o + d * (min(max(i, u), v) - fast) for i, o in enumerate(old)]
                        if any(abs(x - self.X0[k]) > self.far for k, x in zip(q, new)):
                            continue
                        self.X.update(zip(q, new))
                        now = self.cost(rows)
                        if now < best[0] - .01:
                            best = now, new
        self.X.update(zip(q, best[1]))

    def run(self, rounds=6):
        last = None
        for n in range(rounds):
            for r in self.rows if n % 2 == 0 else self.rows[::-1]:
                self.row(r)
            self.slide()
            for r in self.rows:
                self.row(r)
            now = self.cost(self.rows)
            if last is not None and last - now < 1:
                break
            last = now
        return self

    def search(self, tries=4):
        """row by row it stops at the first arrangement that no single row and no single line can better: shaken loose and laid again, the cheapest one stays.
        Three pictures in a row each got a search of their own by hand, because the first arrangement had been taken for the best"""
        self.run()
        random.seed(tries)
        best = first = self.cost(self.rows), dict(self.X), dict(self.thin)
        for n in range(tries):
            self.X = dict(best[1] if n % 3 else self.X0)
            self.thin = dict(best[2])
            for shake in (12, 8, 5, 3, 2, 1, .5, 0):
                for r in random.sample(self.rows, len(self.rows)):
                    self.row(r, shake)
            self.slide()
            for r in self.rows:
                self.row(r)
            now = self.cost(self.rows)
            if now < best[0] - .5:
                best = now, dict(self.X), dict(self.thin)
        self.X, self.thin = best[1:]
        self.won = first[0], best[0]
        return self

    def text(self):
        out = []
        for r in range(max(self.rows, default=-1) + 1):
            out.append("".join(self.gap(r, i, self.X[r, i], self.X.get((r, i - 1), 0))[1] + self.mark(r, i) for i, a in enumerate(self.R.get(r, []))))
        return out

    def others(self, r, i, keep=2):
        """where a mark joins badly or its gap cannot be written: other marks (or the same one a few dots aside) that stand on the steps of the strokes above
        and below them, near the old place, with gaps that can be written: [(cost, mark, x)]"""
        cls, _, t, name = self.R[r][i]
        if name == "FIX" or not C.STROKE.fullmatch(t):
            return []
        ends = []  # (is it above?, x of that stroke, its mark)
        for k, (q, _, mark) in self.down.items():
            if q[:2] == (r, i):
                ends.append((True, self.X[k[:2]] + k[2], mark))
            elif k[:2] == (r, i):
                ends.append((False, self.X[q[:2]] + q[2], next(m for o, *_, m in strokes(self.R[q[0]][q[1]][2]) if o == q[2])))
        if not ends:
            return []
        mid = lambda g, x: x + float(E.pen(g)[0][[0, 17]].mean())
        here, out = mid(t, self.X[r, i]), []
        after = self.R[r][i + 1] if i + 1 < len(self.R[r]) else None
        before = self.X[r, i - 1] + W(self.R[r][i - 1][2]) if i else 0
        for g in CLOSE if t in CLOSE else OFFER:
            if t not in CLOSE and abs(E.lean_of(g) - E.lean_of(t)) > 10:  # that would be another line
                continue
            for x in range(self.X[r, i] - 9, self.X[r, i] + 10):
                away = abs(mid(g, x) - here)
                if away > 5 or x < before or (g, x) == (t, self.X[r, i]):
                    continue
                miss = [min((abs((x - at if up else at - x) - s) for s in C.STEPS.get(f"{m} {g}" if up else f"{g} {m}", ())), default=9) for up, at, m in ends]
                if max(miss) > 1:
                    continue
                c = fill(cls, x - before, not i, self.R[r][i - 1][2] if i else "", g)[0]
                if after:
                    c += fill(after[0], self.X[r, i + 1] - x - W(g), False, g, after[2])[0]
                if c <= 16:  # one width dot that a stroke hides is allowed
                    out.append((c / 7 + 2 * sum(miss) + .4 * away + (0 if g == t else 1) - 1.5 * sum(g == m for *_, m in ends) / len(ends), g, x))  # the mark of the line it stands in, first
        best = {}
        for q in sorted(out):
            best.setdefault(q[1], q)
        return sorted(best.values())[:keep]

    def offer(self, r, i):
        q = self.others(r, i)
        return "; on the steps above and below and writable: " + " or ".join(f"`{g}` at {x}" for _, g, x in q) if q else ""

    def wide(self, r, i):
        return self.X[r, i] - (self.X[r, i - 1] + W(self.R[r][i - 1][2]) if i else 0)

    def near(self, r, i, reach=9):
        """widths near this gap that are written with blanks alone"""
        return sorted(E.spared(self.wide(r, i), not i, reach)[:3])

    def notes(self):
        out = []
        for r in self.rows:
            for i, a in enumerate(self.R[r]):
                c, s = self.gap(r, i, self.X[r, i], self.X.get((r, i - 1), 0))
                if a[0] == "none" and self.face is not None and in_face(self.face, r, self.X[r, i] - W(s), s):
                    firm = [f"`{t}`" for _, _, t, name in ([self.R[r][i - 1]] if i else []) + [a] if name == "FIX"]
                    out.append(f"[FACE DOT] R{r:02d} x {self.X[r, i]} before `{a[2]}`: a width dot on the bare face, {self.wide(r, i)} dots ({' or '.join(map(str, self.near(r, i)))} need none)" + (f"; {' and '.join(firm)} may not move" if firm else "; its strokes give way only with a worse break in their lines") + self.offer(r, i) + ". A speck on the skin is seen: move one of the two by that much")
                elif c >= 7 * self.dear:
                    out.append(f"[GAP] R{r:02d} before `{a[2]}` x {self.X[r, i]}: " + (f"{self.wide(r, i)} dots cannot be written" if c >= 400 * self.dear else f"{self.wide(r, i)} dots need {s!r}") + f" ({' or '.join(map(str, self.near(r, i)))} need nothing): move one of its two sides in the table" + self.offer(r, i))
                if abs(self.X[r, i] - self.X0[r, i]) >= 6:
                    out.append(f"[FAR] R{r:02d} `{a[2]}` stands {self.X[r, i] - self.X0[r, i]:+d} dots from its place in the table: is the form still there?")
        for note in loose(self.text()):
            r, x = map(int, re.match(r"\[JOINT\] R(\d+)-\d+ x (\d+)", note).groups())
            i = next((i for i in range(len(self.R[r]) - 1, -1, -1) if self.X[r, i] <= x), None)  # the upper stroke of the break, then the lower one
            low = next((q[:2] for k, (q, _, _) in self.down.items() if i is not None and k[:2] == (r, i) and self.X[r, i] + k[2] == x), None)
            tell = self.offer(r, i) if i is not None else ""
            more = self.offer(*low) if low else ""
            out.append(note + (f"; R{r:02d}" + tell[1:] if tell else "") + (f"; R{r + 1:02d}" + more[1:] if more else ""))
        soft = [f"R{r:02d} x {self.X[r, i]}" for (r, i), t in self.thin.items() if t]
        if soft:
            out.append(f"[THIN] {len(soft)} `|` came out as `l`: there the line gives way by a dot or two, or the gap needs one, and the white above and below hides it: {', '.join(soft[:14])}" + (" .." if len(soft) > 14 else ""))
        return out


def in_face(mask, r, x, s):
    """does a width dot of the blank `s`, which begins at x of row r, stand in the bare face?"""
    return any(ch in ".:" and r < len(mask) and 0 <= (at := x + W(s[:i]) + 1) < len(mask[r]) and mask[r][at] for i, ch in enumerate(s)) if s.strip(" 　") else False


def loose(rows, least=3):
    """strokes under each other that miss each other by three dots and more. Many are two lines that merely pass (the master's works have 3 to 14 such places); the others are breaks."""
    return [f"[JOINT] R{r:02d}-{r + 1:02d} x {x} `{a}` then `{b}`: {o:+d} dots beside the master's step" for r, x, a, b, o in C.joins(rows) if abs(o) >= least and not watch.as_group(rows, r, x, a, b)]


def passing(note):
    """sorts `[JOINT]`s: three to six dots are a line that broke, more are mostly two lines that pass each other"""
    n = abs(int(re.search(r": ([+-]\d+) dots", note)[1]))
    return (n > 6, -n if n <= 6 else n)


def on_step(rows):
    """how many of a hundred strokes stand to the dot on one of the master's steps under the stroke above; the master's 67-92, one light sketch 58. A chain of `l` that slides on and on is not on step, only its first shift is"""
    q = C.joins(rows, both=True)
    bad = C.slid(q)
    return round(100 * sum(not v[4] and v[:2] not in bad for v in q) / len(q)) if q else 100


def seat(text, rounds=6, hold=None, tries=0, only=None, face=None):
    s = Seat(read(text), hold, only, face)
    s = s.search(tries) if tries else s.run(rounds)
    return s.text(), s.notes()
