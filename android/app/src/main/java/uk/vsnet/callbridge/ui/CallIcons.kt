package uk.vsnet.callbridge.ui

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.sp
import java.io.InputStream
import java.util.Properties
import uk.vsnet.callbridge.R

internal class CallIcons(input: InputStream) {
    private val codes = Properties().apply { input.use { load(it) } }

    fun glyph(icon: String): String? {
        val key = icon.trim().lowercase().removePrefix("mdi:").removePrefix("mdi-")
        if (key.isEmpty()) return null
        val code = codes.getProperty(key) ?: codes.getProperty("gesture-tap-button")
        return String(Character.toChars(code.toInt(16)))
    }
}

private val iconFont = FontFamily(Font(R.font.mdi))

@Composable internal fun CallIcon(glyph: String) {
    // The adjacent button label supplies the accessible name.
    Text(
        glyph,
        modifier = Modifier.clearAndSetSemantics {},
        style = TextStyle(fontFamily = iconFont, fontSize = 24.sp, lineHeight = 24.sp),
        maxLines = 1
    )
}
