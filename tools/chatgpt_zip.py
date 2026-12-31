#!/usr/bin/env python3
"""
Makes the ZIP that ChatGPT on the web takes under Plugins (`Add ZIP file`): the skill, its picture and the manifest, without tests
and cases. People download it from dist/, so make it again whenever the skill or the version changes; a test compares the two.
Files that git ignores stay out: `resources/local` (source pictures that belong to others) must never be handed on. New files that are
not committed yet go in; left out, they made a ZIP whose tool could not start.

  python tools/chatgpt_zip.py [out.zip]
"""
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "dist" / "aa-craft-chatgpt.zip")
    out.parent.mkdir(parents=True, exist_ok=True)
    known = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-co", "--exclude-standard", "-z", "LICENSE", ".codex-plugin", "assets", "skills"], capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    files = {n: (ROOT / n).read_bytes() for n in sorted(set(known)) if n and not n.endswith(".gitignore") and (ROOT / n).is_file()}
    if ".codex-plugin/plugin.json" not in files or any("/local/" in n for n in files):
        sys.exit("the list of files is wrong: run this inside the git checkout, and never add resources/local")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
    print(f"{out}: {len(files)} files, {out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
