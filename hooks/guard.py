#!/usr/bin/env python3
"""
Claude Code hook of the aa-craft plugin. Reads one event from stdin and answers with JSON, or with nothing when all is well.

  PreToolUse (Write, Edit): refuses to write an AA canvas by hand. A canvas holds the rules that were read, the answers and
                            the reviews; `aa_tool.py` also notices a change by its seal, but only afterwards.
  Stop: when the last export of this turn said the AA is not finished and the closing message does not say so, sends it
        back once. The user should never have to find out alone.
"""
import json
import os
import re
import sys

TAIL = 2_000_000  # bytes of the transcript that are read; one turn fits
EXPORTED = re.compile(r"Check list -> \S.*?: (complete|NOT FINISHED)")
SAID_SO = re.compile(r"미완성|완성(?:이|된 것이|된 게|은) 아|완성되지|안 끝|끝나지|끝내지|아직[^.\n]{0,20}(?:검수|끝|완성|그리지)|남았|남아|검수 전|not (?:yet )?(?:finished|complete|done|reviewed)|unfinished|incomplete|未完成|完成していない|まだ", re.I)


def is_canvas(text: str) -> bool:
    return '"row_items"' in text and '"rows_count"' in text


def on_write(event: dict):
    what = event.get("tool_input") or {}
    path = str(what.get("file_path") or "")
    if not path.lower().endswith(".json"):
        return None
    try:
        with open(os.path.join(event.get("cwd") or "", path), encoding="utf-8", errors="replace") as f:
            old = f.read()
    except OSError:
        old = ""
    if not is_canvas(old) and not is_canvas(str(what.get("content") or "")):
        return None
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": "This is an AA canvas: the rules read, the answers and the reviews live in it, so it is only changed through aa_tool.py. "
                                    "Draw with `canvas set --part <part> --patch-json <patch>`, remove with `canvas clear`, start one with `frame` or `canvas init`. "
                                    "If the tool refuses something, solve what it says instead of going around it."}}


def words(content) -> str:
    """The text inside a message or a tool result, whatever its shape."""
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        return words(content.get("text") or content.get("content") or "")
    return "\n".join(words(c) for c in content) if isinstance(content, list) else ""


def last_export(path: str) -> str:
    """What the last `canvas export` since the user's last message said: 'complete', 'NOT FINISHED' or ''."""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - TAIL))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return ""
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:  # the first line may be cut
            continue
        if not isinstance(entry, dict) or entry.get("type") != "user" or entry.get("isMeta"):
            continue
        content = (entry.get("message") or {}).get("content")
        results = [c for c in content if isinstance(c, dict) and c.get("type") == "tool_result"] if isinstance(content, list) else []
        if not results:
            return ""  # the user's own message: this turn began here
        said = EXPORTED.findall(words(results))
        if said:
            return said[-1]
    return ""


def on_stop(event: dict):
    if event.get("stop_hook_active") or last_export(str(event.get("transcript_path") or "")) != "NOT FINISHED":
        return None
    if SAID_SO.search(str(event.get("last_assistant_message") or "")):
        return None
    return {"decision": "block",
            "reason": "The check list of the AA you exported says it is not finished, and your message does not tell the user. "
                      "Say in the user's language that it is unfinished and which steps are missing, or finish them."}


def main():
    try:
        event = json.loads(sys.stdin.read())
    except ValueError:
        return
    answer = {"PreToolUse": on_write, "Stop": on_stop}.get(event.get("hook_event_name"), lambda e: None)(event)
    if answer:
        print(json.dumps(answer))


if __name__ == "__main__":
    main()
