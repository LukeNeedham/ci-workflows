"""The issue that tells an app to migrate to a breaking release of `common`: one per app, kept up to date by bump_common.py.

A non-breaking release is bumped by an auto-merge PR. A **breaking** one (a new major version, or any version before 1.0.0) is not, so the
app gets ONE issue, labelled `common-migration`, that says what to do. If another breaking release comes before the app is migrated, that
issue is edited to aim at the newest version and to list the breaking changes of every release in between, so the migration is done once.
When the app is on the newest major, the issue is closed. See docs/library-auto-release.md and docs/bump-common.md.

[call] is `call(method, path, body=None)` on the GitHub API with the app's token (sync_apps.api, bound), so the logic is tested without a network.
"""

import re

LABEL = "common-migration"
LABEL_COLOR = "d93f0b"
# In the body of the issue: it is how bump_common.py knows an issue is its own and not one a person labelled
MARKER = "<!-- ci-workflows:common-migration -->"
# Around the breaking changes in the notes of a release (api_diff.release_notes), so that they can be cut out of them
BEGIN = "<!-- breaking-changes:begin -->"
END = "<!-- breaking-changes:end -->"
SECTION = re.compile(re.escape(BEGIN) + r"(.*?)" + re.escape(END), re.S)
RELEASES = "/repos/LukeNeedham/ci-workflows/releases?per_page=100"


def version_of(release):
    """The version of a release of the GitHub API (`common-1.2.3`), as a tuple, or None."""
    match = re.fullmatch(r"common-(\d+)\.(\d+)\.(\d+)", release.get("tag_name", ""))
    return tuple(int(n) for n in match.groups()) if match else None


def title(current, target):
    return f"[common migration] Update common {current} → {target} (breaking)"


def breaking_sections(releases, current, target):
    """[(version, url, text)] for every release after [current] up to [target], oldest first, that lists breaking changes in its notes."""
    low, high = tuple(int(n) for n in current.split(".")), tuple(int(n) for n in target.split("."))
    found = []
    for release in releases or []:
        version = version_of(release)
        if version is None or not (low < version <= high):
            continue
        match = SECTION.search(release.get("body") or "")
        if match:
            found.append((version, release.get("html_url", ""), match.group(1).strip()))
    return [(".".join(map(str, v)), url, text) for v, url, text in sorted(found)]


def body(current, target, sections):
    lines = [
        MARKER,
        f"`common` **{target}** is a breaking release and this app is on **{current}**, so CI did not update it. "
        "Migrate the app to it **in one PR**.",
        "",
        "This issue is opened and kept up to date by ci-workflows' `bump_common.yml`: if another breaking release comes before it is done, "
        "its title and this text are changed to aim at the newest one, so there is only ever this one issue per app. It closes itself when the app is on the newest major.",
        "",
        "## What to do",
        "",
        f'1. Set `common = "{target}"` under `[versions]` in `gradle/libs.versions.toml`.',
        "2. Fix everything that no longer compiles or behaves as before, with the changes below.",
        "3. Put `Fixes #<this issue>` in the commit message and in the PR description (its `pr.json`).",
        "",
        "With Claude: ask it to update this app with the common library: it follows `.claude/skills/update-apps-common` of `LukeNeedham/ci-workflows`.",
        "",
        "## Breaking changes",
        "",
    ]
    if sections:
        for version, url, text in sections:
            lines += [f"### common {version}" + (f" ([release]({url}))" if url else ""), "", text, ""]
    else:
        lines += [f"The notes of the releases up to {target} list no breaking changes (a release made by hand has none): read the "
                  f"[releases](https://github.com/LukeNeedham/ci-workflows/releases) and the diff of the library between the two versions.", ""]
    return "\n".join(lines)


def own_issues(call, repo):
    """The open issues of [repo] that this module made: with the marker and not a pull request, whatever their labels.

    Not looked up by the label: GitHub drops the labels of a new issue without a word when the token may not set them, and the three issues
    of every app on the releases 3.0.0 to 3.0.2 came from exactly that (the label was never on them, so the next bump found none and opened another).
    """
    issues = call("GET", f"/repos/{repo}/issues?state=open&per_page=100") or []
    return [i for i in issues if "pull_request" not in i and MARKER in (i.get("body") or "")]


def ensure_label(call, repo):
    try:
        call("POST", f"/repos/{repo}/labels", {"name": LABEL, "color": LABEL_COLOR, "description": "Migrate to a breaking release of the common library"})
    except RuntimeError as e:
        if " 422" not in str(e):  # 422: the label is there already
            raise


def ensure_issue(call, repo, current, target, releases):
    """Makes sure [repo] has one open migration issue that aims at [target]. Returns a one-line result."""
    wanted_title, wanted_body = title(current, target), body(current, target, breaking_sections(releases, current, target))
    existing = own_issues(call, repo)
    if not existing:
        ensure_label(call, repo)
        created = call("POST", f"/repos/{repo}/issues", {"title": wanted_title, "body": wanted_body, "labels": [LABEL]})
        try:  # the label is only for people to filter by; but set it again on its own in case the create dropped it
            call("POST", f"/repos/{repo}/issues/{created['number']}/labels", {"labels": [LABEL]})
        except RuntimeError:
            pass
        return f"opened the migration issue {created['html_url']}"
    issue, extra = existing[0], existing[1:]
    notes = []
    if issue["title"] != wanted_title or (issue.get("body") or "") != wanted_body:
        call("PATCH", f"/repos/{repo}/issues/{issue['number']}", {"title": wanted_title, "body": wanted_body})
        previous = re.search(r"→ (\d+\.\d+\.\d+)", issue["title"])
        if previous and previous.group(1) != target:
            call("POST", f"/repos/{repo}/issues/{issue['number']}/comments",
                 {"body": f"Aimed at **{target}** now (it was {previous.group(1)}): a newer breaking release came before this was done, so the migration is one issue, one PR."})
        notes.append("updated")
    for other in extra:  # two of them can only be from a race: the newest keeps the work
        call("PATCH", f"/repos/{repo}/issues/{other['number']}", {"state": "closed", "state_reason": "not_planned"})
        notes.append(f"closed the duplicate #{other['number']}")
    return f"{', '.join(notes) or 'kept'} the migration issue {issue['html_url']}"


def close_issues(call, repo, version):
    """Closes the migration issues of [repo], which is on [version] (the newest major): the migration is done. Returns a result, or None if there was none."""
    closed = []
    for issue in own_issues(call, repo):
        call("POST", f"/repos/{repo}/issues/{issue['number']}/comments", {"body": f"The app is on common {version}: the migration is done."})
        call("PATCH", f"/repos/{repo}/issues/{issue['number']}", {"state": "closed", "state_reason": "completed"})
        closed.append(f"#{issue['number']}")
    return f"closed the migration issue {', '.join(closed)}" if closed else None
