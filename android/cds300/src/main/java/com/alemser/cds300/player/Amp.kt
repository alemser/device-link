package com.alemser.cds300.player

import com.alemser.amplink.core.BridgeError
import com.alemser.amplink.core.Wire
import com.alemser.amplink.core.looksLikeOceano
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.Call
import okhttp3.Callback
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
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
 * The play that waits for the amplifier (devices/cds300/firmware/autoplay.py): the player's bridge turns the MR 780 on
 * and holds the music through the valves' warm-up, on the bridge's own settings. Outside the DeviceLink contract, on
 * routes the CD-S300's bridge has for this app (docs/contract-v2.md, "A device's own page").
 */

/** The bridge's own settings (settings.py): what a play does with the MR 780. Both off on a new player. */
@Serializable
data class PlayerSettings(val ampPower: Boolean = false, val ampInput: Boolean = false)

/** In the state while the bridge waits for the amp: `power`, `warmup` (with the countdown) or `input`. */
@Serializable
data class Hold(val step: String? = null, val warmupS: Int? = null)

/** What the person is asked when the amp is on another input: someone may be listening to it. */
@Serializable
data class Ask(
    val inputId: String? = null,
    /** The owner's name for the input the amp is on, "Rega Planar 2". */
    val input: String? = null,
    val cdInput: String? = null,
    val cdInputName: String? = null,
    /** The MR 780's bridge's address: the Oceano that listens to this amp is the one whose rig reads it. */
    val ampIp: String? = null,
)

/** The line the panel shows while the bridge waits for the amp. */
fun holdLine(hold: Hold): String = when (hold.step) {
    "power" -> "Turning the MR 780 on…"
    "warmup" -> "Warming up the MR 780" + (hold.warmupS?.let { " · $it s" } ?: "…")
    "input" -> "Switching the MR 780 to the CD…"
    else -> "Waiting for the MR 780…"
}

/** The player's bridge's own routes. Errors come back as [BridgeError] with the bridge's message, which is for people. */
class PlayerRoutes(private val host: String, private val http: OkHttpClient = HTTP) {
    suspend fun settings(): PlayerSettings = read(ok(http.call(request("/settings").build())))

    /** Only what changes; answers the whole of it as saved. */
    suspend fun change(settings: PlayerSettings): PlayerSettings {
        val body = Wire.encodeToString(PlayerSettings.serializer(), settings).toRequestBody(JSON)
        return read(ok(http.call(request("/settings").patch(body).build())))
    }

    /**
     * Play, through the bridge's wait for the amp: null when it played or the wait began, or the [Ask] when the amp is
     * on another input. [switch] is the person's (or the Oceano's) yes: put the amp on the CD's input.
     */
    suspend fun play(switch: Boolean = false): Ask? {
        val path = "/control?target=key&name=play" + if (switch) "&switch=1" else ""
        val (code, body) = http.call(request(path).post(ByteArray(0).toRequestBody()).build())
        if (code == 409) return read<Ask>(body)
        ok(code to body)
        return null
    }

    private fun request(path: String) = Request.Builder().url("http://$host$path")

    private fun ok(answer: Pair<Int, String>): String {
        val (code, body) = answer
        if (code == 404) throw BridgeError(OLD_FIRMWARE)
        if (code !in 200..299) throw BridgeError(errorOf(body) ?: "The player's bridge answered $code")
        return body
    }

    private companion object {
        val HTTP: OkHttpClient = OkHttpClient.Builder().connectTimeout(5, TimeUnit.SECONDS).callTimeout(15, TimeUnit.SECONDS).build()
        val JSON = "application/json".toMediaType()
        const val OLD_FIRMWARE = "The player's bridge doesn't know this yet: update its firmware below."
    }
}

/** What the Oceano that listens to the MR 780 hears: there is none on the Wi-Fi, nothing, or something playing. */
sealed interface Heard {
    data object NoOceano : Heard
    data object Quiet : Heard
    data class Playing(val what: String?) : Heard
}

/**
 * Asks the Oceanos found on the Wi-Fi (core's OceanoFinder) whether music is playing on the MR 780. Only the board
 * whose groove-rig reads that amp counts (`GET :7075/observe/amplifier`, its `url` at the amp's bridge): another board
 * hears another amp. Then that board's `/status` (`playback.active`). Nothing to set: with no such board on the Wi-Fi,
 * the app asks the person instead.
 */
