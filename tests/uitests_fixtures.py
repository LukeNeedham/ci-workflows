"""A small app with UI tests, written the way docs/ui-tests.md says (the DSL of common-uitest/src/androidTest/.../sample/), for the tests of the UIT rules:
`GOOD` has no violation of any UIT rule, and each test changes one file of it."""

import json
import tempfile
from pathlib import Path

import _paths  # noqa: F401
from checks import conventions

MAIN = "app/src/main/kotlin/com/x/ui/"
TESTS = "app/src/androidTest/kotlin/com/x/uitest/"
FLOW = TESTS + "flows/HomeFlowTest.kt"
ROUTINES = TESTS + "routines/HomeFlowRoutines.kt"
TAGS = MAIN + "HomePageTags.kt"
CONTENT = MAIN + "HomePageContent.kt"
ITEMS = "app/src/androidTest/kotlin/com/x/ui/HomePageItems.kt"

GOOD = {
    TAGS: '''
        package com.x.ui

        import com.lukeneedham.common.uitag.TagGroup

        object HomePageTags : TagGroup() {
            val list by tag("Fruit list")
            val fruit by tag { name -> "$name row" }
            val search by tag("Search field")
            val banner by tag("Connection banner")
        }
    ''',
    MAIN + "HomePage.kt": '''
        package com.x.ui

        @Composable
        fun HomePage() {
            HomePageContent()
        }
    ''',
    CONTENT: '''
        package com.x.ui

        import com.lukeneedham.common.uitag.testTag

        @Composable
        internal fun HomePageContent() {
            LazyColumn(Modifier.testTag(HomePageTags.list)) { }
            TextField(Modifier.testTag(HomePageTags.search))
            Banner(Modifier.testTag(HomePageTags.banner))
            Row(Modifier.testTag(HomePageTags.fruit("a")))
        }

        @Preview
        @Composable
        private fun Preview() {
            AppTheme { HomePageContent() }
        }
    ''',
    ITEMS: '''
        package com.x.ui

        object HomePageItems {
            val appleRow = HomePageTags.fruit("apple", label = "Apple")
            val mangoRow = HomePageTags.fruit("mango", label = "Mango")
        }
    ''',
    FLOW: '''
        package com.x.uitest.flows

        import com.lukeneedham.common.uitest.Network
        import com.lukeneedham.common.uitest.UiTestRule
        import com.x.ui.HomePageItems
        import com.x.ui.HomePageTags
        import com.x.uitest.routines.HomeFlowRoutines
        import org.junit.Rule
        import org.junit.Test

        class HomeFlowTest {
            @get:Rule
            val ui = UiTestRule(MainActivity::class)

            @Test
            fun searchTheList() = ui.scenario {
                demo("Search the list") {
                    see(HomePageTags.list)
                    typeText(HomePageTags.search, "an")
                    see(HomePageItems.mangoRow)
                    perform(HomeFlowRoutines.clearSearch)
                    see(HomePageTags.list)
                }
                note("Done searching")
            }

            @Test
            fun showTheBannerWhenOffline() = ui.scenario {
                system.network(Network.Offline)
                demo("Offline banner") {
                    tap(HomePageItems.appleRow)
                    goBack()
                    see(HomePageTags.banner)
                }
                system.network(Network.Online)
                seeNot(HomePageTags.banner)
            }

            @Test
            fun swipeWithoutADemo() = ui.scenario {
                swipe(HomePageTags.list, SwipeDirection.Up, timeout = 20.seconds)
                see(HomePageTags.list)
            }
        }
    ''',
    ROUTINES: '''
        package com.x.uitest.routines

        import com.lukeneedham.common.uitest.Routine
        import com.x.ui.HomePageTags

        object HomeFlowRoutines {
            val clearSearch = Routine {
                clearText(HomePageTags.search)
                see(HomePageTags.list)
            }
        }
    ''',
    "PRs/feature/home/pr.json": json.dumps({
        "type": "llm", "session": "https://claude.ai/code/session_abc", "description": "d", "testing": ["a"],
        "demos": ["com.x.uitest.flows.HomeFlowTest#searchTheList", "com.x.uitest.flows.HomeFlowTest#showTheBannerWhenOffline"],
    }),
}


def dedent(text):
    import textwrap
    return textwrap.dedent(text).lstrip("\n")


def write(folder, files):
    for name, text in files.items():
        path = Path(folder) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dedent(text))


def found(files, only=None, changed_files=None):
    """The violations of the UIT rules in the app made of [files] (path -> text), as (rule, path, line, severity)."""
    with tempfile.TemporaryDirectory() as folder:
        write(folder, files)
        only_path = str(Path(folder) / only) if only else None
        return [(v.rule, Path(v.path).as_posix(), v.line, v.severity, v.message)
                for v in conventions.check(folder, only=only_path, changed_files=changed_files) if v.rule.startswith(("UIT", "IGNORE"))]


def rules_of(files, **kwargs):
    return sorted({v[0] for v in found(files, **kwargs)})


def changed(**edits):
    """GOOD with the files of [edits] replaced; a name is the file in the order TAGS, FLOW, ROUTINES, CONTENT."""
    return {**GOOD, **edits}


def replace(path, old, new, files=None):
    """[files] (GOOD) with [new] where [old] was in the file at [path]."""
    files = dict(GOOD if files is None else files)
    text = dedent(files[path])
    assert old in text, (old, text)
    return {**files, path: text.replace(old, new, 1)}
