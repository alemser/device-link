package com.alemser.mr780.amp

import com.alemser.amplink.core.BridgeError
import com.alemser.amplink.core.FoundBridge
import com.alemser.amplink.core.OnPlay
import com.alemser.amplink.core.Wire
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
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
import java.text.Normalizer
import java.util.concurrent.TimeUnit
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/*
 * What only this amp's bridge has, on routes of its own (devices/mr780/firmware: settings.py, journal.py, night.py;
 * GET /temperature and GET /board with the board): outside the DeviceLink contract, which allows a device its own (docs/contract-v2.md,
 * "A device's own page"). Each is read on demand, when its screen opens: the contract's rule 4 holds here too.
 */

@Serializable
data class Limits(@SerialName("warn_c") val warnC: Double = 55.0, @SerialName("hot_c") val hotC: Double = 65.0)

@Serializable
data class AmpSettings(
    /** The owner's names, by input id; an input not here keeps the amp's. */
    val inputs: Map<String, String> = emptyMap(),
    /** The DeviceLink bridge playing into each input, by its discovery name. */
    val links: Map<String, String> = emptyMap(),
    /** Line 1 during the warm-up; empty is the amp's own "MAGNAT  MR780". */
    val welcome: String = "",
    val temperature: Limits = Limits(),
    /** What a linked device starting to play does to an amp in standby (devices/mr780/firmware/wake.py). */
    @SerialName("on_play") val onPlay: OnPlay = OnPlay(),
    /** The meters on the display while music plays (devices/mr780/firmware/glass.py, meter.py). */
    val vu: Vu = Vu(),
    /**
     * The inputs besides PHONO with a turntable behind them: line 2 of the display shows the stylus's wear there too,
     * from the Oceano board (devices/mr780/firmware/stylus.py). Only [TURNTABLE_INPUTS].
     */
    val turntables: List<String> = emptyList(),
)

/** The inputs a turntable can play into besides PHONO (settings.py TURNTABLE_INPUTS): the analogue line inputs. */
val TURNTABLE_INPUTS = listOf("cd", "dvd", "aux1", "aux2", "tape", "line_in")

/** Whether line 2 shows the stylus's wear on [input]: PHONO always, and the inputs the owner chose. */
fun hasTurntable(settings: AmpSettings?, input: String) = input == "phono" || settings?.turntables?.contains(input) == true

/** The meters: on or off, and which model (a1, a3, b1: MeterLook.kt). */
@Serializable
data class Vu(val on: Boolean = false, val model: String = "a1")

@Serializable
data class Journal(
    @SerialName("on_s") val onS: Long = 0,
    @SerialName("valves_s") val valvesS: Long = 0,
    @SerialName("cold_starts") val coldStarts: Int = 0,
    @SerialName("valve_cold_starts") val valveColdStarts: Int = 0,
    val inputs: Map<String, Long> = emptyMap(),
)

@Serializable
data class SleepTimer(@SerialName("left_s") val leftS: Int? = null, val fade: Boolean = true)

/** The board's sensor over the last day: one reading every [everyS], oldest first. */
@Serializable
data class TemperatureLog(@SerialName("every_s") val everyS: Int = 300, val c: List<Double> = emptyList())

/**
 * What the interposer board reads besides the temperature (devices/mr780/firmware/board.py, GET /board): the standby
 * 5 V, the supply that stays on with the amp in standby and feeds its logic and the bridge. Now, and the lowest and
 * highest since the bridge last started.
 */
@Serializable
data class Supply(
    @SerialName("rail_v") val nowV: Double? = null,
    @SerialName("rail_min_v") val lowestV: Double? = null,
    @SerialName("rail_max_v") val highestV: Double? = null,
)

/** The bridge's own routes. Errors come back as [BridgeError] with the bridge's own message, which is for people. */
class OwnRoutes(private val host: String) {
    private val http = OkHttpClient.Builder()
        .connectTimeout(5, TimeUnit.SECONDS)
        .callTimeout(15, TimeUnit.SECONDS)
        .build()

