package uk.vsnet.callbridge.ui
import android.Manifest.permission.*
import android.app.NotificationManager
import android.content.Intent
import android.content.pm.PackageManager
import android.media.RingtoneManager
import android.net.Uri
import android.os.*
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import kotlin.concurrent.thread
import uk.vsnet.callbridge.BridgeApp
import uk.vsnet.callbridge.R
import uk.vsnet.callbridge.network.Transport
import uk.vsnet.callbridge.telecom.AccountStatus
import uk.vsnet.callbridge.telecom.callingAccountStatus
import uk.vsnet.callbridge.wake.SocketService

@Composable
fun Screen(page: Int = 0, compact: Boolean = false, content: @Composable ColumnScope.() -> Unit) {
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
            val scroll = key(page) { rememberScrollState() }
            Column(
                Modifier.safeDrawingPadding().verticalScroll(scroll).padding(if (compact) 10.dp else 22.dp),
                verticalArrangement = Arrangement.spacedBy(if (compact) 9.dp else 14.dp),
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
    private val tonePicker = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        if (result.resultCode == RESULT_OK) {
            @Suppress("DEPRECATION")
            val picked = result.data?.getParcelableExtra<Uri>(RingtoneManager.EXTRA_RINGTONE_PICKED_URI)
            if (picked != null) {
                app.vault.prefs.edit().putString("localTone", picked.toString()).apply()
                android.widget.Toast.makeText(this, app.text(R.string.tone_saved), android.widget.Toast.LENGTH_SHORT).show()
            }
        }
    }

    private fun chooseTone() {
        val existing = app.vault.prefs.getString("localTone", null)?.let(Uri::parse)
        val picker = Intent(RingtoneManager.ACTION_RINGTONE_PICKER)
            .putExtra(RingtoneManager.EXTRA_RINGTONE_TYPE, RingtoneManager.TYPE_RINGTONE)
            .putExtra(RingtoneManager.EXTRA_RINGTONE_SHOW_SILENT, false)
            .putExtra(RingtoneManager.EXTRA_RINGTONE_EXISTING_URI, existing ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE))
        runCatching { tonePicker.launch(picker) }.onFailure {
            android.widget.Toast.makeText(this, app.text(R.string.tone_unavailable), android.widget.Toast.LENGTH_LONG).show()
        }
    }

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
                    app.recent = emptyList()
                    app.device = data
                    app.latency = -1
                    intent.data = null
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
        setIntent(intent)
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
        step = initialStep(
            app.device?.optString("device_id"),
            app.vault.prefs.getString("setup_device", null),
            link.isNotBlank(),
            savedInstanceState?.getInt("step")
        )
        setContent {
            LaunchedEffect(app.device) {
                if (app.device == null) step = 1
            }
            BackHandler(enabled = step != 0 && setupComplete()) { step = 0 }
            Screen(step) {
                Image(
                    painterResource(R.drawable.callbridge_logo),
                    contentDescription = app.text(R.string.app_name),
                    modifier = Modifier.widthIn(max = 248.dp).fillMaxWidth().aspectRatio(3.8f)
                )
                if (step > 0) Text(app.localized.getString(R.string.step, step), color = MaterialTheme.colorScheme.primary)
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
                        ConnectionCard()
                        WakeTest()
                    }
                    0 -> Home()
                }
                if (step > 0) {
                    if (step == 3) {
                        Button({ finishSetup() }, Modifier.fillMaxWidth(), enabled = app.device != null) {
                            Text(app.text(R.string.finish_setup))
                        }
                    }
                    Row {
                        if (step > 1) TextButton({ step-- }) { Text(app.text(R.string.back)) }
                        if (step < 3) Button({ step++ }, enabled = app.device != null) { Text(app.text(R.string.next)) }
                        if (step < 3 && setupComplete()) TextButton({ step = 0 }) { Text(app.text(R.string.home)) }
                    }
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

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putInt("step", step)
        super.onSaveInstanceState(outState)
    }

    private fun setupComplete(): Boolean {
        val deviceId = app.device?.optString("device_id") ?: return false
        return deviceId == app.vault.prefs.getString("setup_device", null)
    }

    private fun finishSetup() {
        val deviceId = app.device?.getString("device_id") ?: return
        app.vault.prefs.edit().putString("setup_device", deviceId).apply()
        step = 0
    }

    @Composable private fun ConnectionCard() {
        Card(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                val status = if (app.connected) app.localized.getString(R.string.online, app.mode) else app.text(R.string.offline)
                Text(status, style = MaterialTheme.typography.titleMedium)
                Text(app.device?.optString("notify").orEmpty(), style = MaterialTheme.typography.bodyMedium)
                if (app.latency >= 0) Text(app.localized.getString(R.string.latency, app.latency))
                Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                    Switch(app.persistent, {
                        val service = Intent(this@MainActivity, SocketService::class.java)
                        if (it) startForegroundService(service) else stopService(service)
                    })
                    Text(app.text(R.string.persistent), Modifier.padding(start = 12.dp))
                }
            }
        }
    }

    @Composable private fun WakeTest() {
        if (app.latency >= 0) {
            Text(app.text(R.string.test_success), color = MaterialTheme.colorScheme.primary)
        }
        Text(app.text(R.string.test_hint))
        OutlinedButton({
            app.latency = -1
            app.send("test")
        }, enabled = app.connected && app.call == null) { Text(app.text(R.string.test)) }
    }

    @Composable private fun Home() {
        ConnectionCard()
        Text(app.text(R.string.dial), style = MaterialTheme.typography.titleLarge)
        if (app.phones.isEmpty()) Text(app.text(R.string.dial_hint))
        app.phones.forEach { (id, name) ->
            Button(
                { app.dial(id) },
                Modifier.fillMaxWidth(),
                enabled = app.connected && app.call == null && permitted(RECORD_AUDIO)
            ) { Text(name) }
        }
        HorizontalDivider()
        Text(app.text(R.string.recent), style = MaterialTheme.typography.titleLarge)
        if (app.recent.isEmpty()) Text(app.text(if (app.connected) R.string.no_calls else R.string.offline))
        val format = java.text.DateFormat.getDateTimeInstance(
            java.text.DateFormat.SHORT,
            java.text.DateFormat.SHORT,
            app.localized.resources.configuration.locales[0]
        )
        app.recent.forEach { item ->
            val result = when (item.optString("result")) {
                "missed" -> R.string.missed
                "declined" -> R.string.declined
                "answered" -> R.string.answered
                "answered_elsewhere" -> R.string.elsewhere
                "busy" -> R.string.busy_call
                "error" -> R.string.call_error
                "action" -> R.string.action_done
                else -> R.string.ended
            }
            val time = format.format(java.util.Date((item.optDouble("time") * 1000).toLong()))
            val direction = if (item.optBoolean("outgoing")) R.string.outgoing_call else R.string.incoming
            Column {
                Text(app.label(item, "title").ifBlank { item.optString("profile") }, style = MaterialTheme.typography.titleMedium)
                Text(time + " · " + app.text(direction) + " · " + app.text(result), style = MaterialTheme.typography.bodySmall)
            }
        }
        HorizontalDivider()
        OutlinedButton({ chooseTone() }, Modifier.fillMaxWidth()) { Text(app.text(R.string.choose_tone)) }
        Text(app.text(R.string.tone_hint), style = MaterialTheme.typography.bodySmall)
        OutlinedButton({ step = 3 }, Modifier.fillMaxWidth()) { Text(app.text(R.string.diagnostics)) }
        OutlinedButton({ step = 2 }, Modifier.fillMaxWidth()) { Text(app.text(R.string.permissions)) }
    }

    @Composable private fun PermissionRow(label: Int, ok: Boolean, click: () -> Unit) {
        OutlinedButton(click, Modifier.fillMaxWidth()) {
            Text("● ", color = if (ok) Color(0xff20aa78) else Color(0xffdf8135))
            Text(app.text(label))
        }
    }

    @Composable private fun CallingAccount() {
        val status = remember(revision) { app.callingAccountStatus() }
        val description = when (status) {
            AccountStatus.REGISTERED -> R.string.account_registered
            AccountStatus.AUTOMATIC -> R.string.account_automatic
            AccountStatus.UNAVAILABLE -> R.string.account_unavailable
        }
        Surface(
            modifier = Modifier.fillMaxWidth(),
            shape = MaterialTheme.shapes.medium,
            color = MaterialTheme.colorScheme.surfaceVariant
        ) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(app.text(R.string.account), style = MaterialTheme.typography.titleSmall)
                Text(app.text(description), style = MaterialTheme.typography.bodyMedium)
                if (status == AccountStatus.UNAVAILABLE) {
                    TextButton(onClick = {
                        app.refreshAccount()
                        revision++
                    }) { Text(app.text(R.string.account_retry)) }
                }
            }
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
        CallingAccount()
        PermissionRow(R.string.power, getSystemService(PowerManager::class.java).isIgnoringBatteryOptimizations(packageName)) {
            open(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, pkg)
        }
        Text(app.text(R.string.battery_hint))
        if (Build.VERSION.SDK_INT >= 31) PermissionRow(R.string.bluetooth, permitted(BLUETOOTH_CONNECT)) { ask.launch(BLUETOOTH_CONNECT) }
        PermissionRow(R.string.dnd, manager.isNotificationPolicyAccessGranted) { open(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS) }
    }
}
