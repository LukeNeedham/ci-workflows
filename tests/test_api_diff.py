import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import api_diff as a  # noqa: E402

JVM = """public final class com/x/DebugKit {
	public static final field INSTANCE Lcom/x/DebugKit;
	public final fun getEnabled ()Z
	public final fun init (Landroid/app/Application;)V
}

public abstract interface class com/x/LogSink {
	public abstract fun write (Ljava/lang/String;)V
}

public final class com/x/ComposableSingletons$DebugPageKt {
	public static field lambda-1 Lkotlin/jvm/functions/Function2;
}
"""

KLIB = """// Klib ABI Dump
// Targets: [iosArm64, iosSimulatorArm64, iosX64, wasmJs]
// Rendering settings:
// - Signature version: 2
// Library unique name: <common>
final class com.x/Logger { // com.x/Logger|null[0]
    constructor <init>() // com.x/Logger.<init>|<init>(){}[0]
    final fun log(kotlin/String) // com.x/Logger.log|log(kotlin.String){}[0]
    final object Companion { // com.x/Logger.Companion|null[0]
        final fun create(): com.x/Logger // com.x/Logger.Companion.create|create(){}[0]
    }
}
final fun com.x/openDebug() // com.x/openDebug|openDebug(){}[0]
"""


def kind(old, new):
    return a.compare(old, new)["kind"]


class Compare(unittest.TestCase):
    def test_identical_is_none(self):
        self.assertEqual("none", kind(JVM, JVM))
        self.assertEqual("none", kind(KLIB, KLIB))

    def test_a_new_method_is_minor(self):
        new = JVM.replace("\tpublic final fun getEnabled ()Z", "\tpublic final fun getEnabled ()Z\n\tpublic final fun reset ()V")
        r = a.compare(JVM, new)
        self.assertEqual("minor", r["kind"])
        self.assertEqual(1, len(r["added"]))

    def test_a_new_class_is_minor(self):
        self.assertEqual("minor", kind(JVM, JVM + "\npublic final class com/x/Extra {\n\tpublic final fun a ()V\n}\n"))

    def test_a_removed_method_is_major(self):
        self.assertEqual("major", kind(JVM, JVM.replace("\tpublic final fun init (Landroid/app/Application;)V\n", "")))

    def test_a_changed_signature_is_major(self):
        self.assertEqual("major", kind(JVM, JVM.replace("init (Landroid/app/Application;)V", "init (Landroid/content/Context;)V")))

    def test_a_removed_class_is_major(self):
        self.assertEqual("major", kind(JVM, JVM.replace("public abstract interface class com/x/LogSink {\n\tpublic abstract fun write (Ljava/lang/String;)V\n}\n", "")))

    def test_an_abstract_member_added_to_an_interface_is_major(self):
        new = JVM.replace("\tpublic abstract fun write (Ljava/lang/String;)V", "\tpublic abstract fun write (Ljava/lang/String;)V\n\tpublic abstract fun flush ()V")
        r = a.compare(JVM, new)
        self.assertEqual("major", r["kind"])
        self.assertEqual(1, len(r["breaking"]))

    def test_a_default_member_added_to_an_interface_is_minor(self):
        new = JVM.replace("\tpublic abstract fun write (Ljava/lang/String;)V", "\tpublic abstract fun write (Ljava/lang/String;)V\n\tpublic fun flush ()V")
        self.assertEqual("minor", kind(JVM, new))

    def test_an_abstract_member_in_a_new_interface_is_minor(self):
        self.assertEqual("minor", kind(JVM, JVM + "\npublic abstract interface class com/x/New {\n\tpublic abstract fun a ()V\n}\n"))

    def test_the_compose_generated_classes_are_ignored(self):
        new = JVM.replace("lambda-1", "lambda-2").replace("Function2", "Function3")
        self.assertEqual("none", kind(JVM, new))
        self.assertEqual("none", kind(JVM, JVM.replace("public final class com/x/ComposableSingletons$DebugPageKt {\n\tpublic static field lambda-1 Lkotlin/jvm/functions/Function2;\n}\n", "")))

    def test_final_made_open_is_minor_and_open_made_final_is_major(self):
        a_final = "public final class com/x/A {\n\tpublic final fun a ()V\n}\n"
        a_open = a_final.replace("final class", "open class")
        self.assertEqual("minor", kind(a_final, a_open))
        self.assertEqual("major", kind(a_open, a_final))

    def test_a_supertype_added_is_minor_and_removed_is_major(self):
        base = "public final class com/x/A {\n\tpublic final fun a ()V\n}\n"
        withsuper = base.replace("com/x/A {", "com/x/A : com/x/I {")
        self.assertEqual("minor", kind(base, withsuper))
        self.assertEqual("major", kind(withsuper, base))

    def test_the_klib_dump_header_comments_do_not_count(self):
        self.assertEqual("none", kind(KLIB, KLIB.replace("iosX64, wasmJs", "iosX64, wasmJs, macosArm64")))

    def test_klib_a_removed_function_is_major_and_an_added_one_is_minor(self):
        self.assertEqual("major", kind(KLIB, KLIB.replace("    final fun log(kotlin/String) // com.x/Logger.log|log(kotlin.String){}[0]\n", "")))
        new = KLIB.replace("final fun com.x/openDebug()", "final fun com.x/closeDebug() // com.x/closeDebug|closeDebug(){}[0]\nfinal fun com.x/openDebug()")
        self.assertEqual("minor", kind(KLIB, new))

    def test_klib_nested_companion_is_tracked(self):
        self.assertEqual("major", kind(KLIB, KLIB.replace("        final fun create(): com.x/Logger // com.x/Logger.Companion.create|create(){}[0]\n", "")))


