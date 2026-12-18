#!/usr/bin/env python3
"""Bumps the `common` library in every kmp app of apps.json to a released version, as one standing PR per app.

For each kmp app it reads the version of `com.lukeneedham:common` the app uses and compares it with the released
version (docs/bump-common.md). A **non-breaking** update, the same major version of 1.0.0 or later, is made on the
branch `bump/common` and opened as a PR titled `[auto-merge] Bump common to X.Y.Z`, which the `automerge` job of the
app's PR workflow merges once every job has passed. A **breaking** update (another major version, or any version
before 1.0.0, where a minor version may break) is left alone and reported: it needs a person.

Needs the environment variable SYNC_TOKEN, as sync_apps.py does.

    python3 scripts/bump_common.py --version 1.2.0                 every kmp app
    python3 scripts/bump_common.py --version 1.2.0 --apps Bar      only these (by name or repo)
    python3 scripts/bump_common.py --version 1.0.0 --force         also the breaking updates
    python3 scripts/bump_common.py --version 1.2.0 --dry-run       clone and show the changes, push nothing
"""

import argparse
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from automerge import BUMP_BRANCH, TITLE_TAG
from release import is_semver
from sync_apps import api, git, load_apps

PR_TITLE = f"{TITLE_TAG} Bump common to "
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"
# The version catalog of an app: `common = "0.12.0"` under [versions], used by `version.ref = "common"`
CATALOG = Path("gradle/libs.versions.toml")
CATALOG_LINE = re.compile(rf'(?m)^(common\s*=\s*"){VERSION}(?=")')
# An app with no catalog entry writes the coordinates inline: "com.lukeneedham:common:0.12.0"
INLINE = re.compile(rf"(com\.lukeneedham:common:){VERSION}")
SKIPPED_DIRS = {"build", ".gradle", ".git", "node_modules"}


def parse(version):
    return tuple(int(part) for part in version.split("."))


def build_files(root):
    """The Gradle and buildSrc files that may name the dependency, without build output."""
    for path in sorted(Path(root).rglob("*")):
        if not path.is_file() or SKIPPED_DIRS & set(path.relative_to(root).parts):
            continue
        if path.name.endswith((".gradle", ".gradle.kts")) or "buildSrc" in path.relative_to(root).parts and path.suffix == ".kt":
            yield path


def find_version(root):
    """Where the app sets the version of `common`: a list of (file, current version), empty when it has no `common`."""
    root = Path(root)
    catalog = root / CATALOG
    if catalog.is_file():
        match = CATALOG_LINE.search(catalog.read_text())
        if match and "com.lukeneedham:common" in catalog.read_text():
            return [(CATALOG, re.search(VERSION, match.group(0)).group(0))]
    found = []
    for path in build_files(root):
        for match in INLINE.finditer(path.read_text()):
            found.append((path.relative_to(root), re.search(VERSION, match.group(0)).group(0)))
    return found


def set_version(root, version):
    """Writes [version] where find_version found it. Returns the files that changed."""
    root = Path(root)
    changed = []
    for relative, _ in find_version(root):
        path = root / relative
        text = path.read_text()
        new = (CATALOG_LINE if relative == CATALOG else INLINE).sub(rf"\g<1>{version}", text)
        if new != text:
            path.write_text(new)
            changed.append(str(relative))
    return changed


def decide(current, new, force=False):
    """(True, "") when the app may be bumped from [current] to [new], else (False, why not)."""
    if parse(new) <= parse(current):
        return False, f"already on {current}"
    if force:
        return True, ""
    if parse(current)[0] == 0:
        return False, f"on {current}: a version before 1.0.0 may break, so {new} needs a person"
    if parse(current)[0] != parse(new)[0]:
        return False, f"on {current}: {new} is a new major version, so it needs a person"
    return True, ""


