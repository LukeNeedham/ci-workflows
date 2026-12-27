"""Tests for the pre-releases of the library (library_prerelease.yml, docs/library-prereleases.md). Run: python3 -m unittest discover -s tests"""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401
import automerge
import bump_common as b
import common_version
import library_preview as p
import library_release as l
import sync_apps

import yaml

TOOLS = Path(__file__).resolve().parent.parent
WORKFLOWS = TOOLS / ".github" / "workflows"


def workflow(name):
    return yaml.safe_load((WORKFLOWS / f"{name}.yml").read_text())


class Version(unittest.TestCase):
    def test_it_is_the_next_minor_after_the_latest_release_with_the_pr_and_the_run(self):
        self.assertEqual("4.2.0-pr42.3", l.prerelease_version("4.1.4", 42, 3))

    def test_the_first_release_is_0_1_0(self):
        self.assertEqual("0.1.0-pr7.1", l.prerelease_version(None, 7, 1))

    def test_a_pre_release_is_recognised_and_a_release_is_not(self):
        self.assertTrue(l.is_prerelease("4.2.0-pr42.3"))
        for version in ("4.2.0", "4.2.0-rc1", "4.2.0-pr42", "4.2.0-pr.3", "x4.2.0-pr1.1", "", None):
            self.assertFalse(l.is_prerelease(version), version)
        self.assertEqual(42, l.prerelease_pr("4.2.0-pr42.3"))
        self.assertIsNone(l.prerelease_pr("4.2.0"))

    def test_a_pre_release_is_never_the_latest_release_or_a_release_tag(self):
        self.assertEqual("1.0.0", l.latest_version(["common-1.0.0", "common-1.1.0-pr3.1"]))

    def resolved(self, pr, run, tags):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "output"
            with mock.patch.dict(os.environ, {"GITHUB_OUTPUT": str(path)}), redirect_stdout(io.StringIO()):
                code = l.resolve_prerelease(pr, run, tags=tags)
            return code, path.read_text() if path.exists() else ""

    def test_resolve_prerelease_prints_the_version_from_the_tags(self):
        code, written = self.resolved("42", "3", ["refs/tags/common-4.1.4", "refs/tags/common-4.0.0"])
        self.assertEqual((0, "version=4.2.0-pr42.3\n"), (code, written))

    def test_resolve_prerelease_refuses_what_is_not_a_number(self):
        for pr, run in (("4 2", "3"), ("42", "x"), ("", "1")):
            self.assertEqual((1, ""), self.resolved(pr, run, []))


class Served(unittest.TestCase):
    def test_both_artifacts_must_be_served(self):
        urls = l.served_urls("4.2.0-pr42.3")
        self.assertEqual(2, len(urls))
        self.assertTrue(urls[0].endswith("/common/4.2.0-pr42.3/common-4.2.0-pr42.3.module"))
        self.assertTrue(urls[1].endswith("/common-uitest/4.2.0-pr42.3/common-uitest-4.2.0-pr42.3.module"))

    def test_it_waits_until_everything_is_served(self):
        answers = iter([False, True, True, True])  # the first poll fails on `common`; the second succeeds
        slept = []
        code = l.wait_served("1.0.0-pr1.1", served=lambda url: next(answers), sleep=slept.append, interval=5)
        self.assertEqual((0, [5]), (code, slept))

    def test_it_gives_up_after_the_timeout(self):
        slept = []
        with redirect_stdout(io.StringIO()):
            code = l.wait_served("1.0.0-pr1.1", served=lambda url: False, sleep=slept.append, timeout=20, interval=10)
        self.assertEqual((1, [10, 10]), (code, slept))


