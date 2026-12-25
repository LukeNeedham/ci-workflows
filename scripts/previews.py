#!/usr/bin/env python3
"""Shows the PR what its change did to the @Preview composables of the app (docs/previews.md in LukeNeedham/ci-workflows).

    python3 previews.py render        [--app DIR] [gradle arguments...]
    python3 previews.py publish-main  --repo R --sha SHA [--app DIR]
    python3 previews.py pr            --repo R --pr N --tag TAG --sha SHA [--app DIR]
    python3 previews.py refresh       --repo R --base BRANCH

`render` renders every preview of the app to app/build/previews/ (AllPreviewsTest); it fails if any preview cannot be
rendered, so a PR cannot be merged with one that does not render. `publish-main` keeps the images of main as the assets of the pre-release `previews-main`.
`pr` uploads all the images of a PR build to the pre-release TAG of that build (the description shows the previews that
differ from main's: pr_description.py). `refresh` writes the description again of every open PR into BASE, after main moved. Uses GH_TOKEN.
"""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from checks import conventions
from gradle_retry import run_gradle
from pr_releases import is_build_tag
import pr_description

SCREENSHOTS = HERE / "screenshots"
MAIN_TAG = "previews-main"
MANIFEST = "previews-manifest.json"
MARKER = "<!-- previews-diff -->"
# More than this many changed previews are listed by name only, so the comment stays readable
MAX_SHOWN = 20
# Two images plus a space must fit in one row on a phone (GitHub Mobile is about 320px wide), so they stay side by side
IMAGE_WIDTH = 150


# ---------------------------------------------------------------------------------------------------
# Pure functions
# ---------------------------------------------------------------------------------------------------

def manifest_of(images_dir, sha):
    """{"sha": SHA, "previews": {name: sha256 of the PNG}} for the PNGs in [images_dir]."""
    previews = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(images_dir).glob("*.png"))}
    return {"sha": sha, "previews": previews}


def diff(base, head):
    """The previews that changed from [base] to [head], both {name: hash}: (added, changed, removed), sorted."""
    added = sorted(set(head) - set(base))
    removed = sorted(set(base) - set(head))
    changed = sorted(n for n in set(base) & set(head) if base[n] != head[n])
    return added, changed, removed


def composable_of(name):
    """`com.app.ui.HomePageContentKt.PreviewEmpty` -> `HomePageContent`: the file of the previews, so the composable.
    A drawable (`res.drawable.ic_auto_merge`, rendered by AllPreviewsTest too) has the group `drawable`."""
    cls, _, _ = name.rpartition(".")
    return cls.rpartition(".")[2].removesuffix("Kt")


def short_name(name):
    """`com.app.ui.HomePageContentKt.PreviewEmpty` -> `HomePageContent · PreviewEmpty`: the file and the function."""
    return f"{composable_of(name)} · {name.rpartition('.')[2]}"


def asset_url(repo, tag, name):
    return f"https://github.com/{repo}/releases/download/{tag}/{name}.png"


def image(repo, tag, name):
    return f'<img src="{asset_url(repo, tag, name)}" width="{IMAGE_WIDTH}" alt="{short_name(name)}">'