def pr_body(current, version):
    return (
        f"Bumps `common` from {current} to {version}, a non-breaking update: it has the same major version "
        f"(see [bump-common.md](https://github.com/LukeNeedham/ci-workflows/blob/main/docs/bump-common.md)).\n\n"
        f"Opened by ci-workflows' `bump_common.yml` and merged by the `automerge` job once every job has passed. "
        f"A failed job leaves it open for you.\n"
    )


def bump_remote(app, version, token, dry_run, work, force=False):
    """Bumps one app on GitHub. Returns a one-line result."""
    repo = app["repo"]
    base = os.environ.get("SYNC_GIT_BASE", "https://github.com")
    checkout = Path(work) / repo.replace("/", "_")
    git(work, "clone", "--quiet", "--depth", "1", f"{base}/{repo}.git", str(checkout), token=token)
    found = find_version(checkout)
    if not found:
        return f"{repo}: has no common dependency"
    versions = {v for _, v in found}
    if len(versions) > 1:
        return f"{repo}: NEEDS A PERSON, common has several versions ({', '.join(sorted(versions))})"
    current = versions.pop()
    ok, why = decide(current, version, force)
    if not ok:
        return f"{repo}: {why}" if why.startswith("already") else f"{repo}: NEEDS A PERSON, {why}"
    git(checkout, "checkout", "--quiet", "-B", BUMP_BRANCH)
    changed = set_version(checkout, version)
    if not changed:
        return f"{repo}: NEEDS A PERSON, could not change the version in {found[0][0]}"
    if dry_run:
        return f"{repo}: would bump {current} to {version} in {', '.join(changed)}"
    git(checkout, "add", "-A")
    git(checkout, "commit", "--quiet", "-m", f"Bump common to {version}")
    git(checkout, "push", "--quiet", "--force", "origin", BUMP_BRANCH, token=token)
    default = api(token, "GET", f"/repos/{repo}")["default_branch"]
    owner = repo.split("/")[0]
    title = PR_TITLE + version
    open_prs = api(token, "GET", f"/repos/{repo}/pulls?state=open&head={owner}:{BUMP_BRANCH}")
    if open_prs:
        api(token, "PATCH", f"/repos/{repo}/pulls/{open_prs[0]['number']}", {"title": title, "body": pr_body(current, version)})
        return f"{repo}: updated {open_prs[0]['html_url']}"
    created = api(token, "POST", f"/repos/{repo}/pulls", {"title": title, "head": BUMP_BRANCH, "base": default, "body": pr_body(current, version)})
    return f"{repo}: opened {created['html_url']}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", required=True, help="the released version, as major.minor.patch")
    parser.add_argument("--apps", help="comma-separated names or repos (default: every kmp app)")
    parser.add_argument("--force", action="store_true", help="also make the updates that are breaking")
    parser.add_argument("--dry-run", action="store_true", help="show what would change, push nothing")
    args = parser.parse_args()
    if not is_semver(args.version):
        sys.exit(f"The version must be major.minor.patch, but it is '{args.version}'")

    token = os.environ.get("SYNC_TOKEN")
    if not token and not args.dry_run:
        print("::error::The secret SYNC_TOKEN is not set. See docs/sync.md.")
        sys.exit(1)
    if token:
        print(f"::add-mask::{token}")
    apps = [a for a in load_apps() if a["stack"] == "kmp"]
    if args.apps:
        wanted = {a.strip() for a in args.apps.split(",")}
        apps = [a for a in apps if a["name"] in wanted or a["repo"] in wanted]
        if not apps:
            sys.exit(f"No kmp app in apps.json matches {args.apps}")

    failures = 0
    lines = []
    work = tempfile.mkdtemp(prefix="bump_common_")
    try:
        for app in apps:
            try:
                lines.append(bump_remote(app, args.version, token, args.dry_run, work, args.force))
            except Exception as e:  # one broken app must not stop the others
                failures += 1
                lines.append(f"{app['repo']}: FAILED {e}")
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print("\n".join(lines))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(f"### Bump common to {args.version}\n\n" + "\n".join(f"- {line}" for line in lines) + "\n")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