def make_repo(root, versions, latest="4.1.4"):
    """A gh-pages checkout with a folder per version of both artifacts, and the metadata Gradle writes."""
    for artifact in l.ARTIFACTS:
        folder = Path(root) / "maven" / "com" / "lukeneedham" / artifact
        for v in versions:
            (folder / v).mkdir(parents=True)
            (folder / v / f"{artifact}-{v}.module").write_text("{}")
        (folder / "maven-metadata.xml").write_text(
            f"<metadata><groupId>com.lukeneedham</groupId><artifactId>{artifact}</artifactId><versioning><latest>{latest}</latest>"
            f"<release>{latest}</release><versions>" + "".join(f"<version>{v}</version>" for v in versions) +
            "</versions><lastUpdated>20260101000000</lastUpdated></versioning></metadata>"
        )


class Cleanup(unittest.TestCase):
    VERSIONS = ["4.1.3", "4.1.4", "4.2.0-pr42.1", "4.2.0-pr42.2", "4.2.0-pr43.1"]

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        make_repo(self.root, self.VERSIONS)

    def listed(self, artifact="common"):
        return sorted(d.name for d in (self.root / "maven" / "com" / "lukeneedham" / artifact).iterdir() if d.is_dir())

    def test_only_the_pre_releases_of_that_pr_go_from_both_artifacts(self):
        deleted = l.delete_prereleases(self.root, pr=42)
        self.assertEqual(["4.2.0-pr42.1", "4.2.0-pr42.2"], deleted)
        for artifact in l.ARTIFACTS:
            self.assertEqual(["4.1.3", "4.1.4", "4.2.0-pr43.1"], self.listed(artifact))

    def test_the_metadata_lists_what_is_left_and_the_latest_is_a_release(self):
        l.delete_prereleases(self.root, pr=42)
        xml = (self.root / "maven/com/lukeneedham/common/maven-metadata.xml").read_text()
        for v in ("4.1.3", "4.1.4", "4.2.0-pr43.1"):
            self.assertIn(f"<version>{v}</version>", xml)
        self.assertNotIn("pr42", xml)
        self.assertIn("<latest>4.1.4</latest>", xml)
        self.assertIn("<release>4.1.4</release>", xml)
        self.assertIn("<artifactId>common</artifactId>", xml)
        self.assertIn("<lastUpdated>20260101000000</lastUpdated>", xml)

    def test_the_versions_are_listed_in_order(self):
        l.rewrite_metadata(self.root / "maven/com/lukeneedham/common")
        xml = (self.root / "maven/com/lukeneedham/common/maven-metadata.xml").read_text()
        order = [xml.index(f"<version>{v}</version>") for v in ("4.1.3", "4.1.4", "4.2.0-pr42.1", "4.2.0-pr42.2", "4.2.0-pr43.1")]
        self.assertEqual(sorted(order), order)

    def test_a_release_is_never_deleted_even_with_the_same_numbers(self):
        l.delete_prereleases(self.root, pr=4)
        self.assertEqual(self.VERSIONS, self.listed())

    def test_the_sweep_deletes_every_pre_release_whose_pr_is_not_open(self):
        deleted = l.delete_prereleases(self.root, keep={43})
        self.assertEqual(["4.2.0-pr42.1", "4.2.0-pr42.2"], deleted)
        self.assertEqual(["4.1.3", "4.1.4", "4.2.0-pr43.1"], self.listed())

    def test_nothing_is_rewritten_when_there_is_nothing_to_delete(self):
        self.assertEqual([], l.delete_prereleases(self.root, pr=99))

    def test_metadata_is_removed_when_no_version_is_left(self):
        root = self.root / "maven/com/lukeneedham/common"
        for d in list(root.iterdir()):
            if d.is_dir():
                import shutil
                shutil.rmtree(d)
        l.rewrite_metadata(root)
        self.assertFalse((root / "maven-metadata.xml").exists())

    def test_a_repository_without_the_artifacts_is_fine(self):
        with tempfile.TemporaryDirectory() as empty:
            self.assertEqual([], l.delete_prereleases(empty, pr=1))


