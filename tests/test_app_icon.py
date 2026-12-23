"""Tests for checks/app_icon.py and hooks/check_app_icon.py: a `git push` is blocked while the launcher icon is the template's placeholder.
Run: python3 -m unittest discover -s tests"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from checks import app_icon

DIAMOND = '<vector><path android:fillColor="#FFFFFF"\n android:pathData="M54,30L78,54L54,78L30,54Z" /></vector>'
DUMBBELL = '<vector><path android:pathData="M41,51H67V57H41Z" /></vector>'
PUSH = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git push -u origin claude/fix"}}


class AppIcon(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        for args in (["init", "-q", "-b", "claude/fix"], ["config", "user.email", "a@b.c"], ["config", "user.name", "t"], ["commit", "-q", "--allow-empty", "-m", "x"]):
            subprocess.run(["git", "-C", str(self.dir), *args], check=True)

    def icon(self, text, source_set="androidMain"):
        path = self.dir / f"app/src/{source_set}/res/drawable/ic_launcher_foreground.xml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def test_a_push_with_the_placeholder_is_blocked_and_says_what_to_do(self):
        self.icon(DIAMOND)
        message = app_icon.check(PUSH, self.dir)
        self.assertIn("ic_launcher_foreground.xml", message)
        self.assertIn("ic_launcher_background", message)
        self.assertIn("app-icon.png", message)

    def test_the_apps_own_icon_passes(self):
        self.icon(DUMBBELL)
        self.assertIsNone(app_icon.check(PUSH, self.dir))

    def test_an_app_with_no_launcher_icon_passes(self):
        self.assertIsNone(app_icon.check(PUSH, self.dir))

    def test_it_finds_the_foreground_in_any_source_set(self):
        self.icon(DIAMOND, "main")
        self.assertIsNotNone(app_icon.check(PUSH, self.dir))

    def test_only_a_git_push_is_checked(self):
        self.icon(DIAMOND)
        for command in ("git status", "ls", "git commit -m push"):
            self.assertIsNone(app_icon.check({**PUSH, "tool_input": {"command": command}}, self.dir), command)
        self.assertIsNone(app_icon.check({**PUSH, "tool_name": "Edit"}, self.dir))
        self.assertIsNone(app_icon.check({**PUSH, "hook_event_name": "Stop"}, self.dir))

    def test_the_default_branch_is_not_checked(self):
        self.icon(DIAMOND)
        subprocess.run(["git", "-C", str(self.dir), "branch", "-m", "main"], check=True)
        self.assertIsNone(app_icon.check(PUSH, self.dir))

    def test_the_hook_runs_as_a_program(self):
        self.icon(DIAMOND)
        hook = Path(__file__).resolve().parent.parent / "hooks" / "check_app_icon.py"
        run = lambda event: subprocess.run([sys.executable, str(hook)], input=json.dumps(event), capture_output=True, text=True,
                                           env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.dir)})
        blocked = run(PUSH)
        self.assertEqual(2, blocked.returncode)
        self.assertIn("placeholder", blocked.stderr)
        self.assertEqual(0, run({"hook_event_name": "Notification"}).returncode)
        self.assertEqual(0, subprocess.run([sys.executable, str(hook)], input="not json", capture_output=True, text=True).returncode)


if __name__ == "__main__":
    unittest.main()
