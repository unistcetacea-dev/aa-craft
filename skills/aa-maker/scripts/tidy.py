"""The last step: every glyph stays, small groups of glyphs slide by some dots until each line keeps one step from row to row.

tidy(rows) -> rows. In the master's works a mark that stands three rows and more keeps the step of the row before in 96 of 100 rows.
Eyes, mouths and other pieces with kanji slide by one dot at most; nothing merges, no gap opens or closes, no tone changes.
"""
import re
from functools import lru_cache

import checks as C
import engine as E
import manner as M

FAR = 5
PULL = .03  # what a dot away from its old place costs, squared
GAP = .16
OFF = {0: 0.0, 1: .25, 2: 1.4, 3: 2.4}  # dots off the master's usual step between two marks
MANY = 3.0  # four dots and more off: that was meant so (an ornament, a crossing), no reason to slide
SAME = 6.0  # one mark, three rows: the second step is not the first one
MORE = .5  # and for each dot of the difference
DOTTED = {"‘,": (6,), "ﾟ｡": (8, 9), "｀､": (11, 12), ",′": (-6,), ",ﾞ": (-5, -6)}  # a dotted line has nothing but its step to hold it together: 312 of the master's 342 steps of `‘,` are 6, and 266 of 281 are the step before again
LOOSE = 7.0  # two dotted marks under each other on any other step
STILL = {"|", "│"}  # they fill their row: a dot aside is seen, five of them are a flight of stairs
WAYS = ((0, 1), (0, 2), (-1, 1), (0, 99), (-99, 1), (-1, 2))  # which units slide with unit i: from, to
TOGETHER = ((0, 3), (-2, 1), (-2, 2), (-1, 3), (-2, 3))
SLANTED = re.compile(r"[/／＼√∧ΛV∨ﾔヤ‘ﾟﾉノ｀]|,[′ﾞ]")
KANJI = re.compile(r"(?![丶八人厂丿一二三乂从介公仝癶彡辷个])[\u4e00-\u9fff]")  # what draws an eye; the others are strokes: `｀丶､` counted as an eye piece once and could not be moved


@lru_cache(maxsize=None)
def strokes(text):
    out, x, at = [], 0, 0
    for m in C.STROKE.finditer(text):
        x += E.width(text[at:m.start()])
        at = m.start()
        p = E.pen(m.group())[0]
        out.append((x, x + p[1], x + p[16], m.group()))
    return out


def texts(cls, w, was, left="", right=""):
    """the master's fillings of this width, the one that begins and ends like the old text first; left, right = the strokes beside it, a width dot goes to them"""
    if cls == "black":
        known = E.HABITS["text"]["black"].get(str(w), [])
        for t in known:
            if t[:1] == was[:1] and t[-1:] == was[-1:] and M.tone_name(t) == cls:
                return t
        if E.width(was) < 24:
            return None  # a small piece of black is part of a form
    s = E.filling(cls, w, False, left, right) if cls == "none" else E.filling(cls, w)
    if cls == "none" and s.count(".") + s.count(":") > 2:
        return None
    return s if E.width(s) == w and M.tone_name(s) == cls else None


