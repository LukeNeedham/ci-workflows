package com.lukeneedham.common.uitest

import androidx.test.uiautomator.By

/**
 * The escape hatch for system and third-party UI that an app cannot tag (a permission dialog, a share sheet), found with UiAutomator. A test
 * that uses it says why: `// lint:ignore UIT-15: the system permission dialog has no tag`. Prefer a tag in the app's own UI.
 */
public object ExternalTags {
    public fun withText(text: String, description: String = text): ExternalTag = ExternalTag(By.text(text), description)

    public fun withResourceId(id: String, description: String): ExternalTag = ExternalTag(By.res(id), description)

    public fun withContentDescription(text: String, description: String = text): ExternalTag = ExternalTag(By.desc(text), description)
}
