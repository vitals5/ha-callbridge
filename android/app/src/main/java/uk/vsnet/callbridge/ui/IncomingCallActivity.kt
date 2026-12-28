package uk.vsnet.callbridge.ui
import android.Manifest
import android.app.KeyguardManager
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import org.json.JSONObject
import uk.vsnet.callbridge.BridgeApp
import uk.vsnet.callbridge.R

class IncomingCallActivity : ComponentActivity() {
    private val app get() = application as BridgeApp
    private val mic = registerForActivityResult(ActivityResultContracts.RequestPermission()) { if (it) app.answer() else app.end(true) }
    private var pending = false
    private fun answer() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) ==
            PackageManager.PERMISSION_GRANTED
        ) {
            app.answer()
        } else {
            mic.launch(Manifest.permission.RECORD_AUDIO)
        }
    }
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        pending = intent.getBooleanExtra("answer", false)
    }
    override fun onPostResume() {
        super.onPostResume()
        if (pending) {
            pending = false
            answer()
        }
    }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        pending = intent.getBooleanExtra("answer", false) || app.call?.optBoolean("outgoing") == true
        setContent {
            val call = app.call
            if (call == null) {
                LaunchedEffect(Unit) { finish() }
                return@setContent
            }
            Screen {
                val outgoing = call.optBoolean("outgoing")
                val test = call.optBoolean("wake_test")
                val tint = runCatching {
                    Color(android.graphics.Color.parseColor(call.optString("color")))
                }.getOrDefault(MaterialTheme.colorScheme.primary)
                val center = Modifier.align(Alignment.CenterHorizontally)
                Spacer(Modifier.height(18.dp))
                Text(
                    app.text(
                        if (test) {
                            R.string.diagnostics
                        } else if (app.active) {
                            R.string.active
                        } else if (outgoing) {
                            R.string.calling
                        } else {
                            R.string.incoming
                        }
                    ),
                    center
                )
                val symbol = when (call.optString("icon")) {
                    "mdi:doorbell" -> "🔔"
                    "mdi:alarm-light" -> "🚨"
                    else -> "☎"
                }
                if (test) {
                    Image(painterResource(R.drawable.callbridge_icon), null, center.height(88.dp))
                } else {
                    Text(symbol, center, color = tint, style = MaterialTheme.typography.displayLarge)
                }
                Text(app.label(call, "title"), center, style = MaterialTheme.typography.headlineLarge)
                Text(if (test) app.text(R.string.test_success) else app.label(call, "subtitle"), center)
                app.image?.let { Image(it.asImageBitmap(), null, center.heightIn(max = 220.dp)) }
                if (app.active) {
                    Controls(call)
                } else if (!outgoing && call.optString("audio_mode") == "two_way") {
                    Button({ answer() }, Modifier.fillMaxWidth().height(64.dp)) { Text(app.text(R.string.answer)) }
                }
                Button(
                    {
                        app.end()
                    },
                    Modifier.fillMaxWidth().height(
                        64.dp
                    ),
                    colors = if (test) {
                        ButtonDefaults.buttonColors()
                    } else {
                        ButtonDefaults.buttonColors(
                            containerColor = MaterialTheme.colorScheme.error
                        )
                    }
                ) {
                    Text(
                        app.text(
                            if (test) {
                                R.string.close_test
                            } else if (app.active || outgoing) {
                                R.string.hangup
                            } else {
                                R.string.reject
                            }
                        )
                    )
                }
                val actions = call.optJSONArray("actions")
                if (!outgoing && actions != null) {
                    repeat(actions.length()) {
                        val action = actions.getJSONObject(it)
                        val lock = getSystemService(KeyguardManager::class.java)
                        OutlinedButton({
                            if (lock.isDeviceLocked) {
                                lock.requestDismissKeyguard(this@IncomingCallActivity, null)
                            } else {
                                app.send("call.action", JSONObject().put("action_id", action.getString("id")))
                            }
                        }, Modifier.fillMaxWidth().heightIn(min = 54.dp)) {
                            val glyph = when (action.optString("icon")) {
                                "mdi:lock-open" -> "🔓 "
                                "mdi:check" -> "✓ "
                                "mdi:bell-off" -> "🔕 "
                                else -> ""
                            }
                            Text(glyph + app.label(action, "label"))
                        }
                        if (lock.isDeviceLocked) Text(app.text(R.string.unlock))
                    }
                }
            }
        }
    }

    @Composable private fun Controls(call: JSONObject) {
        val engine = app.engine ?: return
        var mute by remember { mutableStateOf(engine.mute) }
        var ptt by remember { mutableStateOf(engine.ptt) }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Switch(mute, {
                mute = it
                engine.mute = it
            })
            Text(app.text(R.string.mute), Modifier.padding(8.dp))
            Switch(ptt, {
                ptt = it
                engine.ptt = it
                engine.held = false
            })
            Text(app.text(R.string.ptt), Modifier.padding(8.dp))
        }
        if (ptt) {
            Surface(
                Modifier.fillMaxWidth().pointerInput(engine) {
                    detectTapGestures(onPress = {
                        engine.held = true
                        try {
                            tryAwaitRelease()
                        } finally {
                            engine.held =
                                false
                        }
                    })
                },
                color = MaterialTheme.colorScheme.primary,
                shape = MaterialTheme.shapes.large
            ) {
                Text(app.text(R.string.hold), Modifier.padding(24.dp))
            }
        }
        Row {
            listOf(R.string.ear, R.string.speaker, R.string.headset).forEachIndexed { i, title ->
                TextButton({ if (!runCatching { engine.route(i) }.getOrDefault(false)) app.problem = true }) { Text(app.text(title)) }
            }
        }
        val s = app.stats
        Text(
            app.localized.getString(
                R.string.metrics,
                call.getString("codec"),
                s.optInt("rtt_ms"),
                s.optInt("buffer_ms"),
                s.optInt("dropped_frames")
            )
        )
        if (app.problem) Text(app.text(R.string.failed))
    }
}