class Row:
    def __init__(self, text, bound=()):
        """bound: [(x0, x1)], pieces whose dots inside stay as they were written"""
        self.units, self.gaps = [], []  # units: [x, [(offset, text)], strokes, reach]; gaps[i] = before unit i
        P = []
        for x, t, g in M.pieces(text):  # a piece that begins or ends with a tone of its own (`:i|`) is not cut there
            cuts = {0, len(t)}
            if g:
                for v in {v for q in bound for v in q if x < v < x + E.width(t)}:
                    cuts |= {i for i in range(1, len(t)) if E.width(t[:i]) == v - x}
            cuts = sorted(cuts)
            for i, j in zip(cuts, cuts[1:]):
                v = x + E.width(t[:i])
                P.append((v, t[i:j], g and not any(a <= v and v + E.width(t[i:j]) <= b and t[i:j].strip(" 　.") for a, b in bound if len(cuts) > 2)))
        x0 = 0
        gap = ""
        for x, t, g in P:
            if g:
                gap += t  # a cut can leave two of them in a row: white, and the dot with which a piece begins
                continue
            cls = M.tone_name(gap)
            free = not gap or x0 == 0 and not self.units or gap == texts(cls, E.width(gap), gap) or cls == "none"
            free = free and not any(a <= x - E.width(gap) and x + E.width(t) <= b for a, b in bound)
            if self.units and not free:  # a gap that is half blank, half tone keeps its text: both sides move together
                u = self.units[-1]
                u[1].append((x - u[0] - E.width(gap), gap))
                u[1].append((x - u[0], t))
            else:
                self.units.append([x, [(0, t)]])
                self.gaps.append((cls, gap))
            gap = ""
            x0 = x + E.width(t)
        self.tail = gap
        for u in self.units:
            word = "".join(t for _, t in u[1])
            u.append([(o + a, o + b, o + c, m) for o, t in u[1] for a, b, c, m in strokes(t)])
            if len(word) > 1 and C.STROKE.sub("", word):  # a link of a braid, a lace: when it stands under itself it is a mark, too
                u[2].append((0, 0, 0, "=" + word))
            u.append(1 if KANJI.search(word) else FAR)
            u.append(max(o + E.width(t) for o, t in u[1]))
        self.old = [u[0] for u in self.units]
        self.at = list(self.old)

    def gap(self, i):
        """cost of the gap before unit i, None = cannot be written"""
        cls, was = self.gaps[i]
        a = self.at[i - 1] + self.units[i - 1][4] if i else 0
        w, v = self.at[i] - a, E.width(was)
        blank = not was.strip(" 　.")
        if w == v:
            return GAP * (min(6.0, E.gap_cost(cls, w, i == 0)) if w else 0)
        if w <= 0 or v == 0 or (w < 3) != (v < 3) or cls == "none" and was.strip(" 　") not in ("", ".", ":"):  # the `i` of a blush, the `=` of a jaw
            return None
        if i == 0 and not blank:  # a tone that opens the row (a wall, the shade of the floor) stays as it is
            return None
        if i == 0:
            s = E.filling("none", w, True)
            return GAP * E.gap_cost("none", w, True) if E.width(s) == w else None
        return GAP * E.gap_cost(cls, w) if texts(cls, w, was) else None

    def marks(self):
        return [(x + a, x + b, x + c, m) for x, u in zip(self.at, self.units) for a, b, c, m in u[2]]

    def text(self):
        out, x = "", 0
        for i, u in enumerate(self.units):
            cls, was = self.gaps[i]
            w = self.at[i] - x
            out += was if w == E.width(was) else E.filling("none", w, True) if i == 0 else texts(cls, w, was, out[-1:], u[1][0][1])
            for _, t in u[1]:
                out += t
            x = self.at[i] + u[4]
        return out + self.tail


def links(marks):
    """{(row, i): j}: stroke i of a row goes on as stroke j of the row below"""
    L = {}
    for r, (up, low) in enumerate(zip(marks, marks[1:])):
        near = sorted((abs(b[1] - a[2]) + .3 * abs(b[2] - b[1] - a[2] + a[1]), i, j) for i, a in enumerate(up) for j, b in enumerate(low) if (abs(b[1] - a[2]) <= 24 if a[3][0] == "=" else abs(b[1] - a[2]) <= 9) and (a[3] == b[3] or a[3][0] != "=" != b[3][0]))
        done, used = set(), set()
        for _, i, j in near:
            if i not in done and j not in used:
                done.add(i)
                used.add(j)
                L[r, i] = j
    return L


