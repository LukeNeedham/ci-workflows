#!/usr/bin/env python3
"""Works out the release a change to `common` needs, for the workflows library_api.yml (a PR) and library_auto_release.yml (a merge).

    python3 scripts/library_api.py classify

It dumps the public API of the last release (the tag `common-X.Y.Z`, checked out beside this one) and of this checkout, both with the
Binary Compatibility Validator added to common/build.gradle.kts and common-uitest/build.gradle.kts for the dump only (`with_validator`; the second
module, the UI test API of the apps, is dumped only when that checkout has it), has scripts/api_diff.py compare them, and sets the step outputs `bump` (`major`, `minor`, `patch` or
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
from ghactions import output, output_multiline
from library_release import TAG_PREFIX, git, latest_version

ROOT = Path(__file__).resolve().parent.parent
VALIDATOR = 'id("org.jetbrains.kotlinx.binary-compatibility-validator") version "0.18.1"'
VALIDATOR_CONFIG = """
apiValidation {
    @OptIn(kotlinx.validation.ExperimentalBCVApi::class)
    klib { enabled = true }
}
"""
# What a release is made of: the library's own sources and resources, its build and the versions of what it uses
LIBRARY_PATHS = ["common", "common-uitest", "gradle/libs.versions.toml", "build.gradle.kts", "settings.gradle.kts", "gradle.properties"]
# `androidTest` is where common-uitest keeps the sample tests of its self-test
TEST_SOURCE_SETS = ("commonTest", "androidUnitTest", "androidInstrumentedTest", "androidTest", "androidHostTest", "iosTest", "wasmJsTest")
# The modules of the library, each with the folder its dump is written to (api/ beside its build script)
MODULES = ("common", "common-uitest")


def is_library_code(path):
    """True for a changed file that changes what apps get: not a test, not the dump folder, not a note."""
    parts = path.split("/")
    if any(p in TEST_SOURCE_SETS for p in parts):
        return False
    return not any(path.startswith(f"{module}/api/") for module in MODULES) and not path.endswith(".md")


def code_changed(paths):
    return any(is_library_code(p) for p in paths if p)


def with_validator(build_script, klib=True):
    """The text of a module's build script with the Binary Compatibility Validator added to its `plugins {}` block, and, with [klib], its klib dump
    turned on (only the Kotlin Multiplatform module `common` has klibs; common-uitest is an Android library, which has one .api file).

    It has to be in the build script, next to the Kotlin plugin: a plugin added from an init script is loaded by another class loader and
    does not find the Kotlin Gradle plugin's classes (NoClassDefFoundError: KotlinMultiplatformExtension). Applied to :common, it adds the
    task :common:apiDump; to :common-uitest, :common-uitest:apiDump (checked with Binary Compatibility Validator 0.18.1).
    """
    if VALIDATOR in build_script:
        return build_script
    head, found, rest = build_script.partition("plugins {\n")
    if not found:
        raise RuntimeError("the build script has no `plugins {` block to add the Binary Compatibility Validator to")
    text = head + found + f"    {VALIDATOR}\n" + rest
    return text.rstrip("\n") + "\n" + VALIDATOR_CONFIG if klib else text


def modules_in(root):
    """The modules of the library that checkout [root] has: `common` always, `common-uitest` once it exists (the last release may not have it)."""
    return [m for m in MODULES if (Path(root) / m / "build.gradle.kts").is_file()]


def dump(root, out):
    """Runs `apiDump` in the checkout [root], whose build scripts of the library modules get the validator for the run, and copies the
    api/ folder of each module to [out] (the files are named after their module, so they do not collide)."""
    modules = modules_in(root)
    originals = {m: (Path(root) / m / "build.gradle.kts").read_text() for m in modules}
    for module, original in originals.items():
        (Path(root) / module / "build.gradle.kts").write_text(with_validator(original, klib=module == "common"))
    try:
        result = subprocess.run(["./gradlew", *[f":{m}:apiDump" for m in modules], "--console=plain", "--no-daemon"], cwd=root, text=True)
    finally:
        for module, original in originals.items():
            (Path(root) / module / "build.gradle.kts").write_text(original)
    if result.returncode != 0:
        raise RuntimeError(f"apiDump failed in {root} (exit {result.returncode})")
    for module in modules:
        source = Path(root) / module / "api"
        if not source.is_dir():
            raise RuntimeError(f"apiDump wrote no {module}/api/ in {root}")
        shutil.copytree(source, out, dirs_exist_ok=True)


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
    output_multiline("notes", api_diff.release_notes(result, bump))
    return 0


def main():
    if len(sys.argv) != 2 or sys.argv[1] != "classify":
        print(__doc__)
        return 2
    return classify()


if __name__ == "__main__":
    sys.exit(main())
