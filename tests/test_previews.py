import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
import previews as p


class Diff(unittest.TestCase):
    def test_added_changed_removed(self):
        base = {"a": "1", "b": "2", "c": "3"}
        head = {"a": "1", "b": "9", "d": "4"}
        self.assertEqual(p.diff(base, head), (["d"], ["b"], ["c"]))

    def test_nothing_changed(self):
        self.assertEqual(p.diff({"a": "1"}, {"a": "1"}), ([], [], []))


class Manifest(unittest.TestCase):
    def test_hashes_the_pngs_by_name(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "x.Y.png").write_bytes(b"one")
            (Path(d) / "failed.txt").write_text("ignored")
            m = p.manifest_of(d, "abc")
        self.assertEqual(m["sha"], "abc")
        self.assertEqual(list(m["previews"]), ["x.Y"])


class Failed(unittest.TestCase):
    def test_no_file_means_all_rendered(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(p.failed_previews(d), [])

    def test_lists_the_failures(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "failed.txt").write_text("a.B.Preview: IllegalStateException: no Koin\n\nc.D.Preview: X: y\n")
            self.assertEqual(p.failed_previews(d), ["a.B.Preview: IllegalStateException: no Koin", "c.D.Preview: X: y"])


class Names(unittest.TestCase):
    def test_a_drawable_is_named_drawable_and_its_file(self):
        self.assertEqual(p.short_name("res.drawable.ic_auto_merge"), "drawable · ic_auto_merge")
        self.assertEqual(p.composable_of("res.drawable.ic_auto_merge"), "drawable")

    def test_short_name_is_file_and_function(self):
        self.assertEqual(p.short_name("com.app.ui.HomePageContentKt.PreviewEmpty"), "HomePageContent · PreviewEmpty")


def manifest(sha, previews):
    return {"sha": sha, "previews": previews}


class Comment(unittest.TestCase):
    def body(self, base, head, now=None):
        return p.comment_body("o/r", "br-1-1", head, base, now)

    def test_no_baseline(self):
        self.assertIn("not rendered yet", self.body(None, manifest("h" * 40, {})))

    def test_an_app_without_previews(self):
        body = self.body(manifest("a" * 40, {}), manifest("b" * 40, {}))
        self.assertIn("no previews", body)

    def test_no_change(self):
        m = manifest("a" * 40, {"c.F.P": "1"})
        body = self.body(m, manifest("b" * 40, {"c.F.P": "1"}))
        self.assertIn("No preview changed", body)
        self.assertTrue(body.startswith(p.MARKER))

    def test_the_changes_are_also_data_for_apphub(self):
        import json
        body = self.body(manifest("a" * 40, {"c.F.P": "1", "c.F.Q": "1"}), manifest("b" * 40, {"c.F.P": "2", "c.F.R": "1"}))
        start = body.index("<!-- previews-data: ") + len("<!-- previews-data: ")
        data = json.loads(body[start:body.index(" -->", start)])
        self.assertEqual(
            [{"name": "F · R", "kind": "new", "before": None, "after": "https://github.com/o/r/releases/download/br-1-1/c.F.R.png"},
             {"name": "F · Q", "kind": "removed", "before": "https://github.com/o/r/releases/download/previews-main/c.F.Q.png", "after": None},
             {"name": "F · P", "kind": "modified",
              "before": "https://github.com/o/r/releases/download/previews-main/c.F.P.png",
              "after": "https://github.com/o/r/releases/download/br-1-1/c.F.P.png"}],
            data,
        )

    def test_shows_before_and_after(self):
        body = self.body(manifest("a" * 40, {"c.F.P": "1", "c.F.Q": "1"}),
                         manifest("b" * 40, {"c.F.P": "2", "c.F.R": "1"}))
        self.assertIn("1 new, 1 modified, 1 removed", body)
        self.assertIn("releases/download/previews-main/c.F.P.png", body)
        self.assertIn("releases/download/br-1-1/c.F.P.png", body)
        # a new one has no before, a removed one no after
        self.assertNotIn("previews-main/c.F.R.png", body)
        self.assertNotIn("br-1-1/c.F.Q.png", body)

    def test_groups_by_kind_and_composable(self):
        body = self.body(manifest("a" * 40, {"c.HKt.A": "1", "c.HKt.B": "1", "c.GKt.R": "1"}),
                         manifest("b" * 40, {"c.HKt.A": "2", "c.HKt.B": "2", "c.GKt.N": "1"}))
        self.assertEqual([l for l in body.splitlines() if l.startswith("### ")], ["### New", "### Removed", "### Changed"])
        changed = body[body.index("### Changed"):]
        self.assertEqual(changed.count("#### H"), 1)
        self.assertNotIn("|", body)
        # before and after of one preview are side by side, at the same size
        self.assertRegex(changed, r'<img [^>]*width="150"[^>]*> <img [^>]*width="150"')

    def test_warns_when_main_moved(self):
        m = manifest("a" * 40, {})
        self.assertIn("has moved on", self.body(m, m, now="c" * 40))
        self.assertNotIn("has moved on", self.body(m, m, now="a" * 40))

    def test_long_lists_are_cut(self):
        head = manifest("b" * 40, {f"c.F.P{i:02d}": "1" for i in range(p.MAX_SHOWN + 3)})
        body = self.body(manifest("a" * 40, {}), head)
        self.assertIn("Not shown", body)
        self.assertEqual(body.count("<img"), p.MAX_SHOWN)


if __name__ == "__main__":
    unittest.main()


class PreviewCount(unittest.TestCase):
    """The guard: the previews rendered are the @Preview functions of the source."""

    def app(self, files):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for name, text in files.items():
            path = Path(folder.name) / "app/src" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        return Path(folder.name)

    def test_finds_the_previews_of_the_android_source_sets_only(self):
        app = self.app({
            "commonMain/kotlin/a/Home.kt": "@Preview\n@Composable\nprivate fun Preview() {}\n@Preview(showBackground = true)\n@Composable\nprivate fun PreviewEmpty() {}\n",
            "androidDebug/kotlin/a/screenshot/Page.kt": "@Preview @Composable private fun PageScreenshot() {}\n",
            "iosMain/kotlin/a/Ios.kt": "@Preview @Composable private fun IosPreview() {}\n",
            "commonTest/kotlin/a/T.kt": "@Preview @Composable private fun InTest() {}\n",
            "commonMain/kotlin/a/Comment.kt": "// @Preview @Composable fun Nope() {}\n/** @Preview fun Also() */\nfun plain() {}\n",
        })
        self.assertEqual(p.source_previews(app), {("HomeKt", "Preview"), ("HomeKt", "PreviewEmpty"), ("PageKt", "PageScreenshot")})

    def test_reads_the_rendered_names(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("a.b.HomeKt.Preview.png", "a.b.HomeKt.PreviewEmpty-2.png", "res.drawable.ic_x.png", "a.b.HomeKt.Other_app_debug.png"):
                (Path(d) / name).write_bytes(b"x")
            self.assertEqual(p.rendered_previews(d), {("HomeKt", "Preview"), ("HomeKt", "PreviewEmpty"), ("HomeKt", "Other_app_debug")})

    def test_equal_sets_pass_and_an_internal_function_is_its_own(self):
        source = {("HomeKt", "Preview"), ("HomeKt", "Other")}
        rendered = {("HomeKt", "Preview"), ("HomeKt", "Other_app_debug")}
        self.assertEqual(p.preview_differences(source, rendered), ([], []))

    def test_a_preview_without_an_image_fails(self):
        self.assertEqual(p.preview_differences({("HomeKt", "Preview"), ("HomeKt", "PreviewEmpty")}, {("HomeKt", "Preview")}),
                         (["HomeKt.PreviewEmpty"], []))

    def test_an_image_without_a_preview_fails(self):
        self.assertEqual(p.preview_differences({("HomeKt", "Preview")}, {("HomeKt", "Preview"), ("OldKt", "Gone")}), ([], ["OldKt.Gone"]))
