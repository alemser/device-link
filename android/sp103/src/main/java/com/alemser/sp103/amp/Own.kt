package com.alemser.sp103.amp

import com.alemser.amplink.core.BridgeError
import com.alemser.amplink.core.Wire
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.Call
import okhttp3.Callback
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/*
 * What only this amp's bridge has, on routes of its own (devices/sp103/firmware/settings.py): what its display
 * shows. Outside the DeviceLink contract, which allows a device its own (docs/contract-v2.md, "A device's own
 * page"); the same routes its web page at `/` uses. Read on demand, never polled.
 */

/**
 * One thing the owner may change, as the bridge describes it (`GET /settings/fields`): the bridge says what there is,
 * how it is typed and when it applies, so a setting added to the firmware shows up here without a new app.
 */
@Serializable
data class Field(
    /** Its key in `/settings`: "inputs.TUNER", "vu.on". */
    val id: String,
    /** `text` (a display line), `ip`, `bool`, `enum` or `int`. */
    val type: String,
    val label: String = "",
    val group: String = "",
    val hint: String? = null,
    /** The amp's own text, shown while the owner's is empty. */
    val placeholder: String? = null,
    val min: Int? = null,
    val max: Int? = null,
    /** For `enum`: the values, and what to call each. */
    val values: List<String> = emptyList(),
    val labels: List<String> = emptyList(),
    /** Shown only while these other settings have these values. */
    val `when`: Map<String, JsonElement> = emptyMap(),
) {
    fun applies(settings: JsonObject) = `when`.all { (id, value) -> settings[id] == value }
}

/** [fields] that apply now, by group, in the bridge's order. */
fun groups(fields: List<Field>, settings: JsonObject): List<Pair<String, List<Field>>> =
    fields.filter { it.applies(settings) }.groupBy { it.group }.toList()

/** The bridge's own routes. Errors come back as [BridgeError] with the bridge's own message, which is for people. */
class OwnRoutes(private val host: String) {
    private val http = OkHttpClient.Builder()
        .connectTimeout(5, TimeUnit.SECONDS)
        .callTimeout(15, TimeUnit.SECONDS)
        .build()

    /** Every setting by its id, flat. */
    suspend fun settings(): JsonObject = decode(send(request("/settings").build()))

    suspend fun fields(): List<Field> = decode(send(request("/settings/fields").build()))

    /** One `GET /state` of the bridge at this host: any DeviceLink device's, for the line a linked one shows. */
    suspend fun state(): AmpState = ampState(decode<JsonObject>(send(request("/state").build())))

    /** Only what changes; answers the whole of it as saved. The bridge applies it to the display at once. */
    suspend fun change(changes: JsonObject): JsonObject =
        decode(send(request("/settings").patch(changes.toString().toRequestBody(JSON)).build()))

    private fun request(path: String) = Request.Builder().url("http://$host$path")

    private suspend fun send(request: Request): String = suspendCancellableCoroutine { waiting ->
        val call = http.newCall(request)
        waiting.invokeOnCancellation { call.cancel() }
        call.enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) {
                if (waiting.isActive) waiting.resumeWithException(e)
            }

            override fun onResponse(call: Call, response: Response) {
                val outcome = runCatching {
                    response.use {
                        val body = it.body?.string().orEmpty()
                        if (!it.isSuccessful) throw BridgeError(errorOf(body) ?: "The amp's bridge answered ${it.code}")
                        body
                    }
                }
                if (waiting.isActive) outcome.fold(waiting::resume, waiting::resumeWithException)
            }
        })
    }

    private companion object {
        val JSON = "application/json".toMediaType()
    }
}

private inline fun <reified T> decode(body: String): T = try {
    Wire.decodeFromString<T>(body)
} catch (e: SerializationException) {
    throw BridgeError("Couldn't read the amp's answer")
} catch (e: IllegalArgumentException) {
    throw BridgeError("Couldn't read the amp's answer")
}

private fun errorOf(body: String): String? = try {
    Wire.parseToJsonElement(body).jsonObject["error"]?.jsonPrimitive?.content
} catch (_: Exception) {
    null
}
