package uk.vsnet.callbridge

import org.junit.Assert.assertEquals
import org.junit.Test
import uk.vsnet.callbridge.ui.initialStep

class SetupTest {
    @Test fun upgradeOffersCompletionWithoutPairingAgain() {
        assertEquals(3, initialStep("phone", null, false, null))
        assertEquals(0, initialStep("phone", "phone", false, null))
        assertEquals(3, initialStep("new", "phone", false, 0))
    }

    @Test fun resumeAndPairingTakePrecedence() {
        assertEquals(2, initialStep("phone", "phone", false, 2))
        assertEquals(1, initialStep("phone", "phone", true, 0))
        assertEquals(1, initialStep(null, null, false, 3))
    }
}
