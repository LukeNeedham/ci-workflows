"""Tests for required_checks.py. Run: python3 -m unittest discover -s tests"""

import json
import unittest
from pathlib import Path

import _paths  # noqa: F401
import required_checks as r

TOOLS = Path(__file__).resolve().parent.parent


class FakeGithub:
    """The rulesets API of one or more repos: what is listed, and what was asked."""

    def __init__(self, rulesets=None, fail_for=None):
        self.rulesets = rulesets or {}  # repo -> list of full rulesets (each with id and name)
        self.fail_for = fail_for or set()
        self.calls = []

    def __call__(self, method, path, body=None):
        self.calls.append((method, path, body))
        repo = "/".join(path.split("/")[2:4])
        if repo in self.fail_for:
            raise RuntimeError(f"{method} {path} returned 403: Resource not accessible")
        listed = self.rulesets.get(repo, [])
        if method == "GET" and path.endswith("/rulesets"):
            return [{"id": x["id"], "name": x["name"]} for x in listed]
        if method == "GET":
            return next(x for x in listed if x["id"] == int(path.rsplit("/", 1)[1]))
        return {}

    def writes(self):
        return [c for c in self.calls if c[0] != "GET"]


def existing(stack, **changes):
    """The ruleset as GitHub returns it: the one we make, plus an id, links and the app id that GitHub puts on each check."""
    body = r.ruleset_body(stack)
    body["id"] = 7
    body["source"] = "x/y"
    body["_links"] = {}
    for rule in body["rules"]:
        for check in rule["parameters"]["required_status_checks"]:
            check["integration_id"] = 15368
    body.update(changes)
    return body


class WhatIsRequired(unittest.TestCase):
    def test_every_stack_has_a_check(self):
        for stack in ("kmp", "webview", "next-js", "web-toy"):
            self.assertTrue(r.checks_for(stack), stack)

    def test_the_android_apps_require_the_job_of_the_tests(self):
        self.assertEqual(["android / test", "android / common-version"], r.checks_for("kmp"))
        self.assertEqual(["android / test", "android / common-version"], r.checks_for("webview"))

    def test_the_websites_require_the_job_that_runs_theirs(self):
        self.assertEqual(["web / check"], r.checks_for("next-js"))
        self.assertEqual(["web / test"], r.checks_for("web-toy"))

    def test_every_stack_of_apps_json_is_covered(self):
        stacks = {a["stack"] for a in json.loads((TOOLS / "apps.json").read_text())}
        self.assertLessEqual(stacks, set(r.CHECKS))

    def test_the_names_are_those_of_the_jobs_of_the_callers_and_workflows(self):
        """`<caller job> / <job>`: the caller job is `android` for the Android apps and `web` for the websites, and the job is in the workflow."""
        for caller, job, workflow, name in (
            ("callers/trigger_on_pull_request.yml", "test", ".github/workflows/android_pr.yml", "android / test"),
            ("callers/trigger_on_pull_request.yml", "common-version", ".github/workflows/android_pr.yml", "android / common-version"),
            ("callers/next-js/web_pr.yml", "check", ".github/workflows/web_pr.yml", "web / check"),
            ("callers/web-toy/web_pr.yml", "test", ".github/workflows/web_toy_pr.yml", "web / test"),
        ):
            with self.subTest(name):
                self.assertIn(f"\n  {name.split(' / ')[0]}:\n", (TOOLS / caller).read_text())
                self.assertIn(f"\n  {job}:\n", (TOOLS / workflow).read_text())

    def test_the_ruleset_is_on_the_default_branch_and_active(self):
        body = r.ruleset_body("kmp")
        self.assertEqual("active", body["enforcement"])
        self.assertEqual(["~DEFAULT_BRANCH"], body["conditions"]["ref_name"]["include"])
        self.assertEqual("required_status_checks", body["rules"][0]["type"])
        self.assertEqual(
            [{"context": "android / test"}, {"context": "android / common-version"}], body["rules"][0]["parameters"]["required_status_checks"]
        )


