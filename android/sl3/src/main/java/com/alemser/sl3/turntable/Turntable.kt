package com.alemser.sl3.turntable

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Wire
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.decodeFromJsonElement
import java.io.IOException

/** The model name the SL-3's bridge answers discovery with (devices/sl3/firmware/device.py, NAME). */
const val MODEL = "sl3"

/**
 * The turntable's state, as its bridge publishes it (devices/sl3/docs/plan.md, "What the bridge publishes"): each
 * field null while the bridge doesn't know it.
 */
@Serializable
data class TurntableState(
    /** `standby`: the bridge answers (it has a supply of its own) and the turntable's power switch is off. */
    val power: String? = null,
    /**
     * `stopped` (arm at rest), `starting` (arm on its way to the record), `playing`, `paused` (cueing up), `searching`
     * (stylus up, the arm on its way to another place on the record) or `returning`.
     */
    val transport: String? = null,
    val arm: Arm? = null,
    val record: Record? = null,
    /** 33 (for 33⅓) or 45. */
    val speedRpm: Int? = null,
    /** The speed the bridge holds: `33`, `45`, or `auto` while the turntable's own selector decides. */
    val speedSelect: String? = null,
    val repeat: Boolean? = null,
    val media: Media? = null,
    val stylus: Stylus? = null,
) {
    val known get() = transport != null || arm != null || record != null || speedRpm != null || repeat != null || media != null || stylus != null

    val off get() = power == STANDBY

    /** The platter turns from the moment the arm leaves its rest until it is back. */
    val turning get() = transport != null && transport != STOPPED
}

/**
 * Where the stylus is: its distance from the spindle, counted from the arm motor's pulses. [seek] is true when the
 * bridge can send the arm to a radius (its own route `/arm`), which takes the key lines and the pulses both.
 */
@Serializable
data class Arm(val radiusMm: Float? = null, val seek: Boolean? = null)

/** How long the stylus has been down on this side, in seconds: the bridge counts it, a turntable has no clock. */
@Serializable
data class Media(val elapsedS: Int? = null)

/**
 * The stylus's hours, counted by the bridge from the turntable's own "playing" line (devices/sl3/firmware/stylus.py):
 * [downS] on the stylus fitted now, which the owner sets; [totalS] since the bridge went in, never set back.
 */
@Serializable
data class Stylus(val downS: Long? = null, val totalS: Long? = null) {
    val hours get() = downS?.let { it / 3600f }
}

/** What the turntable's own sensors say is on the platter: a record or not, and its diameter (30, 25 or 17 cm). */
@Serializable
data class Record(val on: Boolean? = null, val sizeCm: Int? = null)

const val STANDBY = "standby"
const val STOPPED = "stopped"
const val STARTING = "starting"
const val PLAYING = "playing"
const val PAUSED = "paused"
const val RETURNING = "returning"
const val SEARCHING = "searching"

/** The state out of one `/events` message; an unreadable one counts as nothing known. */
fun turntableState(json: JsonObject): TurntableState = try {
    Wire.decodeFromJsonElement(json)
} catch (_: SerializationException) {
    TurntableState()
} catch (_: IllegalArgumentException) {
    TurntableState()
}

/** The keys this bridge lists: the app draws the turntable's four and leaves out of reach what isn't there. */
class Keys(private val keys: Set<String>) {
    constructor(description: Description) : this(description.controls.flatMap { g -> g.keys.map { it.key } }.toSet())

    fun has(key: String) = key in keys
}

/** Where the stylus is with the arm on its rest: 151.5 mm from the spindle. Chosen to look right, not measured yet. */
const val REST_MM = 151.5f

/** Where the keys go: to the turntable's bridge ([BridgeLink]), or to a test's own. */
interface Link {
    suspend fun press(key: String)

    /** Sets the hours on the stylus fitted now. */
    suspend fun stylusHours(hours: Float)

    /** Lifts the stylus, takes the arm to [place] and lowers it there. */
    suspend fun seek(place: Place)
}

/** The turntable's bridge: the contract's keys, and the SL-3's own route for the stylus's hours. */
class BridgeLink(private val client: BridgeClient) : Link {
    override suspend fun press(key: String) = client.press(key)

