package uk.vsnet.callbridge

import android.app.Activity
import android.app.Instrumentation
import android.content.Intent
import android.graphics.Bitmap
import android.os.Bundle
import android.os.SystemClock
import org.json.JSONObject
import uk.vsnet.callbridge.ui.IncomingCallActivity

/** Render a local fixture on an isolated emulator without dialing a device. */
class CallScreenCheck : Instrumentation() {
    override fun onCreate(arguments: Bundle?) {
        super.onCreate(arguments)
        start()
    }

    override fun onStart() {
        waitForIdleSync()
        val app = targetContext.applicationContext as BridgeApp
        val fixture = context.assets.open("call.json").bufferedReader().use { JSONObject(it.readText()) }
        runOnMainSync {
            app.locale = "de"
            app.connected = true
            app.call = fixture
        }
        val intent = Intent(targetContext, IncomingCallActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        val activity = startActivitySync(intent)
        waitForIdleSync()
        SystemClock.sleep(2000)
        val image = checkNotNull(uiAutomation.takeScreenshot())
        targetContext.openFileOutput("call.png", 0).use { check(image.compress(Bitmap.CompressFormat.PNG, 100, it)) }
        val pixels = IntArray(image.width * image.height)
        image.getPixels(pixels, 0, image.width, 0, 0, image.width, image.height)
        check(pixels.count { it == 0xFFC62828.toInt() } > pixels.size / 100)
        runOnMainSync { activity.finish() }
        finish(Activity.RESULT_OK, Bundle())
    }
}
