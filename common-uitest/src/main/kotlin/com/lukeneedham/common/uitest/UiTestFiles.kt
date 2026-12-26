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

    /**
     * Copies the log and the screenshot to a folder that stays when Gradle uninstalls the test app, which removes the media folder of the app
     * before anything can pull from it. The shell user can write there.
     */
    fun export(shell: EmulatorShell) {
        shell.run("mkdir -p $SHARED_FOLDER")
        listOf(log, screenshot).filter { it.exists() }.forEach { shell.run("cp ${it.absolutePath} $SHARED_FOLDER/") }
    }

    private companion object {
        const val FOLDER = "uidemo"
        const val SHARED_FOLDER = "/data/local/tmp/uidemo"
    }
}