    override suspend fun stylusHours(hours: Float) = client.own("/stylus?hours=$hours")

    override suspend fun seek(place: Place) = client.own(when (place) {
        is Place.Radius -> "/arm?radius_mm=${Math.round(place.mm * 10) / 10f}"
        is Place.Pulses -> "/arm?pulses=${place.count}"
    })
}

/** What the turntable was last told, in the words printed on its keys. */
val SAID: Map<String, String> = mapOf("play" to "START", "stop" to "STOP", "cue" to "CUEING", "repeat" to "REPEAT",
    "step_in" to "STEP IN", "step_out" to "STEP OUT", "search_in" to "SEARCH IN", "search_out" to "SEARCH OUT",
    "speed_auto" to "AUTO", "speed_33" to "33", "speed_45" to "45")

/** What [Remote.pressing] holds while the stylus's hours are being set, or the arm sent somewhere: not the turntable's keys. */
const val STYLUS = "stylus_hours"
const val ARM = "arm"

/** Ends a search (devices/sl3/firmware/control.py). */
const val SEARCH_END = "search_end"

/** A key that went out, and when (ms since the epoch). */
data class Sent(val key: String, val atMs: Long)

/**
 * The keys to the turntable, one request at a time: the bridge holds the key's line for a moment and answers "busy"
 * to a second one. A key touched while another is going out is dropped. [last] is the last key the bridge took.
 */
class Remote(private val link: Link, private val scope: CoroutineScope, private val now: () -> Long = System::currentTimeMillis) {
    private val line = Mutex()
    private var held: CompletableDeferred<Unit>? = null

    var pressing by mutableStateOf<String?>(null)
        private set

    var last by mutableStateOf<Sent?>(null)
        private set

    var error by mutableStateOf<String?>(null)
        private set

    fun press(key: String) {
        if (pressing != null) return
        pressing = key
        error = null
        scope.launch {
            try {
                line.withLock { link.press(key) }
                last = Sent(key, now())
            } catch (e: IOException) {
                error = e.message ?: "The turntable's bridge didn't answer"
            } finally {
                pressing = null
            }
        }
    }

    /**
     * A key held down: the arm searches from here until [letGo]. The end always goes out, even when the start's answer was
     * lost on the way; should the end be lost too, the bridge lets go by itself after some seconds.
     */
    fun hold(key: String) {
        if (pressing != null) return
        pressing = key
        error = null
        val released = CompletableDeferred<Unit>().also { held = it }
        scope.launch {
            try {
                line.withLock {
                    try {
                        link.press(key)
                        last = Sent(key, now())
                        released.await()
                    } finally {
                        withContext(NonCancellable) { link.press(SEARCH_END) }
                    }
                }
            } catch (e: IOException) {
                error = e.message ?: "The turntable's bridge didn't answer"
            } finally {
                pressing = null
            }
        }
    }

    /** The finger is off the key that [hold] pressed. */
    fun letGo() {
        held?.complete(Unit)
    }

    /**
     * Sets the hours on the stylus fitted now (0: a new one). Takes its turn with the
     * keys; the new figure comes back in the state.
     */
    fun stylusHours(hours: Float) {
        if (pressing != null) return
        pressing = STYLUS
        error = null
        scope.launch {
            try {
                line.withLock { link.stylusHours(hours) }
            } catch (e: IOException) {
                error = e.message ?: "The turntable's bridge didn't answer"
            } finally {
                pressing = null
            }
        }
    }

    /** Sends the arm to [place]. Takes its turn with the keys; the arm's travel shows in the state. */
    fun seek(place: Place) {
        if (pressing != null) return
        pressing = ARM
        error = null
        scope.launch {
            try {
                line.withLock { link.seek(place) }
            } catch (e: IOException) {
                error = e.message ?: "The turntable's bridge didn't answer"
            } finally {
                pressing = null
            }
        }
    }

    /** For the pictures: as if [key] had gone out at [atMs]. */
    internal fun preset(key: String, atMs: Long) {
        last = Sent(key, atMs)
    }
}
