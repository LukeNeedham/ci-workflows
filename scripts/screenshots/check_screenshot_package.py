#!/usr/bin/env python3
"""Checks the Kotlin files of an app's screenshot package against the rules of docs/screenshots.md.

    python3 check_screenshot_package.py File.kt ...

The rules and the helpers that read the package (where it is, its order.txt) are in checks/structure/screenshots.py, next to the other rules of
the conventions check (SHOT-1, SHOT-2 of docs/conventions-check.md). This file keeps the names the scripts of CI import from here, and the
command line: it prints what is wrong in the files given and exits 1 if anything is.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from checks.structure.screenshots import (ORDER_FILE, PREVIEW_NAME, SUFFIX, manual_screenshots, order_problems, package_dir,  # noqa: F401,E402
                                          package_files, package_folders, preview_names, problems, read_order, setup_problems)


def main():
    failed = False
    for path in sys.argv[1:]:
        with open(path) as f:
            for number, line in problems(f.read()):
                failed = True
                print(f"{path}:{number}: `{line}` is shared or not a screenshot. A file of the screenshot package holds "
                      f"only private @Preview composables with their own data inside (docs/screenshots.md).")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