    suspend fun settings(): AmpSettings = decode(get("/settings"))

    /** Only what changes, in the bridge's shape (settings.py); answers the whole of it as saved. */
    suspend fun change(changes: JsonObject): AmpSettings =
        decode(send(request("/settings").patch(changes.toString().toRequestBody(JSON)).build()))

    /** One `GET /state` (the contract's), for the heat alerts with the app closed. */
    suspend fun state(): AmpState = ampState(decode<JsonObject>(get("/state")))

    suspend fun journal(): Journal = decode(get("/journal"))

    suspend fun newValves(): Journal = decode(post("/journal?reset=valves"))

    /** The owner's estimate of the hours before the journal began: the valves', the amp's, or both. */
    suspend fun estimate(valvesH: Long?, onH: Long?): Journal = decode(post("/journal?" +
        listOfNotNull(valvesH?.let { "valves_h=$it" }, onH?.let { "on_h=$it" }).joinToString("&")))

    suspend fun sleep(): SleepTimer = decode(get("/sleep"))

    /** [minutes] 0 cancels. */
    suspend fun sleep(minutes: Int, fade: Boolean): SleepTimer =
        decode(post("/sleep?min=$minutes&fade=${if (fade) 1 else 0}"))

    suspend fun temperature(): TemperatureLog = decode(get("/temperature"))

    suspend fun supply(): Supply = decode(get("/board"))

    private suspend fun get(path: String) = send(request(path).build())

