package uk.vsnet.callbridge.telecom
import android.app.*
import android.content.*
import android.content.pm.ServiceInfo
import android.media.AudioAttributes
import android.media.AudioManager
import android.media.RingtoneManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.VibrationEffect
import android.os.Vibrator
import android.telecom.*
import androidx.core.app.NotificationCompat
import androidx.core.app.Person
import uk.vsnet.callbridge.BridgeApp
import uk.vsnet.callbridge.R
import uk.vsnet.callbridge.ui.IncomingCallActivity
import uk.vsnet.callbridge.wake.DeclineReceiver

var connection: Connection? = null
val Context.account get() = PhoneAccountHandle(ComponentName(this, Connections::class.java), "callbridge")
fun BridgeApp.registerAccount(): Boolean {
    val telecom = getSystemService(TelecomManager::class.java) ?: return false
    return try {
        val phone = PhoneAccount.builder(account, text(R.string.app_name))
            .setCapabilities(PhoneAccount.CAPABILITY_SELF_MANAGED)
            .build()
        telecom.registerPhoneAccount(phone)
        true
    } catch (_: RuntimeException) {
        false
    }
}

fun BridgeApp.callingAccountStatus(): AccountStatus {
    val telecom = getSystemService(TelecomManager::class.java) ?: return AccountStatus.UNAVAILABLE
    return accountStatus(registrationSubmitted) {
        if (Build.VERSION.SDK_INT >= 33) account in telecom.ownSelfManagedPhoneAccounts else null
    }
}

fun BridgeApp.incoming() {
    if (call?.optString("audio_mode") != "two_way") {
        notifyCall()
        return
    }
    runCatching {
        getSystemService(TelecomManager::class.java).addNewIncomingCall(account, Bundle().apply { putString("id", id) })
    }.onFailure { notifyCall() }
    val cid = id
    main.postDelayed({ if (cid == id && !active && connection == null) notifyCall() }, 650)
}
class Connections : ConnectionService() {
    override fun onCreateIncomingConnection(connectionManagerPhoneAccount: PhoneAccountHandle?, request: ConnectionRequest): Connection {
        val app = application as BridgeApp
        val call = app.call ?: return Connection.createFailedConnection(DisconnectCause(DisconnectCause.CANCELED))
        return object : Connection() {
            init {
                connectionProperties = PROPERTY_SELF_MANAGED
                setAudioModeIsVoip(true)
                setCallerDisplayName(app.label(call, "title"), TelecomManager.PRESENTATION_ALLOWED)
                setRinging()
            }
            override fun onShowIncomingCallUi() {
                app.notifyCall()
            }
            override fun onAnswer() {
                app.showCall(true)
            }
            override fun onReject() {
                app.end()
            }
            override fun onDisconnect() {
                app.end()
            }
            override fun onCallAudioStateChanged(state: CallAudioState) {
                app.engine?.mute = state.isMuted
            }
        }.also { connection = it }
    }
    override fun onCreateIncomingConnectionFailed(manager: PhoneAccountHandle?, request: ConnectionRequest) {
        (application as BridgeApp).notifyCall()
    }
}

