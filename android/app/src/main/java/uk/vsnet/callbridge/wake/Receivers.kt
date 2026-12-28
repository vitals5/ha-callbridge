package uk.vsnet.callbridge.wake
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import org.json.JSONObject
import uk.vsnet.callbridge.BridgeApp

class CompanionBroadcastReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val app = context.applicationContext as BridgeApp
        if (intent.action != context.packageName + ".WAKE") return
        val key = app.device?.optString("wake_secret") ?: return
        val prefs = app.vault.prefs
        val nonces = JSONObject(prefs.getString("seen", "{}")!!)
        val now = System.currentTimeMillis() / 1000
        val recent = nonces.keys().asSequence().associateWith { nonces.getLong(it) }.filterValues { it >= now - 120 }
        fun value(name: String) = intent.getStringExtra(name).orEmpty()
        val nonce = value("nonce")
        if (!Envelope.verify(key, value("call_id"), value("ts_unix_s"), nonce, value("sig"), now, recent)) return
        if (!prefs.edit().putString("seen", JSONObject(recent + (nonce to now)).toString()).commit()) return
        val pending = goAsync()
        app.connect(true)
        app.main.postDelayed({ pending.finish() }, 8000)
    }
}
class DeclineReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val app = context.applicationContext as BridgeApp
        if (intent.getStringExtra("id") == app.id) app.end()
    }
}
