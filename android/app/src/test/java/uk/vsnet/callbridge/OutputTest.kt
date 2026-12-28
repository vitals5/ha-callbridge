package uk.vsnet.callbridge

import org.junit.Assert.assertEquals
import org.junit.Test
import uk.vsnet.callbridge.audio.defaultOutput

class OutputTest {
    @Test fun automaticSpeakerForCamerasAndSpeech() {
        assertEquals(1, defaultOutput("auto", true, false))
        assertEquals(1, defaultOutput("", false, true))
        assertEquals(0, defaultOutput("", false, false))
    }

    @Test fun explicitChoiceWins() {
        assertEquals(0, defaultOutput("earpiece", true, true))
        assertEquals(1, defaultOutput("speaker", false, false))
        assertEquals(2, defaultOutput("headset", true, false))
    }
}
