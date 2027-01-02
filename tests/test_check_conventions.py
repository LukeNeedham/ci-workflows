import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
from checks import conventions as c

KOIN_MODULES = '''package com.example.app.di

import org.koin.dsl.module

object KoinModules {
    private val data = module {
        single { Repository(androidContext()) }
        singleOf(::Other)
    }

    val modules: List<Module> = listOf(data)
}
'''


def app(files):
    """A temporary app folder with [files] (path -> text), and the rules broken in it."""
    folder = tempfile.TemporaryDirectory()
    for name, text in files.items():
        path = Path(folder.name) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return folder


def rules(files):
    with app(files) as folder:
        return sorted({v.rule for v in c.check(folder, structure=False)})


def messages(files):
    with app(files) as folder:
        return [f"{v.path}:{v.line} {v.rule} {v.message}" for v in c.check(folder, structure=False)]


CATALOG = (
    '[versions]\nkotlin = "2.2.21"\ncommon = "1.3.0"\nkoin = "4.0.0"\n\n'
    '[libraries]\ncommon = { module = "com.lukeneedham:common", version.ref = "common" }\n'
    'koin-core = { module = "io.insert-koin:koin-core", version.ref = "koin" }\n'
    'koin-bom = { module = "io.insert-koin:koin-bom" }\n\n'
    '[plugins]\nkotlinAndroid = { id = "org.jetbrains.kotlin.android", version.ref = "kotlin" }\n'
)

GOOD = {
    "gradle/libs.versions.toml": CATALOG,
    "app/src/main/java/com/example/app/di/KoinModules.kt": KOIN_MODULES,
    "app/src/main/java/com/example/app/App.kt":
        "package com.example.app\nimport org.koin.core.context.startKoin\n"
        "class App { fun f() { startKoin { modules(KoinModules.modules) } } }\n",
}


def with_files(**files):
    """GOOD with [files] added (a key's `__` stands for `/`, and `_dot_` for `.`), or replaced."""
    return {**GOOD, **{k.replace("__", "/").replace("_dot_", "."): v for k, v in files.items()}}


