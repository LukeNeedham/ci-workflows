#!/usr/bin/env python3
"""Fails when the PR is marked `"libraryPreview": true` in its `PRs/<branch>/pr.json`, or the app uses a pre-release of the `common` library (`4.2.0-pr42.3`, docs/library-prereleases.md) where it must not: a PR to the default branch
(the job `common-version` of android_pr.yml), a build of the default branch (android_main_build.yml) and a release (android_release.yml).

A pre-release belongs to the draft PR of a library PR in the guinea-pig app (branch `common-preview/pr-<N>`) and nowhere else. Standard library only: it runs in
the apps' CI before anything is installed.

    python3 common_version.py check [--root .] [--branch B]
"""

import argparse
import json
import re
import sys
from pathlib import Path

CATALOG = Path("gradle/libs.versions.toml")
VERSION_LINE = re.compile(r'(?m)^common\s*=\s*"([^"]*)"')
PRERELEASE = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+-pr[0-9]+\.[0-9]+")


def pinned_prerelease(root="."):
    """The pre-release of `common` that the version catalog of [root] uses, or None (no catalog, no `common`, or a release)."""
    path = Path(root) / CATALOG
    if not path.is_file():
        return None
    match = VERSION_LINE.search(path.read_text())
    return match.group(1) if match and PRERELEASE.fullmatch(match.group(1)) else None


def marked_library_preview(root=".", branch=None):
    """Whether `PRs/<branch>/pr.json` says `"libraryPreview": true`: the PR of the branch tries a pre-release of the library and is never merged."""
    if not branch:
        return False
    try:
        data = json.loads((Path(root) / "PRs" / branch / "pr.json").read_text())
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get("libraryPreview") is True


def check(root=".", branch=None):
    if marked_library_preview(root, branch):
        print(f"::error file=PRs/{branch}/pr.json::This PR says `libraryPreview`: it tries a pre-release of the library and is never merged (docs/library-prereleases.md).")
        return 1
    version = pinned_prerelease(root)
    if version is None:
        return 0
    print(
        f"::error file={CATALOG}::`common` is {version}, a pre-release of a library PR of ci-workflows: it is only for the draft PR of that PR "
        f"(branch common-preview/pr-<N>, never merged). Set `common` to the latest release (docs/library-prereleases.md)."
    )
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["check"])
    parser.add_argument("--root", default=".")
    parser.add_argument("--branch", default="", help="the branch of the PR: its pr.json may say libraryPreview")
    args = parser.parse_args()
    sys.exit(check(args.root, args.branch))


if __name__ == "__main__":
    main()
