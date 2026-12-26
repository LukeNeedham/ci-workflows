import json
import unittest
from unittest import mock

import _paths  # noqa: F401
from uitests_fixtures import FLOW, GOOD, MAIN, found

NEW = {"app/src/androidTest/kotlin/com/x/uitest/flows/HomeFlowTest.kt": ""}  # the file did not exist on main
PR = "PRs/feature/home/pr.json"
CONTENT = MAIN + "HomePageContent.kt"


def run(changed, base="", demos=None):
    """The UIT-21 violations of GOOD when the PR changes [changed], with [base] the text of the test file on the default branch."""
    files = dict(GOOD)
    if demos is not None:
        files[PR] = json.dumps({"type": "ci", "description": "d", "demos": demos})
    with mock.patch("checks.structure.uitests.changed.base_text", return_value=base):
        return [v for v in found(files, changed_files=changed) if v[0] == "UIT-21"]


class NewTests(unittest.TestCase):
    def test_a_new_test_that_is_not_in_demos_is_a_warning(self):
        got = run([FLOW, PR], demos=["com.x.uitest.flows.HomeFlowTest#searchTheList"])
        self.assertEqual({"showTheBannerWhenOffline", "swipeWithoutADemo"}, {v[4].split("`")[1] for v in got})
        self.assertEqual({"warning"}, {v[3] for v in got})

    def test_a_test_that_is_listed_is_fine(self):
        listed = ["com.x.uitest.flows.HomeFlowTest#" + n for n in ("searchTheList", "showTheBannerWhenOffline", "swipeWithoutADemo")]
        self.assertEqual([], run([FLOW, PR], demos=listed))

    def test_a_test_that_was_on_main_already_is_not_new(self):
        base = "fun searchTheList() fun showTheBannerWhenOffline() fun swipeWithoutADemo()"
        self.assertEqual([], run([FLOW], base=base, demos=[]))

    def test_without_the_files_of_the_pr_the_rule_does_not_run(self):
        self.assertEqual([], run(None, demos=[]))
        self.assertEqual([], run([], demos=[]))

    def test_an_unknown_base_is_not_a_reason_to_warn(self):
        self.assertEqual([], run([FLOW], base=None, demos=[]))

    def test_a_file_the_pr_does_not_change_is_not_looked_at(self):
        self.assertEqual([], run([MAIN + "Other.kt"], demos=[]))


class ChangedPages(unittest.TestCase):
    def test_a_changed_page_whose_tests_are_not_in_demos_is_a_warning(self):
        got = run([CONTENT, PR], base="x fun searchTheList", demos=["com.x.uitest.flows.HomeFlowTest#searchTheList"])
        self.assertEqual({"showTheBannerWhenOffline", "swipeWithoutADemo"}, {v[4].split("`")[1] for v in got})

    def test_a_changed_page_whose_tests_are_all_listed_is_fine(self):
        listed = ["com.x.uitest.flows.HomeFlowTest#" + n for n in ("searchTheList", "showTheBannerWhenOffline", "swipeWithoutADemo")]
        self.assertEqual([], run([CONTENT, PR], demos=listed))


class CommandLine(unittest.TestCase):
    def test_changed_files_option_reaches_the_rule(self):
        import subprocess
        import sys
        import tempfile
        from pathlib import Path
        from uitests_fixtures import write
        script = Path(__file__).resolve().parent.parent / "scripts" / "check_conventions.py"
        with tempfile.TemporaryDirectory() as folder:
            write(folder, GOOD)
            (Path(folder) / "changed.txt").write_text(FLOW + "\n")
            with_files = subprocess.run([sys.executable, "-I", str(script), folder, "--changed-files", str(Path(folder) / "changed.txt")], capture_output=True, text=True, cwd=folder)
            without = subprocess.run([sys.executable, "-I", str(script), folder], capture_output=True, text=True, cwd=folder)
        self.assertNotIn("UIT-21", without.stdout)
        # the default branch is unknown in a temp folder: no git, so no test is called new
        self.assertNotIn("UIT-21", with_files.stdout)
        self.assertNotIn("Traceback", with_files.stderr + without.stderr)


if __name__ == "__main__":
    unittest.main()
