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
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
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
            val icons by produceState<CallIcons?>(null) {
                value = withContext(Dispatchers.IO) { CallIcons(assets.open("mdi.properties")) }
            }
            Screen(compact = true) {
                val outgoing = call.optBoolean("outgoing")
                val test = call.optBoolean("wake_test")
                val tint = runCatching {
                    Color(android.graphics.Color.parseColor(call.optString("color")))
                }.getOrDefault(MaterialTheme.colorScheme.primary)
                val center = Modifier.align(Alignment.CenterHorizontally)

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
                Text(app.label(call, "title"), center, style = MaterialTheme.typography.headlineMedium)
                HorizontalDivider(center.width(56.dp), thickness = 3.dp, color = tint)
                val subtitle = if (test) app.text(R.string.test_success) else app.label(call, "subtitle")
                if (subtitle.isNotBlank()) Text(subtitle, center)
                val actions = call.optJSONArray("actions")
                if (!outgoing && actions != null) {
                    repeat(actions.length()) {
                        val action = actions.getJSONObject(it)
                        val lock = getSystemService(KeyguardManager::class.java)
                        OutlinedButton({
                            val cid = call.getString("call_id")
                            val actionId = action.getString("id")
                            if (lock.isDeviceLocked) {
                                lock.requestDismissKeyguard(
                                    this@IncomingCallActivity,
                                    object : KeyguardManager.KeyguardDismissCallback() {
                                        override fun onDismissSucceeded() {
                                            if (app.id == cid && !lock.isDeviceLocked) app.press(cid, actionId)
                                        }
                                    }
                                )
                            } else {
                                app.press(cid, actionId)
                            }
                        }, Modifier.fillMaxWidth().heightIn(min = 48.dp), enabled = app.connected && app.pendingAction.isEmpty()) {
                            icons?.glyph(action.optString("icon"))?.let {
                                CallIcon(it)
                                Spacer(Modifier.width(10.dp))
                            }
                            Text(app.label(action, "label"))
                        }
                        if (lock.isDeviceLocked) Text(app.text(R.string.unlock))
                    }
                }
                if (app.actionFeedback != 0) Text(app.text(app.actionFeedback), center)
                if (call.optString("camera_entity").isNotEmpty()) CameraImage(0)
                if (app.active && call.optBoolean("camera_audio")) {
                    val status = when (app.cameraStatus) {
                        "duplex" -> R.string.camera_duplex
                        "listen" -> R.string.camera_listen
                        "unavailable" -> R.string.camera_unavailable
                        else -> R.string.camera_connecting
                    }
                    Text(app.text(status), center, style = MaterialTheme.typography.bodyMedium)
                }
                if (app.active) {
                    Controls(call)
                } else if (!outgoing && call.optString("audio_mode") == "two_way") {
                    Button({ answer() }, Modifier.fillMaxWidth().height(64.dp)) { Text(app.text(R.string.answer)) }
                }
                Button(
                    onClick = { app.end() },
                    modifier = Modifier.fillMaxWidth().height(64.dp),
                    colors = if (test) {
                        ButtonDefaults.buttonColors()
                    } else {
                        ButtonDefaults.buttonColors(containerColor = Color(0xFFC62828), contentColor = Color.White)
                    }
                ) {
                    if (!test) {
                        icons?.glyph("mdi:phone-hangup")?.let {
                            CallIcon(it)
                            Spacer(Modifier.width(10.dp))
                        }
                    }
                    val label = when {
                        test -> R.string.close_test
                        app.active || outgoing -> R.string.hangup
                        else -> R.string.reject
                    }
                    Text(app.text(label), style = MaterialTheme.typography.titleMedium)
                }
                repeat((call.optJSONArray("extra_cameras")?.length() ?: 0).coerceAtMost(4)) {
                    CameraImage(it + 1)
                }
            }
        }
    }

    @Composable private fun CameraImage(slot: Int) {
        val title = app.localized.getString(R.string.camera_number, slot + 1)
        if (slot > 0) Text(title, style = MaterialTheme.typography.titleSmall)
        app.images[slot]?.let {
            Image(
                it.asImageBitmap(),
                contentDescription = title,
                modifier = Modifier.fillMaxWidth().aspectRatio(it.width.toFloat() / it.height),
                contentScale = ContentScale.FillWidth
            )
        } ?: Text(app.text(R.string.wait_image))
    }

    @Composable private fun Controls(call: JSONObject) {
        val engine = app.engine ?: return
        var mute by remember { mutableStateOf(engine.mute) }
        var route by remember(engine) { mutableIntStateOf(engine.initialRoute) }
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceEvenly) {
            Switch(mute, {
                mute = it
                engine.mute = it
            })
            Text(app.text(R.string.mute))
            var expanded by remember { mutableStateOf(false) }
            val outputs = listOf(R.string.ear, R.string.speaker, R.string.headset)
            Box {
                OutlinedButton({ expanded = true }) { Text(app.text(outputs[route])) }
                DropdownMenu(expanded, { expanded = false }) {
                    outputs.forEachIndexed { index, label ->
                        DropdownMenuItem(text = { Text(app.text(label)) }, onClick = {
                            expanded = false
                            if (runCatching { engine.route(index) }.getOrDefault(false)) {
                                route = index
                            } else {
                                app.problem = true
                            }
                        })
                    }
                }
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
            ),
            style = MaterialTheme.typography.bodySmall
        )
        if (app.problem) Text(app.text(R.string.failed))
    }
}
