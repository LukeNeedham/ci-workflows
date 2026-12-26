#!/usr/bin/env python3
"""Pass 2 of the UI tests of a PR: records the demos that `PRs/<branch>/pr.json` lists, one test after the other, in one emulator session.

    python3 scripts/ui_demo_pass.py --demos-file FILE --out DIR [--apks DIR]

FILE holds the JSON array of `package.Class#method` that `ui_demos.py detect` found (at most 5 are recorded). Each test is recorded by
`ui_demos.py run --test T --record --out DIR --apks APKS` (the APKs `ui_demos.py assemble` made once; no Gradle runs here). Pass 1 (the whole suite, nothing recorded) has already passed when this runs, so a test that
fails now is a flake: it is reported in the job summary and in an annotation, its clips are left out (its log, recording and screenshot are
in `DIR/<Class>.<method>/raw/`), and the exit code is still 0, so that a flake cannot fail a PR. What fails the run is a clip that cannot be made
(`ui_demos.py` exits with 3: a demo over 60 s, no log, an empty recording) or a name that is not a test: the PR has to change for those.
Sets the step outputs `recorded` and `flaky` (how many tests of each). docs/ui-tests.md.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ghactions
import ui_apks

MAX_DEMOS = 5
EXIT_STITCH_FAILED = 3
EXIT_USAGE = 2
TEST_ID = re.compile(r"^[A-Za-z_][\w.$]*#[A-Za-z_][\w$ ]*$")
UI_DEMOS = Path(__file__).resolve().parent / "ui_demos.py"


def read_demos(path):
    """The list of test ids in [path]; raises ValueError for anything that is not a JSON array of `package.Class#method`."""
    demos = json.loads(Path(path).read_text() or "[]")
    if not isinstance(demos, list) or not all(isinstance(d, str) and TEST_ID.match(d) for d in demos):
        raise ValueError(f"{path} must hold a JSON array of 'package.Class#method', it holds: {demos!r}")
    return list(dict.fromkeys(demos))


def record_command(test, out, apks=None):
    command = [sys.executable, str(UI_DEMOS), "run", "--test", test, "--record", "--out", str(out)]
    return command + ["--apks", apks] if apks else command


def run_all(demos, out, apks=None, call=lambda command: subprocess.call(command)):
    """{test: exit code} of the recordings, in order. [call] runs a command and returns its exit code."""
    results = {}
    for test in demos[:MAX_DEMOS]:
        print(f"::group::Record {test}", flush=True)
        try:
            results[test] = call(record_command(test, out, apks))
        finally:
            print("::endgroup::", flush=True)
    return results


def kind_of(code):
    return "recorded" if code == 0 else "broken" if code == EXIT_STITCH_FAILED else "flaky"


def summary(results, skipped):
    """The markdown of the job summary."""
    lines = ["### 🎬 Demo recordings", "", "| Test | Result |", "|---|---|"]
    for test, code in results.items():
        text = {"recorded": "✅ recorded",
                "flaky": f"⚠️ flaky: it passed in the suite and failed when recorded (exit {code}); no clip is published",
                "broken": "❌ the clips could not be made (see the log)"}[kind_of(code)]
        lines.append(f"| `{test}` | {text} |")
    if skipped:
        lines += ["", f"Not recorded, more than {MAX_DEMOS} demos: " + ", ".join(f"`{t}`" for t in skipped)]
    return "\n".join(lines) + "\n"


def report(results, skipped):
    for test, code in results.items():
        if kind_of(code) == "flaky":
            print(f"::warning title=Flaky UI test::{test} passed in the suite and failed when recorded (exit {code}): its demo is not published.", flush=True)
    text = summary(results, skipped)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a") as f:
            f.write(text)
    else:
        print(text)


def main(argv, call=lambda command: subprocess.call(command)):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--demos-file", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--apks", help="the folder that `ui_demos.py assemble` made (default: that of ui_demos.py)")
    args = parser.parse_args(argv)
    try:
        demos = read_demos(args.demos_file)
        if args.apks:
            ui_apks.load(args.apks)  # a folder that is not there is a mistake of the pipeline, not a flaky test: stop before the first recording
    except (ValueError, OSError, ui_apks.ApkError) as error:
        print(f"::error title=Demos::{error}", flush=True)
        return EXIT_USAGE
    results = run_all(demos, args.out, args.apks, call)
    report(results, demos[MAX_DEMOS:])
    kinds = [kind_of(code) for code in results.values()]
    ghactions.output("recorded", str(kinds.count("recorded")))
    ghactions.output("flaky", str(kinds.count("flaky")))
    return EXIT_STITCH_FAILED if "broken" in kinds else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