class AppsFile(unittest.TestCase):
    def write(self, apps):
        tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        self.addCleanup(os.unlink, tmp.name)
        tmp.write(json.dumps(apps))
        tmp.close()
        return Path(tmp.name)

    def entry(self, id, **extra):
        return {"name": id, "repo": f"o/{id}", "id": id, "stack": "kmp", **extra}

    def test_the_real_file_has_exactly_one_guinea_pig_and_it_is_bar(self):
        apps = sync_apps.load_apps()
        self.assertEqual(1, sum(1 for a in apps if a.get("libraryPreview")))
        self.assertEqual("bar", sync_apps.library_preview_app(apps)["id"])

    def test_one_is_valid(self):
        apps = sync_apps.load_apps(self.write([self.entry("a"), self.entry("b", libraryPreview=True)]))
        self.assertEqual("b", sync_apps.library_preview_app(apps)["id"])

    def test_none_or_two_is_refused(self):
        for apps in ([self.entry("a")], [self.entry("a", libraryPreview=True), self.entry("b", libraryPreview=True)]):
            with self.assertRaises(SystemExit) as raised:
                sync_apps.load_apps(self.write(apps))
            self.assertIn("exactly one", str(raised.exception))

    def test_it_is_only_ever_true(self):
        with self.assertRaises(SystemExit):
            sync_apps.load_apps(self.write([self.entry("a", libraryPreview=True), self.entry("b", libraryPreview=False)]))


class BumpCommon(unittest.TestCase):
    CATALOG = '[versions]\ncommon = "{}"\n\n[libraries]\ncommon = {{ module = "com.lukeneedham:common", version.ref = "common" }}\n'

    def app(self, version):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "gradle" / "libs.versions.toml"
        path.parent.mkdir()
        path.write_text(self.CATALOG.format(version))
        return tmp.name

    def test_a_pre_release_is_read_whole_not_as_a_missing_entry(self):
        self.assertEqual([(b.CATALOG, "4.2.0-pr42.3")], b.find_version(self.app("4.2.0-pr42.3")))

    def test_a_release_is_read_as_before(self):
        self.assertEqual([(b.CATALOG, "4.1.4")], b.find_version(self.app("4.1.4")))

    def test_what_is_neither_is_still_not_found(self):
        for version in ("4.2", "4.2.0-rc1", "4.2.0-pr42", "latest"):
            self.assertEqual([], b.find_version(self.app(version)), version)

    def test_an_app_on_a_pre_release_is_moved_to_the_release_whatever_its_major_is(self):
        self.assertEqual((True, ""), b.decide("4.2.0-pr42.3", "4.1.4"))
        self.assertEqual((True, ""), b.decide("0.2.0-pr1.1", "5.0.0"))
        # a release is decided as before
        self.assertFalse(b.decide("4.1.4", "5.0.0")[0])

    def test_the_whole_version_is_replaced(self):
        root = self.app("4.2.0-pr42.3")
        self.assertEqual(["gradle/libs.versions.toml"], b.set_version(root, "4.1.4"))
        self.assertIn('common = "4.1.4"\n', (Path(root) / b.CATALOG).read_text())
        self.assertEqual([(b.CATALOG, "4.1.4")], b.find_version(root))

    def test_neither_bump_nor_sync_works_on_a_preview_branch(self):
        for branch in (automerge.BUMP_BRANCH, sync_apps.BRANCH):
            self.assertFalse(branch.startswith(b.PREVIEW_BRANCH_PREFIX), branch)
            self.assertIsNone(p.pr_number_of(branch))
        self.assertNotIn(p.branch_of(1), automerge.BRANCHES)


