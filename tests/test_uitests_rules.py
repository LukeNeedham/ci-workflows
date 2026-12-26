import unittest

import _paths  # noqa: F401
from uitests_fixtures import CONTENT, FLOW, GOOD, ITEMS, MAIN, ROUTINES, TAGS, TESTS, found, replace, rules_of

FLOW_BODY = "        swipe(HomePageTags.list, SwipeDirection.Up, timeout = 20.seconds)\n"


def solo(files, **kwargs):
    """The UIT rules broken in [files] without the pr.json (its demos name tests that a mutation may rename)."""
    return rules_of({p: t for p, t in files.items() if not p.startswith("PRs/")}, **kwargs)


def in_flow(new, old=FLOW_BODY):
    return replace(FLOW, old, new)


def in_scenario(*lines):
    return in_flow("".join(f"        {line}\n" for line in lines) + FLOW_BODY)


class Names(unittest.TestCase):
    def test_a_flow_test_is_named_x_flow_test_in_its_own_file_and_package(self):
        self.assertEqual({"UIT-1"}, set(solo(replace(FLOW, "class HomeFlowTest", "class HomeTests"))))
        self.assertEqual(["UIT-1"], solo(replace(FLOW, "package com.x.uitest.flows", "package com.x.uitest")))
        self.assertEqual(["UIT-1"], solo(replace(FLOW, "class HomeFlowTest {", "class Helper\n\nclass HomeFlowTest {")))

    def test_routines_are_in_an_x_flow_routines_object_in_the_routines_package(self):
        self.assertEqual(["UIT-1", "UIT-16"], solo(replace(ROUTINES, "object HomeFlowRoutines", "object HomeRoutines")))
        self.assertEqual(["UIT-1"], solo(replace(ROUTINES, "package com.x.uitest.routines", "package com.x.routines")))

    def test_tags_are_x_page_tags_or_x_sheet_tags_in_their_own_file(self):
        self.assertIn("UIT-1", solo(replace(TAGS, "object HomePageTags", "object HomeTags")))
        self.assertEqual(["UIT-1"], solo(replace(TAGS, "object HomePageTags", "class Extra\n\nobject HomePageTags")))

    def test_method_names_are_unique_and_short_and_do_not_start_with_test(self):
        second = "package com.x.uitest.flows\n\nclass OtherFlowTest {\n    @get:Rule\n    val ui = UiTestRule(A::class)\n\n    @Test\n    fun searchTheList() = ui.scenario {\n        see(HomePageTags.list)\n    }\n}\n"
        files = {**GOOD, TESTS + "flows/OtherFlowTest.kt": second}
        self.assertEqual(["UIT-19"], rules_of(files))
        self.assertEqual(["UIT-19"], solo(replace(FLOW, "fun swipeWithoutADemo", "fun " + "a" * 61)))
        self.assertEqual(["UIT-5"], solo(replace(FLOW, "fun swipeWithoutADemo", "fun testSwipe")))


class Length(unittest.TestCase):
    def test_a_test_of_26_lines_is_too_long(self):
        self.assertEqual(["UIT-2"], solo(in_scenario(*["see(HomePageTags.list)"] * 25)))

    def test_a_test_of_25_lines_is_fine(self):
        self.assertEqual([], solo(in_scenario(*["see(HomePageTags.list)"] * 22)))

    def test_a_scenario_of_31_actions_is_too_many(self):
        self.assertEqual(["UIT-2"], solo(in_flow("        " + "see(HomePageTags.list); " * 30 + "\n" + FLOW_BODY)))
        self.assertEqual([], solo(in_flow("        " + "see(HomePageTags.list); " * 28 + "\n" + FLOW_BODY)))

    def test_a_demo_of_11_actions_is_too_many(self):
        old = "            tap(HomePageItems.appleRow)\n"
        self.assertEqual(["UIT-2"], solo(replace(FLOW, old, "            " + "tap(HomePageTags.list); " * 10 + "\n")))
        self.assertEqual([], solo(replace(FLOW, old, "            " + "tap(HomePageTags.list); " * 6 + "\n")))

    def test_a_demo_ends_with_a_see(self):
        files = replace(FLOW, "            goBack()\n            see(HomePageTags.banner)\n", "            see(HomePageTags.banner)\n            goBack()\n")
        self.assertEqual(["UIT-2"], solo(files))

    def test_a_demo_that_ends_with_see_not_is_fine(self):
        self.assertEqual([], solo(replace(FLOW, "            goBack()\n            see(HomePageTags.banner)\n", "            goBack()\n            seeNot(HomePageTags.banner)\n")))

    def test_a_demo_changes_something_besides_its_last_see(self):
        files = replace(FLOW, "            tap(HomePageItems.appleRow)\n            goBack()\n", "            see(HomePageTags.list)\n")
        self.assertEqual(["UIT-12"], solo(files))


