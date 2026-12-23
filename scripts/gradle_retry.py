"""Runs Gradle and runs it again, after a wait that doubles each time, when it failed because a download failed.

    from gradle_retry import run_gradle
    result = run_gradle([str(app / "gradlew"), "testDebugUnitTest", ...], cwd=app)

The previews and the screenshots are rendered by Robolectric, which downloads an Android jar from Maven Central the first
time it runs, and the shared GitHub runners are sometimes rate limited there (`HTTP response code: 429`). That is not the
app's fault and goes away after a while, so a run that failed for that reason is repeated. Any other failure (a test that
fails, code that does not compile) is returned at once, so a real failure is never hidden or slowed down by a retry.
"""

import random
import re
import subprocess
import sys
import time

ATTEMPTS = 4
# Seconds to wait before the second, third and fourth attempt; a random part is added so that parallel jobs do not retry together
DELAYS = (30, 60, 120)
JITTER = 10

# What the output of a run says when only a download went wrong
TRANSIENT = re.compile(
    r"Failed to fetch maven artifact"
    r"|Server returned HTTP response code: (?:429|5\d\d) for URL"
    r"|Read timed out|Connect timed out|Connection reset|Connection refused|Unexpected end of file from server"
    r"|Could not (?:GET|HEAD) '[^']*'\. Received status code (?:429|5\d\d)"
    r"|UnknownHostException",
)


def transient_failure(output):
    """Whether the output of a failed run shows a download that failed, which a later run may get through."""
    return TRANSIENT.search(output) is not None


def run_once(command, cwd):
    """Runs the command, showing its output as it comes. Returns (exit code, the output)."""
    process = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    lines = []
    for line in process.stdout:
        sys.stdout.write(line)
        lines.append(line)
    sys.stdout.flush()
    return process.wait(), "".join(lines)


def run_gradle(command, cwd, attempts=ATTEMPTS, delays=DELAYS, sleep=time.sleep, run=run_once):
    """Runs the command up to `attempts` times, only again after a failed download. Returns what the last run returned."""
    for attempt in range(1, attempts + 1):
        code, output = run(command, cwd)
        if code == 0 or attempt == attempts or not transient_failure(output):
            return subprocess.CompletedProcess(command, code)
        wait = delays[min(attempt, len(delays)) - 1] + random.uniform(0, JITTER)
        print(f"::warning title=A download failed::Attempt {attempt} of {attempts} failed on a download (a rate limit or "
              f"the network, not the code). Trying again in {wait:.0f} seconds.", flush=True)
        sleep(wait)


def main(argv):
    """`python3 gradle_retry.py ./gradlew testDebugUnitTest ...`: runs the command like run_gradle and exits with its code."""
    if not argv:
        print("usage: gradle_retry.py <gradle command and arguments>", file=sys.stderr)
        return 2
    return run_gradle(argv, cwd=".").returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
