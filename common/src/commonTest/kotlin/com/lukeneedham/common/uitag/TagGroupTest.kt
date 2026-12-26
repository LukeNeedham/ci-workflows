package com.lukeneedham.common.uitag

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertSame

class TagGroupTest {
    private object FlagListPageTags : TagGroup() {
        val favouriteButton by tag("Favourite button")
        val flagCard by tag { name -> "$name flag card" }
    }

    @Test
    fun theValueIsThePageAndThePropertyAndTheDescriptionIsAsGiven() {
        assertEquals("FlagListPage.favouriteButton", FlagListPageTags.favouriteButton.value)
        assertEquals("Favourite button", FlagListPageTags.favouriteButton.description)
    }

    @Test
    fun aTagIsMadeOnce() {
        assertSame(FlagListPageTags.favouriteButton, FlagListPageTags.favouriteButton)
    }

    @Test
    fun aFamilyAddsTheIdToTheValueAndTheLabelToTheDescription() {
        val tag = FlagListPageTags.flagCard("fr", label = "France")
        assertEquals("FlagListPage.flagCard.fr", tag.value)
        assertEquals("France flag card", tag.description)
    }

    @Test
    fun withoutALabelTheIdIsDescribed() {
        assertEquals("fr flag card", FlagListPageTags.flagCard("fr").description)
    }

    @Test
    fun aLabelNeverChangesTheValue() {
        assertEquals(FlagListPageTags.flagCard("fr"), FlagListPageTags.flagCard("fr", label = "France"))
    }
}
