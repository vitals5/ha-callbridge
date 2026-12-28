package uk.vsnet.callbridge.ui
import android.Manifest.permission.*
import android.app.NotificationManager
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.*
import android.provider.Settings
import android.telecom.TelecomManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import kotlin.concurrent.thread
import uk.vsnet.callbridge.BridgeApp
import uk.vsnet.callbridge.R
import uk.vsnet.callbridge.network.Transport
import uk.vsnet.callbridge.telecom.account
import uk.vsnet.callbridge.wake.SocketService

@Composable
fun Screen(content: @Composable ColumnScope.() -> Unit) {
    MaterialTheme(
        colorScheme = if (isSystemInDarkTheme()) {
            darkColorScheme(
                primary = Color(0xff70deca)
            )
        } else {
            lightColorScheme(primary = Color(0xff006857))
        }
    ) {
        Surface(Modifier.fillMaxSize()) {
            Column(
                Modifier.safeDrawingPadding().verticalScroll(rememberScrollState()).padding(22.dp),
                verticalArrangement = Arrangement.spacedBy(14.dp),
                content = content
            )
        }
    }
}

class MainActivity : ComponentActivity() {
    private val app get() = application as BridgeApp
    private var link by mutableStateOf("")
    private var step by mutableIntStateOf(1)
    private var revision by mutableIntStateOf(0)
    private var waiting by mutableStateOf(false)
    private val scan = registerForActivityResult(ScanContract()) { link = it.contents.orEmpty() }
    private val ask = registerForActivityResult(ActivityResultContracts.RequestPermission()) { revision++ }
    private fun permitted(permission: String) = checkSelfPermission(permission) == PackageManager.PERMISSION_GRANTED
    private val pkg get() = Uri.parse("package:$packageName")
    private fun open(action: String, data: Uri? = null) {
        runCatching {
            startActivity(Intent(action, data))
        }.onFailure { startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, pkg)) }
    }
    private fun pair() {
        if (app.call != null || waiting) return
        waiting = true
        val uri = Uri.parse(link)
        thread {
            runCatching {
                require(uri.scheme == "callbridge" && uri.host == "pair")
                val data = Transport.pair(uri.getQueryParameter("url")!!, uri.getQueryParameter("code")!!)
                app.vault.save(data)
                runOnUiThread {
                    app.device = data
                    link = ""
                    step = 2
                    app.connect(true)
                }
            }.onFailure { runOnUiThread { app.problem = true } }
            runOnUiThread { waiting = false }
        }
    }
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        link = intent.dataString.orEmpty()
        if (link.isNotBlank()) step = 1
    }
    override fun onResume() {
        super.onResume()
        revision++
        app.visible = true
        app.connect()
    }
    override fun onStop() {
        app.visible = false
        app.idle()
        super.onStop()
    }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        link = intent.dataString.orEmpty()
        step = if (link.isBlank() && app.device != null) 3 else 1
        setContent {
            Screen {
                val ctx = app.localized
                Text(app.text(R.string.app_name), style = MaterialTheme.typography.headlineLarge)
                Text(ctx.getString(R.string.step, step), color = MaterialTheme.colorScheme.primary)
                if (app.problem) Text(app.text(R.string.failed), color = MaterialTheme.colorScheme.error)
                when (step) {
                    1 -> {
                        Text(app.text(R.string.pair), style = MaterialTheme.typography.titleLarge)
                        Text(app.text(R.string.pair_hint))
                        OutlinedTextField(link, {
                            link = it
                        }, label = { Text(app.text(R.string.link)) }, modifier = Modifier.fillMaxWidth())
                        Text(runCatching { Uri.parse(link).getQueryParameter("url") }.getOrNull().orEmpty())
                        Button({
                            scan.launch(
                                ScanOptions().setDesiredBarcodeFormats(
                                    ScanOptions.QR_CODE
                                ).setBeepEnabled(false).setPrompt(app.text(R.string.scan))
                            )
                        }) { Text(app.text(R.string.scan)) }
                        Button({ pair() }, enabled = link.isNotEmpty() && !waiting) { Text(app.text(R.string.connect)) }
                    }
                    2 -> key(revision) { Permissions() }
                    3 -> {
                        Text(app.text(R.string.diagnostics), style = MaterialTheme.typography.titleLarge)
                        Text(app.device?.optString("notify").orEmpty())
                        Text(if (app.connected) ctx.getString(R.string.online, app.mode) else app.text(R.string.offline))
                        Row {
                            Switch(app.persistent, {
                                val service = Intent(this@MainActivity, SocketService::class.java)
                                if (it) startForegroundService(service) else stopService(service)
                            })
                            Text(app.text(R.string.persistent), Modifier.padding(10.dp))
                        }
                        Text(app.text(R.string.test_hint))
                        Button({
                            app.latency = -1
                            app.send("test")
                        }, enabled = app.connected && app.call == null) { Text(app.text(R.string.test)) }
                        if (app.latency >= 0) Text(ctx.getString(R.string.latency, app.latency))
                        if (app.phones.isNotEmpty()) Text(app.text(R.string.dial), style = MaterialTheme.typography.titleLarge)
                        app.phones.forEach { (id, name) ->
                            Button(
                                { app.dial(id) },
                                enabled =
                                app.connected && app.call == null && permitted(RECORD_AUDIO)
                            ) { Text(name) }
                        }
                    }
                }
                Row {
                    if (step > 1) TextButton({ step-- }) { Text(app.text(R.string.back)) }
                    if (step < 3) Button({ step++ }, enabled = app.device != null) { Text(app.text(R.string.next)) }
                }
                HorizontalDivider()
                Text(app.text(R.string.language))
                Row {
                    listOf("" to R.string.auto_lang, "en" to R.string.english, "de" to R.string.german).forEach { (tag, title) ->
                        TextButton({
                            app.locale = tag
                            app.vault.prefs.edit().putString("language", tag).apply()
                        }, enabled = tag != app.locale) { Text(app.text(title)) }
                    }
                }
            }
        }
    }

    @Composable private fun PermissionRow(label: Int, ok: Boolean, click: () -> Unit) {
        OutlinedButton(click, Modifier.fillMaxWidth()) {
            Text("● ", color = if (ok) Color(0xff20aa78) else Color(0xffdf8135))
            Text(app.text(label))
        }
    }

    @Composable private fun Permissions() {
        val manager = getSystemService(NotificationManager::class.java)
        Text(app.text(R.string.permissions), style = MaterialTheme.typography.titleLarge)
        PermissionRow(R.string.mic, permitted(RECORD_AUDIO)) { ask.launch(RECORD_AUDIO) }
        PermissionRow(R.string.notifications, manager.areNotificationsEnabled()) {
            if (Build.VERSION.SDK_INT >= 33 &&
                !permitted(POST_NOTIFICATIONS)
            ) {
                ask.launch(POST_NOTIFICATIONS)
            } else {
                open(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, pkg)
            }
        }
        if (Build.VERSION.SDK_INT >=
            34
        ) {
            PermissionRow(R.string.full, manager.canUseFullScreenIntent()) { open(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT, pkg) }
        }
        PermissionRow(
            R.string.account,
            runCatching {
                getSystemService(TelecomManager::class.java).getPhoneAccount(account)?.isEnabled == true
            }.getOrDefault(false)
        ) { open(TelecomManager.ACTION_CHANGE_PHONE_ACCOUNTS) }
        PermissionRow(R.string.power, getSystemService(PowerManager::class.java).isIgnoringBatteryOptimizations(packageName)) {
            open(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, pkg)
        }
        Text(app.text(R.string.battery_hint))
        if (Build.VERSION.SDK_INT >= 31) PermissionRow(R.string.bluetooth, permitted(BLUETOOTH_CONNECT)) { ask.launch(BLUETOOTH_CONNECT) }
        PermissionRow(R.string.dnd, manager.isNotificationPolicyAccessGranted) { open(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS) }
    }
}