class RawApis(unittest.TestCase):
    def test_no_raw_compose_espresso_or_uiautomator_import(self):
        for name in ("androidx.compose.ui.test.onNodeWithTag", "androidx.test.espresso.Espresso", "androidx.test.uiautomator.UiDevice"):
            self.assertEqual(["UIT-3"], solo(replace(FLOW, "import org.junit.Rule", f"import {name}\nimport org.junit.Rule")), name)

    def test_no_waiting_and_no_coroutine_runs(self):
        for line in ("Thread.sleep(100)", "delay(100)", "runBlocking { }", "runTest { }"):
            self.assertEqual(["UIT-3"], solo(in_scenario(line)), line)

    def test_no_control_flow_in_a_scenario(self):
        for line in ("if (true) { tap(HomePageTags.list) }", "for (i in 1..3) { tap(HomePageTags.list) }", "while (true) { }",
                     "repeat(3) { tap(HomePageTags.list) }", "when (1) { 1 -> see(HomePageTags.list) }"):
            self.assertEqual(["UIT-3"], solo(in_scenario(line)), line)

    def test_a_word_in_a_string_or_a_comment_is_not_control_flow(self):
        self.assertEqual([], solo(in_scenario('note("Do this if it is there")', "// for each fruit, repeat")))

    def test_no_raw_shell_or_ui_device(self):
        self.assertEqual(["UIT-3"], solo(in_scenario("UiDevice.getInstance(x)")))

    def test_control_flow_in_a_routine_is_found_too(self):
        self.assertEqual(["UIT-3"], solo(replace(ROUTINES, "see(HomePageTags.list)", "if (true) { see(HomePageTags.list) }")))


class Junit(unittest.TestCase):
    def test_no_junit_tricks(self):
        for old, new in (("    @Test\n    fun swipe", "    @Ignore\n    @Test\n    fun swipe"), ("    @Test\n    fun swipe", "    @Test(expected = Foo::class)\n    fun swipe"),
                         ("    @Test\n    fun swipe", "    @Before\n    fun prepare() { }\n\n    @Test\n    fun swipe"),
                         ("    @Test\n    fun swipe", "    @BeforeClass\n    fun prepare() { }\n\n    @Test\n    fun swipe"),
                         ("    @Test\n    fun swipe", "    @FixMethodOrder\n    @Test\n    fun swipe")):
            self.assertIn("UIT-9", solo(replace(FLOW, old, new)), new)
        self.assertEqual(["UIT-9"], sorted(set(solo(in_scenario("assumeTrue(true)")))))

    def test_a_clean_flow_test_has_none(self):
        self.assertNotIn("UIT-9", rules_of(GOOD))


class Threads(unittest.TestCase):
    def test_a_timeout_is_at_most_30_seconds(self):
        for text in ("45.seconds", "1.minutes", "31.seconds", "30001.milliseconds"):
            self.assertEqual(["UIT-10"], solo(in_flow(f"        tap(HomePageTags.list, timeout = {text})\n")), text)
        for text in ("30.seconds", "500.milliseconds"):
            self.assertEqual([], solo(in_flow(f"        tap(HomePageTags.list, timeout = {text})\n")), text)

    def test_no_threads(self):
        for line in ("Thread { }.start()", "thread { }", "launch { }", "waitForIdle()"):
            self.assertEqual(["UIT-10"], solo(in_scenario(line)), line)


