package uk.vsnet.callbridge.wake
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import uk.vsnet.callbridge.BridgeApp
import uk.vsnet.callbridge.R
import uk.vsnet.callbridge.telecom.foreground
import uk.vsnet.callbridge.ui.MainActivity

class SocketService : Service() {
    override fun onBind(intent: Intent?) = null
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        foreground(
            43,
            R.string.persistent,
            MainActivity::class.java,
            if (Build.VERSION.SDK_INT >=
                34
            ) {
                ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE
            } else {
                0
            }
        )
        val app = application as BridgeApp
        app.persistent = true
        app.connect()
        return START_STICKY
    }
    override fun onDestroy() {
        val app = application as BridgeApp
        app.persistent = false
        app.idle()
        super.onDestroy()
    }
}
