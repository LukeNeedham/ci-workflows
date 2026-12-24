import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import api_diff  # noqa: E402
import bump_common as b  # noqa: E402
import common_migration as m  # noqa: E402
import ghactions  # noqa: E402

REPO = "LukeNeedham/PoetryBook"


def notes(*items):
    return f"{m.BEGIN}\nThis release changes the public API:\n\n" + "\n".join(f"- `{i}`" for i in items) + f"\n\n{m.END}\n\n## What's Changed\n* a thing"


RELEASES = [
    {"tag_name": "common-3.0.0", "html_url": "https://r/3", "body": notes("Logger.log removed")},
    {"tag_name": "common-2.1.0", "html_url": "https://r/21", "body": "## What's Changed\n* added a thing"},
    {"tag_name": "common-2.0.0", "html_url": "https://r/2", "body": notes("DebugKit.init changed")},
    {"tag_name": "common-1.3.0", "html_url": "https://r/13", "body": notes("must not be listed")},
    {"tag_name": "v-other", "body": notes("not ours")},
]


class FakeGitHub:
    """The calls of one repo, answered from [issues] and recorded."""

    def __init__(self, issues=None, label_exists=False):
        self.issues = issues or []
        self.label_exists = label_exists
        self.calls = []

    def __call__(self, method, path, body=None):
        self.calls.append((method, path, body))
        if method == "GET" and "/issues?" in path:
            return self.issues
        if method == "POST" and path.endswith("/labels") and self.label_exists:
            raise RuntimeError(f"POST {path} returned 422: already_exists")
        if method == "POST" and path.endswith("/issues"):
            return {"number": 7, "html_url": f"https://github.com/{REPO}/issues/7"}
        return {}

    def of(self, method, suffix):
        return [c for c in self.calls if c[0] == method and c[1].endswith(suffix)]


def issue(number=7, title=None, body=None, **extra):
    return {"number": number, "html_url": f"https://github.com/{REPO}/issues/{number}", "title": title or m.title("1.3.0", "2.0.0"),
            "body": body if body is not None else m.body("1.3.0", "2.0.0", []), **extra}


class Sections(unittest.TestCase):
    def test_the_breaking_changes_of_every_release_after_the_apps_and_up_to_the_target_are_listed_oldest_first(self):
        found = m.breaking_sections(RELEASES, "1.3.0", "3.0.0")
        self.assertEqual(["2.0.0", "3.0.0"], [v for v, _, _ in found])
        self.assertIn("DebugKit.init changed", found[0][2])
        self.assertNotIn("What's Changed", found[0][2])

    def test_a_release_without_the_markers_and_one_beyond_the_target_are_left_out(self):
        self.assertEqual(["2.0.0"], [v for v, _, _ in m.breaking_sections(RELEASES, "1.3.0", "2.1.0")])
        self.assertEqual([], m.breaking_sections(RELEASES, "3.0.0", "3.0.0"))
        self.assertEqual([], m.breaking_sections(None, "1.0.0", "2.0.0"))


class Texts(unittest.TestCase):
    def test_the_title_names_both_versions_and_says_what_it_is(self):
        self.assertEqual("[common migration] Update common 1.3.0 → 2.0.0 (breaking)", m.title("1.3.0", "2.0.0"))

    def test_the_body_has_the_marker_the_steps_and_the_changes(self):
        text = m.body("1.3.0", "3.0.0", m.breaking_sections(RELEASES, "1.3.0", "3.0.0"))
        for expected in (m.MARKER, 'common = "3.0.0"', "Fixes #", "update-apps-common", "### common 2.0.0", "### common 3.0.0", "Logger.log removed"):
            self.assertIn(expected, text)

    def test_a_release_made_by_hand_has_no_list_and_the_body_says_to_read_the_releases(self):
        self.assertIn("list no breaking changes", m.body("1.3.0", "2.0.0", []))


