package com.lukeneedham.common.outbox

import com.lukeneedham.common.notes.runSuspend
import okio.Path.Companion.toPath
import okio.fakefilesystem.FakeFileSystem
import kotlin.coroutines.EmptyCoroutineContext
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** The outbox with a kind of item of its own, to show that nothing in it is about notes. */
class OutboxTest {
    private data class Item(val id: String, val at: Long, val body: String = "")

    private object ItemCodec : OutboxCodec<Item> {
        override val entryFile = "item.txt"
        override fun idOf(item: Item) = item.id
        override fun createdAtOf(item: Item) = item.at
        override fun encode(item: Item) = "${item.id}|${item.at}|${item.body}"
        override fun decode(text: String): Item? = text.split("|", limit = 3).takeIf { it.size == 3 }?.let { Item(it[0], it[1].toLong(), it[2]) }
    }

    private class Sink(var failFor: Set<String> = emptySet()) : OutboxSink<Item> {
        val delivered = mutableListOf<Pair<Item, Map<String, ByteArray>>>()
        override suspend fun deliver(item: Item, files: Map<String, ByteArray>) {
            if (item.id in failFor) error("not there")
            delivered += item to files
        }
    }

    private val fs = FakeFileSystem()
    private val dir = "/outbox".toPath()
    private val outbox = Outbox(fs, dir, ItemCodec)

    @Test
    fun keepsAnItemUntilTheSinkTakesItAndThenRemovesIt() = runSuspend {
        outbox.enqueue(Item("a", 1), mapOf("f.bin" to byteArrayOf(9)))
        val sink = Sink(failFor = setOf("a"))
        assertEquals(0, outbox.flush(sink))
        assertEquals(listOf("a"), outbox.pending().map { it.id })
        sink.failFor = emptySet()
        assertEquals(1, outbox.flush(sink))
        assertEquals(emptyList(), outbox.pending())
        assertEquals(listOf<Byte>(9), sink.delivered.single().second.getValue("f.bin").toList())
        assertTrue(fs.list(dir).isEmpty())
    }

    @Test
    fun goesOutOldestFirstAndAFailureBlocksNoOther() = runSuspend {
        outbox.enqueue(Item("b", 20), emptyMap())
        outbox.enqueue(Item("a", 10), emptyMap())
        outbox.enqueue(Item("c", 30), emptyMap())
        val sink = Sink(failFor = setOf("b"))
        assertEquals(2, outbox.flush(sink))
        assertEquals(listOf("a", "c"), sink.delivered.map { it.first.id })
        assertEquals(listOf("b"), outbox.pending().map { it.id })
    }

    @Test
    fun anItemThatCannotBeReadIsIgnored() = runSuspend {
        fs.createDirectories(dir / "bad")
        fs.write(dir / "bad" / "item.txt") { writeUtf8("garbage") }
        fs.createDirectories(dir / "half")
        assertEquals(emptyList(), outbox.pending())
        assertEquals(0, outbox.flush(Sink()))
    }

    @Test
    fun theSameItemTwiceIsOneEntry() = runSuspend {
        outbox.enqueue(Item("a", 1, "x"), emptyMap())
        outbox.enqueue(Item("a", 1, "x"), emptyMap())
        assertEquals(1, outbox.pending().size)
    }

    @Test
    fun theQueuedOutboxKeepsWhatTheSinkRefusesAndNeverThrowsForIt() = runSuspend {
        val sink = Sink(failFor = setOf("a"))
        val queued = QueuedOutbox(outbox, sink, EmptyCoroutineContext)
        queued.submit(Item("a", 1)) // does not throw
        assertEquals(1, queued.pending().size)
        sink.failFor = emptySet()
        queued.retry()
        assertEquals(0, queued.pending().size)
        assertEquals(1, sink.delivered.size)
    }

    @Test
    fun submitSaysWhetherTheSinkTookTheItemAndWhyNot() = runSuspend {
        val sink = Sink(failFor = setOf("a"))
        val queued = QueuedOutbox(outbox, sink, EmptyCoroutineContext)
        assertEquals(false, queued.submit(Item("a", 1)))
        assertEquals("IllegalStateException: not there", queued.lastProblem)
        sink.failFor = emptySet()
        queued.retry()
        assertEquals(null, queued.lastProblem)
        assertEquals(true, queued.submit(Item("b", 2)))
        assertEquals(null, queued.lastProblem)
    }

    @Test
    fun namesAreMadeSafeForAFileName() {
        assertEquals("a_b_c.d-e", OutboxNames.sanitize("a/b c.d-e"))
    }
}
