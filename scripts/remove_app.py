#!/usr/bin/env python3
"""Removes an app from apps.json after its repo has been deleted, so that nothing has to edit the file by hand.

The repo is deleted by a person, on GitHub (the app hub opens its settings page): **no token of this repo can delete repos**, the
same rule as for creating them (docs/create-app.md). Then the person starts the workflow remove_app.yml (the app hub has a
button for it), which runs this script. It refuses unless the app is listed, **its repo is really gone** (GitHub answers 404 to
the sync token) and it is not this repo, so a stray run can never take a live app out of the list. It then commits the change to `main`.

    python3 scripts/remove_app.py LyricTutor

Environment: SYNC_TOKEN, the token of the sync (contents of this repo, and it sees every app, so a 404 means the repo is gone).
"""

import argparse
import base64
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import new_app

OWNER = new_app.OWNER
COMMON_REPO = new_app.COMMON_REPO
APPS_FILE = new_app.APPS_FILE
DEFAULT_BRANCH = new_app.DEFAULT_BRANCH


def remove_from_apps_json(text, repo):
    """[text] of apps.json without the entry of [repo] (`owner/name`, any case), in the layout of the file (one entry a line).
    None when the app is not listed."""
    apps = json.loads(text)
    kept = [a for a in apps if a["repo"].lower() != repo.lower()]
    if len(kept) == len(apps):
        return None
    return "[\n" + ",\n".join("  " + json.dumps(a) for a in kept) + "\n]\n"


def remove_app(call, name, owner=OWNER, attempts=3):
    """Takes `owner/name` out of apps.json of the common repo, with a commit to `main`. Returns a line saying what was done.
    Raises RuntimeError, and changes nothing, unless the repo is gone, is listed, and is not the common repo itself.
    A commit that lands in between (the file has a new `sha`) is retried on top of the new file."""
    new_app.check_name(name)
    repo = f"{owner}/{name}"
    if repo.lower() == COMMON_REPO.lower():
        raise RuntimeError(f"{repo} is the repo of the workflows themselves and is never removed")
    if new_app.repo_exists(call, repo):
        raise RuntimeError(f"{repo} still exists. Delete the repo on GitHub first, then run this again")
    for attempt in range(attempts):
        file = call("GET", f"/repos/{COMMON_REPO}/contents/{APPS_FILE}?ref={DEFAULT_BRANCH}")
        new = remove_from_apps_json(base64.b64decode(file["content"]).decode(), repo)
        if new is None:
            return f"{repo} is not in {APPS_FILE}: nothing to remove"
        try:
            call("PUT", f"/repos/{COMMON_REPO}/contents/{APPS_FILE}", {
                "message": f"Remove {name} from apps.json",
                "content": base64.b64encode(new.encode()).decode(),
                "sha": file["sha"],
                "branch": DEFAULT_BRANCH,
            })
            return f"removed {repo} from {APPS_FILE}"
        except RuntimeError as e:
            if attempt == attempts - 1 or not re.search(r" returned (409|422):", str(e)):
                raise
    raise RuntimeError("not reached")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", help="the name of the project and of its (deleted) repo")
    args = parser.parse_args()
    token = os.environ.get("SYNC_TOKEN")
    if not token:
        print("::error::SYNC_TOKEN is not set")
        sys.exit(1)
    print(f"::add-mask::{token}")
    try:
        line = remove_app(new_app.caller(token), args.name)
    except (RuntimeError, ValueError) as e:
        print(f"::error::{e}")
        sys.exit(1)
    print(line)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(f"### Remove app {args.name}\n\n- {line}\n")


if __name__ == "__main__":
    main()