def comment_body(repo, pr_tag, head, base, main_sha_now=None):
    """The PR comment. [head] and [base] are manifests; [base] is None while main has no images yet."""
    lines = [MARKER, "## 🖼️ Preview changes", ""]
    if base is None:
        lines.append("Main's previews are not rendered yet, so there is nothing to compare with. They are rendered "
                     "when the next push to main has been built.")
        return "\n".join(lines) + "\n"
    added, changed, removed = diff(base["previews"], head["previews"])
    lines.append(f"Compared with `main` at `{base['sha'][:7]}`; this PR at `{head['sha'][:7]}`. "
                 f"{len(head['previews'])} previews rendered.")
    if main_sha_now and main_sha_now != base["sha"]:
        lines.append(f"⚠️ `main` has moved on to `{main_sha_now[:7]}`; this comment updates when its previews are rendered.")
    lines.append("")
    if not head["previews"] and not base["previews"]:
        lines.append("This app has no previews.")
        return "\n".join(lines) + "\n"
    total = len(added) + len(changed) + len(removed)
    if total == 0:
        lines.append("No preview changed ✅")
        return "\n".join(lines) + "\n"
    lines.append(f"**{total} changed:** {len(added)} new, {len(changed)} modified, {len(removed)} removed.")
    shown = MAX_SHOWN
    hidden = []
    for title, names, before, after in (("New", added, False, True), ("Removed", removed, True, False),
                                        ("Changed", changed, True, True)):
        if not names:
            continue
        lines += ["", f"### {title}"]
        by_composable = {}
        for name in names:
            if shown > 0:
                by_composable.setdefault(composable_of(name), []).append(name)
                shown -= 1
            else:
                hidden.append(name)
        for composable, group in by_composable.items():
            lines += ["", f"#### {composable}"]
            for name in group:
                images = ([image(repo, MAIN_TAG, name)] if before else []) + ([image(repo, pr_tag, name)] if after else [])
                caption = name.rpartition(".")[2] + (" (main → this PR)" if before and after else "")
                lines += ["", f"**{caption}**", "", " ".join(images)]
    # What AppHub reads: every change, with the image of main and of the PR (the text above shows at most MAX_SHOWN)
    lines.append(pr_description.data_comment("previews-data", (
        [{"name": short_name(n), "kind": "new", "before": None, "after": asset_url(repo, pr_tag, n)} for n in added]
        + [{"name": short_name(n), "kind": "removed", "before": asset_url(repo, MAIN_TAG, n), "after": None} for n in removed]
        + [{"name": short_name(n), "kind": "modified", "before": asset_url(repo, MAIN_TAG, n), "after": asset_url(repo, pr_tag, n)}
           for n in changed])))
    if hidden:
        lines += ["", "Not shown: " + ", ".join(f"`{short_name(n)}`" for n in hidden)]
    lines += ["", f"All of this PR's previews are assets of its [build release]"
                  f"(https://github.com/{repo}/releases/tag/{pr_tag})."]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------------------
# GitHub, through the gh CLI
# ---------------------------------------------------------------------------------------------------

def gh(*args, check=True, text=True):
    return subprocess.run(["gh", *args], capture_output=True, text=text, check=check)


def release_exists(repo, tag):
    return gh("release", "view", tag, "--repo", repo, check=False).returncode == 0


def asset_names(repo, tag):
    out = gh("release", "view", tag, "--repo", repo, "--json", "assets", "--jq", ".assets[].name").stdout
    return set(out.split())


def upload(repo, tag, images_dir, manifest):
    """Uploads the PNGs and the manifest of [images_dir] as assets of the release [tag], replacing same-named ones."""
    files = sorted(Path(images_dir).glob("*.png"))
    manifest_file = Path(images_dir) / MANIFEST
    manifest_file.write_text(json.dumps(manifest, indent=1, sort_keys=True))
    paths = [str(p) for p in files] + [str(manifest_file)]
    for i in range(0, len(paths), 50):
        gh("release", "upload", tag, *paths[i:i + 50], "--repo", repo, "--clobber")


def read_manifest(repo, tag):
    """The manifest of the release [tag], or None if there is no such release or it has none."""
    result = gh("release", "download", tag, "--repo", repo, "--pattern", MANIFEST, "--output", "-", check=False)
    if result.returncode != 0:
        return None
    try:
        return json.loads(result.stdout)
    except ValueError:
        return None


# ---------------------------------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------------------------------

def failed_previews(images_dir):
    """The previews AllPreviewsTest could not render, one `name: reason` line each (empty if all rendered)."""
    path = Path(images_dir) / "failed.txt"
    return [l for l in path.read_text().splitlines() if l.strip()] if path.exists() else []


# The source sets that are compiled into the Android target, which is where AllPreviewsTest looks. The previews of a source set of another
# target (iosMain, wasmJsMain) and of the tests are not rendered, so they are not counted
ANDROID_SOURCE_SETS = {"commonMain", "androidMain", "main", "debug", "androidDebug"}
FUN_NAME = re.compile(r"\s*(?:<[^>]*>\s*)?(?:[\w.]+\.)?(\w+)")


