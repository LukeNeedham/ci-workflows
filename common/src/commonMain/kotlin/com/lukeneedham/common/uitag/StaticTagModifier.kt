package com.lukeneedham.common.uitag

import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

/** Marks a composable with a [StaticTag] so a UI test can find it. Only the `XPageContent` and `XSheetContent` composables of the tag's own page call it. */
public fun Modifier.testTag(tag: StaticTag): Modifier = testTag(tag.value)
