"""Tests for remove_app.py. Run: python3 -m unittest discover -s tests"""

import base64
import json
import unittest

import _paths  # noqa: F401
import remove_app as r
from test_new_app import FakeGithub, missing

APPS = '[\n  {"name": "AppHub", "repo": "LukeNeedham/AppHub", "id": "apphub", "stack": "kmp"},\n  {"name": "Old", "repo": "LukeNeedham/Old", "id": "old", "stack": "kmp"}\n]\n'
FILE = {"content": base64.b64encode(APPS.encode()).decode(), "sha": "s1"}
CONTENTS = ("GET", "/repos/LukeNeedham/ci-workflows/contents/apps.json?ref=main")
PUT = ("PUT", "/repos/LukeNeedham/ci-workflows/contents/apps.json")


class RemoveFromAppsJson(unittest.TestCase):
    def test_the_entry_goes_and_the_layout_stays(self):
        new = r.remove_from_apps_json(APPS, "LukeNeedham/Old")
        self.assertEqual('[\n  {"name": "AppHub", "repo": "LukeNeedham/AppHub", "id": "apphub", "stack": "kmp"}\n]\n', new)

    def test_the_repo_matches_whatever_the_case(self):
        self.assertEqual(1, len(json.loads(r.remove_from_apps_json(APPS, "lukeneedham/old"))))

    def test_an_app_that_is_not_listed_gives_none(self):
        self.assertIsNone(r.remove_from_apps_json(APPS, "LukeNeedham/Else"))

    def test_the_real_file_keeps_its_layout_when_nothing_is_removed(self):
        text = (r.new_app.TOOLS / "apps.json").read_text()
        entries = json.loads(text)
        # Removing and adding back the same entry gives the same text, so the layout is the file's own
        again = "[\n" + ",\n".join("  " + json.dumps(e) for e in entries) + "\n]\n"
        self.assertEqual(text, again)


class RemoveApp(unittest.TestCase):
    def test_a_deleted_repo_is_taken_out_with_a_commit_to_main(self):
        call = FakeGithub({("GET", "/repos/LukeNeedham/Old"): missing("x"), CONTENTS: FILE})
        line = r.remove_app(call, "Old")

        self.assertIn("removed LukeNeedham/Old", line)
        method, path, body = call.made("PUT")[0]
        self.assertEqual(PUT[1], path)
        self.assertEqual(("s1", "main", "Remove Old from apps.json"), (body["sha"], body["branch"], body["message"]))
        self.assertEqual(["AppHub"], [a["name"] for a in json.loads(base64.b64decode(body["content"]))])

    def test_a_repo_that_still_exists_is_never_removed(self):
        call = FakeGithub({("GET", "/repos/LukeNeedham/Old"): {"full_name": "LukeNeedham/Old"}, CONTENTS: FILE})
        with self.assertRaises(RuntimeError) as e:
            r.remove_app(call, "Old")
        self.assertIn("still exists", str(e.exception))
        self.assertEqual([], call.made("PUT"))

    def test_when_github_cannot_say_nothing_is_removed(self):
        call = FakeGithub({("GET", "/repos/LukeNeedham/Old"): RuntimeError("GET returned 403: forbidden"), CONTENTS: FILE})
        with self.assertRaises(RuntimeError):
            r.remove_app(call, "Old")
        self.assertEqual([], call.made("PUT"))

    def test_an_app_that_is_not_listed_changes_nothing(self):
        call = FakeGithub({("GET", "/repos/LukeNeedham/Else"): missing("x"), CONTENTS: FILE})
        self.assertIn("nothing to remove", r.remove_app(call, "Else"))
        self.assertEqual([], call.made("PUT"))

    def test_the_common_repo_is_never_removed(self):
        call = FakeGithub({("GET", "/repos/LukeNeedham/ci-workflows"): missing("x"), CONTENTS: FILE})
        with self.assertRaises(RuntimeError):
            r.remove_app(call, "ci-workflows")
        self.assertEqual([], call.calls)

    def test_a_bad_name_is_refused(self):
        with self.assertRaises(ValueError):
            r.remove_app(FakeGithub(), "../x")

    def test_a_commit_that_lands_in_between_is_retried(self):
        call = FakeGithub({
            ("GET", "/repos/LukeNeedham/Old"): missing("x"),
            CONTENTS: FILE,
            PUT: [RuntimeError("PUT returned 409: conflict"), {}],
        })
        self.assertIn("removed", r.remove_app(call, "Old"))
        self.assertEqual(2, len(call.made("PUT")))


if __name__ == "__main__":
    unittest.main()
