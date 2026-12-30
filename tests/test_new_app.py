"""Tests for new_app.py. Run: python3 -m unittest discover -s tests"""

import base64
import json
import re
import sys
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
import new_app as n
import sync_apps

COMMON = "0.8.0"
APPS = '[\n  {"name": "AppHub", "repo": "LukeNeedham/AppHub", "id": "apphub", "stack": "kmp"},\n  {"name": "Krillion wrapper", "repo": "LukeNeedham/krillion-wrapper", "id": "krillion-wrapper", "stack": "kmp"}\n]\n'


class Always(list):
    """An answer that is itself a list, to be returned whole every time (a plain list is a sequence of answers)."""


class FakeGithub:
    """A `call` that answers from a table of (method, path) and records what it was asked. An answer that is an Exception
    is raised; a list is taken one at a time, so that a second call can answer differently."""

    def __init__(self, answers=None):
        self.answers = answers or {}
        self.calls = []

    def __call__(self, method, path, body=None):
        self.calls.append((method, path, body))
        answer = self.answers.get((method, path), {})
        if isinstance(answer, list) and not isinstance(answer, Always):
            answer = answer.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def made(self, method):
        return [c for c in self.calls if c[0] == method]


def missing(path):
    return RuntimeError(f"GET {path} returned 404: Not Found")


def fake_keystore(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"keystore")


class Names(unittest.TestCase):
    def test_a_normal_name_passes(self):
        for name in ("LyricTutor", "Stickerboard", "LT-Companion", "my_app2", "Ab"):
            self.assertEqual(name, n.check_name(name))

    def test_a_bad_name_says_so(self):
        for name in ("", "A", "1App", "-app", "app-", "my app", "my--app", "a/b", "../x", "app.git", "x" * 51, "App\n", "é"):
            with self.assertRaises(ValueError, msg=repr(name)):
                n.check_name(name)

    def test_the_package_is_the_lower_case_letters_and_digits_of_the_name(self):
        self.assertEqual("com.lukeneedham.lyrictutor", n.package_name("LyricTutor"))
        self.assertEqual("com.lukeneedham.ltcompanion", n.package_name("LT-Companion"))
        self.assertEqual("com.lukeneedham.myapp2", n.package_name("my_app2"))


class AppsJson(unittest.TestCase):
    def test_the_app_is_added_as_the_last_entry_in_the_layout_of_the_file(self):
        new = n.add_to_apps_json(APPS, "LyricTutor", "LukeNeedham/LyricTutor", "kmp")

        self.assertEqual(
            '[\n  {"name": "AppHub", "repo": "LukeNeedham/AppHub", "id": "apphub", "stack": "kmp"},\n  {"name": "Krillion wrapper", "repo": "LukeNeedham/krillion-wrapper", "id": "krillion-wrapper", "stack": "kmp"},\n'
            '  {"name": "LyricTutor", "repo": "LukeNeedham/LyricTutor", "id": "lyrictutor", "stack": "kmp"}\n]\n', new)
        self.assertEqual({"name": "LyricTutor", "repo": "LukeNeedham/LyricTutor", "id": "lyrictutor", "stack": "kmp"}, json.loads(new)[-1])

    def test_the_real_file_stays_valid_and_gains_exactly_one_entry(self):
        text = (n.TOOLS / "apps.json").read_text()
        # A name that is not in the file, whatever apps it holds by now
        new = n.add_to_apps_json(text, "ANewApp", "LukeNeedham/ANewApp", "kmp")
        self.assertEqual(json.loads(text) + [{"name": "ANewApp", "repo": "LukeNeedham/ANewApp", "id": "anewapp", "stack": "kmp"}], json.loads(new))

    def test_an_app_that_is_listed_is_not_added_again(self):
        self.assertIsNone(n.add_to_apps_json(APPS, "AppHub", "LukeNeedham/AppHub", "kmp"))
        self.assertIsNone(n.add_to_apps_json(APPS, "Other", "lukeneedham/apphub", "kmp"), "the repo, whatever its case")
        self.assertIsNone(n.add_to_apps_json(APPS, "AppHub", "LukeNeedham/Else", "kmp"), "the name")

    def test_the_id_is_the_lower_case_name_with_hyphens(self):
        self.assertEqual("lt-companion", n.app_id("LT-Companion"))
        self.assertEqual("my-app2", n.app_id("my_app2"))
        self.assertEqual("lyrictutor", n.app_id("LyricTutor"))

    def test_an_id_that_is_taken_is_refused(self):
        with self.assertRaises(ValueError):
            n.add_to_apps_json(APPS, "Other", "LukeNeedham/Krillion_wrapper", "kmp")

    def test_a_file_with_no_trailing_newline_works(self):
        new = n.add_to_apps_json(APPS.rstrip(), "LyricTutor", "LukeNeedham/LyricTutor", "kmp")
        self.assertEqual(3, len(json.loads(new)))


