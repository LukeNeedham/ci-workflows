#!/usr/bin/env python3
"""Builds the description of a pull request from `PRs/<branch>/pr.json` of the app, and the state of the CI.

The description is generated and nobody edits it by hand: the PR's own text and its Claude Code session link are in the file
`PRs/<branch>/pr.json` of the PR branch (the branch name is the directory, so `claude/fix` is `PRs/claude/fix/pr.json`):

    {"session": "https://claude.ai/code/session_...", "description": "What this PR does."}

Everything else is made here: the AppHub link (from the app's AppHub id and the PR number), the build (state, commit, run and
the APK link, which follows from the release tag of the run), the changed previews and the README screenshots (and for a
website its preview, with --web-file). A file that is missing, is not JSON or lacks a field does not stop the build: the description
then says what is wrong, in place of the text, and `check` (a job of its own) fails so that it is seen.

    python3 pr_description.py update --repo R --pr N --branch B --sha SHA --app-id ID --state building|succeeded|failed|cancelled|none (none keeps the build, website and previews)
                                     [--run-url URL --run-number N --time T --tag TAG --apk-name NAME --old-apk URL --web-file FILE]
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

SESSION_LINK = re.compile(r"https://claude\.ai/code/session_[A-Za-z0-9_-]+")
# Each generated section of the description sits between two markers, which AppHub and the scripts find it by
BUILD_START, BUILD_END = "<!-- build -->", "<!-- /build -->"
PREVIEWS_START, PREVIEWS_END = "<!-- previews-diff -->", "<!-- /previews-diff -->"
SHOTS_START, SHOTS_END = "<!-- screenshots -->", "<!-- /screenshots -->"
WEB_START, WEB_END = "<!-- web-preview-link -->", "<!-- /web-preview-link -->"
FIELDS = ("session", "description")
# What AppHub reads is between markers or in a hidden `<!-- name: JSON -->` of its own, never scraped from the text a person reads
APPHUB_START, APPHUB_END = "<!-- apphub-link -->", "<!-- /apphub-link -->"
TEXT_START, TEXT_END = "<!-- description -->", "<!-- /description -->"
SESSION_START, SESSION_END = "<!-- session -->", "<!-- /session -->"
PROBLEM_START, PROBLEM_END = "<!-- problem -->", "<!-- /problem -->"


def path_of(branch):
    return f"PRs/{branch}/pr.json"


def parse_file(text, branch):
    """The content of the file as a dict, or the problem as a string, when [text] (None if the file is missing) is no good."""
    path = path_of(branch)
    if text is None:
        return None, f"`{path}` is missing. Add it to this branch with the `session` link and the `description` of the PR."
    try:
        data = json.loads(text)
    except ValueError as e:
        return None, f"`{path}` is not valid JSON: {e}."
    if not isinstance(data, dict):
        return None, f"`{path}` must hold a JSON object with the fields {', '.join(f'`{f}`' for f in FIELDS)}."
    for field in FIELDS:
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            return None, f"`{path}` has no `{field}` (a non-empty string is required)."
    if not SESSION_LINK.fullmatch(data["session"].strip()):
        return None, f"The `session` of `{path}` is not a https://claude.ai/code/session_... link."
    return {"session": data["session"].strip(), "description": data["description"].strip()}, None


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


def render(repo, pr, app_id, data, problem, build, previews=None, screenshots=None, website=None):
    """The whole description. Either [data] or [problem] is set; [build], [previews], [screenshots] and [website] are
    markdown blocks (with their markers) or None."""
    link = f"📦 [Open in AppHub](https://www.lukeneedham.com/apphub/pr/{app_id}/{pr})"
    parts = [f"{APPHUB_START}\n{link}\n{APPHUB_END}"]
    if problem:
        parts.append(f"{PROBLEM_START}\n## ⚠️ This description cannot be made\n\n{problem}\n\n"
                     f"The file is read again on every push.\n{PROBLEM_END}")
    else:
        parts += [f"{TEXT_START}\n{data['description']}\n{TEXT_END}",
                  f"🤖 Generated with [Claude Code](https://claude.com/claude-code)\n\n"
                  f"{SESSION_START}\n{data['session']}\n{SESSION_END}"]
    for section in (build, website, previews, screenshots):
        if section:
            parts.append(section.strip())
    return "\n\n".join(parts) + "\n"


def screenshots_section(repo, sha, names):
    """The README screenshots as images, [names] being the files of docs/screenshots on the commit."""
    images = [n for n in sorted(names) if n.lower().endswith(".png")]
    if not images:
        return None
    lines = [SHOTS_START, "### 📱 Screenshots", ""]
    lines += [f"<img src=\"https://github.com/{repo}/raw/{sha}/docs/screenshots/{n}\" width=\"160\" alt=\"{n}\">" for n in images]
    lines.append(SHOTS_END)
    return "\n".join(lines)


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
    return result.stdout if result.returncode == 0 else None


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


def set_previews(repo, pr, text):
    """Puts the preview comparison [text] (previews.py comment_body) in its block of the description. Only that block changes."""
    block = text.strip() + "\n" + PREVIEWS_END
    return modify(repo, pr, lambda body: replace_block(body, PREVIEWS_START, PREVIEWS_END, block))


def write_body(repo, pr, body):
    result = gh("api", "-X", "PATCH", f"repos/{repo}/pulls/{pr}", "-f", f"body={body}")
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
        return 1
    return 0


def read_screenshots(repo, sha):
    result = gh("api", f"repos/{repo}/contents/docs/screenshots?ref={sha}", "--jq", ".[].name")
    return result.stdout.split() if result.returncode == 0 else []


def update(args):
    """Writes the description. A file with a problem does not fail this (the build goes on): `check` does.
    With `--state none` the build, the website and the previews are kept as they are: only the parts made from the
    file and the commit are written, which is what the job that runs on every push does, build or not."""
    data, problem = parse_file(read_file(args.repo, args.branch, args.sha), args.branch)
    apk_url = (f"https://github.com/{args.repo}/releases/download/{args.tag}/{args.apk_name}"
               if args.tag and args.apk_name else None)
    build = None if args.state == "none" else build_section(
        args.state, args.sha, args.repo, args.run_url, args.run_number, args.time, apk_url, args.old_apk)
    website = website_section(open(args.web_file).read()) if args.web_file else None
    shots = screenshots_section(args.repo, args.sha, read_screenshots(args.repo, args.sha))

    def change(body):
        # Kept from the description as it is: they are written by other jobs, at other times
        return render(args.repo, args.pr, args.app_id, data, problem,
                      build or extract_block(body, BUILD_START, BUILD_END),
                      previews=extract_block(body, PREVIEWS_START, PREVIEWS_END),
                      website=website or extract_block(body, WEB_START, WEB_END), screenshots=shots)

    if modify(args.repo, args.pr, change):
        return 1
    if problem:
        print(f"::warning title=PR description::{problem}")
    return 0


def check(args):
    """Fails, with an error annotation, when the file of the PR is missing or wrong, so that whoever watches CI sees it."""
    _, problem = parse_file(read_file(args.repo, args.branch, args.sha), args.branch)
    if problem:
        print(f"::error title=PR description cannot be made::{problem}")
        return 1
    print(f"{path_of(args.branch)} is fine.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["update", "check"])
    for name in ("repo", "pr", "branch", "sha", "app-id", "state", "run-url", "run-number", "time", "tag", "apk-name", "old-apk", "web-file"):
        parser.add_argument(f"--{name}")
    args = parser.parse_args()
    return check(args) if args.command == "check" else update(args)


if __name__ == "__main__":
    sys.exit(main())
