package uk.vsnet.callbridge

import org.junit.Assert.assertArrayEquals
import org.junit.Test
import uk.vsnet.callbridge.telecom.ringPattern

class RingPatternTest {
    @Test fun startWithBuzzAndKeepLegacyZero() {
        val expected = longArrayOf(0, 300, 180, 300, 1100)
        assertArrayEquals(expected, ringPattern(longArrayOf(300, 180, 300, 1100)))
        assertArrayEquals(expected, ringPattern(expected))
    }

    @Test fun singlePulseHasPauseAndOffIsSilent() {
        assertArrayEquals(longArrayOf(0, 250, 1000), ringPattern(longArrayOf(250)))
        assertArrayEquals(longArrayOf(), ringPattern(longArrayOf(0)))
        assertArrayEquals(longArrayOf(0, 600, 400, 600, 1000), ringPattern(longArrayOf()))
    }
}
