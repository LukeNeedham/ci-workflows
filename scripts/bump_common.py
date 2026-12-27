#!/usr/bin/env python3
"""Bumps the `common` library in every app of apps.json that uses it (a kmp app always, a webview app when it has the dependency) to the newest published version, as one standing PR per app.

The version is never an input: it is always the newest `common-X.Y.Z` release of this repo (its tags), whether this runs
after a release or by hand, so a run can never bump an app to an older version than the one that exists. After a release
it waits until the artifacts are served by GitHub Pages, so that the PRs do not build before they can be resolved.

For each kmp app it reads the version of `com.lukeneedham:common` the app uses and compares it with that version
(docs/bump-common.md). It reads and writes the `common` entry of gradle/libs.versions.toml, where every app keeps it. A **non-breaking** update, the same major version of 1.0.0 or later, is made on the
branch `bump/common` and opened as a PR titled `Bump common` (a fixed title: a newer release updates the PR that is open), which the `automerge` job of the
app's PR workflow merges once every job has passed. A **breaking** update (another major version, or any version
before 1.0.0, where a minor version may break) is left alone and reported: it needs a person.

Needs the environment variable SYNC_TOKEN, as sync_apps.py does.

    python3 scripts/bump_common.py                 every kmp app
    python3 scripts/bump_common.py --apps Bar      only these (by name or repo)
    python3 scripts/bump_common.py --force         also the breaking updates
    python3 scripts/bump_common.py --dry-run       clone and show the changes, push nothing
"""

import argparse
import os
import re
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common_migration
from automerge import BUMP_BRANCH
from library_release import TAG_PREFIX, git as local_git, is_prerelease, latest_version
from pr_description import write_ci_file
from sync_apps import api, git, load_apps

# A fixed title, like the branch: a newer release updates the PR that is open instead of opening another
PR_TITLE = "Bump common"
# The stacks that use the library: a kmp app and a WebView wrapper (docs/webview-app.md)
LIBRARY_STACKS = ("kmp", "webview")
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"
# The version catalog of an app: `common = "0.12.0"` under [versions], used by `version.ref = "common"`
CATALOG = Path("gradle/libs.versions.toml")
# A pre-release of a library PR (`4.2.0-pr42.3`, docs/library-prereleases.md) is a version too: it only lives on the branch `common-preview/pr-<N>` of the
# guinea-pig app, so an app on the default branch is on it by a mistake, and is moved to the real release (decide). The strict pattern of a release is
# still what `common` must match elsewhere: a version that is neither is a line that needs a person.
PRERELEASE_SUFFIX = r"-pr[0-9]+\.[0-9]+"
CATALOG_LINE = re.compile(rf'(?m)^(common\s*=\s*")({VERSION}(?:{PRERELEASE_SUFFIX})?)(?=")')
# The branches of the guinea-pig app's draft PRs: neither this script nor sync_apps.py ever reads, pushes or updates one (they work on their own fixed
# branches, `bump/common` and `sync/ci-workflows`, and clone the default branch)
PREVIEW_BRANCH_PREFIX = "common-preview/"


# Where the library is served: the .module file of a version exists once GitHub Pages has deployed it
MAVEN = "https://lukeneedham.github.io/ci-workflows/maven/com/lukeneedham/common/{v}/common-{v}.module"
SERVED_TIMEOUT = 15 * 60
SERVED_INTERVAL = 20


def newest_published(tags=None):
    """The newest released version of `common`, from the release tags of this repo (read from its remote, so a shallow
    checkout is enough). Raises when there is none."""
    if tags is None:
        listed = local_git("ls-remote", "--tags", "origin", f"{TAG_PREFIX}*", cwd=Path(__file__).resolve().parent.parent).stdout
        tags = [line.split("\t")[-1] for line in listed.splitlines() if line]
    version = latest_version(tags)
    if version is None:
        raise RuntimeError("there is no common release yet")
    return version


