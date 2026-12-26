"""UIT-16 (reusable steps) and UIT-22 (`system` only in a scenario)."""

import re

from . import limits as n

STEPS_OBJECT = re.compile(r"[A-Z]\w*FlowSteps")


def reference(f, call):
    """(object, name) of the argument of `steps(XFlowSteps.flagList)`, the object '' for a bare name."""
    parts = re.findall(r"\w+", f.clean[call.args[0]:call.args[1]])
    return (parts[-2] if len(parts) > 1 else "", parts[-1]) if parts else ("", "")


def children(app, block):
    found = []
    for call in block.body.calls:
        if call.name != "steps":
            continue
        owner, name = reference(block.f, call)
        matches = [b for b in app.steps_blocks if b.name == name and (not owner or b.key[0] == owner)]
        found += matches[:1]
    return found


def depth(app, block, path=()):
    if block in path:
        return n.MAX_STEPS_DEPTH + 1  # a cycle never ends
    return 1 + max((depth(app, child, path + (block,)) for child in children(app, block)), default=0)


def check_blocks(app):
    for b in app.steps_blocks:
        name = b.container.name if b.container else None
        if not (name and STEPS_OBJECT.fullmatch(name)):
            app.report(b.f, b.offset, "UIT-16", "`Steps { }` is written in an `object XFlowSteps` (`FavouritesFlowSteps`) in `uitest.steps`, so that a step is found in one place")
        for d in b.body.demos:
            app.report(b.f, d.offset, "UIT-16", "A `demo` in `Steps`: the steps are part of whatever calls them, a demo is written in the scenario")
        if len(b.body.calls) > n.MAX_STEPS_ACTIONS:
            app.report(b.f, b.offset, "UIT-16", f"`{b.name}` has {len(b.body.calls)} actions: steps are at most {n.MAX_STEPS_ACTIONS}")
        if depth(app, b) > n.MAX_STEPS_DEPTH:
            app.report(b.f, b.offset, "UIT-16", f"`{b.name}` nests `steps(...)` more than {n.MAX_STEPS_DEPTH} deep: flatten them")
        for offset, call in b.body.systems:
            app.report(b.f, offset, "UIT-22", f"`system.{call}` in `Steps`: the state of the emulator is set in the scenario, where the video shows it")


def check_demos(app):
    for t in app.tests:
        for d in (t.body.demos if t.body else []):
            for offset, call in t.body.systems:
                if d.span[0] <= offset < d.span[1]:
                    app.report(t.cls.f, offset, "UIT-22", f"`system.{call}` inside a `demo`: a system change is made before or after it, never in the clip", t.member.first_line)


def check(ctx, app):
    check_blocks(app)
    check_demos(app)