class Listener(private val http: OkHttpClient = HTTP) {
    /** Whether an Oceano answers at [base], such as `http://192.168.178.125:7073` (for core's OceanoFinder). */
    suspend fun isOceano(base: String): Boolean = try {
        looksLikeOceano(ok(http.call(Request.Builder().url("$base/status").build())))
    } catch (_: IOException) {
        false
    } catch (_: IllegalArgumentException) {
        false               // not an address OkHttp takes
    }

    suspend fun heard(oceanos: Collection<String>, ampIp: String?): Heard {
        if (ampIp == null) return Heard.NoOceano
        for (base in oceanos) {
            val host = base.toHttpUrlOrNull()?.host ?: continue
            try {
                if (!listensTo(ok(http.call(Request.Builder().url("http://$host:$RIG_PORT/observe/amplifier").build())), ampIp)) continue
                return heardIn(ok(http.call(Request.Builder().url("$base/status").build())))
            } catch (_: IOException) {
                continue
            }
        }
        return Heard.NoOceano
    }

    private fun ok(answer: Pair<Int, String>): String {
        if (answer.first !in 200..299) throw IOException("It answered ${answer.first}")
        return answer.second
    }

    private companion object {
        /** groove-rig's port on the board (groove-rig, internal/config: api.listen_addr). */
        const val RIG_PORT = 7075

        /** Chosen: the board answers in well under a second at home; the person is waiting on the answer. */
        val HTTP: OkHttpClient = OkHttpClient.Builder().callTimeout(3, TimeUnit.SECONDS).build()
    }
}

/** Whether groove-rig's `/observe/amplifier` reads the amp's bridge at [ampIp] (`"url": "http://<ip>/events"`). */
fun listensTo(observe: String, ampIp: String): Boolean = try {
    val url = Wire.parseToJsonElement(observe).jsonObject["url"]?.jsonPrimitive?.content
    url?.toHttpUrlOrNull()?.host == ampIp
} catch (_: SerializationException) {
    false
} catch (_: IllegalArgumentException) {
    false
}

/** What the Oceano's `/status` says is playing: `playback.active`, with the title and artist when it has named them. */
fun heardIn(status: String): Heard = try {
    val playback = Wire.parseToJsonElement(status).jsonObject["playback"] as? JsonObject
    if (playback?.get("active")?.jsonPrimitive?.booleanOrNull != true) {
        Heard.Quiet
    } else {
        fun text(key: String) = playback[key]?.jsonPrimitive?.takeIf { it.isString }?.content?.takeIf { it.isNotBlank() }
        Heard.Playing(listOfNotNull(text("title"), text("artist")).joinToString(" · ").ifEmpty { null })
    }
} catch (_: SerializationException) {
    throw IOException("The Oceano answered something this app cannot read")
} catch (_: IllegalArgumentException) {
    throw IOException("The Oceano answered something this app cannot read")
}

private inline fun <reified T> read(body: String): T = try {
    Wire.decodeFromString<T>(body)
} catch (_: SerializationException) {
    throw BridgeError("Couldn't read the player's bridge's answer")
} catch (_: IllegalArgumentException) {
    throw BridgeError("Couldn't read the player's bridge's answer")
}

private fun errorOf(body: String): String? = try {
    Wire.parseToJsonElement(body).jsonObject["error"]?.jsonPrimitive?.content
} catch (_: SerializationException) {
    null
} catch (_: IllegalArgumentException) {
    null
}

/** One request: its status and body, whatever the status; [IOException] when nothing answered. */
private suspend fun OkHttpClient.call(request: Request): Pair<Int, String> = suspendCancellableCoroutine { waiting ->
    val call = newCall(request)
    waiting.invokeOnCancellation { call.cancel() }
    call.enqueue(object : Callback {
        override fun onFailure(call: Call, e: IOException) {
            if (waiting.isActive) waiting.resumeWithException(e)
        }

        override fun onResponse(call: Call, response: Response) {
            val outcome = runCatching { response.use { it.code to (it.body?.string().orEmpty()) } }
            if (waiting.isActive) outcome.fold(waiting::resume, waiting::resumeWithException)
        }
    })
}