def is_served(version):
    try:
        with urllib.request.urlopen(MAVEN.format(v=version), timeout=30):
            return True
    except (urllib.error.URLError, OSError):
        return False


def wait_until_served(version, served=is_served, sleep=time.sleep, timeout=SERVED_TIMEOUT, interval=SERVED_INTERVAL):
    """Waits until [version] can be downloaded. GitHub Pages takes a few minutes to deploy a release, and a PR built
    before that cannot resolve the library. Returns whether it is served."""
    waited = 0
    while not served(version):
        if waited >= timeout:
            return False
        sleep(interval)
        waited += interval
    return True


def parse(version):
    return tuple(int(part) for part in version.split("."))


def find_version(root):
    """The version of `common` in the app's version catalog, as [(file, version)]. Empty when the app does not keep it
    there (docs/app-conventions.md says every app does), so the app needs a person."""
    catalog = Path(root) / CATALOG
    if not catalog.is_file():
        return []
    text = catalog.read_text()
    match = CATALOG_LINE.search(text)
    if not match or "com.lukeneedham:common" not in text:
        return []
    return [(CATALOG, match.group(2))]


def set_version(root, version):
    """Writes [version] into the catalog. Returns the files that changed."""
    path = Path(root) / CATALOG
    if not find_version(root):
        return []
    text = path.read_text()
    new = CATALOG_LINE.sub(rf"\g<1>{version}", text)
    if new == text:
        return []
    path.write_text(new)
    return [str(CATALOG)]


def decide(current, new, force=False):
    """(True, "") when the app may be bumped from [current] to [new], else (False, why not)."""
    if is_prerelease(current):
        # a pre-release is never a version to stay on: it is moved to the newest release, whatever its major version is
        return True, ""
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
        f"Bumps `common` to {version} (it was {current} when this was opened), a non-breaking update: it has the same major version "
        f"(see [bump-common.md](https://github.com/LukeNeedham/ci-workflows/blob/main/docs/bump-common.md)).\n\n"
        f"Opened by ci-workflows' `bump_common.yml` and merged by the `automerge` job once every job has passed. "
        f"A failed job leaves it open for you.\n"
    )


def migration_note(app, current, version, token, dry_run, releases, breaking):
    """What happens to the migration issue of [app] (common_migration.py), as text to add to its line: a breaking release gets the app
    one issue that aims at the newest version, and an app that has caught up has it closed. An issue that cannot be made (the token has
    no Issues permission on the repo) is said, and does not stop the others."""
    repo = app["repo"]
    if dry_run:
        return f"; would {'open or update' if breaking else 'close'} its migration issue"
    call = lambda method, path, body=None: api(token, method, path, body)  # noqa: E731
    try:
        if breaking:
            return "; " + common_migration.ensure_issue(call, repo, current, version, releases)
        closed = common_migration.close_issues(call, repo, version)
        return f"; {closed}" if closed else ""
    except RuntimeError as e:
        return f"; COULD NOT UPDATE ITS MIGRATION ISSUE ({e}): the token needs the Issues permission on the app's repo (docs/sync.md)"