class IsRight(unittest.TestCase):
    def test_what_github_adds_does_not_matter(self):
        self.assertTrue(r.is_right(existing("kmp"), "kmp"))

    def test_another_check_or_stack_is_not_right(self):
        self.assertFalse(r.is_right(existing("next-js"), "kmp"))

    def test_a_ruleset_that_is_not_active_is_not_right(self):
        self.assertFalse(r.is_right(existing("kmp", enforcement="evaluate"), "kmp"))
        self.assertFalse(r.is_right(existing("kmp", enforcement="disabled"), "kmp"))

    def test_a_ruleset_for_another_branch_is_not_right(self):
        other = existing("kmp", conditions={"ref_name": {"include": ["refs/heads/dev"], "exclude": []}})
        self.assertFalse(r.is_right(other, "kmp"))

    def test_a_ruleset_without_the_rule_is_not_right(self):
        self.assertFalse(r.is_right(existing("kmp", rules=[]), "kmp"))


class Ensure(unittest.TestCase):
    def test_a_repo_without_the_ruleset_gets_it(self):
        github = FakeGithub()
        line = r.ensure(github, "LukeNeedham/Wallet", "kmp")
        self.assertEqual([("POST", "/repos/LukeNeedham/Wallet/rulesets", r.ruleset_body("kmp"))], github.writes())
        self.assertIn("now requires android / test", line)

    def test_a_ruleset_that_is_right_is_left_alone(self):
        github = FakeGithub({"LukeNeedham/Wallet": [existing("kmp")]})
        line = r.ensure(github, "LukeNeedham/Wallet", "kmp")
        self.assertEqual([], github.writes())
        self.assertIn("already requires", line)

    def test_a_ruleset_that_differs_is_changed_in_place(self):
        github = FakeGithub({"LukeNeedham/Wallet": [existing("kmp", enforcement="disabled")]})
        line = r.ensure(github, "LukeNeedham/Wallet", "kmp")
        self.assertEqual([("PUT", "/repos/LukeNeedham/Wallet/rulesets/7", r.ruleset_body("kmp"))], github.writes())
        self.assertIn("changed its ruleset", line)

    def test_other_rulesets_are_never_touched(self):
        other = {"id": 3, "name": "Something else", "rules": [], "enforcement": "active"}
        github = FakeGithub({"LukeNeedham/Wallet": [other]})
        r.ensure(github, "LukeNeedham/Wallet", "kmp")
        self.assertEqual(["POST"], [w[0] for w in github.writes()])

    def test_a_dry_run_writes_nothing(self):
        github = FakeGithub()
        self.assertIn("would require", r.ensure(github, "LukeNeedham/Wallet", "kmp", dry_run=True))
        github = FakeGithub({"LukeNeedham/Wallet": [existing("kmp", enforcement="disabled")]})
        self.assertIn("would change", r.ensure(github, "LukeNeedham/Wallet", "kmp", dry_run=True))
        self.assertEqual([], github.writes())

    def test_running_it_twice_changes_nothing_the_second_time(self):
        github = FakeGithub()
        r.ensure(github, "LukeNeedham/Wallet", "kmp")
        # What GitHub would now list
        github.rulesets["LukeNeedham/Wallet"] = [existing("kmp")]
        github.calls.clear()
        r.ensure(github, "LukeNeedham/Wallet", "kmp")
        self.assertEqual([], github.writes())


class AsATask(unittest.TestCase):
    def test_it_is_a_task_of_the_runner_with_a_name_and_a_permission(self):
        self.assertEqual("required-checks", r.NAME)
        self.assertIn("Administration", r.PERMISSION)

    def test_the_task_reads_the_stack_of_the_app(self):
        github = FakeGithub()
        line = r.task(github, {"name": "Site", "repo": "LukeNeedham/Site", "id": "site", "stack": "next-js"})
        self.assertIn("web / check", line)
        self.assertEqual([("POST", "/repos/LukeNeedham/Site/rulesets", r.ruleset_body("next-js"))], github.writes())


if __name__ == "__main__":
    unittest.main()
