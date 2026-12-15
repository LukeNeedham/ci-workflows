#!/usr/bin/env python3
"""Prints the AppHub id of a repo: the `id` of its entry in apps.json, for the AppHub link the PR workflows comment.

    python3 app_id.py --repo LukeNeedham/AppHub        prints apphub

The repo is matched without regard to case. AppHub links are always built from the id, never from the repo name, so a repo
that is not listed (or has no id) is an error: add it to apps.json (docs/consuming-apps.md).
"""

import argparse
import json
from pathlib import Path

APPS = Path(__file__).resolve().parent.parent / "apps.json"


def app_id(repo, apps_path=APPS):
    """The `id` of [repo] (`owner/name`) in apps.json. Raises LookupError when it is not listed or has no id: the repo name is never a substitute."""
    for app in json.loads(Path(apps_path).read_text()):
        if app.get("repo", "").lower() == repo.lower() and app.get("id"):
            return app["id"]
    raise LookupError(f'{repo} has no "id" in apps.json: add its entry, with an AppHub id, to LukeNeedham/ci-workflows')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", required=True, help="owner/name")
    try:
        print(app_id(parser.parse_args().repo))
    except LookupError as e:
        raise SystemExit(f"error: {e}")


if __name__ == "__main__":
    main()
