"""Tests for ui_demo_pass.py. Run: python3 -m unittest discover -s tests"""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import _paths  # noqa: F401
import ui_demo_pass as d

A, B = "x.AFlowTest#first", "x.BFlowTest#second"


class Fixture(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.base = Path(self.dir.name)
        self.summary = self.base / "summary.md"
        self.outputs = self.base / "outputs.txt"
        self.saved = {k: os.environ.get(k) for k in ("GITHUB_STEP_SUMMARY", "GITHUB_OUTPUT")}
        os.environ["GITHUB_STEP_SUMMARY"] = str(self.summary)
        os.environ["GITHUB_OUTPUT"] = str(self.outputs)
        self.addCleanup(self.restore)

    def restore(self):
        for key, value in self.saved.items():
            os.environ.pop(key, None)
            if value is not None:
                os.environ[key] = value

    def demos_file(self, demos):
        path = self.base / "demos.json"
        path.write_text(json.dumps(demos) if not isinstance(demos, str) else demos)
        return str(path)

    def run_main(self, demos, codes):
        """Runs main with a `call` that answers with [codes] (test id -> exit code) and notes the commands."""
        commands = []

        def call(command):
            commands.append(command)
            return codes[command[command.index("--test") + 1]]

        out = io.StringIO()
        with redirect_stdout(out):
            code = d.main(["--demos-file", self.demos_file(demos), "--out", "ui-out/demos"], call)
        return code, commands, out.getvalue()


class ReadDemos(Fixture):
    def test_the_names_of_tests_are_read_without_duplicates(self):
        self.assertEqual([A, B], d.read_demos(self.demos_file([A, B, A])))

    def test_an_empty_file_or_array_is_no_demo(self):
        self.assertEqual([], d.read_demos(self.demos_file("")))
        self.assertEqual([], d.read_demos(self.demos_file([])))

    def test_anything_that_is_not_a_test_name_is_refused(self):
        for bad in ('{"a": 1}', '["--help"]', '["x.Class"]', '["a b#c"]', "[1]", "not json"):
            with self.subTest(bad), self.assertRaises(ValueError):
                d.read_demos(self.demos_file(bad))


class Run(Fixture):
    def test_each_test_is_recorded_on_its_own_in_order(self):
        code, commands, _ = self.run_main([A, B], {A: 0, B: 0})
        self.assertEqual(0, code)
        self.assertEqual([A, B], [c[c.index("--test") + 1] for c in commands])
        for command in commands:
            self.assertIn("--record", command)
            self.assertEqual("ui-out/demos", command[command.index("--out") + 1])
            self.assertNotIn("--apks", command)

    def test_the_folder_of_the_apks_is_passed_on(self):
        self.assertEqual(["--apks", "ui-apks"], d.record_command(A, "o", "ui-apks")[-2:])

    def test_a_folder_of_apks_that_is_not_there_stops_before_the_first_recording(self):
        calls = []
        with tempfile.TemporaryDirectory() as empty:
            code = d.main(["--demos-file", self.demos_file([A]), "--out", "o", "--apks", empty], lambda command: calls.append(command) or 0)
        self.assertEqual(d.EXIT_USAGE, code)
        self.assertEqual([], calls)

    def test_a_test_that_fails_only_here_is_a_flake_that_does_not_fail_the_run(self):
        code, _, out = self.run_main([A, B], {A: 1, B: 0})
        self.assertEqual(0, code)
        self.assertIn(f"::warning title=Flaky UI test::{A}", out)
        text = self.summary.read_text()
        self.assertIn(f"| `{A}` | ⚠️ flaky", text)
        self.assertIn(f"| `{B}` | ✅ recorded |", text)
        self.assertIn("recorded=1", self.outputs.read_text())
        self.assertIn("flaky=1", self.outputs.read_text())

    def test_a_clip_that_cannot_be_made_fails_the_run_and_the_others_are_still_recorded(self):
        code, commands, _ = self.run_main([A, B], {A: d.EXIT_STITCH_FAILED, B: 0})
        self.assertEqual(d.EXIT_STITCH_FAILED, code)
        self.assertEqual(2, len(commands))
        self.assertIn("the clips could not be made", self.summary.read_text())

    def test_at_most_five_are_recorded_and_the_rest_is_said(self):
        names = [f"x.T{i}FlowTest#m" for i in range(7)]
        code, commands, _ = self.run_main(names, {n: 0 for n in names})
        self.assertEqual(0, code)
        self.assertEqual(5, len(commands))
        self.assertIn("Not recorded, more than 5 demos: `x.T5FlowTest#m`, `x.T6FlowTest#m`", self.summary.read_text())

    def test_no_demo_records_nothing(self):
        code, commands, _ = self.run_main([], {})
        self.assertEqual((0, []), (code, commands))

    def test_a_wrong_file_is_a_usage_error_and_records_nothing(self):
        code, commands, out = self.run_main('["--help"]', {})
        self.assertEqual((d.EXIT_USAGE, []), (code, commands))
        self.assertIn("::error title=Demos::", out)


if __name__ == "__main__":
    unittest.main()
