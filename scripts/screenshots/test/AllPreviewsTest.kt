package com.lukeneedham.screenshots

import android.app.Application
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.unit.dp
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onRoot
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.ParameterizedRobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import sergio.sastre.composable.preview.scanner.android.AndroidComposablePreviewScanner
import sergio.sastre.composable.preview.scanner.android.AndroidPreviewInfo
import sergio.sastre.composable.preview.scanner.core.preview.ComposablePreview

// Plain test code of LukeNeedham/ci-workflows (scripts/previews.py, docs/previews.md), compiled into the app's unit tests
// by the Gradle init script for the preview run only: it is never copied into an app. Renders EVERY @Preview of the app's
// package (private ones included) to build/previews/<class>.<function>.png of the app module, so that the PR can show the
// ones that changed. The drawables of the app (XML vectors, shapes, layer lists) are rendered too, each large on a neutral background and named
// `res.drawable.<name>`, so a change to an icon shows in the comparison like a change to a preview; one that cannot be rendered (it needs a theme
// attribute, say) is listed in build/previews/skipped.txt and is not an error. A preview that fails to render is listed in build/previews/failed.txt (the other previews still render); scripts/previews.py then fails the run.
@RunWith(ParameterizedRobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w360dp-h800dp-xxhdpi", application = Application::class)
class AllPreviewsTest(private val name: String, private val content: @Composable () -> Unit) {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun render() {
        try {
            composeRule.setContent { CompositionLocalProvider(LocalInspectionMode provides true) { content() } }
            composeRule.onRoot().captureRoboImage("build/previews/$name.png")
        } catch (e: Throwable) {
            val dir = java.io.File("build/previews").apply { mkdirs() }
            // A drawable that cannot be rendered is not a defect of the app (it may depend on a theme this render has not got)
            java.io.File(dir, if (name.startsWith(drawablePrefix)) "skipped.txt" else "failed.txt").appendText("$name: ${e::class.java.simpleName}: ${e.message?.lines()?.first()}\n")
        }
    }

    companion object {
        private const val drawablePrefix = "res.drawable."

        // Drawable XML files whose root is one of these are drawn; selectors, animations and the like need a state or a clock
        private val drawableRoots = setOf("vector", "shape", "layer-list", "inset")

        /** The names of the drawables of the app (`src/*/res/drawable*/*.xml` of the module), once each, by their file name. */
        private fun drawableNames(): List<String> =
            java.io.File("src").listFiles().orEmpty()
                .flatMap { source -> java.io.File(source, "res").listFiles().orEmpty().filter { it.isDirectory && it.name.startsWith("drawable") } }
                .flatMap { dir -> dir.listFiles().orEmpty().filter { it.extension == "xml" } }
                .filter { file -> rootOf(file.readText()) in drawableRoots }
                .map { it.nameWithoutExtension }
                .distinct()
                .sorted()

        /** The tag of the root element of an XML file, past the declaration and the comments. */
        private fun rootOf(xml: String): String? =
            Regex("<([A-Za-z][A-Za-z0-9-]*)").find(xml.replace(Regex("<!--.*?-->", RegexOption.DOT_MATCHES_ALL), ""))?.groupValues?.get(1)

        @JvmStatic
        @ParameterizedRobolectricTestRunner.Parameters(name = "{0}")
        fun previews(): List<Array<Any>> {
            val used = HashMap<String, Int>()
            return AndroidComposablePreviewScanner()
                .scanPackageTrees(System.getProperty("screenshots.package"))
                .includePrivatePreviews()
                .getPreviews()
                .map { preview ->
                    val base = "${preview.declaringClass}.${preview.methodName}".replace(Regex("[^A-Za-z0-9._-]"), "_")
                    // Two previews of one function (a parameter provider) get a number each
                    val count = used.merge(base, 1, Int::plus)!!
                    val content: @Composable () -> Unit = { preview() }
                    arrayOf<Any>(if (count == 1) base else "$base-$count", content)
                } + drawableNames().map { drawable ->
                    val content: @Composable () -> Unit = { DrawableImage(drawable) }
                    arrayOf<Any>(drawablePrefix + drawable, content)
                }
        }

        /** The drawable by its resource name, 96dp (a vector is drawn at that size, not scaled up) on a grey that shows white and black. */
        @Composable
        private fun DrawableImage(name: String) {
            val context = LocalContext.current
            val id = context.resources.getIdentifier(name, "drawable", context.packageName)
            val drawable = checkNotNull(context.getDrawable(id)) { "no drawable $name" }.mutate()
            Box(Modifier.background(Color(0xFF9E9E9E)).padding(16.dp)) {
                Canvas(Modifier.size(96.dp)) {
                    drawIntoCanvas { canvas ->
                        drawable.setBounds(0, 0, size.width.toInt(), size.height.toInt())
                        drawable.draw(canvas.nativeCanvas)
                    }
                }
            }
        }
    }
}
