#!/usr/bin/env python3
"""Builds the description of a pull request from `PRs/<branch>/pr.json` of the app, and the state of the CI.

The description is generated and nobody edits it by hand: the PR's own text and its Claude Code session link are in the file
`PRs/<branch>/pr.json` of the PR branch (the branch name is the directory, so `claude/fix` is `PRs/claude/fix/pr.json`):

    {"type": "llm", "session": "https://claude.ai/code/session_...", "description": "What this PR does.", "testing": ["Open ...", "Tap ..."]}

Everything else is made here: the AppHub link (from the app's AppHub id and the PR number), the build (from the checks and releases of
GitHub: state, commit, run and the APK link, which follows from the release tag of the run), the changed previews and the README
screenshots (and for a website, with --web, its preview from the deployments of Vercel). **The description that is there is never an
input**: it is made again, whole, from these sources, by whoever writes it, so it is the same each time. A file that is missing, is not
JSON or lacks a field does not stop the build: the description then says what is wrong, in place of the text, and `check` (a job of
its own) fails so that it is seen.

    python3 pr_description.py update --repo R --pr N --branch B --sha SHA --app-id ID [--web]
    python3 pr_description.py update --repo R --pr N --branch B --sha SHA        (no --app-id: ci-workflows itself, which is no app)
    python3 pr_description.py check  --repo R --branch B --sha SHA        fails when the file is missing or wrong

Uses GH_TOKEN. `update` reads the file from the commit SHA, so the description is always that of the pushed code.
"""

import argparse
import base64
import json
import re
import random
import subprocess
import sys
import time as clock
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pr_releases import is_build_tag, release_tag

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from checks.pr_json import GENERATED_LINE, SESSION_LINK, TYPES, foreign_problem, parse_file, path_of, strip_generated_line  # noqa: F401

# Each generated section of the description sits between two markers, which AppHub and the scripts find it by
BUILD_START, BUILD_END = "<!-- build -->", "<!-- /build -->"
PREVIEWS_START, PREVIEWS_END = "<!-- previews-diff -->", "<!-- /previews-diff -->"
SHOTS_START, SHOTS_END = "<!-- screenshots -->", "<!-- /screenshots -->"
WEB_START, WEB_END = "<!-- web-preview-link -->", "<!-- /web-preview-link -->"
# What AppHub reads is between markers or in a hidden `<!-- name: JSON -->` of its own, never scraped from the text a person reads
APPHUB_START, APPHUB_END = "<!-- apphub-link -->", "<!-- /apphub-link -->"
TEXT_START, TEXT_END = "<!-- description -->", "<!-- /description -->"
SESSION_START, SESSION_END = "<!-- session -->", "<!-- /session -->"
TESTING_START, TESTING_END = "<!-- testing -->", "<!-- /testing -->"
PROBLEM_START, PROBLEM_END = "<!-- problem -->", "<!-- /problem -->"
# The demo videos of the UI tests (docs/ui-tests.md), published by CI on the `demos` branch of the app
DEMOS_START, DEMOS_END = "<!-- demos -->", "<!-- /demos -->"
DEMOS_BRANCH = "demos"


TYPE_START, TYPE_END = "<!-- pr-type -->", "<!-- /pr-type -->"
# The PR tries a pre-release of the library and is never merged (`libraryPreview` of the file). The block is only a banner for people: AppHub reads the
# field from the pr.json of the branch, as it does `automerge`, never from here
LIBRARY_PREVIEW_START, LIBRARY_PREVIEW_END = "<!-- library-preview -->", "<!-- /library-preview -->"


def write_ci_file(checkout, branch, description, automerge=True, library_preview=False):
    """Writes the file of a PR of CI itself (`type` ci, which the `automerge` job merges) into the checkout [checkout] of an app, and
    returns its path there. [automerge] is false for a PR that must never be merged (the draft PRs of library pre-releases)."""
    path = Path(checkout) / path_of(branch)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"type": "ci", "automerge": automerge, "description": description.strip()}
    if library_preview:
        data["libraryPreview"] = True
    path.write_text(json.dumps(data, indent=2) + "\n")
    return path_of(branch)


def data_comment(name, value):
    """A hidden `<!-- name: JSON -->` line. A `>` is escaped so that the JSON cannot end the comment."""
    return f"<!-- {name}: {json.dumps(value, separators=(',', ':')).replace('>', '\\u003e')} -->"