class Directories(unittest.TestCase):
    def dirs(self, old, new):
        tmp = Path(tempfile.mkdtemp())
        for name, files in (("old", old), ("new", new)):
            for f, text in files.items():
                (tmp / name / f).parent.mkdir(parents=True, exist_ok=True)
                (tmp / name / f).write_text(text)
        return tmp / "old", tmp / "new"

    def test_the_worst_file_decides(self):
        old, new = self.dirs({"android/common.api": JVM, "common.klib.api": KLIB}, {"android/common.api": JVM, "common.klib.api": KLIB.replace("openDebug", "openDebug2")})
        self.assertEqual("major", a.diff_dirs(old, new)["kind"])

    def test_a_missing_dump_is_major_and_a_new_one_is_minor(self):
        old, new = self.dirs({"a.api": JVM}, {"a.api": JVM, "b.klib.api": KLIB})
        self.assertEqual("minor", a.diff_dirs(old, new)["kind"])
        old, new = self.dirs({"a.api": JVM, "b.klib.api": KLIB}, {"a.api": JVM})
        self.assertEqual("major", a.diff_dirs(old, new)["kind"])

    def test_no_dump_at_all_is_an_error_not_no_change(self):
        old, new = self.dirs({}, {})
        with self.assertRaises(RuntimeError):
            a.diff_dirs(old, new)

    def test_an_empty_dump_is_an_error(self):
        old, new = self.dirs({"a.api": JVM}, {"a.api": "// Klib ABI Dump\n"})
        with self.assertRaises(RuntimeError):
            a.diff_dirs(old, new)

    def test_the_summary_lists_what_was_dumped(self):
        old, new = self.dirs({"a.api": JVM}, {"a.api": JVM})
        r = a.diff_dirs(old, new)
        self.assertIn("`a.api`", a.report(r, "none", False))


class Decide(unittest.TestCase):
    def test_the_api_kind_wins_when_it_is_a_change(self):
        self.assertEqual("major", a.decide("major", True))
        self.assertEqual("minor", a.decide("minor", True))

    def test_no_api_change_is_a_patch_only_if_the_code_changed(self):
        self.assertEqual("patch", a.decide("none", True))
        self.assertEqual("none", a.decide("none", False))

    def test_a_commit_line_can_raise_the_kind_and_never_lower_it(self):
        self.assertEqual("major", a.decide("none", True, "Fix a thing\n\nLibrary-Release: major\n"))
        self.assertEqual("minor", a.decide("none", True, "Library-Release: minor"))
        self.assertEqual("major", a.decide("major", True, "Library-Release: patch"))
        self.assertEqual("patch", a.decide("none", True, "Library-Release: patch"))

    def test_a_commit_line_alone_releases_even_when_the_code_did_not_change(self):
        self.assertEqual("major", a.decide("none", False, "Library-Release: major"))

    def test_text_that_only_looks_like_the_line_is_ignored(self):
        self.assertEqual("patch", a.decide("none", True, "mention Library-Release: major in prose"))


