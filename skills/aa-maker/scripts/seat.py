"""The picture as a table, and every stroke on its step under the stroke above it, all rows at once.

table(rows) writes a finished text as a table, one line a row: `07 _ 153@＼_ h 204@|#edge` = tone of the gap (`_` white, `h` hair, `d` dense,
`b` black, `f` fine, `s` sheer), then x@glyphs#line. A line name is needed only where the marks of one edge stand far from each other or where
the edge has to hold; `#FIX` stays to the dot (eyes, mouth). An empty mark, `120@`, is the border between two tones or tone and white.
seat(text of a table) -> (rows, notes): which glyphs stand there stays; where they stand is chosen for the whole picture together: the master's steps between
the two marks (steps.json, also between different ones), one step through a whole line, gaps that can be written without a speck.
tidy.py looks at equal marks only; the joint between two different marks, a dotted run that passes on to a solid one, the two-row beat
of a braid are seen here.
"""
import re
from functools import lru_cache

import checks as C
import engine as E
import manner as M
import tidy as D
import watch

LETTER = {"_": "none", "h": "hair", "d": "dense", "b": "black", "f": "fine", "s": "sheer"}
NAME = {v: k for k, v in LETTER.items()}
OFF = (0, 6, 12, 24, 38, 55, 75, 99, 130)  # dots beside the master's step
CROSS = 14.0  # two strokes that merely stand near each other: more than this no joint may cost
FAR = 9
OFFER = "| / ／ ＼ l ‘, `､ √ ﾉ ノ 〈 〉 V/ /∧ /, ′".split()  # what may stand for one another inside a line
CLOSE = "八 乂 人 V ∧".split()  # what closes or forks one: offered only for each other
HCROSS, HGAP = 60.0, 2.0  # places chosen by hand (`hold`): what stands near each other there is meant to join, and a speck costs twice
STRIP = {5: "_", 8: "-", 10: "ﾆ", 13: "-_", 15: "ニ", 18: "ﾆ-", 20: "ﾆﾆ"}
PALE = {5: 2, 8: 4, 13: 9, 18: 4}
W = E.width


AGAIN = {"hair": ":ｉ", "dense": ":iｉ", "black": "ニﾆ=-_", "fine": ".:"}  # a tone made of nothing else can be written again at any width


def table(rows):
    kept = lambda t: t.replace(" ", "␣").replace("　", "▭")
    out = []
    for r, row in enumerate(rows):
        line, weld = [], False
        for x, t, gap in M.pieces(row.rstrip()):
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
                if a or not line or line[-1] in LETTER or "#" in line[-1]:
                    line += ["_", f"{x + W(a)}@{kept(b)}"]
                else:
                    line[-1] += kept(b)
                weld = not c
                continue
            if W(a) >= 11 or not line and a:
                line += ["_", f"{x + W(a)}@"]
            line.append(NAME[cls])
            if W(c) >= 11:
                line += [f"{x + W(a + b)}@", "_"]
        if line and line[-1] in LETTER:  # what a row ends with needs an end
            line = line[:-1] if line[-1] == "_" else line + [f"{W(row.rstrip())}@"]
        if line:
            out.append(f"{r:02d} " + " ".join(line))
    return "\n".join(out) + "\n"


