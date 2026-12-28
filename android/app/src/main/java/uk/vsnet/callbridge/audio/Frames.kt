package uk.vsnet.callbridge.audio
import java.nio.ByteBuffer
import kotlin.math.abs
import kotlin.math.max

object Opus {
    init {
        System.loadLibrary("speech")
    }
    external fun create(encode: Boolean): Long
    external fun process(ptr: Long, encode: Boolean, data: ByteArray): ByteArray?
    external fun destroy(ptr: Long, encode: Boolean)
}
fun packet(kind: Int, codec: Int, flags: Int, seq: Int, ms: Long, data: ByteArray = byteArrayOf()): ByteArray = ByteBuffer.allocate(
    12 + data.size
).put(
    1
).put(
    kind.toByte()
).put(codec.toByte()).put(flags.toByte()).putShort(seq.toShort()).putInt(ms.toInt()).putShort(data.size.toShort()).put(data).array()

class Jitter(private val base: Int) {
    private val frames = ArrayDeque<ByteArray>()
    private var playing = false
    private var last = 0L
    private var seq = -1
    var dropped = 0
    var variation = 0.0
    val target get() = (base + (variation * 2).toInt()).coerceIn(60, 120)

    @Synchronized fun size() = frames.size * 20

    @Synchronized fun push(n: Int, arrival: Long, data: ByteArray) {
        if (last > 0) variation += (abs(arrival - last - 20) - variation) / 16
        last = arrival
        if (seq >= 0) {
            val gap = (n - seq - 1) and 65535
            if (gap > 32767) return
            dropped += gap
            repeat(gap.coerceAtMost(3)) { frames.addLast(byteArrayOf()) }
        }
        seq = n
        frames.addLast(data)
        while (frames.size > max(4, target / 20 + 2)) {
            frames.removeFirst()
            dropped++
        }
    }

    @Synchronized fun pull(): ByteArray? {
        if (!playing && size() < target) return null
        playing = frames.isNotEmpty()
        if (!playing) dropped++
        return frames.removeFirstOrNull() ?: byteArrayOf()
    }
}
