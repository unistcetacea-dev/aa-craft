#!/usr/bin/env python3
"""
Makes the ZIP that ChatGPT on the web takes under Plugins (`Add ZIP file`): the skill, its picture and the manifest, without the
hooks, which do not run there, and without tests and cases. People download it from dist/, so make it again whenever the skill or
the version changes; a test compares the two.

  python tools/chatgpt_zip.py [out.zip]
"""
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    manifest = json.loads((ROOT / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "dist" / "aa-craft-chatgpt.zip")
    del manifest["hooks"]
    out.parent.mkdir(parents=True, exist_ok=True)
    files = {".codex-plugin/plugin.json": json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")}
    for p in [ROOT / "LICENSE", *sorted((ROOT / "assets").rglob("*")), *sorted((ROOT / "skills").rglob("*"))]:
        if p.is_file() and "__pycache__" not in p.parts:
            files[p.relative_to(ROOT).as_posix()] = p.read_bytes()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
    print(f"{out}: {len(files)} files, {out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
