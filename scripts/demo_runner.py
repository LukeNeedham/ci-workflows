"""The only place of the demo scripts that starts a process: `Runner`, and `Adb`, which is `adb` on top of it.

    runner = Runner()
    result = runner.run(["git", "status"], cwd=".")    # Result(code, stdout, stderr), never raises for a failing command
    code = runner.stream(["./gradlew", "..."], cwd=".")  # output shown as it comes, returns the exit code
    code = runner.stream([...], capture=lines)           # the same, and every line is also appended to the list `lines`
    process = runner.start([...])                       # a background process: `.stdout`, `.wait(timeout)`, `.send_signal(sig)`

The tests of ui_demos.py, demo_record.py and demo_publish.py hand in a fake with the same three methods, so no adb, gradle or network is needed.
"""

import re
import subprocess
import sys
from dataclasses import dataclass


@dataclass
class Result:
    code: int
    stdout: str = ""
    stderr: str = ""

    @property
    def ok(self):
        return self.code == 0


class Runner:
    """Starts processes. `secrets` are words that must never be printed (a token inside a URL): they are replaced by `***`."""

    def __init__(self, secrets=()):
        self.secrets = [s for s in secrets if s]

    def hide(self, text):
        for secret in self.secrets:
            text = text.replace(secret, "***")
        return text

    def run(self, command, cwd=None, env=None, timeout=None, input_text=None):
        try:
            done = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, errors="replace", timeout=timeout, input=input_text)
        except FileNotFoundError:
            return Result(127, "", f"{command[0]}: command not found")
        except subprocess.TimeoutExpired:
            return Result(124, "", f"{command[0]}: timed out after {timeout} s")
        return Result(done.returncode, done.stdout, done.stderr)

    def stream(self, command, cwd=None, env=None, capture=None):
        try:
            process = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        except FileNotFoundError:
            print(f"::error::{command[0]}: command not found", flush=True)
            return 127
        for line in process.stdout:
            if capture is not None:
                capture.append(line)
            sys.stdout.write(self.hide(line))
        sys.stdout.flush()
        return process.wait()

    def start(self, command, cwd=None):
        return subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")


SHARED_DEMO_DIR = "/data/local/tmp/uidemo"


class Adb:
    """The few adb commands of the demos."""

    def __init__(self, runner, serial=None):
        self.runner = runner
        self.prefix = ["adb"] + (["-s", serial] if serial else [])

    def command(self, *args):
        return self.prefix + list(args)

    def shell(self, script, timeout=60):
        return self.runner.run(self.command("shell", script), timeout=timeout)

    def pull(self, remote, local):
        return self.runner.run(self.command("pull", remote, str(local)), timeout=600)

    def device_clock_ms(self, host_clock_ms):
        """The device clock in ms. Falls back to the seconds (times 1000) when `%3N` is not supported, which prints a literal N."""
        result = self.shell("date +%s%3N")
        text = result.stdout.strip()
        if re.fullmatch(r"\d{13}", text):
            return int(text)
        seconds = self.shell("date +%s").stdout.strip()
        if re.fullmatch(r"\d{10}", seconds):
            print(f"::warning::The device cannot print milliseconds (got '{text}'): the steps of the timeline can be off by up to a second.", flush=True)
            return int(seconds) * 1000
        print(f"::warning::The device clock cannot be read (got '{text}' / '{seconds}'): using the clock of the runner.", flush=True)
        return host_clock_ms

    def install(self, apk):
        """Installs [apk] over what is there: `-t` (a test APK is `testOnly`), `-g` (every permission granted, as Gradle's install does)."""
        return self.runner.run(self.command("install", "-r", "-t", "-g", str(apk)), timeout=600)

    def uninstall(self, package):
        """Removes [package] and its data (and, with it, its folder under /sdcard/Android/media). Best effort: a package that is not there is fine."""
        return self.runner.run(self.command("uninstall", package), timeout=120)

    def instrumentations(self):
        """The lines of `pm list instrumentation`: `instrumentation:<test package>/<runner> (target=<app package>)`."""
        return [line.strip() for line in self.shell("pm list instrumentation").stdout.splitlines() if line.strip().startswith("instrumentation:")]

    def list_demo_dirs(self):
        """The `uidemo` folders on the device: `/data/local/tmp/uidemo`, where the rule copies the log of a test when it ends (the folder of the app is
        removed when Gradle uninstalls the test app), and `/sdcard/Android/media/<package>/uidemo`, where it is written."""
        out = self.shell(f"ls -d {SHARED_DEMO_DIR} /sdcard/Android/media/*/uidemo 2>/dev/null").stdout
        return [line.strip() for line in out.splitlines() if line.strip().startswith(("/sdcard/", "/data/local/tmp/"))]

    def clear_demo_dirs(self):
        self.shell(f"rm -rf {SHARED_DEMO_DIR} /sdcard/Android/media/*/uidemo")
