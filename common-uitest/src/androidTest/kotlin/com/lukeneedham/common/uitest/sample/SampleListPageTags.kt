package com.lukeneedham.common.uitest.sample

import com.lukeneedham.common.uitag.TagGroup

object SampleListPageTags : TagGroup() {
    val list by tag("Fruit list")
    val fruit by tag { name -> "$name row" }
    val search by tag("Search field")
    val connection by tag("Connection banner")
    val favouritesCount by tag("Favourites count")
}
