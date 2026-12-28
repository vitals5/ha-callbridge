package uk.vsnet.callbridge.wake
import java.security.MessageDigest
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

object Envelope {
    fun verify(key: String, id: String, ts: String, nonce: String, sig: String, now: Long, seen: Map<String, Long>): Boolean {
        val epoch = ts.toLongOrNull() ?: return false
        if (epoch !in now - 60..now + 60 || nonce in seen || nonce.length != 32 || id.length !in 1..64 || sig.length != 64) return false
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(key.toByteArray(), "HmacSHA256"))
        val expected = mac.doFinal("$id|$ts|$nonce".toByteArray()).joinToString("") { "%02x".format(it) }
        return MessageDigest.isEqual(expected.toByteArray(), sig.toByteArray())
    }
}
