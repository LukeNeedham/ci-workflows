"""Marks the pull requests that conflict with their base, so that a conflict shows up as a red check.

GitHub does not run the `pull_request` workflows of a pull request that has a merge conflict, so such a PR gets no build and no checks: it
looks as if nothing is wrong. This script puts a commit status `conflicts` on the head of a PR: failed while the PR conflicts with its base,
passing once it does not. Run it for one PR (`--pr 12`, on the `pull_request_target` event, which GitHub does run for a conflicting PR), or for
every open PR (`--all`, after a push to the default branch, which is what makes the others conflict).

Needs `GH_TOKEN` and `GITHUB_REPOSITORY`, and the permission to write commit statuses."""
import argparse
import json
import os
import subprocess
import sys
import time

CONTEXT = "conflicts"
CONFLICT_DESCRIPTION = "This PR conflicts with its base branch: merge the base into it. No other check runs until you do."
CLEAN_DESCRIPTION = "This PR has no merge conflict."
# GitHub works out whether a PR conflicts some time after a push; until then `mergeable` is null
ATTEMPTS = 12
WAIT_SECONDS = 5


def status_for(mergeable_state: str | None) -> tuple[str, str] | None:
    """The (state, description) of the status for the `mergeable_state` of a PR, or None while GitHub has not worked it out yet."""
    if mergeable_state is None or mergeable_state == "unknown":
        return None
    if mergeable_state == "dirty":
        return "failure", CONFLICT_DESCRIPTION
    return "success", CLEAN_DESCRIPTION


def gh(*args: str) -> str:
    return subprocess.run(["gh", "api", *args], check=True, capture_output=True, text=True).stdout


def open_pull_requests(repo: str) -> list[int]:
    return [pull["number"] for pull in json.loads(gh(f"repos/{repo}/pulls?state=open&per_page=100"))]


def mark(repo: str, number: int, sleep=time.sleep) -> str | None:
    """Puts the status on PR [number] and returns its state, or None when the PR is closed or GitHub never worked it out."""
    for _ in range(ATTEMPTS):
        pull = json.loads(gh(f"repos/{repo}/pulls/{number}"))
        if pull["state"] != "open":
            return None
        status = status_for(pull.get("mergeable_state") if pull.get("mergeable") is not None else None)
        if status is not None:
            state, description = status
            gh("-X", "POST", f"repos/{repo}/statuses/{pull['head']['sha']}", "-f", f"state={state}", "-f", f"context={CONTEXT}", "-f", f"description={description}")
            return state
        sleep(WAIT_SECONDS)
    print(f"PR #{number}: GitHub has not worked out whether it conflicts", file=sys.stderr)
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--pr", type=int)
    group.add_argument("--all", action="store_true")
    args = parser.parse_args()
    repo = os.environ["GITHUB_REPOSITORY"]
    for number in [args.pr] if args.pr else open_pull_requests(repo):
        print(f"PR #{number}: {mark(repo, number)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
