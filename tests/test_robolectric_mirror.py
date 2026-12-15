import hashlib
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
import robolectric_mirror as m

VERSION = "14-robolectric-1-i7"
JAR = b"android jar"
SHA = hashlib.sha512(JAR).hexdigest()


class RobolectricMirrorTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.repo = self.tmp / "repo"

    def source(self, name, content):
        """A folder laid out like a Maven repository, used as a file:// source."""
        root = self.tmp / name
        if content is not None:
            path = root / m.jar_path(VERSION)
            path.parent.mkdir(parents=True)
            path.write_bytes(content)
        return root.as_uri()

    def jar(self):
        return self.repo / m.jar_path(VERSION)

    def fetch(self, *sources, **kwargs):
        waits = []
        ok = m.fetch_one(VERSION, SHA, self.repo, sources, sleep=waits.append, **kwargs)
        return ok, waits

    def test_the_list_is_read_with_its_comments(self):
        self.assertEqual([("14-x", "a" * 128)], m.read_list(f"# why\n\n14-x {'a' * 128}\n"))

    def test_a_line_that_is_not_a_version_and_a_sha512_is_refused(self):
        for text in ("14-x", f"14-x {'a' * 127}", f"14-x {'a' * 128} extra"):
            with self.assertRaises(ValueError):
                m.read_list(text)

    def test_the_committed_list_is_valid(self):
        jars = m.read_list(m.LIST.read_text())
        self.assertTrue(jars)
        init = (m.LIST.parent / "screenshots.init.gradle").read_text()
        self.assertIn("org.robolectric:robolectric:4.14.1", init, "the list was made for Robolectric 4.14.1: check the jars")

    def test_the_jar_goes_where_robolectric_looks(self):
        self.assertEqual("org/robolectric/android-all-instrumented/14-robolectric-1-i7/android-all-instrumented-14-robolectric-1-i7.jar",
                         m.jar_path(VERSION))

    def test_the_jar_is_fetched_from_the_first_source(self):
        ok, _ = self.fetch(self.source("one", JAR))
        self.assertTrue(ok)
        self.assertEqual(JAR, self.jar().read_bytes())
        self.assertFalse(self.jar().with_name(self.jar().name + ".part").exists())

    def test_the_next_source_is_used_when_the_first_has_no_jar(self):
        ok, waits = self.fetch(self.source("one", None), self.source("two", JAR))
        self.assertTrue(ok)
        self.assertEqual(JAR, self.jar().read_bytes())
        self.assertEqual(m.ATTEMPTS - 1, len(waits))  # the first was tried again, with a wait

    def test_a_jar_with_another_sha512_is_never_kept(self):
        ok, _ = self.fetch(self.source("bad", b"something else"))
        self.assertFalse(ok)
        self.assertFalse(self.jar().exists())
        self.assertFalse(self.jar().with_name(self.jar().name + ".part").exists())

    def test_a_wrong_jar_is_skipped_for_the_next_source(self):
        ok, waits = self.fetch(self.source("bad", b"something else"), self.source("good", JAR))
        self.assertTrue(ok)
        self.assertEqual([], waits)  # a wrong jar is not tried again
        self.assertEqual(JAR, self.jar().read_bytes())

    def test_a_failing_download_is_tried_again_after_a_wait(self):
        good = self.source("good", JAR)
        calls = []

        def flaky(url, timeout):
            calls.append(url)
            if len(calls) < 3:
                raise OSError("HTTP Error 429")
            return __import__("urllib.request").request.urlopen(url, timeout=timeout)

        ok, waits = self.fetch(good, open_url=flaky)
        self.assertTrue(ok)
        self.assertEqual(3, len(calls))
        self.assertEqual(list(m.DELAYS), waits)

    def test_a_jar_that_is_there_is_not_fetched_again(self):
        self.jar().parent.mkdir(parents=True)
        self.jar().write_bytes(JAR)

        def never(url, timeout):
            raise AssertionError("fetched")

        ok, _ = self.fetch(self.source("x", None), open_url=never)
        self.assertTrue(ok)

    def test_a_damaged_jar_in_the_cache_is_replaced(self):
        self.jar().parent.mkdir(parents=True)
        self.jar().write_bytes(b"half a jar")
        ok, _ = self.fetch(self.source("good", JAR))
        self.assertTrue(ok)
        self.assertEqual(JAR, self.jar().read_bytes())

    def test_it_counts_the_jars_it_could_not_get(self):
        failed = m.fetch([(VERSION, SHA)], self.repo, (self.source("none", None),), sleep=lambda s: None)
        self.assertEqual(1, failed)


if __name__ == "__main__":
    unittest.main()
