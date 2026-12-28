package uk.vsnet.callbridge.network
import java.util.concurrent.TimeUnit
import okhttp3.*
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject

object Transport {
    val client = OkHttpClient.Builder().connectTimeout(
        6,
        TimeUnit.SECONDS
    ).pingInterval(22, TimeUnit.SECONDS).followRedirects(false).followSslRedirects(false).build()
    val lan = client.newBuilder().connectTimeout(1500, TimeUnit.MILLISECONDS).readTimeout(1500, TimeUnit.MILLISECONDS).build()
    fun origin(url: String): String {
        val parsed = url.toHttpUrl()
        require(
            parsed.isHttps && parsed.username.isEmpty() && parsed.password.isEmpty() && parsed.encodedPath == "/" && parsed.query == null &&
                parsed.fragment == null
        )
        return parsed.toString().trimEnd('/')
    }
    fun request(url: String, token: String) = Request.Builder().url(url).header("Authorization", "Bearer $token").build()
    fun pair(url: String, code: String): JSONObject {
        val body = JSONObject().put("code", code).toString().toRequestBody("application/json".toMediaType())
        val request = Request.Builder().url(origin(url) + "/api/callbridge/pair/exchange").post(body).build()
        return client.newCall(request).execute().use {
            require(it.isSuccessful)
            val d = JSONObject(it.body!!.string())
            for (k in listOf("device_id", "wake_secret", "token", "notify")) require(d.getString(k).isNotBlank())
            for (k in listOf("internal_url", "external_url")) if (d.optString(k).isNotBlank()) origin(d.getString(k))
            d
        }
    }
}
