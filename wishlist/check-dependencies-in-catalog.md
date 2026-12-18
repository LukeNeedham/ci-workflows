# A conventions check: every dependency is in the version catalog

The rule "every dependency and plugin is in `gradle/libs.versions.toml`, used as `libs.…`, never an inline version or
`buildSrc`" ([app-conventions.md](../docs/app-conventions.md#every-dependency-is-in-the-version-catalog)) is only
written down. Enforce it with a new rule in `scripts/check_conventions.py`, run by the `conventions` job in every app's
PR ([conventions-check.md](../docs/conventions-check.md)).

What it should flag, in `build.gradle.kts` files (app, root, and any module):

- A dependency string with a version (`implementation("group:artifact:1.2.3")`), and a plugin with an inline version
  (`id("…") version "1.2.3"`).
- A `buildSrc` directory holding a `deps` object or other versions.

A BOM-managed dependency without a version (`implementation("io.insert-koin:koin-android")` under a `platform(...)`)
still has to go through `libs.…`, so any `implementation("…")` string is a hit; only `libs.…`, `platform(libs.…)`,
`project(...)` and `gradleApi()`-style calls pass.

Before turning it on, move the apps that break it (VideoDiary and Stickerboard have a wishlist item for it), because a
new rule fails every app that violates it at once. Check all of `apps.json` first, as was done for the clock rule.
