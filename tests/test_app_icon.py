"""Tests for checks/app_icon.py and hooks/check_app_icon.py: a `git push` is blocked while the launcher icon's foreground or background is the
template's, which the sync copies into `.claude/icon-template/`. Run: python3 -m unittest discover -s tests"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
import sync_apps as s
from checks import app_icon

TEMPLATE = Path(__file__).resolve().parent.parent / "templates/new-app/app/src/androidMain/res"
DUMBBELL = '<vector><path android:pathData="M41,51H67V57H41Z" /></vector>'
OWN_COLORS = '<resources><color name="ic_launcher_background">#1F2A44</color></resources>'
PUSH = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git push -u origin claude/fix"}}


class AppIcon(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        for args in (["init", "-q", "-b", "claude/fix"], ["config", "user.email", "a@b.c"], ["config", "user.name", "t"], ["commit", "-q", "--allow-empty", "-m", "x"]):
            subprocess.run(["git", "-C", str(self.dir), *args], check=True)
        s.sync_icon_template(self.dir, "kmp")
        self.foreground = (TEMPLATE / "drawable/ic_launcher_foreground.xml.tmpl").read_text()
        self.colors = (TEMPLATE / "values/colors.xml.tmpl").read_text()

    def icon(self, foreground, colors, source_set="androidMain"):
        for relative, text in (("drawable/ic_launcher_foreground.xml", foreground), ("values/colors.xml", colors)):
            path = self.dir / f"app/src/{source_set}/res/{relative}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def test_the_templates_own_icon_is_blocked_and_the_message_says_what_to_do(self):
        self.icon(self.foreground, self.colors)
        message = app_icon.check(PUSH, self.dir)
        self.assertIn("foreground and background", message)
        self.assertIn("ic_launcher_background", message)
        self.assertIn("ic_launcher_foreground", message)
        self.assertNotIn("Change only that", message)
        self.assertIn("app-icon.png", message)

    def test_a_copy_of_the_template_with_other_formatting_and_no_comment_is_still_the_template(self):
        reformatted = "\n".join(line.strip() for line in self.foreground.splitlines() if "<!--" not in line and "is rendered from" not in line)
        self.icon(reformatted, OWN_COLORS)
        self.assertIn("foreground is", app_icon.check(PUSH, self.dir))
        self.assertNotIn("ic_launcher_background", app_icon.check(PUSH, self.dir))
        self.assertIn("Change only that: the background already passes", app_icon.check(PUSH, self.dir))

    def test_a_new_foreground_on_the_templates_background_is_blocked_for_the_background(self):
        self.icon(DUMBBELL, self.colors)
        message = app_icon.check(PUSH, self.dir)
        self.assertIn("background is", message)
        self.assertNotIn("foreground is", message)
        self.assertNotIn("ic_launcher_foreground", message)
        self.assertIn("Change only that: the foreground already passes", message)

    def test_the_templates_foreground_on_a_new_background_is_blocked_for_the_foreground(self):
        self.icon(self.foreground, OWN_COLORS)
        self.assertIn("foreground is", app_icon.check(PUSH, self.dir))

    def test_the_apps_own_icon_passes(self):
        self.icon(DUMBBELL, OWN_COLORS)
        self.assertIsNone(app_icon.check(PUSH, self.dir))

    def test_the_colour_is_compared_whatever_its_case(self):
        self.icon(DUMBBELL, self.colors.replace("#3F51B5", "#3f51b5"))
        self.assertIn("background", app_icon.check(PUSH, self.dir))

    def test_the_check_follows_the_template_it_was_given(self):
        """Nothing is written in the check: the copies of the template decide what the placeholder is."""
        (self.dir / ".claude/icon-template/ic_launcher_foreground.xml").write_text(DUMBBELL)
        self.icon(DUMBBELL, OWN_COLORS)
        self.assertIn("foreground", app_icon.check(PUSH, self.dir))

    def test_without_the_templates_copies_nothing_is_blocked(self):
        for path in (self.dir / ".claude/icon-template").iterdir():
            path.unlink()
        self.icon(self.foreground, self.colors)
        self.assertIsNone(app_icon.check(PUSH, self.dir))

    def test_an_app_with_no_launcher_icon_passes(self):
        self.assertIsNone(app_icon.check(PUSH, self.dir))

    def test_it_finds_the_icon_in_any_source_set(self):
        self.icon(self.foreground, self.colors, "main")
        self.assertIsNotNone(app_icon.check(PUSH, self.dir))

    def test_only_a_git_push_is_checked(self):
        self.icon(self.foreground, self.colors)
        for command in ("git status", "ls", "git commit -m push"):
            self.assertIsNone(app_icon.check({**PUSH, "tool_input": {"command": command}}, self.dir), command)
        self.assertIsNone(app_icon.check({**PUSH, "tool_name": "Edit"}, self.dir))
        self.assertIsNone(app_icon.check({**PUSH, "hook_event_name": "Stop"}, self.dir))

    def test_the_default_branch_is_not_checked(self):
        self.icon(self.foreground, self.colors)
        subprocess.run(["git", "-C", str(self.dir), "branch", "-m", "main"], check=True)
        self.assertIsNone(app_icon.check(PUSH, self.dir))

    def test_the_hook_runs_as_a_program(self):
        self.icon(self.foreground, self.colors)
        hook = Path(__file__).resolve().parent.parent / "hooks" / "check_app_icon.py"
        run = lambda event: subprocess.run([sys.executable, str(hook)], input=json.dumps(event), capture_output=True, text=True,
                                           env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.dir)})
        blocked = run(PUSH)
        self.assertEqual(2, blocked.returncode)
        self.assertIn("template's", blocked.stderr)
        self.assertEqual(0, run({"hook_event_name": "Notification"}).returncode)
        self.assertEqual(0, subprocess.run([sys.executable, str(hook)], input="not json", capture_output=True, text=True).returncode)


class IconTemplateSync(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)

    def test_an_android_app_gets_the_templates_files_and_a_second_run_changes_nothing(self):
        for stack, folder in (("kmp", "templates/new-app/app/src/androidMain/res"), ("webview", "templates/webview/app/src/main/res")):
            self.dir = Path(tempfile.mkdtemp(dir=self._tmp.name))
            changed = s.sync_icon_template(self.dir, stack)
            self.assertEqual([".claude/icon-template/colors.xml", ".claude/icon-template/ic_launcher_foreground.xml"], sorted(changed), stack)
            root = Path(__file__).resolve().parent.parent / folder
            self.assertEqual((root / "values/colors.xml.tmpl").read_bytes(), (self.dir / ".claude/icon-template/colors.xml").read_bytes())
            self.assertEqual((root / "drawable/ic_launcher_foreground.xml.tmpl").read_bytes(), (self.dir / ".claude/icon-template/ic_launcher_foreground.xml").read_bytes())
            self.assertEqual([], s.sync_icon_template(self.dir, stack), stack)

    def test_a_website_has_none_and_loses_what_it_had(self):
        s.sync_icon_template(self.dir, "kmp")
        self.assertEqual(2, len(s.sync_icon_template(self.dir, "next-js")))
        self.assertEqual([], list((self.dir / ".claude/icon-template").iterdir()))
        self.assertEqual([], s.sync_icon_template(self.dir, "web-toy"))


if __name__ == "__main__":
    unittest.main()
