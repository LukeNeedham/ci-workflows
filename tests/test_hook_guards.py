"""Tests for hooks/block_generated.py and hooks/check_pr_json.py. Run: python3 -m unittest discover -s tests"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hooks"))
import block_generated as b
import check_pr_json as p


class BlockGenerated(unittest.TestCase):
    def blocked(self, tool, **tool_input):
        return b.check({"tool_name": tool, "tool_input": tool_input}, "/app")

    def test_generated_and_synced_files_are_blocked_with_where_to_edit(self):
        self.assertIn("readme.yml", self.blocked("Edit", file_path="/app/README.md"))
        self.assertIn("ci-workflows", self.blocked("Write", file_path="/app/.claude/skills/x/SKILL.md"))
        self.assertIn("ci-workflows", self.blocked("Edit", file_path="/app/.github/workflows/release.yml"))
        self.assertIsNotNone(self.blocked("Write", file_path="/app/docs/screenshots/01-A.png"))
        self.assertIsNotNone(self.blocked("Edit", file_path="/app/app/src/androidMain/assets/apphub-id.txt"))

    def test_ordinary_files_pass(self):
        self.assertIsNone(self.blocked("Edit", file_path="/app/readme.yml"))
        self.assertIsNone(self.blocked("Edit", file_path="/app/app/src/Foo.kt"))
        self.assertIsNone(self.blocked("Edit", file_path="/app/.github/workflows/own.yml"))
        self.assertIsNone(self.blocked("Edit", file_path="/app/docs/README.md"))
        self.assertIsNone(self.blocked("Read", file_path="/app/README.md"))

    def test_a_hand_written_pr_description_is_blocked_and_opening_a_pr_is_not(self):
        self.assertIsNotNone(self.blocked("Bash", command='gh pr edit 3 --body "x"'))
        self.assertIsNotNone(self.blocked("Bash", command="gh api -X PATCH repos/o/r/pulls/3 -f body=x"))
        self.assertIsNone(self.blocked("Bash", command='gh api repos/o/r/pulls -f title=t -f head=h -f base=main -f body=short'))
        self.assertIsNone(self.blocked("Bash", command="git status"))


class CheckPrJson(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.git("init", "-q", "-b", "main")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "base")
        self.git("checkout", "-q", "-b", "claude/fix")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.dir), *args], check=True, capture_output=True)

    def commit(self):
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "work")

    def write(self, data):
        path = self.dir / "PRs/claude/fix/pr.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(data))

    def push(self, command="git push -u origin claude/fix"):
        return p.check({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}}, self.dir)

    def stop(self, **extra):
        return p.check({"hook_event_name": "Stop", **extra}, self.dir)

    def test_a_push_without_the_file_is_blocked_and_with_it_passes(self):
        self.assertIn("does not exist", self.push())
        self.write({"type": "llm", "session": p.SESSION + "x", "description": "d"})
        self.assertIsNone(self.push())

    def test_every_field_is_needed(self):
        self.write({"type": "ci", "session": p.SESSION + "x", "description": "d"})
        self.assertIn("llm", self.push())
        (self.dir / "PRs/claude/fix/pr.json").write_text(json.dumps({"type": "llm", "session": "nope", "description": "d"}))
        self.assertIn("session", self.push())
        (self.dir / "PRs/claude/fix/pr.json").write_text(json.dumps({"type": "llm", "session": p.SESSION + "x", "description": " "}))
        self.assertIn("description", self.push())

    def test_other_commands_and_the_default_branch_are_left_alone(self):
        self.assertIsNone(self.push("git status"))
        self.assertIsNone(self.push("echo git pushed"))
        self.git("checkout", "-q", "main")
        self.assertIsNone(self.push())

    def test_a_turn_ends_freely_without_commits_and_is_sent_back_once_with_them(self):
        self.assertIsNone(self.stop(), "no commits on the branch")
        self.commit()
        self.assertIn("does not exist", self.stop())
        self.assertIsNone(self.stop(stop_hook_active=True))


if __name__ == "__main__":
    unittest.main()