    private suspend fun post(path: String) = send(request(path).post(ByteArray(0).toRequestBody()).build())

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
                        if (it.code == 404) throw BridgeError(OLD_FIRMWARE)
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

/** A route this app needs that the bridge doesn't have: its firmware is older than the app. */
const val OLD_FIRMWARE = "The amp's bridge has older firmware: update it at the foot of the panel"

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

// ------------------------------------------------------------------------------------------------- the display's text

/** What the VFD can draw (devices/mr780/docs/protocol.md): ASCII 32 to 126, 16 to a line. */
const val DISPLAY_COLUMNS = 16

/**
 * [text] as the display can show it: accents taken off ("Café" → "Cafe"), anything else it can't draw dropped, at
 * most 16 characters. The bridge refuses the rest, so the app makes the text fit as it is typed.
 */
fun displayText(text: String): String =
    Normalizer.normalize(text, Normalizer.Form.NFD)
        .replace(Regex("\\p{Mn}+"), "")
        .map { if (it == 'ß') "ss" else it.toString() }.joinToString("")
        .filter { it.code in 32..126 }
        .take(DISPLAY_COLUMNS)

/** A line as the amp centres it: line 1 at rest. */
fun centred(text: String): String {
    val t = text.take(DISPLAY_COLUMNS)
    val left = (DISPLAY_COLUMNS - t.length) / 2
    return (" ".repeat(left) + t).padEnd(DISPLAY_COLUMNS)
}

// ------------------------------------------------------------------------------------------------------ the supply

enum class Rail { UNKNOWN, STEADY, DIPPED, LOW }

/**
 * Under this the standby supply counts as low. Chosen: 10 % under its nominal 5 V; the amp's own rests at 4.8 V
 * (devices/mr780/docs/measurements.md), and the bridge itself runs down to far less.
 */
const val SUPPLY_LOW_V = 4.5

/** The supply against [SUPPLY_LOW_V]: low now, or steady now after a dip under it since the bridge started. */
fun rail(supply: Supply?): Rail {
    val now = supply?.nowV ?: return Rail.UNKNOWN
    return when {
        now < SUPPLY_LOW_V -> Rail.LOW
        (supply.lowestV ?: now) < SUPPLY_LOW_V -> Rail.DIPPED
        else -> Rail.STEADY
    }
}

// -------------------------------------------------------------------------------------------------------- the heat

enum class Heat { UNKNOWN, NORMAL, WARM, HOT }

fun heat(temperatureC: Double?, limits: Limits): Heat = when {
    temperatureC == null -> Heat.UNKNOWN
    temperatureC >= limits.hotC -> Heat.HOT
    temperatureC >= limits.warnC -> Heat.WARM
    else -> Heat.NORMAL
}

/**
 * Whether a reading at [now] calls for a notification, after the last one went out at [told]: only on the way up, and
 * once per level; back under the warning, the next rise tells again. Returns the level to remember.
 */
fun alert(now: Heat, told: Heat): Pair<Boolean, Heat> = when {
    now == Heat.UNKNOWN -> false to told
    now == Heat.NORMAL -> false to Heat.NORMAL
    now.ordinal > told.ordinal -> true to now
    else -> false to told
}

// ---------------------------------------------------------------------------------------------------- the journal

/** "1 234 h" for long spans, "3 h 20 min", "12 min". */
fun hours(seconds: Long): String {
    val h = seconds / 3600
    val m = seconds % 3600 / 60
    return when {
        h >= 100 -> String.format(java.util.Locale.US, "%,d h", h).replace(',', ' ')
        h > 0 -> if (m > 0) "$h h $m min" else "$h h"
        else -> "$m min"
    }
}

/** The inputs by listening time, longest first, with each one's share of the total; inputs never played left out. */
fun shares(journal: Journal): List<Triple<String, Long, Float>> {
    val total = journal.inputs.values.sum().coerceAtLeast(1)
    return journal.inputs.filterValues { it > 0 }.entries.sortedByDescending { it.value }
        .map { Triple(it.key, it.value, it.value.toFloat() / total) }
}

// ------------------------------------------------------------------------------------------ devices on the network

/**
 * The inputs a device of [kind] (docs/contract-v2.md, `kind`) most likely plays into, best first: how the
 * app suggests where a device found on the network belongs.
 */
fun inputsFor(kind: String): List<String> = when (kind) {
    "cd_player" -> listOf("cd", "coax1", "opt1", "aux1")
    "tape_deck" -> listOf("tape")
    "turntable" -> listOf("phono")
    "tuner" -> listOf("aux1", "aux2", "line_in")
    "streamer" -> listOf("usb_audio", "opt1", "coax1", "opt2", "coax2", "aux1")
    "dac" -> listOf("aux1", "aux2", "line_in")
    else -> listOf("aux1", "aux2", "line_in", "dvd")
}

/** Kinds of device that play into no input: another amplifier is never a source for this one. */
private val NOT_SOURCES = setOf("amplifier")

/**
 * The devices found that could be offered an input: not linked yet, never the amp itself, never another amplifier.
 * Holding an input still lists every device on the network (InputEditor): this only decides what is suggested.
 */
fun offerable(found: List<FoundBridge>, settings: AmpSettings): List<FoundBridge> {
    val linked = settings.links.values.toSet()
    return found.filter { it.model != MODEL && it.kind !in NOT_SOURCES && it.name !in linked }
}

/**
 * For each device found and not linked yet, the first free input it most likely plays into: the suggestions the
 * Source screen offers in one touch. Inputs already linked are left out, and so are the devices the owner hid
 * ([hidden], their names): a suggestion that is not wanted does not stay on the page.
 */
fun suggestions(
    found: List<FoundBridge>, settings: AmpSettings, inputIds: Set<String>, hidden: Set<String> = emptySet(),
): List<Pair<FoundBridge, String>> {
    val taken = settings.links.keys.toMutableSet()
    return offerable(found, settings).filter { it.name !in hidden }.mapNotNull { device ->
        inputsFor(device.kind).firstOrNull { it in inputIds && it !in taken }?.let { input ->
            taken += input
            device to input
        }
    }
}

/** The devices the owner hid from the suggestions that are on the network now: what "show" brings back. */
fun hiddenNow(found: List<FoundBridge>, settings: AmpSettings, hidden: Set<String>): List<FoundBridge> =
    offerable(found, settings).filter { it.name in hidden }

/** The name a linked device gives its input: its full name, made to fit the display. */
fun nameFor(device: FoundBridge): String = displayText(device.title)
