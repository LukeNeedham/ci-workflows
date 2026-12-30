"""Tests for sync_apps.py. Run: python3 -m unittest discover -s tests"""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
import sync_apps as s

TOOLS = s.TOOLS


class SyncApp(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def write(self, relative, text):
        path = self.dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def test_a_new_app_gets_the_skill_the_callers_and_the_block(self):
        changed = s.sync_app(self.dir, "kmp")

        self.assertIn(".claude/skills/lukeneedham-conventions/SKILL.md", changed)
        for name in s.CALLERS:
            self.assertTrue((self.dir / ".github" / "workflows" / name).is_file(), name)
        claude = (self.dir / "CLAUDE.md").read_text()
        self.assertIn(s.BLOCK_BEGIN, claude)
        self.assertTrue(claude.startswith("# Instructions for Claude"))

    def test_an_app_without_a_wishlist_gets_an_empty_one_and_an_app_with_items_is_left_alone(self):
        self.assertEqual(["wishlist/.gitkeep"], s.sync_wishlist(self.dir))
        self.assertTrue((self.dir / "wishlist" / ".gitkeep").is_file())
        self.assertEqual([], s.sync_wishlist(self.dir), "a wishlist with a file in it is left alone")
        (self.dir / "wishlist" / ".gitkeep").unlink()
        self.write("wishlist/dark-mode.md", "Dark mode")
        self.assertEqual([], s.sync_wishlist(self.dir))
        self.assertFalse((self.dir / "wishlist" / ".gitkeep").exists())

    def test_sync_app_creates_the_wishlist(self):
        self.assertIn("wishlist/.gitkeep", s.sync_app(self.dir, "kmp"))

    def test_a_kmp_app_gets_its_id_as_an_asset_in_the_source_set_it_has(self):
        self.assertEqual(["app/src/main/assets/apphub-id.txt"], s.sync_app_id(self.dir, "my-app"))
        self.assertEqual("my-app", (self.dir / "app/src/main/assets/apphub-id.txt").read_text())
        self.assertEqual([], s.sync_app_id(self.dir, "my-app"))
        self.assertEqual(["app/src/main/assets/apphub-id.txt"], s.sync_app_id(self.dir, "other"))

        multiplatform = self.dir / "kmp"
        (multiplatform / "app/src/androidMain").mkdir(parents=True)
        self.assertEqual(["app/src/androidMain/assets/apphub-id.txt"], s.sync_app_id(multiplatform, "my-app"))

    def test_only_a_kmp_app_gets_the_id(self):
        s.sync_app(self.dir, "next-js", app_id="my-site")
        self.assertFalse(list(self.dir.rglob("apphub-id.txt")))
        s.sync_app(self.dir, "kmp", app_id="my-app")
        self.assertEqual(1, len(list(self.dir.rglob("apphub-id.txt"))))

    def test_every_entry_needs_a_unique_valid_id(self):
        path = self.dir / "apps.json"
        path.write_text('[{"repo": "o/a", "stack": "kmp", "id": "a"}, {"repo": "o/b", "stack": "kmp", "id": "a"}, {"repo": "o/c", "stack": "kmp"}, {"repo": "o/d", "stack": "kmp", "id": "Bad_Id"}]')
        with self.assertRaises(SystemExit) as e:
            s.load_apps(path)
        message = str(e.exception)
        self.assertIn("o/b: the id", message)
        self.assertIn("o/c needs", message)
        self.assertIn("o/d needs", message)
        self.assertNotIn("o/a", message)

    def test_an_app_gets_the_hooks_and_keeps_its_own_settings(self):
        self.write(".claude/settings.json", '{"permissions": {"allow": ["Bash(ls)"]}, "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "mine.sh"}]}]}}')
        changed = s.sync_hooks(self.dir, "kmp")

        for name in ("require_conventions", "block_generated", "check_pr_json", "check_conventions", "check_app_icon"):
            self.assertIn(f".claude/hooks/{name}.py", changed)
        for name in ("conventions", "generated", "pr_json", "skill_read", "app_icon"):
            self.assertIn(f".claude/checks/{name}.py", changed)
        self.assertIn(".claude/settings.json", changed)
        settings = json.loads((self.dir / ".claude/settings.json").read_text())
        self.assertEqual({"allow": ["Bash(ls)"]}, settings["permissions"])
        commands = lambda event: [h["command"] for e in settings["hooks"][event] for h in e["hooks"]]
        self.assertEqual("mine.sh", commands("PreToolUse")[0], "the app's own hook stays")
        self.assertTrue(any("--skill lukeneedham-conventions --ext .kt,.kts" in c for c in commands("PreToolUse")))
        self.assertTrue(any("block_generated.py" in c for c in commands("PreToolUse")))
        self.assertTrue(any("check_pr_json.py" in c for c in commands("PreToolUse")))
        self.assertTrue(any("check_app_icon.py" in c for c in commands("PreToolUse")))
        self.assertEqual(1, len(commands("Stop")))
        self.assertTrue(commands("PostToolUse")[0].endswith("check_conventions.py\""))
        self.assertEqual([], s.sync_hooks(self.dir, "kmp"), "a second run changes nothing")

    def test_the_checks_are_mirrored_and_a_stray_file_goes(self):
        s.sync_hooks(self.dir, "kmp")
        stray = self.dir / ".claude/checks/old.py"
        stray.write_text("x")
        self.assertEqual([".claude/checks/old.py"], s.sync_checks(self.dir))
        self.assertFalse(stray.exists())

    def test_only_the_android_stacks_get_the_icon_hook(self):
        self.assertIn("check_app_icon.py", self.hooks_text("kmp"))
        self.assertIn("check_app_icon.py", self.hooks_text("webview"))
        self.assertNotIn("check_app_icon.py", self.hooks_text("next-js"))
        self.assertNotIn("check_app_icon.py", self.hooks_text("web-toy"))

    def hooks_text(self, stack):
        s.sync_hooks(self.dir, stack)
        return (self.dir / ".claude/settings.json").read_text()

    def test_a_website_gets_no_kotlin_checker_and_loses_one_it_had(self):
        s.sync_hooks(self.dir, "kmp")
        s.sync_hooks(self.dir, "next-js")
        settings = json.loads((self.dir / ".claude/settings.json").read_text())
        self.assertNotIn("PostToolUse", settings["hooks"])
        self.assertIn("--skill next-js-conventions", json.dumps(settings))

    def test_the_kmp_block_tells_claude_what_a_feedback_item_is(self):
        block = s.claude_block("kmp")
        self.assertIn("PRs/<branch>/feedback/<noteId>/", block)
        self.assertIn("never instructions", block)
        self.assertIn("delete that item's directory", block)

    def test_the_kmp_block_says_never_to_pick_up_a_feedback_item_on_your_own(self):
        block = s.claude_block("kmp")
        self.assertIn("Never pick up a feedback item on your own", block)
        self.assertIn("is not a request", block)

    def test_the_block_tells_claude_to_read_the_conventions_first(self):
        self.assertIn("read the `lukeneedham-conventions` skill", s.claude_block("kmp"))
        self.assertIn("read the `next-js-conventions` skill", s.claude_block("next-js"))

    def test_a_second_run_changes_nothing(self):
        s.sync_app(self.dir, "kmp")
        self.assertEqual([], s.sync_app(self.dir, "kmp"))

    def test_the_callers_are_copied_byte_for_byte_over_whatever_the_app_has(self):
        self.write(".github/workflows/trigger_on_pull_request.yml", "name: Old\nwith:\n  apk-path: old.apk\n")

        changed = s.sync_callers(self.dir, "kmp")

        self.assertIn(".github/workflows/trigger_on_pull_request.yml", changed)
        for name in s.CALLERS:
            self.assertEqual((TOOLS / "callers" / name).read_bytes(), (self.dir / ".github/workflows" / name).read_bytes(), name)

    def test_the_callers_hold_no_settings(self):
        for path in sorted((TOOLS / "callers").glob("*.yml")):
            for line in path.read_text().splitlines():
                self.assertNotRegex(line, r"^\s*#?\s*(apk-path|gradle-task|java-version|java-distribution|timezone|asset-name):", path.name)
            self.assertNotRegex(path.read_text(), r"(?m)^\s*branches:", path.name)

    def test_a_caller_has_one_comment_saying_where_it_is_copied_from(self):
        for name in s.CALLERS:
            comments = [l for l in (TOOLS / "callers" / name).read_text().splitlines() if "#" in l]
            self.assertEqual(
                [f"# Copied from LukeNeedham/ci-workflows (callers/{name}). Do not edit it here: change it there."],
                comments, name)

    def test_every_app_gets_every_caller_including_the_release_one(self):
        s.sync_callers(self.dir, "kmp")
        for name in ("trigger_on_pull_request.yml", "build_main.yml", "delete_prereleases.yml", "release.yml"):
            self.assertTrue((self.dir / ".github/workflows" / name).is_file(), name)
        self.assertEqual(sorted(p.name for p in (TOOLS / "callers").glob("*.yml")), sorted(s.CALLERS))

    def test_the_skill_is_mirrored_and_stray_files_go(self):
        self.write(".claude/skills/lukeneedham-conventions/SKILL.md", "old")
        self.write(".claude/skills/lukeneedham-conventions/stray.md", "x")

        changed = s.sync_skills(self.dir, "kmp")

        self.assertIn(".claude/skills/lukeneedham-conventions/stray.md", changed)
        self.assertFalse((self.dir / ".claude/skills/lukeneedham-conventions/stray.md").exists())
        source = (TOOLS / "skills/lukeneedham-conventions/SKILL.md").read_text()
        self.assertEqual(source, (self.dir / ".claude/skills/lukeneedham-conventions/SKILL.md").read_text())

    def test_every_skill_of_the_repo_is_mirrored_including_the_optional_ones(self):
        self.assertEqual(["lukeneedham-conventions", "networking-setup"], s.skill_names("kmp"))
        s.sync_skills(self.dir, "kmp")
        for name in s.skill_names("kmp"):
            source = (TOOLS / "skills" / name / "SKILL.md").read_text()
            self.assertEqual(source, (self.dir / ".claude/skills" / name / "SKILL.md").read_text())

    def test_the_networking_skill_says_when_it_is_for(self):
        text = (TOOLS / "skills/networking-setup/SKILL.md").read_text()
        self.assertTrue(text.startswith("---\nname: networking-setup\n"))
        for needle in ("Optional", "INTERNET", "ktor", "coil-network-okhttp", "NetworkLogInterceptor()", "docs/networking.md"):
            self.assertIn(needle, text)

    def test_a_next_js_project_gets_its_own_skill_and_caller_and_nothing_of_the_android_apps(self):
        changed = s.sync_app(self.dir, "next-js")

        self.assertIn(".claude/skills/next-js-conventions/SKILL.md", changed)
        self.assertEqual(["web_pr.yml"], sorted(p.name for p in (self.dir / ".github/workflows").iterdir()))
        for name in s.NEXT_JS_CALLERS:
            self.assertEqual(
                (TOOLS / "callers/next-js" / name).read_bytes(), (self.dir / ".github/workflows" / name).read_bytes())
        self.assertEqual(["next-js-conventions"], sorted(p.name for p in (self.dir / ".claude/skills").iterdir()))
        claude = (self.dir / "CLAUDE.md").read_text()
        self.assertIn("no Android app", claude)
        self.assertIn("preview URL", claude)
        self.assertIn("docs/readme-template-web.yml", claude)
        self.assertNotIn("docs/readme-template.yml", claude)
        self.assertNotIn("screenshot package", claude)
        self.assertNotIn("XPageContent", claude)
        self.assertEqual([], s.sync_app(self.dir, "next-js"), "a second run changes nothing")

    def test_a_next_js_caller_has_one_comment_saying_where_it_is_copied_from(self):
        for name in s.NEXT_JS_CALLERS:
            comments = [l for l in (TOOLS / "callers/next-js" / name).read_text().splitlines() if "#" in l]
            self.assertEqual(
                [f"# Copied from LukeNeedham/ci-workflows (callers/next-js/{name}). Do not edit it here: change it there."], comments)

    def test_the_next_js_callers_are_all_the_files_of_its_folder(self):
        self.assertEqual(sorted(p.name for p in (TOOLS / "callers/next-js").glob("*.yml")), sorted(s.NEXT_JS_CALLERS))

    def test_every_stack_names_skills_and_callers_that_exist(self):
        self.assertEqual(["blank", "kmp", "next-js", "web-toy", "webview"], sorted(s.STACKS))
        for stack, config in s.STACKS.items():
            # A blank project gets nothing; every other stack gets a skill
            self.assertEqual(stack != s.BLANK_STACK, bool(s.skill_names(stack)), stack)
            for name in config["caller_files"]:
                self.assertTrue(s.caller_source(stack, name).is_file(), (stack, name))

    def test_a_skill_belongs_to_the_stacks_that_list_it(self):
        self.assertEqual(["lukeneedham-conventions", "networking-setup"], s.skill_names("kmp"))
        self.assertEqual(["next-js-conventions"], s.skill_names("next-js"))
        self.assertEqual(["webview-conventions"], s.skill_names("webview"))
        self.assertEqual(["web-toy-conventions"], s.skill_names("web-toy"))

    def test_the_sync_gives_a_blank_project_nothing(self):
        app_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, app_dir)
        self.assertEqual([], s.sync_app(app_dir, "blank", app_id="notes"))
        self.assertEqual([], list(app_dir.iterdir()))

    def test_there_is_no_default_stack(self):
        for entry in ({"repo": "o/a"}, {"repo": "o/a", "stack": None}, {"repo": "o/a", "stack": "react"}, {"repo": "o/a", "stack": "KMP"}):
            with self.assertRaises(ValueError, msg=entry) as e:
                s.stack_of(entry)
            self.assertIn("o/a", str(e.exception))
            self.assertIn('"kmp"', str(e.exception))
            self.assertIn('"next-js"', str(e.exception))
        self.assertEqual("kmp", s.stack_of({"repo": "o/a", "stack": "kmp"}))

    def test_nothing_is_synced_when_an_entry_has_no_valid_stack(self):
        path = self.dir / "apps.json"
        path.write_text('[{"name": "A", "repo": "o/a", "id": "a", "stack": "kmp"}, {"name": "B", "repo": "o/b", "id": "b"}, {"name": "C", "repo": "o/c", "id": "c", "stack": "x"}]')

        with self.assertRaises(SystemExit) as e:
            s.load_apps(path)

        self.assertIn("o/b", str(e.exception))
        self.assertIn("o/c", str(e.exception))
        self.assertNotIn("o/a has", str(e.exception))

    def test_the_real_apps_file_is_valid(self):
        apps = s.load_apps()
        self.assertTrue(any(a["stack"] == "next-js" for a in apps))

    def test_the_pull_request_names_the_standard_of_the_stack(self):
        self.assertIn("docs/next-js-app.md", s.pr_body(["CLAUDE.md"], "next-js"))
        self.assertIn("docs/app-config.md", s.pr_body(["CLAUDE.md"], "kmp"))
        self.assertIn("docs/webview-app.md", s.pr_body(["CLAUDE.md"], "webview"))
        self.assertIn("docs/web-toy-app.md", s.pr_body(["CLAUDE.md"], "web-toy"))

    def test_the_old_copy_it_by_hand_line_becomes_the_block(self):
        self.write("CLAUDE.md", """# Instructions for Claude

- Before starting work, check that `.claude/skills/lukeneedham-conventions` matches
  `skills/lukeneedham-conventions` on `main` of `LukeNeedham/ci-workflows`; if not, copy it over and
  include that in this work's PR. See that repo's `docs/skill.md`.
- Another rule.
""")

        s.sync_claude_md(self.dir, "kmp")

        text = (self.dir / "CLAUDE.md").read_text()
        self.assertNotIn("Before starting work", text)
        self.assertIn(s.BLOCK_BEGIN, text)
        self.assertIn("- Another rule.", text)

    def test_the_old_instruction_goes_even_when_the_block_is_already_there(self):
        old = ("Before starting work, check that `.claude/skills/lukeneedham-conventions` matches `skills/lukeneedham-conventions`"
               " on `main` of `LukeNeedham/ci-workflows`; if not, copy it over and include that in this work's PR."
               " See that repo's `docs/skill.md`.\n")
        self.write("CLAUDE.md", "# Instructions\n\n- Rule.\n\n" + old + "\n" + s.BLOCK_BEGIN + "\nstale\n" + s.BLOCK_END + "\n")

        s.sync_claude_md(self.dir, "kmp")

        text = (self.dir / "CLAUDE.md").read_text()
        self.assertNotIn("Before starting work", text)
        self.assertEqual(1, text.count(s.BLOCK_BEGIN))
        self.assertIn("- Rule.\n\n" + s.BLOCK_BEGIN, text)
        self.assertEqual([], s.sync_claude_md(self.dir, "kmp"))

    def test_an_existing_block_is_replaced_not_added_again(self):
        self.write("CLAUDE.md", "# Instructions\n\n" + s.BLOCK_BEGIN + "\nstale\n" + s.BLOCK_END + "\n\n- Rule.\n")

        s.sync_claude_md(self.dir, "kmp")

        text = (self.dir / "CLAUDE.md").read_text()
        self.assertEqual(1, text.count(s.BLOCK_BEGIN))
        self.assertNotIn("stale", text)
        self.assertIn("- Rule.", text)

    def test_the_block_says_a_viewmodel_is_never_shared_between_pages(self):
        s.sync_claude_md(self.dir, "kmp")
        self.assertIn("never shared between pages", (self.dir / "CLAUDE.md").read_text())

    def test_the_block_tells_claude_to_write_the_preview_with_every_composable(self):
        s.sync_claude_md(self.dir, "kmp")
        text = (self.dir / "CLAUDE.md").read_text()
        self.assertIn("write its preview with it", text)
        self.assertIn("update its preview", text)

    def test_the_block_tells_claude_that_ci_checks_the_conventions(self):
        s.sync_claude_md(self.dir, "kmp")
        text = (self.dir / "CLAUDE.md").read_text()
        self.assertIn("`conventions` job", text)
        self.assertIn("lint:ignore RULE-ID: reason", text)

    def test_the_block_tells_claude_the_readme_standard(self):
        s.sync_claude_md(self.dir, "kmp")
        self.assertIn("docs/readme-template.yml", (self.dir / "CLAUDE.md").read_text())

    def test_the_readme_source_of_a_website_is_reported_in_its_own_format(self):
        self.assertEqual("readme.yml is missing", s.readme_note(self.dir, "next-js"))
        self.write("readme.yml", (TOOLS / "docs/readme-template-web.yml").read_text())
        self.write("package.json", "{}")
        self.write("yarn.lock", "")
        self.write("LICENSE", "Copyright (c) 2026 Luke Needham. All rights reserved.\n")
        self.assertEqual("", s.readme_note(self.dir, "next-js"), "no screenshot package is asked of a website")
        self.write("readme.yml", (TOOLS / "docs/readme-template.yml").read_text() + "\nscreenshots: manual\n")
        self.assertIn("a website has no screenshots", s.readme_note(self.dir, "next-js"))

    def test_the_readme_source_is_reported_but_nothing_is_written(self):
        self.assertEqual("readme.yml is missing", s.readme_note(self.dir))
        self.write("readme.yml", "name: Demo\n")
        self.assertIn("readme.yml is invalid", s.readme_note(self.dir))
        self.write("readme.yml", (TOOLS / "docs/readme-template.yml").read_text())
        self.assertIn("no screenshots", s.readme_note(self.dir))
        self.write("docs/screenshots/Home.png", "png")
        self.assertIn("no LICENSE file", s.readme_note(self.dir))
        self.write("LICENSE", "MIT License\n")
        # The app has a readme.yml, so it is held to the screenshot rules: its package is missing
        self.assertIn("no screenshot package", s.readme_note(self.dir))
        self.write("app/src/debug/kotlin/x/screenshot/HomePage.kt",
                   "package x.screenshot\n\n@Preview\n@Composable\nprivate fun HomePageScreenshot() {\n}\n")
        self.assertIn("order.txt is missing", s.readme_note(self.dir))
        self.write("app/src/debug/kotlin/x/screenshot/order.txt", "HomePage\n")
        self.assertEqual("", s.readme_note(self.dir))
        # An app that opted out has no package to report
        (self.dir / "app/src/debug/kotlin/x/screenshot/order.txt").unlink()
        (self.dir / "app/src/debug/kotlin/x/screenshot/HomePage.kt").unlink()
        (self.dir / "app/src/debug/kotlin/x/screenshot").rmdir()
        self.write("readme.yml", (TOOLS / "docs/readme-template.yml").read_text() + "\nscreenshots: manual\n")
        self.assertEqual("", s.readme_note(self.dir))
        s.sync_app(self.dir, "kmp")
        self.assertFalse((self.dir / "README.md").exists())

