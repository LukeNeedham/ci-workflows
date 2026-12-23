import json
import unittest
from unittest import mock

import _paths  # noqa: F401
import pr_conflicts as p


def pull(state="open", mergeable=True, mergeable_state="clean", sha="abc"):
    return json.dumps({"state": state, "mergeable": mergeable, "mergeable_state": mergeable_state, "head": {"sha": sha}})


class StatusForTest(unittest.TestCase):
    def test_a_conflict_fails(self):
        self.assertEqual("failure", p.status_for("dirty")[0])

    def test_anything_else_passes(self):
        for state in ("clean", "blocked", "behind", "unstable", "has_hooks"):
            self.assertEqual("success", p.status_for(state)[0], state)

    def test_not_worked_out_yet_is_none(self):
        self.assertIsNone(p.status_for(None))
        self.assertIsNone(p.status_for("unknown"))


class MarkTest(unittest.TestCase):
    def test_a_conflicting_pr_gets_a_failed_status_on_its_head(self):
        calls = []

        def gh(*args):
            calls.append(args)
            return pull(mergeable=False, mergeable_state="dirty", sha="deadbeef") if len(args) == 1 else ""

        with mock.patch.object(p, "gh", gh):
            self.assertEqual("failure", p.mark("o/r", 5, sleep=lambda _: None))
        post = calls[-1]
        self.assertIn("repos/o/r/statuses/deadbeef", post)
        self.assertIn("state=failure", post)
        self.assertIn("context=conflicts", post)

    def test_it_waits_while_github_works_it_out(self):
        answers = iter([pull(mergeable=None, mergeable_state="unknown"), pull(mergeable=True, mergeable_state="clean")])

        def gh(*args):
            return next(answers) if len(args) == 1 else ""

        sleeps = []
        with mock.patch.object(p, "gh", gh):
            self.assertEqual("success", p.mark("o/r", 5, sleep=sleeps.append))
        self.assertEqual([p.WAIT_SECONDS], sleeps)

    def test_a_closed_pr_gets_nothing(self):
        calls = []

        def gh(*args):
            calls.append(args)
            return pull(state="closed")

        with mock.patch.object(p, "gh", gh):
            self.assertIsNone(p.mark("o/r", 5, sleep=lambda _: None))
        self.assertEqual(1, len(calls))


if __name__ == "__main__":
    unittest.main()
