package com.lukeneedham.common.uitag

/**
 * What a UI test finds a composable by: the [value] is the test tag (globally unique, `FlagListPage.favouriteButton`), the [description]
 * is what the caption of the demo video says ("Favourite button"). Only a [TagGroup] makes one, so a tag always has both: a fixed one
 * (`tag("...")`), or one made from a [DynamicTag] with an id.
 */
public class StaticTag internal constructor(public val value: String, public val description: String) {
    override fun equals(other: Any?): Boolean = other is StaticTag && other.value == value

    override fun hashCode(): Int = value.hashCode()

    override fun toString(): String = "StaticTag($value)"
}