def extract_block(body, start, end):
    """The block of [body] from the marker [start] to the marker [end], both included; None when it has none."""
    if not body or start not in body or end not in body:
        return None
    first = body.index(start)
    last = body.index(end, first) + len(end) if end in body[first:] else -1
    return body[first:last] if last > first else None


def replace_block(body, start, end, new):
    """[body] with its block [start]..[end] replaced by [new]; [new] is appended when there is no such block."""
    old = extract_block(body, start, end)
    if old is None:
        return (body.rstrip() + "\n\n" if body and body.strip() else "") + new.strip() + "\n"
    return body.replace(old, new.strip(), 1)


def build_section(state, sha, repo, run_url=None, run_number=None, time=None, apk_url=None, old_apk=None):
    """The block about the build. [state] is building, succeeded, failed or cancelled."""
    title = {"building": "⏳ Build in progress", "succeeded": "✅ Build succeeded", "failed": "❌ Build failed",
             "cancelled": "🚫 Build cancelled"}[state]
    lines = [BUILD_START, f"### {title}", ""]
    if state == "succeeded" and apk_url:
        lines.append(f"- **APK:** 📦 [Download]({apk_url})")
    lines.append(f"- **Commit:** [`{sha[:7]}`](https://github.com/{repo}/commit/{sha})")
    if time:
        lines.append(f"- **{'Built' if state == 'succeeded' else 'Started'}:** {time}")
    if run_url:
        lines.append(f"- **Run:** [#{run_number}]({run_url})" if run_number else f"- **Run:** {run_url}")
    if state != "succeeded" and old_apk:
        lines.append(f"- **Previous APK:** [download]({old_apk}) ⚠️ stale, does not include this commit")
    lines.append(data_comment("build-data", {
        "state": state, "commit": sha, "apk": apk_url if state == "succeeded" else None, "run": run_url or None,
        "time": time or None, "previousApk": old_apk if state != "succeeded" and old_apk else None,
    }))
    lines.append(BUILD_END)
    return "\n".join(lines)


def render(repo, pr, app_id, data, problem, build, previews=None, screenshots=None, website=None, demos=None):
    """The whole description. Either [data] or [problem] is set; [build], [previews], [demos], [screenshots] and [website] are
    markdown blocks (with their markers) or None."""
    parts = []
    if app_id:
        link = f"📦 [Open in AppHub](https://www.lukeneedham.com/applink/apphub/pr/{app_id}/{pr})"
        parts.append(f"{APPHUB_START}\n{link}\n{APPHUB_END}")
    if problem:
        parts.append(f"{PROBLEM_START}\n## ⚠️ This description cannot be made\n\n{problem}\n\n"
                     f"The file is read again on every push.\n{PROBLEM_END}")
    else:
        parts.append(f"{TEXT_START}\n{data['description']}\n{TEXT_END}")
        if data.get("testing"):
            steps = "\n".join(f"{number}. {step}" for number, step in enumerate(data["testing"], 1))
            parts.append(f"{TESTING_START}\n### 🧪 How to test\n\n{steps}\n\n{data_comment('testing-data', data['testing'])}\n{TESTING_END}")
        if data.get("session"):
            parts.append(f"{SESSION_START}\n{data['session']}\n{SESSION_END}")
        parts.append(f"{TYPE_START}\n{data['type']}\n{TYPE_END}")
        if data.get("libraryPreview"):
            parts.append(f"{LIBRARY_PREVIEW_START}\n🧪 **A pre-release of the library: an experiment that is never merged.**\n{LIBRARY_PREVIEW_END}")
    for section in (build, website, previews, demos, screenshots):
        if section:
            parts.append(section.strip())
    return "\n\n".join(parts) + "\n"


def markdown_text(text):
    """[text] as plain text inside a markdown link label: one line, with what markdown or HTML would read as syntax escaped."""
    one_line = " ".join(str(text).split())
    return re.sub(r"([\\\[\]<>`*_|])", r"\\\1", one_line)


def clip_url(repo, pr, file):
    """The public URL of a clip (or of its timeline) of the manifest of PR [pr]: `file` is relative to the manifest, which is `demos/<pr>/manifest.json`."""
    return f"https://github.com/{repo}/raw/{DEMOS_BRANCH}/demos/{pr}/{urllib.parse.quote(file)}"


