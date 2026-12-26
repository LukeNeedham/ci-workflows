import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
from checks import conventions
from checks.structure import all_rules
from checks.structure.severity import ERRORS, severity
from checks.structure.uitests import RULES, WARNINGS
from uitests_fixtures import FLOW, GOOD, ROUTINES, TAGS, found, replace, rules_of, write


class GoodApp(unittest.TestCase):
    def test_the_sample_style_app_has_no_violation_of_any_rule(self):
        self.assertEqual([], found(GOOD))

    def test_only_a_file_shows_only_its_violations_but_reads_the_whole_app(self):
        files = replace(TAGS, 'tag("Fruit list")', 'tag("Search field")')
        self.assertEqual(["UIT-6"], rules_of(files, only=TAGS))
        self.assertEqual([], rules_of(files, only=FLOW))
        broken = replace(FLOW, "see(HomePageTags.banner)\n        }", "tap(HomePageTags.banner)\n        }")
        self.assertEqual(["UIT-2"], rules_of(broken, only=FLOW))
        self.assertEqual([], rules_of(broken, only=ROUTINES))


class InertWithoutUiTests(unittest.TestCase):
    def test_an_app_that_has_no_ui_tests_has_no_uit_output_whatever_it_does(self):
        files = {
            "app/src/main/kotlin/com/x/ui/OldCard.kt": 'package com.x.ui\n\n@Composable\ninternal fun Card() {\n    Box(Modifier.testTag("card"))\n}\n',
            "app/src/main/kotlin/com/x/ui/Other.kt": 'package com.x.ui\n\nclass Other { fun f() { Thread.sleep(5); for (i in 1..3) { delay(3) } } }\n',
            "app/src/androidTest/kotlin/com/x/OldTest.kt":
                'package com.x\n\nimport androidx.test.espresso.Espresso\nimport androidx.compose.ui.test.onNodeWithTag\n\n'
                'class OldTest {\n    @Ignore @Before\n    @Test(expected = Foo::class)\n    fun testIt() { Thread.sleep(1); onNodeWithTag("x"); Random.nextInt() }\n}\n',
            "app/src/androidInstrumentedTest/kotlin/com/x/AnotherTest.kt": 'package com.x\n\nclass AnotherTest { @Test fun testThat() { delay(5) } }\nobject FooTags\nobject HelpSteps { val a = Routine { } }\n',
            "PRs/old/pr.json": '{"type": "ci", "description": "d"}',
        }
        self.assertEqual([], found(files))

    def test_the_whole_checker_prints_no_uit_line_for_an_app_without_ui_tests(self):
        with tempfile.TemporaryDirectory() as folder:
            write(folder, {"app/src/main/kotlin/com/x/A.kt": 'package com.x\n\nclass A { fun f() = Modifier.testTag("x") }\n'})
            self.assertEqual([], [v for v in conventions.check(folder) if "UIT" in v.rule])

    def test_literal_test_tags_fail_only_once_the_app_has_ui_tests(self):
        card = "app/src/main/kotlin/com/x/ui/OldCard.kt"
        files = {**GOOD, card: 'package com.x.ui\n\n@Composable\ninternal fun OldCardContent() {\n    Box(Modifier.testTag("card"))\n}\n'}
        self.assertEqual(["UIT-4"], rules_of(files))


class Severity(unittest.TestCase):
    def test_the_ui_test_rules_are_errors_but_the_marked_ones(self):
        self.assertEqual({"UIT-4b", "UIT-8", "UIT-11", "UIT-14", "UIT-21", "UIT-24"}, set(WARNINGS))
        for rule in RULES:
            self.assertEqual("warning" if rule in WARNINGS else "error", severity(rule), rule)
        self.assertTrue(set(RULES) - WARNINGS <= ERRORS)

    def test_every_rule_is_known_to_the_structure_checks(self):
        self.assertTrue(set(RULES) <= set(all_rules()))
        self.assertEqual({f"UIT-{n}" for n in range(1, 25)} | {"UIT-4b"}, set(RULES))


if __name__ == "__main__":
    unittest.main()