class Clock(unittest.TestCase):
    def test_no_clock_and_no_randomness_is_a_warning(self):
        for line in ("val t = System.currentTimeMillis()", "val r = Random.nextInt()", "val d = LocalDate.now()", "val u = UUID.randomUUID()"):
            self.assertEqual([("UIT-11", "warning")], sorted({(v[0], v[3]) for v in found(in_scenario(line))}), line)


class OnlyStaticTags(unittest.TestCase):
    def test_a_string_or_a_matcher_is_not_a_tag(self):
        for line in ('tap("search")', 'see("list")', 'onNodeWithTag("x").performClick()', "onNode(hasText(\"x\"))"):
            self.assertEqual(["UIT-13"], solo(in_scenario(line)), line)

    def test_the_text_of_a_see_and_of_typeText_are_strings(self):
        self.assertEqual([], solo(in_scenario('see(HomePageTags.list, text = "Hello")', 'typeText(HomePageTags.search, "an")')))


class External(unittest.TestCase):
    def test_external_tags_need_a_reason(self):
        use = 'tap(ExternalTags.withText("Allow", "Allow button"))'
        self.assertEqual(["UIT-15"], solo(in_scenario(use)))
        ok = in_scenario("// lint:ignore UIT-15: the system permission dialog has no tag", use)
        self.assertEqual([], solo(ok))
        bare = in_scenario("// lint:ignore UIT-15", use)
        self.assertEqual(["IGNORE-1", "UIT-15"], solo(bare))

    def test_the_import_is_not_a_use(self):
        self.assertEqual([], solo(replace(FLOW, "import org.junit.Rule", "import com.lukeneedham.common.uitest.ExternalTags\nimport org.junit.Rule")))


class Ignores(unittest.TestCase):
    def test_a_lint_ignore_above_the_test_covers_its_body(self):
        files = replace(FLOW, "    @Test\n    fun swipeWithoutADemo", "    // lint:ignore UIT-3: a raw wait for the system\n    @Test\n    fun swipeWithoutADemo")
        files = replace(FLOW, FLOW_BODY, FLOW_BODY + "        delay(5)\n", files)
        self.assertEqual([], solo(files))


class Routine(unittest.TestCase):
    def test_a_routine_outside_a_flow_routines_object_fails(self):
        files = replace(FLOW, "class HomeFlowTest {", "class HomeFlowTest {\n    val local = Routine { tap(HomePageTags.list) }\n")
        self.assertIn("UIT-16", solo(files))

    def test_a_routine_has_at_most_8_actions_and_no_demo(self):
        many = "        " + "tap(HomePageTags.list); " * 9 + "\n"
        self.assertEqual(["UIT-16"], solo(replace(ROUTINES, "        clearText(HomePageTags.search)\n", many)))
        self.assertEqual(["UIT-16"], solo(replace(ROUTINES, "        clearText(HomePageTags.search)\n", '        demo("Inner") { tap(HomePageTags.list) }\n')))

    def test_routines_nest_two_deep_at_most(self):
        files = replace(ROUTINES, "    val clearSearch = Routine {", "    val first = Routine { perform(HomeFlowRoutines.second) }\n    val second = Routine { perform(HomeFlowRoutines.third) }\n    val third = Routine { tap(HomePageTags.list) }\n    val clearSearch = Routine {")
        found_rules = {(v[0], v[2]) for v in found({p: t for p, t in files.items() if not p.startswith("PRs/")})}
        self.assertEqual(1, len([r for r in found_rules if r[0] == "UIT-16"]))
        two = replace(ROUTINES, "    val clearSearch = Routine {", "    val first = Routine { perform(HomeFlowRoutines.clearSearch) }\n    val clearSearch = Routine {")
        self.assertEqual([], solo(two))

    def test_a_cycle_of_routines_fails(self):
        files = replace(ROUTINES, "    val clearSearch = Routine {", "            val a = Routine { perform(HomeFlowRoutines.b) }\n    val b = Routine { perform(HomeFlowRoutines.a) }\n    val clearSearch = Routine {")
        self.assertIn("UIT-16", solo(files))

    def test_system_is_not_in_a_routine_or_a_demo(self):
        self.assertEqual(["UIT-22"], solo(replace(ROUTINES, "        clearText(HomePageTags.search)\n", "                system.network(Network.Offline)\n")))
        inside = replace(FLOW, "            goBack()\n            see(HomePageTags.banner)\n", "            system.theme(Theme.Dark)\n            goBack()\n            see(HomePageTags.banner)\n")
        self.assertEqual(["UIT-22"], solo(inside))


