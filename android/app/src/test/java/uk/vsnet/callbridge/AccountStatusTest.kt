package uk.vsnet.callbridge

import org.junit.Assert.assertEquals
import org.junit.Test
import uk.vsnet.callbridge.telecom.AccountStatus
import uk.vsnet.callbridge.telecom.accountStatus

class AccountStatusTest {
    @Test fun lookupConfirmsCurrentRegistration() {
        assertEquals(AccountStatus.REGISTERED, accountStatus(true) { true })
        assertEquals(AccountStatus.REGISTERED, accountStatus(false) { true })
        assertEquals(AccountStatus.UNAVAILABLE, accountStatus(true) { false })
    }

    @Test fun legacyAndroidUsesRegistrationResult() {
        assertEquals(AccountStatus.AUTOMATIC, accountStatus(true) { null })
        assertEquals(AccountStatus.UNAVAILABLE, accountStatus(false) { null })
    }

    @Test fun deniedLookupDoesNotRequirePhonePermissions() {
        assertEquals(AccountStatus.AUTOMATIC, accountStatus(true) { throw SecurityException() })
        assertEquals(AccountStatus.UNAVAILABLE, accountStatus(false) { throw SecurityException() })
    }
}
