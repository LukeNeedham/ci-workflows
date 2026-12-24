# Hooks and checks

A rule that CI enforces is also enforced while Claude Code works, by a **hook**: a command Claude Code runs by itself at set points of a session
(before or after a tool call, when a turn ends). CLAUDE.md and the skill are advice that Claude can skip; a hook is not. The two share their
code, so a rule is written once.

## The design

```
checks/    the rules: plain functions, no Claude Code, no GitHub. Used by CI and by the hooks.
hooks/     one small script per hook: read the event, call one function of checks/, exit 0 or 2.
scripts/   what CI runs, such as check_conventions.py, which is only the command line of checks/conventions.py.
```

| Rules in `checks/` | Used by CI | Used by the hook |
|---|---|---|
| `conventions.py`: the Kotlin rules ([conventions-check.md](conventions-check.md)), with `structure/` (pages, ViewModels, sheets, previews, top-level functions, the screenshot package: they read the whole app and the hook shows the violations of the edited file) | the `conventions` job, through `scripts/check_conventions.py` | `hooks/check_conventions.py`: the file just edited, after every edit (`kmp` only) |
| `pr_json.py`: what `PRs/<branch>/pr.json` must hold, and that it is the only file under `PRs/` a PR changes, but for the feedback rounds of its own branch, `PRs/<branch>/feedback/` ([pr-description.md](pr-description.md)) | the `description` job and `automerge`, through `pr_description.parse_file`, and the `description` job's check of the PR's files | `hooks/check_pr_json.py`: before a `git push`, and when a turn ends on a branch with commits |
| `app_icon.py`: the launcher icon's foreground and background are not the template's, which the sync copies to `.claude/icon-template/` ([app-icon.md](app-icon.md#a-new-apps-icon)) | not used by CI | `hooks/check_app_icon.py`: before a `git push` (`kmp` and `webview`) |
| `generated.py`: the files CI generates or syncs, and the commands that write a PR description | not used by CI | `hooks/block_generated.py`: before an edit or a `gh pr edit` |
| `skill_read.py`: whether the session read the conventions skill | not used by CI | `hooks/require_conventions.py`: before an edit of a source file |

A hook is allowed to be a *wrapper* of a rule that CI has, or a rule that only makes sense while Claude is working (the last two rows). Never write a
rule that CI also has twice: put it in `checks/` and call it from both.

## How a hook works

The hooks are entries in the app's `.claude/settings.json`, which the sync writes ([sync.md](sync.md)):

```json
{"hooks": {"PreToolUse": [{"matcher": "Edit|Write|MultiEdit|NotebookEdit|Bash",
                           "hooks": [{"type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/block_generated.py\""}]}]}}
```

- **When it runs**: `PreToolUse` (before a tool call; the `matcher` names the tools), `PostToolUse` (after), `Stop` (when a turn ends). Which hook
  runs when is the list in `stack_hooks()` of `scripts/sync_apps.py`.
- **What it gets**: the event as JSON on stdin. The hooks here use `hook_event_name`, `tool_name`, `tool_input` (`file_path` or `command`),
  `transcript_path` (the session's history, as JSON lines), `stop_hook_active` and `cwd`. `$CLAUDE_PROJECT_DIR` is the app's root.
- **What it answers**: exit code `0` lets the call through. Exit code `2` blocks it, and what the hook wrote to stderr is shown to Claude, which
  is how it learns what to do instead. A `Stop` hook that exits 2 sends the turn back to Claude once (`stop_hook_active` is then true, and the hooks let the turn end).
- **It fails open**: bad JSON, no transcript, not a git checkout, a file outside the project: anything unexpected exits 0. A hook must
  never be the reason Claude cannot work.
- **Where its code is**: a hook finds `checks/` next to its own folder: `hooks/../checks` in this repo, `.claude/hooks/../checks` in an app, where the sync
  puts a mirror of `checks/` ([sync.md](sync.md)). That is why the same wrapper runs in both.

## Adding a rule that CI and the hook both enforce

1. Write it in `checks/conventions.py` (a Kotlin rule) as a `Violation`. A rule that needs the whole app, such as "the app uses Koin", is made only
   when `check()` has no `only=` file; a rule on one file runs in both.
2. Test it in `tests/test_check_conventions.py`, and add its row to the table of [conventions-check.md](conventions-check.md).
3. That is all: the CI job runs it, and the sync copies it into `.claude/checks/`, so the hook runs it, once the sync PR of each app has merged.
   Mind that a new rule can fail an app that already breaks it: run it on the apps first (`python3 scripts/check_conventions.py path/to/app`).

## Adding a hook

1. Put the rule in a function of `checks/` that takes the event as a dict and returns a message (to block) or `None`. No `sys`, no `print`.
2. Write the wrapper in `hooks/`, as short as the others: read stdin, call the function, print the message to stderr, return 2 or 0, catch what can go
   wrong and return 0. Add the wrapper's name to `KNOWN_HOOK_SOURCES` and its entry to `stack_hooks()` in `scripts/sync_apps.py`.
3. Test the function, and the wrapper end to end as a program (`tests/test_hook_guards.py` does).

## Trying one by hand

```
python3 -c "import sys; sys.path.insert(0,'scripts'); import sync_apps as s; from pathlib import Path; s.sync_hooks(Path('/path/to/app'), 'kmp')"
cd /path/to/app && export CLAUDE_PROJECT_DIR=$PWD
echo '{"tool_name":"Edit","tool_input":{"file_path":"'$PWD'/README.md"}}' | python3 .claude/hooks/block_generated.py; echo "exit $?"
```

The tests are `python3 -m unittest discover -s tests`.

## What has not been seen

The hooks have been run as programs and in tests. How Claude Code treats a hook's answer in a live session (the transcript's format, the
`Stop` hook's `stop_hook_active`) is what the documentation of Claude Code says, and was not seen to work in a session yet. When you see
one block an edit, write it here.