class Scaffold(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_a_new_app_gets_the_basic_files(self):
        changed = n.scaffold(self.dir, "LyricTutor", COMMON, keystore=fake_keystore, year=2026)

        for path in (*n.WRAPPER_FILES, "settings.gradle.kts", ".gitignore", "LICENSE", "app/debug.keystore"):
            self.assertTrue((self.dir / path).is_file(), path)
            self.assertIn(path, changed)
        self.assertEqual("Copyright (c) 2026 Luke Needham. All rights reserved.\n", (self.dir / "LICENSE").read_text())

    def test_the_wrapper_is_a_copy_and_gradlew_can_be_run(self):
        n.scaffold(self.dir, "LyricTutor", COMMON, keystore=fake_keystore)

        for path in n.WRAPPER_FILES:
            self.assertEqual((n.TOOLS / path).read_bytes(), (self.dir / path).read_bytes(), path)
        self.assertTrue((self.dir / "gradlew").stat().st_mode & stat.S_IXUSR)

    def test_the_settings_keep_the_repository_rules_add_the_library_and_name_the_project_and_module(self):
        n.scaffold(self.dir, "LyricTutor", COMMON, keystore=fake_keystore)
        settings = (self.dir / "settings.gradle.kts").read_text()
        source = (n.TOOLS / "settings.gradle.kts").read_text()

        self.assertIn('rootProject.name = "LyricTutor"', settings)
        self.assertIn('include(":app")', settings)
        self.assertNotIn(":common", settings)
        self.assertNotIn("ci-workflows\"", settings.replace("lukeneedham.github.io/ci-workflows/maven", ""))
        self.assertIn("includeGroupByRegex", settings)
        # The library's repository is asked only for its own group, and only in the dependency repositories
        library = 'maven("https://lukeneedham.github.io/ci-workflows/maven") {\n            content { includeGroup("com.lukeneedham") }'
        self.assertEqual(1, settings.count(library))
        self.assertGreater(settings.index(library), settings.index("dependencyResolutionManagement"))
        # Everything else is this repo's own, so a change of its rules reaches the new apps
        self.assertEqual(
            source.replace('rootProject.name = "ci-workflows"', 'rootProject.name = "LyricTutor"').replace('include(":common")\ninclude(":common-uitest")', 'include(":app")'),
            settings.replace(n.MAVEN_REPOSITORY, "", 1))

    def test_the_gitignore_does_not_ignore_the_keystore(self):
        n.scaffold(self.dir, "LyricTutor", COMMON, keystore=fake_keystore)
        lines = (self.dir / ".gitignore").read_text().splitlines()

        self.assertEqual([".gradle/", "build/", ".kotlin/", "local.properties", ".idea/"], lines)
        self.assertFalse(any("keystore" in line for line in lines))

    def test_what_the_app_has_is_never_overwritten(self):
        (self.dir / "LICENSE").write_text("MIT License\n")
        (self.dir / "app").mkdir()
        (self.dir / "app" / "debug.keystore").write_bytes(b"mine")

        changed = n.scaffold(self.dir, "LyricTutor", COMMON, keystore=lambda p: self.fail("the keystore is there"))

        self.assertNotIn("LICENSE", changed)
        self.assertNotIn("app/debug.keystore", changed)
        self.assertEqual("MIT License\n", (self.dir / "LICENSE").read_text())
        self.assertEqual(b"mine", (self.dir / "app" / "debug.keystore").read_bytes())

    def test_a_second_run_changes_nothing(self):
        n.scaffold(self.dir, "LyricTutor", COMMON, keystore=fake_keystore)
        self.assertEqual([], n.scaffold(self.dir, "LyricTutor", COMMON, keystore=lambda p: self.fail("the keystore is there")))

    @unittest.skipUnless(shutil.which("keytool"), "needs a JDK")
    def test_the_real_keystore_opens_with_the_standard_debug_credentials(self):
        path = self.dir / "app" / "debug.keystore"
        n.make_debug_keystore(path)

        listing = subprocess.run(
            ["keytool", "-list", "-keystore", str(path), "-storepass", "android", "-alias", "androiddebugkey"],
            capture_output=True, text=True)
        self.assertEqual(0, listing.returncode, listing.stderr)
        self.assertIn("androiddebugkey", listing.stdout)

    def test_the_first_sync_and_the_scaffold_are_both_in_the_first_commit(self):
        changed = n.set_up_app(self.dir, "LyricTutor", COMMON, "kmp", keystore=fake_keystore)

        self.assertIn("CLAUDE.md", changed)
        self.assertIn(".github/workflows/trigger_on_pull_request.yml", changed)
        self.assertIn(".claude/skills/lukeneedham-conventions/SKILL.md", changed)
        self.assertIn("settings.gradle.kts", changed)
        self.assertIn("app/debug.keystore", changed)
        # What the sync would make is already there, so its next run opens no PR
        self.assertEqual([], sync_apps.sync_app(self.dir, "kmp"))


class PushFirstCommit(unittest.TestCase):
    """The real clone, commit and push, against a bare repo on disk standing in for GitHub."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name) / "remote"
        self.bare = self.base / "LukeNeedham" / "LyricTutor.git"
        seed = Path(self._tmp.name) / "seed"
        seed.mkdir()
        self.run_git(seed, "init", "--quiet", "-b", "main")
        (seed / "README.md").write_text("# LyricTutor\n")
        self.run_git(seed, "add", "-A")
        self.run_git(seed, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "--quiet", "-m", "Initial commit")
        self.bare.parent.mkdir(parents=True)
        self.run_git(seed, "clone", "--quiet", "--bare", str(seed), str(self.bare))
        self.run_git(self.bare, "config", "receive.denyCurrentBranch", "ignore")
        self.work = Path(self._tmp.name) / "work"
        self.work.mkdir()
        saved = n.os.environ.get("SYNC_GIT_BASE")
        n.os.environ["SYNC_GIT_BASE"] = str(self.base)
        self.addCleanup(lambda: n.os.environ.pop("SYNC_GIT_BASE") if saved is None else n.os.environ.__setitem__("SYNC_GIT_BASE", saved))

    @staticmethod
    def run_git(directory, *args):
        return subprocess.run(["git", *args], cwd=directory, check=True, capture_output=True, text=True).stdout

    def test_the_first_commit_lands_on_main_with_the_project_and_the_readme_kept(self):
        changed = n.push_first_commit("LukeNeedham/LyricTutor", "LyricTutor", None, str(self.work), COMMON, "kmp", keystore=fake_keystore)

        self.assertIn("app/debug.keystore", changed)
        log = self.run_git(self.bare, "log", "--format=%s", "main").splitlines()
        self.assertEqual([n.COMMIT_MESSAGE, "Initial commit"], log)
        self.assertNotIn("[skip ci]", log[0], "there is a project now: the push starts its main build")
        files = self.run_git(self.bare, "ls-tree", "-r", "--name-only", "main").splitlines()
        for path in ("README.md", "CLAUDE.md", "LICENSE", "settings.gradle.kts", "gradlew", "app/debug.keystore",
                     ".github/workflows/trigger_on_pull_request.yml", ".claude/skills/lukeneedham-conventions/SKILL.md"):
            self.assertIn(path, files)
        mode = self.run_git(self.bare, "ls-tree", "main", "gradlew").split()[0]
        self.assertEqual("100755", mode, "gradlew stays executable in git")

    def test_a_second_run_pushes_nothing(self):
        n.push_first_commit("LukeNeedham/LyricTutor", "LyricTutor", None, str(self.work), COMMON, "kmp", keystore=fake_keystore)
        before = self.run_git(self.bare, "rev-parse", "main")
        second_work = Path(self._tmp.name) / "work2"
        second_work.mkdir()

        changed = n.push_first_commit("LukeNeedham/LyricTutor", "LyricTutor", None, str(second_work), COMMON, "kmp", keystore=fake_keystore)

        self.assertEqual([], changed)
        self.assertEqual(before, self.run_git(self.bare, "rev-parse", "main"))


class CreateRepo(unittest.TestCase):
    def github(self, extra=None):
        answers = {
            ("GET", "/user"): {"login": "LukeNeedham"},
            ("GET", "/repos/LukeNeedham/LyricTutor"): missing("/repos/LukeNeedham/LyricTutor"),
            ("POST", "/user/repos"): {"default_branch": "main"},
        }
        answers.update(extra or {})
        return FakeGithub(answers)

    def test_the_repo_is_created_with_a_readme_so_that_main_exists(self):
        call = self.github()

        repo = n.create_repo(call, "LyricTutor", private=True, stack="kmp")

        self.assertEqual("LukeNeedham/LyricTutor", repo)
        (_, _, body), = call.made("POST")
        self.assertEqual({"name": "LyricTutor", "private": True, "auto_init": True, "description": "LyricTutor, an Android app"}, body)

    def test_a_repo_is_public_unless_private_is_asked_for(self):
        call = self.github()
        n.create_repo(call, "LyricTutor", private=False, stack="kmp")
        self.assertIs(False, call.made("POST")[0][2]["private"])

    def test_another_default_branch_is_renamed_to_main(self):
        call = self.github({("POST", "/user/repos"): {"default_branch": "master"}})

        n.create_repo(call, "LyricTutor", private=False, stack="kmp")

        self.assertIn(("POST", "/repos/LukeNeedham/LyricTutor/branches/master/rename", {"new_name": "main"}), call.calls)

    def test_main_is_not_renamed(self):
        call = self.github()
        n.create_repo(call, "LyricTutor", private=False, stack="kmp")
        self.assertEqual([], [c for c in call.calls if "rename" in c[1]])

    def test_a_repo_that_exists_is_an_error(self):
        call = self.github({("GET", "/repos/LukeNeedham/LyricTutor"): {"name": "LyricTutor"}})

        with self.assertRaisesRegex(RuntimeError, "already exists"):
            n.create_repo(call, "LyricTutor", private=False, stack="kmp")
        self.assertEqual([], call.made("POST"))

    def test_resume_carries_on_with_the_repo_that_exists_and_creates_nothing(self):
        call = self.github({("GET", "/repos/LukeNeedham/LyricTutor"): {"name": "LyricTutor"}})

        repo = n.create_repo(call, "LyricTutor", private=False, stack="kmp", resume=True)

        self.assertEqual("LukeNeedham/LyricTutor", repo)
        self.assertEqual([], call.made("POST"))

    def test_a_token_of_another_account_is_refused_before_anything_is_made(self):
        call = self.github({("GET", "/user"): {"login": "someone-else"}})

        with self.assertRaisesRegex(RuntimeError, "someone-else"):
            n.create_repo(call, "LyricTutor", private=False, stack="kmp")
        self.assertEqual([], call.made("POST"))

    def test_an_error_other_than_not_found_is_not_taken_for_a_free_name(self):
        call = self.github({("GET", "/repos/LukeNeedham/LyricTutor"): RuntimeError("GET /repos/x returned 500: oops")})

        with self.assertRaisesRegex(RuntimeError, "500"):
            n.create_repo(call, "LyricTutor", private=False, stack="kmp")
        self.assertEqual([], call.made("POST"))


class RegisterApp(unittest.TestCase):
    PATH = f"/repos/{n.COMMON_REPO}/contents/apps.json"

    def file(self, text, sha="abc"):
        return {"content": base64.b64encode(text.encode()).decode(), "sha": sha}

    def test_it_commits_the_new_file_to_main_with_the_sha_it_read(self):
        call = FakeGithub({("GET", f"{self.PATH}?ref=main"): self.file(APPS, "s1")})

        added = n.register_app(call, "LyricTutor", "LukeNeedham/LyricTutor", "kmp")

        self.assertTrue(added)
        (_, path, body), = call.made("PUT")
        self.assertEqual(self.PATH, path)
        self.assertEqual({"message", "content", "sha", "branch"}, set(body))
        self.assertEqual(("s1", "main", "Add LyricTutor to apps.json"), (body["sha"], body["branch"], body["message"]))
        committed = json.loads(base64.b64decode(body["content"]))
        self.assertEqual({"name": "LyricTutor", "repo": "LukeNeedham/LyricTutor", "id": "lyrictutor", "stack": "kmp"}, committed[-1])
        self.assertEqual(3, len(committed), "only the one entry is added")

    def test_an_app_that_is_listed_makes_no_commit(self):
        call = FakeGithub({("GET", f"{self.PATH}?ref=main"): self.file(APPS)})

        self.assertFalse(n.register_app(call, "AppHub", "LukeNeedham/AppHub", "kmp"))
        self.assertEqual([], call.made("PUT"))

    def test_a_commit_that_landed_in_between_is_retried_on_top_of_it(self):
        newer = APPS.replace("\n]\n", ',\n  {"name": "Other", "repo": "LukeNeedham/Other"}\n]\n')
        call = FakeGithub({
            ("GET", f"{self.PATH}?ref=main"): [self.file(APPS, "old"), self.file(newer, "new")],
            ("PUT", self.PATH): [RuntimeError(f"PUT {self.PATH} returned 409: conflict"), {}],
        })

        self.assertTrue(n.register_app(call, "LyricTutor", "LukeNeedham/LyricTutor", "kmp"))

        puts = call.made("PUT")
        self.assertEqual(["old", "new"], [p[2]["sha"] for p in puts])
        self.assertEqual(["AppHub", "Krillion wrapper", "Other", "LyricTutor"], [a["name"] for a in json.loads(base64.b64decode(puts[1][2]["content"]))])

    def test_another_error_is_not_retried(self):
        call = FakeGithub({
            ("GET", f"{self.PATH}?ref=main"): self.file(APPS),
            ("PUT", self.PATH): RuntimeError(f"PUT {self.PATH} returned 403: protected branch"),
        })

        with self.assertRaisesRegex(RuntimeError, "403"):
            n.register_app(call, "LyricTutor", "LukeNeedham/LyricTutor", "kmp")
        self.assertEqual(1, len(call.made("PUT")))


class CreateApp(unittest.TestCase):
    """The order of the steps, and what is reported. The push is a stub: it is tested with the files above."""

    def run_it(self, pushed=("a", "b"), listed=False, stack="kmp", private_repo=False, **kwargs):
        events = []
        answers = {
            ("GET", "/user"): {"login": "LukeNeedham"},
            ("GET", "/repos/LukeNeedham/LyricTutor"): [missing("x"), {"private": private_repo}],
            ("POST", "/user/repos"): {"default_branch": "main"},
            ("GET", f"/repos/{n.COMMON_REPO}/releases?per_page=100"): Always([{"tag_name": "common-0.8.0"}, {"tag_name": "v1", "draft": False}]),
            ("GET", f"/repos/{n.COMMON_REPO}/tags?per_page=100"): Always([{"name": "common-0.7.0"}]),
            ("GET", f"/repos/{n.COMMON_REPO}/contents/apps.json?ref=main"): {
                "content": base64.b64encode((APPS if not listed else APPS.replace("AppHub", "LyricTutor")).encode()).decode(), "sha": "s"},
        }
        call = FakeGithub(answers)

        def make_caller(token):
            def with_token(method, path, body=None):
                events.append((method, path, token))
                return call(method, path, body)
            return with_token

        def push(repo, name, token, work, common_version, stack):
            events.append(("push", repo, token, common_version))
            return list(pushed)

        secrets = []
        original = sync_apps.sync_secret
        sync_apps.sync_secret = lambda app, token, commit, dry_run: secrets.append((app["repo"], token, commit)) or (" set" if commit else "")
        self.addCleanup(setattr, sync_apps, "sync_secret", original)
        lines = n.create_app("LyricTutor", stack, push=push, make_caller=make_caller, **kwargs)
        return lines, events, secrets

    def test_a_blank_project_gets_only_its_repo_and_its_line_in_apps_json(self):
        lines, events, secrets = self.run_it(stack="blank", create_token="create", sync_token="sync", commit_token="commit")

        self.assertNotIn("push", [e[0] for e in events])
        self.assertEqual([], secrets)
        self.assertIn(("PUT", f"/repos/{n.COMMON_REPO}/contents/apps.json"), [(e[0], e[1]) for e in events])
        self.assertEqual(["repo https://github.com/LukeNeedham/LyricTutor (public)", "stack blank", "apps.json: LyricTutor added"], lines)

    def test_a_private_blank_project_is_not_named_in_the_public_apps_json(self):
        lines, events, _ = self.run_it(stack="blank", private_repo=True, create_token="create", sync_token="sync")

        self.assertNotIn("PUT", [e[0] for e in events])
        self.assertEqual("apps.json: LyricTutor not listed, as it is private", lines[-1])

    def test_the_steps_run_in_order_and_the_app_is_listed_last(self):
        lines, events, secrets = self.run_it(create_token="create", sync_token="sync", commit_token="commit")

        kinds = [(e[0], e[1]) for e in events]
        self.assertLess(kinds.index(("POST", "/user/repos")), kinds.index(("push", "LukeNeedham/LyricTutor")))
        self.assertLess(kinds.index(("push", "LukeNeedham/LyricTutor")), kinds.index(("PUT", f"/repos/{n.COMMON_REPO}/contents/apps.json")))
        self.assertEqual([("LukeNeedham/LyricTutor", "sync", "commit")], secrets)
        self.assertEqual(
            ["repo https://github.com/LukeNeedham/LyricTutor (public)", "shared library common 0.8.0", "stack kmp", "first commit on main: 2 files",
             "secret GENERATED_COMMIT_TOKEN set", "apps.json: LyricTutor added"], lines)

    def test_the_newest_library_version_of_the_releases_and_the_tags_goes_to_the_push(self):
        _, events, _ = self.run_it(create_token="t")
        self.assertEqual(["0.8.0"], [e[3] for e in events if e[0] == "push"])

    def test_the_repo_is_made_with_the_create_token_and_the_rest_with_the_sync_token(self):
        _, events, _ = self.run_it(create_token="create", sync_token="sync", commit_token="c")

        self.assertEqual({"create"}, {e[2] for e in events if e[:2] == ("POST", "/user/repos")})
        self.assertEqual({"sync"}, {e[2] for e in events if e[0] == "push" or e[0] == "PUT"})

    def test_one_token_does_everything_when_only_one_is_given(self):
        for kwargs in ({"create_token": "t"}, {"sync_token": "t"}):
            _, events, _ = self.run_it(**kwargs)
            self.assertEqual({"t"}, {e[2] for e in events}, kwargs)

    def test_no_token_is_an_error(self):
        with self.assertRaisesRegex(RuntimeError, "No token"):
            n.create_app("LyricTutor", "kmp")

    def test_a_bad_name_is_refused_before_anything_is_called(self):
        with self.assertRaises(ValueError):
            n.create_app("bad name", "kmp", create_token="t")

    def test_a_repo_that_is_set_up_and_listed_reports_that_nothing_was_left_to_do(self):
        lines, _, _ = self.run_it(pushed=(), listed=True, create_token="t")

        self.assertEqual("first commit: nothing to add, already done", lines[3])
        self.assertEqual("apps.json: LyricTutor was already listed", lines[5])

    def test_a_missing_commit_token_is_said_not_hidden(self):
        lines, _, _ = self.run_it(create_token="t")
        self.assertIn("secret GENERATED_COMMIT_TOKEN not set (no token for it)", lines)

    def test_a_token_that_may_not_create_repos_gets_the_hint(self):
        call = FakeGithub({
            ("GET", "/user"): {"login": "LukeNeedham"},
            ("GET", "/repos/LukeNeedham/LyricTutor"): missing("x"),
            ("POST", "/user/repos"): RuntimeError("POST /user/repos returned 403: Resource not accessible by personal access token"),
        })

        with self.assertRaisesRegex(RuntimeError, "Create it first.*resume"):
            n.create_app("LyricTutor", "kmp", create_token="t", make_caller=lambda token: call)

    def test_a_private_repo_is_reported_as_private(self):
        lines, _, _ = self.run_it(create_token="t", private=True)
        self.assertEqual("repo https://github.com/LukeNeedham/LyricTutor (private)", lines[0])


class RenderedApp(unittest.TestCase):
    """The app of templates/new-app, rendered, against the rules of the docs. It cannot be compiled here (no Android SDK), so
    these checks are what stands between a typo in a template and a red first build."""

    PACKAGE = "com.lukeneedham.lyrictutor"
    PATH = "com/lukeneedham/lyrictutor"

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls._tmp.name)
        n.scaffold(cls.dir, "LyricTutor", COMMON, keystore=fake_keystore)
        src = cls.dir / "app" / "src"
        cls.common = src / "commonMain" / "kotlin" / "com" / "lukeneedham" / "lyrictutor"
        cls.android = src / "androidMain" / "kotlin" / "com" / "lukeneedham" / "lyrictutor"
        cls.sources = sorted(cls.dir.rglob("*.kt"))
        cls.shared = [p for p in cls.sources if "/commonMain/" in p.as_posix()]
        cls.main = [p for p in cls.sources if "/commonMain/" in p.as_posix() or "/androidMain/" in p.as_posix()]

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def text(self, relative):
        return (self.dir / relative).read_text()

    def ui(self, name):
        return (self.common / "ui" / name).read_text()

    @staticmethod
    def code(text):
        """[text] of Kotlin or Gradle without its comments."""
        return re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", text, flags=re.S))

    def test_every_template_is_a_tmpl_and_nothing_is_left_of_a_token_or_the_suffix(self):
        templates = n.TOOLS.joinpath(*n.TEMPLATE_DIRS["kmp"])
        self.assertTrue(all(p.name.endswith(n.TEMPLATE_SUFFIX) for p in templates.rglob("*") if p.is_file()))
        for path in self.dir.rglob("*"):
            if path.is_file() and path.suffix not in (".jar", ".keystore") and ".git" not in path.parts:
                self.assertEqual([], n.TOKEN_RE.findall(path.read_text()), path)
                self.assertFalse(path.name.endswith(n.TEMPLATE_SUFFIX), path)
        self.assertEqual([], [p for p in self.dir.rglob("*") if "__" in p.name])

    def test_the_app_is_in_the_files_the_task_names_in_the_source_sets_of_a_multiplatform_app(self):
        for relative in (
            "DebugKitSetup.kt", "di/KoinModules.kt",
            "ui/Root.kt", "ui/AppNavigation.kt", "ui/Router.kt", "ui/Route.kt",
            "ui/SettingsPage.kt", "ui/SettingsPageContent.kt", "ui/SettingsViewModel.kt", "ui/SettingsUiState.kt",
            "ui/theme/AppTheme.kt", "ui/theme/AppThemeValues.kt", "ui/theme/LightColors.kt", "ui/theme/DarkColors.kt", "ui/theme/ToDebugTheme.kt",
        ):
            self.assertTrue((self.common / relative).is_file(), f"commonMain: {relative}")
        for relative in ("App.kt", "MainActivity.kt"):
            self.assertTrue((self.android / relative).is_file(), f"androidMain: {relative}")
        src = "app/src"
        for relative in (
            f"{src}/androidMain/AndroidManifest.xml",
            f"{src}/androidMain/res/values/strings.xml",
            f"{src}/commonMain/composeResources/values/strings.xml",
            f"{src}/androidDebug/kotlin/{self.PATH}/screenshot/SettingsPage.kt",
            f"{src}/androidDebug/kotlin/{self.PATH}/screenshot/order.txt",
            f"{src}/commonTest/kotlin/{self.PATH}/SettingsViewModelTest.kt",
            "readme.yml",
        ):
            self.assertTrue((self.dir / relative).is_file(), relative)
        self.assertFalse((self.dir / "app/src/main").exists(), "an Android-only layout")

    def test_every_source_declares_the_package_of_its_folder(self):
        for path in self.sources:
            folder = path.parent.relative_to(self.dir / "app" / "src").parts[2:]  # after the source set, and kotlin
            package = re.search(r"(?m)^package (\S+)$", path.read_text()).group(1)
            self.assertEqual(".".join(folder), package, path)

    def test_the_braces_of_every_source_balance(self):
        for path in self.sources:
            code = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', path.read_text())  # strings
            code = self.code(code)
            for opening, closing in ("{}", "()", "[]"):
                self.assertEqual(code.count(opening), code.count(closing), f"{path}: {opening}{closing}")

    def test_the_versions_are_this_repos_and_the_library_is_the_one_asked_for(self):
        catalog = self.text("gradle/libs.versions.toml")
        repo = (n.TOOLS / "gradle" / "libs.versions.toml").read_text()
        for key in ("agp", "kotlin", "compose-plugin"):
            self.assertIn(re.search(rf'(?m)^{key} = "[^"]+"$', repo).group(0), catalog)
        kotlin = re.search(r'(?m)^kotlin = "([^"]+)"', repo).group(1)
        self.assertIn(f'ksp = "{kotlin}-2.0.4"', catalog)
        self.assertIn(f'common = "{COMMON}"', catalog)

    def test_every_alias_the_build_uses_is_in_the_catalog(self):
        catalog = self.text("gradle/libs.versions.toml")
        libraries, plugins = (
            {m.replace("-", ".") for m in re.findall(r"(?m)^([\w-]+) = ", section)}
            for section in re.split(r"(?m)^\[plugins\]", catalog.split("[libraries]")[1])
        )
        for build in ("build.gradle.kts", "app/build.gradle.kts"):
            for alias in re.findall(r"libs\.plugins\.([\w.]+)", self.text(build)):
                self.assertIn(alias, plugins, f"{build}: libs.plugins.{alias}")
            for alias in re.findall(r"libs\.(?!plugins\.|versions\.)([\w.]+)", self.text(build)):
                self.assertIn(alias, libraries, f"{build}: libs.{alias}")

    def test_the_dependencies_of_the_architecture_are_all_there(self):
        build = self.text("app/build.gradle.kts")
        for needle in (
            "libs.common", "compose.runtime", "compose.foundation", "compose.ui)", "compose.components.resources",
            "libs.compose.ui.tooling.preview", "libs.androidx.activity.compose",
            "libs.jetbrains.navigation3.ui", "libs.jetbrains.lifecycle.viewmodel.navigation3", "libs.jetbrains.lifecycle.runtime.compose",
            "libs.koin.core", "libs.koin.compose.viewmodel", "libs.koin.android", "platform(libs.koin.bom)",
            "libs.coil.compose",
            "libs.kotlinx.serialization.json", "libs.kotlinx.coroutines.core", "libs.kotlinx.coroutines.android", "libs.kotlinx.datetime",
            "libs.room.runtime", "libs.room.ktx", 'add("kspAndroid", libs.room.compiler)', "libs.datastore.preferences",
            "libs.media3.exoplayer", 'kotlin("test")', "libs.kotlinx.coroutines.test",
            "libs.plugins.kotlinMultiplatform", "libs.plugins.composeMultiplatform", "libs.plugins.kotlinSerialization",
            "libs.plugins.composeCompiler", "libs.plugins.androidApplication", "libs.plugins.ksp",
        ):
            self.assertIn(needle, build)
        self.assertNotIn("material", build.lower(), "no Material: the app has its own theme")

    def test_a_new_app_has_no_networking_until_the_skill_adds_it(self):
        everything = "".join(self.text(p) for p in ("app/build.gradle.kts", "gradle/libs.versions.toml", "app/src/androidMain/AndroidManifest.xml"))
        for word in ("ktor", "okhttp", "INTERNET"):
            self.assertNotIn(word, everything, f"{word}: networking is added by skills/networking-setup, only to an app that needs it")
        self.assertTrue((n.TOOLS / "skills" / "networking-setup" / "SKILL.md").is_file())

    def test_the_project_follows_the_standard_of_new_app_md(self):
        build = self.text("app/build.gradle.kts")
        self.assertIn(f'namespace = "{self.PACKAGE}"', build)
        self.assertIn(f'applicationId = "{self.PACKAGE}"', build)
        for needle in ("compileSdk = 36", "targetSdk = 36", "minSdk = 23", 'storeFile = file("debug.keystore")', "buildConfig = true",
                       "isMinifyEnabled = true", "isShrinkResources = true", "VERSION_17", "JVM_17"):
            self.assertIn(needle, build)
        self.assertIn(f'packageOfResClass = "{self.PACKAGE}.generated.resources"', build)
        self.assertIn(self.PACKAGE, self.text("app/proguard-rules.pro"))
        self.assertIn("com.lukeneedham.common.logger.LogEntry", self.text("app/proguard-rules.pro"))

    def test_the_app_is_multiplatform_with_the_android_target_and_no_other(self):
        build = self.code(self.text("app/build.gradle.kts"))
        self.assertIn("alias(libs.plugins.kotlinMultiplatform)", build)
        self.assertIn("androidTarget {", build)
        for other in ("iosX64", "iosArm64", "iosSimulatorArm64", "wasmJs", "js(", "jvm(", "linux", "macos", "mingw"):
            self.assertNotIn(other, build, f"a second target: {other}")
        self.assertNotIn("iosX64", self.text("app/build.gradle.kts").replace("no iosX64", ""), "no iosX64 target, ever (docs/app-shell.md)")
        # The way to add a target is said where it is added
        self.assertIn("docs/app-shell.md", self.text("app/build.gradle.kts"))

    def test_commonmain_uses_only_what_every_target_has(self):
        # `androidx.compose.ui.tooling.preview.Preview` is not banned: ui-tooling-preview has it in commonMain, and it is the only
        # `@Preview` the render of the previews in CI finds (docs/previews.md#the-preview-annotation)
        banned_imports = (
            "android.", "androidx.activity", "java.", "javax.", "org.koin.android", "kotlinx.coroutines.android",
            "androidx.compose.ui.res", "coil3.network.okhttp", "io.ktor.client.engine.okhttp",
            "androidx.room", "androidx.datastore", "androidx.media3",
        )
        for path in self.shared:
            text = path.read_text()
            for line in re.findall(r"(?m)^import (\S+)", text):
                for banned in banned_imports:
                    self.assertFalse(line.startswith(banned), f"{path.name}: import {line} is not in every target")
            for word in ("BuildConfig", "ComponentActivity", "Application()", "startKoin", "android.R"):
                self.assertNotIn(word, self.code(text), f"{path.name}: {word} belongs in androidMain")
            self.assertNotRegex(self.code(text), r"\bR\.(string|drawable|color)\b", f"{path.name}: android resources")
        build = self.text("app/build.gradle.kts")
        common_block = build.split("commonMain.dependencies {")[1].split("// What has no version")[0]
        for android_only in ("androidx.activity", "koin.android", "coil.network.okhttp", "ktor.client.okhttp", "libs.room", "libs.datastore",
                             "libs.media3", "compose.preview", "coroutines.android"):
            self.assertNotIn(android_only, common_block, f"commonMain depends on {android_only}")

    def test_the_android_entry_points_are_in_androidmain_and_nowhere_else(self):
        names = {p.name: p.read_text() for p in self.main}
        in_android = {p.name for p in self.main if "/androidMain/" in p.as_posix()}
        self.assertEqual({"App.kt", "MainActivity.kt"}, in_android)
        self.assertEqual(["MainActivity.kt"], [n_ for n_, t in names.items() if "ComponentActivity()" in t])
        self.assertEqual(["MainActivity.kt"], [n_ for n_, t in names.items() if "setContent" in t])
        self.assertIn("setContent { Root() }", names["MainActivity.kt"])
        self.assertEqual(["App.kt"], [n_ for n_, t in names.items() if "startKoin {" in t])
        manifest = self.text("app/src/androidMain/AndroidManifest.xml")
        self.assertIn('android:name=".App"', manifest)
        self.assertIn('android:name=".MainActivity"', manifest)

    def test_every_library_api_the_app_imports_exists_in_common(self):
        declarations = "\n".join(p.read_text() for p in (n.TOOLS / "common" / "src").rglob("*.kt"))
        used = {i for path in self.sources for i in re.findall(r"(?m)^import com\.lukeneedham\.common\.([\w.]+)$", path.read_text())}
        self.assertTrue(used)
        for name in used:
            simple = name.split(".")[-1]
            self.assertRegex(declarations, rf"\b(fun|class|object|val|var|interface)\s+(<[^>]*>\s*)?(\w+\.)?{simple}\b", f"common.{name}")

    def test_the_shell_is_the_one_of_app_shell_md(self):
        everything = {p.name: p.read_text() for p in self.main}
        for text in everything.values():
            for forbidden in ("NavHost(", "entryProvider {", "MaterialTheme", "material3"):
                self.assertNotIn(forbidden, text)
        root = everything["Root.kt"]
        self.assertLess(root.index("AppTheme {"), root.index("DebugRoot("))
        self.assertLess(root.index("DebugRoot("), root.index("AppNavigation()"))
        self.assertIn("toDebugTheme()", root)

    def test_the_router_has_a_branch_for_every_route_and_no_else(self):
        route, router = self.ui("Route.kt"), self.ui("Router.kt")
        members = re.findall(r"data (?:object|class) (\w+)", route)
        self.assertEqual(["Settings", "Debug", "Logs", "Crashes"], members)
        for member in members:
            self.assertIn(f"Route.{member} ->", router)
        self.assertNotIn("else ->", router)
        self.assertEqual(1, route.count("sealed interface Route : NavKey"))
        self.assertIn("Route.Settings -> SettingsPage(", router)
        for page in ("DebugPage", "LogsPage", "CrashesPage"):
            self.assertIn(f"{page}(", router)

    def test_every_route_is_registered_for_saving_the_back_stack(self):
        navigation = self.ui("AppNavigation.kt")
        members = re.findall(r"data (?:object|class) (\w+)", self.ui("Route.kt"))
        registered = re.findall(r"subclass\(Route\.(\w+)::class, Route\.\1\.serializer\(\)\)", navigation)
        self.assertEqual(sorted(members), sorted(registered), "iOS and the web have no reflection: every route is registered")
        self.assertIn("rememberNavBackStack(backStackConfig, Route.Settings)", navigation)
        self.assertIn("SavedStateConfiguration", navigation)

    def test_the_navigation_uses_the_page_transitions_of_the_library(self):
        navigation = self.ui("AppNavigation.kt")
        for line in (
            "transitionSpec = navForwardTransition(),",
            "popTransitionSpec = navBackTransition(),",
            "predictivePopTransitionSpec = navPredictiveBackTransition(),",
            "import com.lukeneedham.common.ui.navForwardTransition",
            "import com.lukeneedham.common.ui.navBackTransition",
            "import com.lukeneedham.common.ui.navPredictiveBackTransition",
        ):
            self.assertIn(line, navigation)

    def test_the_application_starts_the_library_first_then_koin(self):
        app = (self.android / "App.kt").read_text()
        body = app.split("override fun onCreate() {")[1]
        self.assertLess(body.index("super.onCreate()"), body.index("initDebugKit(BuildConfig.DEBUG)"))
        self.assertLess(body.index("initDebugKit(BuildConfig.DEBUG)"), body.index("startKoin"))
        setup = (self.common / "DebugKitSetup.kt").read_text()
        self.assertIn("fun initDebugKit(isDebug: Boolean)", setup)
        self.assertIn("DebugKit.init(DebugKitConfig(enabled = isDebug))", setup)

    def test_the_settings_page_is_the_page_pattern_with_a_file_for_each(self):
        page, content, model, state = (self.ui(f"Settings{x}.kt") for x in ("Page", "PageContent", "ViewModel", "UiState"))
        self.assertIn("fun SettingsPage(onOpenDebug: () -> Unit)", page)
        self.assertIn("koinViewModel<SettingsViewModel>()", page)
        self.assertNotIn("@Preview", page)
        self.assertIn("SettingsPageContent(state = state, onOpenDebug = onOpenDebug)", page)
        self.assertIn("internal fun SettingsPageContent(", content)
        self.assertIn("private fun Preview()", content)
        self.assertEqual(1, content.count("@Preview"))
        self.assertIn("class SettingsViewModel(", model)
        self.assertIn("class SettingsUiState(", state)
        for needle, text in (("fun SettingsPageContent", page), ("class SettingsViewModel", content), ("class SettingsUiState", content), ("fun SettingsPage(", model)):
            self.assertNotIn(needle, text)
        for forbidden in ("koinViewModel", "ViewModel()", "Flow<", "collectAsState"):
            self.assertNotIn(forbidden, content, "the content is stateless: state down, events up")

    def test_the_settings_page_shows_only_the_debug_button_that_opens_the_debug_page(self):
        content = self.ui("SettingsPageContent.kt")
        self.assertIn("DebugButton(onClick = onOpenDebug)", content)
        self.assertIn("Route.Settings -> SettingsPage(onOpenDebug = { navigateTo(Route.Debug) })", self.ui("Router.kt"))
        self.assertIn("Route.Debug -> DebugPage(", self.ui("Router.kt"))

    def test_all_text_of_the_ui_is_in_strings_xml_as_a_compose_resource(self):
        content = self.ui("SettingsPageContent.kt")
        self.assertIn("stringResource(Res.string.settings_title)", content)
        self.assertIn(f"import {self.PACKAGE}.generated.resources.Res", content)
        self.assertIn(f"import {self.PACKAGE}.generated.resources.settings_title", content)
        self.assertIn("import org.jetbrains.compose.resources.stringResource", content)
        self.assertNotRegex(content, r'text = "')
        strings = self.text("app/src/commonMain/composeResources/values/strings.xml")
        self.assertIn('<string name="settings_title">', strings)
        # The name under the launcher icon is the platform's: the manifest reads it
        self.assertIn('<string name="app_name">LyricTutor</string>', self.text("app/src/androidMain/res/values/strings.xml"))
        self.assertIn('android:label="@string/app_name"', self.text("app/src/androidMain/AndroidManifest.xml"))

    def test_the_theme_is_the_apps_own_and_maps_every_debug_colour(self):
        theme, values, mapping = (self.ui(f"theme/{x}.kt") for x in ("AppTheme", "AppThemeValues", "ToDebugTheme"))
        colors = values
        # The colours are grouped in `AppThemeValues.colors`, never loose in it
        self.assertIn("val colors: Colors", values)
        self.assertIn("data class Colors(", values)
        self.assertIn("data class Typefaces(", values)
        self.assertIn("val typefaces: Typefaces", values)
        self.assertNotIn("fontFamily", values)
        self.assertNotRegex(values, r"(?m)^    val \w+: (Color|FontFamily)\b")
        self.assertIn("object AppTheme", theme)
        self.assertIn("fun AppTheme(", theme)
        self.assertIn("val current: AppThemeValues", theme)
        self.assertIn("isSystemInDarkTheme()", theme)
        # Only the colours differ between light and dark: the typefaces are built once, in AppTheme
        self.assertIn("colors = if (darkTheme) DarkColors else LightColors", theme)
        self.assertIn("typefaces = AppThemeValues.Typefaces(", theme)
        self.assertNotRegex(" ".join(self.ui(f"theme/{x}.kt") for x in ("LightColors", "DarkColors")), r"Typefaces|FontFamily")
        debug_theme = (n.TOOLS / "common/src/commonMain/kotlin/com/lukeneedham/common/ui/DebugTheme.kt").read_text()
        for field in re.findall(r"(?m)^    val (\w+):", debug_theme):
            self.assertRegex(mapping, rf"(?m)^    {field} = [\w.]+,", f"DebugTheme.{field}")
        # The app's own colours are named for their use, never for a Material slot (docs/app-conventions.md, Theme)
        for slot in ("primary", "onPrimary", "secondary", "surface", "surfaceVariant", "onSurface", "onBackground", "outline", "error"):
            self.assertNotRegex(colors, rf"val {slot}: ", f"AppThemeValues.Colors.{slot} is a Material slot")

    def test_the_screenshot_package_passes_the_checks_of_ci(self):
        import check_screenshot_package as check

        self.assertEqual([], check.setup_problems(self.dir))
        screenshot = self.dir / "app/src/androidDebug/kotlin/com/lukeneedham/lyrictutor/screenshot/SettingsPage.kt"
        self.assertEqual([], check.problems(screenshot.read_text()))
        self.assertEqual(["SettingsPage"], check.preview_names(self.dir))
        self.assertEqual("SettingsPage\n", (screenshot.parent / "order.txt").read_text())
        # The Preview of ui-tooling-preview: the one the scanner of CI looks for
        self.assertIn("import androidx.compose.ui.tooling.preview.Preview", screenshot.read_text())
        # The whole generated app, commonMain included: the JetBrains annotation is never found by the render of the previews
        from checks import conventions
        self.assertEqual([], [v for v in conventions.check(self.dir, structure=False) if v.rule == "preview-import"])

    def test_the_resources_are_well_formed_and_the_manifest_resolves_into_them(self):
        import xml.etree.ElementTree as ET

        for folder in ("androidMain", "commonMain/composeResources"):
            for path in (self.dir / "app" / "src" / folder).rglob("*.xml"):
                ET.parse(path)
        manifest = self.text("app/src/androidMain/AndroidManifest.xml")
        self.assertIn('android:icon="@mipmap/ic_launcher"', manifest)
        self.assertNotIn("android.permission", manifest, "no permission until a feature needs it (skills/networking-setup)")
        self.assertIn('android:theme="@style/Theme.App"', manifest)
        res = "app/src/androidMain/res"
        self.assertIn('<style name="Theme.App"', self.text(f"{res}/values/themes.xml"))
        # An <adaptive-icon> needs API 26, and the app starts at 23: it is in the folder for 26 and up (a build fails otherwise),
        # with a plain icon below it. The icon job of CI looks in mipmap-anydpi* and takes the adaptive one
        self.assertIn("<adaptive-icon", self.text(f"{res}/mipmap-anydpi-v26/ic_launcher.xml"))
        self.assertNotIn("<adaptive-icon", self.text(f"{res}/mipmap-anydpi/ic_launcher.xml"))
        self.assertIn("<layer-list", self.text(f"{res}/mipmap-anydpi/ic_launcher.xml"))
        self.assertTrue((self.dir / f"{res}/drawable/ic_launcher_foreground.xml").is_file())
        self.assertIn('name="ic_launcher_background"', self.text(f"{res}/values/colors.xml"))

    def test_no_adaptive_icon_sits_where_the_minimum_android_version_cannot_have_it(self):
        build = self.text("app/build.gradle.kts")
        min_sdk = int(re.search(r"minSdk = (\d+)", build).group(1))
        for icon in (self.dir / "app" / "src" / "androidMain" / "res").rglob("*.xml"):
            if icon.parent.name.startswith("mipmap") and "<adaptive-icon" in icon.read_text():
                self.assertTrue(
                    min_sdk >= 26 or re.search(r"-v(2[6-9]|[3-9]\d)\b", icon.parent.name),
                    f"{icon.relative_to(self.dir)}: an adaptive icon needs API 26, and minSdk is {min_sdk}")

    def test_the_icon_renderer_of_ci_finds_the_adaptive_icon_and_not_the_plain_one(self):
        import render_app_icon

        manifests = list((self.dir / "app" / "src").rglob("AndroidManifest.xml"))
        self.assertEqual(1, len(manifests))
        res = manifests[0].parent / "res"
        found = None
        for folder in sorted(res.glob("mipmap-anydpi*"), reverse=True):  # the lookup of render_app_icon.py: -v26 before the bare one
            f = folder / "ic_launcher.xml"
            if f.exists() and __import__("xml.etree.ElementTree", fromlist=["x"]).parse(f).getroot().tag == "adaptive-icon":
                found = f
                break
        self.assertEqual("mipmap-anydpi-v26", found.parent.name)

    def test_the_readme_generator_can_read_the_project_and_accepts_the_readme_yml(self):
        import generate_readme

        data = generate_readme.load(self.dir)
        self.assertEqual("LyricTutor", data["name"])
        facts = generate_readme.facts(self.dir, stack="kmp")
        self.assertEqual((23, 36, "All rights reserved"), (facts.min_sdk, facts.compile_sdk, facts.license))
        # The one thing missing is what CI makes on the first PR: the images of the screenshots
        missing = generate_readme.problems(data, self.dir)
        self.assertEqual(1, len(missing))
        self.assertIn("no screenshots in docs/screenshots/", missing[0])
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp)
            n.scaffold(app, "LyricTutor", COMMON, keystore=fake_keystore)
            (app / "docs" / "screenshots").mkdir(parents=True)
            (app / "docs" / "screenshots" / "01-SettingsPage.png").write_bytes(b"png")
            self.assertEqual([], generate_readme.problems(generate_readme.load(app), app))
            # So the sync's report on the app has nothing to say once the first PR has run
            self.assertEqual("", sync_apps.readme_note(app))

    def test_a_name_that_yaml_would_read_as_something_else_is_still_a_name(self):
        import generate_readme

        for name in ("No", "On", "Null", "True", "Yes"):
            with tempfile.TemporaryDirectory() as tmp:
                app = Path(tmp)
                n.scaffold(app, name, COMMON, keystore=fake_keystore)
                self.assertEqual(name, generate_readme.load(app)["name"])

    def test_the_viewmodel_test_is_a_commontest_that_runs_on_every_target_and_agrees_with_the_koin_module(self):
        test = self.text(f"app/src/commonTest/kotlin/{self.PATH}/SettingsViewModelTest.kt")
        self.assertIn("import kotlin.test.Test", test)
        self.assertNotIn("org.junit", test)
        self.assertNotIn("`", test, "a name with spaces is not allowed on every target")
        self.assertIn("SettingsViewModel(isDebugEnabled = true)", test)
        self.assertIn("SettingsViewModel(isDebugEnabled = DebugKit.enabled)", (self.common / "di" / "KoinModules.kt").read_text())
        self.assertIn("class SettingsViewModel(isDebugEnabled: Boolean)", self.ui("SettingsViewModel.kt"))

    def test_a_second_run_changes_nothing_and_an_existing_file_is_kept(self):
        self.assertEqual([], n.scaffold(self.dir, "LyricTutor", COMMON, keystore=lambda p: self.fail("there")))
        with tempfile.TemporaryDirectory() as other:
            other = Path(other)
            (other / "app").mkdir()
            (other / "app" / "build.gradle.kts").write_text("mine")
            changed = n.scaffold(other, "LyricTutor", COMMON, keystore=fake_keystore)
            self.assertEqual("mine", (other / "app" / "build.gradle.kts").read_text())
            self.assertNotIn("app/build.gradle.kts", changed)

    def test_a_template_with_a_token_that_nothing_fills_is_refused(self):
        with tempfile.TemporaryDirectory() as tools:
            tools = Path(tools)
            template = tools.joinpath(*n.TEMPLATE_DIRS["kmp"])
            template.mkdir(parents=True)
            (template / "a.txt.tmpl").write_text("hello __NOT_A_TOKEN__")
            (tools / "gradle").mkdir()
            (tools / "gradle" / "libs.versions.toml").write_text('agp = "1"\nkotlin = "2"\ncompose-plugin = "3"\n')
            with self.assertRaisesRegex(ValueError, "__NOT_A_TOKEN__"):
                n.render_templates(Path(tools) / "out", n.template_values("LyricTutor", COMMON, tools), [], "kmp", tools)


class TemplatesPassTheCatalogRules(unittest.TestCase):
    def test_a_new_app_and_a_new_wrapper_pass_the_catalog_rules_of_the_conventions_job(self):
        import tempfile
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from checks import catalog
        from checks.conventions import Violation
        for stack in ("kmp", "webview"):
            with tempfile.TemporaryDirectory() as folder:
                n.render_templates(Path(folder), n.template_values("MyApp", COMMON), [], stack)
                self.assertEqual([], [repr(v) for v in catalog.check(folder, Violation)], stack)


class NextJsScaffold(unittest.TestCase):
    """The website of templates/next-js. Its real check is that it builds (`yarn lint`, `typecheck`, `test` and `build`), which needs
    the network and Node 24, so this keeps its rules: the files, the tokens, the layers and the Page and PageContent split."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.installed = []
        self.changed = n.scaffold_next_js(self.dir, "My_Site", year=2026, install=lambda d: (self.installed.append(d), (d / "yarn.lock").write_text("")))

    def text(self, relative):
        return (self.dir / relative).read_text()

    def test_it_has_what_a_next_js_project_is_synced_and_what_it_builds_with(self):
        for relative in (".claude/skills/next-js-conventions/SKILL.md",):
            self.assertFalse((self.dir / relative).exists(), "the skill is the sync's, not the scaffold's")
        for relative in ("package.json", "tsconfig.json", "next.config.ts", ".prettierrc.json", "vitest.config.mts", "eslint.config.ts",
                         ".gitignore", "LICENSE", "README.md", "yarn.lock", "src/app/page.tsx", "src/app/layout.tsx"):
            self.assertTrue((self.dir / relative).is_file(), relative)
            self.assertIn(relative, self.changed)
        self.assertEqual("Copyright (c) 2026 Luke Needham. All rights reserved.\n", self.text("LICENSE"))

    def test_the_readme_that_github_made_with_the_repo_is_replaced_by_the_one_of_the_template(self):
        # The repo is created with a README, so that `main` exists: `# Name` and a line under it. It fails the Prettier check of `yarn lint`,
        # and the template's README (how to run the site, how the code is organised) would never land, as nothing is overwritten
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "README.md").write_text("# MySite\nMySite, a website")

            changed = n.scaffold_next_js(folder, "MySite", install=lambda d: (d / "yarn.lock").write_text(""))

            self.assertIn("README.md", changed)
            text = (folder / "README.md").read_text()
            self.assertIn("Generated from readme.yml", text)
            self.assertIn("## Getting started as a developer", text)
            self.assertIn("# MySite\n\nTODO", text)

    def test_the_readme_is_generated_from_the_readme_yml_of_the_site_and_the_check_agrees(self):
        import generate_readme
        self.assertIn("readme.yml", self.changed)
        self.assertEqual([], generate_readme.problems(generate_readme.load(self.dir), self.dir, "next-js"))
        self.assertEqual(generate_readme.render(generate_readme.load(self.dir), "LukeNeedham/My_Site", generate_readme.facts(self.dir, "LukeNeedham/My_Site", "next-js"), "next-js"),
                         self.text("README.md"))
        self.assertIn("# My_Site\n", self.text("README.md"))
        self.assertIn("yarn lint", self.text("README.md"))

    def test_a_readme_with_something_in_it_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "README.md").write_text("# MySite\n\nMy own words.\n\nMore of them.\n")

            changed = n.scaffold_next_js(folder, "MySite", install=lambda d: (d / "yarn.lock").write_text(""))

            self.assertNotIn("README.md", changed)
            self.assertIn("My own words.", (folder / "README.md").read_text())

    def test_what_is_a_stub_readme(self):
        self.assertTrue(n.is_github_readme_stub("# MySite\nMySite, a website", "MySite"))
        self.assertTrue(n.is_github_readme_stub("# MySite\n", "MySite"))
        self.assertFalse(n.is_github_readme_stub("# Other\nMySite, a website", "MySite"), "the title is of another project")
        self.assertFalse(n.is_github_readme_stub("# MySite\n\none\n\ntwo\n", "MySite"), "three lines are no stub")
        self.assertFalse(n.is_github_readme_stub("", "MySite"))

    def test_the_lockfile_is_made_once_and_nothing_is_overwritten(self):
        self.assertEqual([self.dir], self.installed)
        self.assertEqual([], n.scaffold_next_js(self.dir, "My_Site", install=lambda d: self.fail("installed again")))

    def test_the_name_is_filled_in_and_the_package_name_is_a_valid_one(self):
        package = json.loads(self.text("package.json"))
        self.assertEqual("my-site", package["name"])
        self.assertIn("My_Site", self.text("src/app/layout.tsx"))
        for path in self.dir.rglob("*"):
            if path.is_file() and path.name != "yarn.lock":
                self.assertEqual([], n.TOKEN_RE.findall(path.read_text()), path)
                self.assertFalse(path.name.endswith(".tmpl"), path)

    def test_the_scripts_are_the_ones_the_pr_workflow_runs(self):
        scripts = json.loads(self.text("package.json"))["scripts"]
        for name in ("lint", "typecheck", "test", "build"):
            self.assertIn(name, scripts)
        self.assertEqual("24.x", json.loads(self.text("package.json"))["engines"]["node"])

    def test_a_page_is_a_stateful_page_and_a_stateless_content_in_their_own_files(self):
        folder = "src/presentation/feature/home/"
        for name in ("HomePage.tsx", "HomePageContent.tsx", "HomeUiState.ts", "useHomeViewModel.ts"):
            self.assertTrue((self.dir / folder / name).is_file(), name)
        content = self.text(folder + "HomePageContent.tsx")
        self.assertNotRegex(content, r"use client|useState|useEffect|useHomeViewModel", "the content has no state of its own")
        self.assertIn("onButtonClick", content, "events go up as lambdas")
        page = self.text(folder + "HomePage.tsx")
        self.assertIn("useHomeViewModel()", page)
        self.assertIn("<HomePageContent", page)
        self.assertEqual("import { HomePage }", self.text("src/app/page.tsx").splitlines()[0][:19], "a route renders the page of its feature")

    def test_prettier_leaves_the_files_of_the_sync_alone(self):
        # The first commit has the synced files, and `yarn lint` runs `prettier --check .`: it fails on the skill and CLAUDE.md,
        # and a reformat would be reverted by the next sync (found on PersonalWebsite)
        ignored = self.text(".prettierignore").splitlines()
        for path in (".claude", ".github", "CLAUDE.md"):
            self.assertIn(path, ignored)

    def test_prettier_does_not_check_the_root_readme(self):
        # It is written by the scaffold (and the first one GitHub makes fails the check), so a style nit in it must not fail a PR
        self.assertIn("/README.md", self.text(".prettierignore").splitlines())

    def test_every_import_uses_the_alias(self):
        for path in (self.dir / "src").rglob("*.ts*"):
            self.assertNotRegex(path.read_text(), r"from '\.\.?/", str(path))
        self.assertIn("no-restricted-imports", self.text("eslint.config.ts"))

    def test_it_is_typescript_only(self):
        # No JavaScript file at all, not even a config: the ESLint and Next configs are .ts, and Vitest's is .mts
        scripts = [p for p in self.dir.rglob("*") if p.suffix in (".js", ".jsx", ".mjs", ".cjs")]
        self.assertEqual([], scripts)
        self.assertFalse(json.loads(self.text("tsconfig.json").replace("\n", " "))["compilerOptions"]["allowJs"])
        # ... and a JavaScript file that is added later fails the lint, with the rule that says why
        config = self.text("eslint.config.ts")
        self.assertIn("**/*.{js,jsx,mjs,cjs}", config)
        self.assertIn("JavaScript is not allowed", config)
        # The TypeScript config needs jiti, which ESLint loads it with
        self.assertIn("jiti", json.loads(self.text("package.json"))["devDependencies"])

    def test_the_dependencies_are_installed_with_the_lockfile_never_the_other_way_round(self):
        self.assertIn("/node_modules", self.text(".gitignore"))
        self.assertIn("next-env.d.ts", self.text(".gitignore"))