class CatalogRulesTest(unittest.TestCase):
    BUILD = 'plugins {\n    alias(libs.plugins.kotlinAndroid)\n    `maven-publish`\n}\ndependencies {\n    implementation(libs.common)\n    implementation(platform(libs.koin.bom))\n    implementation(project(":core"))\n    testImplementation(kotlin("test"))\n}\n'

    def test_a_catalog_app_passes(self):
        self.assertEqual([], rules(with_files(app__build_dot_gradle_dot_kts=self.BUILD)))

    def test_no_catalog_fails(self):
        files = {k: v for k, v in GOOD.items() if k != "gradle/libs.versions.toml"}
        self.assertEqual(["catalog-missing"], rules(files))

    def test_common_must_be_a_version_and_a_library_with_the_ref(self):
        # without the version, the library's `version.ref` points at nothing, which is a second finding
        self.assertEqual(["catalog-common", "catalog-version-ref"], rules(with_files(gradle__libs_dot_versions_dot_toml=CATALOG.replace('common = "1.3.0"\n', ""))))
        self.assertEqual(["catalog-common"], rules(with_files(gradle__libs_dot_versions_dot_toml=CATALOG.replace('common = { module = "com.lukeneedham:common", version.ref = "common" }\n', ""))))
        self.assertEqual(["catalog-common"], rules(with_files(gradle__libs_dot_versions_dot_toml=CATALOG.replace('common = "1.3.0"', 'common = "1.3"'))))
        self.assertEqual([], rules(with_files(gradle__libs_dot_versions_dot_toml=CATALOG.replace('common = "1.3.0"', 'common = "1.4.0-pr42.3"'))))

    def test_a_library_must_use_version_ref(self):
        inline = CATALOG.replace('version.ref = "koin" }', 'version = "4.0.0" }')
        self.assertEqual(["catalog-version-ref"], rules(with_files(gradle__libs_dot_versions_dot_toml=inline)))
        as_string = CATALOG + 'okio = "com.squareup.okio:okio:3.0.0"\n'
        self.assertEqual(["catalog-version-ref"], rules(with_files(gradle__libs_dot_versions_dot_toml=as_string.replace("[plugins]", "[libraries]\n[plugins]") if False else CATALOG.replace("[plugins]", 'okio = "com.squareup.okio:okio:3.0.0"\n\n[plugins]'))))

    def test_a_version_ref_must_exist(self):
        self.assertEqual(["catalog-version-ref"], rules(with_files(gradle__libs_dot_versions_dot_toml=CATALOG.replace('version.ref = "koin"', 'version.ref = "koinn"'))))

    def test_a_plugin_must_use_version_ref(self):
        self.assertEqual(["catalog-version-ref"], rules(with_files(gradle__libs_dot_versions_dot_toml=CATALOG.replace('version.ref = "kotlin" }', 'version = "2.2.21" }'))))

    def test_an_inline_dependency_fails_with_its_line(self):
        build = 'dependencies {\n    implementation("io.insert-koin:koin-android:4.0.0")\n    ksp("a.b:c")\n    implementation(libs.common)\n}\n'
        found = messages(with_files(app__build_dot_gradle_dot_kts=build))
        self.assertEqual(2, len(found))
        self.assertTrue(found[0].startswith("app/build.gradle.kts:2 no-inline-dependency"))

    def test_a_bom_or_a_versionless_coordinate_as_a_string_fails_but_platform_of_the_catalog_passes(self):
        build = ('dependencies {\n    implementation(platform("io.insert-koin:koin-bom:4.0.0"))\n    implementation(enforcedPlatform("a:b:1"))\n'
                 '    implementation("io.insert-koin:koin-android")\n    implementation(platform(libs.koin.bom))\n    implementation(libs.koin.android)\n}\n')
        self.assertEqual([2, 3, 4], [int(m.split(":")[1].split()[0]) for m in messages(with_files(app__build_dot_gradle_dot_kts=build))])

    def test_a_plugin_with_an_inline_version_fails(self):
        build = 'plugins {\n    id("com.google.gms.google-services") version "4.4.0" apply false\n}\n'
        self.assertEqual(["no-inline-plugin"], rules(with_files(build_dot_gradle_dot_kts=build)))

    def test_a_string_with_a_template_or_without_a_colon_is_not_a_coordinate(self):
        build = 'dependencies {\n    implementation(project(":x"))\n    implementation("${libs.versions.koin.get()}")\n    implementation(fileTree("libs"))\n}\n'
        self.assertEqual([], rules(with_files(app__build_dot_gradle_dot_kts=build)))

    def test_a_plugin_by_id_fails_but_alias_and_backticks_pass(self):
        build = 'plugins {\n    id("com.android.application")\n    kotlin("plugin.serialization")\n    alias(libs.plugins.kotlinAndroid)\n    `maven-publish`\n}\n'
        found = messages(with_files(app__build_dot_gradle_dot_kts=build))
        self.assertEqual(2, len(found))
        self.assertTrue(all("no-inline-plugin" in f for f in found))

    def test_the_preview_accessor_fails_but_the_catalog_dependency_and_a_comment_pass(self):
        bad = 'kotlin {\n    sourceSets {\n        commonMain.dependencies {\n            implementation(compose.components.uiToolingPreview)\n        }\n    }\n}\n'
        found = messages(with_files(app__build_dot_gradle_dot_kts=bad))
        self.assertEqual(1, len(found))
        self.assertTrue(found[0].startswith("app/build.gradle.kts:4 no-preview-accessor"))
        good = 'dependencies {\n    implementation(libs.compose.ui.tooling.preview) // not compose.components.uiToolingPreview\n}\n'
        self.assertEqual([], rules(with_files(app__build_dot_gradle_dot_kts=good)))

    def test_id_outside_the_plugins_block_is_not_looked_at(self):
        build = 'plugins {\n    alias(libs.plugins.kotlinAndroid)\n}\nandroid {\n    id("x")\n}\n'
        self.assertEqual([], rules(with_files(app__build_dot_gradle_dot_kts=build)))

    def test_a_version_constant_fails(self):
        build = 'val koinVersion = "4.0.0"\nplugins {\n    alias(libs.plugins.kotlinAndroid)\n}\n'
        self.assertEqual(["no-version-constant"], rules(with_files(build_dot_gradle_dot_kts=build)))

    def test_buildsrc_with_versions_fails(self):
        self.assertEqual(["no-version-constant"], rules(with_files(buildSrc__src__main__kotlin__Deps_dot_kt='object Deps { const val koin = "io.insert-koin:koin-core:4.0.0" }\n')))

    def test_the_settings_file_and_the_build_folder_are_not_looked_at(self):
        files = with_files(settings_dot_gradle_dot_kts='plugins {\n    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"\n}\n',
                           app__build__build_dot_gradle_dot_kts='dependencies { implementation("a:b:1") }\n')
        self.assertEqual([], rules(files))

    def test_the_single_file_hook_does_not_run_the_catalog_rules(self):
        with app({"app/Foo.kt": "package a\nclass Foo\n"}) as folder:
            self.assertEqual([], c.check(folder, only=Path(folder) / "app/Foo.kt"))


