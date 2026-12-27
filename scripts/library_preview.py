#!/usr/bin/env python3
"""The guinea-pig app of the library pre-releases (library_prerelease.yml, docs/library-prereleases.md): a draft PR in the app of apps.json that has
`"libraryPreview": true` (Bar) tries each pre-release of a library PR, so that the app's own CI builds the APK without anybody asking.

    python3 scripts/library_preview.py update --pr 42 --title "Fix the log" --version 4.2.0-pr42.3
    python3 scripts/library_preview.py close  --pr 42
    python3 scripts/library_preview.py sweep                  closes the draft PRs whose library PR is no longer open

`update` and `close` use SYNC_TOKEN, the token that already writes to the apps (it is never widened), for the app, and GH_TOKEN for the
sticky comment of the library PR. The branch of PR N is `common-preview/pr-N`, in the app:
  - the first time it is made from the app's default branch with the catalog line and `PRs/<branch>/pr.json` (type ci, `"automerge": false` and
    `"libraryPreview": true`: an experiment that is never merged, which AppHub shows in a special way), and a draft PR is opened. The description of the PR is generated from that file, never written here;
  - after that a build only adds a commit that changes the `common =` line of `gradle/libs.versions.toml`, so the commits that a Claude session
    made on the branch to fix the app (.claude/skills/library-preview-fix) stay. Nothing is ever force-pushed.
"""

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bump_common import CATALOG, CATALOG_LINE, PREVIEW_BRANCH_PREFIX
from library_release import is_prerelease
from pr_description import path_of, write_ci_file
from sync_apps import api, git, library_preview_app, load_apps

MARKER = "<!-- library-preview -->"
APPHUB = "https://www.lukeneedham.com/applink/apphub/pr/{id}/{number}"
# What the guinea pig does not exercise: a green build of its draft PR says nothing about these (docs/library-prereleases.md)
NOT_EXERCISED = (
    "feedback notes and `ReportCurrentRoute`",
    "`common-uitest`, the UI test API (the guinea pig has no UI tests yet)",
    "the WebView pieces of the library (the guinea pig is not a WebView app)",
)


def branch_of(pr):
    return f"{PREVIEW_BRANCH_PREFIX}pr-{int(pr)}"


def pr_number_of(branch):
    """The library PR a preview branch belongs to, or None when [branch] is not one."""
    match = re.fullmatch(rf"{re.escape(PREVIEW_BRANCH_PREFIX)}pr-([0-9]+)", branch)
    return int(match.group(1)) if match else None


def set_catalog_version(text, version):
    """[text] of the version catalog with the `common =` line set to [version]; raises when it has no such line."""
    new, count = CATALOG_LINE.subn(rf"\g<1>{version}", text)
    if count != 1:
        raise RuntimeError(f"{CATALOG} has no single `common = \"x.y.z\"` line to change")
    return new


def title_of(pr, library_title):
    return f"Try the pre-release of ci-workflows PR #{int(pr)}: {library_title}"[:250]


def description_of(pr):
    return (
        f"**An experiment. Never merge this PR.** It tries the pre-release of the library `common` that CI builds from "
        f"[ci-workflows PR #{int(pr)}](https://github.com/LukeNeedham/ci-workflows/pull/{int(pr)}), so that the app builds with it before it is released. "
        "ci-workflows keeps the `common` version of this branch up to date on every push of that PR, and closes this PR when it is closed.\n\n"
        "Commits on this branch other than the version bump are fixes that the app needed for the new library: the migration template for the apps."
    )


