package com.lukeneedham.common.uitest.sample

import android.net.ConnectivityManager
import android.net.Network
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.BasicText
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.lukeneedham.common.uitag.testTag

/** A tiny app for the self-test of the pipeline: a list of fruit with a search field, a detail page with a favourite button, and a banner that shows when the network is gone. */
class SampleActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { SampleApp() }
    }
}

private val fruit = listOf("Apple", "Banana", "Cherry", "Date", "Elderberry", "Fig", "Grape", "Honeydew", "Kiwi", "Lemon", "Mango", "Nectarine")

@Composable
private fun SampleApp() {
    var opened by remember { mutableStateOf<String?>(null) }
    val favourites = remember { mutableStateListOf<String>() }
    val current = opened
    if (current == null) {
        SampleList(favourites.size, onOpen = { opened = it })
    } else {
        BackHandler { opened = null }
        SampleDetail(current, current in favourites, onToggle = { if (current in favourites) favourites.remove(current) else favourites.add(current) })
    }
}

@Composable
private fun SampleList(favouriteCount: Int, onOpen: (String) -> Unit) {
    var query by remember { mutableStateOf("") }
    Column(Modifier.fillMaxSize().padding(16.dp)) {
        ConnectionBanner()
        BasicText("Favourites: $favouriteCount", Modifier.testTag(SampleListPageTags.favouritesCount))
        BasicTextField(query, { query = it }, Modifier.fillMaxWidth().padding(vertical = 8.dp).testTag(SampleListPageTags.search))
        LazyColumn(Modifier.testTag(SampleListPageTags.list)) {
            items(fruit.filter { it.contains(query, ignoreCase = true) }) { name ->
                BasicText(
                    name,
                    Modifier.fillMaxWidth().clickable { onOpen(name) }.padding(vertical = 12.dp)
                        .testTag(SampleListPageTags.fruit(name.lowercase(), name)),
                )
            }
        }
    }
}

@Composable
private fun SampleDetail(name: String, isFavourite: Boolean, onToggle: () -> Unit) {
    Column(Modifier.fillMaxSize().padding(16.dp)) {
        BasicText(name, Modifier.testTag(SampleDetailPageTags.title))
        BasicText(
            if (isFavourite) "Remove from favourites" else "Add to favourites",
            Modifier.clickable(onClick = onToggle).padding(vertical = 16.dp).testTag(SampleDetailPageTags.favouriteButton),
        )
    }
}

/** Shows "Offline" while the device has no network: the only thing in the sample that `system.network(Network.Offline)` changes. */
@Composable
private fun ConnectionBanner() {
    val context = androidx.compose.ui.platform.LocalContext.current
    var online by remember { mutableStateOf(true) }
    DisposableEffect(context) {
        val manager = context.getSystemService(ConnectivityManager::class.java)
        // The state is read from the manager each time, so a network that was already gone when the callback was registered shows as well
        val callback = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                online = manager.activeNetwork != null
            }

            override fun onLost(network: Network) {
                online = manager.activeNetwork != null
            }
        }
        online = manager.activeNetwork != null
        manager.registerDefaultNetworkCallback(callback)
        onDispose { manager.unregisterNetworkCallback(callback) }
    }
    if (!online) BasicText("Offline", Modifier.testTag(SampleListPageTags.connection))
}
