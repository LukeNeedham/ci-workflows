# No app needs a Material bridge: no `toMaterial` function, no `MaterialTheme` wrapper

The Theme convention ([app-conventions.md](../docs/app-conventions.md#theme)) says the app never reads `MaterialTheme`
and that every Material component is given its colours explicitly from `AppTheme.current`. Today four apps still wrap
their UI in one `MaterialTheme` (on one line, with `@Suppress("NoMaterialTheme")`, which the `no-material-theme` rule
accepts, [conventions-check.md](../docs/conventions-check.md)), and feed it a Material colour scheme so that components
that are not given colours still look right:

- FlagTutor: `toMaterialColorScheme` and `MaterialShapes` in `ui/theme/Theme.kt`.
- AppHub: `toMaterial`, `AppShapes` and `AppTypography` in `ui/theme/AppTheme.kt`.
- VideoDiary: an inline Material 2 `darkColors(...)` mapping in `ui/theme/Theme.kt`.
- PoetryBook: the system's dynamic colour scheme, passed to `MaterialTheme` (it also stays as the *source* of the app's
  colours).

For now this is tolerated. The wanted end state is that **no app needs a `toMaterial` function**, the function that converts the
app's colours into Material colours (`toMaterialColorScheme` in FlagTutor, `toMaterial` in AppHub, the inline `darkColors(...)`
mapping in VideoDiary; PoetryBook has none, because its scheme is the system's), **or a `MaterialTheme` wrapper**: every Material component sets its own colours, and what the wrapper supplies besides colours
(the ripple, the text selection colours, the content colour, the default text style) is provided by the app theme as composition locals.
Each of the four apps has its own wishlist item (`wishlist/move-away-from-material-defaults.md`) with what is left to do
there, found by a scan of its Material component calls.

When the last of them is done here:

1. Check that every `toMaterial`-style function is gone from every app (search the apps for `colorScheme =`, `darkColors(`
   and `lightColors(`), because those are what convert the app's colours into Material colours.
2. Make the `no-material-theme` rule take no suppression, and drop "on one line, with `@Suppress("NoMaterialTheme")`" from
   the Theme section of `docs/app-conventions.md`, from the conventions skill and from `docs/conventions-check.md`.
3. Check all of `apps.json` first, as for any new rule: a rule that is turned on fails every app that still has a wrapper.
4. Say in the Theme section that a Material component is always given its colours explicitly and that the app has no
   Material scheme at all.
