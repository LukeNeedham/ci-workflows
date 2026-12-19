#!/usr/bin/env python3
"""Claude Code hook: a PR branch needs a valid PRs/<branch>/pr.json before it is pushed or the turn ends.

Synced into every app as .claude/hooks/check_pr_json.py (docs/sync.md). CI fails a PR without that file (docs/pr-description.md), which
costs a build to find out. It runs as a PreToolUse hook on Bash (a `git push` without it is blocked) and as a Stop hook (a turn that ends
on a branch with commits and no file is sent back once). Anything unexpected (not a git checkout, a detached HEAD) lets it through.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_BRANCHES = {"main", "master"}
GIT_PUSH = re.compile(r"\bgit\s+(?:-\S+\s+)*push\b")
SESSION = "https://claude.ai/code/session_"


def problem(project, branch):
    """What is wrong with PRs/<branch>/pr.json of [project], or None."""
    path = Path(project) / "PRs" / branch / "pr.json"
    if not path.is_file():
        return f"`PRs/{branch}/pr.json` does not exist"
    try:
        data = json.loads(path.read_text())
    except ValueError:
        return f"`PRs/{branch}/pr.json` is not valid JSON"
    if not isinstance(data, dict) or data.get("type") != "llm":
        return f'`PRs/{branch}/pr.json` needs `"type": "llm"`'
    if not str(data.get("session", "")).startswith(SESSION):
        return f"`PRs/{branch}/pr.json` needs the `session` link (`{SESSION}...`)"
    if not str(data.get("description", "")).strip():
        return f"`PRs/{branch}/pr.json` needs a `description`"
    return None


def git(project, *args):
    return subprocess.run(["git", "-C", str(project), *args], capture_output=True, text=True, timeout=20).stdout.strip()


def branch_of(project):
    branch = git(project, "rev-parse", "--abbrev-ref", "HEAD")
    return None if branch in {"", "HEAD"} or branch in DEFAULT_BRANCHES else branch


def has_commits(project):
    """Whether the branch has commits that the default branch has not."""
    for base in ("origin/main", "origin/master", "main", "master"):
        count = git(project, "rev-list", "--count", f"{base}..HEAD")
        if count.isdigit():
            return int(count) > 0
    return False


def check(event, project):
    """The message to block with, or None."""
    name = event.get("hook_event_name")
    if name == "PreToolUse":
        if event.get("tool_name") != "Bash" or not GIT_PUSH.search(str((event.get("tool_input") or {}).get("command") or "")):
            return None
    elif name == "Stop":
        # Once only: a turn that was already sent back may end
        if event.get("stop_hook_active"):
            return None
    else:
        return None
    branch = branch_of(project)
    if not branch or (name == "Stop" and not has_commits(project)):
        return None
    wrong = problem(project, branch)
    if not wrong:
        return None
    return (f"{wrong}. CI fails the PR without it (docs/pr-description.md of LukeNeedham/ci-workflows): commit it with the fields "
            "`type` (`llm`), `session` (the session link) and `description`, then continue.")


def main():
    import os

    try:
        event = json.load(sys.stdin)
        project = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or "."
        message = check(event, project)
    except (ValueError, OSError, subprocess.SubprocessError):
        return 0
    if message:
        print(message, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
