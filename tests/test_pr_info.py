import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
import pr_info


class PrInfo(unittest.TestCase):
    def setUp(self):
        self.app = Path(tempfile.mkdtemp())

    def test_writes_next_to_the_apphub_id_of_a_multiplatform_app(self):
        (self.app / "app/src/androidMain").mkdir(parents=True)
        path = pr_info.write_pr_info(self.app, 42, "claude/debug-root")
        self.assertEqual(self.app / "app/src/androidMain/assets/pr-info.txt", path)
        self.assertEqual("42\nclaude/debug-root\n", path.read_text())

    def test_writes_to_main_in_a_plain_android_app(self):
        (self.app / "app/src/main").mkdir(parents=True)
        self.assertEqual(self.app / "app/src/main/assets/pr-info.txt", pr_info.write_pr_info(self.app, 7, "b"))

    def test_a_branch_is_one_line(self):
        (self.app / "app/src/main").mkdir(parents=True)
        path = pr_info.write_pr_info(self.app, 1, "a\nb  c")
        self.assertEqual("1\na b c\n", path.read_text())


if __name__ == "__main__":
    unittest.main()
