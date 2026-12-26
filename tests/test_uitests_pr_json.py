import json
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
from checks import conventions, pr_json
from checks.structure.uitests import pr_demos
from uitests_fixtures import FLOW, GOOD, replace, write

SEARCH = "com.x.uitest.flows.HomeFlowTest#searchTheList"
OFFLINE = "com.x.uitest.flows.HomeFlowTest#showTheBannerWhenOffline"
NO_DEMO = "com.x.uitest.flows.HomeFlowTest#swipeWithoutADemo"


def pr_file(demos):
    return json.dumps({"type": "llm", "session": "https://claude.ai/code/session_abc", "description": "d", "testing": ["a"], "demos": demos})


class Shape(unittest.TestCase):
    def test_a_good_list_has_no_problem(self):
        self.assertIsNone(pr_demos.problem([]))
        self.assertIsNone(pr_demos.problem([SEARCH, OFFLINE]))

    def test_an_entry_is_package_class_hash_method(self):
        for bad in ("HomeFlowTest#searchTheList", "com.x.HomeFlowTest.searchTheList", "com.x.A#", "#a", 3, None, "com.x.A#b c"):
            self.assertIn("[UIT-7]", pr_demos.problem([bad]), bad)
        self.assertIn("[UIT-7]", pr_demos.problem("com.x.A#b"))

    def test_no_duplicates_and_at_most_five(self):
        self.assertIn("[UIT-20]", pr_demos.problem([SEARCH, SEARCH]))
        names = [f"com.x.A#m{i}" for i in range(6)]
        self.assertIn("[UIT-20]", pr_demos.problem(names))
        self.assertIsNone(pr_demos.problem(names[:5]))


class Sources(unittest.TestCase):
    def problem(self, demos, files=None):
        with tempfile.TemporaryDirectory() as folder:
            write(folder, files or GOOD)
            return pr_demos.problem(demos, folder)

    def test_a_real_test_with_a_demo_is_fine(self):
        self.assertIsNone(self.problem([SEARCH, OFFLINE]))

    def test_a_test_that_does_not_exist_fails(self):
        for bad in ("com.x.uitest.flows.HomeFlowTest#nothing", "com.x.uitest.flows.OtherFlowTest#searchTheList", "com.y.uitest.flows.HomeFlowTest#searchTheList"):
            self.assertIn("is not a `@Test` of this app", self.problem([bad]), bad)

    def test_a_test_without_a_demo_fails(self):
        self.assertIn("no `demo(", self.problem([NO_DEMO]))

    def test_a_method_that_is_not_a_test_fails(self):
        files = replace(FLOW, "    @Test\n    fun swipeWithoutADemo", "    fun swipeWithoutADemo")
        self.assertIn("is not a `@Test`", self.problem([NO_DEMO], files))

    def test_the_class_is_in_a_file_of_its_name(self):
        files = {p: t for p, t in GOOD.items() if p != FLOW}
        files["app/src/androidTest/kotlin/com/x/uitest/flows/Elsewhere.kt"] = GOOD[FLOW]
        self.assertIn("is not a `@Test`", self.problem([SEARCH], files))


class ParseFile(unittest.TestCase):
    def parse(self, demos, root=None):
        return pr_json.parse_file(pr_file(demos), "feature/home", root)

    def test_a_file_without_demos_is_what_it_was(self):
        data, problem = pr_json.parse_file(json.dumps({"type": "ci", "description": "d"}), "b")
        self.assertIsNone(problem)
        self.assertNotIn("demos", data)

    def test_the_demos_are_part_of_the_result(self):
        data, problem = self.parse([SEARCH])
        self.assertIsNone(problem)
        self.assertEqual([SEARCH], data["demos"])

    def test_a_bad_list_fails_with_the_rule_in_the_message(self):
        _, problem = self.parse([SEARCH, SEARCH])
        self.assertIn("UIT-20", problem)
        _, problem = self.parse(["nope"])
        self.assertIn("UIT-7", problem)

    def test_with_the_root_the_names_are_looked_up(self):
        with tempfile.TemporaryDirectory() as folder:
            write(folder, GOOD)
            self.assertIsNone(self.parse([SEARCH], folder)[1])
            self.assertIn("UIT-7", self.parse([NO_DEMO], folder)[1])

    def test_the_conventions_check_reads_the_pr_files_of_the_app(self):
        with tempfile.TemporaryDirectory() as folder:
            write(folder, {**GOOD, "PRs/feature/home/pr.json": pr_file([SEARCH, NO_DEMO, SEARCH])})
            rules = sorted(v.rule for v in conventions.check(folder) if v.rule.startswith("UIT"))
            self.assertEqual(["UIT-20"], rules)  # the list itself first
            write(folder, {"PRs/feature/home/pr.json": pr_file([SEARCH, NO_DEMO])})
            found = [v for v in conventions.check(folder) if v.rule.startswith("UIT")]
            self.assertEqual([("UIT-7", "error")], [(v.rule, v.severity) for v in found])
            self.assertEqual("PRs/feature/home/pr.json", Path(found[0].path).as_posix())

    def test_the_hook_of_a_branch_checks_the_demos_against_its_tests(self):
        with tempfile.TemporaryDirectory() as folder:
            write(folder, {**GOOD, "PRs/feature/home/pr.json": pr_file([NO_DEMO])})
            from unittest import mock
            with mock.patch.object(pr_json, "branch_of", return_value="feature/home"), mock.patch.object(pr_json, "has_commits", return_value=True), \
                    mock.patch.object(pr_json, "changed_pr_files", return_value=[]):
                message = pr_json.check({"hook_event_name": "Stop"}, folder)
            self.assertIn("UIT-7", message)


if __name__ == "__main__":
    unittest.main()
