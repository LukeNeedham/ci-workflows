package com.lukeneedham.common.uitag

/**
 * A tag that needs an id, such as the cards of a list: called with an id (and a label) it gives a [StaticTag], `flagCard("fr")` has the value
 * `FlagListPage.flagCard.fr`. The description is the sentence of the tag for the [label] (or the id). The label changes the caption only, never the value.
 * A test never calls one: it is called once, in an `XPageItems` object of the test source set, and the test uses the result.
 */
public class DynamicTag internal constructor(private val prefix: String, private val describe: (name: String) -> String) {
    public operator fun invoke(id: String, label: String? = null): StaticTag = StaticTag("$prefix.$id", describe(label ?: id))
}
