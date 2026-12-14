package com.alemser.kx393.deck

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.alemser.amplink.core.AmpGate
import com.alemser.amplink.core.Ask
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Heard
import com.alemser.amplink.core.Play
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
 * The deck's state, as its bridge publishes it (devices/kx393/firmware/deck.py): power, transport and the counter,
 * each null while the bridge doesn't know it. The tape type and Dolby are not read yet.
 */
@Serializable
data class DeckState(
    val power: String? = null,
    /** `stopped`, `playing`, `fast_forward`, `rewinding`, `winding` (direction unknown), `rec_pause` or `recording`. */
    val transport: String? = null,
    /** The tape counter, 0000 to 9999. */
    val counter: Int? = null,
    /** `normal`, `chrome` or `metal`. */
    val tape: String? = null,
    /** `off`, `b`, `c` or `mpx`. */
    val dolby: String? = null,
    /** While the deck is held, stopped, for an amplifier's warm-up (docs/contract-v2.md, Hold); null otherwise. */
    val hold: Hold? = null,
) {
    val on get() = power == "on"
    val known get() = power != null || transport != null || counter != null
}

/** Who holds the deck: the amp's bridge, by its discovery name. */
@Serializable
data class Hold(val by: String? = null)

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
 *
 * A play is the same key as from anywhere else. Before it, the app looks at the amp the deck is linked to ([gate],
 * core's AmpGate): on, and on another input, it is not switched without knowing. [listen] tells what the Oceano that
 * listens to the amp hears: nothing playing, and the amp is switched to the deck; something playing, and [notice]
 * says so and nothing changes; no such Oceano, and [question] asks the person. An amp in standby is not this app's
 * business: the bridges settle the waiting between themselves.
 */
class Remote(
    private val client: BridgeClient,
    private val scope: CoroutineScope,
    private val now: () -> Long = System::currentTimeMillis,
    private val gate: AmpGate? = null,
    private val listen: suspend (Ask) -> Heard = { Heard.NoOceano },
) {
    private val line = Mutex()

    /** The amp is on another input and no Oceano could tell whether anything plays: switch it to the deck? */
    var question by mutableStateOf<Ask?>(null)
        private set

    /** Something plays on the amp's other input: the play was left undone, and this says why. */
    var notice by mutableStateOf<String?>(null)
        private set

    /** The person's answer to [question]. */
    fun answer(switch: Boolean) {
        val ask = question
        question = null
        if (switch && ask != null) press(PLAY, ask)
    }

    fun dismiss() {
        notice = null
    }

    var pressing by mutableStateOf<String?>(null)
        private set

    var last by mutableStateOf<Sent?>(null)
        private set

    var error by mutableStateOf<String?>(null)
        private set

    fun press(key: String) = press(key, switch = null)

    /** [switch]: the person said to switch the amp; otherwise a play looks at the amp first. */
    private fun press(key: String, switch: Ask?) {
        if (pressing != null) return
        pressing = key
        error = null
        notice = null
        question = null
        scope.launch {
            try {
                line.withLock {
                    val way = when {
                        key != PLAY || gate == null -> Play.Go
                        switch != null -> {
                            gate.switch(switch.amp)
                            Play.Go
                        }
                        else -> gate.ready(listen)
                    }
                    when (way) {
                        Play.Go -> {
                            client.press(key)
                            last = Sent(key, now())
                        }
                        is Play.Told -> notice = way.notice
                        is Play.Asked -> question = way.ask
                    }
                }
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

    private companion object {
        const val PLAY = "play"
    }
}