def read(text):
    rows = {}
    for n, l in enumerate(text.lstrip("\ufeff").split("\n"), 1):
        l = re.split(r"(?:^|\s)//\s", l)[0].split()
        if not l:
            continue
        if not l[0].isdigit() or int(l[0]) in rows:
            raise ValueError(f"line {n}: a row begins with its number, each row once: {' '.join(l)[:60]}")
        row, c = [], "_"
        for t in l[1:]:
            if t in LETTER:
                c = t
                continue
            m = re.fullmatch(r"(-?\d+)@([^#]*)(?:#(.+))?", t)
            if not m and row and c == "_" and not re.search("[A-Za-z0-9@#]", t):  # `_､ ''｀`: a piece with a blank in it, written as it is
                q = row.pop()
                row.append((*q[:2], q[2] + " " + t, q[3]))
                continue
            if not m:
                raise ValueError(f"row {l[0]}: `{t}` is neither a tone ({' '.join(LETTER)}) nor x@glyphs#line")
            row.append((LETTER[c], int(m[1]), m[2].replace("␣", " ").replace("▭", "　"), m[3] or ""))
            c = "_"
        if c != "_":
            row.append((LETTER[c], None, "", ""))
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
    s = E.filling(cls, w, first)
    if cls == "none" and first and w < 69 and w % 11 == 0:
        s = "　" * (w // 11)
    if cls == "none" and not first and (W(s) != w or re.search("[.:]", s)):  # the dot stands where a stroke hides it
        a = E.filling("none", w - 3) if w > 3 else ""
        if w == 3 or a and W(a) == w - 3 and not re.search("[.:]", a):
            s = a + ("." if after[:1] in "/／√" else ":") if after[:1] and after[:1] in "/／√|l" else ":" + a if before[-1:] and before[-1:] in "|l" else s
    if W(s) != w:
        return 500, s
    if cls == "none":
        k = len(re.findall("[.:]", s))
        hid = after[:1] and after[:1] in "/／|l" and s[-1:] in ".:" or before[-1:] and before[-1:] in "|l" and s[:1] in ".:"
        return (0 if not k else 1 if first else 14 if k == 1 and hid else 30 if k == 1 else 28 * k), s  # a speck on white is seen before a stroke that stands one dot off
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
def off(dx, steps, want, held, most=CROSS):
    c = min(OFF[min(8, abs(dx - s))] + .12 * (s - want) ** 2 for s in steps)
    return c if held else min(c, most)


class Seat:
    def __init__(self, rows, hold=None):
        """hold = so many dots at most a mark may leave the place it has in the table: for places chosen by hand, whose form shall stay"""
        self.far, self.own, self.most, self.dear = (FAR, .05, CROSS, 1) if hold is None else (hold, .5, HCROSS, HGAP)
        self.R, self.tail = {}, {}
        for r, q in rows.items():
            if q and q[-1][1] is None:
                raise ValueError(f"row {r}: a tone stands at the end; close it with an empty mark, `180@`")
            self.R[r] = q
        self.rows = sorted(self.R)
        self.X = {(r, i): a[1] for r in self.rows for i, a in enumerate(self.R[r])}
        self.X0 = dict(self.X)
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
                self.link.setdefault(k, []).append((q, o, steps, d, m))
                self.link.setdefault(q, []).append((k, -o, tuple(-s for s in steps), -d, m))
                self.down[(*k, a[1])] = (*q, b[1]), a[4] == b[4], a[4]
        for k, (q, same, mark) in self.down.items():
            n = self.down.get(q)
            if n and same and n[1]:
                for z in (k, q, n[0]):
                    self.bends.setdefault(z[:2], []).append((k, q, n[0], mark in "|l│"))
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

    def gap(self, r, i, x, before):
        cls, _, t, _ = self.R[r][i]
        p = self.R[r][i - 1][2] if i else ""
        c, s = fill(cls, x - before - W(p) if i else x, not i, p, t)
        return c * self.dear, s

    def pull(self, k, x, part=1.0):
        c = (60 if self.R[k[0]][k[1]][3] == "FIX" else self.own) * (x - self.X0[k]) ** 2
        for q, o, steps, d, m in self.link.get(k, ()):
            c += part * off(self.X[q] + o - x, steps, d, m, self.most)
        return c

    def bend(self, k, x):
        c = 0
        for line in self.bends.get(k, ()):
            a, b, d = ((x if q[:2] == k else self.X[q[:2]]) + q[2] for q in line[:3])
            e = abs(d - 2 * b + a)
            if e:  # one slanting line, one step: dearer than a speck, or the lines stand on step more often and get twice as many stairs. An upright may give by a dot
                c += 1 + .8 * min(e, 4) if line[3] and e <= 2 else 20 + 6 * min(e, 6)
        return c

    def row(self, r):
        """the best places of a whole row, the rows beside it as they stand"""
        n, T = len(self.R[r]), []
        if not n:
            return
        for i in range(n):
            here = range(self.X0[r, i] - self.far, self.X0[r, i] + self.far + 1)
            own = {x: self.pull((r, i), x) + self.bend((r, i), x) for x in here}
            T.append({x: (self.gap(r, 0, x, 0)[0] + own[x], None) for x in here} if i == 0 else
                     {x: min((T[-1][p][0] + self.gap(r, i, x, p)[0] + own[x], p) for p in T[-1]) for x in here})
        x = min(T[-1], key=lambda v: T[-1][v][0])
        for i in range(n - 1, -1, -1):
            self.X[r, i], x = x, T[i][x][1]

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

    def text(self):
        out = []
        for r in range(max(self.rows, default=-1) + 1):
            out.append("".join(self.gap(r, i, self.X[r, i], self.X.get((r, i - 1), 0))[1] + a[2] for i, a in enumerate(self.R.get(r, []))))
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

    def notes(self):
        out = []
        for r in self.rows:
            for i, a in enumerate(self.R[r]):
                c, s = self.gap(r, i, self.X[r, i], self.X.get((r, i - 1), 0))
                if c >= 7 * self.dear:
                    out.append(f"[GAP] R{r:02d} before `{a[2]}` x {self.X[r, i]}: " + ("cannot be written" if c >= 400 * self.dear else f"needs {s!r}") + ": move one of its two sides in the table" + self.offer(r, i))
                if abs(self.X[r, i] - self.X0[r, i]) >= 6:
                    out.append(f"[FAR] R{r:02d} `{a[2]}` stands {self.X[r, i] - self.X0[r, i]:+d} dots from its place in the table: is the form still there?")
        for note in loose(self.text()):
            r, x = map(int, re.match(r"\[JOINT\] R(\d+)-\d+ x (\d+)", note).groups())
            i = next((i for i in range(len(self.R[r]) - 1, -1, -1) if self.X[r, i] <= x), None)  # the upper stroke of the break, then the lower one
            low = next((q[:2] for k, (q, _, _) in self.down.items() if i is not None and k[:2] == (r, i) and self.X[r, i] + k[2] == x), None)
            tell = self.offer(r, i) if i is not None else ""
            more = self.offer(*low) if low else ""
            out.append(note + (f"; R{r:02d}" + tell[1:] if tell else "") + (f"; R{r + 1:02d}" + more[1:] if more else ""))
        return out


def loose(rows, least=3):
    """strokes under each other that miss each other by three dots and more. Many are two lines that merely pass (the master's works have 3 to 14 such places); the others are breaks."""
    return [f"[JOINT] R{r:02d}-{r + 1:02d} x {x} `{a}` then `{b}`: {o:+d} dots beside the master's step" for r, x, a, b, o in C.joins(rows) if abs(o) >= least and not watch.as_group(rows, r, x, a, b)]


def passing(note):
    """sorts `[JOINT]`s: three to six dots are a line that broke, more are mostly two lines that pass each other"""
    n = abs(int(re.search(r": ([+-]\d+) dots", note)[1]))
    return (n > 6, -n if n <= 6 else n)


def on_step(rows):
    """how many of a hundred strokes stand to the dot on one of the master's steps under the stroke above; the master's 76-94, one light sketch 60"""
    q = C.joins(rows)
    return round(100 * sum(not v[4] for v in q) / len(q)) if q else 100


def seat(text, rounds=6, hold=None):
    s = Seat(read(text), hold).run(rounds)
    return s.text(), s.notes()