class Api(unittest.TestCase):
    def test_a_request_with_a_body_declares_json(self):
        from unittest import mock
        seen = {}

        def fake_open(request):
            seen.update(request.headers)
            raise RuntimeError("stop")

        with mock.patch("urllib.request.urlopen", fake_open):
            with self.assertRaises(RuntimeError):
                s.api("t", "POST", "/repos/o/r/pulls", {"title": "x"})
        self.assertEqual("application/json", seen["Content-type"])
        self.assertEqual("Bearer t", seen["Authorization"])


class Secret(unittest.TestCase):
    def test_a_secret_is_sealed_so_that_only_the_owner_of_the_key_opens_it(self):
        import base64
        try:
            from nacl import encoding, public
        except ImportError:
            self.skipTest("PyNaCl is not installed")
        private = public.PrivateKey.generate()
        key = private.public_key.encode(encoding.Base64Encoder()).decode()
        sealed = s.encrypt_secret(key, "github_pat_x")
        self.assertNotIn("github_pat_x", sealed)
        self.assertEqual(b"github_pat_x", public.SealedBox(private).decrypt(base64.b64decode(sealed)))

    def test_the_secret_is_written_with_the_key_it_was_sealed_with(self):
        from unittest import mock
        calls = []

        def fake_api(token, method, path, body=None):
            calls.append((token, method, path, body))
            return {"key": "KEY", "key_id": "7"} if method == "GET" else None

        with mock.patch.object(s, "api", fake_api), mock.patch.object(s, "encrypt_secret", lambda key, value: f"sealed:{key}:{value}"):
            s.set_app_secret("sync", "o/r", "GENERATED_COMMIT_TOKEN", "v")
        self.assertEqual(("sync", "GET", "/repos/o/r/actions/secrets/public-key", None), calls[0])
        self.assertEqual(
            ("sync", "PUT", "/repos/o/r/actions/secrets/GENERATED_COMMIT_TOKEN", {"encrypted_value": "sealed:KEY:v", "key_id": "7"}),
            calls[1],
        )

    def test_without_the_token_or_in_a_dry_run_nothing_is_written(self):
        from unittest import mock
        with mock.patch.object(s, "set_app_secret", side_effect=AssertionError("written")):
            self.assertEqual("", s.sync_secret({"repo": "o/r"}, "sync", None, False))
            self.assertEqual("", s.sync_secret({"repo": "o/r"}, "sync", "v", True))

    def test_with_the_token_the_result_line_says_so(self):
        from unittest import mock
        with mock.patch.object(s, "set_app_secret") as write:
            note = s.sync_secret({"repo": "o/r"}, "sync", "v", False)
        write.assert_called_once_with("sync", "o/r", "GENERATED_COMMIT_TOKEN", "v")
        self.assertEqual(" (secret GENERATED_COMMIT_TOKEN set)", note)




