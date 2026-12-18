"""Tests for pr_description.py. Run: python3 -m unittest discover -s tests"""

import json
import unittest

import _paths  # noqa: F401
import pr_description as p

LINK = "https://claude.ai/code/session_011Hqj24o7cAXB4hME6KfJac"
GOOD = json.dumps({"session": LINK, "description": "Does a thing."})


class ParseFileTest(unittest.TestCase):
    def test_a_good_file_is_read(self):
        data, problem = p.parse_file(GOOD, "claude/fix")
        self.assertIsNone(problem)
        self.assertEqual({"session": LINK, "description": "Does a thing."}, data)

    def test_a_missing_file_says_where_it_should_be(self):
        data, problem = p.parse_file(None, "claude/fix")
        self.assertIsNone(data)
        self.assertIn("`PRs/claude/fix/pr.json` is missing", problem)

    def test_a_file_that_is_not_json_says_so(self):
        self.assertIn("is not valid JSON", p.parse_file("{oops", "b")[1])

    def test_a_file_that_is_not_an_object_says_so(self):
        self.assertIn("must hold a JSON object", p.parse_file("[1]", "b")[1])

    def test_each_missing_field_is_named(self):
        self.assertIn("no `description`", p.parse_file(json.dumps({"session": LINK}), "b")[1])
        self.assertIn("no `session`", p.parse_file(json.dumps({"description": "x"}), "b")[1])
        self.assertIn("no `description`", p.parse_file(json.dumps({"session": LINK, "description": "  "}), "b")[1])

    def test_a_session_that_is_no_link_is_refused(self):
        bad = json.dumps({"session": "nope", "description": "x"})
        self.assertIn("not a https://claude.ai/code/session_", p.parse_file(bad, "b")[1])


class RenderTest(unittest.TestCase):
    build = p.build_section("succeeded", "a" * 40, "o/r", "https://x/run", "7", "18/12/2026 10:00:00",
                            "https://github.com/o/r/releases/download/t/app.apk")

    def test_a_good_description_has_the_link_text_session_and_build(self):
        body = p.render("o/r", "5", "app", {"session": LINK, "description": "Does a thing."}, None, self.build)
        lines = body.splitlines()
        self.assertEqual("📦 [Open in AppHub](https://www.lukeneedham.com/apphub/pr/app/5)", lines[0])
        self.assertIn("Does a thing.", body)
        self.assertIn(LINK, body)
        self.assertIn("**APK:** 📦 [Download](https://github.com/o/r/releases/download/t/app.apk)", body)

    def test_a_problem_replaces_the_text_and_keeps_the_rest(self):
        body = p.render("o/r", "5", "app", None, "`PRs/b/pr.json` is missing.", self.build)
        self.assertIn("This description cannot be made", body)
        self.assertIn("`PRs/b/pr.json` is missing.", body)
        self.assertNotIn(LINK, body)
        self.assertIn("Open in AppHub", body)
        self.assertIn("Build succeeded", body)

    def test_a_build_in_progress_keeps_the_stale_apk(self):
        text = p.build_section("building", "b" * 40, "o/r", old_apk="https://old.apk")
        self.assertIn("Build in progress", text)
        self.assertIn("**Previous APK:** [download](https://old.apk)", text)
        self.assertNotIn("**APK:**", text)

    def test_screenshots_are_images_of_the_commit(self):
        text = p.screenshots_section("o/r", "abc", ["02-B.png", "01-A.png", "notes.md"])
        self.assertLess(text.index("01-A.png"), text.index("02-B.png"))
        self.assertIn("https://github.com/o/r/raw/abc/docs/screenshots/01-A.png", text)
        self.assertNotIn("notes.md", text)
        self.assertIsNone(p.screenshots_section("o/r", "abc", []))


if __name__ == "__main__":
    unittest.main()