class NextJsFirstCommit(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_a_website_gets_the_sync_of_its_stack_and_no_android_app(self):
        changed = n.set_up_app(self.dir, "MySite", None, "next-js", install=lambda d: (d / "yarn.lock").write_text(""))

        self.assertIn(".claude/skills/next-js-conventions/SKILL.md", changed)
        self.assertIn(".github/workflows/web_pr.yml", changed)
        self.assertIn("package.json", changed)
        self.assertEqual(["web_pr.yml"], sorted(p.name for p in (self.dir / ".github/workflows").iterdir()))
        for left_out in ("settings.gradle.kts", "gradlew", "app", "app-icon.png"):
            self.assertFalse((self.dir / left_out).exists(), left_out)

    def test_an_app_does_not_get_the_website(self):
        changed = n.set_up_app(self.dir, "LyricTutor", COMMON, "kmp", keystore=fake_keystore)
        self.assertNotIn("package.json", changed)
        self.assertNotIn(".github/workflows/web_pr.yml", changed)

    def test_the_website_is_in_line_with_the_sync_so_the_next_sync_opens_no_pr(self):
        n.set_up_app(self.dir, "MySite", None, "next-js", install=lambda d: (d / "yarn.lock").write_text(""))
        self.assertEqual([], sync_apps.sync_app(self.dir, "next-js"))


class WebViewScaffold(unittest.TestCase):
    """The wrapper of templates/webview. Its real check is the first PR build of the first project made from it (there is no Gradle
    here), so this keeps its rules: the files, the tokens, the one place for the URL, and nothing of the kmp architecture."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.changed = n.scaffold(self.dir, "Krill_Wrap", COMMON, keystore=fake_keystore, year=2026, stack="webview")
        self.package = self.dir / "app/src/main/kotlin/com/lukeneedham/krillwrap"

    def text(self, relative):
        return (self.dir / relative).read_text()

    def test_it_is_an_android_app_that_builds_with_the_standard_project_files(self):
        for relative in ("gradlew", "settings.gradle.kts", "build.gradle.kts", "gradle/libs.versions.toml", "gradle.properties", ".gitignore",
                         "LICENSE", "app/build.gradle.kts", "app/debug.keystore", "app/src/main/AndroidManifest.xml", "readme.yml",
                         "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml", "app/src/main/res/xml/network_security_config.xml"):
            self.assertTrue((self.dir / relative).is_file(), relative)
            self.assertIn(relative, self.changed)
        self.assertIn('namespace = "com.lukeneedham.krillwrap"', self.text("app/build.gradle.kts"))
        self.assertIn('storeFile = file("debug.keystore")', self.text("app/build.gradle.kts"))
        self.assertIn("agp = ", self.text("gradle/libs.versions.toml"))

    def test_it_is_one_activity_with_one_place_for_the_url_and_no_architecture(self):
        self.assertEqual(["App.kt", "DebugButton.kt", "MainActivity.kt", "WebAppConfig.kt"], sorted(p.name for p in self.package.iterdir()))
        self.assertIn("const val URL = ", (self.package / "WebAppConfig.kt").read_text())
        everything = "\n".join(p.read_text() for p in self.dir.rglob("*") if p.suffix in (".kt", ".kts", ".toml", ".xml"))
        for absent in ("koin", "navigation3", "ViewModel", "AppTheme", "screenshot", "kotlinMultiplatform"):
            self.assertNotIn(absent.lower(), everything.lower(), absent)

    def test_it_uses_the_shared_library_for_the_logger_and_the_ad_blocking_client(self):
        self.assertIn(f'common = "{COMMON}"', self.text("gradle/libs.versions.toml"))
        self.assertIn("implementation(libs.common)", self.text("app/build.gradle.kts"))
        self.assertIn("buildConfig = true", self.text("app/build.gradle.kts"))
        self.assertIn('android:name=".App"', self.text("app/src/main/AndroidManifest.xml"))
        self.assertIn("DebugKit.init(DebugKitConfig(enabled = BuildConfig.DEBUG))", (self.package / "App.kt").read_text())
        main = (self.package / "MainActivity.kt").read_text()
        self.assertIn("WebViewHost(", main)
        self.assertIn("setContent { WebViewScreen(host, debugButton = { onClick -> AppDebugButton(onClick) }) }", main)
        # The debug button is the app's own: the library has no default one
        self.assertIn("fun BoxScope.AppDebugButton(onClick: () -> Unit)", (self.package / "DebugButton.kt").read_text())
        self.assertIn("alias(libs.plugins.composeCompiler)", self.text("app/build.gradle.kts"))
        self.assertIn("implementation(libs.androidx.activity.compose)", self.text("app/build.gradle.kts"))
        self.assertIn("siteUrl = WebAppConfig.URL", main)
        self.assertIn("siteCss = WebAppConfig.SITE_CSS", main)
        self.assertIn("debug = BuildConfig.DEBUG", main)
        # The settings, the client and the retry screen are the library's: the activity builds no WebView of its own
        for own in ("WebView(", "settings.", "WebViewClient"):
            self.assertNotIn(own, main, own)
        strings = self.text("app/src/main/res/values/strings.xml")
        for name in ("error_title", "error_retry"):
            self.assertIn(f'name="{name}"', strings)
        self.assertIn("maven(\"https://lukeneedham.github.io/ci-workflows/maven\")", self.text("settings.gradle.kts"))

    def test_the_page_is_https_only_and_only_the_site_stays_in_the_app(self):
        self.assertIn('cleartextTrafficPermitted="false"', self.text("app/src/main/res/xml/network_security_config.xml"))
        self.assertIn("android.permission.INTERNET", self.text("app/src/main/AndroidManifest.xml"))

    def test_the_readme_asks_for_a_screenshot_by_hand_and_names_the_app(self):
        self.assertIn("screenshots: manual", self.text("readme.yml"))
        self.assertIn('name: "Krill_Wrap"', self.text("readme.yml"))
        self.assertIn('<string name="app_name">Krill_Wrap</string>', self.text("app/src/main/res/values/strings.xml"))

    def test_a_first_commit_is_in_line_with_the_sync_so_the_next_sync_opens_no_pr(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            changed = n.set_up_app(folder, "Krill_Wrap", COMMON, "webview", keystore=fake_keystore)
            self.assertIn(".claude/skills/webview-conventions/SKILL.md", changed)
            self.assertIn(".github/workflows/trigger_on_pull_request.yml", changed)
            self.assertIn("app/src/main/kotlin/com/lukeneedham/krillwrap/MainActivity.kt", changed)
            self.assertNotIn("package.json", changed)
            self.assertEqual([], sync_apps.sync_app(folder, "webview"))


class WebToyScaffold(unittest.TestCase):
    """The toy of templates/web-toy: a bare Next.js page, with nothing of a maintained website."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)
        self.changed = n.set_up_app(self.dir, "My_Toy", None, "web-toy", install=lambda d: (d / "yarn.lock").write_text(""))

    def test_it_is_a_page_that_builds_on_vercel_and_has_the_sync_of_its_stack(self):
        for relative in ("package.json", "tsconfig.json", "next.config.ts", "yarn.lock", "src/app/page.tsx", "src/app/layout.tsx", ".gitignore", "LICENSE",
                         ".claude/skills/web-toy-conventions/SKILL.md", ".github/workflows/web_pr.yml"):
            self.assertTrue((self.dir / relative).is_file(), relative)
            self.assertIn(relative, self.changed)
        self.assertEqual("my-toy", json.loads((self.dir / "package.json").read_text())["name"])
        self.assertEqual("24.x", json.loads((self.dir / "package.json").read_text())["engines"]["node"])
        self.assertIn("<h1>My_Toy</h1>", (self.dir / "src/app/page.tsx").read_text())

    def test_it_has_none_of_what_a_maintained_website_has(self):
        for left_out in ("eslint.config.ts", ".prettierrc.json", ".prettierignore", "vitest.config.mts", "readme.yml", "src/domain", "src/presentation",
                         "settings.gradle.kts", "app"):
            self.assertFalse((self.dir / left_out).exists(), left_out)
        scripts = json.loads((self.dir / "package.json").read_text())["scripts"]
        self.assertEqual({"dev", "build", "start"}, set(scripts), "no lint, typecheck or test: CI would run them")
        self.assertEqual(["web_pr.yml"], sorted(p.name for p in (self.dir / ".github/workflows").iterdir()))

    def test_the_readme_that_github_made_is_left_alone_as_nothing_generates_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "README.md").write_text("# MyToy\nMyToy, a web toy")
            changed = n.set_up_app(folder, "MyToy", None, "web-toy", install=lambda d: (d / "yarn.lock").write_text(""))
            self.assertNotIn("README.md", changed)
            self.assertEqual("# MyToy\nMyToy, a web toy", (folder / "README.md").read_text())

    def test_the_first_commit_is_in_line_with_the_sync(self):
        self.assertEqual([], sync_apps.sync_app(self.dir, "web-toy"))

    def test_a_toy_is_set_up_on_vercel_like_a_website_and_a_wrapper_is_not(self):
        self.assertEqual(("next-js", "web-toy"), n.VERCEL_STACKS)
        self.assertIn("web-toy", n.DESCRIPTIONS)
        self.assertIn("webview", n.DESCRIPTIONS)
        text = n.next_steps("MyToy", "web-toy")
        self.assertIn("Deployment", text)
        self.assertNotIn("Deployment", n.next_steps("MyWrapper", "webview"))


