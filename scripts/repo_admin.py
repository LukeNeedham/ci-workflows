#!/usr/bin/env python3
"""Keeps the settings of every app repo of apps.json as they should be (docs/repo-admin.md).

It is the one place for admin work that is done to the repos themselves and not to their code, and that nobody wants to do by hand in
every app: the required checks, and whatever is added to TASKS later. Every run makes **every task** true for **every app**, so it is not
a list of things done once but a description of how the repos are set up: a task that is already right changes nothing, and a new task
is applied to the apps next to the old ones. A task only ever makes something true. It never removes anything it did not make.

    ADMIN_TOKEN=... python3 repo_admin.py [--apps NAME,REPO,...] [--tasks NAME,...] [--dry-run]
    GH_TOKEN=$(gh auth token) python3 repo_admin.py --dry-run          # with your own login, from your machine

The token is only there for the run: make it for the occasion, with the permissions of the tasks that run (each says which in PERMISSION),
and delete it after. It is never SYNC_TOKEN, which must not be able to change settings or delete repos (docs/repo-admin.md#the-token).
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import required_checks
from sync_apps import api, load_apps

# Every task: a module with NAME, PERMISSION (what the token needs for it, in words) and task(call, app, dry_run) -> a line about what it
# did or found. Add a task here, and its tests; the next run applies it to every app.
TASKS = [required_checks]


def run(call, apps, tasks=None, dry_run=False):
    """Runs [tasks] (default: all) for each of [apps]. Returns (lines, failures): a line per app and task, and how many failed.
    A task that fails for an app does not stop the others, for that app or for the rest."""
    chosen = [t for t in TASKS if not tasks or t.NAME in tasks]
    lines = []
    failures = 0
    for app in apps:
        for t in chosen:
            try:
                lines.append(f"{t.NAME}: {t.task(call, app, dry_run)}")
            except Exception as e:
                failures += 1
                forbidden = " 403" in str(e) or " 404" in str(e)
                hint = f" (the token needs the permission {t.PERMISSION}: docs/repo-admin.md#the-token)" if forbidden else ""
                lines.append(f"{t.NAME}: {app['repo']}: FAILED {e}{hint}")
    return lines, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apps", help="comma-separated names or repos (default: all)")
    parser.add_argument("--tasks", help="comma-separated names of tasks (default: all): " + ", ".join(t.NAME for t in TASKS))
    parser.add_argument("--dry-run", action="store_true", help="only say what would change")
    args = parser.parse_args()

    token = os.environ.get("ADMIN_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        print("::error::Set ADMIN_TOKEN (or GH_TOKEN) to a token with the permissions of the tasks. See docs/repo-admin.md.")
        sys.exit(1)
    print(f"::add-mask::{token}")

    tasks = {t.strip() for t in args.tasks.split(",")} if args.tasks else None
    unknown = (tasks or set()) - {t.NAME for t in TASKS}
    if unknown:
        sys.exit(f"No such task: {', '.join(sorted(unknown))}. Tasks: {', '.join(t.NAME for t in TASKS)}")
    apps = load_apps()
    if args.apps:
        wanted = {a.strip() for a in args.apps.split(",")}
        apps = [a for a in apps if a["name"] in wanted or a["repo"] in wanted]
        if not apps:
            sys.exit(f"No app in apps.json matches {args.apps}")

    lines, failures = run(lambda method, path, body=None: api(token, method, path, body), apps, tasks, args.dry_run)
    print("\n".join(lines))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write("### Repo admin\n\n" + "\n".join(f"- {l.splitlines()[0]}" for l in lines) + "\n")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
