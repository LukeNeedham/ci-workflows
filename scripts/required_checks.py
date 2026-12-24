#!/usr/bin/env python3
"""Makes the tests of every app a required check, in every repo of apps.json (docs/required-checks.md).

For each app it keeps one repository ruleset, named RULESET_NAME, on the default branch, that requires the check of the tests
of its stack: a PR cannot be merged while a test fails. It makes the ruleset when there is none, changes it when it differs, and
leaves it alone when it is right, so it is safe to run again and again. Other rulesets and branch protection are never touched.

    RULESETS_TOKEN=... python3 required_checks.py [--apps NAME,REPO,...] [--dry-run]
    GH_TOKEN=$(gh auth token) python3 required_checks.py          # with your own login, from your machine

Needs a token with the repository permission **Administration** (read and write) on the apps: RULESETS_TOKEN, a token that is made for this
and thrown away after the run, or GH_TOKEN. It is never SYNC_TOKEN: that one must not be able to change settings or delete repos
(docs/required-checks.md#the-token).
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sync_apps import api, load_apps, stack_of

RULESET_NAME = "Required checks (ci-workflows)"

# The check that makes the tests of a stack required, as GitHub names it: the job of the caller, a slash, and the job of the reusable
# workflow. Only jobs that are in the workflow itself are named here: their name is the same whether they ran or were skipped (a PR that
# changes no source skips them, and a skipped check passes). A job that calls another workflow is reported as `<job> / <job>` when it runs and as
# `<job>` when it is skipped, so a rule on it would wait for ever.
CHECKS = {
    "kmp": ["android / test"],
    "webview": ["android / test"],
    "next-js": ["web / check"],
    "web-toy": ["web / test"],
}


def checks_for(stack):
    """The names of the checks that must pass in an app of [stack]."""
    return list(CHECKS[stack])


def ruleset_body(stack):
    """The ruleset that requires the tests of [stack] on the default branch."""
    return {
        "name": RULESET_NAME,
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
        "rules": [
            {
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": False,
                    "required_status_checks": [{"context": c} for c in checks_for(stack)],
                },
            }
        ],
    }


def _simple(ruleset):
    """What decides whether two rulesets are the same, without what GitHub adds (ids, dates, links, an app id on each check)."""
    rules = {}
    for rule in ruleset.get("rules") or []:
        parameters = rule.get("parameters") or {}
        if rule.get("type") == "required_status_checks":
            parameters = {
                "strict": bool(parameters.get("strict_required_status_checks_policy")),
                "contexts": sorted(c.get("context") for c in parameters.get("required_status_checks") or []),
            }
        rules[rule.get("type")] = parameters
    ref_name = (ruleset.get("conditions") or {}).get("ref_name") or {}
    return {
        "enforcement": ruleset.get("enforcement"),
        "target": ruleset.get("target"),
        "include": sorted(ref_name.get("include") or []),
        "exclude": sorted(ref_name.get("exclude") or []),
        "rules": rules,
    }


def is_right(existing, stack):
    """Whether the ruleset [existing] is what ruleset_body(stack) says."""
    return _simple(existing) == _simple(ruleset_body(stack))


def ensure(call, repo, stack, dry_run=False):
    """Makes the ruleset of [repo] right, with [call](method, path, body) as the GitHub API. Returns what was done, in a line."""
    listed = call("GET", f"/repos/{repo}/rulesets") or []
    found = next((r for r in listed if r.get("name") == RULESET_NAME), None)
    required = ", ".join(checks_for(stack))
    if found is None:
        if dry_run:
            return f"{repo}: would require {required}"
        call("POST", f"/repos/{repo}/rulesets", ruleset_body(stack))
        return f"{repo}: now requires {required}"
    full = call("GET", f"/repos/{repo}/rulesets/{found['id']}")
    if is_right(full, stack):
        return f"{repo}: already requires {required}"
    if dry_run:
        return f"{repo}: would change its ruleset to require {required}"
    call("PUT", f"/repos/{repo}/rulesets/{found['id']}", ruleset_body(stack))
    return f"{repo}: changed its ruleset to require {required}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apps", help="comma-separated names or repos (default: all)")
    parser.add_argument("--dry-run", action="store_true", help="only say what would change")
    args = parser.parse_args()

    token = os.environ.get("RULESETS_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        print("::error::Set RULESETS_TOKEN (or GH_TOKEN) to a token with the permission Administration. See docs/required-checks.md.")
        sys.exit(1)
    print(f"::add-mask::{token}")
    apps = load_apps()
    if args.apps:
        wanted = {a.strip() for a in args.apps.split(",")}
        apps = [a for a in apps if a["name"] in wanted or a["repo"] in wanted]
        if not apps:
            sys.exit(f"No app in apps.json matches {args.apps}")

    def call(method, path, body=None):
        return api(token, method, path, body)

    lines = []
    failures = 0
    for app in apps:
        try:
            lines.append(ensure(call, app["repo"], stack_of(app), args.dry_run))
        except Exception as e:  # one repo that cannot be changed must not stop the others
            failures += 1
            hint = " (the token needs the repository permission Administration, read and write: docs/required-checks.md#the-token)" if " 403" in str(e) or " 404" in str(e) else ""
            lines.append(f"{app['repo']}: FAILED {e}{hint}")

    print("\n".join(lines))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write("### Required checks\n\n" + "\n".join(f"- {l.splitlines()[0]}" for l in lines) + "\n")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
