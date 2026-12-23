# Enforce the Theme rules with lint rules

The Theme convention ([app-conventions.md](../docs/app-conventions.md#theme)) says how an app's theme is built, and the
apps follow it, but only one part is checked today: `no-material-theme` ([conventions-check.md](../docs/conventions-check.md)).
The rest is kept by hand. Removing the Material bridge (`toMaterial` functions and the `MaterialTheme` wrapper) is not
tracked here: each app that still has one has its own `wishlist/move-away-from-material-defaults.md`.

Add these rules to `checks/conventions.py`, each with its row in `docs/conventions-check.md`, and keep the Theme section
of `docs/app-conventions.md` and the conventions skill as the place where the setup is described (a rule links to it):

1. **`theme-values-only-defines`**: `AppThemeValues.kt` holds data classes only: no `fun`, no `companion object`, no
   computed property (a `val` with a getter body).
2. **`theme-values-no-app-imports`**: every import in `AppThemeValues.kt` is an `androidx.compose.*` type. A reference to
   another type of the same package needs no import and cannot be seen from the imports alone, so also fail when the file
   names a type that is declared in another file of its package.
3. **`colors-only-values`**: every field of `Colors` is a `Color` or a nested data class of the same kind.
4. **`no-material-theme` without a suppression**, once the last app has no wrapper: drop `// lint:ignore no-material-theme: reason`
   from the rule, from the Theme section, from the skill and from `docs/conventions-check.md`, and say that the app has no
   Material scheme at all.

Grouping by the rule of two and naming a colour for what it draws are judgement calls and stay in the docs and the review,
not in a rule.

Check all of `apps.json` before turning a rule on: a rule that is on fails every app that does not follow it yet. Rule 4
waits for the four apps' `move-away-from-material-defaults.md` items; rules 1 to 3 can go first.
