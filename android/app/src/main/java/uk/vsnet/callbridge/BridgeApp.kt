package uk.vsnet.callbridge

import android.Manifest
import android.app.Application
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.media.AudioAttributes
import android.media.AudioManager
import android.os.Handler
import android.os.Looper
import android.speech.tts.TextToSpeech
import androidx.compose.runtime.*
import java.util.Locale
import okhttp3.*
import org.json.JSONObject
import uk.vsnet.callbridge.audio.CallOutput
import uk.vsnet.callbridge.audio.Duplex
import uk.vsnet.callbridge.audio.preferredRoute
import uk.vsnet.callbridge.data.Vault
import uk.vsnet.callbridge.network.Transport
import uk.vsnet.callbridge.telecom.*
import uk.vsnet.callbridge.ui.IncomingCallActivity
import uk.vsnet.callbridge.wake.SocketService

class BridgeApp : Application() {
    val main = Handler(Looper.getMainLooper())
    val vault by lazy { Vault(this) }
    var device by mutableStateOf<JSONObject?>(null)
    var call by mutableStateOf<JSONObject?>(null)
    val id get() = call?.getString("call_id").orEmpty()
    val active get() = call?.optString("type") == "call.active"
    var visible = false
    var persistent by mutableStateOf(false)
    var connected by mutableStateOf(false)
    var problem by mutableStateOf(false)
    var phones by mutableStateOf(emptyList<Pair<String, String>>())
    var mode by mutableStateOf("")
    var locale by mutableStateOf("")
    var latency by mutableIntStateOf(-1)
    var stats by mutableStateOf(JSONObject())
    var vibratingCall = ""
    val images = mutableStateMapOf<Int, Bitmap>()
    var recent by mutableStateOf(emptyList<JSONObject>())
    private var hasHistory = false
    var engine by mutableStateOf<Duplex?>(null)
    var actionFeedback by mutableIntStateOf(0)
    var pendingAction by mutableStateOf("")
    var cameraStatus by mutableStateOf("")
    private val videos = mutableMapOf<Int, WebSocket>()
    private var announcement: CallOutput? = null
    private var socket: WebSocket? = null
    private var url = ""
    private var dialDeadline = 0L
    private var consentId = ""
    private var speech: TextToSpeech? = null
    private var reconnect = 0
    private var epoch = 0
    val localized get() = createConfigurationContext(
        Configuration(resources.configuration).apply {
            if (this@BridgeApp.locale.isNotEmpty()) setLocale(Locale.forLanguageTag(this@BridgeApp.locale))
        }
    )
    fun text(key: Int) = localized.getString(key)
    fun label(json: JSONObject, key: String): String {
        val value = json.optJSONObject(key) ?: return json.optString(key)
        return value.optString(localized.resources.configuration.locales[0].language, value.optString("en"))
    }
    var registrationSubmitted = false
        private set

    fun refreshAccount() {
        registrationSubmitted = registerAccount()
    }

    override fun onCreate() {
        super.onCreate()
        device = vault.load()
        locale = vault.prefs.getString("language", "").orEmpty()
        refreshAccount()
    }

