package com.lukeneedham.common.wishlist

import com.lukeneedham.common.notes.runSuspend
import com.lukeneedham.common.outbox.Outbox
import com.lukeneedham.common.outbox.OutboxSink
import com.lukeneedham.common.outbox.QueuedOutbox
import okio.IOException
import okio.Path.Companion.toPath
import okio.fakefilesystem.FakeFileSystem
import kotlin.coroutines.EmptyCoroutineContext
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class QueuedWishlistClientTest {
    /** Plays AppHub: [reachable] false is no AppHub or no signal, and what it took is answered by [query]. */
    private class FakeAppHub : OutboxSink<WishlistDraft>, WishlistRemote {
        var reachable = false
        val taken = mutableMapOf<String, WishlistRequest>()

        override suspend fun deliver(item: WishlistDraft, files: Map<String, ByteArray>) {
            if (!reachable) throw IOException("AppHub is not installed")
            taken[item.id] = item.toRequest().copy(status = WishlistRequestStatus.Added, fileName = "pink-back-button.md")
        }

        override suspend fun query(id: String): WishlistRequest? = taken[id]
    }

    private val appHub = FakeAppHub()
    private val fs = FakeFileSystem()
    private val outbox = Outbox(fs, "/wishlist-queue".toPath(), WishlistDraftCodec)
    private var nextId = 0
    private val client = QueuedWishlistClient(
        outbox = QueuedOutbox(outbox, appHub, EmptyCoroutineContext),
        remote = appHub,
        clock = { 100L },
        newId = { "r${++nextId}" },
    )

    @Test
    fun aRequestMadeWithNoAppHubWaitsAndIsNotAnError() = runSuspend {
        val request = client.submit("LukeNeedham/LyricTutor", "Pink back button", "Show it in pink.")
        assertEquals(WishlistRequestStatus.Pending, request.status)
        assertEquals("r1", request.id)
        assertEquals(1, outbox.pending().size)
        val status = client.status("r1")!!
        assertEquals(WishlistRequestStatus.Pending, status.status)
        assertEquals("IOException: AppHub is not installed", status.error)
    }

    @Test
    fun theWaitingRequestGoesOutOnTheNextRetryAndThenAppHubAnswersForIt() = runSuspend {
        client.submit("LukeNeedham/LyricTutor", "Pink back button", "Show it in pink.")
        appHub.reachable = true
        client.retryQueued()
        assertEquals(0, outbox.pending().size)
        val status = client.status("r1")!!
        assertEquals(WishlistRequestStatus.Added, status.status)
        assertEquals("pink-back-button.md", status.fileName)
    }

    @Test
    fun askingForTheStatusAlsoTriesToHandTheRequestOver() = runSuspend {
        client.submit("LukeNeedham/LyricTutor", "Pink back button", "Show it in pink.")
        appHub.reachable = true
        assertEquals(WishlistRequestStatus.Added, client.status("r1")!!.status)
    }

    @Test
    fun aRequestMadeWithAppHubThereIsHandedOverAtOnce() = runSuspend {
        appHub.reachable = true
        client.submit("LukeNeedham/Bar", "Dark mode", "")
        assertEquals(0, outbox.pending().size)
        assertEquals(listOf("r1"), appHub.taken.keys.toList())
    }

    @Test
    fun anUnknownRequestIsNull() = runSuspend {
        appHub.reachable = true
        assertNull(client.status("nobody"))
    }

    @Test
    fun theRequestSurvivesTheOutboxAsItWasWritten() = runSuspend {
        client.submit("LukeNeedham/Bar", "He said \"hi\"\nsecond line", "ü and 😀")
        val kept = outbox.pending().single()
        assertEquals(WishlistDraft("r1", "LukeNeedham/Bar", "He said \"hi\"\nsecond line", "ü and 😀", 100L), kept)
    }

    @Test
    fun aDraftThatCannotBeReadIsNull() {
        assertNull(WishlistDraftCodec.decode("not json"))
        assertNull(WishlistDraftCodec.decode("{\"id\":\"x\"}"))
    }
}
