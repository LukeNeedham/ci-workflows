package com.lukeneedham.common.notes.ui

import androidx.compose.runtime.Composable

/**
 * Takes the Back of the system while this is in the composition. Only Android has a Back: the other targets do nothing. Put it in the composition **only
 * while it should take the Back** (not with an `enabled` flag): a handler that enters the composition later is asked first, so it goes before the Back
 * handlers of the app's screens, which were added earlier or later.
 */
@Composable
internal expect fun NotesBackHandler(onBack: () -> Unit)
