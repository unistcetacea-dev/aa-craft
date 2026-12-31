"""`T plain`, only when the user asks for it: a finished text written with the two ordinary blanks (5 and 11 dots) and a few dots instead of the thin Unicode ones.

Two blanks cannot make every width, so something has to give way. Row by row that breaks every edge. Here all rows are solved together: strokes that run on into each other keep the place they had to each other, whole columns move by 1-3 dots, and the tone takes up the rest (one sign more or less at the end of a run). Where that is not enough a `.` stands beside a stroke."""
import json
import random
import re
import subprocess
import sys
import tempfile
import time
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

import engine as E
import seat as Z
from scene import BLANKS, TAG

adv = E.char_width
FAR = 5  # no sign leaves its place by more
THIN = set(BLANKS) - set(" 　")
LINK = set("|│｜lｌ/／＼√VＶ∨∧ΥYУ八人乂ﾉノﾊﾚﾘⅥ{}()（）〈〉＜＞｀`‘’',､、ヽ丶〵〳ｲイ[]!")  # they run on into the next row
FRAME = {chr(k) for k in range(0x2500, 0x2580)}  # ruled lines: the frame of a comic page
LINK |= FRAME
STROKE = LINK | set("⌒_￣＿-~―─¨\"”“′´ー‐")
GRAIN = set(":i.")  # tone of 3 dots a sign: it can grow or shrink without being seen


@lru_cache(None)
def ink(c):
    """row and middle of the topmost and the lowest ink of a sign"""
    im = Image.new("L", (40, 18), 0)
    ImageDraw.Draw(im).text((8, 1), c, font=E.FONT, fill=255)
    p = im.load()
    rows = [[x - 8 for x in range(40) if p[x, y] > 100] for y in range(18)]
    ys = [y for y in range(18) if rows[y]]
    mid = lambda y: sum(rows[y]) / len(rows[y])
    return (ys[0], mid(ys[0]), ys[-1], mid(ys[-1])) if ys else (9, 0, 9, 0)


def cells(line):
    """[(x, sign, tags before it)] of a row, and the tags behind the last one. A blank between two words of a speech stays with the word behind it"""
    line = re.sub(f"(?<=[가-힣ㄱ-ㅣ.,!?…~])[{BLANKS}](?=[가-힣ㄱ-ㅣ])", "\0", line)
    x, out, tags = 0, [], ""
    for m in TAG.finditer(line):
        if (c := m[4]) is None:
            tags += m[0]
        elif c in BLANKS:
            x += adv(c)
        elif c == "\0":
            out.append((x, " ", tags))
            x, tags = x + adv(" "), ""
        else:
            out.append((x, c, tags))
            x, tags = x + adv(c), ""
    return out, tags


class Item:
    """what moves as one: `sign` a stroke or a chain of kanji, `run` a tone without gaps, `dots` a tone of spaced signs, `. . .` or `: : :`"""
    __slots__ = "kind x t n gap pre w".split()

    def __init__(self, kind, x, t="", n=0, gap=0, pre=""):
        self.kind, self.x, self.t, self.n, self.gap, self.pre = kind, x, t, n, gap, pre
        self.w = n * 3 + (n - 1) * gap if kind == "dots" else sum(map(adv, TAG.sub(lambda m: m[4] or "", t)))

    def side(self, left):
        if self.kind != "sign":
            return self.kind
        s = TAG.sub(lambda m: m[4] or "", self.t)
        return "stroke" if s[0 if left else -1] in STROKE else "kanji"


def items(row):
    out, i = [], 0
    while i < len(row):
        x, c, tags = row[i]
        j = i
        if c in ".:" and i + 1 < len(row) and (g := row[i + 1][0] - x - 3) in (5, 11, 16):
            while j + 1 < len(row) and row[j + 1][1:] == (c, "") and row[j + 1][0] - row[j][0] == g + 3:
                j += 1
            if j > i + 1:
                out.append(Item("dots", x, c, j - i + 1, g, tags))
                i = j + 1
                continue
        j = i
        if c in GRAIN:
            while j + 1 < len(row) and row[j + 1][1] in GRAIN and not row[j + 1][2] and row[j + 1][0] - row[j][0] == 3:
                j += 1
            if j > i:
                out.append(Item("run", x, "".join(q[1] for q in row[i:j + 1]), pre=tags))
                i = j + 1
                continue
        if out and out[-1].kind == "sign" and out[-1].x + out[-1].w == x:
            out[-1].t += tags + c
            out[-1].w += adv(c)
        else:
            out.append(Item("sign", x, tags + c))
        i += 1
    return out


