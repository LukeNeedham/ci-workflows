import stat
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
import gradle_retry as g

RATE_LIMIT = ("java.io.IOException: Server returned HTTP response code: 429 for URL: "
              "https://repo1.maven.org/maven2/org/robolectric/android-all-instrumented/14/x.jar")


class FakeRuns:
    """Stands in for run_once: answers with the given (exit code, output) pairs in turn."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = 0

    def __call__(self, command, cwd):
        self.calls += 1
        return self.answers.pop(0)


class GradleRetryTest(unittest.TestCase):
    def run_with(self, *answers, attempts=4):
        runs = FakeRuns(*answers)
        waits = []
        result = g.run_gradle(["gradlew"], ".", attempts=attempts, sleep=waits.append, run=runs)
        return result.returncode, runs.calls, waits

    def test_a_run_that_works_is_not_repeated(self):
        self.assertEqual((0, 1, []), self.run_with((0, "BUILD SUCCESSFUL")))

    def test_a_rate_limited_download_is_repeated_until_it_works(self):
        code, calls, waits = self.run_with((1, RATE_LIMIT), (1, RATE_LIMIT), (0, "ok"))
        self.assertEqual((0, 3), (code, calls))
        self.assertEqual(2, len(waits))

    def test_the_waits_grow(self):
        _, _, waits = self.run_with((1, RATE_LIMIT), (1, RATE_LIMIT), (1, RATE_LIMIT), (1, RATE_LIMIT))
        self.assertEqual(3, len(waits))
        for wait, base in zip(waits, g.DELAYS):
            self.assertTrue(base <= wait <= base + g.JITTER)
        self.assertLess(waits[0], waits[1])
        self.assertLess(waits[1], waits[2])

    def test_it_gives_up_after_the_attempts_and_returns_the_failure(self):
        code, calls, _ = self.run_with(*[(1, RATE_LIMIT)] * 4)
        self.assertEqual((1, 4), (code, calls))

    def test_a_real_failure_is_returned_at_once(self):
        code, calls, waits = self.run_with((1, "FooTest > bar FAILED\njava.lang.AssertionError: expected 1"))
        self.assertEqual((1, 1, []), (code, calls, waits))

    def test_which_failures_count_as_a_download(self):
        for text in (RATE_LIMIT, "Failed to fetch maven artifact org.robolectric:x:1",
                     "java.net.SocketTimeoutException: Read timed out",
                     "Could not GET 'https://repo.maven.apache.org/x'. Received status code 503 from server",
                     "java.net.UnknownHostException: repo1.maven.org"):
            self.assertTrue(g.transient_failure(text), text)
        for text in ("Compilation error", "HTTP response code: 404 for URL", "AssertionError"):
            self.assertFalse(g.transient_failure(text), text)

    def test_the_output_is_shown_and_returned_by_a_real_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "gradlew"
            script.write_text("#!/usr/bin/env bash\necho hello\nexit 3\n")
            script.chmod(script.stat().st_mode | stat.S_IEXEC)
            self.assertEqual((3, "hello\n"), g.run_once([str(script)], tmp))


class Main(unittest.TestCase):
    def test_it_exits_with_the_code_of_the_command(self):
        self.assertEqual(0, g.main([sys.executable, "-c", "pass"]))
        self.assertEqual(3, g.main([sys.executable, "-c", "raise SystemExit(3)"]))

    def test_no_command_is_a_usage_error(self):
        self.assertEqual(2, g.main([]))


if __name__ == "__main__":
    unittest.main()