def sticky_comment(pr, version, app, draft_number=None, build_failed=False):
    """The one comment on the library PR: the version, where it is tried and what that does not cover."""
    lines = [MARKER, f"### Pre-release `{version}`", ""]
    if draft_number is None:
        lines.append("Published. The draft PR of the guinea-pig app is not made yet.")
    else:
        hub = APPHUB.format(id=app["id"], number=draft_number)
        lines += [
            f"[`common` and `common-uitest` {version}](https://lukeneedham.github.io/ci-workflows/maven/com/lukeneedham/common/{version}/) "
            f"are published, and the draft PR [{app['repo']}#{draft_number}](https://github.com/{app['repo']}/pull/{draft_number}) builds {app['name']} with them.",
            "",
            f"📦 [Open in AppHub]({hub}): the APK, the previews and the demos of that build.",
        ]
    lines += [
        "",
        f"**{app['name']} does not exercise:** " + "; ".join(NOT_EXERCISED) + ". A green build is not a proof for those.",
        "",
        "A red build of the draft PR means the app has to adapt to the change: a Claude session on this PR can fix it (`.claude/skills/library-preview-fix`), and that diff is the migration template for the apps. "
        "`android / common-version` is red on the draft PR by design: it stops a pre-release from ever being merged.",
    ]
    return "\n".join(lines)


def put_sticky(call, library_repo, pr, body):
    """Creates the sticky comment of the library PR, or edits it when it is there. [call] is `(method, path, body=None)`."""
    for comment in call("GET", f"/repos/{library_repo}/issues/{int(pr)}/comments?per_page=100") or []:
        if MARKER in (comment.get("body") or ""):
            call("PATCH", f"/repos/{library_repo}/issues/comments/{comment['id']}", {"body": body})
            return
    call("POST", f"/repos/{library_repo}/issues/{int(pr)}/comments", {"body": body})


def find_draft(call, repo, branch):
    """The newest PR (any state) of [branch] in [repo], or None."""
    owner = repo.split("/")[0]
    found = call("GET", f"/repos/{repo}/pulls?state=all&head={owner}:{branch}&per_page=10") or []
    return found[0] if found else None


def branch_exists(call, repo, branch):
    try:
        call("GET", f"/repos/{repo}/git/ref/heads/{branch}")
        return True
    except RuntimeError as e:
        if " 404" in str(e):
            return False
        raise


def push_with_rebase(checkout, branch, token, attempts=3):
    """Pushes without ever forcing: when a session pushed a fix meanwhile, its commits are rebased under ours and the push is tried again."""
    for attempt in range(attempts):
        try:
            git(checkout, "push", "--quiet", "origin", f"HEAD:refs/heads/{branch}", token=token)
            return
        except RuntimeError:
            if attempt == attempts - 1:
                raise
            git(checkout, "pull", "--quiet", "--rebase", "origin", branch, token=token)


def mark_library_preview(checkout, branch):
    """Makes sure that `PRs/<branch>/pr.json` of the checkout says `"libraryPreview": true`, and nothing else changes in it. A file that is not there or is no JSON is left to the `description` job."""
    path = Path(checkout) / path_of(branch)
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return
    if isinstance(data, dict) and data.get("libraryPreview") is not True:
        data["libraryPreview"] = True
        data["automerge"] = False
        path.write_text(json.dumps(data, indent=2) + "\n")


def update_branch(app, pr, version, token, work, call):
    """Makes or advances the branch of PR [pr] in the app. Returns the default branch of the app."""
    repo, branch = app["repo"], branch_of(pr)
    base = os.environ.get("SYNC_GIT_BASE", "https://github.com")
    default = call("GET", f"/repos/{repo}")["default_branch"]
    exists = branch_exists(call, repo, branch)
    checkout = Path(work) / repo.replace("/", "_")
    args = ["--branch", branch] if exists else ["--branch", default]
    git(work, "clone", "--quiet", "--depth", "1", *args, f"{base}/{repo}.git", str(checkout), token=token)
    catalog = checkout / CATALOG
    old = catalog.read_text()
    new = set_catalog_version(old, version)
    if exists:
        mark_library_preview(checkout, branch)  # a branch made before the field existed gets it
    else:
        git(checkout, "checkout", "--quiet", "-b", branch)
        write_ci_file(checkout, branch, description_of(pr), automerge=False, library_preview=True)
    if new != old:
        catalog.write_text(new)
    git(checkout, "add", "-A")
    if git(checkout, "status", "--porcelain").strip():
        git(checkout, "commit", "--quiet", "-m", f"Try common {version}")
        push_with_rebase(checkout, branch, token)
    return default