@lru_cache(None)
def blanks(w, half=False):
    """(cost, blanks) of exactly w dots out of 5 and 11, never two halfwidth ones together; half = one stands before it"""
    if w == 0:
        return 0, ""
    if w < 5:
        return None
    got = []
    if w >= 11 and (q := blanks(w - 11)):
        got.append((q[0] + .02, "　" + q[1]))
    if not half and (q := blanks(w - 5, True)):
        got.append((q[0] + .03, " " + q[1]))
    return min(got, default=None)


BEHIND = {"kanji": 1.6, "stroke": 4, "run": 2.5, "dots": .8}
BEFORE = {"kanji": 1.6, "stroke": 2.6, "run": 2.5, "dots": .8, }


@lru_cache(None)
def fill(w, was, a, b, calm=False):
    """the best writing of a gap of w dots that was `was` wide; a, b = what stands beside it, a None = the start of a row"""
    if w < 0 or was == 0 and w and a in ("kanji", "stroke") and b in ("kanji", "stroke"):
        return None
    if w == 0:
        return (4 if was > 5 else 0 if was < 5 else 2.5) + (5 if calm and was > 2 else 0), ""
    got = []
    for i in (0, 1):
        for j in (0, 1, 2):
            if (rest := w - 3 * (i + j)) < 0 or a is None and i:
                continue
            q = blanks(rest, a is None)  # a halfwidth blank at the start of a row is swallowed
            if q is None or i and j and not q[1]:
                continue
            dots = (BEHIND[a] if i else 0) + (BEFORE[b] if a else 7) * (j + 2 * (j > 1))
            tight = 4 if i + j and a == b == "stroke" and was < 8 else 0  # inside a rope, a strap, a finger
            got.append((q[0] + dots * (3 if calm else 1) + (1.5 if was == 0 else 0) + tight, "." * i + q[1] + "." * j))
    return min(got, default=None)


@lru_cache(100000)
def joined(gap, t):
    """the gap before t. A colour ends right behind its last sign and the next begins right before its first: a dot takes the colour of the stroke it stands beside"""
    if t[:1] != "[" or not (m := re.match(r"((?:\[/[^\]]*\])*)((?:\[(?:clr|bld|aa)[^\]]*\])*)(.*)", t, re.S)):
        return gap + t
    left, white, right = re.match(r"(\.*)([ 　]*)(\.*)", gap).groups()
    return left + m[1] + white + m[2] + right + m[3]


def variants(q):
    """[(cost, how far its left edge goes, width, text)]: a tone may be a sign longer or shorter"""
    if q.kind == "sign":
        return [(0, 0, q.w, q.t)]
    if q.kind == "dots":
        return [(.5 * abs(d), 0, (q.n + d) * 3 + (q.n + d - 1) * q.gap, q.pre + blanks(q.gap)[1].join(q.t * (q.n + d))) for d in (-1, 0, 1)]
    t, two = q.t, len(set(q.t)) > 1
    regular = all(t[k] == t[k + 2] for k in range(len(t) - 2)) if two else True
    price = .4 if len(t) > 5 else 1.2 if two else 2.2
    out = []
    for l in (-1, 0, 1):
        for r in (-1, 0, 1):
            if (l > 0 or r > 0) and not regular or l + r <= -len(t):
                continue
            u = t[max(0, -l):len(t) + min(0, r)]
            u = (t[1 if two else 0] if l > 0 else "") + u + (t[-2 if two else -1] if r > 0 else "")
            out.append((price * (abs(l) + abs(r)), -3 * l, 3 * len(u), q.pre + u))
    return out


