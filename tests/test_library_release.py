import io
import os
import subprocess
import tempfile
import unittest
from unittest import mock
from contextlib import redirect_stdout
from pathlib import Path

import _paths  # noqa: F401
import library_release as l


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


class Repo:
    """A local bare remote with a main branch, and a clone of it."""

    def __enter__(self):
        self.dir = tempfile.TemporaryDirectory()
        base = Path(self.dir.name)
        self.remote, self.app = base / "remote.git", base / "app"
        git(base, "init", "--bare", "-b", "main", str(self.remote))
        git(base, "clone", "-q", str(self.remote), str(self.app))
        git(self.app, "config", "user.name", "t")
        git(self.app, "config", "user.email", "t@t")
        (self.app / "README.md").write_text("x")
        git(self.app, "add", "-A")
        git(self.app, "commit", "-qm", "first")
        git(self.app, "push", "-q", "origin", "HEAD:main")
        self.sha = git(self.app, "rev-parse", "HEAD")
        return self

    def __exit__(self, *exc):
        self.dir.cleanup()


class NextVersionTest(unittest.TestCase):
    def test_the_latest_version_is_the_highest_number_not_the_last_string(self):
        tags = ["refs/tags/common-0.9.0", "refs/tags/common-0.12.0", "refs/tags/common-0.10.1"]
        self.assertEqual("0.12.0", l.latest_version(tags))

    def test_tags_that_are_not_releases_are_ignored(self):
        self.assertEqual("1.0.0", l.latest_version(["common-1.0.0", "common-1.0.0-rc1", "v9.9.9", "common-x"]))
        self.assertIsNone(l.latest_version([]))

    def test_each_kind_of_release_resets_the_numbers_below_it(self):
        self.assertEqual("1.2.4", l.next_version("1.2.3", "patch"))
        self.assertEqual("1.3.0", l.next_version("1.2.3", "minor"))
        self.assertEqual("2.0.0", l.next_version("1.2.3", "major"))

    def test_the_first_release_is_0_1_0(self):
        self.assertEqual("0.1.0", l.next_version(None, "major"))

    def resolved(self, bump, version, tags):
        """The output `version` of resolve_version, read from the file that GitHub Actions gives a step (GITHUB_OUTPUT)."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "output"
            with mock.patch.dict(os.environ, {"GITHUB_OUTPUT": str(path)}):
                code = l.resolve_version(bump, version, tags=tags)
            return code, path.read_text() if path.exists() else ""

    def test_a_version_given_by_hand_wins(self):
        code, written = self.resolved("minor", "1.0.0", ["common-0.12.0"])
        self.assertEqual(0, code)
        self.assertEqual("version=1.0.0\n", written)

    def test_the_next_version_is_worked_out_from_the_tags(self):
        code, written = self.resolved("patch", "", ["common-1.2.3"])
        self.assertEqual(0, code)
        self.assertEqual("version=1.2.4\n", written)

    def test_a_malformed_version_by_hand_fails(self):
        with redirect_stdout(io.StringIO()):
            code, written = self.resolved("minor", "v1", [])
        self.assertEqual(1, code)
        self.assertEqual("", written)


class LibraryReleaseTest(unittest.TestCase):
    def test_the_version_must_be_major_minor_patch(self):
        self.assertEqual(0, l.check_version("0.7.0"))
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(1, l.check_version("0.7"))
        self.assertIn("The version must be major.minor.patch, but it is '0.7'", buffer.getvalue())

    def test_a_missing_gh_pages_branch_is_created_empty_and_the_release_commit_is_checked_out_again(self):
        with Repo() as repo:
            self.assertEqual(0, l.ensure_gh_pages(repo.sha, cwd=repo.app))
            self.assertEqual(".nojekyll", git(repo.remote, "ls-tree", "-r", "--name-only", "gh-pages"))
            self.assertEqual("Start the Maven repository", git(repo.remote, "log", "-1", "--format=%s", "gh-pages"))
            self.assertEqual("github-actions[bot]", git(repo.remote, "log", "-1", "--format=%an", "gh-pages"))
            self.assertEqual(repo.sha, git(repo.app, "rev-parse", "HEAD"))

    def test_an_existing_gh_pages_branch_is_left_alone(self):
        with Repo() as repo:
            l.ensure_gh_pages(repo.sha, cwd=repo.app)
            before = git(repo.remote, "rev-parse", "gh-pages")
            self.assertEqual(0, l.ensure_gh_pages(repo.sha, cwd=repo.app))
            self.assertEqual(before, git(repo.remote, "rev-parse", "gh-pages"))

    def test_a_published_version_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            published = Path(tmp) / "maven" / "com" / "lukeneedham" / "common" / "0.7.0"
            published.mkdir(parents=True)
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                self.assertEqual(1, l.check_unpublished("0.7.0", pages=tmp))
                self.assertEqual(0, l.check_unpublished("0.8.0", pages=tmp))
            self.assertIn("Version 0.7.0 is already published. Pick a new one.", buffer.getvalue())

    def test_the_published_files_are_pushed_to_gh_pages(self):
        with Repo() as repo:
            l.ensure_gh_pages(repo.sha, cwd=repo.app)
            pages = Path(repo.dir.name) / "pages"
            git(repo.dir.name, "clone", "-q", "-b", "gh-pages", str(repo.remote), str(pages))
            (pages / "maven").mkdir()
            (pages / "maven" / "common.pom").write_text("pom")
            self.assertEqual(0, l.push("0.7.0", cwd=pages))
            self.assertEqual("Publish common 0.7.0", git(repo.remote, "log", "-1", "--format=%s", "gh-pages"))
            self.assertIn("maven/common.pom", git(repo.remote, "ls-tree", "-r", "--name-only", "gh-pages"))


if __name__ == "__main__":
    unittest.main()