class Stack(unittest.TestCase):
    def test_there_is_no_default_and_only_a_stack_the_sync_knows_is_taken(self):
        for good in ("kmp", "webview", "next-js", "web-toy"):
            self.assertEqual(good, n.check_stack(good))
        for bad in (None, "", "react", "KMP", "next"):
            with self.assertRaises(ValueError, msg=bad):
                n.check_stack(bad)

    def test_create_app_refuses_a_bad_stack_before_anything_is_called(self):
        with self.assertRaises(ValueError):
            n.create_app("MySite", "react", create_token="t", make_caller=lambda token: self.fail("called"))

    def test_the_entry_of_apps_json_has_the_stack(self):
        new = n.add_to_apps_json(APPS, "MySite", "LukeNeedham/MySite", "next-js")
        self.assertEqual({"name": "MySite", "repo": "LukeNeedham/MySite", "id": "mysite", "stack": "next-js"}, json.loads(new)[-1])
        self.assertIn('{"name": "MySite", "repo": "LukeNeedham/MySite", "id": "mysite", "stack": "next-js"}', new)

    def test_the_repo_is_described_by_its_stack(self):
        for stack, words in (("kmp", "an Android app"), ("next-js", "a website")):
            call = FakeGithub({("GET", "/user"): {"login": "LukeNeedham"}, ("GET", "/repos/LukeNeedham/X1"): missing("x"),
                               ("POST", "/user/repos"): {"default_branch": "main"}})
            n.create_repo(call, "X1", private=False, stack=stack)
            self.assertEqual(f"X1, {words}", call.calls[-1][2]["description"])

    def test_the_next_steps_of_a_website_say_what_vercel_needs(self):
        text = n.next_steps("MySite", "next-js")
        self.assertIn("https://github.com/LukeNeedham/MySite", text)
        self.assertIn("Vercel", text)
        self.assertIn("Deployment Protection", text)
        self.assertNotIn("Package for the app", text)

    def test_a_website_needs_no_shared_library_version(self):
        events = []
        answers = {
            ("GET", "/user"): {"login": "LukeNeedham"},
            ("GET", "/repos/LukeNeedham/MySite"): missing("x"),
            ("POST", "/user/repos"): {"default_branch": "main"},
            ("GET", f"/repos/{n.COMMON_REPO}/contents/apps.json?ref=main"): {"content": base64.b64encode(APPS.encode()).decode(), "sha": "s"},
        }
        call = FakeGithub(answers)

        def make_caller(token):
            def with_token(method, path, body=None):
                events.append((method, path))
                return call(method, path, body)
            return with_token

        pushed = []
        original = sync_apps.sync_secret
        sync_apps.sync_secret = lambda *a, **k: ""
        self.addCleanup(setattr, sync_apps, "sync_secret", original)
        lines = n.create_app("MySite", "next-js", create_token="t", make_caller=make_caller,
                             push=lambda *a: pushed.append(a) or ["package.json"])

        self.assertFalse([e for e in events if "releases" in e[1] or "tags" in e[1]], "no call for the library")
        self.assertIsNone(pushed[0][4], "common_version")
        self.assertEqual("next-js", pushed[0][5])
        self.assertIn("stack next-js", lines)
        self.assertNotIn("shared library", " ".join(lines))
        put = [c for c in call.calls if c[0] == "PUT"][0]
        self.assertIn('"stack": "next-js"', base64.b64decode(put[2]["content"]).decode())