class EnsureIssue(unittest.TestCase):
    def test_an_app_without_an_issue_gets_one_with_the_label(self):
        gh = FakeGitHub()
        result = m.ensure_issue(gh, REPO, "1.3.0", "2.0.0", RELEASES)
        self.assertIn("opened the migration issue https://github.com/LukeNeedham/PoetryBook/issues/7", result)
        self.assertEqual(1, len([c for c in gh.calls if c[0] == "POST" and c[1] == f"/repos/{REPO}/labels"]))
        created = gh.of("POST", f"/repos/{REPO}/issues")[0][2]
        self.assertEqual([m.LABEL], created["labels"])
        self.assertEqual(m.title("1.3.0", "2.0.0"), created["title"])
        self.assertIn(m.MARKER, created["body"])

    def test_a_label_that_exists_is_fine(self):
        gh = FakeGitHub(label_exists=True)
        self.assertIn("opened", m.ensure_issue(gh, REPO, "1.3.0", "2.0.0", RELEASES))

    def test_another_error_of_the_label_is_raised(self):
        gh = FakeGitHub()
        gh_call = gh.__call__

        def failing(method, path, body=None):
            if path.endswith("/labels"):
                raise RuntimeError("POST /labels returned 403: no")
            return gh_call(method, path, body)
        with self.assertRaises(RuntimeError):
            m.ensure_issue(failing, REPO, "1.3.0", "2.0.0", RELEASES)

    def test_an_issue_that_is_up_to_date_is_left_alone(self):
        current = issue(title=m.title("1.3.0", "2.0.0"), body=m.body("1.3.0", "2.0.0", m.breaking_sections(RELEASES, "1.3.0", "2.0.0")))
        gh = FakeGitHub([current])
        self.assertIn("kept the migration issue", m.ensure_issue(gh, REPO, "1.3.0", "2.0.0", RELEASES))
        self.assertEqual([], [c for c in gh.calls if c[0] in ("PATCH", "POST")])

    def test_a_newer_breaking_release_changes_the_same_issue_and_says_so(self):
        gh = FakeGitHub([issue()])
        result = m.ensure_issue(gh, REPO, "1.3.0", "3.0.0", RELEASES)
        self.assertIn("updated the migration issue", result)
        patch = gh.of("PATCH", "/issues/7")[0][2]
        self.assertEqual(m.title("1.3.0", "3.0.0"), patch["title"])
        self.assertIn("### common 2.0.0", patch["body"])
        self.assertIn("### common 3.0.0", patch["body"])
        comment = gh.of("POST", "/issues/7/comments")[0][2]["body"]
        self.assertIn("3.0.0", comment)
        self.assertIn("2.0.0", comment)
        self.assertEqual([], gh.of("POST", f"/repos/{REPO}/issues"))  # no second issue

    def test_an_issue_that_lost_its_label_is_still_found_and_updated_not_duplicated(self):
        gh = FakeGitHub([issue(7, labels=[])])
        result = m.ensure_issue(gh, REPO, "1.3.0", "3.0.0", RELEASES)
        self.assertIn("updated", result)
        self.assertEqual([], gh.of("POST", "/issues"))

    def test_the_label_is_set_again_after_the_issue_is_created(self):
        gh = FakeGitHub()
        m.ensure_issue(gh, REPO, "1.3.0", "2.0.0", RELEASES)
        self.assertEqual({"labels": [m.LABEL]}, gh.of("POST", "/issues/7/labels")[0][2])

    def test_a_labelled_issue_without_the_marker_or_a_pull_request_is_not_ours(self):
        gh = FakeGitHub([issue(7, body="a person's own issue"), issue(8, pull_request={"url": "x"})])
        self.assertIn("opened", m.ensure_issue(gh, REPO, "1.3.0", "2.0.0", RELEASES))

    def test_duplicates_are_closed_and_the_first_is_kept(self):
        gh = FakeGitHub([issue(7), issue(9)])
        result = m.ensure_issue(gh, REPO, "1.3.0", "2.0.0", RELEASES)
        self.assertIn("closed the duplicate #9", result)
        self.assertEqual({"state": "closed", "state_reason": "not_planned"}, gh.of("PATCH", "/issues/9")[0][2])


class CloseIssues(unittest.TestCase):
    def test_an_app_that_has_caught_up_has_its_issue_closed_with_a_comment(self):
        gh = FakeGitHub([issue(7)])
        self.assertIn("closed the migration issue #7", m.close_issues(gh, REPO, "2.0.0"))
        self.assertEqual({"state": "closed", "state_reason": "completed"}, gh.of("PATCH", "/issues/7")[0][2])
        self.assertIn("2.0.0", gh.of("POST", "/issues/7/comments")[0][2]["body"])

    def test_nothing_to_close_is_none_and_a_persons_issue_is_not_closed(self):
        self.assertIsNone(m.close_issues(FakeGitHub(), REPO, "2.0.0"))
        gh = FakeGitHub([issue(7, body="mine")])
        self.assertIsNone(m.close_issues(gh, REPO, "2.0.0"))
        self.assertEqual([], gh.of("PATCH", "/issues/7"))


class ReleaseNotes(unittest.TestCase):
    RESULT = {"kind": "major", "removed": ["[common.api] a/B: public final fun c ()V"], "added": [], "breaking": []}

    def test_a_major_release_carries_its_breaking_changes_between_the_markers(self):
        text = api_diff.release_notes(self.RESULT, "major")
        self.assertIn(m.BEGIN, text)
        self.assertIn(m.END, text)
        self.assertEqual(1, len(m.breaking_sections([{"tag_name": "common-2.0.0", "body": text}], "1.0.0", "2.0.0")))

    def test_the_other_kinds_carry_nothing(self):
        for kind in ("minor", "patch", "none"):
            self.assertEqual("", api_diff.release_notes(self.RESULT, kind))


class Wiring(unittest.TestCase):
    def test_a_dry_run_says_what_it_would_do_and_calls_nothing(self):
        app = {"repo": REPO}
        self.assertIn("would open or update", b.migration_note(app, "1.3.0", "2.0.0", "t", True, [], breaking=True))
        self.assertIn("would close", b.migration_note(app, "2.0.0", "2.0.0", "t", True, [], breaking=False))

    def test_an_issue_that_cannot_be_made_is_said_and_does_not_raise(self):
        with mock.patch.object(b, "api", side_effect=RuntimeError("GET /issues returned 403: Resource not accessible")):
            text = b.migration_note({"repo": REPO}, "1.3.0", "2.0.0", "t", False, [], breaking=True)
        self.assertIn("COULD NOT UPDATE ITS MIGRATION ISSUE", text)
        self.assertIn("Issues permission", text)


class MultilineOutput(unittest.TestCase):
    def test_a_value_with_lines_is_written_with_a_delimiter(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "out"
            with mock.patch.dict(os.environ, {"GITHUB_OUTPUT": str(path)}):
                ghactions.output_multiline("notes", "a\nb")
            lines = path.read_text().splitlines()
            self.assertTrue(lines[0].startswith("notes<<EOF_"))
            self.assertEqual(["a", "b"], lines[1:3])
            self.assertEqual(lines[0].split("<<")[1], lines[3])


if __name__ == "__main__":
    unittest.main()
