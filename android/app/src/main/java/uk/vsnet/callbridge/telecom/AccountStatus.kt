package uk.vsnet.callbridge.telecom

enum class AccountStatus {
    REGISTERED,
    AUTOMATIC,
    UNAVAILABLE
}

internal fun accountStatus(registrationSubmitted: Boolean, check: () -> Boolean?): AccountStatus {
    // Older Android versions cannot confirm ownership without unrelated phone permissions.
    val registered = try {
        check()
    } catch (_: RuntimeException) {
        null
    }
    return when (registered) {
        true -> AccountStatus.REGISTERED
        false -> AccountStatus.UNAVAILABLE
        null -> if (registrationSubmitted) AccountStatus.AUTOMATIC else AccountStatus.UNAVAILABLE
    }
}
