package uk.vsnet.callbridge

import java.io.File
import org.junit.Assert.*
import org.junit.Test
import uk.vsnet.callbridge.ui.CallIcons

class CallIconsTest {
    private val icons = CallIcons(File("src/main/assets/mdi.properties").inputStream())

    @Test fun resolvesPanelIcons() {
        assertEquals(0xF03F5, icons.glyph("mdi:phone-hangup")!!.codePointAt(0))
        assertEquals(0xF081C, icons.glyph("mdi:door-open")!!.codePointAt(0))
        assertEquals(0xF0299, icons.glyph("mdi:gate")!!.codePointAt(0))
        assertEquals(0xF033F, icons.glyph("mdi:lock-open")!!.codePointAt(0))
        assertEquals(icons.glyph("mdi:phone-hangup"), icons.glyph("call-end"))
        assertEquals(icons.glyph("mdi:gate"), icons.glyph(" MDI-GATE "))
    }

    @Test fun preservesOptionalIcons() {
        assertNull(icons.glyph(" "))
        assertEquals(icons.glyph("mdi:gesture-tap-button"), icons.glyph("mdi:unlisted-action"))
    }
}