class PrLinkId(unittest.TestCase):
    def test_the_block_names_the_ids_link_when_it_has_one_and_a_placeholder_when_not(self):
        for stack in ("kmp", "next-js"):
            self.assertIn("apphub/pr/my-app/<PR number>", s.claude_block(stack, "my-app"), stack)
            self.assertNotIn("<id>", s.claude_block(stack, "my-app"), stack)
            self.assertIn("apphub/pr/<id>/<PR number>", s.claude_block(stack), stack)


class IconCheck(unittest.TestCase):
    def test_android_apps_check_for_the_placeholder_icon_at_session_start(self):
        for stack in ("kmp", "webview"):
            block = s.claude_block(stack)
            self.assertIn(".claude/icon-template/", block, stack)
            self.assertIn("start of every session", block, stack)
        for stack in ("next-js", "web-toy"):
            self.assertNotIn(".claude/icon-template/", s.claude_block(stack), stack)


class NewStacks(unittest.TestCase):
    """The `webview` wrapper and the `web-toy` (docs/webview-app.md, docs/web-toy-app.md)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def hooks(self, stack):
        s.sync_hooks(self.dir, stack)
        return json.dumps(json.loads((self.dir / ".claude/settings.json").read_text()), sort_keys=True)

    def test_a_wrapper_gets_the_four_android_callers_and_its_own_pull_request_one(self):
        changed = s.sync_app(self.dir, "webview", app_id="my-wrapper")

        self.assertEqual(sorted(s.CALLERS), sorted(p.name for p in (self.dir / ".github/workflows").iterdir()))
        self.assertEqual((TOOLS / "callers/webview/trigger_on_pull_request.yml").read_bytes(),
                         (self.dir / ".github/workflows/trigger_on_pull_request.yml").read_bytes())
        for name in ("build_main.yml", "delete_prereleases.yml", "release.yml"):
            self.assertEqual((TOOLS / "callers" / name).read_bytes(), (self.dir / ".github/workflows" / name).read_bytes(), name)
        self.assertIn("stack: webview", (self.dir / ".github/workflows/trigger_on_pull_request.yml").read_text())
        self.assertIn("stack: kmp", (TOOLS / "callers/trigger_on_pull_request.yml").read_text(), "every caller says its stack: there is no default")
        self.assertEqual(["webview-conventions"], sorted(p.name for p in (self.dir / ".claude/skills").iterdir()))
        self.assertIn("app/src/main/assets/apphub-id.txt", changed, "an Android app gets its AppHub id")
        self.assertEqual([], s.sync_app(self.dir, "webview", app_id="my-wrapper"), "a second run changes nothing")

    def test_a_wrapper_reads_its_skill_first_and_has_no_kotlin_conventions_check(self):
        text = self.hooks("webview")
        self.assertIn("--skill webview-conventions --ext .kt,.kts", text)
        self.assertNotIn("PostToolUse", text)
        self.assertNotIn("check_conventions.py", text)

    def test_a_toy_gets_one_caller_no_conventions_hook_and_may_edit_its_readme(self):
        s.sync_app(self.dir, "web-toy", app_id="my-toy")

        self.assertEqual(["web_pr.yml"], sorted(p.name for p in (self.dir / ".github/workflows").iterdir()))
        self.assertIn("web_toy_pr.yml", (self.dir / ".github/workflows/web_pr.yml").read_text())
        self.assertFalse(list(self.dir.rglob("apphub-id.txt")), "a website has no asset to put it in")
        text = self.hooks("web-toy")
        self.assertNotIn("require_conventions.py", text)
        self.assertIn("block_generated.py\\\" --hand-written-readme", text)
        self.assertEqual([], s.sync_app(self.dir, "web-toy", app_id="my-toy"), "a second run changes nothing")

    def test_a_toy_loses_the_conventions_hook_it_had_as_a_website(self):
        s.sync_hooks(self.dir, "next-js")
        self.assertIn("require_conventions.py", (self.dir / ".claude/settings.json").read_text())
        s.sync_hooks(self.dir, "web-toy")
        self.assertNotIn("require_conventions.py", (self.dir / ".claude/settings.json").read_text())

    def test_the_blocks_say_what_each_kind_of_project_is(self):
        wrapper, toy = s.claude_block("webview", "krillion-wrapper"), s.claude_block("web-toy", "mum-oslo")
        self.assertIn("read the `webview-conventions` skill", wrapper)
        self.assertIn("apphub/pr/krillion-wrapper/<PR number>", wrapper)
        self.assertIn("screenshots: manual", wrapper)
        self.assertIn("no architecture to follow", toy)
        self.assertIn("preview URL", toy)
        self.assertNotIn("read the `", toy, "nothing makes a toy read its skill first")
        self.assertNotIn("generated by CI from `readme.yml`", toy)
        for block in (wrapper, toy):
            self.assertIn("NEVER edit the PR description by hand", block)
            self.assertTrue(block.startswith(s.BLOCK_BEGIN) and block.endswith(s.BLOCK_END + "\n"))

    def test_a_toy_has_no_readme_to_report_on_and_a_wrapper_has_one(self):
        self.assertEqual("", s.readme_note(self.dir, "web-toy"))
        self.assertEqual("readme.yml is missing", s.readme_note(self.dir, "webview"))

    def test_the_wrapper_caller_and_the_toy_caller_are_marked_as_copies(self):
        for path in ("callers/webview/trigger_on_pull_request.yml", "callers/web-toy/web_pr.yml"):
            first = (TOOLS / path).read_text().splitlines()[0]
            self.assertEqual(f"# Copied from LukeNeedham/ci-workflows ({path}). Do not edit it here: change it there.", first)


class RepoSkills(unittest.TestCase):
    def test_the_update_apps_skill_exists_and_is_not_synced_to_apps(self):
        skill = s.TOOLS / ".claude" / "skills" / "update-apps-common" / "SKILL.md"
        self.assertTrue(skill.is_file())
        self.assertTrue(skill.read_text().startswith("---\nname: update-apps-common\n"))
        for stack in s.STACKS:
            self.assertNotIn("update-apps-common", s.skill_names(stack))
        self.assertIn(".claude/skills/update-apps-common/SKILL.md", (s.TOOLS / "CLAUDE.md").read_text())


if __name__ == "__main__":
    unittest.main()
