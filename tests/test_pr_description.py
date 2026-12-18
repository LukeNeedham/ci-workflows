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
        self.assertEqual("<!-- apphub-link -->\n📦 [Open in AppHub](https://www.lukeneedham.com/apphub/pr/app/5)\n<!-- /apphub-link -->",
                         p.extract_block(body, p.APPHUB_START, p.APPHUB_END))
        self.assertTrue(body.startswith(p.APPHUB_START))
        self.assertEqual("<!-- description -->\nDoes a thing.\n<!-- /description -->", p.extract_block(body, p.TEXT_START, p.TEXT_END))
        self.assertEqual(f"<!-- session -->\n{LINK}\n<!-- /session -->", p.extract_block(body, p.SESSION_START, p.SESSION_END))
        self.assertIn("**APK:** 📦 [Download](https://github.com/o/r/releases/download/t/app.apk)", body)

    def test_a_problem_replaces_the_text_and_keeps_the_rest(self):
        body = p.render("o/r", "5", "app", None, "`PRs/b/pr.json` is missing.", self.build)
        self.assertIn(p.PROBLEM_START, body)
        self.assertIsNone(p.extract_block(body, p.TEXT_START, p.TEXT_END))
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


class DataTest(unittest.TestCase):
    def data_of(self, text, name):
        start = text.index(f"<!-- {name}: ") + len(f"<!-- {name}: ")
        return json.loads(text[start:text.index(" -->", start)])

    def test_the_build_has_its_data_for_apphub(self):
        text = p.build_section("succeeded", "a" * 40, "o/r", "https://x/run", "7", "18/12/2026 10:00:00", "https://x/a.apk", "https://x/old.apk")
        self.assertEqual({"state": "succeeded", "commit": "a" * 40, "apk": "https://x/a.apk", "run": "https://x/run",
                          "time": "18/12/2026 10:00:00", "previousApk": None}, self.data_of(text, "build-data"))

    def test_a_build_in_progress_has_only_the_previous_apk(self):
        text = p.build_section("building", "b" * 40, "o/r", old_apk="https://x/old.apk")
        data = self.data_of(text, "build-data")
        self.assertEqual("building", data["state"])
        self.assertIsNone(data["apk"])
        self.assertEqual("https://x/old.apk", data["previousApk"])

    def test_a_greater_than_sign_cannot_end_the_comment(self):
        self.assertNotIn(">", p.data_comment("d", {"a": "-->"})[:-4])


class BlocksTest(unittest.TestCase):
    def test_a_block_is_found_between_its_markers(self):
        body = "text\n<!-- previews-diff -->\nA\n<!-- /previews-diff -->\nmore"
        self.assertEqual("<!-- previews-diff -->\nA\n<!-- /previews-diff -->", p.extract_block(body, p.PREVIEWS_START, p.PREVIEWS_END))
        self.assertIsNone(p.extract_block("nothing", p.PREVIEWS_START, p.PREVIEWS_END))
        self.assertIsNone(p.extract_block(None, p.PREVIEWS_START, p.PREVIEWS_END))
        self.assertIsNone(p.extract_block("<!-- previews-diff --> but no end", p.PREVIEWS_START, p.PREVIEWS_END))

    def test_replacing_a_block_leaves_the_rest_alone(self):
        body = "head\n\n<!-- previews-diff -->\nold\n<!-- /previews-diff -->\n\ntail\n"
        new = "<!-- previews-diff -->\nnew\n<!-- /previews-diff -->"
        self.assertEqual("head\n\n" + new + "\n\ntail\n", p.replace_block(body, p.PREVIEWS_START, p.PREVIEWS_END, new))

    def test_a_block_that_is_not_there_is_appended(self):
        new = "<!-- previews-diff -->\nnew\n<!-- /previews-diff -->"
        self.assertEqual("head\n\n" + new + "\n", p.replace_block("head", p.PREVIEWS_START, p.PREVIEWS_END, new))
        self.assertEqual(new + "\n", p.replace_block("", p.PREVIEWS_START, p.PREVIEWS_END, new))

    def test_the_sections_have_their_markers(self):
        self.assertTrue(p.build_section("failed", "a" * 40, "o/r").startswith(p.BUILD_START))
        self.assertTrue(p.build_section("failed", "a" * 40, "o/r").endswith(p.BUILD_END))
        self.assertTrue(p.screenshots_section("o/r", "abc", ["a.png"]).endswith(p.SHOTS_END))
        self.assertEqual("<!-- web-preview-link -->\n### 🌐 Preview\n<!-- /web-preview-link -->", p.website_section("### 🌐 Preview\n"))

    def test_the_website_preview_comes_after_the_build_and_before_the_previews(self):
        body = p.render("o/r", "5", "site", {"session": LINK, "description": "x"}, None, "BUILD", previews="PREVIEWS", website="WEB")
        self.assertLess(body.index("BUILD"), body.index("WEB"))
        self.assertLess(body.index("WEB"), body.index("PREVIEWS"))


class CheckTest(unittest.TestCase):
    def check(self, text):
        import argparse
        from unittest import mock
        args = argparse.Namespace(repo="o/r", branch="b", sha="abc")
        with mock.patch.object(p, "read_file", return_value=text):
            return p.check(args)

    def test_a_good_file_passes(self):
        self.assertEqual(0, self.check(GOOD))

    def test_a_missing_or_wrong_file_fails_the_step(self):
        self.assertEqual(1, self.check(None))
        self.assertEqual(1, self.check("{oops"))
        self.assertEqual(1, self.check(json.dumps({"session": LINK})))


if __name__ == "__main__":
    unittest.main()