def update(app, pr, library_title, version, token, library_repo, library_token, work):
    """Brings the draft PR of the app to [version] (making it when needed) and says so in the sticky comment of the library PR."""
    call = lambda method, path, body=None: api(token, method, path, body)  # noqa: E731
    on_library = lambda method, path, body=None: api(library_token, method, path, body)  # noqa: E731
    repo, branch = app["repo"], branch_of(pr)
    default = update_branch(app, pr, version, token, work, call)
    title = title_of(pr, library_title)
    draft = find_draft(call, repo, branch)
    if draft is None:
        draft = call("POST", f"/repos/{repo}/pulls", {"title": title, "head": branch, "base": default, "draft": True, "body": description_of(pr)})
    else:
        change = {"title": title}
        if draft["state"] != "open":  # the library PR was reopened
            change["state"] = "open"
        call("PATCH", f"/repos/{repo}/pulls/{draft['number']}", change)
    put_sticky(on_library, library_repo, pr, sticky_comment(pr, version, app, draft["number"]))
    return f"{repo}: {branch} is on common {version}, draft PR #{draft['number']}"


def close(app, pr, token, library_repo=None, library_token=None):
    """Closes the draft PR of library PR [pr] and deletes its branch. Safe to run when there is nothing to close."""
    call = lambda method, path, body=None: api(token, method, path, body)  # noqa: E731
    repo, branch = app["repo"], branch_of(pr)
    draft = find_draft(call, repo, branch)
    lines = []
    if draft and draft["state"] == "open":
        call("PATCH", f"/repos/{repo}/pulls/{draft['number']}", {"state": "closed"})
        lines.append(f"closed {repo}#{draft['number']}")
    if branch_exists(call, repo, branch):
        call("DELETE", f"/repos/{repo}/git/refs/heads/{branch}")
        lines.append(f"deleted {branch}")
    if library_repo and library_token and draft:
        on_library = lambda method, path, body=None: api(library_token, method, path, body)  # noqa: E731
        put_sticky(on_library, library_repo, pr, f"{MARKER}\n### Pre-release of this PR\n\nThis PR is closed: its draft PR in {repo} is closed and its pre-releases are deleted.")
    return f"{repo}: " + ("; ".join(lines) or "nothing to close")


def stale_branches(call, repo, open_library_prs):
    """The preview branches of [repo] whose library PR is not in [open_library_prs]."""
    stale = []
    page = 1
    while True:
        refs = call("GET", f"/repos/{repo}/git/matching-refs/heads/{PREVIEW_BRANCH_PREFIX}pr-?per_page=100&page={page}") or []
        for ref in refs:
            number = pr_number_of(ref["ref"].removeprefix("refs/heads/"))
            if number is not None and number not in open_library_prs:
                stale.append(number)
        if len(refs) < 100:
            return sorted(set(stale))
        page += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    up = commands.add_parser("update")
    up.add_argument("--pr", type=int, required=True)
    up.add_argument("--title", required=True)
    up.add_argument("--version", required=True)
    commands.add_parser("close").add_argument("--pr", type=int, required=True)
    commands.add_parser("sweep")
    a = parser.parse_args()
    token = os.environ.get("SYNC_TOKEN")
    if not token:
        print("::error::The secret SYNC_TOKEN is not set. See docs/sync.md.")
        sys.exit(1)
    print(f"::add-mask::{token}")
    library_token = os.environ.get("GH_TOKEN", "")
    library_repo = os.environ.get("GITHUB_REPOSITORY", "LukeNeedham/ci-workflows")
    app = library_preview_app(load_apps())
    work = tempfile.mkdtemp(prefix="library_preview_")
    try:
        if a.command == "update":
            if not is_prerelease(a.version):
                sys.exit(f"{a.version} is not a pre-release version")
            print(update(app, a.pr, a.title, a.version, token, library_repo, library_token, work))
        elif a.command == "close":
            print(close(app, a.pr, token, library_repo, library_token))
        else:
            from library_release import open_prs
            call = lambda method, path, body=None: api(token, method, path, body)  # noqa: E731
            for number in stale_branches(call, app["repo"], open_prs(library_repo)):
                print(close(app, number, token))
    except RuntimeError as e:
        print(f"::error::{e}")
        sys.exit(1)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