def valid_clip(clip):
    seconds = clip.get("durationSec") if isinstance(clip, dict) else None
    return (isinstance(clip, dict) and all(isinstance(clip.get(k), str) and clip[k] for k in ("test", "demo", "file"))
            and isinstance(seconds, (int, float)) and not isinstance(seconds, bool))


def demos_section(repo, pr, sha, manifest):
    """The block about the demo videos of the PR, from the manifest CI published (`manifest.json` of the `demos` branch): one link per
    clip, and a hidden `demos-data` line for AppHub. None when the manifest holds no clip of this PR. It says which commit was recorded,
    and that the videos may be out of date when that is not the head of the PR."""
    if not isinstance(manifest, dict) or manifest.get("version") != 1 or str(manifest.get("pr")) != str(pr):
        return None
    clips = [c for c in manifest.get("clips") or [] if valid_clip(c)]
    commit = manifest.get("commit")
    if not clips or not isinstance(commit, str) or not commit:
        return None
    lines = [DEMOS_START, "### 🎬 Demos", "",
             f"Recordings of the code of the PR at [`{commit[:7]}`](https://github.com/{repo}/commit/{commit})."]
    if sha and commit != sha:
        lines.append(f"⚠️ The head of the PR is now [`{sha[:7]}`](https://github.com/{repo}/commit/{sha}): the videos may be out of date.")
    lines.append("")
    data = []
    for clip in clips:
        url = clip_url(repo, pr, clip["file"])
        lines.append(f"- 🎬 [{markdown_text(clip['test'])}: {markdown_text(clip['demo'])}]({url}) ({round(clip['durationSec'])} s)")
        item = {"test": clip["test"], "demo": clip["demo"], "url": url, "durationSec": clip["durationSec"]}
        if isinstance(clip.get("timeline"), str) and clip["timeline"]:  # a manifest of before the timelines has none: the clip is then plain video
            item["timeline"] = clip_url(repo, pr, clip["timeline"])
        data.append(item)
    lines += ["", data_comment("demos-data", {"version": 1, "pr": int(pr), "commit": commit, "clips": data}), DEMOS_END]
    return "\n".join(lines)


def read_demos_manifest(repo, pr, get=None):
    """The manifest of the demos of PR [pr] as JSON, from the `demos` branch of the app; None when there is none (no such branch, folder or
    file, or it is not JSON): a PR without demos is the usual case and no error."""
    get = get or api
    try:
        answer = get(f"/repos/{repo}/contents/demos/{pr}/manifest.json?ref={DEMOS_BRANCH}")
        return json.loads(base64.b64decode(answer["content"]).decode())
    except Exception:  # noqa: BLE001 - a missing branch is a 404, and any other answer is not the PR's to fix
        return None


def demos_block(repo, pr, sha, get=None):
    return demos_section(repo, pr, sha, read_demos_manifest(repo, pr, get))


def screenshots_section(repo, sha, names):
    """The README screenshots as images, [names] being the files of docs/screenshots on the commit."""
    images = [n for n in sorted(names) if n.lower().endswith(".png")]
    if not images:
        return None
    lines = [SHOTS_START, "### 📱 Screenshots", ""]
    lines += [f"<img src=\"https://github.com/{repo}/raw/{sha}/docs/screenshots/{n}\" width=\"160\" alt=\"{n}\">" for n in images]
    lines.append(SHOTS_END)
    return "\n".join(lines)


def icon_url(repo, sha):
    return f"https://github.com/{repo}/raw/{sha}/app-icon.png"


def icon_change(repo, sha, base_branch="main"):
    """How app-icon.png of the PR at [sha] differs from the one of [base_branch]: `{"kind": "new" | "modified", "before": url or None,
    "after": url}`, or None when it is the same (or the PR has none). The images are those of the two commits."""
    def blob(ref):
        result = gh("api", f"repos/{repo}/contents/app-icon.png?ref={ref}", "--jq", ".sha")
        return result.stdout.strip() if result.returncode == 0 and result.stdout.strip() else None

    after = blob(sha)
    if after is None:
        return None
    base = gh("api", f"repos/{repo}/commits/{base_branch}", "--jq", ".sha")
    base_sha = base.stdout.strip() if base.returncode == 0 else ""
    before = blob(base_sha) if base_sha else None
    if before == after:
        return None
    return {"kind": "modified" if before else "new", "before": icon_url(repo, base_sha) if before else None, "after": icon_url(repo, sha)}


