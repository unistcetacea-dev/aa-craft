"""The plugin around the skill: manifests, reviewer, the three READMEs, what may be handed on, the ZIP."""
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
good = bad = 0


def check(name, ok, got=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    if not ok:
        print("FAIL", name, got)


read = lambda p: (ROOT / p).read_text(encoding="utf-8")
m = {k: json.loads(read(f".{k}-plugin/plugin.json")) for k in ("claude", "codex", "antigravity")}
check("one version in three manifests", len({v["version"] for v in m.values()}) == 1, [v["version"] for v in m.values()])
check("the marketplace names the plugin", json.loads(read(".claude-plugin/marketplace.json"))["plugins"][0]["name"] == m["claude"]["name"])
check("no manifest points to hooks", not any("hooks" in v for v in m.values()))
for v in m.values():
    for p in re.findall(r"\"\.?/?((?:agents|agents-claude|assets|skills)[^\"]*)\"", json.dumps(v)):
        check(f"{p} is there", (ROOT / p).exists())
one, two = (read(f"{p}/aa-reviewer.md").split("---\n", 2) for p in ("agents", "agents-claude"))
check("both reviewers say the same", one[2] == two[2])
check("the reviewer's text is there", all((ROOT / "skills/aa-maker/references" / f).exists() for f in re.findall(r"`(?:skills/aa-maker/references/)?(\w+\.md)`", one[2])))
skill = read("skills/aa-maker/SKILL.md")
check("the skill has its name", re.match(r"---\nname: aa-maker\ndescription: .{50,1020}\n---\n", skill))
for p in sorted((ROOT / "skills/aa-maker").glob("*.md")) + sorted((ROOT / "skills/aa-maker/references").glob("*.md")):
    for x in re.findall(r"\]\(([^)\s#]+)\)", p.read_text(encoding="utf-8")):
        check(f"{p.name}: link {x}", re.match(r"https?:", x) or (p.parent / x).exists())

names, first = ("README.md", "README.en.md", "README.ja.md"), None
for name in names:
    text = read(name)
    links = re.findall(r"\]\(([^)\s]+)\)", text)
    bare = re.sub(r"```.*?```", "", text, flags=re.S)
    heads = [re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in re.findall(r"^#+ (.+)$", bare, re.M)]
    same = {"commands": re.findall(r"```\w*\n.*?```", text, re.S), "headings": re.findall(r"^#+(?= )", bare, re.M), "points": len(re.findall(r"^- ", bare, re.M)),
            "links": sorted(re.sub(r"(/by/4\.0/).*", r"\1", x) for x in links if x[0] != "#" and x not in names)}
    first = first or same
    for what in same:
        check(f"{name}: the same {what} as README.md", same[what] == first[what], same[what] if what == "points" else "")
    check(f"{name}: links to the other languages", sorted(x for x in links if x in names) == sorted(set(names) - {name}))
    check(f"{name}: every heading that is linked is there", all(x[1:] in heads for x in links if x[0] == "#"), [x for x in links if x[0] == "#" and x[1:] not in heads])
    check(f"{name}: every file that is linked is there", all((ROOT / x).exists() for x in links if not re.match(r"#|https?:", x)))
    check(f"{name}: the shared links keep their headings", {"claude-code", "codex", "chatgpt", "antigravity"} <= set(heads))

if (ROOT / ".git").exists():
    known = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    check("no source picture is handed on", not [n for n in known if "/local/" in n or n.lower().endswith((".jpg", ".jpeg", ".webp"))])
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "z.zip"
        subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools" / "chatgpt_zip.py"), str(out)], capture_output=True, check=True)
        have, fresh = ({i.filename: i.CRC for i in zipfile.ZipFile(f).infolist()} for f in (ROOT / "dist" / "aa-craft-chatgpt.zip", out))
        check("the ZIP in dist is the skill of now (tools/chatgpt_zip.py)", have == fresh, sorted(k for k in have.keys() | fresh.keys() if have.get(k) != fresh.get(k))[:5])
        with zipfile.ZipFile(out) as z:
            z.extractall(Path(td) / "z")
        run = subprocess.run([sys.executable, "-X", "utf8", "-c", "import sys, pathlib; d = pathlib.Path(sys.argv[1]); sys.path.insert(0, str(d)); [__import__(f.stem) for f in sorted(d.glob('*.py'))]", str(Path(td) / "z/skills/aa-maker/scripts")], capture_output=True, encoding="utf-8")
        check("every script of the ZIP finds what it needs in the ZIP", run.returncode == 0, run.stderr[-400:])
        gone = [f"{n}: {q}" for n in have if n.endswith(".md") for q in re.findall(r"\]\((references/\w+\.md)\)", (Path(td) / "z" / n).read_text(encoding="utf-8")) if not (Path(td) / "z" / n).parent.joinpath(q).exists()]
        check("every chapter the ZIP names lies in it", not gone, gone)
        check("the ZIP holds no hooks and no pictures of others", not [n for n in have if "hooks" in n or "/local/" in n])
print(f"{good} passed, {bad} failed")
