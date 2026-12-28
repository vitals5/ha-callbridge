package uk.vsnet.callbridge.ui

internal fun initialStep(deviceId: String?, completedDevice: String?, pairingLink: Boolean, restoredStep: Int?): Int = when {
    deviceId.isNullOrBlank() || pairingLink -> 1
    restoredStep != null && restoredStep in 1..3 -> restoredStep
    deviceId == completedDevice -> 0
    else -> 3
}
