package com.alemser.sl3.turntable

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Wire
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.decodeFromJsonElement
import java.io.IOException

/** The model name the SL-3's bridge answers discovery with (devices/sl3/firmware/device.py, NAME). */
const val MODEL = "sl3"

/**
 * The turntable's state, as its bridge will publish it once the wires are in (devices/sl3/docs/plan.md, "What the
 * bridge publishes"): each field null while the bridge doesn't know it. There is no `power` to read: the SL-3's switch
 * cuts the bridge too, so a bridge that answers is a turntable that is on.
 */
@Serializable
data class TurntableState(
    /**
     * `stopped` (arm at rest), `starting` (arm on its way to the record), `playing`, `paused` (cueing up), `searching`
     * (stylus up, the arm on its way to another place on the record) or `returning`.
     */
    val transport: String? = null,
    val arm: Arm? = null,
    val record: Record? = null,
    /** 33 (for 33⅓) or 45. */
    val speedRpm: Int? = null,
    val repeat: Boolean? = null,
    val media: Media? = null,
    val stylus: Stylus? = null,
) {
    val known get() = transport != null || arm != null || record != null || speedRpm != null || repeat != null || media != null || stylus != null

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

/** Where the keys go: to the turntable's bridge, or to the turntable inside the app (Demo.kt). */
interface Link {
    suspend fun press(key: String)

    /** Sets the hours on the stylus fitted now. */
    suspend fun stylusHours(hours: Float)

    /** Lifts the stylus, takes the arm to [radiusMm] from the spindle and lowers it there. */
    suspend fun seek(radiusMm: Float)
}

/** The turntable's bridge: the contract's keys, and the SL-3's own route for the stylus's hours. */
class BridgeLink(private val client: BridgeClient) : Link {
    override suspend fun press(key: String) = client.press(key)

    override suspend fun stylusHours(hours: Float) = client.own("/stylus?hours=$hours")

    override suspend fun seek(radiusMm: Float) = client.own("/arm?radius_mm=${Math.round(radiusMm * 10) / 10f}")
}

/** What the turntable was last told, in the words printed on its keys. */
val SAID: Map<String, String> = mapOf("play" to "START", "stop" to "STOP", "cue" to "CUEING", "repeat" to "REPEAT")

/** What [Remote.pressing] holds while the stylus's hours are being set, or the arm sent somewhere: not the turntable's keys. */
const val STYLUS = "stylus_hours"
const val ARM = "arm"

/** A key that went out, and when (ms since the epoch). */
data class Sent(val key: String, val atMs: Long)

/**
 * The keys to the turntable, one request at a time: the bridge holds the key's line for a moment and answers "busy"
 * to a second one. A key touched while another is going out is dropped. [last] is the last key the bridge took.
 */
class Remote(private val link: Link, private val scope: CoroutineScope, private val now: () -> Long = System::currentTimeMillis) {
    private val line = Mutex()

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

    /** Sends the arm to [radiusMm] from the spindle. Takes its turn with the keys; the arm's travel shows in the state. */
    fun seek(radiusMm: Float) {
        if (pressing != null) return
        pressing = ARM
        error = null
        scope.launch {
            try {
                line.withLock { link.seek(radiusMm) }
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