class Demos(unittest.TestCase):
    def test_titles_are_not_empty_unique_and_not_nested(self):
        self.assertEqual(["UIT-5"], solo(replace(FLOW, 'demo("Search the list")', 'demo("")')))
        twice = replace(FLOW, 'demo("Offline banner")', 'demo("Search the list")')
        self.assertEqual([], solo(twice))  # another test: fine
        same = in_flow('        demo("Search the list") { tap(HomePageTags.list); see(HomePageTags.list) }\n        demo("Search the list") { tap(HomePageTags.list); see(HomePageTags.list) }\n')
        self.assertEqual(["UIT-5"], solo(same))
        nested = in_flow('        demo("Outer") { demo("Inner") { tap(HomePageTags.list); see(HomePageTags.list) }; see(HomePageTags.list) }\n')
        self.assertIn("UIT-5", solo(nested))

    def test_a_brace_or_a_quote_in_a_string_does_not_confuse_the_blocks(self):
        files = in_flow('        demo("Open } and { it") {\n            note("Tap \\"here\\" { now")\n            tap(HomePageTags.list)\n            see(HomePageTags.list)\n        }\n')
        self.assertEqual(["UIT-17"], sorted(set(solo(files))))  # only the words of the captions, the blocks are read right

    def test_a_raw_string_and_a_comment_with_a_brace(self):
        files = in_flow('        // } demo("x") {\n        /* demo("y") { */\n        note("""Raw { text""")\n')
        self.assertEqual(["UIT-17"], solo(files))  # a raw string is not a plain literal: only its caption rule speaks


class FlowClass(unittest.TestCase):
    def test_a_flow_test_has_one_rule_and_scenarios_only(self):
        self.assertEqual([("UIT-8", "warning")], sorted({(v[0], v[3]) for v in found(replace(FLOW, "    @get:Rule\n    val ui = UiTestRule(MainActivity::class)\n", "    @get:Rule\n    val ui = UiTestRule(MainActivity::class)\n    val extra = 1\n"))}))
        self.assertEqual(["UIT-8"], solo(replace(FLOW, "    @get:Rule\n    val ui = UiTestRule(MainActivity::class)\n\n", "")))
        self.assertEqual(["UIT-8"], solo(replace(FLOW, "fun swipeWithoutADemo() = ui.scenario {\n        swipe(HomePageTags.list, SwipeDirection.Up, timeout = 20.seconds)\n        see(HomePageTags.list)\n    }",
                                                 "fun swipeWithoutADemo() {\n        ui.scenario {\n            swipe(HomePageTags.list, SwipeDirection.Up, timeout = 20.seconds)\n            see(HomePageTags.list)\n        }\n    }")))
        self.assertEqual(["UIT-8"], solo(replace(FLOW, "    @Test\n    fun swipe", "    fun helper() = 1\n\n    @Test\n    fun swipe")))


class Secrets(unittest.TestCase):
    def test_nothing_secret_is_typed(self):
        for text in ("ghp_abcdef", "Bearer abc", "my password", "AbCdEfGhIjKlMnOpQrStUvWxYz123456"):
            self.assertEqual(["UIT-18"], solo(in_scenario(f'typeText(HomePageTags.search, "{text}")')), text)
        self.assertEqual([], solo(in_scenario('typeText(HomePageTags.search, "mango")')))


