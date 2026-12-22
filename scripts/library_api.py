#!/usr/bin/env python3
"""Works out the release a change to `common` needs, for the workflows library_api.yml (a PR) and library_auto_release.yml (a merge).

    python3 scripts/library_api.py classify

It dumps the public API of the last release (the tag `common-X.Y.Z`, checked out beside this one) and of this checkout, both with
scripts/api/dump.init.gradle.kts, has scripts/api_diff.py compare them, and sets the step outputs `bump` (`major`, `minor`, `patch` or
`none`), `latest` (the last release) and `api` (what the API says). The report goes to the job summary. See docs/library-auto-release.md.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import api_diff
from ghactions import output
from library_release import TAG_PREFIX, git, latest_version

ROOT = Path(__file__).resolve().parent.parent
INIT_SCRIPT = ROOT / "scripts" / "api" / "dump.init.gradle.kts"
# What a release is made of: the library's own sources and resources, its build and the versions of what it uses
LIBRARY_PATHS = ["common", "gradle/libs.versions.toml", "build.gradle.kts", "settings.gradle.kts", "gradle.properties"]
TEST_SOURCE_SETS = ("commonTest", "androidUnitTest", "androidInstrumentedTest", "androidHostTest", "iosTest", "wasmJsTest")


def is_library_code(path):
    """True for a changed file that changes what apps get: not a test, not the dump folder, not a note."""
    parts = path.split("/")
    if any(p in TEST_SOURCE_SETS for p in parts):
        return False
    return not path.startswith("common/api/") and not path.endswith(".md")


def code_changed(paths):
    return any(is_library_code(p) for p in paths if p)


def dump(root, out):
    """Runs `apiDump` in the checkout [root] and copies common/api/ to [out]."""
    command = ["./gradlew", "-I", str(INIT_SCRIPT), "apiDump", "--console=plain", "--no-daemon"]
    result = subprocess.run(command, cwd=root, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"apiDump failed in {root} (exit {result.returncode})")
    source = Path(root) / "common" / "api"
    if not source.is_dir():
        raise RuntimeError(f"apiDump wrote no common/api/ in {root}")
    shutil.copytree(source, out)


def classify():
    git("fetch", "--tags", "--quiet", check=False)
    tags = git("tag", "--list", f"{TAG_PREFIX}*").stdout.split()
    latest = latest_version(tags)
    if latest is None:
        print("There is no release yet: nothing to compare with, so nothing is released automatically.")
        output("bump", "none")
        output("latest", "")
        output("api", "none")
        return 0
    tag = f"{TAG_PREFIX}{latest}"
    changed = git("diff", "--name-only", tag, "HEAD", "--", *LIBRARY_PATHS).stdout.split("\n")
    messages = git("log", f"{tag}..HEAD", "--format=%B").stdout
    work = Path(tempfile.mkdtemp())
    old_tree = work / "old-tree"
    git("worktree", "add", "--detach", str(old_tree), tag)
    try:
        dump(old_tree, work / "old")
        dump(ROOT, work / "new")
    finally:
        git("worktree", "remove", "--force", str(old_tree), check=False)
    result = api_diff.diff_dirs(work / "old", work / "new")
    changed_code = code_changed(changed)
    bump = api_diff.decide(result["kind"], changed_code, messages)
    text = f"Compared with `{tag}`.\n\n" + api_diff.report(result, bump, changed_code)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(text)
    output("bump", bump)
    output("latest", latest)
    output("api", result["kind"])
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] != "classify":
        print(__doc__)
        return 2
    return classify()


if __name__ == "__main__":
    sys.exit(main())
