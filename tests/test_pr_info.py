import json
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
import pr_info


class PrInfo(unittest.TestCase):
    def setUp(self):
        self.app = Path(tempfile.mkdtemp())

    def test_writes_json_next_to_the_apphub_id_of_a_multiplatform_app(self):
        (self.app / "app/src/androidMain").mkdir(parents=True)
        path = pr_info.write_pr_info(self.app, 42, "claude/debug-root")
        self.assertEqual(self.app / "app/src/androidMain/assets/pr-info.json", path)
        self.assertEqual({"number": 42, "branch": "claude/debug-root"}, json.loads(path.read_text()))

    def test_writes_to_main_in_a_plain_android_app(self):
        (self.app / "app/src/main").mkdir(parents=True)
        self.assertEqual(self.app / "app/src/main/assets/pr-info.json", pr_info.write_pr_info(self.app, 7, "b"))

    def test_a_branch_is_one_line(self):
        (self.app / "app/src/main").mkdir(parents=True)
        path = pr_info.write_pr_info(self.app, 1, "a\nb  c")
        self.assertEqual("a b c", json.loads(path.read_text())["branch"])

    def test_writes_the_repo_when_given(self):
        (self.app / "app/src/androidMain/assets").mkdir(parents=True)
        path = pr_info.write_pr_info(self.app, 42, "claude/x", "LukeNeedham/AppHub")
        self.assertEqual({"number": 42, "branch": "claude/x", "repo": "LukeNeedham/AppHub"}, json.loads(path.read_text()))

    def test_a_branch_with_quotes_is_still_valid_json(self):
        (self.app / "app/src/main").mkdir(parents=True)
        path = pr_info.write_pr_info(self.app, 1, 'fix/"quoted"\\x')
        self.assertEqual('fix/"quoted"\\x', json.loads(path.read_text())["branch"])

    def test_the_first_format_is_still_written_for_apps_on_an_older_library(self):
        (self.app / "app/src/main").mkdir(parents=True)
        path = pr_info.write_pr_info(self.app, 5, "feature/x")
        self.assertEqual("5\nfeature/x\n", path.with_name("pr-info.txt").read_text())


if __name__ == "__main__":
    unittest.main()