class SanitizeTest(unittest.TestCase):
    def test_comments_and_strings_are_blanked_and_lines_kept(self):
        text = 'val a = "AndroidViewModel" // AndroidViewModel\n/* AndroidViewModel\n */ val b = \'x\'\n'
        clean = c.sanitize(text)
        self.assertNotIn("AndroidViewModel", clean)
        self.assertEqual(text.count("\n"), clean.count("\n"))
        self.assertEqual(len(text), len(clean))
        self.assertIn('"', clean)

    def test_raw_strings_and_escapes(self):
        clean = c.sanitize('val a = """line "quoted"\nsecond"""\nval b = "a\\"b" val c = 1\n')
        self.assertIn("val c = 1", clean)
        self.assertNotIn("quoted", clean)


class AcronymTest(unittest.TestCase):
    def test_acronyms_in_capitals_are_found(self):
        for name in ("iOSSDKManager", "HTTPClient", "parseJSON", "UserDTO", "UIState", "userID", "newPP", "URLBuilder",
                     "UTF8Decoder", "apiURL", "XMLNode"):
            self.assertIsNotNone(c.acronym_problem(name), name)

    def test_ordinary_camel_case_passes(self):
        for name in ("IosSdkManager", "HttpClient", "parseJson", "UserDto", "UiState", "userId", "newPausepoint", "UrlBuilder",
                     "Utf8Decoder", "API_URL", "MAX_COUNT", "x", "Id", "App", "Mp4File", "_unused"):
            self.assertIsNone(c.acronym_problem(name), name)

    def test_a_one_letter_word_before_a_word_is_not_an_acronym(self):
        for name in ("parsesAUriAndABareId", "selectedXOffset", "startsAWord", "aRepoWithoutAMainBuildHasNone", "MPoem"):
            self.assertIsNone(c.acronym_problem(name), name)

    def test_the_suggestion_writes_the_acronym_as_a_word(self):
        self.assertEqual("userId", c.lower_acronyms("userID"))
        self.assertEqual("newPp", c.lower_acronyms("newPP"))
        self.assertEqual("HttpClient", c.lower_acronyms("HTTPClient"))
        self.assertEqual("parseJson", c.lower_acronyms("parseJSON"))
        self.assertEqual("UiState", c.lower_acronyms("UIState"))


class WiringTest(unittest.TestCase):
    def test_plain_bindings_are_wiring(self):
        for statement in (
            "single { Repository(get(), androidContext()) }",
            "single<Api> { KtorApi(client = get(), dao = get<AppDatabase>().dao()) }",
            "singleOf(::Repository)",
            "singleOf(::Impl) { bind<Interface>() }",
            "viewModelOf(::HomeViewModel)",
            "viewModel { (id: String, name: String?) -> DetailViewModel(id, name, get(), get(named(KoinQualifier.TOKEN))) }",
            "factory<CoroutineDispatcher>(KoinQualifier.Dispatcher.io) { Dispatchers.IO }",
            "single { HttpClientFactory.create() }",
            "single { PickViewModel(forced = params.getOrNull(), repository = get()) }",
            "single { Foo(\n    a = get(),\n    b = get(),\n)\n}",
            "single { Foo() } bind Bar::class",
        ):
            self.assertEqual([], c.wiring_problems(statement), statement)

    def test_each_kind_of_configuration_is_found(self):
        for statement in (
            'single { Foo("name") }',
            "single { Foo(30_000) }",
            "single { Foo(10L * 1024) }",
            "single { HttpClient(OkHttp) { install(Logging) } }",
            "single { OkHttpClient.Builder().cache(c).build() }",
            "single { Room.databaseBuilder(androidContext(), Db::class.java, name).build() }",
            "single { CoroutineScope(SupervisorJob() + Dispatchers.Main) }",
            "single { if (debug) A() else B() }",
            "single { File(androidContext().cacheDir, dir) }",
            "single { createDatabase(Factory(context).create()) }",
            "single { val x = 1; Foo(x) }",
        ):
            self.assertNotEqual([], c.wiring_problems(statement), statement)

    def test_something_that_is_not_a_binding_is_found(self):
        self.assertNotEqual([], c.wiring_problems("println(1)"))
        self.assertNotEqual([], c.wiring_problems("val x = 1"))


