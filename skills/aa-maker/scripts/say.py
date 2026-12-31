"""How the notices of a round are handed over: the face first, what is missing or broken next, what only reads badly after it, what is good to know last; the same advice is said once. A round of 130 lines in the order of the code hid the one line that mattered."""
import re

FACE = ("EYE", "GAZE", "LID", "TWO EYES", "CORNER", "JAW", "CHIN", "FACE", "NOSE", "MOUTH", "ROOF", "ONE PART")
GONE = ("HABIT", "MADE UP", "HOLD", "NO DRAWING", "EMPTY", "LEFT", "OUT", "WIDE", "GAP", "FLOOD", "HOLE", "OPEN", "ENDS", "HANG", "LOOSE", "FAR", "RUN", "FONT", "SHIFTED", "UNDIVIDED", "SMALL", "SOFT", "SUNK", "SCRAP", "SAME TONE", "TONE HOLE", "OPTION")
KNOW = ("BESIDE", "MOVED", "NUDGED", "JOINED", "MORE", "NAMES", "NAME", "UNSEEN", "STACK")
HEADS = ("THE FACE", "MISSING OR BROKEN", "READS BADLY", "GOOD TO KNOW")

# places of 100 rows in finished works: middle and nine of ten (357 of one artist, 49 of another, whose dots are the evenest)
USUAL = {"JOINT": (42, 70, 22)}


def tag(s):
    m = re.match(r"\[([A-Z][A-Z ]*)\]", s)
    return m[1] if m else ""


def group(s):
    t = tag(s)
    first = lambda words: any(t == w or t.startswith(w + " ") for w in words)
    return 0 if first(FACE) and not t.startswith("LEFT") else 1 if first(GONE) else 3 if first(KNOW) else 2


def folded(notes, least=30):
    """notices of one kind that end in the same advice become one: the places first, the advice once"""
    out, i = [], 0
    while i < len(notes):
        t, j = tag(notes[i]), i + 1
        while t and j < len(notes) and tag(notes[j]) == t:
            j += 1
        run = notes[i:j]
        i = j
        while run:
            words = run[0].split(" ")
            same, n = [run[0]], 0
            for s in run[1:]:
                k = next((k for k, (a, b) in enumerate(zip(reversed(words), reversed(s.split(" ")))) if a != b), min(len(words), len(s.split(" "))))
                k = min(k, n) if n else k
                while k and not words[len(words) - k - 1].endswith((":", ".", ";", ",")):  # the shared advice begins at a pause, not in the middle of a sentence
                    k -= 1
                if len(" ".join(words[len(words) - k:])) < least or k >= len(words) - 1 and s != run[0]:
                    break
                same.append(s)
                n = k
            if len(same) == 1:
                out.append(run[0])
            else:
                tail = " ".join(words[len(words) - n:])
                heads = [s[:len(s) - len(tail)].rstrip() for s in same]
                cut = [h if k == 0 else h[len(t) + 2:].strip() for k, h in enumerate(heads)]
                out.append(" | ".join(dict.fromkeys(c.rstrip(":;,. ") for c in cut)) + ": " + tail)
            run = run[len(same):]
    return out


def ordered(notes):
    """the notices as they are printed, with one line that says how to read them"""
    notes = list(dict.fromkeys(notes))
    if not notes:
        return []
    out, sizes = [], []
    for k, head in enumerate(HEADS):
        of = [s for s in notes if group(s) == k]
        kinds = list(dict.fromkeys(map(tag, of)))
        of = folded([s for t in kinds for s in of if tag(s) == t])
        if of:
            sizes.append(f"{head.lower()} {len(of)}")
            out += [f"-- {head}", *of]
    return [f"read from the top, mend in this order: {' | '.join(sizes)}", *out]


def unasked(items):
    """what no check has looked at, as loud as a fault: a check that cannot see a thing and a check that finds nothing wrong both used to say nothing, and that was read as a pass"""
    return [f"NOT CHECKED, and that is no pass ({len(items)}): " + " | ".join(items)] if items else []


def share(name, n, rows):
    """how often this stands in 100 rows, beside finished works; '' where nobody counted"""
    if name not in USUAL or rows < 12:
        return ""
    mid, most, even = USUAL[name]
    mine = round(100 * n / rows)
    return f"{mine} in 100 rows; finished works {even} to {mid}, one in ten more than {most}: " + ("far more than any of them, the edges are not laid yet (`T seat`)" if mine > most else "a little rough" if mine > mid else "as in a finished work")