def bump_remote(app, version, token, dry_run, work, force=False, releases=None):
    """Bumps one app on GitHub. Returns a one-line result."""
    repo = app["repo"]
    base = os.environ.get("SYNC_GIT_BASE", "https://github.com")
    checkout = Path(work) / repo.replace("/", "_")
    git(work, "clone", "--quiet", "--depth", "1", f"{base}/{repo}.git", str(checkout), token=token)
    found = find_version(checkout)
    if not found and app.get("stack") == "webview":
        return f"{repo}: does not use common yet, so there is nothing to bump (a WebView wrapper made before the library was part of the standard)"
    if not found:
        return f"{repo}: NEEDS A PERSON, {CATALOG} has no `common` entry (docs/app-conventions.md)"
    versions = {v for _, v in found}
    if len(versions) > 1:
        return f"{repo}: NEEDS A PERSON, common has several versions ({', '.join(sorted(versions))})"
    current = versions.pop()
    ok, why = decide(current, version, force)
    if not ok:
        if why.startswith("already"):
            return f"{repo}: {why}" + migration_note(app, current, version, token, dry_run, releases, breaking=False)
        return f"{repo}: NEEDS A PERSON, {why}" + migration_note(app, current, version, token, dry_run, releases, breaking=True)
    # an app that is on the newest major has done its migration, so an issue that asks for it is closed
    note = migration_note(app, current, version, token, dry_run, releases, breaking=False)
    git(checkout, "checkout", "--quiet", "-B", BUMP_BRANCH)
    changed = set_version(checkout, version)
    if not changed:
        return f"{repo}: NEEDS A PERSON, could not change the version in {found[0][0]}"
    if dry_run:
        return f"{repo}: would bump {current} to {version} in {', '.join(changed)}" + note
    # The PR is one of CI's (`type` ci in its PRs/<branch>/pr.json): the description is generated from this file like any other
    write_ci_file(checkout, BUMP_BRANCH, pr_body(current, version))
    git(checkout, "add", "-A")
    git(checkout, "commit", "--quiet", "-m", f"Bump common to {version}")
    git(checkout, "push", "--quiet", "--force", "origin", BUMP_BRANCH, token=token)
    default = api(token, "GET", f"/repos/{repo}")["default_branch"]
    owner = repo.split("/")[0]
    title = PR_TITLE
    open_prs = api(token, "GET", f"/repos/{repo}/pulls?state=open&head={owner}:{BUMP_BRANCH}")
    if open_prs:
        api(token, "PATCH", f"/repos/{repo}/pulls/{open_prs[0]['number']}", {"title": title, "body": pr_body(current, version)})
        return f"{repo}: updated {open_prs[0]['html_url']}" + note
    created = api(token, "POST", f"/repos/{repo}/pulls", {"title": title, "head": BUMP_BRANCH, "base": default, "body": pr_body(current, version)})
    return f"{repo}: opened {created['html_url']}" + note


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apps", help="comma-separated names or repos (default: every app that uses the library)")
    parser.add_argument("--force", action="store_true", help="also make the updates that are breaking")
    parser.add_argument("--dry-run", action="store_true", help="show what would change, push nothing")
    args = parser.parse_args()
    version = newest_published()
    print(f"The newest published version of common is {version}.")
    token = os.environ.get("SYNC_TOKEN")
    if not token and not args.dry_run:
        print("::error::The secret SYNC_TOKEN is not set. See docs/sync.md.")
        sys.exit(1)
    if token:
        print(f"::add-mask::{token}")
    if not args.dry_run and not wait_until_served(version):
        print(f"::error::common {version} is not served by GitHub Pages after {SERVED_TIMEOUT // 60} minutes, so the apps cannot build with it. Run Bump common again once it is.")
        sys.exit(1)
    apps = [a for a in load_apps() if a["stack"] in LIBRARY_STACKS]
    if args.apps:
        wanted = {a.strip() for a in args.apps.split(",")}
        apps = [a for a in apps if a["name"] in wanted or a["repo"] in wanted]
        if not apps:
            sys.exit(f"No app that uses the library in apps.json matches {args.apps}")

    releases = []
    if token and not args.dry_run:
        try:  # the notes of the releases hold the breaking changes that a migration issue lists
            releases = api(token, "GET", common_migration.RELEASES) or []
        except RuntimeError as e:
            print(f"::warning::Could not read the releases of this repo, so a migration issue lists no breaking changes: {e}")

    failures = 0
    lines = []
    work = tempfile.mkdtemp(prefix="bump_common_")
    try:
        for app in apps:
            try:
                lines.append(bump_remote(app, version, token, args.dry_run, work, args.force, releases))
            except Exception as e:  # one broken app must not stop the others
                failures += 1
                lines.append(f"{app['repo']}: FAILED {e}")
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print("\n".join(lines))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(f"### Bump common to {version}\n\n" + "\n".join(f"- {line}" for line in lines) + "\n")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