PREVIEW = "package a\n@Preview\n@Composable\nprivate fun Preview() { AppTheme { Page() } }\n"


class PreviewRulesTest(unittest.TestCase):
    def test_a_good_preview_passes_in_a_block_and_in_an_expression_body(self):
        self.assertEqual([], rules({**GOOD, "app/src/main/java/a/P.kt": PREVIEW}))
        self.assertEqual([], rules({**GOOD, "app/src/main/java/a/P.kt":
            "package a\n@Preview\n@Composable\nprivate fun PreviewEmpty() =\n    AppTheme { Page() }\n"}))

    def test_the_name_and_private_are_checked(self):
        for code in ("fun Preview() { AppTheme {} }", "private fun NavBarPreview() { AppTheme {} }", "private fun previewIt() { AppTheme {} }"):
            self.assertIn("preview-naming", rules({**GOOD, "app/src/main/java/a/P.kt": f"package a\n@Preview\n@Composable\n{code}\n"}), code)

    def test_a_screenshot_is_named_x_screenshot(self):
        ok = "package a.screenshot\n@Preview\n@Composable\nprivate fun NotesPageScreenshot() { AppTheme {} }\n"
        self.assertEqual([], rules({**GOOD, "app/src/debug/java/a/screenshot/NotesPage.kt": ok}))
        self.assertIn("preview-naming", rules({**GOOD, "app/src/debug/java/a/screenshot/NotesPage.kt": ok.replace("NotesPageScreenshot", "Preview")}))

    def test_a_preview_without_app_theme_fails_and_can_be_suppressed(self):
        bad = "package a\n@Preview\n@Composable\nprivate fun Preview() { Page() }\n"
        self.assertIn("preview-app-theme", rules({**GOOD, "app/src/main/java/a/P.kt": bad}))
        self.assertEqual([], rules({**GOOD, "app/src/main/java/a/P.kt": bad.replace("@Preview", '// lint:ignore preview-app-theme: a bare preview\n@Preview')}))

    def test_a_private_helper_that_wraps_app_theme_counts_for_the_previews_that_call_it(self):
        helper = "package a\n@Composable\nprivate fun PreviewContent(state: S) {\n    AppTheme { Page(state) }\n}\n"
        preview = "@Preview\n@Composable\nprivate fun Preview() {\n    PreviewContent(S())\n}\n"
        self.assertEqual([], rules({**GOOD, "app/src/main/java/a/P.kt": helper + preview + preview.replace("Preview()", "PreviewEmpty()")}))

    def test_a_helper_that_does_not_count_leaves_the_preview_flagged(self):
        preview = "@Preview\n@Composable\nprivate fun Preview() {\n    PreviewContent(S())\n}\n"
        for helper in ("package a\n@Composable\nprivate fun PreviewContent(state: S) {\n    Page(state)\n}\n",  # no AppTheme
                       "package a\n@Composable\nfun PreviewContent(state: S) {\n    AppTheme { Page(state) }\n}\n",  # not private
                       "package a\n@Composable\nprivate fun Other(state: S) {\n    AppTheme { Page(state) }\n}\n"):  # not called
            self.assertIn("preview-app-theme", rules({**GOOD, "app/src/main/java/a/P.kt": helper + preview}), helper)
        # a helper in another file does not count: one level, in the same file
        self.assertIn("preview-app-theme", rules({**GOOD, "app/src/main/java/a/H.kt":
            "package a\n@Composable\nprivate fun PreviewContent(state: S) {\n    AppTheme { Page(state) }\n}\n",
            "app/src/main/java/a/P.kt": "package a\n" + preview}))

    def test_a_helper_does_not_count_in_the_screenshot_package(self):
        # A screenshot stands alone: a top-level helper there fails the `screenshots` job, so the check does not accept one
        code = ("package a.screenshot\n@Composable\nprivate fun Content(state: S) {\n    AppTheme { Page(state) }\n}\n"
                "@Preview\n@Composable\nprivate fun NotesPageScreenshot() {\n    Content(S())\n}\n")
        self.assertIn("preview-app-theme", rules({**GOOD, "app/src/debug/java/a/screenshot/NotesPage.kt": code}))

    def test_a_preview_is_not_a_helper_for_another_preview(self):
        files = {**GOOD, "app/src/main/java/a/P.kt":
            "package a\n@Preview\n@Composable\nprivate fun Preview() { AppTheme { Page() } }\n"
            "@Preview\n@Composable\nprivate fun PreviewEmpty() { Preview() }\n"}
        self.assertIn("preview-app-theme", rules(files))

    def test_material_theme_fails(self):
        self.assertIn("no-material-theme", rules({**GOOD, "app/src/main/java/a/T.kt": "package a\nval c = MaterialTheme.colorScheme.primary\n"}))

    def test_one_file_is_checked_without_the_rules_of_the_whole_app(self):
        with app({"app/src/main/java/a/P.kt": "package a\n@Preview\n@Composable\nprivate fun Preview() { Page() }\n"}) as folder:
            found = c.check(folder, only=Path(folder) / "app/src/main/java/a/P.kt", structure=False)
        self.assertEqual(["preview-app-theme"], [v.rule for v in found], "no koin-required for one file")

    def test_the_hook_reads_the_file_of_an_edit_and_nothing_else(self):
        self.assertEqual("/a/B.kt", c.edited_kotlin_file({"tool_name": "Edit", "tool_input": {"file_path": "/a/B.kt"}}))
        self.assertIsNone(c.edited_kotlin_file({"tool_name": "Read", "tool_input": {"file_path": "/a/B.kt"}}))
        self.assertIsNone(c.edited_kotlin_file({"tool_name": "Edit", "tool_input": {"file_path": "/a/B.md"}}))


