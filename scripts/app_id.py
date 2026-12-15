#!/usr/bin/env python3
"""Prints the AppHub id of a repo: the `id` of its entry in apps.json, for the AppHub link the PR workflows comment.

    python3 app_id.py --repo LukeNeedham/AppHub        prints apphub

The repo is matched without regard to case. A repo that is not listed (or has no id yet) gets its own name, which AppHub
still opens, so the link in the PR comment never breaks.
"""

import argparse
import json
from pathlib import Path

APPS = Path(__file__).resolve().parent.parent / "apps.json"


def app_id(repo, apps_path=APPS):
    """The `id` of [repo] (`owner/name`) in apps.json, or its name when it is not listed."""
    for app in json.loads(Path(apps_path).read_text()):
        if app.get("repo", "").lower() == repo.lower() and app.get("id"):
            return app["id"]
    return repo.split("/")[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", required=True, help="owner/name")
    print(app_id(parser.parse_args().repo))


if __name__ == "__main__":
    main()
