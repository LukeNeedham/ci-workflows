"""Tests for repo_admin.py. Run: python3 -m unittest discover -s tests"""

import unittest
from pathlib import Path

import _paths  # noqa: F401
import repo_admin as a
import required_checks
from test_required_checks import FakeGithub, existing

TOOLS = Path(__file__).resolve().parent.parent
APPS = [
    {"name": "Wallet", "repo": "LukeNeedham/Wallet", "id": "wallet", "stack": "kmp"},
    {"name": "Site", "repo": "LukeNeedham/Site", "id": "site", "stack": "next-js"},
]


class FakeTask:
    """A task that records what it was asked and can fail for one repo."""

    def __init__(self, name, fails_for=()):
        self.NAME = name
        self.PERMISSION = "Something (read and write)"
        self.fails_for = set(fails_for)
        self.seen = []

    def task(self, call, app, dry_run=False):
        self.seen.append((app["repo"], dry_run))
        if app["repo"] in self.fails_for:
            raise RuntimeError("PATCH /x returned 403: nope")
        return f"{app['repo']}: done"


class Run(unittest.TestCase):
    def setUp(self):
        self._tasks = a.TASKS
        self.addCleanup(lambda: setattr(a, "TASKS", self._tasks))

    def test_every_task_is_run_for_every_app_so_that_a_new_one_comes_with_the_old(self):
        first, second = FakeTask("first"), FakeTask("second")
        a.TASKS = [first, second]
        lines, failures = a.run(FakeGithub(), APPS)
        self.assertEqual(0, failures)
        self.assertEqual(["LukeNeedham/Wallet", "LukeNeedham/Site"], [s[0] for s in first.seen])
        self.assertEqual(["LukeNeedham/Wallet", "LukeNeedham/Site"], [s[0] for s in second.seen])
        self.assertEqual(4, len(lines))

    def test_a_task_that_fails_does_not_stop_the_others_or_the_other_apps(self):
        broken, fine = FakeTask("broken", fails_for=["LukeNeedham/Wallet"]), FakeTask("fine")
        a.TASKS = [broken, fine]
        lines, failures = a.run(FakeGithub(), APPS)
        self.assertEqual(1, failures)
        self.assertEqual(2, len(fine.seen))
        self.assertEqual(2, len(broken.seen))
        self.assertTrue(any("FAILED" in l and "Something (read and write)" in l for l in lines), lines)

    def test_only_the_tasks_that_are_asked_for_run(self):
        first, second = FakeTask("first"), FakeTask("second")
        a.TASKS = [first, second]
        a.run(FakeGithub(), APPS, tasks={"second"})
        self.assertEqual([], first.seen)
        self.assertEqual(2, len(second.seen))

    def test_a_dry_run_is_passed_on(self):
        only = FakeTask("only")
        a.TASKS = [only]
        a.run(FakeGithub(), APPS, dry_run=True)
        self.assertTrue(all(dry for _, dry in only.seen))

    def test_the_real_tasks_make_the_rulesets_and_a_second_run_changes_nothing(self):
        github = FakeGithub()
        lines, failures = a.run(github, APPS)
        self.assertEqual(0, failures)
        self.assertEqual(2, len(github.writes()))
        github.rulesets = {"LukeNeedham/Wallet": [existing("kmp")], "LukeNeedham/Site": [existing("next-js")]}
        github.calls.clear()
        a.run(github, APPS)
        self.assertEqual([], github.writes())


class TheTasks(unittest.TestCase):
    def test_every_task_has_a_name_a_permission_and_a_function(self):
        names = [t.NAME for t in a.TASKS]
        self.assertEqual(len(names), len(set(names)), "two tasks have the same name")
        for t in a.TASKS:
            self.assertTrue(t.NAME and t.PERMISSION and callable(t.task), t)

    def test_the_required_checks_are_one_of_them(self):
        self.assertIn(required_checks, a.TASKS)


class TheWorkflow(unittest.TestCase):
    text = (TOOLS / ".github/workflows/repo_admin.yml").read_text()

    def test_it_only_runs_when_it_is_started_by_hand(self):
        self.assertIn("workflow_dispatch", self.text)
        self.assertNotIn("push:", self.text)
        self.assertNotIn("schedule:", self.text)

    def test_it_takes_its_token_from_a_secret_that_is_there_only_for_the_run_and_never_the_sync_token(self):
        """SYNC_TOKEN must not be able to change settings or delete repos: docs/create-app.md."""
        self.assertIn("ADMIN_TOKEN", self.text)
        self.assertNotIn("SYNC_TOKEN", self.text)
        self.assertNotIn('environ.get("SYNC_TOKEN")', (TOOLS / "scripts/repo_admin.py").read_text())

    def test_the_inputs_are_those_of_the_script(self):
        for name in ("apps", "tasks", "dry-run"):
            self.assertIn(f"      {name}:\n", self.text)


if __name__ == "__main__":
    unittest.main()
