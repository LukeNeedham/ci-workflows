"""Tests for checks/generated.py and checks/pr_json.py, and the hooks that call them. Run: python3 -m unittest discover -s tests"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from checks import generated as b
from checks import pr_json as p

SESSION = "https://claude.ai/code/session_"


class BlockGenerated(unittest.TestCase):
    def blocked(self, tool, **tool_input):
        return b.blocked({"tool_name": tool, "tool_input": tool_input}, "/app")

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
        # Setting the state together with a field that writes the description is still a hand edit
        self.assertIsNotNone(self.blocked("Bash", command="gh api -X PATCH repos/o/r/pulls/3 -f state=closed -f body=x"))
        self.assertIsNotNone(self.blocked("Bash", command="gh api -X PATCH repos/o/r/pulls/3 -f title=x"))
        self.assertIsNotNone(self.blocked("Bash", command="gh api -X PATCH repos/o/r/pulls/3 --input pr.json"))
        self.assertIsNotNone(self.blocked("Bash", command="gh pr close 3 && gh api -X PATCH repos/o/r/pulls/3 -f body=x"))

    def test_closing_or_reopening_a_pr_is_allowed(self):
        self.assertIsNone(self.blocked("Bash", command="gh api -X PATCH repos/o/r/pulls/3 -f state=closed"))
        self.assertIsNone(self.blocked("Bash", command="gh api repos/o/r/pulls/3 -X PATCH -f state=open --jq .state"))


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
        self.assertIn("is missing", self.push())
        self.write({"type": "llm", "session": SESSION + "x", "description": "d", "testing": ["Do it."]})
        self.assertIsNone(self.push())

    def test_every_field_is_needed(self):
        self.write({"type": "robot", "session": SESSION + "x", "description": "d"})
        self.assertIn("must be one of", self.push())
        (self.dir / "PRs/claude/fix/pr.json").write_text(json.dumps({"type": "llm", "session": "nope", "description": "d", "testing": ["Do it."]}))
        self.assertIn("not a https://claude.ai/code/session_", self.push())
        (self.dir / "PRs/claude/fix/pr.json").write_text(json.dumps({"type": "llm", "session": SESSION + "x", "description": " ", "testing": ["Do it."]}))
        self.assertIn("no `description`", self.push())

    def test_a_push_that_changes_the_file_of_another_pr_is_blocked(self):
        self.write({"type": "llm", "session": SESSION + "x", "description": "d", "testing": ["Do it."]})
        other = self.dir / "PRs/claude/other/pr.json"
        other.parent.mkdir(parents=True)
        other.write_text("{}")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "files")
        message = self.push()
        self.assertIn("PRs/claude/other/pr.json", message)
        self.assertIn("only file under `PRs/` it may change is `PRs/claude/fix/pr.json`", message)
        self.git("rm", "-q", "PRs/claude/other/pr.json")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "drop it")
        self.assertIsNone(self.push())

    def test_other_commands_and_the_default_branch_are_left_alone(self):
        self.assertIsNone(self.push("git status"))
        self.assertIsNone(self.push("echo git pushed"))
        self.git("checkout", "-q", "main")
        self.assertIsNone(self.push())

    def test_a_turn_ends_freely_without_commits_and_is_sent_back_once_with_them(self):
        self.assertIsNone(self.stop(), "no commits on the branch")
        self.commit()
        self.assertIn("is missing", self.stop())
        self.assertIsNone(self.stop(stop_hook_active=True))


if __name__ == "__main__":
    unittest.main()


class ForeignFiles(unittest.TestCase):
    def test_only_the_file_named_after_the_branch_is_allowed_under_prs(self):
        changed = ["app/Foo.kt", "PRs/claude/fix/pr.json", "PRs/claude/old/pr.json", "PRs/sync/ci-workflows/pr.json", "docs/PRs.md"]
        self.assertEqual(["PRs/claude/old/pr.json", "PRs/sync/ci-workflows/pr.json"], p.foreign_files(changed, "claude/fix"))
        self.assertEqual([], p.foreign_files(["app/Foo.kt", "PRs/claude/fix/pr.json"], "claude/fix"))
        self.assertEqual([], p.foreign_files([], "claude/fix"))
        self.assertIsNone(p.foreign_problem(["PRs/claude/fix/pr.json"], "claude/fix"))
        self.assertIn("`PRs/claude/old/pr.json`", p.foreign_problem(changed, "claude/fix"))

    def test_the_feedback_rounds_of_the_own_branch_are_allowed_to_be_added_and_deleted(self):
        round_files = ["PRs/claude/fix/feedback/20261224-153000/n1.md", "PRs/claude/fix/feedback/20261224-153000/n1-c1.png",
                       "PRs/claude/fix/feedback/20261224-153000/n1-c1-screen.png"]
        self.assertEqual([], p.foreign_files(round_files + ["PRs/claude/fix/pr.json"], "claude/fix"))
        self.assertIsNone(p.foreign_problem(round_files, "claude/fix"))

    def test_the_feedback_of_another_branch_is_still_foreign(self):
        other = ["PRs/claude/other/feedback/20261224-153000/n1.md", "PRs/claude/fix2/feedback/r/n1.md", "PRs/claude/feedback/r/n1.md"]
        self.assertEqual(sorted(other), p.foreign_files(other, "claude/fix"))
        self.assertEqual(["PRs/claude/fix/feedbackx/n1.md"], p.foreign_files(["PRs/claude/fix/feedbackx/n1.md"], "claude/fix"))


class TheHooksAreThinWrappers(unittest.TestCase):
    """Each hook runs end to end as a program, from where it is in the repo, on the same checks as CI."""

    def run_hook(self, name, event, *args, env=None):
        import os

        result = subprocess.run([sys.executable, str(Path(__file__).resolve().parent.parent / "hooks" / name), *args],
                                input=json.dumps(event), capture_output=True, text=True, env={**os.environ, **(env or {})})
        return result.returncode, result.stderr

    def test_block_generated_exits_2_with_the_message(self):
        code, err = self.run_hook("block_generated.py", {"tool_name": "Edit", "tool_input": {"file_path": "/app/README.md"}}, env={"CLAUDE_PROJECT_DIR": "/app"})
        self.assertEqual(2, code)
        self.assertIn("readme.yml", err)

    def test_a_hook_leaves_no_bytecode_behind(self):
        """Python would write __pycache__ next to checks/, which git shows as an untracked file in the app."""
        import shutil

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            shutil.copytree(Path(__file__).resolve().parent.parent / "checks", root / "checks", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(Path(__file__).resolve().parent.parent / "hooks", root / "hooks", ignore=shutil.ignore_patterns("__pycache__"))
            for name in ("block_generated.py", "check_pr_json.py", "check_conventions.py", "check_app_icon.py"):
                subprocess.run([sys.executable, str(root / "hooks" / name)], input="{}", capture_output=True, text=True)
            subprocess.run([sys.executable, str(root / "hooks" / "require_conventions.py"), "--skill", "s", "--ext", ".kt"], input="{}", capture_output=True, text=True)
            self.assertEqual([], list(root.rglob("__pycache__")))

    def test_a_good_event_exits_0_and_so_does_nonsense(self):
        self.assertEqual(0, self.run_hook("block_generated.py", {"tool_name": "Edit", "tool_input": {"file_path": "/app/Foo.kt"}})[0])
        self.assertEqual(0, self.run_hook("check_pr_json.py", {"hook_event_name": "Notification"})[0])

    def test_require_conventions_blocks_without_the_skill(self):
        with tempfile.TemporaryDirectory() as d:
            transcript = Path(d) / "t.jsonl"
            transcript.write_text("")
            code, err = self.run_hook("require_conventions.py", {"tool_name": "Edit", "tool_input": {"file_path": "/a/B.kt"}, "transcript_path": str(transcript)},
                                      "--skill", "lukeneedham-conventions", "--ext", ".kt")
        self.assertEqual(2, code)
        self.assertIn("lukeneedham-conventions", err)
