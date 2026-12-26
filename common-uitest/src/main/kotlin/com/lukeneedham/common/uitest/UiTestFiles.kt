package com.lukeneedham.common.uitest

import androidx.test.platform.app.InstrumentationRegistry
import org.junit.runner.Description
import java.io.File

/** Where a test leaves its log and its failure screenshot: the media folder of the app, which `adb pull` can read without a permission. */
internal class UiTestFiles(description: Description) {
    private val name = "${description.testClass.simpleName}.${description.methodName}"
    private val folder: File = File(InstrumentationRegistry.getInstrumentation().targetContext.externalMediaDirs.first(), FOLDER)

    val testName: String = name
    val log: File = File(folder, "$name.jsonl")
    val screenshot: File = File(folder, "$name.png")

    private companion object {
        const val FOLDER = "uidemo"
    }
}
