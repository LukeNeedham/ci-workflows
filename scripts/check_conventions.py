#!/usr/bin/env python3
"""The `conventions` job of every app: checks the Kotlin code of an app against the rules of checks/conventions.py.

    python3 check_conventions.py [APP_DIR] [--changed-files FILE]

`--changed-files` is a file that lists the files the PR changes, one per line: the rule UIT-21 (a UI test of the PR that its `demos` do not
list) needs them and does not run without.

Prints every violation as `path:line: [rule] message` (as a GitHub annotation when run by GitHub Actions) and exits 1 if there is an error.
A warning is printed too but does not fail it (checks/structure/severity.py).
The rules are in docs/conventions-check.md; this is only the command line of them.
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from checks import conventions


def read_changed(path):
    return [line.strip() for line in Path(path).read_text().splitlines() if line.strip()] if path and Path(path).is_file() else None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("app_dir", nargs="?", default=".")
    parser.add_argument("--changed-files", default="", help="file listing the files the pull request changes, one per line")
    args = parser.parse_args()
    violations = conventions.check(args.app_dir, changed_files=read_changed(args.changed_files))
    for v in violations:
        print(conventions.format_violation(v, os.environ.get("GITHUB_ACTIONS") == "true"))
    errors = [v for v in violations if v.is_error]
    if violations:
        print(f"\n{len(errors)} violation(s) and {len(violations) - len(errors)} warning(s) of the conventions (docs/conventions-check.md)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
