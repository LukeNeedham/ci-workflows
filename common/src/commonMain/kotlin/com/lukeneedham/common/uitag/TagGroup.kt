package com.lukeneedham.common.uitag

import kotlin.properties.PropertyDelegateProvider
import kotlin.properties.ReadOnlyProperty

/**
 * The tags of one page or sheet, written next to it: `object FlagListPageTags : TagGroup()`, named after the page with `Tags` added
 * (`FlagListPage` + `Tags`), so the value of a tag, `FlagListPage.favouriteButton`, is unique in the app as long as the names of the
 * objects are. A tag is made once, when the object is first used.
 *
 *     object FlagListPageTags : TagGroup() {
 *         val favouriteButton by tag("Favourite button")           // a StaticTag
 *         val flagCard by tag { name -> "$name flag card" }        // a DynamicTag
 *     }
 */
public abstract class TagGroup {
    /** A fixed tag, for a property of the object: its value is the name of the page and the name of the property. */
    protected fun tag(description: String): PropertyDelegateProvider<TagGroup, ReadOnlyProperty<TagGroup, StaticTag>> =
        PropertyDelegateProvider { group, property ->
            val tag = StaticTag("${group.pageName()}.${property.name}", description)
            ReadOnlyProperty { _, _ -> tag }
        }

    /** A tag that needs an id ([DynamicTag]), for a property of the object. [describe] makes the description from the label or the id. */
    protected fun tag(describe: (name: String) -> String): PropertyDelegateProvider<TagGroup, ReadOnlyProperty<TagGroup, DynamicTag>> =
        PropertyDelegateProvider { group, property ->
            val tag = DynamicTag("${group.pageName()}.${property.name}", describe)
            ReadOnlyProperty { _, _ -> tag }
        }

    private fun pageName(): String {
        val name = this::class.simpleName ?: error("The tags object has no name: a TagGroup is an `object` named after its page, `FlagListPageTags`")
        return name.removeSuffix(SUFFIX)
    }

    private companion object {
        const val SUFFIX = "Tags"
    }
}