ICON_NAME = "App icon"
PREVIEWS_DATA = re.compile(r"<!-- previews-data: (.*?) -->")


def with_icon(previews, change):
    """The `previews-diff` block [previews] (None when the build has none) with the icon change [change] among its changes, the first one:
    in the text, and in the `previews-data` AppHub reads, so that AppHub shows it in the same component as a changed preview. [change] None
    leaves the block as it is."""
    if not change:
        return previews
    if previews is None:
        previews = f"{PREVIEWS_START}\n## 🖼️ Preview changes\n{PREVIEWS_END}"
    images = " ".join(f'<img src="{url}" width="96" alt="{ICON_NAME}">' for url in (change["before"], change["after"]) if url)
    caption = ICON_NAME + (" (main → this PR)" if change["before"] else "")
    entry = {"name": ICON_NAME, "kind": change["kind"], "before": change["before"], "after": change["after"]}
    found = PREVIEWS_DATA.search(previews)
    entries = json.loads(found.group(1)) if found else []
    data = data_comment("previews-data", [entry] + entries)
    visible = f"### {ICON_NAME}\n\n**{caption}**\n\n{images}\n"
    if found:
        return previews[:found.start()] + visible + "\n" + data + previews[found.end():]
    return previews.replace(PREVIEWS_END, visible + "\n" + data + "\n" + PREVIEWS_END)


def website_section(text):
    """The preview of a website (the text web_preview.py writes), as a block of the description."""
    return f"{WEB_START}\n{text.strip()}\n{WEB_END}"


def gh(*args):
    return subprocess.run(["gh", *args], capture_output=True, text=True)


def read_file(repo, branch, sha):
    result = gh("api", f"repos/{repo}/contents/{path_of(branch)}?ref={sha}", "--jq", ".content")
    if result.returncode != 0:
        return None
    try:
        return base64.b64decode(result.stdout).decode()
    except ValueError:
        return ""


def read_body(repo, pr):
    """The description of the PR as it is now; None when GitHub could not be asked."""
    result = gh("api", f"repos/{repo}/pulls/{pr}", "--jq", ".body // \"\"")
    if result.returncode != 0:
        return None
    # `gh --jq` ends what it prints with a line break that is not part of the body
    return result.stdout[:-1] if result.stdout.endswith("\n") else result.stdout


def modify(repo, pr, change, attempts=5):
    """Writes the description [change] makes from the one that is there, and checks it is what the PR holds afterwards.
    Several jobs write the description and each writes the whole text, so a write that lands between the read and the
    write of another is lost: whoever sees its own write replaced reads again and redoes it on top of the newer one."""
    for attempt in range(attempts):
        body = read_body(repo, pr)
        if body is None:
            return 1
        new = change(body)
        if new == body or (write_body(repo, pr, new) == 0 and read_body(repo, pr) == new):
            return 0
        clock.sleep(random.uniform(1, 3))
    print(f"::warning title=PR description::Another job kept replacing the description of #{pr}, so it may be out of date.")
    return 1


def write_body(repo, pr, body):
    result = gh("api", "-X", "PATCH", f"repos/{repo}/pulls/{pr}", "-f", f"body={body}")
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
        return 1
    return 0


def read_screenshots(repo, sha):
    result = gh("api", f"repos/{repo}/contents/docs/screenshots?ref={sha}", "--jq", ".[].name")
    return result.stdout.split() if result.returncode == 0 else []


