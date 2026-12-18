# UI of an accessibility overlay: plain Views, not Compose

**Decision:** the windows an `AccessibilityService` adds to the `WindowManager` (`TYPE_ACCESSIBILITY_OVERLAY`) are built from plain
Android `View`s. Compose is for the app's own pages (settings, onboarding, debug), which run in an Activity.

This is how both apps of the family that have an overlay are built, and neither has ever used a `ComposeView` for it:

- **Bar** (`LukeNeedham/Bar`): `NavBarView`, `CircleMenuView`, `SearchPanelView` and `EdgeSwipeView` in `nav/`, added by `BarAccessibilityService`;
  the Bike Mode `TouchShieldOverlay` is a View too. The settings app is Compose.
- **Android-Dock** (`LukeNeedham/Android-Dock`): `CornerTouchView`, added by `DockAccessibilityService`, and the fan sheet itself, built in
  `DockActivity.buildContent()` from a `FrameLayout`, `SheetBackgroundView`, `CornerRingView` and one View per app. The settings pages are Compose.
  Its git history has no `ComposeView` at any point: Compose came in with the settings pages and never reached the sheet.

## Why Views

This is the reasoning, from reading the code. No overlay has been built in Compose, so nothing here was measured.

- **No lifecycle owners in a service.** A `ComposeView` needs a `LifecycleOwner`, a `SavedStateRegistryOwner` and a `ViewModelStoreOwner` set on it by hand
  (`setViewTreeLifecycleOwner` and the like). An `AccessibilityService` has none of them, so each app would write and keep a shim.
- **The overlay is mostly touch handling.** Edge swipes, corner press and long press, haptics and exact window flags (`FLAG_NOT_FOCUSABLE`,
  `FLAG_LAYOUT_IN_SCREEN`, `FLAG_LAYOUT_NO_LIMITS`) are small and direct with a `View` and its `MotionEvent`s. Compose puts a layer between the code and them.
- **It is always on screen.** The bar sits over every app all day, in several windows (bar, edge swipes, search panel, menu). Each Compose host in a
  window costs memory and start-up work.
- **Little to gain.** The bar is a row of icons. The fan is a quarter circle of icons with a scale animation. Neither has the state or layout that
  makes declarative UI pay off.

## What this does not say

- Compose stays the rule for every page of the app (`XPage` plus `XPageContent`, see [pages.md](pages.md)). This is only about windows added by a service.
- A **screen of an Activity that is not a page** is not covered by the reasoning above, since an Activity has all the owners. The one candidate seen is the
  fan sheet in Android-Dock's `DockActivity`, the part with the most hand-written layout code (the ring layout, the entries and their reload).
  Moving it to Compose would be its own change, with its own reasons, not a breach of this decision.
- Bar's search panel is the closest thing to an ordinary list-and-text-field screen, but it runs in an overlay window, so the lifecycle cost applies.

## If one is ever moved to Compose

Do it in one overlay first, not all of them. Give the `ComposeView` its three owners from the service, check the memory use of the always-on windows and
that touch handling (edge swipes, long press) is unchanged on a real device, and then update this page with what was found.
