package uk.vsnet.callbridge
import org.junit.Assert.*
import org.junit.Test
import uk.vsnet.callbridge.audio.Jitter
import uk.vsnet.callbridge.audio.packet
import uk.vsnet.callbridge.wake.Envelope

class ProtocolTest {
    @Test fun replay() {
        val nonce = "0123456789abcdef".repeat(2)
        val sig = "787a6f792d14bc5b1b25661ef626d5d2522e90599ddadf1f54372643e466c91d"
        fun check(now: Long, seen: Map<String, Long> = emptyMap()) = Envelope.verify("demo", "abc", "1000", nonce, sig, now, seen)
        assertTrue(check(1060))
        assertFalse(check(1061))
        assertFalse(check(1001, mapOf(nonce to 1000L)))
        assertFalse(Envelope.verify("other", "abc", "1000", nonce, sig, 1000, emptyMap()))
    }

    @Test fun wire() {
        val data = packet(1, 2, 0, 65535, 20, ByteArray(640))
        assertArrayEquals(byteArrayOf(1, 1, 2, 0, -1, -1, 0, 0, 0, 20, 2, -128), data.take(12).toByteArray())
        val j = Jitter(60)
        j.push(65535, 20, data)
        assertNull(j.pull())
        j.push(0, 40, data)
        j.push(2, 60, data)
        assertArrayEquals(data, j.pull())
        assertEquals(1, j.dropped)
    }
}
