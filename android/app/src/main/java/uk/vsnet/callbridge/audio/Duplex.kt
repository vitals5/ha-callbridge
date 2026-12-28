package uk.vsnet.callbridge.audio
import android.annotation.SuppressLint
import android.content.Context
import android.media.*
import android.media.audiofx.*
import android.os.Build
import android.os.SystemClock.elapsedRealtime
import java.nio.ByteBuffer
import kotlin.concurrent.thread
import okhttp3.*
import okio.ByteString
import okio.ByteString.Companion.toByteString
import org.json.JSONObject
import uk.vsnet.callbridge.network.Transport

class Duplex(context: Context, private val call: JSONObject, url: String, private val failure: () -> Unit) : WebSocketListener() {
    private val manager = context.getSystemService(AudioManager::class.java)
    private val codec = if (call.getString("codec") == "opus") 1 else 2
    private val jitter = Jitter(call.getInt("jitter_ms"))
    private val start = elapsedRealtime()
    private val oldMode = manager.mode
    private val socket = Transport.client.newWebSocket(
        Transport.request(url + "/api/callbridge/ws/audio/" + call.getString("call_id"), call.getString("audio_token")),
        this
    )

    @Volatile private var running = true

    @Volatile var mute = false

    @Volatile var ptt = false

    @Volatile var held = false

    @Volatile private var rtt = 0
    private var probe = 0
    fun stats(): JSONObject {
        socket.send(packet(3, codec, 0, probe++, elapsedRealtime() - start).toByteString())
        return JSONObject().put(
            "rtt_ms",
            rtt
        ).put("dropped_frames", jitter.dropped).put("buffer_ms", jitter.size()).put("jitter_ms", jitter.variation.toInt())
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

    override fun onOpen(webSocket: WebSocket, response: Response) {
        if (!running) return
        manager.mode = AudioManager.MODE_IN_COMMUNICATION
        thread(name = "capture") { runCatching { capture(webSocket) }.onFailure { if (running) failure() } }
        thread(name = "playback") { runCatching { play() }.onFailure { if (running) failure() } }
    }

    @SuppressLint("MissingPermission")
    private fun capture(ws: WebSocket) {
        val size = AudioRecord.getMinBufferSize(16000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val mic =
            AudioRecord(
                MediaRecorder.AudioSource.VOICE_COMMUNICATION,
                16000,
                AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT,
                size.coerceAtLeast(2560)
            )
        val enc = if (codec == 1) Opus.create(true) else 0
        val effects = mutableListOf<AudioEffect>()
        try {
            val id = mic.audioSessionId
            listOf({
                AcousticEchoCanceler.create(id)
            }, { NoiseSuppressor.create(id) }, { AutomaticGainControl.create(id) }).forEach { create ->
                runCatching {
                    create()?.let {
                        effects.add(it)
                        it.enabled = true
                    }
                }
            }
            mic.startRecording()
            var seq = 0
            val data = ByteArray(640)
            while (running) {
                check(mic.read(data, 0, 640, AudioRecord.READ_BLOCKING) == 640)
                val silence = mute || (ptt && !held)
                if (silence) data.fill(0)
                val flags = (if (ptt) 1 else 0) or (if (silence) 2 else 0) or (if (mute) 4 else 0)
                val payload = if (codec == 1) checkNotNull(Opus.process(enc, true, data)) else data
                if (ws.queueSize() < (if (codec == 1) 512L else 4096L)) {
                    check(ws.send(packet(1, codec, flags, seq, elapsedRealtime() - start, payload).toByteString()))
                } else {
                    jitter.dropped++
                }
                seq++
            }
        } finally {
            effects.forEach { it.release() }
            mic.release()
            if (enc != 0L) Opus.destroy(enc, true)
        }
    }

    private fun play() {
        val size = AudioTrack.getMinBufferSize(16000, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val speaker = AudioTrack.Builder().setAudioAttributes(
            AudioAttributes.Builder().setUsage(
                AudioAttributes.USAGE_VOICE_COMMUNICATION
            ).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()
        ).setAudioFormat(
            AudioFormat.Builder().setSampleRate(
                16000
            ).setEncoding(AudioFormat.ENCODING_PCM_16BIT).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build()
        ).setBufferSizeInBytes(size.coerceAtLeast(1280)).build()
        val dec = if (codec == 1) Opus.create(false) else 0
        try {
            speaker.play()
            while (running) {
                val data = jitter.pull()
                if (data == null) {
                    Thread.sleep(5)
                    continue
                }
                val pcm = if (codec == 1) Opus.process(dec, false, data) else data
                val out = if (pcm?.size == 640) pcm else ByteArray(640)
                check(speaker.write(out, 0, 640) == 640)
            }
        } finally {
            speaker.release()
            if (dec != 0L) Opus.destroy(dec, false)
        }
    }
    override fun onMessage(webSocket: WebSocket, bytes: ByteString) {
        if (bytes.size < 12) return
        val buf = ByteBuffer.wrap(bytes.toByteArray())
        if (buf.get().toInt() != 1) return
        val type = buf.get().toInt()
        if (buf.get().toInt() != codec) return
        buf.get()
        val seq = buf.short.toInt() and 65535
        val time = buf.int
        if (buf.short.toInt() != buf.remaining()) return
        if (type == 4) rtt = (elapsedRealtime() - start - time).toInt()
        if (type == 1 && buf.remaining() in 1..1275) jitter.push(seq, elapsedRealtime(), bytes.substring(12).toByteArray())
    }
    override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
        if (running) failure()
    }
    override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
        if (running) failure()
    }

    @Suppress("DEPRECATION")
    fun close() {
        running = false
        socket.close(1000, null)
        if (Build.VERSION.SDK_INT >= 31) {
            manager.clearCommunicationDevice()
        } else {
            manager.stopBluetoothSco()
            manager.isSpeakerphoneOn = false
        }
        manager.mode = oldMode
    }
}
