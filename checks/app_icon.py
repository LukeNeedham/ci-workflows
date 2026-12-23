"""The placeholder launcher icon of a new app (docs/app-icon.md). A new app starts with the template's white diamond; the hook of a Claude Code
session (hooks/check_app_icon.py) blocks a `git push` while it is still there, so a session never ships a PR for an app that has no icon of its own.
Pure functions, but for the git call of `check`."""

import re
from pathlib import Path

from checks import pr_json

PLACEHOLDER_PATH = "M54,30L78,54L54,78L30,54Z"
FOREGROUND = "ic_launcher_foreground.xml"


def foreground_files(project):
    """The launcher icon foregrounds of the app: `app/src/*/res/drawable*/ic_launcher_foreground.xml`."""
    return sorted(Path(project).glob(f"app/src/*/res/drawable*/{FOREGROUND}"))


def is_placeholder(text):
    return PLACEHOLDER_PATH in re.sub(r"\s+", "", text)


def placeholder_files(project):
    """The foregrounds under [project] that are still the template's white diamond, as paths relative to it."""
    return [str(path.relative_to(project)) for path in foreground_files(project) if is_placeholder(path.read_text())]


def message(files):
    names = ", ".join(f"`{name}`" for name in files)
    return (f"The launcher icon is still the template's placeholder, a white diamond ({names} holds the path `{PLACEHOLDER_PATH}`). Design the app's real icon "
            "before pushing: replace the foreground vector and the `ic_launcher_background` colour (keep the foreground inside the safe zone), "
            "from what the app is about, or ask the user what it should show if that is not clear. Never draw or edit `app-icon.png`: CI renders it "
            "(docs/app-icon.md of LukeNeedham/ci-workflows)")


def check(event, project):
    """The message to block with, or None. Only a `git push` on a branch other than the default one is checked."""
    if event.get("hook_event_name") != "PreToolUse" or event.get("tool_name") != "Bash":
        return None
    if not pr_json.GIT_PUSH.search(str((event.get("tool_input") or {}).get("command") or "")):
        return None
    if not pr_json.branch_of(project):
        return None
    files = placeholder_files(Path(project))
    return message(files) if files else None
