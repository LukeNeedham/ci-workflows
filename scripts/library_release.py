#!/usr/bin/env python3
"""The checks and git steps of the library release workflow (library_release.yml), run in this repo's checkout.

    python3 scripts/library_release.py resolve-version --bump minor [--version 1.0.0]   (prints version=X.Y.Z as a step output)
    python3 scripts/library_release.py check-version --version 0.7.0
    python3 scripts/library_release.py ensure-gh-pages            (uses GITHUB_SHA)
    python3 scripts/library_release.py check-unpublished --version 0.7.0
    python3 scripts/library_release.py push --version 0.7.0       (in the checkout of gh-pages)
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ghactions import error, output
from release import is_semver

BOT = ("github-actions[bot]", "41898282+github-actions[bot]@users.noreply.github.com")


def git(*args, check=True, cwd=None):
    result = subprocess.run(["git", *args], capture_output=True, text=True, cwd=cwd)
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result


def as_bot(cwd=None):
    git("config", "user.name", BOT[0], cwd=cwd)
    git("config", "user.email", BOT[1], cwd=cwd)


BUMPS = ("patch", "minor", "major")
TAG_PREFIX = "common-"


def latest_version(tags):
    """The highest X.Y.Z among the release tags (`common-X.Y.Z`, or `refs/tags/common-X.Y.Z` as ls-remote prints), or None."""
    versions = []
    for tag in tags:
        name = tag.rsplit("/", 1)[-1]
        if name.startswith(TAG_PREFIX) and is_semver(name[len(TAG_PREFIX):]):
            versions.append(tuple(int(n) for n in name[len(TAG_PREFIX):].split(".")))
    return ".".join(map(str, max(versions))) if versions else None


def next_version(latest, bump):
    """The version after [latest] (None for a first release, which is 0.1.0) for a patch, minor or major bump."""
    if latest is None:
        return "0.1.0"
    major, minor, patch = (int(n) for n in latest.split("."))
    if bump == "major":
        return f"{major + 1}.0.0"
    if bump == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def resolve_version(bump, version=None, tags=None):
    """Prints the version to release as the step output `version`: [version] when given, else the next one for [bump]."""
    if not version:
        if tags is None:
            listed = git("ls-remote", "--tags", "origin", f"{TAG_PREFIX}*", check=False).stdout.split("\n")
            tags = [line.split("\t")[-1] for line in listed if line]
        version = next_version(latest_version(tags), bump)
    if check_version(version):
        return 1
    output("version", version)
    return 0


def check_version(version):
    if not is_semver(version):
        error(f"The version must be major.minor.patch, but it is '{version}'")
        return 1
    return 0


def ensure_gh_pages(sha, cwd=None):
    """Creates the empty gh-pages branch, which holds the Maven repository, if there is none yet, and goes back to the
    commit that is being released."""
    cwd = Path(cwd or ".")
    if git("ls-remote", "--exit-code", "--heads", "origin", "gh-pages", check=False, cwd=cwd).returncode == 0:
        return 0
    as_bot(cwd)
    git("switch", "--orphan", "gh-pages", cwd=cwd)
    (cwd / ".nojekyll").touch()
    git("add", ".nojekyll", cwd=cwd)
    git("commit", "-m", "Start the Maven repository", cwd=cwd)
    git("push", "origin", "gh-pages", cwd=cwd)
    # Back to the commit being released. `git switch -` does not work here: the checkout action leaves no previous
    # branch to return to.
    git("switch", "--detach", sha, cwd=cwd)
    return 0


def check_unpublished(version, pages="pages"):
    if (Path(pages) / "maven" / "com" / "lukeneedham" / "common" / version).is_dir():
        error(f"Version {version} is already published. Pick a new one.")
        return 1
    return 0


def push(version, cwd=None):
    """Commits everything that was published into the gh-pages checkout, and pushes it."""
    cwd = Path(cwd or ".")
    as_bot(cwd)
    (cwd / ".nojekyll").touch()
    git("add", "-A", cwd=cwd)
    git("commit", "-m", f"Publish common {version}", cwd=cwd)
    git("push", "origin", "HEAD:gh-pages", cwd=cwd)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ensure-gh-pages")
    resolve = commands.add_parser("resolve-version")
    resolve.add_argument("--bump", choices=BUMPS, default="minor")
    resolve.add_argument("--version", default="")
    for name in ("check-version", "check-unpublished", "push"):
        commands.add_parser(name).add_argument("--version", required=True)
    a = parser.parse_args()
    try:
        if a.command == "resolve-version":
            code = resolve_version(a.bump, a.version)
        elif a.command == "check-version":
            code = check_version(a.version)
        elif a.command == "ensure-gh-pages":
            code = ensure_gh_pages(os.environ["GITHUB_SHA"])
        elif a.command == "check-unpublished":
            code = check_unpublished(a.version)
        else:
            code = push(a.version)
    except RuntimeError as e:
        print(f"::error::{e}")
        code = 1
    sys.exit(code)


if __name__ == "__main__":
    main()