    fun connect(force: Boolean = false, external: Boolean = false) {
        val d = device ?: return
        if (!force && socket != null) return
        val attempt = ++epoch
        socket?.cancel()
        connected = false
        val lan = !external && d.optString("internal_url").isNotEmpty()
        val base = d.optString(if (lan) "internal_url" else "external_url")
        if (base.isEmpty()) {
            problem = true
            return
        }
        val client = if (lan) Transport.lan else Transport.client
        val req = Transport.request("$base/api/callbridge/ws/signal", d.getString("token"))
        socket = client.newWebSocket(
            req,
            object : WebSocketListener() {
                override fun onMessage(webSocket: WebSocket, text: String) {
                    main.post {
                        if (attempt == epoch) {
                            runCatching { handle(JSONObject(text)) }.onFailure {
                                problem = true
                                if (call != null) end(true)
                            }
                        }
                    }
                }
                override fun onOpen(webSocket: WebSocket, response: Response) {
                    main.post {
                        if (attempt == epoch) {
                            connected = true
                            reconnect = 0
                            problem = false
                            url = base
                            mode = if (lan) "LAN" else "WAN"
                            send("hello", JSONObject().put("mode", mode))
                            heartbeat(attempt)
                        }
                    }
                }
                private fun lost(code: Int) {
                    main.post {
                        if (attempt != epoch) return@post
                        val initial = !connected
                        connected = false
                        socket = null
                        if (code == 4003) {
                            problem = true
                            device = null
                            recent = emptyList()
                            vault.prefs.edit().remove("identity").apply()
                            clear()
                            stopService(Intent(this@BridgeApp, SocketService::class.java))
                        } else if (lan && d.optString("external_url").isNotEmpty()) {
                            connect(true, true)
                        } else {
                            problem = true
                            if (call != null) main.postDelayed({ if (!connected) clear() }, 7500)
                            if (visible || persistent || call != null || (initial && reconnect < 1)) {
                                val delay = 1000L shl (reconnect++).coerceAtMost(5)
                                main.postDelayed({ if (attempt == epoch) connect() }, delay)
                            }
                        }
                    }
                }
                override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) = lost(0)
                override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
                    webSocket.close(code, null)
                    lost(code)
                }
            }
        )
        if (lan && d.optString("external_url").isNotEmpty()) {
            main.postDelayed({
                if (epoch == attempt && !connected) connect(true, true)
            }, 1500)
        }
    }
    fun idle() {
        if (!visible && !persistent && call == null) {
            epoch++
            socket?.close(1000, null)
            socket = null
            connected = false
        }
    }
    private fun heartbeat(attempt: Int) {
        main.postDelayed({
            if (epoch == attempt && connected) {
                send("ping")
                heartbeat(attempt)
            }
        }, 22000)
    }
    fun dial(deviceId: String) {
        dialDeadline = android.os.SystemClock.elapsedRealtime() + 10000
        send("call.start", JSONObject().put("data", JSONObject().put("target_device", deviceId)))
    }
    fun send(type: String, data: JSONObject = JSONObject(), cid: String = id) {
        val body = data.put("type", type).put("v", 1).put("call_id", cid).put("ts_ms", System.currentTimeMillis())
        if (socket?.send(body.toString()) != true) problem = true
    }
    fun press(cid: String, actionId: String) {
        if (cid != id || pendingAction.isNotEmpty() || !connected) return
        pendingAction = actionId
        actionFeedback = R.string.action_pending
        send("call.action", JSONObject().put("action_id", actionId), cid)
        main.postDelayed({
            if (id == cid && pendingAction == actionId) {
                pendingAction = ""
                actionFeedback = R.string.action_unknown
            }
        }, 12000)
    }

    private fun stopVideo() {
        videos.values.forEach { it.cancel() }
        videos.clear()
        images.clear()
    }

    private fun startVideo(m: JSONObject) {
        stopVideo()
        val paths = m.optJSONArray("video_urls")
        repeat((paths?.length() ?: 1).coerceAtMost(5)) { slot ->
            val path = paths?.optString(slot) ?: m.optString("video_url")
            if (!path.startsWith("/api/callbridge/ws/video/")) return@repeat
            videos[slot] = Transport.client.newWebSocket(
                Transport.request(url + path, m.getString("audio_token")),
                object : WebSocketListener() {
                    override fun onMessage(webSocket: WebSocket, bytes: okio.ByteString) {
                        if (bytes.size !in 1..3000000) return
                        val data = bytes.toByteArray()
                        val options = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                        BitmapFactory.decodeByteArray(data, 0, data.size, options)
                        options.inJustDecodeBounds = false
                        while (maxOf(options.outWidth, options.outHeight) / options.inSampleSize.coerceAtLeast(1) > 1440) {
                            options.inSampleSize = options.inSampleSize.coerceAtLeast(1) * 2
                        }
                        val frame = BitmapFactory.decodeByteArray(data, 0, data.size, options) ?: return
                        main.post { if (videos[slot] === webSocket) images[slot] = frame }
                    }
                }
            )
        }
    }

    private fun readHistory(m: JSONObject) {
        val list = m.optJSONArray("recent")
        hasHistory = list != null
        recent = if (list == null) emptyList() else List(minOf(10, list.length())) { list.getJSONObject(it) }
    }

    private fun handle(m: JSONObject) {
        val cid = m.getString("call_id")
        when (m.getString("type")) {
            "history" -> readHistory(m)
            "ready" -> {
                readHistory(m)
                val list = m.getJSONArray("devices")
                phones = (0 until list.length()).map {
                    val d = list.getJSONObject(it)
                    d.getString("id") to d.getString("name")
                }
                val calls = m.optJSONArray("calls")
                if (call != null && calls != null && (0 until calls.length()).none { calls.optString(it) == id }) clear()
                if (calls?.length() == 0 && !visible && !persistent) main.postDelayed({ idle() }, 1500)
            }
            "error" -> problem = true
            "camera.status" -> if (cid == id) cameraStatus = m.optString("status")
            "action.result" -> if (cid == id && m.optString("action_id") == pendingAction) {
                pendingAction = ""
                actionFeedback = when (m.optString("status")) {
                    "sent" -> R.string.action_sent
                    "duplicate" -> R.string.action_duplicate
                    "event" -> R.string.action_event
                    else -> R.string.action_failed
                }
                android.widget.Toast.makeText(this, text(actionFeedback), android.widget.Toast.LENGTH_SHORT).show()
            }
            "wake.stats" -> if (cid == id && call?.optBoolean("wake_test", true) == true) {
                latency = m.getInt("wake_ms")
            }
            "call.hangup", "call.answered_elsewhere" -> if (id == cid) clear()
            "call.update" -> {
                if (cid == id) handle(m.put("type", call?.getString("type")))
            }
            "call.invite", "call.active" -> {
                if (id.isNotEmpty() && id != cid) {
                    send("call.busy", cid = cid)
                    return
                }
                val first = call == null
                if (first && m.optBoolean("outgoing")) {
                    if (!visible || android.os.SystemClock.elapsedRealtime() >= dialDeadline) {
                        send("call.hangup", cid = cid)
                        return
                    }
                    dialDeadline = 0
                }
                val refreshVideo = first || m.optString("camera_entity") != call?.optString("camera_entity") ||
                    m.optString("extra_cameras") != call?.optString("extra_cameras")
                call = m
                if (refreshVideo) startVideo(m)
                if (m.optString("camera_status").isNotEmpty()) cameraStatus = m.getString("camera_status")
                if (active) {
                    if (consentId != cid) {
                        end(true)
                        return
                    }
                    connection?.setActive()
                    if (engine == null) {
                        stopRinging()
                        val base = m.optString("relay_base_url").ifBlank { url }
                        announcement?.close()
                        announcement = null
                        engine = Duplex(this, m, base) { main.post { if (cid == id) end(true) } }
                        report(cid)
                        if (m.optString("tts_message").isNotEmpty()) speak(m.getString("tts_message"))
                    }
                } else if (first) {
                    if (m.optBoolean("outgoing")) {
                        showCall(false)
                    } else {
                        incoming()
                        if (m.optBoolean("announce") ||
                            m.optString("audio_mode") == "one_way_in"
                        ) {
                            speak(m.optString("tts_message").ifBlank { label(m, "title") })
                        }
                    }
                    main.postDelayed({ if (id == cid && !active) end() }, (m.getInt("timeout_s") + 3) * 1000L)
                } else if (!m.optBoolean("outgoing")) {
                    notifyCall()
                }
            }
        }
    }
    private fun speak(value: String) {
        speech?.shutdown()
        speech = TextToSpeech(this) { status ->
            if (status == TextToSpeech.SUCCESS) {
                if (call == null) return@TextToSpeech
                if (engine == null) {
                    announcement?.close()
                    announcement = CallOutput(getSystemService(AudioManager::class.java)).apply { start(preferredRoute(call!!)) }
                }
                speech?.setAudioAttributes(
                    AudioAttributes.Builder().setUsage(
                        AudioAttributes.USAGE_VOICE_COMMUNICATION
                    ).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()
                )
                speech?.language = localized.resources.configuration.locales[0]
                speech?.speak(value, TextToSpeech.QUEUE_FLUSH, null, id)
            }
        }
    }
    private fun report(cid: String) {
        main.postDelayed({
            if (id == cid) {
                engine?.let {
                    stats = it.stats()
                    send("audio.stats", JSONObject(stats.toString()))
                    report(cid)
                }
            }
        }, 3000)
    }
    fun showCall(answer: Boolean) {
        startActivity(
            Intent(
                this,
                IncomingCallActivity::class.java
            ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP).putExtra("answer", answer)
        )
    }
    fun answer() {
        val m = call ?: return
        if (active || m.getString("audio_mode") != "two_way" ||
            checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED
        ) {
            return
        }
        if (consentId == id) return
        stopVibration()
        consentId = id
        startForegroundService(Intent(this, CallService::class.java))
        if (!m.optBoolean("outgoing")) {
            send("call.accept", JSONObject().put("sample_rate", 16000).put("frame_ms", 20).put("codec", m.getString("codec")))
        }
    }
    fun end(error: Boolean = false) {
        if (call != null) {
            send(
                if (active || call?.optBoolean("wake_test") == true ||
                    call?.optBoolean("outgoing") == true
                ) {
                    "call.hangup"
                } else {
                    "call.reject"
                },
                JSONObject().put("reason", if (error) "error" else "user_declined")
            )
        }
        clear()
    }
    fun clear() {
        stopVideo()
        if (hasHistory && connected) send("history.get", cid = "")
        cameraStatus = ""
        pendingAction = ""
        actionFeedback = 0
        announcement?.close()
        announcement = null
        engine?.close()
        engine = null
        consentId = ""
        stats = JSONObject()
        call = null
        speech?.shutdown()
        speech = null
        stopRinging()
        stopService(Intent(this, CallService::class.java))
        main.postDelayed({ idle() }, 500)
    }
}