class CheckTest(unittest.TestCase):
    def test_a_good_app_passes(self):
        self.assertEqual([], rules(GOOD))

    def test_android_view_model_fails_even_in_tests(self):
        self.assertIn("no-android-view-model", rules({**GOOD, "app/src/main/java/a/Vm.kt":
            "package a\nimport androidx.lifecycle.AndroidViewModel\nclass Vm(app: Application) : AndroidViewModel(app)\n"}))
        self.assertIn("no-android-view-model", rules({**GOOD, "app/src/test/java/a/VmTest.kt": "class T : AndroidViewModel(x)\n"}))

    def test_the_word_in_a_comment_or_string_is_not_android_view_model(self):
        self.assertEqual([], rules({**GOOD, "app/src/main/java/a/Vm.kt":
            'package a\n/** Not an AndroidViewModel. */\n// AndroidViewModel is banned\nval s = "AndroidViewModel"\n'}))

    def test_the_plain_androidx_view_model_fails(self):
        for code in ("import androidx.lifecycle.viewmodel.compose.viewModel\n",
                     "import androidx.lifecycle.viewmodel.compose.*\n",
                     "import androidx.activity.viewModels\n",
                     "val vm = ViewModelProvider(this)[XViewModel::class.java]\n",
                     "class A { val vm: XViewModel by viewModels() }\n",
                     "val vm = hiltViewModel<XViewModel>()\n"):
            self.assertIn("koin-view-model", rules({**GOOD, "app/src/main/java/a/XPage.kt": "package a\n" + code}), code)
        self.assertIn("koin-view-model", rules({**GOOD, "app/src/test/java/a/XTest.kt":
            "package a\nimport androidx.lifecycle.viewmodel.compose.viewModel\n"}))

    def test_the_jetbrains_preview_import_fails(self):
        for code in ("import org.jetbrains.compose.ui.tooling.preview.Preview\n",
                     "import org.jetbrains.compose.ui.tooling.preview.*\n"):
            self.assertIn("preview-import", rules({**GOOD, "app/src/main/java/a/XPageContent.kt": "package a\n" + code}), code)
        self.assertIn("preview-import", rules({**GOOD, "app/src/test/java/a/XTest.kt":
            "package a\nimport org.jetbrains.compose.ui.tooling.preview.Preview\n"}))

    def test_the_androidx_preview_import_and_a_mention_pass(self):
        self.assertNotIn("preview-import", rules({**GOOD, "app/src/main/java/a/XPageContent.kt":
            "package a\nimport androidx.compose.ui.tooling.preview.Preview\n"
            "// import org.jetbrains.compose.ui.tooling.preview.Preview is deprecated\n"}))

    def test_koin_view_model_and_a_helper_named_view_model_pass(self):
        self.assertEqual([], rules({**GOOD, "app/src/main/java/a/XPage.kt":
            "package a\nimport org.koin.compose.viewmodel.koinViewModel\nfun f() { val vm = koinViewModel<XViewModel>() }\n",
            "app/src/test/java/a/XTest.kt": "package a\nprivate fun viewModel() = XViewModel()\nval a = viewModel()\n"}))

    def test_an_app_without_koin_or_koin_modules_fails(self):
        self.assertEqual(["koin-required"], rules({"gradle/libs.versions.toml": CATALOG, "app/src/main/java/a/A.kt": "package a\nclass A\n"}))
        self.assertEqual(["koin-required"], rules({"gradle/libs.versions.toml": CATALOG, "app/src/main/java/a/A.kt": "package a\nimport org.koin.dsl.module\nclass A\n"}))

    def test_koin_modules_file_holds_only_the_object(self):
        path = "app/src/main/java/com/example/app/di/KoinModules.kt"
        for extra in ('const val TOKEN = "t"\n', "fun helper() = 1\n", "private val x = 1\n", "class Other\n",
                      "object KoinQualifier { const val A = \"a\" }\n"):
            self.assertIn("koin-modules-file", rules({**GOOD, path: KOIN_MODULES + extra}), extra)

    def test_koin_modules_has_the_right_name_and_package(self):
        path = "app/src/main/java/com/example/app/di/KoinModules.kt"
        self.assertIn("koin-modules-file", rules({**GOOD, path: KOIN_MODULES.replace("package com.example.app.di", "package com.example.app")}))
        self.assertIn("koin-modules-file", rules({**GOOD, path: KOIN_MODULES.replace("object KoinModules", "object KoinModule")}))
        self.assertIn("koin-modules-file", rules({**GOOD, "app/src/main/java/com/example/app/di/Other.kt":
            "package com.example.app.di\nobject KoinModules\n"}))

    def test_koin_qualifier_holds_only_the_object(self):
        qualifier = "app/src/main/java/com/example/app/di/KoinQualifier.kt"
        good = "package com.example.app.di\n\nobject KoinQualifier {\n    const val TOKEN = \"token\"\n}\n"
        self.assertEqual([], rules({**GOOD, qualifier: good}))
        self.assertIn("koin-modules-file", rules({**GOOD, qualifier: good + "const val X = \"x\"\n"}))
        self.assertIn("koin-modules-file", rules({**GOOD, qualifier: good.replace("KoinQualifier", "KoinQualifiers")}))

    def test_a_module_at_the_top_level_or_outside_di_fails(self):
        self.assertIn("module-in-object", rules({**GOOD, "app/src/main/java/com/example/app/di/AppModule.kt":
            "package com.example.app.di\nval appModule = module {\n    singleOf(::A)\n}\n"}))
        self.assertIn("module-in-object", rules({**GOOD, "app/src/main/java/com/example/app/Other.kt":
            "package com.example.app\nobject Other {\n    val m = module { singleOf(::A) }\n}\n"}))

    def test_a_feature_object_in_di_is_a_module_in_an_object(self):
        self.assertEqual([], rules({**GOOD, "app/src/main/java/com/example/app/di/AndroidModule.kt":
            "package com.example.app.di\nobject AndroidModule {\n    fun bindings(context: Context) = module {\n"
            "        single<Store> { DataStore(context) }\n    }\n}\n"}))

    def test_configuration_in_a_module_fails_with_the_line(self):
        path = "app/src/main/java/com/example/app/di/KoinModules.kt"
        bad = KOIN_MODULES.replace("singleOf(::Other)", 'single { Client("https://x") }')
        found = messages({**GOOD, path: bad})
        self.assertTrue(any("koin-wiring-only" in m and ":8 " in m for m in found), found)

    def test_a_string_qualifier_fails(self):
        self.assertIn("koin-qualifier", rules({**GOOD, "app/src/main/java/com/example/app/di/Other.kt":
            'package com.example.app.di\nobject Other {\n    val m = module { single(named("x")) { A() } }\n}\n'}))
        self.assertEqual([], rules({**GOOD, "app/src/main/java/com/example/app/di/KoinQualifier.kt":
            'package com.example.app.di\nobject KoinQualifier {\n    fun name(n: String) = named("Dispatcher.$n")\n}\n'}))

    def test_starting_koin_without_koin_modules_fails(self):
        self.assertIn("koin-start", rules({**GOOD, "app/src/main/java/com/example/app/App.kt":
            "package com.example.app\nclass App { fun f() { startKoin { modules(appModule) } } }\n"}))

    def test_tests_are_not_held_to_the_module_rules(self):
        self.assertEqual([], rules({**GOOD, "app/src/test/java/a/KoinTest.kt":
            'package a\nval testModule = module { single { Foo("x") } }\n'}))

    def test_acronyms_are_found_in_declarations_files_and_parameters(self):
        for text in ("class UserDTO\n", "fun parseJSON() = 1\n", "val userID = 1\n", "fun f(userID: Int) = 1\n",
                     "fun Context.fetchURL() = 1\n", "typealias UIState = Int\n", "object HTTPClient\n"):
            self.assertIn("acronym-naming", rules({**GOOD, "app/src/main/java/a/A.kt": "package a\n" + text}), text)
        self.assertIn("acronym-naming", rules({**GOOD, "app/src/main/java/a/HTTPClient.kt": "package a\nclass Foo\n"}))

    def test_what_the_code_does_not_name_is_not_found(self):
        for text in ("val x = JSONArray()\n", "fun f() = userID\n", "override fun getURL() = 1\n", "val limit = MAX_COUNT\n",
                     'fun `parses a URL`() {}\n', "// lint:ignore acronym-naming: the API names it so\nval userID = 1\n", "// val userID = 1\n",
                     "fun f(dispatcher: CoroutineDispatcher) = Dispatchers.IO\n"):
            self.assertEqual([], rules({**GOOD, "app/src/main/java/a/A.kt": "package a\n" + text}), text)

    def test_build_folders_are_skipped(self):
        self.assertEqual([], rules({**GOOD, "app/build/generated/A.kt": "class UserDTO : AndroidViewModel(x)\n"}))