class ChangedCode(unittest.TestCase):
    def test_only_what_apps_get_counts(self):
        import library_api as l
        self.assertTrue(l.code_changed(["common/src/commonMain/kotlin/com/lukeneedham/common/Logger.kt"]))
        self.assertTrue(l.code_changed(["common/src/commonMain/composeResources/drawable/apphub_icon.png"]))
        self.assertTrue(l.code_changed(["common/build.gradle.kts"]))
        self.assertTrue(l.code_changed(["gradle/libs.versions.toml"]))
        self.assertFalse(l.code_changed(["common/src/commonTest/kotlin/com/lukeneedham/common/DebugSettingsTest.kt"]))
        self.assertFalse(l.code_changed(["common/src/androidUnitTest/kotlin/x/NoContextTest.kt", "common/api/common.api", "common/README.md", ""]))
        self.assertFalse(l.code_changed([]))

    def test_the_uitest_module_counts_and_its_sample_tests_and_dump_do_not(self):
        import library_api as l
        self.assertTrue(l.code_changed(["common-uitest/src/main/kotlin/com/lukeneedham/common/uitest/UiTestRule.kt"]))
        self.assertTrue(l.code_changed(["common-uitest/build.gradle.kts"]))
        self.assertFalse(l.code_changed(["common-uitest/src/androidTest/kotlin/com/lukeneedham/common/uitest/sample/SampleFlowTest.kt"]))
        self.assertFalse(l.code_changed(["common-uitest/api/common-uitest.api"]))
        self.assertIn("common-uitest", l.LIBRARY_PATHS)


class WithValidator(unittest.TestCase):
    SCRIPT = 'import x.Y\n\nplugins {\n    alias(libs.plugins.kotlinMultiplatform)\n    `maven-publish`\n}\n\nkotlin {\n}\n'

    def test_the_plugin_goes_first_in_the_plugins_block_and_the_klib_dump_is_turned_on(self):
        import library_api as l
        out = l.with_validator(self.SCRIPT)
        self.assertIn('plugins {\n    id("org.jetbrains.kotlinx.binary-compatibility-validator") version "0.18.1"\n    alias(libs.plugins.kotlinMultiplatform)', out)
        self.assertIn("klib { enabled = true }", out)
        self.assertTrue(out.startswith("import x.Y\n"))

    def test_without_klib_only_the_plugin_is_added(self):
        import library_api as l
        out = l.with_validator(self.SCRIPT, klib=False)
        self.assertIn(l.VALIDATOR, out)
        self.assertNotIn("apiValidation", out)
        self.assertTrue(out.endswith("kotlin {\n}\n"))

    def test_it_is_added_once(self):
        import library_api as l
        once = l.with_validator(self.SCRIPT)
        self.assertEqual(once, l.with_validator(once))

    def test_the_real_build_script_has_a_plugins_block_to_add_it_to(self):
        import library_api as l
        text = (Path(__file__).resolve().parent.parent / "common" / "build.gradle.kts").read_text()
        self.assertIn(l.VALIDATOR, l.with_validator(text))


class Dump(unittest.TestCase):
    """dump() with a Gradle that writes the api/ folders: both modules are dumped, each build script is changed only during the run."""

    def checkout(self, base, modules):
        for module in modules:
            (base / module).mkdir(parents=True)
            (base / module / "build.gradle.kts").write_text("plugins {\n    id(\"x\")\n}\n")

    def dump(self, modules):
        import tempfile
        from unittest import mock
        import library_api as l
        seen = {}
        with tempfile.TemporaryDirectory() as tmp:
            root, out = Path(tmp) / "root", Path(tmp) / "out"
            self.checkout(root, modules)

            def gradle(command, cwd, text):
                seen["command"] = command
                for module in modules:
                    seen[module] = (root / module / "build.gradle.kts").read_text()
                    (root / module / "api").mkdir()
                    (root / module / "api" / f"{module}.api").write_text("public final class a/B {\n}\n")
                return mock.Mock(returncode=0)

            with mock.patch.object(l.subprocess, "run", gradle):
                l.dump(root, out)
            seen["files"] = sorted(p.name for p in out.iterdir())
            seen["after"] = {m: (root / m / "build.gradle.kts").read_text() for m in modules}
        return seen

    def test_both_modules_are_dumped_into_one_folder(self):
        import library_api as l
        seen = self.dump(["common", "common-uitest"])
        self.assertEqual(["./gradlew", ":common:apiDump", ":common-uitest:apiDump"], seen["command"][:3])
        self.assertEqual(["common-uitest.api", "common.api"], seen["files"])
        self.assertIn(l.VALIDATOR, seen["common"])
        self.assertIn("klib { enabled = true }", seen["common"])
        self.assertIn(l.VALIDATOR, seen["common-uitest"])
        self.assertNotIn("klib", seen["common-uitest"])

    def test_the_build_scripts_are_given_back_as_they_were(self):
        seen = self.dump(["common", "common-uitest"])
        for text in seen["after"].values():
            self.assertEqual('plugins {\n    id("x")\n}\n', text)

    def test_a_checkout_without_the_uitest_module_dumps_only_common(self):
        seen = self.dump(["common"])
        self.assertEqual(["./gradlew", ":common:apiDump"], seen["command"][:2])
        self.assertEqual(["common.api"], seen["files"])


if __name__ == "__main__":
    unittest.main()
