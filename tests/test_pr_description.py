"""Tests for pr_description.py. Run: python3 -m unittest discover -s tests"""

import json
import unittest

import _paths  # noqa: F401
import pr_description as p

LINK = "https://claude.ai/code/session_011Hqj24o7cAXB4hME6KfJac"
GOOD = json.dumps({"type": "llm", "session": LINK, "description": "Does a thing.", "testing": ["Do it."]})


class ParseFileTest(unittest.TestCase):
    def test_a_good_file_is_read(self):
        data, problem = p.parse_file(GOOD, "claude/fix")
        self.assertIsNone(problem)
        self.assertEqual({"type": "llm", "automerge": False, "session": LINK, "description": "Does a thing.", "testing": ["Do it."]}, data)

    def test_a_missing_file_says_where_it_should_be(self):
        data, problem = p.parse_file(None, "claude/fix")
        self.assertIsNone(data)
        self.assertIn("`PRs/claude/fix/pr.json` is missing", problem)

    def test_a_file_that_is_not_json_says_so(self):
        self.assertIn("is not valid JSON", p.parse_file("{oops", "b")[1])

    def test_a_file_that_is_not_an_object_says_so(self):
        self.assertIn("must hold a JSON object", p.parse_file("[1]", "b")[1])

    def test_each_missing_field_is_named(self):
        self.assertIn("no `description`", p.parse_file(json.dumps({"type": "llm", "session": LINK}), "b")[1])
        self.assertIn("no `session`", p.parse_file(json.dumps({"type": "llm", "description": "x", "testing": ["Do it."]}), "b")[1])
        self.assertIn("no `description`", p.parse_file(json.dumps({"type": "llm", "session": LINK, "description": "  ", "testing": ["Do it."]}), "b")[1])

    def test_a_session_that_is_no_link_is_refused(self):
        bad = json.dumps({"type": "llm", "session": "nope", "description": "x", "testing": ["Do it."]})
        self.assertIn("not a https://claude.ai/code/session_", p.parse_file(bad, "b")[1])