if __name__ == "__main__":
    unittest.main()


def composable(body, header="@Composable\nfun Page()"):
    return {"app/src/main/kotlin/com/example/app/ui/Page.kt": f"package com.example.app.ui\n\n{header} {{\n{body}\n}}\n"}


class ClockInComposableTest(unittest.TestCase):
    def test_a_clock_read_in_a_composable_is_found(self):
        for read in ["LocalDate.now()", "LocalDateTime.now()", "Clock.System.now()", "System.currentTimeMillis()",
                     "Instant.now()", "Calendar.getInstance()", "Date()", "SystemClock.elapsedRealtime()"]:
            self.assertIn("clock-in-composable", rules(composable(f"    val x = {read}")), read)

    def test_a_clock_read_in_a_lambda_of_a_composable_is_found(self):
        self.assertIn("clock-in-composable", rules(composable("    Button(onClick = { go(LocalDate.now()) })")))
        self.assertIn("clock-in-composable", rules(composable("    LaunchedEffect(Unit) { now = System.currentTimeMillis() }")))

    def test_an_expression_body_is_a_composable_body_too(self):
        files = {"app/src/main/kotlin/com/example/app/ui/Page.kt": "package a\n\n@Composable\nfun Page() = Text(LocalDate.now().toString())\n"}
        self.assertIn("clock-in-composable", rules(files))

    def test_the_line_and_the_rule_are_named(self):
        text = messages(composable("    val a = 1\n    val x = LocalDate.now()"))
        self.assertTrue(any("Page.kt:6 clock-in-composable" in m for m in text), text)

    def test_the_same_read_is_reported_once_even_in_nested_composables(self):
        files = composable("    @Composable fun Inner() { val x = LocalDate.now() }")
        with app(files) as folder:
            found = [v for v in c.check(folder, structure=False) if v.rule == "clock-in-composable"]
        self.assertEqual(1, len(found))

    def test_a_clock_outside_a_composable_is_fine(self):
        files = {
            "app/src/main/kotlin/com/example/app/ui/PageViewModel.kt":
                "package a\n\nclass PageViewModel { val today = LocalDate.now() }\n",
            "app/src/main/kotlin/com/example/app/ui/Page.kt":
                "package a\n\nfun stamp() = System.currentTimeMillis()\n\n@Composable\nfun Page() { Text(\"x\") }\n",
        }
        self.assertNotIn("clock-in-composable", rules(files))

    def test_a_composable_type_of_a_parameter_does_not_make_the_next_function_one(self):
        files = {"app/src/main/kotlin/com/example/app/ui/Page.kt":
                 "package a\n\nfun Host(content: @Composable () -> Unit) {\n}\n\nfun plain() { val x = LocalDate.now() }\n"}
        self.assertNotIn("clock-in-composable", rules(files))

    def test_a_function_without_a_body_does_not_take_the_next_ones(self):
        files = {"app/src/main/kotlin/com/example/app/ui/Page.kt":
                 "package a\n\ninterface Screen {\n    @Composable\n    fun Content()\n}\n\nfun plain() { val x = LocalDate.now() }\n"}
        self.assertNotIn("clock-in-composable", rules(files))

    def test_a_mention_in_a_comment_or_a_string_is_not_a_read(self):
        self.assertNotIn("clock-in-composable", rules(composable('    // LocalDate.now() is read in the ViewModel\n    Text("LocalDate.now()")')))

    IGNORE = "lint:ignore clock-in-composable: a ticking relative time"

    def test_the_ignore_on_the_line_or_the_one_before_allows_it(self):
        self.assertNotIn("clock-in-composable", rules(composable(f"    // {self.IGNORE}\n    val now = System.currentTimeMillis()")))
        self.assertNotIn("clock-in-composable", rules(composable(f"    val now = System.currentTimeMillis() // {self.IGNORE}")))

    def test_the_ignore_above_the_function_covers_every_read_in_it(self):
        header = f"// {self.IGNORE}\n@Composable\nfun Ticker()"
        self.assertNotIn("clock-in-composable", rules(composable(
            "    var now = System.currentTimeMillis()\n    now = System.currentTimeMillis()", header)))
        header = f"// {self.IGNORE}\n@Composable\n@Stable\nfun Ticker()"
        self.assertNotIn("clock-in-composable", rules(composable("    val now = System.currentTimeMillis()", header)))

    def test_an_ignore_after_the_read_or_in_another_function_does_not_cover_it(self):
        self.assertIn("clock-in-composable", rules(composable(f"    val now = System.currentTimeMillis()\n    // {self.IGNORE}\n    val a = 1")))
        other = f"// {self.IGNORE}\n@Composable\nfun Other() {{\n}}\n\n@Composable\nfun Ticker() {{\n    val now = System.currentTimeMillis()\n}}\n"
        self.assertIn("clock-in-composable", rules({"app/src/main/kotlin/com/example/app/ui/Page.kt": "package a\n\n" + other}))

    def test_an_ignore_without_a_reason_or_for_an_unknown_rule_silences_nothing_and_is_found(self):
        for comment in ("// lint:ignore clock-in-composable", "// lint:ignore clock-in-compose: why"):
            found = set(rules(composable(f"    {comment}\n    val now = System.currentTimeMillis()"))) - {"koin-required", "catalog-missing"}
            self.assertEqual({"IGNORE-1", "clock-in-composable"}, found, comment)


    def test_tests_are_not_checked(self):
        files = {"app/src/test/kotlin/com/example/app/ui/PageTest.kt":
                 "package a\n\n@Composable\nfun Page() { val x = LocalDate.now() }\n"}
        self.assertNotIn("clock-in-composable", rules(files))