class CommonVersion(unittest.TestCase):
    def test_the_newest_version_is_taken_by_number_not_by_text(self):
        self.assertEqual("0.10.1", n.latest_common_version(["common-0.8.0", "common-0.10.1", "common-0.9.0", "v3", "common-1.x"]))

    def test_no_release_of_the_library_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "No release"):
            n.latest_common_version(["v1", "main-build"])

    def test_drafts_are_not_taken(self):
        call = FakeGithub({
            ("GET", f"/repos/{n.COMMON_REPO}/releases?per_page=100"): Always([
                {"tag_name": "common-0.9.0", "draft": True}, {"tag_name": "common-0.8.0", "draft": False}]),
            ("GET", f"/repos/{n.COMMON_REPO}/tags?per_page=100"): Always([]),
        })
        self.assertEqual("0.8.0", n.fetch_common_version(call))


class Summary(unittest.TestCase):
    def test_the_next_steps_name_the_repo_the_package_and_what_is_left_to_do(self):
        text = n.next_steps("LyricTutor", "kmp")

        self.assertIn("https://github.com/LukeNeedham/LyricTutor", text)
        self.assertIn("com.lukeneedham.lyrictutor", text)
        self.assertIn("installations/select_target", text)
        self.assertIn("https://claude.ai/code/new?repo=LukeNeedham%2FLyricTutor", text)


if __name__ == "__main__":
    unittest.main()
