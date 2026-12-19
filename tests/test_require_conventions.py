"""Tests for hooks/require_conventions.py. Run: python3 -m unittest discover -s tests"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hooks"))
import require_conventions as h

SKILL = "lukeneedham-conventions"


def call(name, **tool_input):
    return json.dumps({"message": {"content": [{"type": "tool_use", "name": name, "input": tool_input}]}})


def event(path, tool="Edit"):
    return {"tool_name": tool, "tool_input": {"file_path": path}, "transcript_path": "t"}


class RequireConventions(unittest.TestCase):
    def run_check(self, ev, lines):
        return h.check(ev, SKILL, (".kt", ".kts"), lambda _: lines)

    def test_an_edit_of_code_is_blocked_until_the_skill_is_read(self):
        message = self.run_check(event("/app/Foo.kt"), [call("Read", file_path="/app/Bar.kt")])
        self.assertIn(SKILL, message)

    def test_the_skill_tool_or_a_read_of_the_file_lets_it_through(self):
        self.assertIsNone(self.run_check(event("/app/Foo.kt"), [call("Skill", skill=SKILL)]))
        self.assertIsNone(self.run_check(event("/app/Foo.kt"), [call("Read", file_path=f"/app/.claude/skills/{SKILL}/SKILL.md")]))

    def test_other_files_and_tools_are_not_blocked(self):
        self.assertIsNone(self.run_check(event("/app/README.md"), []))
        self.assertIsNone(self.run_check(event("/app/.claude/hooks/x.kt"), []))
        self.assertIsNone(self.run_check(event("/app/Foo.kt", tool="Read"), []))

    def test_a_missing_transcript_never_blocks(self):
        def missing(_):
            raise FileNotFoundError

        self.assertIsNone(h.check(event("/app/Foo.kt"), SKILL, (".kt",), missing))
        self.assertIsNone(h.check({"tool_name": "Edit", "tool_input": {"file_path": "/a.kt"}}, SKILL, (".kt",), missing))


if __name__ == "__main__":
    unittest.main()
