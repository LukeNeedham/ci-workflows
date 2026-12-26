package com.lukeneedham.common.uitest

import androidx.test.uiautomator.BySelector

/** A thing on the screen that has no tag, such as a permission dialog or a system screen. Made by [ExternalTags]. */
public class ExternalTag internal constructor(internal val selector: BySelector, public val description: String)
