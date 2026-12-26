package com.lukeneedham.common.uitest.sample

import com.lukeneedham.common.uitest.Network
import com.lukeneedham.common.uitest.SwipeDirection
import com.lukeneedham.common.uitest.UiTestRule
import org.junit.Rule
import org.junit.Test

/** The self-test of the pipeline (library_ui_tests.yml): the sample app, driven only through the DSL, with demos that the stitcher cuts out. */
class SampleFlowTest {
    @get:Rule
    val ui = UiTestRule(SampleActivity::class)

    @Test
    fun favouriteAFruitAndFindItAgain() = ui.scenario {
        demo("Favourite a fruit") {
            see(SampleListPageTags.list)
            tap(SampleListPageItems.cherryRow)
            see(SampleDetailPageTags.title, text = "Cherry")
            tap(SampleDetailPageTags.favouriteButton)
            see(SampleDetailPageTags.favouriteButton, text = "Remove from favourites")
        }
        goBack()
        demo("Search the list") {
            see(SampleListPageTags.favouritesCount, text = "Favourites: 1")
            typeText(SampleListPageTags.search, "an")
            see(SampleListPageItems.mangoRow)
            clearText(SampleListPageTags.search)
            scrollTo(SampleListPageItems.nectarineRow, inside = SampleListPageTags.list)
            see(SampleListPageItems.nectarineRow)
        }
    }

    @Test
    fun showTheBannerWhenOffline() = ui.scenario {
        system.network(Network.Offline)
        demo("Offline banner") {
            see(SampleListPageTags.connection)
            tap(SampleListPageItems.appleRow)
            see(SampleDetailPageTags.title, text = "Apple")
            goBack()
            see(SampleListPageTags.connection)
        }
        system.network(Network.Online)
        seeNot(SampleListPageTags.connection)
    }

    @Test
    fun swipeTheListWithoutADemo() = ui.scenario {
        swipe(SampleListPageTags.list, SwipeDirection.Up)
        see(SampleListPageTags.list)
    }
}
