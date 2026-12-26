"""Tests for ui_instrument.py: the verdict of `am instrument -r`, which does not set the exit status of the shell by itself."""

import unittest

import _paths  # noqa: F401
import ui_instrument as ui

CLASS = "INSTRUMENTATION_STATUS: class=com.x.uitest.flows.AFlowTest\n"


def status(test, code, stack=None):
    block = CLASS + f"INSTRUMENTATION_STATUS: test={test}\n"
    return (block + "INSTRUMENTATION_STATUS_CODE: 1\n"
            + block + (f"INSTRUMENTATION_STATUS: stack={stack}\n" if stack else "") + f"INSTRUMENTATION_STATUS_CODE: {code}\n")


def head():
    return "INSTRUMENTATION_STATUS: numtests=3\nINSTRUMENTATION_STATUS: id=AndroidJUnitRunner\nINSTRUMENTATION_STATUS_CODE: 1\n"


def tail(code=-1):
    return f"INSTRUMENTATION_RESULT: stream=\n\nTime: 12.3\n\nOK (3 tests)\n\n\nINSTRUMENTATION_CODE: {code}\n"


class ParseTest(unittest.TestCase):
    def test_every_test_passes(self):
        out = ui.parse(head() + status("a", 0) + status("b", 0) + tail())
        self.assertEqual(["com.x.uitest.flows.AFlowTest#a", "com.x.uitest.flows.AFlowTest#b"], out.passed)
        self.assertTrue(out.ok)

    def test_a_failure_has_its_stack_over_several_lines_and_fails_the_run(self):
        out = ui.parse(status("a", 0) + status("b", -2, "java.lang.AssertionError: nope\n\tat x.Y.z(Y.kt:3)") + tail())
        self.assertEqual(["com.x.uitest.flows.AFlowTest#b"], list(out.failed))
        self.assertIn("at x.Y.z(Y.kt:3)", out.failed["com.x.uitest.flows.AFlowTest#b"])
        self.assertFalse(out.ok)

    def test_an_error_fails_too(self):
        self.assertFalse(ui.parse(status("a", -1, "boom") + tail()).ok)

    def test_a_test_that_started_and_never_ended_is_a_crash(self):
        crash = status("a", 0) + CLASS + "INSTRUMENTATION_STATUS: test=b\nINSTRUMENTATION_STATUS_CODE: 1\n" + (
            "INSTRUMENTATION_RESULT: shortMsg=Process crashed.\nINSTRUMENTATION_CODE: 0\n")
        out = ui.parse(crash)
        self.assertEqual(["com.x.uitest.flows.AFlowTest#b"], out.unfinished)
        self.assertIn("Process crashed", out.problem)
        self.assertFalse(out.ok)

    def test_no_final_code_is_not_a_pass(self):
        self.assertFalse(ui.parse(status("a", 0)).ok)

    def test_no_test_is_not_a_pass(self):
        out = ui.parse(head() + tail())
        self.assertFalse(out.ok)
        self.assertIn("No test ran", "\n".join(ui.describe(out)))

    def test_ignored_and_assumption_failures_are_neither_passed_nor_failed(self):
        out = ui.parse(status("a", 0) + status("b", -3) + status("c", -4) + tail())
        self.assertEqual(2, len(out.ignored))
        self.assertTrue(out.ok)

    def test_instrumentation_failed_is_a_problem(self):
        out = ui.parse("INSTRUMENTATION_FAILED: com.x.test/androidx.test.runner.AndroidJUnitRunner\n")
        self.assertFalse(out.ok)
        self.assertIn("INSTRUMENTATION_FAILED", out.problem)

    def test_windows_line_ends(self):
        self.assertTrue(ui.parse((status("a", 0) + tail()).replace("\n", "\r\n")).ok)

    def test_describe_says_what_failed_and_the_counts(self):
        text = "\n".join(ui.describe(ui.parse(status("a", 0) + status("b", -2, "AssertionError: nope") + tail())))
        self.assertIn("::error title=UI test failed::com.x.uitest.flows.AFlowTest#b", text)
        self.assertIn("AssertionError: nope", text)
        self.assertIn("1 passed, 1 failed", text)


class CommandTest(unittest.TestCase):
    class Adb:
        prefix = ["adb"]

        def command(self, *args):
            return ["adb", *args]

    def test_the_command_for_the_suite_and_for_one_test(self):
        self.assertEqual(["adb", "shell", "am instrument -w -r com.x.test/r.Runner"], ui.instrument_command(self.Adb(), "com.x.test/r.Runner"))
        self.assertEqual("am instrument -w -r -e class 'com.x.FooTest#bar' com.x.test/r.Runner",
                         ui.instrument_command(self.Adb(), "com.x.test/r.Runner", "com.x.FooTest#bar")[-1])

    def test_a_dollar_or_a_space_in_a_name_reaches_the_device_unchanged(self):
        command = ui.instrument_command(self.Adb(), "p/r", "com.x.Outer$Inner#a test")[-1]
        self.assertIn("'com.x.Outer$Inner#a test'", command)

    def test_the_component_is_the_runner_the_device_lists(self):
        lines = ["instrumentation:com.other.test/a.B (target=com.other)", "instrumentation:com.x.test/my.CustomRunner (target=com.x)"]
        self.assertEqual("com.x.test/my.CustomRunner", ui.component_of(lines, "com.x.test"))
        self.assertEqual("com.x.test/androidx.test.runner.AndroidJUnitRunner", ui.component_of([], "com.x.test"))


if __name__ == "__main__":
    unittest.main()