class Words(unittest.TestCase):
    def test_a_title_is_a_good_caption_of_at_most_60_characters(self):
        for title in ("search the list", "Search the list.", "Search: the list", "A" * 61, "Do it!"):
            self.assertEqual(["UIT-17"], solo(replace(FLOW, 'demo("Search the list")', f'demo("{title}")')), title)
        self.assertEqual([], solo(replace(FLOW, 'demo("Search the list")', f'demo("A{"b" * 59}")')))
        self.assertEqual([], solo(replace(FLOW, 'demo("Search the list")', "demo(\"Search (the) list - it's 2, ok\")")))

    def test_a_note_and_a_label_are_good_literals_or_constants(self):
        self.assertEqual(["UIT-17"], solo(in_scenario('note("done searching")')))
        self.assertEqual(["UIT-17"], solo(in_scenario('note("The " + name)')))
        self.assertEqual([], solo(in_scenario("note(NOTE_TEXT)", "note(Notes.finished)")))
        self.assertEqual(["UIT-17"], solo(replace(ITEMS, 'label = "Apple"', 'label = "apple"')))
        self.assertEqual(["UIT-17"], solo(replace(ITEMS, 'label = "Apple"', "label = name")))
        self.assertEqual([], solo(replace(ITEMS, 'label = "Apple"', "label = APPLE")))

    def test_a_tag_description_is_a_good_caption_too(self):
        self.assertEqual(["UIT-17"], solo(replace(TAGS, 'tag("Fruit list")', 'tag("fruit list")')))
        self.assertEqual(["UIT-17"], solo(replace(TAGS, 'tag("Fruit list")', 'tag("Fruit list.")')))
        self.assertEqual([], solo(replace(TAGS, '"$name row"', '"$name row"')))


class Tags(unittest.TestCase):
    def test_tags_extend_tag_group(self):
        self.assertEqual(["UIT-4"], solo(replace(TAGS, "object HomePageTags : TagGroup()", "object HomePageTags")))

    def test_tags_have_a_page_or_a_sheet_in_their_package(self):
        self.assertEqual(["UIT-1", "UIT-4"], solo(replace(MAIN + "HomePage.kt", "fun HomePage()", "fun HomePager()")))  # its items have no page either
        sheet = {**GOOD, MAIN + "PickSheetTags.kt": "package com.x.ui\n\nimport com.lukeneedham.common.uitag.TagGroup\n\nobject PickSheetTags : TagGroup() {\n    val row by tag(\"Pick row\")\n}\n"}
        self.assertEqual(["UIT-14", "UIT-4"], solo(sheet))

    def test_tag_object_names_are_unique(self):
        other = {**GOOD, "app/src/main/kotlin/com/x/other/HomePageTags.kt": "package com.x.other\n\nimport com.lukeneedham.common.uitag.TagGroup\n\nobject HomePageTags : TagGroup() {\n    val row by tag(\"Row\")\n}\n"}
        self.assertIn("UIT-4", solo(other))

    def test_a_test_tag_with_a_string_fails_when_the_app_has_ui_tests(self):
        files = replace(CONTENT, "Modifier.testTag(HomePageTags.list)", 'Modifier.testTag("list")')
        self.assertEqual(["UIT-14", "UIT-4"], solo(files))

    def test_test_tag_outside_a_content_file_is_a_warning(self):
        files = {**GOOD, MAIN + "Banner.kt": "package com.x.ui\n\nimport com.lukeneedham.common.uitag.testTag\n\n@Composable\ninternal fun Banner(m: Modifier) {\n    Box(m.testTag(HomePageTags.banner))\n}\n"}
        self.assertEqual([("UIT-4b", "warning")], sorted({(v[0], v[3]) for v in found(files)}))

    def test_descriptions_are_not_empty_unique_and_short(self):
        self.assertEqual(["UIT-6"], solo(replace(TAGS, 'tag("Fruit list")', 'tag("")')))
        self.assertEqual(["UIT-6"], solo(replace(TAGS, 'tag("Search field")', 'tag("Fruit list")')))
        self.assertEqual(["UIT-17", "UIT-6"], solo(replace(TAGS, 'tag("Fruit list")', 'tag("A' + "b" * 40 + '")')))

    def test_a_tag_nobody_uses_is_a_warning(self):
        files = replace(TAGS, '    val banner by', '    val unused by tag("Unused thing")\n    val banner by')
        self.assertEqual([("UIT-14", "warning")], sorted({(v[0], v[3]) for v in found(files)}))

    def test_a_page_uses_only_its_own_tags(self):
        other = {"app/src/main/kotlin/com/x/ui/SettingsPage.kt": "package com.x.ui\n\n@Composable\nfun SettingsPage() {\n}\n",
                 "app/src/main/kotlin/com/x/ui/SettingsPageTags.kt": "package com.x.ui\n\nimport com.lukeneedham.common.uitag.TagGroup\n\nobject SettingsPageTags : TagGroup() {\n    val row by tag(\"Row\")\n}\n"}
        files = replace(CONTENT, "Banner(Modifier", "Banner(Modifier.testTag(SettingsPageTags.row)); Banner(Modifier", {**GOOD, **other})
        self.assertEqual([("UIT-14", "warning")], sorted({(v[0], v[3]) for v in found(files)}))