def source_previews(app_dir):
    """The `@Preview` functions of the Kotlin source of the app, as (class, function) pairs: the class is the one the compiler makes of
    the file (`HomePage.kt` is `HomePageKt`). Only what AllPreviewsTest can find: the source sets of the Android target, no tests."""
    found = set()
    src = Path(app_dir) / "app" / "src"
    for path in conventions.kotlin_files(src) if src.is_dir() else []:
        if path.relative_to(src).parts[0] not in ANDROID_SOURCE_SETS:
            continue
        clean = conventions.sanitize(path.read_text(errors="replace"))
        for match in conventions.PREVIEW_FUN.finditer(clean):
            name = FUN_NAME.match(clean, match.end())
            if name:
                found.add((path.stem + "Kt", name.group(1)))
    return found


def rendered_previews(images_dir):
    """The (class, function) pairs of the previews AllPreviewsTest rendered (the drawables are not previews). A name is
    `<package>.<Class>.<function>.png`, and `-2`, `-3` after the function for the other previews of a function with a parameter provider."""
    found = set()
    for image_path in Path(images_dir).glob("*.png"):
        stem = re.sub(r"-\d+$", "", image_path.stem)
        if stem.startswith("res.drawable."):
            continue
        parts = stem.split(".")
        if len(parts) >= 2:
            found.add((parts[-2], parts[-1]))
    return found


def preview_differences(source, rendered):
    """(not rendered, not in the source): the sorted `Class.function` names of the previews of the source that no image has, and of the
    images that no preview of the source explains. A function of the compiler's own naming (an `internal` function is `name$app_debug`, which
    the file name makes `name_app_debug`) is the function it comes from."""
    def matches(src, ren):
        return src[0] == ren[0] and (src[1] == ren[1] or ren[1].startswith(src[1] + "_"))
    missing = sorted(f"{c}.{f}" for c, f in source if not any(matches((c, f), r) for r in rendered))
    unexplained = sorted(f"{c}.{f}" for c, f in rendered if not any(matches(s, (c, f)) for s in source))
    return missing, unexplained


def render(app_dir, gradle_args):
    """Renders every preview into app/build/previews/. Returns the exit code."""
    rendered = app_dir / "app" / "build" / "previews"
    shutil.rmtree(rendered, ignore_errors=True)
    result = run_gradle(
        [str(app_dir / "gradlew"), "testDebugUnitTest", "--tests", "*AllPreviewsTest",
         "--init-script", str(SCREENSHOTS / "screenshots.init.gradle"),
         f"-Pscreenshots.sources={SCREENSHOTS / 'test'}", "-Ppreviews.allowEmpty=true", *gradle_args],
        cwd=app_dir,
    )
    if result.returncode != 0:
        return result.returncode
    rendered.mkdir(parents=True, exist_ok=True)
    failures = failed_previews(rendered)
    for line in failures:
        print(f"::error title=Preview could not be rendered::{line}")
    if failures:
        print(f"{len(failures)} preview(s) could not be rendered: a preview that does not render does not work in "
              f"Android Studio either. Fix it, or mock what it needs (docs/app-conventions.md).", file=sys.stderr)
        return 1
    # A preview the scanner never finds cannot fail to render, so the count is checked too: every @Preview of the source has its image and
    # every image comes from one (docs/previews.md#every-preview-must-render)
    missing, unexplained = preview_differences(source_previews(app_dir), rendered_previews(rendered))
    for name in missing:
        print(f"::error title=Preview not rendered::{name} has a @Preview but no image was rendered: is it the androidx.compose.ui.tooling.preview.Preview?")
    for name in unexplained:
        print(f"::error title=Preview not in the source::an image of {name} was rendered but no @Preview of the source of the app is that function")
    if missing or unexplained:
        print(f"{len(missing)} preview(s) of the source were not rendered and {len(unexplained)} rendered ones are not in it: the number of previews "
              f"rendered must be the number of @Preview functions of the source (docs/previews.md).", file=sys.stderr)
        return 1
    skipped = rendered / "skipped.txt"
    if skipped.exists():
        for line in skipped.read_text().splitlines():
            print(f"::notice title=Drawable not shown::{line}")
    if not list(rendered.glob("*.png")):
        # An app with no @Preview at all: nothing to render, and nothing to compare
        print("::notice::The app has no previews, so there is nothing to render.")
    return 0