def uneven(rows):
    """[(row, mark, step before, step after)] of every mark that stands three rows and changes its step, and the number of all threes"""
    marks = [Row(s).marks() for s in rows]
    L, out, n = links(marks), [], 0
    for (r, i), j in L.items():
        k = L.get((r + 1, j))
        if k is None or not marks[r][i][3] == marks[r + 1][j][3] == marks[r + 2][k][3]:
            continue
        a, b, c = marks[r][i][0], marks[r + 1][j][0], marks[r + 2][k][0]
        n += 1
        if b - a != c - b:
            out.append((r, marks[r][i][3], a, b - a, c - b))
    return out, n


def stairs(rows):
    """[(row, x, mark, steps)] of the slanting marks that stand four rows and more and do not keep one step: in the master's works 3 rows of 100, always a real turn"""
    S, out = Sheet(rows), []
    for q in S.runs():
        xs = [S.marks[r][i][0] for r, i in q]
        s = [b - a for a, b in zip(xs, xs[1:])]
        m = S.marks[q[0][0]][q[0][1]][3]
        turn = [b - a for a, b in zip(s, s[1:])]
        if min(turn, default=0) >= 0 or max(turn, default=0) <= 0:  # it bends one way only and by more than a dot: a curve
            if abs(s[-1] - s[0]) > 2:
                continue
        if len(q) > 3 and len(set(s)) > 1 and SLANTED.match(m):
            out.append((q[0][0], xs[0], m, s))
    return out


