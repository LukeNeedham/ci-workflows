package com.lukeneedham.common.notes

import com.lukeneedham.common.outbox.Outbox
import com.lukeneedham.common.outbox.OutboxSink
import com.lukeneedham.common.outbox.QueuedOutbox
import okio.Path.Companion.toPath
import okio.fakefilesystem.FakeFileSystem
import kotlin.coroutines.EmptyCoroutineContext
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class NoteQueueTest {
    private val fs = FakeFileSystem()
    private val dir = "/queue".toPath()
    private val queue = Outbox(fs, dir, NoteCodec)

    private class RecordingSink(var failFor: Set<String> = emptySet()) : OutboxSink<Note> {
        val delivered = mutableListOf<Pair<Note, Map<String, ByteArray>>>()
        override suspend fun deliver(item: Note, files: Map<String, ByteArray>) {
            if (item.id in failFor) error("AppHub is not there")
            delivered += item to files
        }
    }

    @Test
    fun keepsANoteUntilTheSinkTakesIt() = runSuspend {
        queue.enqueue(testNote("n1"), mapOf("c1.png" to byteArrayOf(1, 2)))
        val sink = RecordingSink(failFor = setOf("n1"))
        assertEquals(0, queue.flush(sink))
        assertEquals(listOf("n1"), queue.pending().map { it.id })

        sink.failFor = emptySet()
        assertEquals(1, queue.flush(sink))
        assertEquals(emptyList(), queue.pending())
        assertContentEquals(byteArrayOf(1, 2), sink.delivered.single().second.getValue("c1.png"))
        assertEquals(testNote("n1"), sink.delivered.single().first)
    }

    @Test
    fun sendsTheOldestFirstAndAFailureBlocksNoOther() = runSuspend {
        queue.enqueue(testNote("n2", createdAt = 20), emptyMap())
        queue.enqueue(testNote("n1", createdAt = 10), emptyMap())
        queue.enqueue(testNote("n3", createdAt = 30), emptyMap())
        val sink = RecordingSink(failFor = setOf("n2"))
        assertEquals(2, queue.flush(sink))
        assertEquals(listOf("n1", "n3"), sink.delivered.map { it.first.id })
        assertEquals(listOf("n2"), queue.pending().map { it.id })
    }

    @Test
    fun anEntryWithoutItsNoteFileIsIgnored() = runSuspend {
        fs.createDirectories(dir / "half")
        fs.write(dir / "half" / "c1.png") { write(byteArrayOf(1)) }
        val sink = RecordingSink()
        assertEquals(0, queue.flush(sink))
        assertTrue(sink.delivered.isEmpty())
    }

    @Test
    fun anEmptyQueueFlushesToNothing() = runSuspend {
        assertEquals(0, queue.flush(RecordingSink()))
    }

    @Test
    fun theStoreSaysWhenTheProviderTookTheNote() = runSuspend {
        val sink = RecordingSink()
        val store = QueuedNotesStore(QueuedOutbox(queue, sink, EmptyCoroutineContext, ::describeProblem))
        assertTrue(store.save(testNote("n1"), emptyMap()))
        assertEquals(0, queue.pending().size)
    }

    @Test
    fun theStoreKeepsTheNoteWhenTheProviderIsOutOfReach() = runSuspend {
        val sink = RecordingSink(failFor = setOf("n1"))
        val store = QueuedNotesStore(QueuedOutbox(queue, sink, EmptyCoroutineContext, ::describeProblem))
        assertFalse(store.save(testNote("n1"), emptyMap())) // does not throw, and says it is still waiting
        assertEquals(1, queue.pending().size)

        assertTrue(store.lastProblem.orEmpty().contains("IllegalStateException"))

        sink.failFor = emptySet()
        store.retryQueued()
        assertEquals(null, store.lastProblem)
        assertEquals(0, queue.pending().size)
        assertEquals(1, sink.delivered.size)
    }
}
