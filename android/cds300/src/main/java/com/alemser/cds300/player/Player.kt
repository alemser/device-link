package com.alemser.cds300.player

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

/** The model name the CD-S300's bridge answers discovery with (devices/cds300/firmware/device.py, NAME). */
const val MODEL = "cds300"

/**
 * The player's state, as its bridge publishes it (devices/cds300/firmware/ponte.py, State): what the display shows,
 * read by the Pico. Null means not known, never stopped or zero (docs/contract-v2.md, "For the app" 5).
 */
@Serializable
data class PlayerState(
    val power: String? = null,
    /** `playing`, `paused`, `stopped`, `loading` or `open` (the tray). */
    val transport: String? = null,
    val media: Media = Media(),
    val disc: Disc = Disc(),
    /** The display's 12 characters. */
    val lcd: List<String> = emptyList(),
    /** The 10 bytes behind the display's two icon grids, in hex. */
    val icons: String? = null,
    /** While the player is held for an amplifier's warm-up (docs/contract-v2.md, Hold); null otherwise. */
    val hold: Hold? = null,
) {
    val on get() = power == "on"
    val playing get() = transport == "playing"
    val paused get() = transport == "paused"
    val stopped get() = transport == "stopped"
    val open get() = transport == "open"
    val hasDisc get() = transport in setOf("playing", "paused", "stopped")

    /** The icons lit on the display, by name; from the transport when the bridge sends no icon bits. */
    val lit: Set<Icon> get() = icons?.let(::litIcons) ?: buildSet {
        if (playing) add(Icon.PLAY)
        if (paused) add(Icon.PAUSE)
        if (hasDisc) add(Icon.DISC)
    }
}

/** Who holds the player: the amp's bridge, by its discovery name. */
@Serializable
data class Hold(val by: String? = null)

@Serializable
data class Media(val track: Int? = null, val elapsedS: Int? = null)

@Serializable
data class Disc(val tracks: Int? = null, val totalS: Int? = null)

/** The state out of one `/events` message; an unreadable one counts as nothing known. */
fun playerState(json: JsonObject): PlayerState = try {
    Wire.decodeFromJsonElement(json)
} catch (_: SerializationException) {
    PlayerState()
} catch (_: IllegalArgumentException) {
    PlayerState()
}

/**
 * The display's icons that are mapped (devices/cds300/firmware/vfd.py, ICON_*): grid 13, byte and bit. The others
 * (REP, RNDM, PROG...) are on the glass but not mapped yet, so the app draws them unlit.
 */
enum class Icon(val byte: Int, val bit: Int) {
    PLAY(5, 3),
    PAUSE(6, 3),
    DISC(6, 2),
}

fun litIcons(hex: String): Set<Icon> {
    val bytes = hex.chunked(2).mapNotNull { it.toIntOrNull(16) }
    return Icon.entries.filter { (bytes.getOrNull(it.byte) ?: 0) shr it.bit and 1 == 1 }.toSet()
}

/** "61:37" from seconds; "" when unknown. */
fun clock(seconds: Int?): String = seconds?.let { "%d:%02d".format(it / 60, it % 60) }.orEmpty()

/** The keys this bridge lists: the app draws the whole panel and leaves out of reach what isn't there. */
class Player(description: Description) {
    val keys: Set<String> = description.controls.flatMap { g -> g.keys.map { it.key } }.toSet()

    fun has(key: String) = key in keys
}

/**
 * The remote's number keys that pick [track]: one per digit, as on the remote (devices/cds300/firmware/ir_codes.py).
 * The player takes a second digit pressed soon after the first as the same number.
 */
fun digitsFor(track: Int): List<String> = track.toString().map { "digit_$it" }


/**
 * The keys to the player, one request at a time: the bridge answers "busy" to a second one. A key touched while
 * another is going out is dropped; a track's digits go out together, in order.
 *
 * A play is the same key as from anywhere else. Before it, the app looks at the amp the player is linked to ([gate],
 * core's AmpGate): on, and on another input, it is not switched without knowing. [listen] tells what the Oceano that
 * listens to the amp hears: nothing playing, and the amp is switched to the CD; something playing, and [notice] says
 * so and nothing changes; no such Oceano, and [question] asks the person. An amp in standby is not this app's
 * business: the bridges settle the waiting between themselves.
 */
class Remote(
    private val client: BridgeClient,
    private val scope: CoroutineScope,
    private val gate: AmpGate? = null,
    private val listen: suspend (Ask) -> Heard = { Heard.NoOceano },
) {
    private val line = Mutex()

    /** The key going out now, if any: the screen marks it and holds the others. */
    var pressing by mutableStateOf<String?>(null)
        private set

    var error by mutableStateOf<String?>(null)
        private set

    /** The amp is on another input and no Oceano could tell whether anything plays: switch it to the CD? */
    var question by mutableStateOf<Ask?>(null)
        private set

    /** Something plays on the amp's other input: the play was left undone, and this says why. */
    var notice by mutableStateOf<String?>(null)
        private set

    fun press(key: String) = if (key == PLAY && gate != null) play(gate, switch = null) else send(listOf(key))

    fun play(track: Int) = send(digitsFor(track))

    /** The person's answer to [question]. */
    fun answer(switch: Boolean) {
        val ask = question
        question = null
        if (switch && ask != null && gate != null) play(gate, ask)
    }

    fun dismiss() {
        notice = null
    }

    /** [switch]: the person said to switch the amp; otherwise the amp is looked at first. */
    private fun play(gate: AmpGate, switch: Ask?) {
        if (pressing != null) return
        pressing = PLAY
        error = null
        notice = null
        question = null
        scope.launch {
            try {
                line.withLock {
                    val way = if (switch != null) {
                        gate.switch(switch.amp)
                        Play.Go
                    } else {
                        gate.ready(listen)
                    }
                    when (way) {
                        Play.Go -> client.press(PLAY)
                        is Play.Told -> notice = way.notice
                        is Play.Asked -> question = way.ask
                    }
                }
            } catch (e: IOException) {
                error = e.message ?: "The player's bridge didn't answer"
            } finally {
                pressing = null
            }
        }
    }

    private fun send(keys: List<String>) {
        if (pressing != null || keys.isEmpty()) return
        pressing = keys.first()
        error = null
        scope.launch {
            try {
                line.withLock { keys.forEach { pressing = it; client.press(it) } }
            } catch (e: IOException) {
                error = e.message ?: "The player's bridge didn't answer"
            } finally {
                pressing = null
            }
        }
    }

    private companion object {
        const val PLAY = "play"
    }
}
