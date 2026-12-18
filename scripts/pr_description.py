#!/usr/bin/env python3
"""Builds the description of a pull request from `PRs/<branch>/pr.json` of the app, and the state of the CI.

The description is generated and nobody edits it by hand: the PR's own text and its Claude Code session link are in the file
`PRs/<branch>/pr.json` of the PR branch (the branch name is the directory, so `claude/fix` is `PRs/claude/fix/pr.json`):

    {"session": "https://claude.ai/code/session_...", "description": "What this PR does."}

Everything else is made here: the AppHub link (from the app's AppHub id and the PR number), the build (state, commit, run and
the APK link, which follows from the release tag of the run), the changed previews and the README screenshots. A file that is
missing, is not JSON or lacks a field does not fail anything: the description then says what is wrong, in place of the text.

    python3 pr_description.py update --repo R --pr N --branch B --sha SHA --app-id ID --state building|succeeded|failed|cancelled
                                     [--run-url URL --run-number N --time T --tag TAG --apk-name NAME --old-apk URL]

Uses GH_TOKEN. `update` reads the file from the commit SHA, so the description is always that of the pushed code.
"""

import argparse
import base64
import json
import re
import subprocess
import sys

SESSION_LINK = re.compile(r"https://claude\.ai/code/session_[A-Za-z0-9_-]+")
PREVIEWS_MARKER = "<!-- previews-diff -->"
BUILD_START, BUILD_END = "<!-- build -->", "<!-- /build -->"
FIELDS = ("session", "description")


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
    lines.append(BUILD_END)
    return "\n".join(lines)


def render(repo, pr, app_id, data, problem, build, previews=None, screenshots=None):
    """The whole description. Either [data] or [problem] is set; [build], [previews] and [screenshots] are markdown or None."""
    parts = [f"📦 [Open in AppHub](https://www.lukeneedham.com/apphub/pr/{app_id}/{pr})"]
    if problem:
        parts.append(f"## ⚠️ This description cannot be made\n\n{problem}\n\nThe file is read again on every push.")
    else:
        parts += [data["description"], f"🤖 Generated with [Claude Code](https://claude.com/claude-code)\n\n{data['session']}"]
    for section in (build, previews, screenshots):
        if section:
            parts.append(section.strip())
    return "\n\n".join(parts) + "\n"


def screenshots_section(repo, sha, names):
    """The README screenshots as images, [names] being the files of docs/screenshots on the commit."""
    images = [n for n in sorted(names) if n.lower().endswith(".png")]
    if not images:
        return None
    lines = ["### 📱 Screenshots", ""]
    lines += [f"<img src=\"https://github.com/{repo}/raw/{sha}/docs/screenshots/{n}\" width=\"160\" alt=\"{n}\">" for n in images]
    return "\n".join(lines)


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


def read_previews(repo, pr):
    """The previews comparison that previews.py posts as a comment (while there is one), or None."""
    jq = f'.[] | select(.body | contains("{PREVIEWS_MARKER}")) | .body'
    body = gh("api", "--paginate", f"repos/{repo}/issues/{pr}/comments", "--jq", jq).stdout.strip()
    return body.replace(PREVIEWS_MARKER, "").strip() or None


def read_screenshots(repo, sha):
    result = gh("api", f"repos/{repo}/contents/docs/screenshots?ref={sha}", "--jq", ".[].name")
    return result.stdout.split() if result.returncode == 0 else []


def update(args):
    data, problem = parse_file(read_file(args.repo, args.branch, args.sha), args.branch)
    apk_url = (f"https://github.com/{args.repo}/releases/download/{args.tag}/{args.apk_name}"
               if args.tag and args.apk_name else None)
    build = build_section(args.state, args.sha, args.repo, args.run_url, args.run_number, args.time, apk_url, args.old_apk)
    body = render(args.repo, args.pr, args.app_id, data, problem, build,
                  previews=read_previews(args.repo, args.pr),
                  screenshots=screenshots_section(args.repo, args.sha, read_screenshots(args.repo, args.sha)))
    result = gh("api", "-X", "PATCH", f"repos/{args.repo}/pulls/{args.pr}", "-f", f"body={body}")
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
        return 1
    if problem:
        print(f"::warning title=PR description::{problem}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["update"])
    for name in ("repo", "pr", "branch", "sha", "app-id", "state", "run-url", "run-number", "time", "tag", "apk-name", "old-apk"):
        parser.add_argument(f"--{name}")
    args = parser.parse_args()
    return update(args)


if __name__ == "__main__":
    sys.exit(main())