const val RING = 41
private const val FLAGS = PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
fun BridgeApp.notifyCall() {
    val m = call ?: return
    if (active || m.optBoolean("outgoing")) return
    val notifications = getSystemService(NotificationManager::class.java)
    val tone = m.optString("ringtone")
    val localTone = if (tone == "device") vault.prefs.getString("localTone", null)?.let(Uri::parse) else null
    val pattern = m.optJSONArray("vibration")
    val vibration = ringPattern(LongArray(pattern?.length() ?: 0) { pattern!!.getLong(it) })
    val attrs = AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION_RINGTONE).build()
    val channel = "calls-v2-" + listOf(m.optString("profile"), tone, localTone, vibration.toList(), m.optBoolean("dnd")).hashCode()
    val uri = when {
        tone == "silent" -> null
        localTone != null -> localTone
        tone == "notification" -> RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
        tone == "alarm" -> RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
        tone.startsWith("content://media/") -> Uri.parse(tone)
        else -> RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)
    }
    notifications.createNotificationChannel(
        NotificationChannel(channel, text(R.string.incoming), NotificationManager.IMPORTANCE_HIGH).apply {
            setSound(uri, attrs)
            // The call owns the waveform so a notification update cannot truncate it.
            enableVibration(false)
            if (m.optBoolean("dnd") && notifications.isNotificationPolicyAccessGranted) setBypassDnd(true)
        }
    )
    fun open(answer: Boolean) = PendingIntent.getActivity(
        this,
        if (answer) 1 else 0,
        Intent(this, IncomingCallActivity::class.java).putExtra("answer", answer).putExtra("id", id),
        FLAGS
    )
    val decline = PendingIntent.getBroadcast(this, 2, Intent(this, DeclineReceiver::class.java).putExtra("id", id), FLAGS)
    val title = label(m, "title").ifBlank { text(R.string.app_name) }
    val builder = NotificationCompat.Builder(
        this,
        channel
    ).setSmallIcon(R.drawable.phone).setContentTitle(title).setContentText(label(m, "subtitle"))
        .setCategory(NotificationCompat.CATEGORY_CALL).setPriority(NotificationCompat.PRIORITY_MAX)
        .setOngoing(true).setOnlyAlertOnce(true).setTimeoutAfter(m.getLong("timeout_s") * 1000)
        .setContentIntent(open(false)).setFullScreenIntent(open(false), true)
    if (m.getString("audio_mode") == "two_way") {
        builder.setStyle(
            NotificationCompat.CallStyle.forIncomingCall(Person.Builder().setName(title).setImportant(true).build(), decline, open(true))
        )
    } else {
        builder.addAction(R.drawable.phone, text(if (m.optBoolean("wake_test")) R.string.close_test else R.string.reject), decline)
    }
    if (!notifications.areNotificationsEnabled() && !visible && connection == null) return
    val note = builder.build()
    note.flags = note.flags or Notification.FLAG_INSISTENT
    runCatching { notifications.notify(RING, note) }.onFailure { if (!visible) return }
    val settings = notifications.getNotificationChannel(channel)
    val allowed = notifications.currentInterruptionFilter == NotificationManager.INTERRUPTION_FILTER_ALL ||
        settings?.canBypassDnd() == true
    if (vibration.isNotEmpty() && allowed && notifications.areNotificationsEnabled() &&
        (settings?.importance ?: 0) >= NotificationManager.IMPORTANCE_DEFAULT &&
        getSystemService(AudioManager::class.java).ringerMode != AudioManager.RINGER_MODE_SILENT &&
        vibratingCall != id
    ) {
        runCatching {
            val motor = getSystemService(Vibrator::class.java)
            if (motor.hasVibrator()) {
                motor.vibrate(VibrationEffect.createWaveform(vibration, 0), attrs)
                vibratingCall = id
                val current = id
                main.postDelayed({ if (vibratingCall == current) stopVibration() }, m.getLong("timeout_s") * 1000)
            }
        }
    }
    if (visible) showCall(false)
    send("call.ringing")
}
fun BridgeApp.stopVibration() {
    if (vibratingCall.isEmpty()) return
    vibratingCall = ""
    runCatching { getSystemService(Vibrator::class.java).cancel() }
}
fun BridgeApp.stopRinging() {
    stopVibration()
    getSystemService(NotificationManager::class.java).cancel(RING)
    if (!active) {
        connection?.setDisconnected(DisconnectCause(DisconnectCause.LOCAL))
        connection?.destroy()
        connection = null
    }
}
fun Service.foreground(id: Int, key: Int, screen: Class<*>, type: Int) {
    val app = application as BridgeApp
    val channel = "service-$id"
    getSystemService(
        NotificationManager::class.java
    ).createNotificationChannel(NotificationChannel(channel, app.text(key), NotificationManager.IMPORTANCE_LOW))
    val tap = PendingIntent.getActivity(this, id, Intent(this, screen), FLAGS)
    val notification = NotificationCompat.Builder(
        this,
        channel
    ).setSmallIcon(R.drawable.phone).setContentTitle(app.text(key)).setContentIntent(tap).setOngoing(true).setSilent(true).build()
    if (Build.VERSION.SDK_INT >= 29) startForeground(id, notification, type) else startForeground(id, notification)
}
class CallService : Service() {
    override fun onBind(intent: Intent?) = null
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        foreground(
            42,
            R.string.active,
            IncomingCallActivity::class.java,
            when {
                Build.VERSION.SDK_INT >= 30 ->
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE or
                        ServiceInfo.FOREGROUND_SERVICE_TYPE_PHONE_CALL
                Build.VERSION.SDK_INT == 29 -> ServiceInfo.FOREGROUND_SERVICE_TYPE_PHONE_CALL
                else -> 0
            }
        )
        return START_NOT_STICKY
    }
}
