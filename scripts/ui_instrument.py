"""Runs the instrumented tests of an app on the emulator that is up, from the APKs that `ui_demos.py assemble` made (docs/ui-tests.md):

    install the app APK, install the test APK, `am instrument -w -r [-e class pkg.Class#method] <test package>/<runner>`, uninstall both.

No Gradle and no JDK. What Gradle's `connectedDebugAndroidTest` gave, this does by itself:
- a fresh app: both packages are removed before the install (a pass 2 test must not start from the data that pass 1 left) and after the run;
- the verdict: `am instrument` exits 0 whatever the tests did, so the raw output (`-r`) is read: every test has a status (`INSTRUMENTATION_STATUS_CODE`:
  1 started, 0 passed, -1 error, -2 failure, -3 ignored, -4 assumption failed) and the run ends with `INSTRUMENTATION_CODE: -1` when the runner finished.
  The run passes when the runner finished, no test failed or was left unfinished (a crash of the process), and at least one test ran;
  a filter (`-e class`) that matches nothing is a failure here, where Gradle would say nothing.
Exit codes of `run_instrumentation`: 0 passed, 1 anything else.
"""

import re
import shlex
from dataclasses import dataclass, field

import ui_apks

DEFAULT_RUNNER = "androidx.test.runner.AndroidJUnitRunner"
RESULT_OK = -1  # `INSTRUMENTATION_CODE` of a runner that finished (Activity.RESULT_OK)
STATUS_STARTED, STATUS_OK, STATUS_ERROR, STATUS_FAILURE, STATUS_IGNORED, STATUS_ASSUMPTION = 1, 0, -1, -2, -3, -4
FAILED = (STATUS_ERROR, STATUS_FAILURE)
LINE = re.compile(r"^INSTRUMENTATION_(STATUS_CODE|STATUS|RESULT|CODE|FAILED|ABORTED): ?(.*)$")
PAIR = re.compile(r"^([A-Za-z_][\w.]*)=(.*)$", re.S)


@dataclass
class Outcome:
    """What the output of one `am instrument` says."""
    passed: list = field(default_factory=list)
    failed: dict = field(default_factory=dict)      # test id -> the stack trace (or "")
    ignored: list = field(default_factory=list)     # ignored, or an assumption that did not hold: neither passed nor failed
    unfinished: list = field(default_factory=list)  # started and never ended: the process crashed
    code: object = None                             # INSTRUMENTATION_CODE, None when the output has none
    problem: str = ""                               # INSTRUMENTATION_FAILED / ABORTED, or the shortMsg/longMsg of a crash

    @property
    def ok(self):
        return self.code == RESULT_OK and not self.problem and not self.failed and not self.unfinished and bool(self.passed)

    @property
    def ran(self):
        return len(self.passed) + len(self.failed) + len(self.unfinished)


def test_id(fields):
    cls, method = fields.get("class", "").strip(), fields.get("test", "").strip()
    return f"{cls}#{method}" if cls and method else ""


def parse(text):
    """The `Outcome` of the raw output of `am instrument -r`. A value can run over several lines (a stack trace), which ends at the next
    `INSTRUMENTATION_` line."""
    outcome = Outcome()
    block, last, started = {}, None, {}
    for raw in text.splitlines():
        line = raw.rstrip("\r")
        match = LINE.match(line)
        if not match:
            if last is not None and last[0] == "block" and last[1] in block:
                block[last[1]] += "\n" + line
            continue
        kind, rest = match.groups()
        if kind in ("STATUS", "RESULT"):
            pair = PAIR.match(rest)
            if kind == "STATUS" and pair:
                block[pair.group(1)] = pair.group(2)
                last = ("block", pair.group(1))
            elif kind == "RESULT" and pair and pair.group(1) in ("shortMsg", "longMsg"):
                outcome.problem = outcome.problem or f"{pair.group(1)}: {pair.group(2)}"
                last = ("result", pair.group(1))
            else:
                last = None
        elif kind == "STATUS_CODE":
            record(outcome, started, block, int(rest.strip() or 0))
            block, last = {}, None
        elif kind == "CODE":
            outcome.code = int(rest.strip()) if re.fullmatch(r"-?\d+", rest.strip()) else None
            last = None
        else:  # FAILED / ABORTED
            outcome.problem = f"INSTRUMENTATION_{kind}: {rest}".strip()
            last = None
    outcome.unfinished = list(started)
    return outcome