class Text:
    def __init__(self, rows, calm=()):
        """calm = [(first row, last row, first x, last x)]: boxes in which a dot is paid three times over (a face, a hand)"""
        got = [cells(r) for r in rows]
        self.I, self.tail, self.R, self.calm = [items(q) for q, _ in got], [t for _, t in got], len(rows), calm
        self.V = [[variants(q) for q in row] for row in self.I]
        self.L = [self.links(r) for r in range(self.R - 1)]
        self.s = 0
        self.memo = {}
        self.d = [None] * self.R
        self.t = [""] * self.R

    def strokes(self, r):
        for k, q in enumerate(self.I[r]):
            if q.kind == "sign":
                x = q.x
                for m in TAG.finditer(q.t):
                    if c := m[4]:
                        if c in LINK:
                            yield k, x, c, ink(c)
                        x += adv(c)

    def links(self, r):
        """[(piece in row r, piece in row r + 1, weight)]: strokes whose ends meet"""
        low, out = [q for q in self.strokes(r + 1) if q[3][0] <= 8], []
        for k, x, c, a in self.strokes(r):
            if a[2] >= 11:
                near = sorted((abs(x + a[3] - y - b[1]), m, e) for m, y, e, b in low if abs(x + a[3] - y - b[1]) <= 5)
                out += [(k, m, 60 if c in FRAME and e in FRAME else 9 if c == e == "|" else 6 if c == e else 4) for _, m, e in near[:2]]
        return out

    def pull(self, r, d=None):
        """what the links to the rows beside cost piece by piece: {piece: [(place it is drawn to, weight)]}"""
        out = {}
        for up in (True, False):
            q = r - 1 if up else r + 1
            if 0 <= q < self.R and self.d[q]:
                for k, m, w in self.L[r - 1 if up else r]:
                    a, b = (m, k) if up else (k, m)
                    out.setdefault(a, []).append((self.d[q][b], 1.5 * w))
        return out

    def solve(self, r):
        """`best`, remembered: while columns are tried the same row comes back beside the same neighbours again and again"""
        near = [tuple(self.d[q] or ()) if 0 <= q < self.R else () for q in (r - 1, r + 1)]
        key = (self.s, r, *near)
        if key not in self.memo:
            if len(self.memo) > 200000:
                self.memo.clear()
            self.memo[key] = self.best(r)
        return self.memo[key]

    def best(self, r, wide=30):
        """the best row beside the rows above and below as they stand: (cost, how far each piece went, text). What costs `wide` more than the cheapest at the same place is not followed"""
        row, pull = self.I[r], self.pull(r)
        if not row:
            return 0, [], ""
        own = lambda q: .06 if q.kind != "sign" else .15
        price = lambda k, d: own(row[k]) * d * d + sum(w * min((d - p) ** 2, 9) for p, w in pull.get(k, ()))
        calm = lambda q: any(a <= r <= b and x <= q.x < y for a, b, x, y in self.calm)
        ends, back = {0: (0, None)}, []  # where the row ends so far: (cost, key of the state before)
        for k, q in enumerate(row):
            was = q.x + self.s - (row[k - 1].x + self.s + row[k - 1].w if k else 0)
            a, b, now = row[k - 1].side(False) if k else None, q.side(True), {}
            hush = calm(q)
            cheap = [(price(k, d), d) for d in range(-FAR, FAR + 1)]
            top = min(cheap)[0] + wide
            for p, d in cheap:
                if p > top:
                    continue
                for co, left, w, t in self.V[r][k]:
                    x = q.x + self.s + d + left
                    for e, (z, key) in ends.items():
                        f = fill(x - e, was, a, b, hush)
                        if f and ((d, x + w) not in now or z + co + f[0] + p < now[d, x + w][0]):
                            now[d, x + w] = (z + co + f[0] + p, key, f[1], t)
            if not now and wide < 9999:
                return self.best(r, 9999)
            if not now:
                raise SystemExit(f"row {r}: no way to write the gap before {q.t or '. .'} at dot {q.x}")
            back.append(now)
            ends = {}
            for key, (z, *_) in now.items():
                if key[1] not in ends or z < ends[key[1]][0]:
                    ends[key[1]] = (z, key)
            top = min(ends.values())[0] + wide
            ends = {e: q for e, q in ends.items() if q[0] <= top}
        key = min(back[-1], key=lambda k: back[-1][k][0])
        cost, d, t = back[-1][key][0], [], []
        for now in reversed(back):
            d.append(key[0])
            t.append(joined(*now[key][2:]))
            key = now[key][1]
        return cost, d[::-1], "".join(reversed(t))

    def lay(self, r):
        cost, self.d[r], self.t[r] = self.solve(r)
        return cost

    def cost(self, rows):
        """of these rows as they stand, every link once"""
        z = 0
        for r in rows:
            z += self.solve(r)[0]
            if r - 1 in rows:
                z -= sum(1.5 * w * min((self.d[r - 1][k] - self.d[r][m]) ** 2, 9) for k, m, w in self.L[r - 1])
        return z

    def columns(self, least=0):
        """pieces that hang together through their links, `least` = only through those of this weight and more: uprights, the frame of a page"""
        root = {}

        def top(a):
            while root.setdefault(a, a) != a:
                a = root[a]
            return a

        for r, row in enumerate(self.L):
            for k, m, w in row:
                if w >= least:
                    root[top((r, k))] = top((r + 1, m))
        out = {}
        for a in list(root):
            out.setdefault(top(a), []).append(a)
        return sorted(sorted(q) for q in out.values())

    def rows_settle(self, order, times):
        for n in range(times):
            before = [self.d[r] for r in order]
            for r in order if n % 2 else reversed(order):
                self.lay(r)
            if before == [self.d[r] for r in order]:
                break

    def shift(self, part, by):
        for r in {r for r, _ in part}:
            self.d[r] = list(self.d[r])
        for r, k in part:
            self.d[r][k] = max(-FAR, min(FAR, self.d[r][k] + by))

    def pieces(self, col, rnd):
        """the column, its two halves at some row, and the stretches between its breaks, one of them cut once more: a stretch that stands a dot aside goes back as one, or as much of it as can"""
        a, b, out = col[0][0], col[-1][0], [col]
        if b - a > 3:
            cut = rnd.randint(a + 1, b - 1)
            out += [[q for q in col if q[0] <= cut], [q for q in col if q[0] > cut]]
        own = {q: [q] for q in col}
        for r in range(a, b):
            for k, m, _ in self.L[r]:
                if (r, k) in own and (r + 1, m) in own and self.d[r][k] == self.d[r + 1][m] and (p := own[r, k]) is not (q := own[r + 1, m]):
                    p += q
                    for e in q:
                        own[e] = p
        runs = sorted({id(q): sorted(q) for q in own.values()}.values(), key=len)
        if len(runs) > 1:
            out += rnd.sample(runs, min(len(runs), 6))
            q = rnd.choice(runs)
            if q[-1][0] - q[0][0] > 3:
                cut = rnd.randint(q[0][0] + 1, q[-1][0] - 1)
                out += [[e for e in q if e[0] <= cut], [e for e in q if e[0] > cut]]
        return [q for q in out if q]

    def settle(self, seconds, seed=1):
        """rows one after another until nothing moves; then, for so long, whole columns or `pieces` of one by 1-3 dots, each kept when these rows and their neighbours come out cheaper. When none does any more some are pushed at random and all begins again from there; the best state stays"""
        end, rnd = time.time() + seconds, random.Random(seed)
        for n in range(12):
            before = [list(q or []) for q in self.d]
            order = list(range(self.R))
            if way := (n + seed) % 3:  # each start goes over the rows in another order
                order.reverse() if way == 1 else rnd.shuffle(order)
            for r in order:
                self.lay(r)
            if before == self.d or time.time() > end and n > 1:
                break
        everything, cols = range(self.R), self.columns()
        cols += [q for q in self.columns(9) if q not in cols]
        best = (self.cost(everything), list(self.d), list(self.t))
        while cols and time.time() < end:
            went = True
            while went and time.time() < end:
                went = False
                rnd.shuffle(cols)
                for col in cols:
                    for part in self.pieces(col, rnd):
                        rows = range(max(0, part[0][0] - 1), min(self.R, part[-1][0] + 2))
                        now = self.cost(rows)
                        for by in (1, -1, 2, -2, 3, -3):
                            if time.time() > end:
                                break
                            kept = {r: (self.d[r], self.t[r]) for r in rows}
                            self.shift(part, by)
                            self.rows_settle(rows, 3)
                            if self.cost(rows) < now - 1e-6:
                                went = True
                                break
                            for r, (d, t) in kept.items():
                                self.d[r], self.t[r] = d, t
            if (z := self.cost(everything)) < best[0] - 1e-6:
                best = (z, list(self.d), list(self.t))
            else:
                self.d, self.t = list(best[1]), list(best[2])
            for col in rnd.sample(cols, min(len(cols), 3)):
                self.shift(col, rnd.choice((-2, -1, 1, 2)))
            self.rows_settle(everything, 3)
        _, self.d, self.t = best

    def margin(self):
        """how far the whole picture goes to the right: 0, unless its outline stands where no blank reaches"""
        cost = {}
        for self.s in range(12):
            try:
                cost[self.s] = sum(self.solve(r)[0] for r in range(self.R)) * (1.1 if self.s else 1)
            except SystemExit:
                pass
        if not cost:
            self.s = 0
            self.solve(0)
        self.s = min(cost, key=cost.get)


