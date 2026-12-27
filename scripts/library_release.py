#!/usr/bin/env python3
"""The checks and git steps of the library release workflow (library_release.yml), run in this repo's checkout.

    python3 scripts/library_release.py resolve-version --bump minor [--version 1.0.0]   (prints version=X.Y.Z as a step output)
    python3 scripts/library_release.py check-version --version 0.7.0
    python3 scripts/library_release.py ensure-gh-pages            (uses GITHUB_SHA)
    python3 scripts/library_release.py check-unpublished --version 0.7.0
    python3 scripts/library_release.py push --version 0.7.0       (in the checkout of gh-pages)

and for the pre-releases of a library PR (library_prerelease.yml, docs/library-prereleases.md):

    python3 scripts/library_release.py resolve-prerelease --pr 42 --run 3   (prints version=4.2.0-pr42.3)
    python3 scripts/library_release.py wait-served --version 4.2.0-pr42.3   (until GitHub Pages serves it)
    python3 scripts/library_release.py cleanup --pr 42                      (in the checkout of gh-pages: deletes the -pr42.* versions)
    python3 scripts/library_release.py cleanup --closed-prs                 (the same for every pre-release whose PR is no longer open)
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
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


# A pre-release of a library PR: the next minor version, `-pr<PR number>.<build>` (docs/library-prereleases.md). It is published in the same
# Maven repository as the releases, and never tagged
PRERELEASE = re.compile(r"([0-9]+\.[0-9]+\.[0-9]+)-pr([0-9]+)\.([0-9]+)")
GROUP_PATH = Path("com") / "lukeneedham"
ARTIFACTS = ("common", "common-uitest")
PAGES = "https://lukeneedham.github.io/ci-workflows/maven"
SERVED_TIMEOUT = 15 * 60
SERVED_INTERVAL = 20


def is_prerelease(version):
    """Whether [version] is the version of a pre-release (`4.2.0-pr42.3`)."""
    return PRERELEASE.fullmatch(version or "") is not None


def prerelease_pr(version):
    """The number of the library PR that a pre-release belongs to, or None when [version] is not a pre-release."""
    match = PRERELEASE.fullmatch(version or "")
    return int(match.group(2)) if match else None


def prerelease_version(latest, pr, run):
    """The pre-release of PR [pr] built by workflow run number [run]: the next minor version after [latest] (the latest release), as
    that is what a library PR becomes when it is merged. The run number makes each build a new version, as a version is immutable."""
    return f"{next_version(latest, 'minor')}-pr{int(pr)}.{int(run)}"


def resolve_prerelease(pr, run, tags=None):
    """Prints the pre-release version for PR [pr] and run [run] as the step output `version`."""
    if not str(pr).isdigit() or not str(run).isdigit():
        error(f"The PR and the run must be numbers, but they are '{pr}' and '{run}'")
        return 1
    if tags is None:
        listed = git("ls-remote", "--tags", "origin", f"{TAG_PREFIX}*", check=False).stdout.split("\n")
        tags = [line.split("\t")[-1] for line in listed if line]
    output("version", prerelease_version(latest_version(tags), pr, run))
    return 0


def served_urls(version):
    """The files that tell that GitHub Pages serves [version]: the Gradle module metadata of each artifact."""
    return [f"{PAGES}/com/lukeneedham/{a}/{version}/{a}-{version}.module" for a in ARTIFACTS]


def is_served(url):
    try:
        with urllib.request.urlopen(url, timeout=30):
            return True
    except (urllib.error.URLError, OSError):
        return False


def wait_served(version, served=is_served, sleep=time.sleep, timeout=SERVED_TIMEOUT, interval=SERVED_INTERVAL):
    """Waits until every artifact of [version] can be downloaded: Pages takes a few minutes to deploy a push, and the draft PR of the
    guinea-pig app must not build before the library can be resolved. Returns 0 when it is served, 1 after [timeout] seconds."""
    waited = 0
    while not all(served(url) for url in served_urls(version)):
        if waited >= timeout:
            error(f"common {version} is not served by GitHub Pages after {timeout // 60} minutes")
            return 1
        sleep(interval)
        waited += interval
    return 0


def versions_dir(pages, artifact):
    return Path(pages) / "maven" / GROUP_PATH / artifact


def delete_prereleases(pages, pr=None, keep=None):
    """Deletes the pre-release directories of PR [pr] (every pre-release when None, except the PRs in [keep]) from the gh-pages checkout
    [pages], and rewrites the `maven-metadata.xml` of each artifact without them. Releases are never touched. Returns the versions deleted."""
    deleted = set()
    for artifact in ARTIFACTS:
        root = versions_dir(pages, artifact)
        if not root.is_dir():
            continue
        for entry in sorted(root.iterdir()):
            number = prerelease_pr(entry.name)
            if entry.is_dir() and number is not None and (number == pr if pr is not None else number not in (keep or ())):
                shutil.rmtree(entry)
                deleted.add(entry.name)
        rewrite_metadata(root)
    return sorted(deleted)


def _sort_key(version):
    match = PRERELEASE.fullmatch(version)
    core = match.group(1) if match else version
    # a pre-release is lower than the release of its version, as in semver, and the pre-releases are by PR and then by build
    return tuple(int(n) for n in core.split(".")), ((0, int(match.group(2)), int(match.group(3))) if match else (1, 0, 0))


def rewrite_metadata(root):
    """Rewrites `maven-metadata.xml` in [root] (the folder of an artifact) so that it lists the version folders that are there. `latest` and
    `release` are the newest real release (a pre-release is never the latest one). Removes it when no version is left."""
    metadata = Path(root) / "maven-metadata.xml"
    versions = sorted((d.name for d in Path(root).iterdir() if d.is_dir()), key=_sort_key)
    if not versions:
        metadata.unlink(missing_ok=True)
        return
    old = metadata.read_text() if metadata.exists() else ""
    group = re.search(r"<groupId>(.*?)</groupId>", old)
    releases = [v for v in versions if not is_prerelease(v)]
    newest = releases[-1] if releases else versions[-1]
    modified = re.search(r"<lastUpdated>(.*?)</lastUpdated>", old)
    metadata.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<metadata>\n'
        f"  <groupId>{group.group(1) if group else 'com.lukeneedham'}</groupId>\n"
        f"  <artifactId>{Path(root).name}</artifactId>\n"
        "  <versioning>\n"
        f"    <latest>{newest}</latest>\n    <release>{newest}</release>\n"
        "    <versions>\n" + "".join(f"      <version>{v}</version>\n" for v in versions) + "    </versions>\n"
        f"    <lastUpdated>{modified.group(1) if modified else time.strftime('%Y%m%d%H%M%S', time.gmtime())}</lastUpdated>\n"
        "  </versioning>\n</metadata>\n"
    )


def open_prs(repo=None):
    """The numbers of the PRs of this repo that are open (through the `gh` CLI, GH_TOKEN)."""
    repo = repo or os.environ["GITHUB_REPOSITORY"]
    result = subprocess.run(["gh", "api", "--paginate", f"repos/{repo}/pulls?state=open&per_page=100", "--jq", ".[].number"], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"could not list the open PRs: {result.stderr.strip()}")
    return {int(n) for n in result.stdout.split()}


def cleanup(pages, pr=None, keep=None, cwd=None):
    """Deletes the pre-releases of PR [pr] (or of every PR that is not in [keep]) from the gh-pages checkout and pushes. Nothing to commit is fine."""
    deleted = delete_prereleases(pages, pr, keep)
    print(f"Deleted {len(deleted)} pre-release(s): {', '.join(deleted) or 'none'}")
    if not deleted:
        return 0
    pages = Path(pages)
    as_bot(pages)
    git("add", "-A", cwd=pages)
    git("commit", "-m", f"Delete the pre-releases of {'PR ' + str(pr) if pr is not None else 'closed PRs'}", cwd=pages)
    git("push", "origin", "HEAD:gh-pages", cwd=pages)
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
    pre = commands.add_parser("resolve-prerelease")
    pre.add_argument("--pr", required=True)
    pre.add_argument("--run", required=True)
    commands.add_parser("wait-served").add_argument("--version", required=True)
    clean = commands.add_parser("cleanup")
    clean.add_argument("--pr", type=int)
    clean.add_argument("--closed-prs", action="store_true", help="every pre-release whose PR is not open")
    clean.add_argument("--pages", default="pages", help="the checkout of gh-pages")
    a = parser.parse_args()
    try:
        if a.command == "resolve-prerelease":
            code = resolve_prerelease(a.pr, a.run)
        elif a.command == "wait-served":
            code = wait_served(a.version)
        elif a.command == "cleanup":
            if (a.pr is None) == (not a.closed_prs):
                parser.error("give --pr N, or --closed-prs")
            code = cleanup(a.pages, a.pr, keep=None if a.pr is not None else open_prs())
        elif a.command == "resolve-version":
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