def api(path):
    """GitHub's answer for [path] as JSON. The data read here (checks, runs, releases) is public: when the token of the job is
    not allowed to read it, it is asked for without the token."""
    result = gh("api", path)
    if result.returncode == 0:
        return json.loads(result.stdout)
    request = urllib.request.Request(f"https://api.github.com{path}", headers={"Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def utc(text):
    """An ISO time of GitHub ("2026-12-18T09:14:45Z") as the time shown in the description."""
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").strftime("%d/%m/%Y %H:%M:%S UTC") if text else None


STATES = {"success": "succeeded", "failure": "failed", "timed_out": "failed", "startup_failure": "failed", "cancelled": "cancelled"}


def newest_build_check(check_runs):
    """The newest check run of the build job (`<caller job> / build / build`) among [check_runs], or None."""
    runs = [r for r in check_runs if r["name"].endswith("build / build")]
    return max(runs, key=lambda r: r.get("started_at") or "") if runs else None


def build_of(repo, pr, branch, head, get=None):
    """The build of the PR, from GitHub's own records of the checks of its commits and the releases (never from the description):
    the newest commit that was built, with its state, run and APK. None when no commit of the PR was built."""
    get = get or api
    try:
        commits = [c["sha"] for c in get(f"/repos/{repo}/pulls/{pr}/commits?per_page=100")]
    except Exception:  # noqa: BLE001 - the answer of GitHub is not the PR's to fix
        commits = []
    for sha in [head] + [c for c in reversed(commits) if c != head][:9]:
        try:
            check = newest_build_check(get(f"/repos/{repo}/commits/{sha}/check-runs?per_page=100")["check_runs"])
        except Exception:  # noqa: BLE001
            check = None
        if check is None or check["conclusion"] in ("skipped", "neutral"):
            continue
        else:
            state = STATES.get(check["conclusion"], "building") if check["status"] == "completed" else "building"
        return finish_build(repo, branch, sha, state, check, get)
    return None


def finish_build(repo, branch, sha, state, check, get):
    run_url = check["html_url"] if check else None
    match = re.search(r"/actions/runs/([0-9]+)", run_url or "")
    run_number = tag = apk_url = None
    if match:
        try:
            run = get(f"/repos/{repo}/actions/runs/{match.group(1)}")
            run_number, tag = run["run_number"], release_tag(branch, run["run_number"], run["run_attempt"])
        except Exception:  # noqa: BLE001
            pass
        run_url = f"https://github.com/{repo}/actions/runs/{match.group(1)}"
    old_apk = None
    try:
        releases = get(f"/repos/{repo}/releases?per_page=100")
    except Exception:  # noqa: BLE001
        releases = []

    def apk_of(release):
        return next((a["browser_download_url"] for a in release["assets"] if a["name"].endswith(".apk")), None)

    # The release of the run is made while the build job is still going (the previews and the screenshots come after the APK), so its
    # APK is a source of its own: a build whose check has not ended, but whose APK is out, has succeeded as far as AppHub is concerned
    released = next((r for r in releases if r["tag_name"] == tag and apk_of(r)), None)
    if state == "building" and released:
        state = "succeeded"
        check = {**(check or {}), "completed_at": released["created_at"]}
    if state == "succeeded":
        apk_url = apk_of(released) if released else None
    else:
        older = [r for r in releases if is_build_tag(r["tag_name"], branch) and r["tag_name"] != tag and apk_of(r)]
        old_apk = apk_of(max(older, key=lambda r: r["created_at"])) if older else None
    time = utc((check or {}).get("completed_at") if state == "succeeded" else (check or {}).get("started_at"))
    return {"state": state, "sha": sha, "run_url": run_url, "run_number": run_number, "time": time, "tag": tag,
            "apk_url": apk_url, "old_apk": old_apk}


def previews_block(repo, tag, base_branch="main"):
    """The comparison of the previews of the build release [tag] with main's, or None when that build rendered none."""
    import previews
    head = previews.read_manifest(repo, tag) if tag else None
    if head is None:
        return None
    text = previews.comment_body(repo, tag, head, previews.read_manifest(repo, previews.MAIN_TAG),
                                 main_sha_now=previews.current_sha(repo, base_branch))
    return text.strip() + "\n" + PREVIEWS_END


def website_block(repo, sha):
    """The preview of a website, from the deployments Vercel reported for [sha] (what there is now: it does not wait)."""
    import web_preview
    try:
        url, state = web_preview.find(repo, sha, 0)
        text = (web_preview.comment_body(url, sha, web_preview.is_public(url)) if url
                else web_preview.waiting_body(sha, state))
    except Exception as e:  # noqa: BLE001
        text = web_preview.waiting_body(sha, f"unknown ({e})")
    return website_section(text)


def description_of(args, get=None):
    """The whole description, made from the file, the checks, the releases, the deployments and the commit: nothing of the
    description that is there now is used, so it is the same whoever writes it and whenever."""
    data, problem = parse_file(read_file(args.repo, args.branch, args.sha), args.branch)
    build = previews = website = demos = None
    if args.web:
        website = website_block(args.repo, args.sha)
    elif args.app_id:
        info = build_of(args.repo, args.pr, args.branch, args.sha, get)
        if info:
            build = build_section(info["state"], info["sha"], args.repo, info["run_url"], info["run_number"], info["time"],
                                  info["apk_url"], info["old_apk"])
            previews = previews_block(args.repo, info["tag"])
        previews = with_icon(previews, icon_change(args.repo, args.sha))
        demos = demos_block(args.repo, args.pr, args.sha, get)
    return render(args.repo, args.pr, args.app_id, data, problem, build, previews=previews, website=website, demos=demos,
                  screenshots=(screenshots_section(args.repo, args.sha, read_screenshots(args.repo, args.sha))
                               if args.app_id else None)), problem


def update(args):
    """Writes the description. A file with a problem does not fail this (the build goes on): `check` does."""
    problems = []

    def change(_body):
        body, problem = description_of(args)
        problems[:] = [problem]
        return body

    if modify(args.repo, args.pr, change):
        return 1
    if problems and problems[0]:
        print(f"::warning title=PR description::{problems[0]}")
    return 0


def regenerate(repo, pr, branch, sha):
    """Writes the description of the PR again, for a change of what it is made from (the previews of main moved)."""
    from app_id import app_id
    args = argparse.Namespace(repo=repo, pr=str(pr), branch=branch, sha=sha, app_id=app_id(repo), web=False)
    return update(args)


def problem_of(repo, branch, sha):
    """What is wrong with the pr.json of the PR at [sha] (None when it is fine), as `check` would say it, without the files of other PRs."""
    return parse_file(read_file(repo, branch, sha), branch)[1]


def rerun_check(repo, sha):
    """Runs the `description` job of the PR run at [sha] again, so that its check fails with the problem, now, by the rules that are in force.
    Nothing else of the run is repeated. A job that has already failed, or a run still going, is left alone: the first is red already, and the second
    will check by the same rules. Returns whether a job was started."""
    runs = json.loads(gh("api", f"repos/{repo}/actions/runs?head_sha={sha}&event=pull_request&per_page=20", "--jq", "[.workflow_runs[] | {id, status}]").stdout or "[]")
    if not runs or runs[0]["status"] != "completed":
        return False
    jobs = json.loads(gh("api", f"repos/{repo}/actions/runs/{runs[0]['id']}/jobs?per_page=100", "--jq", "[.jobs[] | {id, name, conclusion}]").stdout or "[]")
    for job in jobs:
        if job["name"].split(" / ")[-1] == "description" and job["conclusion"] == "success":
            return gh("api", "-X", "POST", f"repos/{repo}/actions/jobs/{job['id']}/rerun").returncode == 0
    return False


def changed_files(repo, pr):
    """The paths a PR changes (a renamed file with both of its names), or None when GitHub could not be asked."""
    result = gh("api", f"repos/{repo}/pulls/{pr}/files?per_page=100", "--paginate", "--jq", ".[] | .filename, (.previous_filename // empty)")
    return result.stdout.split() if result.returncode == 0 else None


def check(args):
    """Fails, with an error annotation, when the file of the PR is missing or wrong, or when the PR changes the file of another PR,
    so that whoever watches CI sees it."""
    _, problem = parse_file(read_file(args.repo, args.branch, args.sha), args.branch)
    if not problem and getattr(args, "pr", None):
        changed = changed_files(args.repo, args.pr)
        if changed is None:
            print("::warning title=PR description::Could not list the files of the PR, so the other files of PRs/ were not checked.")
        else:
            problem = foreign_problem(changed, args.branch)
    if problem:
        print(f"::error title=PR description cannot be made::{problem}")
        return 1
    print(f"{path_of(args.branch)} is fine.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["update", "check"])
    for name in ("repo", "pr", "branch", "sha", "app-id"):
        parser.add_argument(f"--{name}")
    parser.add_argument("--web", action="store_true", help="a website: its preview in place of the build")
    args = parser.parse_args()
    return check(args) if args.command == "check" else update(args)


if __name__ == "__main__":
    sys.exit(main())