def images_dir(app_dir):
    return app_dir / "app" / "build" / "previews"


def publish_main(repo, sha, app_dir):
    """Keeps the images of main as the assets of the pre-release `previews-main`; assets of removed previews go."""
    out = images_dir(app_dir)
    manifest = manifest_of(out, sha)
    if release_exists(repo, MAIN_TAG):
        gh("release", "edit", MAIN_TAG, "--repo", repo, "--notes", f"Previews of main at {sha}", "--prerelease")
    else:
        gh("release", "create", MAIN_TAG, "--repo", repo, "--prerelease", "--target", sha,
           "--title", "Previews of main", "--notes", f"Previews of main at {sha}")
    upload(repo, MAIN_TAG, out, manifest)
    for stale in asset_names(repo, MAIN_TAG) - {f"{n}.png" for n in manifest["previews"]} - {MANIFEST}:
        gh("release", "delete-asset", MAIN_TAG, stale, "--repo", repo, "--yes")
    return 0


def current_sha(repo, branch):
    result = gh("api", f"repos/{repo}/commits/{branch}", "--jq", ".sha", check=False)
    return result.stdout.strip() or None


def publish_pr(repo, pr, tag, sha, app_dir, base_branch):
    out = images_dir(app_dir)
    head = manifest_of(out, sha)
    upload(repo, tag, out, head)
    return 0


def refresh(repo, base_branch):
    """Redoes the comment of every open PR into [base_branch], against the main previews that were just published."""
    prs = json.loads(gh("api", "--paginate", f"repos/{repo}/pulls?state=open&base={base_branch}").stdout or "[]")
    releases = json.loads(gh("api", "--paginate", f"repos/{repo}/releases?per_page=100").stdout or "[]")
    for pr in prs:
        tags = [r for r in releases if is_build_tag(r["tag_name"], pr["head"]["ref"])]
        if not tags:
            continue
        latest = max(tags, key=lambda r: r["created_at"])["tag_name"]
        head = read_manifest(repo, latest)
        if head is None:
            continue
        print(f"Refreshing the description of PR #{pr['number']} ({latest})")
        pr_description.regenerate(repo, pr["number"], pr["head"]["ref"], pr["head"]["sha"])
        recheck(repo, pr)
    return 0


def recheck(repo, pr):
    """The rules of pr.json may have changed since the PR was last checked (`ci-workflows` moved while it was open), and writing the
    description again does not fail anything. So when its file is now wrong, the check of the PR runs again, by the new rules, and the PR is red."""
    branch, sha = pr["head"]["ref"], pr["head"]["sha"]
    problem = pr_description.problem_of(repo, branch, sha)
    if problem and pr_description.rerun_check(repo, sha):
        print(f"::warning title=PR description::The description of PR #{pr['number']} cannot be made ({problem}), so its check was run again and fails.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["render", "publish-main", "pr", "refresh"])
    parser.add_argument("--app", default=".")
    parser.add_argument("--repo")
    parser.add_argument("--pr")
    parser.add_argument("--tag")
    parser.add_argument("--sha")
    parser.add_argument("--base", default="main")
    args, gradle_args = parser.parse_known_args()
    app = Path(args.app).resolve()
    if args.command == "render":
        sys.exit(render(app, gradle_args))
    if args.command == "publish-main":
        sys.exit(publish_main(args.repo, args.sha, app))
    if args.command == "pr":
        sys.exit(publish_pr(args.repo, args.pr, args.tag, args.sha, app, args.base))
    sys.exit(refresh(args.repo, args.base))


if __name__ == "__main__":
    main()
