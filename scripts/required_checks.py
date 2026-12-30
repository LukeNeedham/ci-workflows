#!/usr/bin/env python3
"""The admin task *required-checks* of repo_admin.py: the tests of every app are a required check (docs/required-checks.md).

For each app it keeps one repository ruleset, named RULESET_NAME, on the default branch, that requires the check of the tests
of its stack: a PR cannot be merged while a test fails. It makes the ruleset when there is none, changes it when it differs, and
leaves it alone when it is right, so it is safe to run again and again. Other rulesets and branch protection are never touched.

Token permission it needs: **Administration** (read and write).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sync_apps import stack_of

RULESET_NAME = "Required checks (ci-workflows)"

# The check that makes the tests of a stack required, as GitHub names it: the job of the caller, a slash, and the job of the reusable
# workflow. Only jobs that are in the workflow itself are named here: their name is the same whether they ran or were skipped (a PR that
# changes no source skips them, and a skipped check passes). A job that calls another workflow is reported as `<job> / <job>` when it runs and as
# `<job>` when it is skipped, so a rule on it would wait for ever.
CHECKS = {
    # `android / common-version` fails a PR to the default branch that uses a pre-release of the library (docs/library-prereleases.md); it is
    # in the workflow itself (a PR that changes no source skips it, and a skipped check passes) and is not in the `needs` of `automerge`
    "kmp": ["android / test", "android / common-version"],
    "webview": ["android / test", "android / common-version"],
    "next-js": ["web / check"],
    "web-toy": ["web / test"],
    # A blank project has no CI, so there is nothing to require
    "blank": [],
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
    if not checks_for(stack):
        return f"{repo}: has no tests to require"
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


NAME = "required-checks"
PERMISSION = "Administration (read and write)"


def task(call, app, dry_run=False):
    """The task as repo_admin.py runs it: makes the ruleset of [app] (an entry of apps.json) right and says what it did."""
    return ensure(call, app["repo"], stack_of(app), dry_run)
