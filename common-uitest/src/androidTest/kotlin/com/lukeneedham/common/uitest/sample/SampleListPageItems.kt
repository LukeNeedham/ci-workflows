package com.lukeneedham.common.uitest.sample

/** The specific items of the list that tests use, each made once from a dynamic tag and shared by every flow. */
object SampleListPageItems {
    val cherryRow = SampleListPageTags.fruit("cherry", "Cherry")
    val mangoRow = SampleListPageTags.fruit("mango", "Mango")
    val nectarineRow = SampleListPageTags.fruit("nectarine", "Nectarine")
    val appleRow = SampleListPageTags.fruit("apple", "Apple")
}
