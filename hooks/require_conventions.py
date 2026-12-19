#!/usr/bin/env python3
"""Claude Code PreToolUse hook: blocks an edit of a source file until the session has read the app's conventions skill.

Synced into every app as .claude/hooks/require_conventions.py, and wired up in .claude/settings.json (docs/sync.md). Instructions
in CLAUDE.md are advice; this makes reading the conventions a precondition of changing code.

    require_conventions.py --skill lukeneedham-conventions --ext .kt,.kts

Reads the hook's JSON from stdin. The skill counts as read when the session's transcript holds a call of the Skill tool for it, or a
Read of its SKILL.md. Exit code 2 blocks the edit and shows the message on stderr to Claude. Anything unexpected (no transcript, bad
JSON) lets the edit through: the hook must never be the reason Claude cannot work.
"""

import argparse
import json
import sys

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


def skill_was_read(transcript_lines, skill):
    """True when [transcript_lines] (the JSONL of a session) hold a Skill call for [skill], or a Read of its SKILL.md."""
    for line in transcript_lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        content = (entry.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            tool_input = block.get("input") or {}
            if block.get("name") == "Skill" and str(tool_input.get("skill", "")).split(":")[-1] == skill:
                return True
            if block.get("name") == "Read" and str(tool_input.get("file_path", "")).endswith(f"skills/{skill}/SKILL.md"):
                return True
    return False


def check(event, skill, extensions, read_transcript):
    """The message to block the edit with, or None to let it through. [read_transcript] gives the lines of a transcript path."""
    if event.get("tool_name") not in EDIT_TOOLS:
        return None
    path = str((event.get("tool_input") or {}).get("file_path") or (event.get("tool_input") or {}).get("notebook_path") or "")
    if not path.endswith(tuple(extensions)) or "/.claude/" in path:
        return None
    transcript = event.get("transcript_path")
    if not transcript:
        return None
    try:
        lines = read_transcript(transcript)
    except OSError:
        return None
    if skill_was_read(lines, skill):
        return None
    return (
        f"Blocked: read the `{skill}` skill before changing code. Invoke it with the Skill tool (or Read "
        f".claude/skills/{skill}/SKILL.md), check the task against it, and say so to the user if the task conflicts with it. Then retry."
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skill", required=True)
    parser.add_argument("--ext", required=True, help="comma separated file endings of the source files, such as .kt,.kts")
    args = parser.parse_args()
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    message = check(event, args.skill, tuple(args.ext.split(",")), lambda p: open(p, encoding="utf-8").read().splitlines())
    if message:
        print(message, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