class Items(unittest.TestCase):
    def test_an_items_object_is_plain_in_its_own_file_with_a_page_in_the_app(self):
        self.assertEqual(["UIT-1"], solo(replace(ITEMS, "object HomePageItems", "object HomePageItems : Base()")))
        self.assertEqual(["UIT-1"], solo(replace(ITEMS, "object HomePageItems {", "class Extra\n\nobject HomePageItems {")))
        self.assertEqual(["UIT-1"], solo({**{p: t for p, t in GOOD.items() if p != ITEMS}, "app/src/androidTest/kotlin/com/x/ui/GonePageItems.kt": "package com.x.ui\n\nobject GonePageItems\n"}))

    def test_a_test_acts_on_members_of_tags_or_items_only(self):
        self.assertEqual(["UIT-13"], solo(in_scenario("val row = HomePageItems.appleRow", "tap(row)")))
        self.assertEqual(["UIT-13", "UIT-23"], solo(in_scenario('tap(HomePageTags.fruit("z", "Zed"))')))

    def test_a_dynamic_tag_is_called_only_for_an_item_of_the_instrumented_set(self):
        self.assertIn("UIT-23", solo(in_scenario('val row = HomePageTags.fruit("z", "Zed")')))
        self.assertIn("UIT-23", solo(replace(ROUTINES, "clearText(HomePageTags.search)", 'tap(HomePageTags.fruit("z", "Zed"))')))
        self.assertEqual(["UIT-23"], solo(replace(ITEMS, "val mangoRow = HomePageTags.fruit(\"mango\", label = \"Mango\")", "val mangoRow = HomePageTags.fruit(\"apple\", label = \"Mango\")")))
        self.assertEqual(["UIT-23"], solo(replace(ITEMS, "val mangoRow", "fun f() = HomePageTags.fruit(\"x\")\n    val mangoRow")))

    def test_the_code_of_the_app_calls_dynamic_tags_freely(self):
        self.assertEqual([], solo(GOOD))  # HomePageContent calls HomePageTags.fruit("a") for each row

    def test_the_lambda_of_a_dynamic_tag_uses_its_parameter(self):
        files = replace(TAGS, '{ name -> "$name row" }', '{ name -> "Row" }')
        self.assertEqual([("UIT-24", "warning")], sorted({(v[0], v[3]) for v in found(files)}))
        self.assertEqual([], solo(replace(TAGS, '{ name -> "$name row" }', '{ "$it row" }')))
        self.assertEqual(["UIT-24"], solo(replace(TAGS, '{ name -> "$name row" }', '{ "Row" }')))


if __name__ == "__main__":
    unittest.main()