class GuineaPig(unittest.TestCase):
    APP = {"name": "Bar", "repo": "LukeNeedham/Bar", "id": "bar"}

    def test_the_branch_of_a_pr(self):
        self.assertEqual("common-preview/pr-42", p.branch_of(42))
        self.assertEqual(42, p.pr_number_of("common-preview/pr-42"))
        for other in ("common-preview/pr-x", "other/pr-42", "common-preview/pr-42/x", "main"):
            self.assertIsNone(p.pr_number_of(other), other)

    def test_only_the_common_line_changes(self):
        text = 'agp = "8.5.0"\ncommon = "4.1.4"\nother = "1.0.0"\n'
        self.assertEqual('agp = "8.5.0"\ncommon = "4.2.0-pr42.3"\nother = "1.0.0"\n', p.set_catalog_version(text, "4.2.0-pr42.3"))
        # and again, from the pre-release to the next build
        self.assertIn('common = "4.2.0-pr42.4"', p.set_catalog_version(p.set_catalog_version(text, "4.2.0-pr42.3"), "4.2.0-pr42.4"))

    def test_a_catalog_without_common_is_an_error(self):
        with self.assertRaises(RuntimeError):
            p.set_catalog_version('agp = "8.5.0"\n', "4.2.0-pr42.3")

    def test_the_sticky_comment_links_the_draft_the_apphub_page_and_what_is_not_covered(self):
        text = p.sticky_comment(42, "4.2.0-pr42.3", self.APP, 17)
        self.assertTrue(text.startswith(p.MARKER))
        self.assertIn("4.2.0-pr42.3", text)
        self.assertIn("https://github.com/LukeNeedham/Bar/pull/17", text)
        self.assertIn("https://www.lukeneedham.com/applink/apphub/pr/bar/17", text)
        for part in ("ReportCurrentRoute", "common-uitest", "WebView"):
            self.assertIn(part, text)
        self.assertIn("library-preview-fix", text)

    def test_the_description_says_never_merge(self):
        self.assertIn("Never merge", p.description_of(42))

    def test_the_title_names_the_library_pr(self):
        self.assertIn("#42", p.title_of(42, "Fix the log"))
        self.assertLessEqual(len(p.title_of(42, "x" * 1000)), 250)

    def test_the_sticky_comment_is_made_once_and_then_edited(self):
        calls = []

        def call(method, path, body=None):
            calls.append((method, path))
            return existing

        existing = []
        p.put_sticky(call, "o/r", 42, "one")
        self.assertEqual("POST", calls[-1][0])
        existing = [{"id": 5, "body": "unrelated"}, {"id": 6, "body": p.MARKER + " old"}]
        p.put_sticky(call, "o/r", 42, "two")
        self.assertEqual(("PATCH", "/repos/o/r/issues/comments/6"), calls[-1])

    def test_the_pr_file_is_one_that_is_never_merged(self):
        with tempfile.TemporaryDirectory() as tmp:
            from pr_description import write_ci_file
            write_ci_file(tmp, p.branch_of(42), p.description_of(42), automerge=False)
            data = json.loads((Path(tmp) / "PRs/common-preview/pr-42/pr.json").read_text())
        self.assertEqual({"type": "ci", "automerge": False}, {k: data[k] for k in ("type", "automerge")})

    def test_a_close_leaves_nothing_but_is_safe_when_there_is_nothing(self):
        calls = []

        def api(token, method, path, body=None):
            calls.append((method, path, body))
            if path.startswith("/repos/LukeNeedham/Bar/pulls"):
                return [{"number": 17, "state": "open"}]
            if path.endswith("/git/ref/heads/common-preview/pr-42"):
                return {}
            return None

        with mock.patch.object(p, "api", api):
            line = p.close(self.APP, 42, "t")
        self.assertIn("closed LukeNeedham/Bar#17", line)
        self.assertIn(("PATCH", "/repos/LukeNeedham/Bar/pulls/17", {"state": "closed"}), calls)
        self.assertIn(("DELETE", "/repos/LukeNeedham/Bar/git/refs/heads/common-preview/pr-42", None), calls)

    def test_the_sweep_finds_the_branches_whose_pr_is_not_open(self):
        refs = [{"ref": f"refs/heads/common-preview/pr-{n}"} for n in (5, 6, 7)] + [{"ref": "refs/heads/common-preview/other"}]
        self.assertEqual([5, 7], p.stale_branches(lambda *a: refs, "o/r", {6}))