class UnseededRandomInPreviewTest(unittest.TestCase):
    PREVIEW = "@Preview\n@Composable\nprivate fun PagePreview()"

    def found(self, body):
        return "unseeded-random-in-preview" in rules(composable(body, self.PREVIEW))

    def test_unseeded_randomness_in_a_preview_is_found(self):
        for use in ["Random.nextInt(10)", "Random.Default.nextBoolean()", "Random().nextInt()", "Math.random()",
                    "UUID.randomUUID()", "listOf(1, 2).shuffled()", "list.random()", "(1..6).random()", "SecureRandom()"]:
            self.assertTrue(self.found(f"    val x = {use}"), use)

    def test_a_seeded_random_is_fine(self):
        for use in ["Random(3).nextInt(10)", "listOf(1, 2).shuffled(Random(1))", "list.random(Random(7))", "java.util.Random(5).nextInt()"]:
            self.assertFalse(self.found(f"    val x = {use}"), use)

    def test_the_annotations_in_any_order_and_with_arguments_make_a_preview(self):
        for header in ['@Composable\n@Preview(name = "x", widthDp = 100)\nfun P()', "@Preview\n@Composable\ninternal fun P()",
                       "@PreviewLightDark\n@Composable\nfun P()"]:
            self.assertIn("unseeded-random-in-preview", rules(composable("    val x = Random.nextInt()", header)), header)

    def test_randomness_in_a_function_that_is_not_a_preview_is_fine(self):
        self.assertNotIn("unseeded-random-in-preview", rules(composable("    val x = Random.nextInt()")))
        self.assertNotIn("unseeded-random-in-preview", rules({"app/src/main/kotlin/a/Game.kt":
                                                               "package a\n\nclass Game { val x = Random.nextInt() }\n"}))

    def test_the_ignore_allows_it(self):
        self.assertFalse(self.found("    // lint:ignore unseeded-random-in-preview: the point of this one\n    val x = Random.nextInt()"))
