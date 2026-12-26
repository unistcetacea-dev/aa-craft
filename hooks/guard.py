#!/usr/bin/env python3
"""
Hook of the aa-craft plugin, for Claude Code (hooks/hooks.json), Codex (hooks/codex.json) and Antigravity (hooks.json). Reads one
event from stdin and answers with JSON: `{}` when it has nothing to say, so the program's own permission questions go on as usual.

  PreToolUse (file writing and editing): refuses to write an AA canvas by hand. A canvas holds the rules that were read, the answers and
                            the reviews; `aa_tool.py` also notices a change by its seal, but only afterwards.
  Stop: when the last export of this turn said the AA is not finished and the closing message does not say so, sends it
        back once. The user should never have to find out alone.

The programs name things differently. Codex sends the same events as Claude Code, but writes files with apply_patch, one patch for
several files, and keeps another conversation log. Antigravity writes its fields in camelCase, calls the tools write_file and
edit_file, and does not hand over the closing message, which is therefore read from the conversation log.
"""
import json
import os
import re
import sys

TAIL = 2_000_000  # bytes of the transcript that are read; one turn fits
EXPORTED = re.compile(r"^Check list -> \S.*?: (complete|NOT FINISHED)", re.M)  # the tool prints it as a line of its own; the same words inside a file that was read are no export
SAID_SO = re.compile(r"미완성|완성(?:이|된 것이|된 게|은) 아|완성되지|안 끝|끝나지|끝내지|아직[^.\n]{0,20}(?:검수|끝|완성|그리지)|남았|남아|검수 전|not (?:yet )?(?:finished|complete|done|reviewed)|unfinished|incomplete|未完成|完成していない|まだ", re.I)


def is_canvas(text: str) -> bool:
    return '"row_items"' in text and '"rows_count"' in text


def refuse_write(cwd: str, path: str, new: str) -> str:
    """Why this file may not be written by hand, or ''."""
    if not path.lower().endswith(".json"):
        return ""
    try:
        with open(os.path.join(cwd, path), encoding="utf-8", errors="replace") as f:
            old = f.read()
    except OSError:
        old = ""
    if not is_canvas(old) and not is_canvas(new):
        return ""
    machine = any(re.search(r'"kind":\s*"machine"', text) for text in (old, new))  # with aa-mecha installed too, both hooks see every canvas
    return ("This is an AA canvas: the rules read, the answers and the reviews live in it, so it is only changed through "
            f"{'mecha_tool.py of the skill aa-mecha' if machine else 'aa_tool.py of the skill aa-maker'}. "
            "Draw with `canvas set --part <part> --patch-json <patch>`, remove with `canvas clear`, start one with `frame` or `canvas init`. "
            "If the tool refuses something, solve what it says instead of going around it.")


def patched_files(patch: str):
    """The files an apply_patch call writes, each with its part of the patch."""
    for part in re.split(r"^(?=\*\*\* (?:Add|Update) File: )", patch, flags=re.M)[1:]:
        head, _, rest = part.partition("\n")
        yield head.split(": ", 1)[1].strip(), rest
        for new_name in re.findall(r"^\*\*\* Move to: (.+)$", rest, flags=re.M):
            yield new_name.strip(), rest


def words(content) -> str:
    """The text inside a message or a tool result, whatever its shape."""
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        return words(content.get("text") or content.get("content") or "")
    return "\n".join(words(c) for c in content) if isinstance(content, list) else ""


def newest_first(path: str):
    """The entries of a conversation log, from the last one back."""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - TAIL))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:  # the first line may be cut
            continue
        if isinstance(entry, dict):
            yield entry


def last_export(path: str) -> str:
    """What the last `canvas export` since the user's last message said: 'complete', 'NOT FINISHED' or ''."""
    for entry in newest_first(path):
        codex = entry.get("payload")
        if isinstance(codex, dict):
            if codex.get("type") == "user_message":
                return ""  # this turn began here
            said = EXPORTED.findall(words(codex.get("output"))) if str(codex.get("type")).endswith("_call_output") else []
            if said:
                return said[-1]
            continue
        if entry.get("type") != "user" or entry.get("isMeta"):
            continue
        content = (entry.get("message") or {}).get("content")
        results = [c for c in content if isinstance(c, dict) and c.get("type") == "tool_result"] if isinstance(content, list) else []
        if not results:
            return ""  # the user's own message: this turn began here
        said = EXPORTED.findall(words(results))
        if said:
            return said[-1]
    return ""


def last_export_antigravity(path: str):
    """The same from an Antigravity log, with everything the agent told the user after that export."""
    full = os.path.join(os.path.dirname(path), "transcript_full.jsonl")  # transcript.jsonl cuts long texts in the middle
    told = []
    for entry in newest_first(full if os.path.exists(full) else path):
        kind, text = entry.get("type"), words(entry.get("content") or "")
        if kind == "USER_INPUT":
            break
        if kind == "PLANNER_RESPONSE":
            told.append(text)
        elif kind == "GENERIC" and EXPORTED.search(text):
            return EXPORTED.findall(text)[-1], "\n".join(told)
    return "", ""


UNTOLD = ("The check list of the AA you exported says it is not finished, and your message does not tell the user. "
          "Say in the user's language that it is unfinished and which steps are missing, or finish them.")


def claude_code_or_codex(event: dict) -> dict:
    what = event.get("tool_input") or {}
    if event.get("hook_event_name") == "PreToolUse":
        files = patched_files(str(what.get("command") or "")) if event.get("tool_name") == "apply_patch" else [(str(what.get("file_path") or ""), str(what.get("content") or ""))]
        why = next(filter(None, (refuse_write(event.get("cwd") or "", path, new) for path, new in files)), "")
        if why:
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": why}}
    elif event.get("hook_event_name") == "Stop" and not event.get("stop_hook_active"):
        if last_export(str(event.get("transcript_path") or "")) == "NOT FINISHED" and not SAID_SO.search(str(event.get("last_assistant_message") or "")):
            return {"decision": "block", "reason": UNTOLD}
    return {}


def antigravity(event: dict) -> dict:
    what = (event.get("toolCall") or {}).get("args") or {}
    if event.get("hookEventName") == "PreToolUse":
        why = refuse_write(event.get("cwd") or "", str(what.get("Path") or ""), str(what.get("Content") or ""))
        if why:
            return {"decision": "deny", "reason": why}
    elif event.get("hookEventName") == "Stop" and not event.get("continuationActive") and event.get("terminationReason", "NO_TOOL_CALL") == "NO_TOOL_CALL":
        said, told = last_export_antigravity(os.path.expanduser(str(event.get("transcriptPath") or "")))
        if said == "NOT FINISHED" and not SAID_SO.search(told):
            return {"decision": "continue", "reason": UNTOLD}
    return {}


def main():
    try:
        event = json.loads(sys.stdin.read())
    except ValueError:
        event = {}
    print(json.dumps(antigravity(event) if "hookEventName" in event else claude_code_or_codex(event)))


if __name__ == "__main__":
    main()
