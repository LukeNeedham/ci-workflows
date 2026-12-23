#!/usr/bin/env python3
"""The `conventions` job of every app: checks the Kotlin code of an app against the rules of checks/conventions.py.

    python3 check_conventions.py [APP_DIR]

Prints every violation as `path:line: [rule] message` (as a GitHub annotation when run by GitHub Actions) and exits 1 if there is an error.
A warning is printed too but does not fail it (checks/structure/severity.py).
The rules are in docs/conventions-check.md; this is only the command line of them.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from checks import conventions


def main():
    violations = conventions.check(sys.argv[1] if len(sys.argv) > 1 else ".")
    for v in violations:
        print(conventions.format_violation(v, os.environ.get("GITHUB_ACTIONS") == "true"))
    errors = [v for v in violations if v.is_error]
    if violations:
        print(f"\n{len(errors)} violation(s) and {len(violations) - len(errors)} warning(s) of the conventions (docs/conventions-check.md)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