class RenderTest(unittest.TestCase):
    build = p.build_section("succeeded", "a" * 40, "o/r", "https://x/run", "7", "18/12/2026 10:00:00",
                            "https://github.com/o/r/releases/download/t/app.apk")

    def test_a_good_description_has_the_link_text_session_and_build(self):
        body = p.render("o/r", "5", "app", {"type": "llm", "session": LINK, "description": "Does a thing.", "testing": ["Do it."]}, None, self.build)
        self.assertEqual("<!-- apphub-link -->\n📦 [Open in AppHub](https://www.lukeneedham.com/applink/apphub/pr/app/5)\n<!-- /apphub-link -->",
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


class IconTest(unittest.TestCase):
    CHANGE = {"kind": "modified", "before": "https://github.com/o/r/raw/main1/app-icon.png", "after": "https://github.com/o/r/raw/pr1/app-icon.png"}

    def data_of(self, text):
        return json.loads(p.PREVIEWS_DATA.search(text).group(1))

    def test_an_icon_change_is_a_change_of_the_previews_for_apphub(self):
        text = p.with_icon(None, self.CHANGE)
        self.assertEqual([{"name": "App icon", **self.CHANGE}], self.data_of(text))
        self.assertTrue(text.startswith(p.PREVIEWS_START) and text.endswith(p.PREVIEWS_END))
        self.assertLess(text.index("main1"), text.index("pr1"))

    def test_it_comes_first_among_the_changed_previews_and_keeps_them(self):
        block = "\n".join([p.PREVIEWS_START, "## Preview changes", "", "### Changed",
                            p.data_comment("previews-data", [{"name": "A · B", "kind": "modified", "before": "x", "after": "y"}]), p.PREVIEWS_END])
        text = p.with_icon(block, self.CHANGE)
        self.assertEqual(["App icon", "A · B"], [e["name"] for e in self.data_of(text)])
        self.assertIn("### Changed", text)
        self.assertEqual(1, text.count(p.PREVIEWS_END))

    def test_a_block_without_changes_gets_the_data_before_its_end(self):
        text = p.with_icon(p.PREVIEWS_START + "\nNo preview changed ✅\n" + p.PREVIEWS_END, self.CHANGE)
        self.assertEqual(["App icon"], [e["name"] for e in self.data_of(text)])
        self.assertTrue(text.endswith(p.PREVIEWS_END))

    def test_no_change_leaves_the_block_as_it_is(self):
        self.assertIsNone(p.with_icon(None, None))
        self.assertEqual("x", p.with_icon("x", None))

    def test_a_first_icon_is_new(self):
        text = p.with_icon(None, {"kind": "new", "before": None, "after": "https://a/b.png"})
        self.assertEqual([{"name": "App icon", "kind": "new", "before": None, "after": "https://a/b.png"}], self.data_of(text))
        self.assertNotIn("main →", text)

    def test_an_unchanged_icon_has_no_change(self):
        from unittest import mock
        gh = lambda *a: mock.Mock(returncode=0, stdout="same\n")  # noqa: E731
        with mock.patch.object(p, "gh", gh):
            self.assertIsNone(p.icon_change("o/r", "prsha"))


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
        body = p.render("o/r", "5", "site", {"type": "llm", "session": LINK, "description": "x", "testing": ["Do it."]}, None, "BUILD", previews="PREVIEWS", website="WEB")
        self.assertLess(body.index("BUILD"), body.index("WEB"))
        self.assertLess(body.index("WEB"), body.index("PREVIEWS"))


class GeneratedLineTest(unittest.TestCase):
    LINE = "🤖 Generated with [Claude Code](https://claude.com/claude-code)"

    def test_the_line_is_taken_out_of_the_text(self):
        self.assertEqual("Adds x.\n\n- one", p.strip_generated_line(f"Adds x.\n\n- one\n\n{self.LINE}\n"))

    def test_the_by_form_and_the_rule_before_it_go_too(self):
        self.assertEqual("Adds x.", p.strip_generated_line("Adds x.\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_"))

    def test_a_text_without_it_is_only_trimmed(self):
        self.assertEqual("Adds x.\n\nSecond.", p.strip_generated_line("  Adds x.\n\nSecond.\n"))

    def test_the_file_is_read_without_it(self):
        text = json.dumps({"type": "llm", "session": LINK, "description": f"Adds x.\n\n{self.LINE}", "testing": ["Do it."]})
        data, problem = p.parse_file(text, "b")
        self.assertIsNone(problem)
        self.assertEqual("Adds x.", data["description"])

    def test_a_description_of_nothing_else_is_a_problem(self):
        text = json.dumps({"type": "llm", "session": LINK, "description": self.LINE, "testing": ["Do it."]})
        data, problem = p.parse_file(text, "b")
        self.assertIsNone(data)
        self.assertIn("nothing in it", problem)

    def test_the_description_made_never_has_the_line(self):
        body = p.render("o/r", "1", "app", {"type": "llm", "session": LINK, "description": "x", "testing": ["Do it."]}, None, None)
        self.assertNotIn("Generated", body)


class ReadBodyTest(unittest.TestCase):
    def read(self, stdout):
        import subprocess
        from unittest import mock
        with mock.patch.object(p, "gh", return_value=subprocess.CompletedProcess([], 0, stdout, "")):
            return p.read_body("o/r", "1")

    def test_the_line_break_gh_adds_is_not_part_of_the_body(self):
        body = p.render("o/r", "1", "app", {"type": "llm", "session": LINK, "description": "x", "testing": ["Do it."]}, None, None)
        self.assertTrue(body.endswith("\n"))
        self.assertEqual(body, self.read(body + "\n"))

    def test_an_empty_body_is_empty(self):
        self.assertEqual("", self.read("\n"))


class ModifyTest(unittest.TestCase):
    def run_modify(self, reads, change=lambda b: b + "x"):
        """Runs modify with the descriptions GitHub answers with, in order; returns (result, what was written)."""
        from unittest import mock
        written = []
        with mock.patch.object(p, "read_body", side_effect=reads), \
                mock.patch.object(p, "write_body", side_effect=lambda r, n, b: written.append(b) or 0), \
                mock.patch.object(p.clock, "sleep"):
            return p.modify("o/r", "1", change), written

    def test_a_write_that_stays_is_done(self):
        self.assertEqual((0, ["ax"]), self.run_modify(["a", "ax"]))

    def test_a_write_that_was_replaced_is_made_again_on_the_newer_description(self):
        result, written = self.run_modify(["a", "other", "b", "bx"])
        self.assertEqual((0, ["ax", "bx"]), (result, written))

    def test_no_write_is_made_when_nothing_changes(self):
        self.assertEqual((0, []), self.run_modify(["a"], lambda b: b))

    def test_it_gives_up_when_it_is_always_replaced(self):
        result, written = self.run_modify(["a", "z"] * 5)
        self.assertEqual((1, 5), (result, len(written)))

    def test_a_description_that_cannot_be_read_fails(self):
        self.assertEqual((1, []), self.run_modify([None]))


SHA = "a" * 40
OLD = "b" * 40


def check(conclusion, started="2026-12-18T09:14:45Z", status="completed", run=77, name="android / build / build"):
    return {"name": name, "status": status, "conclusion": conclusion, "started_at": started,
            "completed_at": "2026-12-18T09:17:42Z", "html_url": f"https://github.com/o/r/actions/runs/{run}/job/1"}


def fake_github(checks, commits=(OLD, SHA), releases=()):
    """A `get` answering with [checks] (a dict of commit to its check runs), the commits of the PR and the releases."""
    def get(path):
        if "/pulls/" in path:
            return [{"sha": c} for c in commits]
        if "/check-runs" in path:
            return {"check_runs": checks.get(path.split("/commits/")[1].split("/")[0], [])}
        if "/actions/runs/" in path:
            return {"run_number": int(path.rsplit("/", 1)[1]), "run_attempt": 2}
        if "/releases" in path:
            return list(releases)
        raise AssertionError(path)
    return get


def release(tag, created="2026-12-18T09:00:00Z", apk=True):
    return {"tag_name": tag, "created_at": created,
            "assets": [{"name": "app-debug.apk", "browser_download_url": f"https://github.com/o/r/releases/download/{tag}/app-debug.apk"}] if apk else []}


class BuildOfTest(unittest.TestCase):
    def build(self, checks, **kwargs):
        return p.build_of("o/r", "5", "claude/x", SHA, fake_github(checks, **kwargs))

    def test_a_finished_build_has_its_run_and_its_apk_from_the_release_of_the_run(self):
        info = self.build({SHA: [check("success")]}, releases=[release("claude-x-77-2")])
        self.assertEqual(("succeeded", SHA, 77, "claude-x-77-2"), (info["state"], info["sha"], info["run_number"], info["tag"]))
        self.assertEqual("https://github.com/o/r/releases/download/claude-x-77-2/app-debug.apk", info["apk_url"])
        self.assertEqual("18/12/2026 09:17:42 UTC", info["time"])

    def test_a_build_that_is_not_finished_is_in_progress_and_keeps_the_previous_apk(self):
        info = self.build({SHA: [check(None, status="in_progress")]},
                          releases=[release("claude-x-70-1", "2026-12-17T00:00:00Z"), release("claude-x-60-1", "2026-12-16T00:00:00Z"),
                                    release("other-5-1", "2026-12-18T00:00:00Z")])
        self.assertEqual("building", info["state"])
        self.assertIn("claude-x-70-1", info["old_apk"])

    def test_a_build_whose_apk_is_out_has_succeeded_before_its_job_ends(self):
        info = self.build({SHA: [check(None, status="in_progress")]}, releases=[release("claude-x-77-2", "2026-12-18T09:16:00Z")])
        self.assertEqual(("succeeded", "18/12/2026 09:16:00 UTC"), (info["state"], info["time"]))
        self.assertIn("claude-x-77-2/app-debug.apk", info["apk_url"])

    def test_failed_and_cancelled_checks_are_failed_and_cancelled(self):
        self.assertEqual("failed", self.build({SHA: [check("failure")]})["state"])
        self.assertEqual("cancelled", self.build({SHA: [check("cancelled")]})["state"])

    def test_a_commit_that_was_not_built_shows_the_build_of_the_commit_before(self):
        info = self.build({SHA: [check("skipped")], OLD: [check("success", run=60)]}, releases=[release("claude-x-60-2")])
        self.assertEqual((OLD, "succeeded"), (info["sha"], info["state"]))

    def test_the_newest_check_of_a_rerun_job_counts(self):
        info = self.build({SHA: [check("failure", "2026-12-18T09:00:00Z"), check("success", "2026-12-18T10:00:00Z")]})
        self.assertEqual("succeeded", info["state"])

    def test_no_build_at_all_is_none(self):
        self.assertIsNone(self.build({}))
        self.assertIsNone(self.build({SHA: [check("success", name="android / conventions")]}))

    def test_the_description_that_is_there_is_not_an_input(self):
        import inspect
        self.assertNotIn("read_body", inspect.getsource(p.description_of))
        self.assertNotIn("extract_block", inspect.getsource(p.description_of))


class UpdateTest(unittest.TestCase):
    def test_the_description_is_made_whole_whatever_is_there_and_written_once(self):
        import argparse
        from unittest import mock
        args = argparse.Namespace(repo="o/r", pr="5", branch="claude/x", sha=SHA, app_id="x", web=False)
        get = fake_github({SHA: [check("success")]}, releases=[release("claude-x-77-2")])
        written = []
        with mock.patch.object(p, "read_file", return_value=GOOD), mock.patch.object(p, "read_screenshots", return_value=[]), mock.patch.object(p, "icon_change", return_value=None), \
                mock.patch.object(p, "previews_block", return_value="<!-- previews-diff -->\nP\n" + p.PREVIEWS_END), \
                mock.patch.object(p, "api", get), \
                mock.patch.object(p, "write_body", side_effect=lambda r, n, b: written.append(b) or 0), \
                mock.patch.object(p, "read_body", side_effect=lambda r, n: written[-1] if written else "an old description"):
            self.assertEqual(0, p.update(args))
        self.assertEqual(1, len(written))
        for part in ("Build succeeded", "claude-x-77-2/app-debug.apk", p.PREVIEWS_END, "Does a thing.", "pr/x/5"):
            self.assertIn(part, written[0])
        self.assertNotIn("an old description", written[0])


class DemosTest(unittest.TestCase):
    """The block about the demo videos, made from the manifest CI published on the `demos` branch of the app."""
    SHA7 = "a" * 40
    CLIP = {"test": "SampleFlowTest.favouriteAFruitAndFindItAgain", "testId": "x.SampleFlowTest#favouriteAFruitAndFindItAgain",
            "demo": "Favourite a fruit", "file": "SampleFlowTest.favouriteAFruitAndFindItAgain/favourite-a-fruit.mp4", "durationSec": 12.4, "steps": 5,
            "timeline": "SampleFlowTest.favouriteAFruitAndFindItAgain/favourite-a-fruit.json"}

    def manifest(self, commit=None, clips=None, pr=5):
        return {"version": 1, "pr": pr, "commit": commit or self.SHA7, "repo": "o/r", "clips": [self.CLIP] if clips is None else clips}

    def test_each_clip_is_a_link_with_its_duration_and_the_commit_is_named(self):
        text = p.demos_section("o/r", "5", self.SHA7, self.manifest())
        self.assertTrue(text.startswith("<!-- demos -->\n### 🎬 Demos\n"))
        self.assertTrue(text.endswith("<!-- /demos -->"))
        self.assertIn("Recordings of the code of the PR at [`aaaaaaa`](https://github.com/o/r/commit/" + self.SHA7 + ").", text)
        self.assertIn("- 🎬 [SampleFlowTest.favouriteAFruitAndFindItAgain: Favourite a fruit]"
                      "(https://github.com/o/r/raw/demos/demos/5/SampleFlowTest.favouriteAFruitAndFindItAgain/favourite-a-fruit.mp4) (12 s)", text)
        self.assertNotIn("out of date", text)

    def test_apphub_gets_a_hidden_line_of_data(self):
        text = p.demos_section("o/r", "5", self.SHA7, self.manifest())
        line = next(l for l in text.splitlines() if l.startswith("<!-- demos-data: "))
        self.assertTrue(line.endswith(" -->"))
        data = json.loads(line[len("<!-- demos-data: "):-len(" -->")])
        self.assertEqual({"version": 1, "pr": 5, "commit": self.SHA7, "clips": [
            {"test": self.CLIP["test"], "demo": "Favourite a fruit", "durationSec": 12.4,
             "url": "https://github.com/o/r/raw/demos/demos/5/" + self.CLIP["file"],
             "timeline": "https://github.com/o/r/raw/demos/demos/5/SampleFlowTest.favouriteAFruitAndFindItAgain/favourite-a-fruit.json"}]}, data)

    def test_a_clip_of_a_manifest_without_timelines_has_no_timeline_key(self):
        clip = {k: v for k, v in self.CLIP.items() if k != "timeline"}
        text = p.demos_section("o/r", "5", self.SHA7, self.manifest(clips=[clip]))
        line = next(l for l in text.splitlines() if l.startswith("<!-- demos-data: "))
        self.assertNotIn("timeline", json.loads(line[len("<!-- demos-data: "):-len(" -->")])["clips"][0])

    def test_the_visible_block_does_not_link_the_timeline(self):
        visible = p.demos_section("o/r", "5", self.SHA7, self.manifest()).split("<!-- demos-data:")[0]
        self.assertNotIn(".json", visible)

    def test_a_commit_that_is_not_the_head_says_the_video_may_be_out_of_date(self):
        text = p.demos_section("o/r", "5", "b" * 40, self.manifest())
        self.assertIn("⚠️ The head of the PR is now [`bbbbbbb`](https://github.com/o/r/commit/" + "b" * 40 + "): the videos may be out of date.", text)

    def test_no_clip_or_another_pr_or_another_version_is_no_block(self):
        self.assertIsNone(p.demos_section("o/r", "5", self.SHA7, self.manifest(clips=[])))
        self.assertIsNone(p.demos_section("o/r", "5", self.SHA7, self.manifest(pr=6)))
        self.assertIsNone(p.demos_section("o/r", "5", self.SHA7, {**self.manifest(), "version": 2}))
        self.assertIsNone(p.demos_section("o/r", "5", self.SHA7, self.manifest(clips=[{"test": "A.b"}])))
        self.assertIsNone(p.demos_section("o/r", "5", self.SHA7, None))
        self.assertIsNone(p.demos_section("o/r", "5", self.SHA7, ["not", "a", "manifest"]))

    def test_a_title_cannot_break_the_link_or_the_comment(self):
        clip = {**self.CLIP, "demo": "Find [it] --> <b>x</b>\nnow"}
        text = p.demos_section("o/r", "5", self.SHA7, self.manifest(clips=[clip]))
        self.assertIn(r"Find \[it\] --\> \<b\>x\</b\> now", text)
        data_line = next(l for l in text.splitlines() if l.startswith("<!-- demos-data: "))
        self.assertEqual(1, data_line.count("-->"))

    def test_the_manifest_is_read_from_the_demos_branch_and_a_missing_one_is_none(self):
        import base64
        asked = []

        def get(path):
            asked.append(path)
            return {"content": base64.b64encode(json.dumps(self.manifest()).encode()).decode()}

        self.assertEqual(self.manifest(), p.read_demos_manifest("o/r", "5", get))
        self.assertEqual(["/repos/o/r/contents/demos/5/manifest.json?ref=demos"], asked)

        def missing(path):
            raise RuntimeError("404 Not Found")

        self.assertIsNone(p.read_demos_manifest("o/r", "5", missing))
        self.assertIsNone(p.read_demos_manifest("o/r", "5", lambda path: {"content": base64.b64encode(b"not json").decode()}))
        self.assertIsNone(p.demos_block("o/r", "5", self.SHA7, missing))

    def test_the_block_comes_after_the_previews_and_before_the_screenshots(self):
        body = p.render("o/r", "5", "x", {"type": "llm", "session": LINK, "description": "x", "testing": ["Do it."]}, None, "BUILD",
                        previews="PREVIEWS", demos="DEMOS", screenshots="SHOTS")
        self.assertLess(body.index("PREVIEWS"), body.index("DEMOS"))
        self.assertLess(body.index("DEMOS"), body.index("SHOTS"))

    def test_an_app_without_demos_gets_the_description_it_got_before(self):
        import argparse
        from unittest import mock
        args = argparse.Namespace(repo="o/r", pr="5", branch="claude/x", sha=SHA, app_id="x", web=False)
        get = fake_github({SHA: [check("success")]}, releases=[release("claude-x-77-2")])
        with mock.patch.object(p, "read_file", return_value=GOOD), mock.patch.object(p, "read_screenshots", return_value=[]), \
                mock.patch.object(p, "icon_change", return_value=None), mock.patch.object(p, "previews_block", return_value=None):
            body, _ = p.description_of(args, get)
        self.assertNotIn("demos", body)


class PlainTest(unittest.TestCase):
    """ci-workflows is no app: its description is the text and the session link, with no AppHub link, build, previews or screenshots."""

    def test_without_an_app_id_there_is_no_apphub_link(self):
        data, _ = p.parse_file(GOOD, "claude/x")
        body = p.render("o/r", "5", None, data, None, None)
        self.assertNotIn("AppHub", body)
        self.assertNotIn(p.APPHUB_START, body)
        self.assertIn("Does a thing.", body)

    def test_without_an_app_id_nothing_is_asked_of_the_build_or_the_screenshots(self):
        import argparse
        from unittest import mock
        args = argparse.Namespace(repo="o/r", pr="5", branch="claude/x", sha=SHA, app_id=None, web=False)
        with mock.patch.object(p, "read_file", return_value=GOOD), \
                mock.patch.object(p, "build_of", side_effect=AssertionError("asked for a build")), \
                mock.patch.object(p, "read_screenshots", side_effect=AssertionError("asked for screenshots")):
            body, problem = p.description_of(args)
        self.assertIsNone(problem)
        self.assertNotIn("AppHub", body)
        self.assertIn("Does a thing.", body)


class TypeTest(unittest.TestCase):
    CI = json.dumps({"type": "ci", "description": "Keeps this repo in line."})

    def test_a_file_without_a_type_is_refused_and_is_not_taken_for_a_claude_pr(self):
        data, problem = p.parse_file(json.dumps({"session": LINK, "description": "x"}), "b")
        self.assertIsNone(data)
        self.assertIn("no `type`", problem)
        self.assertIn("required", problem)

    def test_a_ci_pr_needs_a_description_and_no_session(self):
        data, problem = p.parse_file(self.CI, "sync/ci-workflows")
        self.assertEqual(({"type": "ci", "automerge": False, "description": "Keeps this repo in line."}, None), (data, problem))

    def test_a_ci_pr_has_no_session_footer_and_says_its_type(self):
        data, _ = p.parse_file(self.CI, "b")
        body = p.render("o/r", "5", "x", data, None, None)
        self.assertNotIn("session", body.replace("<!-- pr-type -->", ""))
        self.assertNotIn("Claude Code", body)
        self.assertIn("<!-- pr-type -->\nci\n<!-- /pr-type -->", body)
        self.assertIn("Keeps this repo in line.", body)

    def test_the_type_of_an_llm_pr_is_in_its_description_too(self):
        data, _ = p.parse_file(GOOD, "b")
        self.assertIn("<!-- pr-type -->\nllm\n<!-- /pr-type -->", p.render("o/r", "5", "x", data, None, None))

    def test_an_unknown_type_names_the_types(self):
        _, problem = p.parse_file(json.dumps({"type": "robot", "description": "x"}), "b")
        self.assertIn("`robot`", problem)
        self.assertIn("`ci`", problem)

    def test_an_llm_pr_needs_testing_steps_and_they_are_rendered(self):
        _, problem = p.parse_file(json.dumps({"type": "llm", "session": LINK, "description": "x"}), "b")
        self.assertIn("no `testing`", problem)
        data, _ = p.parse_file(GOOD, "b")
        body = p.render("o/r", "5", "app", data, None, None)
        self.assertIn("<!-- testing -->\n### 🧪 How to test\n\n1. Do it.\n\n<!-- testing-data: [\"Do it.\"] -->\n<!-- /testing -->", body)

    def test_the_testing_steps_are_a_list_of_distinct_strings(self):
        def problem(testing):
            return p.parse_file(json.dumps({"type": "llm", "session": LINK, "description": "x", "testing": testing}), "b")[1]
        for bad in ("1. Do it.", [], [""], ["a", 3], ["a", " a "]):
            self.assertIsNotNone(problem(bad), bad)
        data, none = p.parse_file(json.dumps({"type": "llm", "session": LINK, "description": "x", "testing": [" Open it ", "Tap it"]}), "b")
        self.assertIsNone(none)
        self.assertEqual(["Open it", "Tap it"], data["testing"])
        body = p.render("o/r", "5", "app", data, None, None)
        self.assertIn("1. Open it\n2. Tap it", body)
        self.assertIn('<!-- testing-data: ["Open it","Tap it"] -->', body)

    def test_a_ci_pr_has_no_testing_block(self):
        data, _ = p.parse_file(json.dumps({"type": "ci", "description": "x"}), "b")
        self.assertNotIn("<!-- testing -->", p.render("o/r", "5", "app", data, None, None))

    def test_an_llm_pr_still_needs_its_session(self):
        _, problem = p.parse_file(json.dumps({"type": "llm", "description": "x", "testing": ["Do it."]}), "b")
        self.assertIn("`session`", problem)

    def test_a_ci_or_llm_pr_may_ask_to_be_merged(self):
        ok = json.dumps({"type": "ci", "automerge": True, "description": "x"})
        self.assertTrue(p.parse_file(ok, "b")[0]["automerge"])
        llm = json.dumps({"type": "llm", "automerge": True, "session": LINK, "description": "x", "testing": ["Do it."]})
        self.assertEqual((True, None), (p.parse_file(llm, "b")[0]["automerge"], p.parse_file(llm, "b")[1]))
        _, problem = p.parse_file(json.dumps({"type": "ci", "automerge": "yes", "description": "x"}), "b")
        self.assertIn("true or false", problem)

    def test_a_file_that_is_missing_fails_for_every_pr_even_those_of_ci(self):
        self.assertIsNotNone(p.parse_file(None, "sync/ci-workflows")[1])

    def test_the_file_of_a_ci_pr_is_written_for_it(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            path = p.write_ci_file(d, "sync/ci-workflows", "Text.\n")
            self.assertEqual("PRs/sync/ci-workflows/pr.json", path)
            self.assertEqual(({"type": "ci", "automerge": True, "description": "Text."}, None), p.parse_file((Path(d) / path).read_text(), "sync/ci-workflows"))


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
        self.assertEqual(1, self.check(json.dumps({"type": "llm", "session": LINK})))


class CheckForeignFiles(unittest.TestCase):
    """`check` fails a PR that changes the pr.json of another PR."""

    def run_check(self, files):
        import argparse
        from unittest import mock

        args = argparse.Namespace(repo="o/r", pr="5", branch="claude/x", sha=SHA)
        with mock.patch.object(p, "read_file", return_value=GOOD), mock.patch.object(p, "changed_files", return_value=files):
            return p.check(args)

    def test_only_its_own_file_passes(self):
        self.assertEqual(0, self.run_check(["app/A.kt", "PRs/claude/x/pr.json"]))

    def test_the_file_of_another_pr_fails(self):
        self.assertEqual(1, self.run_check(["PRs/claude/x/pr.json", "PRs/claude/y/pr.json"]))

    def test_a_listing_that_failed_does_not_fail_the_pr(self):
        self.assertEqual(0, self.run_check(None))


class RecheckTest(unittest.TestCase):
    """The rules of pr.json may change while a PR is open: its description is then made again with a problem, and its check must fail."""

    OLD = json.dumps({"type": "llm", "session": LINK, "description": "Does a thing."})

    def test_a_file_that_is_wrong_now_is_a_problem(self):
        from unittest import mock
        with mock.patch.object(p, "read_file", return_value=self.OLD):
            self.assertIn("testing", p.problem_of("o/r", "claude/x", SHA))
        with mock.patch.object(p, "read_file", return_value=GOOD):
            self.assertIsNone(p.problem_of("o/r", "claude/x", SHA))

    def gh(self, runs, jobs, calls):
        import subprocess

        def fake(*args):
            calls.append(args)
            if "-X" in args:
                return subprocess.CompletedProcess([], 0, "", "")
            return subprocess.CompletedProcess([], 0, json.dumps(jobs if "jobs" in args[1] else runs), "")
        return fake

    def rerun(self, runs, jobs):
        from unittest import mock
        calls = []
        with mock.patch.object(p, "gh", self.gh(runs, jobs, calls)):
            return p.rerun_check("o/r", SHA), calls

    JOBS = [
        {"id": 1, "name": "android / build / build", "conclusion": "success"},
        {"id": 2, "name": "android / description-final", "conclusion": "success"},
        {"id": 3, "name": "android / description", "conclusion": "success"},
    ]

    def test_only_the_description_job_is_run_again(self):
        started, calls = self.rerun([{"id": 9, "status": "completed"}], self.JOBS)
        self.assertTrue(started)
        self.assertEqual(("api", "-X", "POST", "repos/o/r/actions/jobs/3/rerun"), calls[-1])

    def test_a_job_that_failed_already_or_a_run_still_going_is_left_alone(self):
        failed = [dict(j, conclusion="failure") if j["id"] == 3 else j for j in self.JOBS]
        self.assertFalse(self.rerun([{"id": 9, "status": "completed"}], failed)[0])
        started, calls = self.rerun([{"id": 9, "status": "in_progress"}], self.JOBS)
        self.assertFalse(started)
        self.assertFalse(any("-X" in c for c in calls))

    def test_no_run_means_nothing_to_run_again(self):
        self.assertFalse(self.rerun([], [])[0])


if __name__ == "__main__":
    unittest.main()
