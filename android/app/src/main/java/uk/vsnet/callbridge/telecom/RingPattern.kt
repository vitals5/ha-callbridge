package uk.vsnet.callbridge.telecom

/** Profile values alternate buzz and pause. Accept existing Android-style leading zeroes. */
fun ringPattern(raw: LongArray): LongArray {
    if (raw.isEmpty()) return longArrayOf(0, 600, 400, 600, 1000)
    val wave = if (raw.first() == 0L) raw else longArrayOf(0) + raw
    if (wave.indices.none { it % 2 == 1 && wave[it] > 0 }) return longArrayOf()
    return if (wave.size % 2 == 0) wave + 1000L else wave
}