class LibraryPreviewField(unittest.TestCase):
    def file(self, **extra):
        return json.dumps({"type": "ci", "description": "x", **extra})

    def test_the_file_may_say_it_and_the_result_carries_it(self):
        from checks.pr_json import parse_file
        data, problem = parse_file(self.file(libraryPreview=True), "b")
        self.assertIsNone(problem)
        self.assertTrue(data["libraryPreview"])
        self.assertNotIn("libraryPreview", parse_file(self.file(), "b")[0])

    def test_it_must_be_a_boolean_and_never_with_automerge(self):
        from checks.pr_json import parse_file
        self.assertIsNotNone(parse_file(self.file(libraryPreview="yes"), "b")[1])
        self.assertIn("never merged", parse_file(self.file(libraryPreview=True, automerge=True), "b")[1])

    def test_automerge_never_merges_it(self):
        pr = {"state": "open", "head": {"repo": {"full_name": "o/r"}}}
        data = {"automerge": True, "libraryPreview": True}
        self.assertIn("libraryPreview", automerge.skip_reason(pr, "o/r", data))
        self.assertIsNone(automerge.skip_reason(pr, "o/r", {"automerge": True}))

    def test_the_description_has_the_banner_and_no_hidden_data(self):
        import pr_description as d
        base = {"type": "ci", "description": "x", "automerge": False}
        text = d.render("o/r", 5, "bar", base | {"libraryPreview": True}, None, None)
        self.assertIn("<!-- library-preview -->", text)
        self.assertNotIn("library-preview-data", text)  # AppHub reads the field from the pr.json of the branch
        self.assertIn("never merged", text)
        self.assertNotIn("library-preview", d.render("o/r", 5, "bar", base, None, None))

    def test_the_draft_file_written_by_ci_has_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            from pr_description import write_ci_file
            write_ci_file(tmp, p.branch_of(42), "d", automerge=False, library_preview=True)
            data = json.loads((Path(tmp) / "PRs/common-preview/pr-42/pr.json").read_text())
        self.assertIs(True, data["libraryPreview"])
        self.assertIs(False, data["automerge"])

    def test_a_branch_made_before_the_field_gets_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "PRs/common-preview/pr-42/pr.json"
            file.parent.mkdir(parents=True)
            file.write_text(json.dumps({"type": "ci", "automerge": False, "description": "d"}))
            p.mark_library_preview(tmp, p.branch_of(42))
            self.assertIs(True, json.loads(file.read_text())["libraryPreview"])

    def test_the_check_fails_a_pr_that_says_it_even_with_a_release_of_common(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "PRs/common-preview/pr-1/pr.json"
            file.parent.mkdir(parents=True)
            file.write_text(json.dumps({"libraryPreview": True}))
            with redirect_stdout(io.StringIO()):
                self.assertEqual(1, common_version.check(tmp, "common-preview/pr-1"))
            self.assertEqual(0, common_version.check(tmp, "claude/other"))
            self.assertEqual(0, common_version.check(tmp))


class CommonVersion(unittest.TestCase):
    def app(self, text):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        if text is not None:
            path = Path(tmp.name) / "gradle" / "libs.versions.toml"
            path.parent.mkdir()
            path.write_text(text)
        return tmp.name

    def test_a_pre_release_fails_the_check(self):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(1, common_version.check(self.app('[versions]\ncommon = "4.2.0-pr42.3"\n')))
        self.assertIn("::error", out.getvalue())

    def test_a_release_an_app_without_common_and_no_catalog_pass(self):
        self.assertEqual(0, common_version.check(self.app('common = "4.1.4"\n')))
        self.assertEqual(0, common_version.check(self.app('agp = "8.0.0"\n')))
        self.assertEqual(0, common_version.check(self.app(None)))


class Workflows(unittest.TestCase):
    def test_it_runs_for_the_library_and_not_for_its_docs(self):
        on = workflow("library_prerelease")[True]["pull_request"]
        self.assertEqual(["opened", "synchronize", "reopened", "closed"], on["types"])
        self.assertIn("common/**", on["paths"])
        self.assertIn("common-uitest/**", on["paths"])
        self.assertIn("!common/**/*.md", on["paths"])
        self.assertNotIn("docs/**", on["paths"])

    def test_it_is_only_for_prs_of_this_repo(self):
        jobs = workflow("library_prerelease")["jobs"]
        self.assertIn("head.repo.full_name == github.repository", jobs["test"]["if"])
        self.assertIn("head.repo.full_name == github.repository", jobs["cleanup"]["if"])
        # publish and preview only run after the test, which a fork never gets
        self.assertEqual("test", jobs["publish"]["needs"])
        self.assertEqual("publish", jobs["preview"]["needs"])

    def test_it_pushes_under_the_group_of_the_release_and_cancels_older_runs_of_its_pr(self):
        flow = workflow("library_prerelease")
        self.assertIn("pull_request.number", flow["concurrency"]["group"])
        self.assertTrue(flow["concurrency"]["cancel-in-progress"])
        for job in ("publish", "cleanup"):
            self.assertEqual("library-release", flow["jobs"][job]["concurrency"]["group"])
        self.assertEqual("library-release", workflow("library_release")["concurrency"]["group"])

    def test_it_asks_for_no_more_than_it_needs(self):
        self.assertEqual({"contents": "write", "pull-requests": "write"}, workflow("library_prerelease")["permissions"])
        self.assertEqual({"contents": "write", "pull-requests": "read"}, workflow("library_prerelease_sweep")["permissions"])

    def test_it_makes_no_tag_release_or_bump(self):
        text = (WORKFLOWS / "library_prerelease.yml").read_text()
        for forbidden in ("gh release", "bump_common", "git tag"):
            self.assertNotIn(forbidden, text)

    def test_the_guinea_pig_gets_the_token_that_already_writes_to_the_apps(self):
        text = (WORKFLOWS / "library_prerelease.yml").read_text()
        self.assertIn("SYNC_TOKEN: ${{ secrets.SYNC_TOKEN }}", text)
        self.assertNotIn("ADMIN_TOKEN", text)

    def test_the_title_goes_through_the_environment_not_the_script(self):
        step = next(s for s in workflow("library_prerelease")["jobs"]["preview"]["steps"] if "library_preview.py" in s.get("run", ""))
        self.assertNotIn("pull_request.title", step["run"])
        self.assertIn("pull_request.title", step["env"]["TITLE"])

    def test_the_sweep_is_scheduled(self):
        flow = workflow("library_prerelease_sweep")
        self.assertIn("schedule", flow[True])
        self.assertIn("workflow_dispatch", flow[True])

    def test_a_pr_that_uses_a_pre_release_is_refused_but_never_blocks_the_automerge(self):
        jobs = workflow("android_pr")["jobs"]
        self.assertIn("common-version", jobs)
        self.assertIn("default_branch", jobs["common-version"]["if"])
        self.assertNotIn("common-version", jobs["automerge"]["needs"])

    def test_the_default_branch_build_and_the_release_refuse_it_too(self):
        for name in ("android_main_build", "android_release"):
            runs = [s.get("run", "") for job in workflow(name)["jobs"].values() for s in job["steps"]]
            self.assertTrue(any("common_version.py" in r for r in runs), name)

    def test_the_required_check_is_the_job(self):
        from required_checks import CHECKS
        self.assertIn("android / common-version", CHECKS["kmp"])


if __name__ == "__main__":
    unittest.main()
