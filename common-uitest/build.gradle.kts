import org.jetbrains.kotlin.gradle.dsl.JvmTarget

// The test API of the apps' UI tests (docs/ui-tests.md): Compose UI tests on an emulator, with a log that the demo videos are made from.
// A module of its own, released with `common` under the same version: the test libraries never reach `common` or the app's main code.
// An app uses it as `androidTestImplementation(libs.common.uitest)`.
plugins {
    alias(libs.plugins.androidLibrary)
    alias(libs.plugins.kotlinAndroid)
    alias(libs.plugins.composeMultiplatform)
    alias(libs.plugins.composeCompiler)
    `maven-publish`
}

group = "com.lukeneedham"
// Set by the release workflow from the git tag, the same as `common`; plain builds are a dev version.
version = providers.gradleProperty("libraryVersion").getOrElse("0.0.0-dev")

kotlin {
    explicitApi()
    compilerOptions { jvmTarget.set(JvmTarget.JVM_11) }
}

android {
    namespace = "com.lukeneedham.common.uitest"
    compileSdk = 36
    defaultConfig {
        minSdk = 23
        // The sample tests of this module are the self-test of the pipeline (library_ui_tests.yml)
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    // The test app of the library is built for the current Android: an older target makes the system show a "built for an older version" dialog that takes the window's focus
    testOptions { targetSdk = 36 }
    publishing { singleVariant("release") }
}

dependencies {
    // StaticTag is in the signature of every action
    api(project(":common"))
    api(libs.junit)
    // Used inside: the tests import nothing from them (UIT-3), but they need them on the test classpath
    implementation(libs.androidx.compose.ui.test.junit4)
    implementation(libs.androidx.test.uiautomator)
    implementation(libs.androidx.test.runner)
    // No androidx.test.ext:junit here: nothing of this module uses it (Compose's own test library brings the version it needs), and 1.3.0 pulled
    // androidx.test:core 1.7.0 and so androidx.concurrent:concurrent-futures 1.2.0 into every app, where the test classpath is pinned to the
    // versions of the app's own classpath and an app with 1.1.0 failed to resolve it (docs/ui-tests.md, "Adopting it in an app")

    // The sample app of the self-test
    androidTestImplementation(libs.androidx.activity.compose)
    androidTestImplementation(libs.compose.foundation)
    androidTestImplementation(libs.compose.ui)
}

afterEvaluate {
    publishing {
        publications {
            create<MavenPublication>("release") {
                from(components["release"])
                artifactId = "common-uitest"
            }
        }
        repositories {
            maven {
                name = "staticRepo"
                url = providers.gradleProperty("staticRepoDir")
                    .map { file(it).toURI() }
                    .getOrElse(rootProject.layout.buildDirectory.dir("maven-repo").get().asFile.toURI())
            }
        }
        publications.withType<MavenPublication>().configureEach {
            pom {
                name.set("Common UI tests")
                description.set("Compose UI tests on an emulator with a log for demo videos, for my apps")
                url.set("https://github.com/LukeNeedham/ci-workflows")
                licenses {
                    license {
                        name.set("Apache License 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                    }
                }
                scm { url.set("https://github.com/LukeNeedham/ci-workflows") }
            }
        }
    }
}
