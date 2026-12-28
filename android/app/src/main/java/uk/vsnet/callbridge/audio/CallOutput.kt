package uk.vsnet.callbridge.audio
import android.media.AudioDeviceInfo
import android.media.AudioManager
import android.os.Build
import org.json.JSONObject

internal fun preferredRoute(call: JSONObject) = defaultOutput(
    call.optString("output"),
    call.optString("camera_entity").isNotBlank(),
    call.optBoolean("announce") || call.optString("tts_message").isNotBlank() || call.optString("audio_mode") == "one_way_in"
)

internal fun defaultOutput(output: String, camera: Boolean, announcement: Boolean) = when (output) {
    "earpiece" -> 0
    "speaker" -> 1
    "headset" -> 2
    else -> if (camera || announcement) 1 else 0
}

class CallOutput(private val manager: AudioManager) {
    private val oldMode = manager.mode
    private var closed = false

    @Synchronized fun start(index: Int) {
        if (closed) return
        manager.mode = AudioManager.MODE_IN_COMMUNICATION
        if (!runCatching { route(index) }.getOrDefault(false)) runCatching { route(if (index == 0) 1 else 0) }
    }

    @Suppress("DEPRECATION")
    fun route(index: Int): Boolean {
        if (Build.VERSION.SDK_INT >= 31) {
            val types = when (index) {
                0 -> listOf(AudioDeviceInfo.TYPE_BUILTIN_EARPIECE)
                1 -> listOf(AudioDeviceInfo.TYPE_BUILTIN_SPEAKER)
                else -> listOf(
                    AudioDeviceInfo.TYPE_BLUETOOTH_SCO,
                    AudioDeviceInfo.TYPE_BLE_HEADSET,
                    AudioDeviceInfo.TYPE_WIRED_HEADSET,
                    AudioDeviceInfo.TYPE_USB_HEADSET
                )
            }
            val device = manager.availableCommunicationDevices.firstOrNull { it.type in types } ?: return false
            return manager.setCommunicationDevice(device)
        }
        manager.isSpeakerphoneOn = index == 1
        if (index == 2) manager.startBluetoothSco() else manager.stopBluetoothSco()
        return true
    }

    @Suppress("DEPRECATION")
    @Synchronized
    fun close() {
        if (closed) return
        closed = true
        if (Build.VERSION.SDK_INT >= 31) {
            manager.clearCommunicationDevice()
        } else {
            manager.stopBluetoothSco()
            manager.isSpeakerphoneOn = false
        }
        manager.mode = oldMode
    }
}