BARE = re.compile(r"[.:i\s" + BLANKS + "]")
LOOSE = re.compile(r"([|＼ヽ])([ 　]+)\.(?=[‘＼ヽ｀])")  # before these a dot hangs in the air: to the foot of the stroke before it


def start(rows, calm, s, seconds, seed):
    T = Text(rows, calm)
    T.s = s
    T.settle(seconds, seed)
    return T.cost(range(T.R)), T.d, T.t


def write(rows, seconds=25, calm=(), starts=4):
    """(new rows, the solved Text): several starts beside each other, each a process of its own, the cheapest stays"""
    T = Text(rows, calm)
    T.margin()
    if starts < 2:
        got = [start(rows, calm, T.s, seconds, 0)]
    else:
        with tempfile.TemporaryDirectory() as d:
            job = Path(d) / "job.json"
            job.write_text(json.dumps([rows, list(calm), T.s, seconds]), encoding="utf-8")
            run = [subprocess.Popen([sys.executable, "-X", "utf8", __file__, str(job), str(k)], stdout=subprocess.PIPE, encoding="utf-8") for k in range(starts)]
            got = [json.loads(t) for p in run if (t := p.communicate()[0])]
        if not got:
            raise SystemExit("none of the starts came to an end: nothing written")
    done = lambda t: [LOOSE.sub(r"\1.\2", q) + tail for q, tail in zip(t, T.tail)]
    _, T.d, T.t = min(got, key=lambda q: q[0] + 4 * len(Z.loose([TAG.sub(lambda m: m[4] or "", t) for t in done(q[2])])))
    new = done(T.t)
    for r, (a, b) in enumerate(zip(rows, new)):
        if BARE.sub("", TAG.sub(lambda m: m[4] or "", a)) != BARE.sub("", TAG.sub(lambda m: m[4] or "", b)) or TAG.sub(lambda m: "" if m[4] else m[0], a) != TAG.sub(lambda m: "" if m[4] else m[0], b):
            raise SystemExit(f"row {r} lost a sign or a tag: nothing written")
    return new, T


