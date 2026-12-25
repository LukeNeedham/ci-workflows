package com.lukeneedham.common.wishlist

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

class WishlistTextTest {
    @Test
    fun fileNameIsLowerCaseWordsWithHyphens() {
        assertEquals("dark-mode.md", WishlistText.fileName("Dark mode!"))
        assertEquals("pink-back-button.md", WishlistText.fileName("  Pink   back_button "))
    }

    @Test
    fun fileNameIsNullWhenNothingIsLeft() {
        assertNull(WishlistText.fileName("!!! ???"))
        assertNull(WishlistText.fileName(""))
    }

    @Test
    fun fileNameIsCutAtSixtyCharactersWithoutATrailingHyphen() {
        val name = WishlistText.fileName("a".repeat(59) + " bbbb")!!
        assertEquals("a".repeat(59) + ".md", name)
    }

    @Test
    fun fileTextIsTheTitleAsHeadingThenTheText() {
        assertEquals("# Dark mode\n\nUse a dark theme.\n", WishlistText.fileText(" Dark mode ", "\nUse a dark theme.\n"))
        assertEquals("# Dark mode\n", WishlistText.fileText("Dark mode", "  "))
    }

    @Test
    fun promptNamesTheFileTheRepoAndTheRemoval() {
        val prompt = WishlistText.prompt("LukeNeedham/LyricTutor", "pink-back-button.md")
        assertTrue(prompt.startsWith("Pick up the wishlist item named pink-back-button.md in the repo LukeNeedham/LyricTutor: read wishlist/pink-back-button.md, then implement it."))
        assertTrue(prompt.contains("remove wishlist/pink-back-button.md from the repo in the same pull request"))
    }

    @Test
    fun claudeUrlEncodesTheRepoAndThePrompt() {
        assertEquals("https://claude.ai/code?repo=Luke%2FApp&prompt=a%20b%26c", WishlistText.claudeUrl("Luke/App", "a b&c"))
    }

    @Test
    fun percentEncodingKeepsUnreservedAndEncodesUtf8Bytes() {
        assertEquals("Az09-_.~", PercentEncoding.encode("Az09-_.~"))
        assertEquals("%C3%A9", PercentEncoding.encode("é"))
        assertEquals("%F0%9F%98%80", PercentEncoding.encode("😀"))
        assertEquals("%0A", PercentEncoding.encode("\n"))
    }

    @Test
    fun anUnknownStatusIsPending() {
        assertEquals(WishlistRequestStatus.Pending, WishlistContract.statusOf("something-new"))
        assertEquals(WishlistRequestStatus.Added, WishlistContract.statusOf("added"))
        assertEquals(WishlistRequestStatus.Failed, WishlistContract.statusOf("failed"))
    }
}
