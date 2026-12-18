"""Tests for bump_common.py. Run: python3 -m unittest discover -s tests"""

import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
import automerge
import bump_common as b
import sync_apps

CATALOG = '''[versions]
agp = "8.5.0"
common = "0.12.0"

[libraries]
common = { module = "com.lukeneedham:common", version.ref = "common" }
'''


class App(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def write(self, relative, text):
        path = self.dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path


class FindAndSetVersion(App):
    def test_the_version_catalog_entry_is_found_and_replaced_alone(self):
        self.write("gradle/libs.versions.toml", CATALOG)

        self.assertEqual([(b.CATALOG, "0.12.0")], b.find_version(self.dir))
        self.assertEqual(["gradle/libs.versions.toml"], b.set_version(self.dir, "1.2.3"))

        text = (self.dir / b.CATALOG).read_text()
        self.assertIn('common = "1.2.3"', text)
        self.assertIn('agp = "8.5.0"', text)

    def test_an_inline_dependency_in_a_build_file_is_found_and_replaced(self):
        self.write("app/build.gradle.kts", 'dependencies { implementation("com.lukeneedham:common:0.11.0") }\n')

        self.assertEqual([(Path("app/build.gradle.kts"), "0.11.0")], b.find_version(self.dir))
        b.set_version(self.dir, "1.0.1")
        self.assertIn('"com.lukeneedham:common:1.0.1"', (self.dir / "app/build.gradle.kts").read_text())

    def test_a_dependency_in_buildsrc_is_found(self):
        self.write("buildSrc/src/main/kotlin/deps.kt", 'const val common = "com.lukeneedham:common:0.8.0"\n')

        self.assertEqual("0.8.0", b.find_version(self.dir)[0][1])
        b.set_version(self.dir, "0.9.0")
        self.assertIn("com.lukeneedham:common:0.9.0", (self.dir / "buildSrc/src/main/kotlin/deps.kt").read_text())

    def test_a_catalog_with_a_common_that_is_not_ours_is_not_touched(self):
        self.write("gradle/libs.versions.toml", '[versions]\ncommon = "9.9.9"\n[libraries]\nx = "a:b:1"\n')

        self.assertEqual([], b.find_version(self.dir))

    def test_build_output_is_not_searched(self):
        self.write("app/build/x.gradle.kts", '"com.lukeneedham:common:0.1.0"')

        self.assertEqual([], b.find_version(self.dir))

    def test_an_app_with_no_common_has_nothing_to_bump(self):
        self.write("app/build.gradle.kts", "plugins {}\n")

        self.assertEqual([], b.find_version(self.dir))
        self.assertEqual([], b.set_version(self.dir, "1.0.0"))


class Decide(unittest.TestCase):
    def test_a_minor_or_patch_update_of_the_same_major_is_made(self):
        self.assertEqual((True, ""), b.decide("1.2.0", "1.3.0"))
        self.assertEqual((True, ""), b.decide("1.2.0", "1.2.1"))

    def test_skipping_releases_is_fine_when_the_major_is_the_same(self):
        self.assertEqual((True, ""), b.decide("1.0.0", "1.9.4"))

    def test_a_new_major_version_needs_a_person(self):
        ok, why = b.decide("1.4.0", "2.0.0")
        self.assertFalse(ok)
        self.assertIn("major", why)

    def test_a_version_before_1_0_0_needs_a_person(self):
        self.assertFalse(b.decide("0.12.0", "0.13.0")[0])
        self.assertFalse(b.decide("0.12.0", "1.0.0")[0])

    def test_force_makes_the_breaking_updates_too(self):
        self.assertTrue(b.decide("0.12.0", "1.0.0", force=True)[0])
        self.assertTrue(b.decide("1.4.0", "2.0.0", force=True)[0])

    def test_an_app_that_is_already_there_or_ahead_is_left_alone_even_when_forced(self):
        self.assertFalse(b.decide("1.2.0", "1.2.0", force=True)[0])
        self.assertFalse(b.decide("1.3.0", "1.2.0")[0])

    def test_versions_are_compared_as_numbers(self):
        self.assertTrue(b.decide("1.9.0", "1.10.0")[0])


class Agreement(unittest.TestCase):
    def test_the_pr_is_one_that_the_automerge_job_merges(self):
        self.assertTrue((b.PR_TITLE + "1.0.0").startswith(automerge.TITLE_TAG))
        self.assertIn(b.BUMP_BRANCH, automerge.BRANCHES)

    def test_the_bump_branch_is_not_the_sync_branch(self):
        self.assertNotEqual(automerge.BUMP_BRANCH, sync_apps.BRANCH)


if __name__ == "__main__":
    unittest.main()