def said(rows, new, T):
    """what changed, in words"""
    went = [abs(d) for row, ds in zip(T.I, T.d) for q, d in zip(row, ds) if q.kind == "sign"]
    joint = [abs(T.d[r][k] - T.d[r + 1][m]) for r, row in enumerate(T.L) for k, m, _ in row]
    dots = sum(t.count(".") for t in new) - sum(t.count(".") for t in rows)
    out = [f"strokes and kanji: {sum(d == 0 for d in went)} of {len(went)} where they were, {sum(0 < d < 3 for d in went)} by 1-2 dots, {sum(d > 2 for d in went)} by 3-{FAR}" + (f"; the whole picture {T.s} dots to the right" if T.s else ""),
           f"strokes that run on into each other: {joint.count(0)} of {len(joint)} as before, {joint.count(1)} one dot off, {sum(d > 1 for d in joint)} more; `.` {dots:+d}"]
    first = [q[0].x for q in T.I if q]
    if len(first) > 2 and first[0] == 0 and min(first[1:3]) > 60:
        out.append("[FIRST ROW] it begins at dot 0 and the next ones far to the right: its blanks were swallowed when the text was pasted. Put them back and run this again")
    return out


if __name__ == "__main__":  # one start of `write`
    rows, calm, s, seconds = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(start(rows, calm, s, seconds, int(sys.argv[2]))))