def record(outcome, started, block, status):
    name = test_id(block)
    if not name:
        return
    if status == STATUS_STARTED:
        started[name] = True
        return
    started.pop(name, None)
    if status == STATUS_OK:
        outcome.passed.append(name)
    elif status in FAILED:
        outcome.failed[name] = block.get("stack", "").strip()
    else:
        outcome.ignored.append(name)


def instrument_command(adb, component, test=None):
    """`adb shell am instrument -w -r [-e class pkg.Class#method] <component>`; one string for the shell of the device."""
    words = ["am", "instrument", "-w", "-r"] + (["-e", "class", test] if test else []) + [component]
    return adb.command("shell", " ".join(shlex.quote(w) for w in words))


def component_of(lines, package):
    """`<test package>/<runner>` from the lines of `pm list instrumentation`; the standard runner when the package is not listed."""
    for line in lines:
        match = re.match(r"^instrumentation:([^/\s]+)/(\S+)", line)
        if match and match.group(1) == package:
            return f"{package}/{match.group(2)}"
    return f"{package}/{DEFAULT_RUNNER}"


def describe(outcome):
    """The lines that say how it went: what failed, with the first lines of its stack."""
    lines = []
    for name, stack in outcome.failed.items():
        lines.append(f"::error title=UI test failed::{name} failed.")
        lines += ["    " + l for l in stack.splitlines()[:12]]
    for name in outcome.unfinished:
        lines.append(f"::error title=UI test did not finish::{name} started and never ended: the process of the app crashed (see logcat).")
    if outcome.problem:
        lines.append(f"::error title=UI test run::{outcome.problem}")
    if outcome.code != RESULT_OK:
        lines.append(f"::error title=UI test run::The runner did not finish (INSTRUMENTATION_CODE: {outcome.code}).")
    if not outcome.ran and outcome.code == RESULT_OK and not outcome.problem:
        lines.append("::error title=UI test run::No test ran: the filter matches no test, or the test APK has none.")
    lines.append(f"{len(outcome.passed)} passed, {len(outcome.failed)} failed, {len(outcome.unfinished)} unfinished, {len(outcome.ignored)} ignored.")
    return lines


def run_instrumentation(adb, apks, test=None):
    """Installs, runs [test] (the whole suite when None), uninstalls. Returns 0 when everything passed and 1 otherwise."""
    packages = [p for p in (apks.test_package, apks.app_package) if p]
    for package in packages:  # a fresh start: what an earlier run left (its data, its log) is not for this one
        adb.uninstall(package)
    try:
        for apk in [a for a in (apks.app, apks.test) if a]:
            print(f"::group::Install {apk.name}", flush=True)
            result = adb.install(apk)
            print((result.stdout + result.stderr).strip(), flush=True)
            print("::endgroup::", flush=True)
            if not result.ok or "Failure" in result.stdout:
                print(f"::error title=Install failed::adb could not install {apk.name}: {(result.stdout + result.stderr).strip()[:300]}", flush=True)
                return 1
        package = apks.test_package or ""
        component = component_of(adb.instrumentations(), package) if package else ""
        if not component:
            print("::error title=UI tests::The test APK has no package name (apks.json): was it made by `ui_demos.py assemble`?", flush=True)
            return 1
        command = instrument_command(adb, component, test)
        print(f"::group::{' '.join(command[len(adb.prefix):])}", flush=True)
        lines = []
        try:
            adb.runner.stream(command, capture=lines)
        finally:
            print("::endgroup::", flush=True)
        outcome = parse("".join(lines))
        for line in describe(outcome):
            print(line, flush=True)
        return 0 if outcome.ok else 1
    finally:
        for package in packages:
            adb.uninstall(package)
