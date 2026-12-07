package com.alemser.kx393.deck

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

/** The model name the KX-393's bridge answers discovery with (devices/kx393/firmware/device.py, NAME). */
const val MODEL = "kx393"

/**
 * The deck's state, as its bridge publishes it. Today the bridge reads nothing (devices/kx393/firmware/ponte.py: no
 * state reader yet), so every field is null and the app shows nothing as known. The fields are the ones the plan
 * names (devices/kx393/docs/plan.md): once the reader publishes them, the display lights up with no change here.
 */
@Serializable
data class DeckState(
    val power: String? = null,
    /** `playing`, `stopped`, `rewinding`, `fast_forward`, `recording`, `rec_pause`... as the reader will name them. */
    val transport: String? = null,
    /** The tape counter, 0000 to 9999. */
    val counter: Int? = null,
    /** `normal`, `chrome` or `metal`. */
    val tape: String? = null,
    /** `off`, `b`, `c` or `mpx`. */
    val dolby: String? = null,
) {
    val on get() = power == "on"
    val known get() = power != null || transport != null || counter != null
}

/** The state out of one `/events` message; an unreadable one counts as nothing known. */
fun deckState(json: JsonObject): DeckState = try {
    Wire.decodeFromJsonElement(json)
} catch (_: SerializationException) {
    DeckState()
} catch (_: IllegalArgumentException) {
    DeckState()
}

/** The keys this bridge lists: the app draws the whole panel and leaves out of reach what isn't there. */
class Keys(description: Description) {
    private val keys: Set<String> = description.controls.flatMap { g -> g.keys.map { it.key } }.toSet()

    fun has(key: String) = key in keys
}

/** What the deck was last told, as the display says it: ASCII, 16 at most (the dot-matrix line). */
val SAID: Map<String, String> = mapOf(
    "power_toggle" to "STANDBY/ON", "play" to "PLAY", "stop" to "STOP", "rewind" to "<< REW", "fast_forward" to "FF >>",
    "previous" to "<< SEARCH", "next" to "SEARCH >>", "intro_scan_back" to "< INTRO SCAN", "intro_scan_forward" to "INTRO SCAN >",
    "record" to "REC/PAUSE", "rec_mute" to "REC MUTE", "counter_reset" to "COUNTER 0000",
)

/** A key that went out, and when (ms since the epoch). */
data class Sent(val key: String, val atMs: Long)

/**
 * The keys to the deck, one request at a time: the bridge answers "busy" to a second one, and its IR repeats each
 * frame (devices/kx393/firmware/ir.py). A key touched while another is going out is dropped. [last] is the last key
 * the bridge took: with no state to read, the only thing the app knows for sure.
 */
class Remote(private val client: BridgeClient, private val scope: CoroutineScope, private val now: () -> Long = System::currentTimeMillis) {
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
                line.withLock { client.press(key) }
                last = Sent(key, now())
            } catch (e: IOException) {
                error = e.message ?: "The deck's bridge didn't answer"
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
