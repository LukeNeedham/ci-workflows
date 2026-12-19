import base64
import contextlib
import io
import json
import unittest

import _paths  # noqa: F401
import automerge as a
import sync_apps
from fakes import FakeGh


CI = {"type": "ci", "automerge": True, "description": "Keeps this repo in line."}


def file_of(data=CI):
    return json.dumps(data)


def pr(**changes):
    base = {
        "state": "open",
        "title": "Sync from ci-workflows",
        "head": {"ref": a.SYNC_BRANCH, "sha": "b" * 40, "repo": {"full_name": "o/r"}},
    }
    return {**base, **changes}


def data_of(content=CI):
    return a.parse_file(json.dumps(content), a.SYNC_BRANCH)


def run(answers, sha="a" * 40):
    out = io.StringIO()
    with FakeGh(answers) as gh, contextlib.redirect_stdout(out):
        code = a.merge("o/r", 5, sha)
    return code, gh.calls, out.getvalue()


def merges(calls):
    return [c for c in calls if c[:2] == ["pr", "merge"]]


class SkipReasonTest(unittest.TestCase):
    def reason(self, pr_, content=CI):
        data, problem = data_of(content)
        return a.skip_reason(pr_, "o/r", data, problem)

    def test_a_pr_that_says_automerge_may_be_merged(self):
        self.assertIsNone(self.reason(pr()))

    def test_a_closed_pr_is_left_alone(self):
        self.assertIn("closed", self.reason(pr(state="closed")))

    def test_the_title_and_the_branch_do_not_matter(self):
        other = {"ref": "claude/x", "sha": "b" * 40, "repo": {"full_name": "o/r"}}
        self.assertIsNone(self.reason(pr(title="Something else", head=other)))

    def test_a_pr_that_does_not_say_automerge_is_left_alone(self):
        self.assertIn("automerge", self.reason(pr(), {**CI, "automerge": False}))
        self.assertIn("automerge", self.reason(pr(), {"type": "ci", "description": "x"}))

    def test_a_pr_that_is_no_ci_pr_cannot_say_automerge(self):
        self.assertIn("only a PR of type", self.reason(pr(), {"type": "llm", "automerge": True, "description": "x", "testing": "1. Do it.",
                                                              "session": "https://claude.ai/code/session_x"}))

    def test_a_pr_without_a_good_file_is_left_alone_with_the_reason(self):
        self.assertIn("is missing", a.skip_reason(pr(), "o/r", *a.parse_file(None, "b")))

    def test_a_fork_is_left_alone(self):
        fork = {"ref": a.SYNC_BRANCH, "sha": "b" * 40, "repo": {"full_name": "x/r"}}
        self.assertIn("not in this repo", self.reason(pr(head=fork)))

    def test_a_deleted_fork_is_left_alone(self):
        gone = {"ref": a.SYNC_BRANCH, "sha": "b" * 40, "repo": None}
        self.assertIn("not in this repo", self.reason(pr(head=gone)))


class MergeTest(unittest.TestCase):
    def answers(self, status="ahead", content=CI, **changes):
        return {
            "api repos/o/r/pulls/5": (0, json.dumps(pr(**changes))),
            "api repos/o/r/contents": (0, base64.b64encode(json.dumps(content).encode()).decode()),
            "api repos/o/r/compare": (0, status + "\n"),
        }

    def test_the_pr_is_merged_with_a_merge_commit_pinned_to_the_head_it_checked(self):
        code, calls, _ = run(self.answers())
        self.assertEqual(0, code)
        self.assertEqual(1, len(merges(calls)))
        call = merges(calls)[0]
        self.assertIn("--merge", call)
        self.assertEqual("b" * 40, call[call.index("--match-head-commit") + 1])

    def test_commits_that_ci_added_since_the_run_started_do_not_stop_it(self):
        self.assertEqual(1, len(merges(run(self.answers("ahead"))[1])))
        self.assertEqual(1, len(merges(run(self.answers("identical"))[1])))

    def test_a_branch_that_was_replaced_is_not_merged(self):
        for status in ("diverged", "behind"):
            code, calls, out = run(self.answers(status))
            self.assertEqual(0, code)
            self.assertEqual([], merges(calls))
            self.assertIn("changed", out)

    def test_a_pr_that_does_not_qualify_is_not_merged_and_is_not_a_failure(self):
        code, calls, _ = run(self.answers(content={**CI, "automerge": False}))
        self.assertEqual(0, code)
        self.assertEqual([], merges(calls))

    def test_a_failed_merge_fails_the_step(self):
        answers = {**self.answers(), "pr merge": (1, "")}
        self.assertEqual(1, run(answers)[0])

    def test_a_pr_that_cannot_be_read_fails_the_step(self):
        self.assertEqual(1, run({"api repos/o/r/pulls/5": (1, "")})[0])


class SyncAgreementTest(unittest.TestCase):
    def test_the_sync_pushes_the_branch_that_the_merge_expects(self):
        self.assertEqual(a.SYNC_BRANCH, sync_apps.BRANCH)

    def test_the_sync_writes_the_file_that_asks_to_be_merged(self):
        import tempfile
        from pathlib import Path
        import pr_description
        with tempfile.TemporaryDirectory() as d:
            path = pr_description.write_ci_file(d, sync_apps.BRANCH, "Text")
            data, problem = a.parse_file((Path(d) / path).read_text(), sync_apps.BRANCH)
        self.assertEqual((None, True), (problem, data["automerge"]))


if __name__ == "__main__":
    unittest.main()
