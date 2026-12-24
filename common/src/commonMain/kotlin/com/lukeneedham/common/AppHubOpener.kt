package com.lukeneedham.common

import androidx.compose.runtime.Composable

/**
 * Opens an AppHub link ([appHubUrl], [appHubPrUrl]) the way every AppHub button of the library must: **AppHub is opened as
 * its own app**, never inside the task of the app being tested. On Android that is a new task (the existing AppHub task is
 * brought to the front and reused if there is one), so the tested app is left exactly where it was. Never open an AppHub
 * link with `LocalUriHandler`: it starts the activity in the caller's task.
 */
@Composable
internal expect fun rememberAppHubOpener(): (url: String) -> Unit
