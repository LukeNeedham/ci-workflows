// A Gradle init script that adds the Binary Compatibility Validator to the build and turns on the klib dump, so that `apiDump`
// writes the public API of `common` to common/api/. It is passed with `-I` to the build of a release tag as well as to the
// current one, so both are dumped by the same tool and the library's own build files need nothing (scripts/api_diff.py,
// docs/library-auto-release.md).
initscript {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
    dependencies {
        classpath("org.jetbrains.kotlinx:binary-compatibility-validator:0.18.1")
    }
}

gradle.rootProject {
    apply<kotlinx.validation.BinaryCompatibilityValidatorPlugin>()
    extensions.configure<kotlinx.validation.ApiValidationExtension> {
        @OptIn(kotlinx.validation.ExperimentalBCVApi::class)
        klib {
            enabled = true
        }
    }
}
