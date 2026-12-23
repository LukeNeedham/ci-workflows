# Enforce the animation speed scale with a lint rule

Every animation of an app must take its duration from the animation speed that is set on the debug page of the `common`
library, so that one setting slows or speeds all of them (for looking at a transition, or for testing). The library offers
`LocalAnimationSpeed.current.scale(ms)` (`com.lukeneedham.common.ui.LocalAnimationSpeed`, `com.lukeneedham.common.debug.scale`) and its
own navigation transitions already use it. Nothing checks the apps, so animations that forget it are found by eye: in Gym, the dots of
the sets, the slide between exercises and the opening of the workout sheet all used a fixed duration until they were fixed by hand.

Add a rule to the `conventions` job (`checks/conventions.py`, with its row in `docs/conventions-check.md`, a line in the Libraries
section of `docs/app-conventions.md` and the conventions skill, and `docs/skill.md` kept in step), for example `ANIM-1`, so that it
applies to every app through the existing CI. **Do not build it before the survey below is done.**

## Consider a single API first

Instead of (or before) checking every call for the right scale, the library could offer **one API for animation durations**, so that
an animation cannot be made without the scale. The rule then shrinks to "no animation outside that API", which is much easier to
check than "this duration was scaled somewhere in its arguments". It could be, for example:

- `@Composable` helpers that return ready scaled specs (`rememberAnimationSpec(300)` or `appTween(300)`, a scaled `spring` as well),
  and wrappers or defaults for the ones that take a spec, so that `AnimatedContent`, `animate*AsState` and the like are called through them;
- a scaled `delay` for the sequencing waits (`delayForAnimation(ms)`, a composable-side effect helper), because those cannot use the
  composition local from a ViewModel;
- the rule becomes: `tween(`, `keyframes`, `spring(`, `delay(` after an animation, and the animation calls with a default spec, are
  allowed only through that API, and `LocalAnimationSpeed` / `.scale(` is read only inside the library.

**The session that picks this up is free to change the library's API or to design a new, more foolproof one** (the Library API check
and [library-auto-release.md](../docs/library-auto-release.md) say what release it makes; a breaking change to `scale` and
`LocalAnimationSpeed` must come with the apps' migration, [using-the-library.md](../docs/using-the-library.md)). Decide it **after**
the survey below, which shows what the API has to cover, and write down the choice in the PR. If the new API is made, the rule and
the survey's fixes use it, and the old forms are either kept (and accepted) or removed from every app.

## Step 1: survey the apps first

The first idea of the rule is a heuristic on the text of the `.kt` files, and some apps may scale their animations in a legitimate
way that the heuristic does not know. So before writing the rule, read the code of **every** app of `apps.json` (stack `kmp`; the
webview and web apps have no Compose animation) and write down, in the PR or in `docs/app-conventions.md`, how each one uses the scale:

- every place that uses `LocalAnimationSpeed` or `.scale(`, and in which forms: inline in a `tween(...)`, in a variable that is
  passed on (`val duration = LocalAnimationSpeed.current.scale(300)`), in a `private const val` of the file, through a helper or wrapper
  composable the app wrote, as a parameter that the caller computes, in a `LaunchedEffect` with a `delay(...)`;
- every animation that does not use it, and whether that is a miss or a good reason (a ripple, a scroll, a library component
  that the app cannot configure, a value that does not animate over time);
- animations with no duration of their own: `animate*AsState`, `AnimatedVisibility`, `AnimatedContent`, `Crossfade`,
  `animateContentSize`, `Animatable.animateTo`, `rememberInfiniteTransition`, `updateTransition`, `spring(...)`, `keyframes`, `snap`;
- delays that sequence an animation (`delay(...)` before the next step), which used to sit in a ViewModel and cannot read the setting.

Then change the rule to accept every legitimate form that the survey found, and fix the apps that miss it. The survey is the
specification: a rule that fails a legitimate pattern is turned off by `lint:ignore` everywhere and then means nothing.

## Step 2: the rule (a first idea, to be corrected by the survey)

The checks are text based like the rest of `checks/conventions.py`, so it is a heuristic, not a proof:

- Fail a `tween(...)`, `keyframes { ... }`, `animateContentSize(...)`, `slideIn*`/`slideOut*`/`fadeIn`/`fadeOut`/`expand*`/`shrink*` with a
  `tween(...)` and the like, when no `LocalAnimationSpeed` or `.scale(` appears in its arguments, **or** in the variable that the argument names
  (follow one level, in the same function or file, as the survey allows).
- Fail an animation that has no duration of its own and would run at a fixed speed, because the default spec (a spring) cannot be
  scaled: `animate*AsState(...)`, `AnimatedVisibility`, `AnimatedContent`, `Crossfade` or `Animatable.animateTo` with no `animationSpec`
  or transition spec, and any `spring(...)`. The fix is an explicit `tween(LocalAnimationSpeed.current.scale(ms))`.
- A real exception takes `// lint:ignore ANIM-1: reason`, like the other rules. Only an animation of a library component that
  the app cannot configure is one.
- Not covered, and to say so in the docs: the animations inside `common`'s own components other than the nav transitions (a change of
  the library, not of the rule), Material or foundation internals (ripples, scrolling, predictive back), and the sequencing `delay`s
  (see below), which are for the review.
- Ship it as a **warning first** (the `conventions` job has rules that are promoted and others that only warn), run it on all of
  `apps.json` with `python3 scripts/check_conventions.py <app>` and promote it when every app is clean.

## A pattern to recommend in the docs

A `delay(...)` that waits for an animation must not sit in a ViewModel, which cannot read `LocalAnimationSpeed`. Gym does it in the page:
the state has an `isCompleting` flag, a `LaunchedEffect(state.isCompleting)` waits `scale(duration) + pause`, then calls a ViewModel
function (`onSetDotsAnimated`) that moves on. See `WorkoutSheetContent.kt` and `WorkoutSheetViewModel.kt` in `LukeNeedham/Gym`
(PR #19). Put this in `docs/app-conventions.md` next to the rule.

## Handover

- Where: `checks/conventions.py` (rule), `docs/conventions-check.md` (table row and a short "in detail" section like the clock rules),
  `docs/app-conventions.md` (the convention and the pattern above), `skills/lukeneedham-conventions/SKILL.md` (one bullet, via `docs/skill.md`),
  `tests/` (a unit test per accepted form of the survey and per failing form).
- API of the library: `LocalAnimationSpeed` is a `compositionLocalOf { AnimationSpeed.X1 }` in `common/.../ui/ProvideDebugSettings.kt`;
  `AnimationSpeed.scale(durationMs: Int): Int` is in `common/.../debug/AnimationSpeed.kt` (it divides by the multiplier); the debug page
  chooses it in `DebugPage.kt`. The library's navigation transitions in `NavTransitions.kt` are the model of the correct use.
- Done means: the survey is written down, the choice of API (the current one, or a new single one) is written down, the rule accepts every legitimate form found, every app of `apps.json` passes or has a
  PR that fixes it, and this file is deleted in the same PR.