def jump(steps):
    """how far the worst step of a line lies from its middle one: one or two dots are roughness, three a stair"""
    mid = sorted(steps)[len(steps) // 2]
    return max(abs(s - mid) for s in steps)


def slanting(rows):
    """how many slanting lines of four rows and more there are"""
    S = Sheet(rows)
    return sum(len(q) > 3 and bool(SLANTED.match(S.marks[q[0][0]][q[0][1]][3])) for q in S.runs())


def dotted(rows, many=3, near=34):
    """([(row, x, mark, steps)] of dotted lines off their step, [(first row, last row, x, x)] of two that run side by side for three rows and more)"""
    S = Sheet(rows)
    lone = [(r, i) for r, m in enumerate(S.marks) for i, a in enumerate(m) if a[3] in DOTTED]
    out, runs, seen = [], [], set()
    for r, i in lone:
        if (r, i) in seen:
            continue
        q = [(r, i)]
        while (j := S.down.get(q[-1])) is not None and S.marks[q[-1][0] + 1][j][3] in DOTTED:
            q.append((q[-1][0] + 1, j))
        seen.update(q)
        runs.append({r: S.marks[r][i][0] for r, i in q})
        for a, b in zip(q, q[1:]):
            u, v = S.marks[a[0]][a[1]], S.marks[b[0]][b[1]]
            if u[3] == v[3] and v[0] - u[0] not in DOTTED[u[3]]:
                xs = [S.marks[r][i] for r, i in q]
                out.append((q[0][0], xs[0][0], " ".join(m[3] for m in xs), [n[0] - m[0] for m, n in zip(xs, xs[1:])]))
                break
    pairs = []
    for k, a in enumerate(runs):
        for b in runs[k + 1:]:
            both = [r for r in a if r in b and 0 < abs(a[r] - b[r]) <= near]
            if len(both) >= many:
                pairs.append((both[0], both[-1], a[both[0]], b[both[0]]))
    return out, pairs


NEVER = {("/", "|"), ("/", "＼"), ("‘,", "＼"), ("＼", "‘,"), ("／", "/"), ("／", "|"), ("|", "/"), ("‘,", "|"), ("|", "‘,"), ("＼", "|"), ("√", "/"), ("/", "√")}  # (mark, the one between): in one line in none of 46 works


def back(rows, named=None):
    """[(row, x, marks)]: a line that changes its slope for one row and takes it back. named = {name: [(row, x, text)]} of the plan: a shoulder and the frill under it are no line"""
    import watch as W
    S, out, name = Sheet(rows), [], W.whose(named)
    apart = lambda r, i, k, j: W.one_edge(name(r, S.marks[r][i][0]), name(k, S.marks[k][j][0])) is False
    same = {"l": "|", "│": "|", "i": "|", "｜": "|"}
    for (r, i), j in S.down.items():
        a, b = (same.get(m, m) for m in (S.marks[r][i][3], S.marks[r + 1][j][3]))
        q, n = (r + 1, j), 1
        if named and apart(r, i, r + 1, j):
            continue
        while (a, b) in NEVER and q in S.down and n <= (3 if (a, b) == ("√", "/") else 1):  # `√` and back over two or three rows stands in none either
            if named and apart(*q, q[0] + 1, S.down[q]):
                break
            q = q[0] + 1, S.down[q]
            c = S.marks[q[0]][q[1]][3]
            if same.get(c, c) != b:
                if same.get(c, c) == a:
                    out.append((r + 1, S.marks[r + 1][j][0], " ".join([a] + [b] * n + [a])))
                break
            n += 1
    return sorted(out)


class Sheet:
    fixed = frozenset()  # rows whose glyphs and dots stay

    def __init__(self, rows, bound=()):
        self.R = [Row(s, [b[1:] for b in bound if b[0] == r]) for r, s in enumerate(rows)]
        self.marks = [r.marks() for r in self.R]
        self.unit = [[k for k, u in enumerate(r.units) for _ in u[2]] for r in self.R]
        self.down = links(self.marks)
        self.up = {(r + 1, j): i for (r, i), j in self.down.items()}
        self.rowcost = {}
        for q in self.runs():
            if self.marks[q[0][0]][q[0][1]][3][0] == "=":
                for r, i in q:
                    self.R[r].units[self.unit[r][i]][3] = FAR

    def lines(self, r):
        """what the steps cost whose upper stroke stands in row r"""
        if not 0 <= r < len(self.R) - 1:
            return 0.0
        c, up, low = 0.0, self.marks[r], self.marks[r + 1]
        for i, a in enumerate(up):
            j = self.down.get((r, i))
            if j is None:
                continue
            b = low[j]
            d = b[0] - a[0]
            k = self.down.get((r + 1, j))
            h = self.up.get((r, i))
            alone = True
            if k is not None and a[3] == b[3] == self.marks[r + 2][k][3]:
                e = self.marks[r + 2][k][0] - b[0]
                alone = False
                if e != d:
                    c += SAME + MORE * min(6, abs(e - d))
            if a[3] == b[3] in DOTTED:
                off = min(abs(d - s) for s in DOTTED[a[3]])
                c += LOOSE * (off > 0) + MORE * min(6, off)
                continue
            if a[3] == b[3] in STILL and d:
                c += LOOSE + MORE * min(6, abs(d))
                continue
            steps = C.STEPS.get(f"{a[3]} {b[3]}")
            if steps:
                off = min(abs(d - s) for s in steps)
                in_run = not alone or h is not None and a[3] == b[3] == self.marks[r - 1][h][3]
                c += (.5 if in_run else 1) * OFF.get(off, MANY)
        return c

    def flat(self, r):
        """what the gaps and the way from the old places cost in row r; None = cannot be written"""
        row = self.R[r]
        key = r, tuple(row.at)
        if key not in self.rowcost:
            g = [row.gap(k) for k in range(len(row.units))]
            bad = None in g or any(abs(x - o) > u[3] for x, o, u in zip(row.at, row.old, row.units))
            self.rowcost[key] = None if bad else sum(g) + PULL * sum((x - o) ** 2 for x, o in zip(row.at, row.old))
        return self.rowcost[key]

    def cost(self, some):
        near = {q for r in some for q in (r - 2, r - 1, r)}
        out = sum(map(self.lines, near))
        for r in some:
            f = self.flat(r)
            if f is None:
                return None
            out += f
        return out

    def move(self, moves):
        """{row: new places}: taken when the picture gets better"""
        if self.fixed and self.fixed.intersection(moves):
            return False
        old = {r: self.R[r].at for r in moves}
        before = self.cost(moves)
        self.put(moves)
        after = self.cost(moves)
        if after is not None and (before is None or after < before - .02):
            return True
        self.put(old)
        return False

    def put(self, moves):
        for r, at in moves.items():
            self.R[r].at = list(at)
            self.marks[r] = self.R[r].marks()

    def ways(self, r, i, d):
        """rows of places in which unit i of row r has slid by d: alone, with a neighbour, with all behind it"""
        at, n = self.R[r].at, len(self.R[r].at)
        for a, b in WAYS:
            a, b = i + a if a > -99 else 0, i + b if b < 99 else n
            if 0 <= a and b <= n:
                yield [x + d if a <= k < b else x for k, x in enumerate(at)]

    def one_way(self, r, i, d, way):
        """the places when unit i slides by d in this one way, as far as the row has such neighbours"""
        at, n = self.R[r].at, len(self.R[r].at)
        a, b = max(0, i + way[0]), min(n, i + way[1])
        return [x + d if a <= k < b else x for k, x in enumerate(at)]

    def best_way(self, r, i, d):
        out = None
        keep = self.R[r].at
        for at in self.ways(r, i, d):
            self.R[r].at = at
            f = self.flat(r)
            if f is not None and (out is None or f < out[0]):
                out = f, at
        self.R[r].at = keep
        return out and out[1]

    def runs(self):
        """[(row, stroke)] of every mark that stands three rows and more"""
        out = []
        for r in range(len(self.R)):
            for i, a in enumerate(self.marks[r]):
                h = self.up.get((r, i))
                if h is not None and self.marks[r - 1][h][3] == a[3]:
                    continue
                q = [(r, i)]
                while (j := self.down.get(q[-1])) is not None and self.marks[q[-1][0] + 1][j][3] == a[3]:
                    q.append((q[-1][0] + 1, j))
                if len(q) > 2 or len(q) == 2 and a[3] in DOTTED:
                    out.append(q)
        return out

    def level(self, q):
        """a run gets one step, or the longest part of it does"""
        moved = False
        name = self.marks[q[0][0]][q[0][1]][3]
        known = (0,) if name in STILL else DOTTED.get(name)
        for size in range(len(q), 1 if known else 2, -1):
            for at in range(len(q) - size + 1):
                p = q[at:at + size]
                xs = [self.marks[r][i][0] for r, i in p]
                even = {b - a for a, b in zip(xs, xs[1:])}
                if len(even) == 1 and (not known or even <= set(known)):
                    return moved
                mean = (xs[-1] - xs[0]) / (size - 1)
                tries = []
                for s in known or range(round(mean) - 2, round(mean) + 3):
                    for x0 in range(xs[0] - 5, xs[0] + 6) if known else range(xs[0] - 3, xs[0] + 4):
                        tries.append((sum((x0 + s * k - x) ** 2 for k, x in enumerate(xs)), s, x0))
                for _, s, x0 in sorted(tries)[:14]:
                    moves = {}
                    for k, (r, i) in enumerate(p):
                        d = x0 + s * k - xs[k]
                        if d:
                            w = self.best_way(r, self.unit[r][i], d)
                            if w is None:
                                moves = None
                                break
                            moves[r] = w
                    if moves and self.move(moves):
                        return True
                if size < 4 or not SLANTED.match(self.marks[p[0][0]][p[0][1]][3]):
                    continue
                for _, s, x0 in sorted(tries)[:10]:  # the lines beside it go along, in every row the same ones
                    for way in WAYS[1:] + TOGETHER:
                        moves = {r: self.one_way(r, self.unit[r][i], x0 + s * k - xs[k], way) for k, (r, i) in enumerate(p) if x0 + s * k != xs[k]}
                        if moves and self.move(moves):
                            return True
        return moved


def wide(rows, most=8, fixed=()):
    """`│` and `｜` hold their stroke in the middle of 16 dots: where a plain `|` needs a width dot in white beside it, one of them often needs none.
    The master does so four times in a picture (0-8); of 158 such marks 122 stand where a plain one would have had to take a dot."""
    found = []
    for r, row in enumerate(rows):
        P = M.pieces(row)
        for i, (x, t, g) in enumerate(P):
            if g or t != "|" or i == 0:
                continue
            a = P[i - 1][1]
            b = P[i + 1][1] if i + 1 < len(P) else None
            if (a + (b or "")).strip(" 　.:") or M.tone_name(a) != "none" or b and M.tone_name(b) != "none":
                continue
            wa, wb = E.width(a) - 6, E.width(b) - 6 if b else 0
            if wa < 5 or b and wb < 5:
                continue
            na, nb = E.filling("none", wa, i == 1), E.filling("none", wb) if b else ""
            dots = lambda s: s.count(".") + s.count(":")
            save = dots(a) + dots(b or "") - dots(na) - dots(nb)
            if save > 0 and E.width(na) == wa and E.width(nb) == wb:
                found.append((-save, r, i, na, nb))
    out, done = list(rows), set()
    for n, (_, r, i, na, nb) in enumerate(sorted(found)[:most]):
        if r in done or r in fixed:  # its neighbours in this row have moved
            continue
        done.add(r)
        P = [t for _, t, _ in M.pieces(rows[r])]
        P[i - 1:i + 2] = [na, "│" if n % 3 < 2 else "｜", nb]
        out[r] = "".join(P)
    return out


def spans(rows, bound, least=1):
    """[(row, x, text)] -> [(row, x0, x1)] where these texts really stand"""
    out = []
    for r, x, t in bound:
        at = [i for i in range(len(rows[r])) if rows[r].startswith(t, i)] if 0 <= r < len(rows) and len(t) > least else []
        if at:
            a = min((E.width(rows[r][:i]) for i in at), key=lambda v: abs(v - x))
            if abs(a - x) <= 12:
                out.append((r, a, a + E.width(t)))
    return out


def tidy(rows, rounds=8, fixed=(), bound=(), solid=(), pinned=(), nailed=()):
    """fixed: rows that stay to the dot; bound: [(row, x, text)], pieces that slide as a whole; solid: [(row, x0, x1)], all that stands between two places stays to the dot; pinned: as bound, and they slide only for the step of a line; nailed: they never slide"""
    S = Sheet(rows, spans(rows, bound) + list(solid))
    running = {(r, S.unit[r][i]) for q in S.runs() for r, i in q}  # a link of a line that runs over the rows: the line's step is worth more than the pin
    for r, a, b in spans(rows, pinned, 0):
        for k, u in enumerate(S.R[r].units):
            if u[0] < b and u[0] + u[4] > a:
                word = "".join(t for _, t in u[1])
                u[3] = 0 if KANJI.search(word) else (FAR if len(word) < 3 else 3) if (r, k) in running else 0 if len(word) > 1 else 2
    for r, a, b in spans(rows, nailed, 0) + list(solid):
        for u in S.R[r].units:
            if u[0] < b and u[0] + u[4] > a:
                u[3] = 0
    S.fixed = frozenset(fixed)
    for _ in range(rounds):
        moved = 0
        for q in S.runs():
            moved += S.level(q)
        for r, row in enumerate(S.R):
            for i in range(len(row.units)):
                for d in (-1, 1, -2, 2):
                    for at in S.ways(r, i, d):
                        moved += S.move({r: at})
        if not moved:
            break
    out = wide([r.text() for r in S.R], fixed=S.fixed)
    ink = lambda t: re.sub("[ 　.:]", "", t)
    for r, s in enumerate(out):  # nothing may be lost on the way: no glyph, no gap
        if abs(E.width(s) - E.width(rows[r])) > FAR * 2 or r not in S.fixed and len(ink(s)) < len(ink(rows[r])) - 2 and M.tone_name(rows[r]) == "none":
            raise ValueError(f"tidy lost a part of row {r}: {rows[r]!r} became {s!r}")
    return [rows[r] if r in S.fixed else s for r, s in enumerate(out)]
