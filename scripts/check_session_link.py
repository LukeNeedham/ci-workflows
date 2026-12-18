#!/usr/bin/env python3
"""Fails when the description of a pull request has no Claude Code session link.

AppHub finds the Claude Code session of a PR from a `https://claude.ai/code/session_...` link in its description, so a PR
without one cannot be linked to its session. Run by session_link_check.yml, which passes the description in PR_BODY:

    PR_BODY="..." python3 check_session_link.py        exit 0 when the link is there, 1 (and a GitHub error annotation) when not
"""

import os
import re
import sys

CI_TYPE = "<!-- pr-type -->\nci\n<!-- /pr-type -->"
SESSION_LINK = re.compile(r"https://claude\.ai/code/session_[A-Za-z0-9_-]+")

MESSAGE = (
    "The PR description has no https://claude.ai/code/session_... link, so AppHub cannot list the Claude Code session. "
    "Do not edit the description by hand, CI generates it: put the link in the `session` field of PRs/<branch>/pr.json."
)


def has_session_link(body):
    """Whether the PR description [body] (None when it is empty) holds a Claude Code session link, or says it is a PR of CI's
    own (`type` ci in its PRs/<branch>/pr.json, which has no session)."""
    return bool(body and (SESSION_LINK.search(body) or CI_TYPE in body))


def main():
    if has_session_link(os.environ.get("PR_BODY")):
        print("Found the Claude Code session link.")
        return 0
    print(f"::error title=Claude Code session link missing::{MESSAGE}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
