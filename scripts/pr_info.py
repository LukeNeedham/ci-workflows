#!/usr/bin/env python3
"""Writes the pull request that a debug build is made for into the app, so the library's debug bar can show it (docs/library.md).

    python3 pr_info.py --number 42 --branch claude/some-branch [--app-dir .]

The PR build of CI runs it before the APK is built. It writes the asset `pr-info.json` (`{"number": 42, "branch": "claude/some-branch"}`)
next to the AppHub id that the sync writes, `app/src/androidMain/assets/` or `app/src/main/assets/` (sync_apps.app_id_path).
The file is never committed: it exists only in the checkout of that build, so a build made anywhere else shows no PR.

TEMPORARY: it also writes `pr-info.txt`, the first format (number on the first line, branch on the second), for the apps that are still on a
library release that reads only that. It goes once every app is on a release that reads the JSON.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sync_apps import app_id_path

PR_INFO_FILE = "pr-info.json"
LEGACY_PR_INFO_FILE = "pr-info.txt"


def write_pr_info(app_dir, number, branch, repo=None):
    """Writes the assets and returns the path of the JSON one. A branch name is one line, so a newline in it is a space.
    `repo` (`owner/name`) is optional: the Notes of the debug bar say which repo they are for."""
    target = app_id_path(Path(app_dir)).with_name(PR_INFO_FILE)
    target.parent.mkdir(parents=True, exist_ok=True)
    branch = " ".join(branch.split())
    info = {"number": int(number), "branch": branch}
    if repo:
        info["repo"] = " ".join(repo.split())
    target.write_text(json.dumps(info, indent=2) + "\n")
    target.with_name(LEGACY_PR_INFO_FILE).write_text(f"{int(number)}\n{branch}\n")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--number", required=True, type=int)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--repo", default=None, help="owner/name, written to the JSON when given")
    parser.add_argument("--app-dir", default=".")
    args = parser.parse_args()
    print(f"wrote {write_pr_info(args.app_dir, args.number, args.branch, args.repo)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
