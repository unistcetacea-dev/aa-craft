"""All checks at once: the long file cut at its sections (`# ...` after an empty line) and dealt out to four processes beside the short ones. Run: py -3 -X utf8 tests/run.py"""
import ast, re, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHARES = 4


def programs():
    """(name, text): the short files whole; of the long one its first part whole, then the other sections, each with the imports and helpers of the first part"""
    for short in ("real.py", "two_rounds.py", "jaws.py", "watch.py", "lines.py", "parts.py", "notice.py", "odd.py", "said.py", "plugin.py", "scene.py", "dark.py", "plain.py", "sweep.py"):
        yield short, (HERE / short).read_text(encoding="utf-8").replace("Path(__file__)", f"Path({str(HERE / short)!r})")
    text = (HERE / "regress.py").read_text(encoding="utf-8").replace("Path(__file__)", f"Path({str(HERE / 'regress.py')!r})")
    first, *parts = re.split(r"\n(?=\n# )", text)
    end = parts[-1].rfind("\nprint(")
    parts[-1], tail = parts[-1][:end], parts[-1][end:]
    body = ast.parse(first).body
    start = next(k for k, n in enumerate(body) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and getattr(n.value.func, "id", "") == "check")
    helpers = "\n".join(ast.unparse(n) for k, n in enumerate(body) if k < start and not isinstance(n, (ast.For, ast.With)) or isinstance(n, (ast.FunctionDef, ast.Import, ast.ImportFrom)))
    yield "regress.py, first part", first + tail
    size = len(parts) / (SHARES - 1)
    for k in range(SHARES - 1):
        yield f"regress.py, part {k + 2}", helpers + "\n".join(["", *parts[round(k * size):round((k + 1) * size)]]) + tail


def main():
    jobs = []
    for name, text in programs():
        f = Path(tempfile.mkdtemp()) / "part.py"
        f.write_text(text, encoding="utf-8")
        jobs.append((name, subprocess.Popen([sys.executable, "-X", "utf8", str(f)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")))
    good = bad = broken = 0
    for name, p in jobs:
        out = p.communicate()[0]
        m = re.search(r"(\d+) passed, (\d+) failed", out)
        for s in out.split("\n"):
            if s.startswith("FAIL"):
                print(s)
        if m:
            good, bad = good + int(m[1]), bad + int(m[2])
        else:
            broken += 1
            print(f"{name} stopped:\n{out[-800:]}")
    print(f"{good} passed, {bad} failed" + (f", {broken} parts stopped" if broken else ""))
    sys.exit(bool(bad or broken))


if __name__ == "__main__":
    main()
