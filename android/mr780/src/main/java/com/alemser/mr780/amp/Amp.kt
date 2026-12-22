package com.alemser.mr780.amp

import com.alemser.amplink.core.Description
import com.alemser.amplink.core.SelectOption
import com.alemser.amplink.core.Wire
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.decodeFromJsonElement

/** The model name the MR 780's bridge answers discovery with (devices/mr780/firmware/device.py, NAME). */
const val MODEL = "mr780"

/**
 * The amp's state, as its bridge publishes it (devices/mr780/firmware/ponte.py, State). Null means not known:
 * never off, never zero (docs/contract-v2.md, "For the app" 5).
 */
@Serializable
data class AmpState(
    val power: String? = null,
    /** The valves' warm-up countdown, in seconds; null outside it. */
    val warmupS: Int? = null,
    /** The last volume the display showed. */
    val volumeDb: Double? = null,
    val muted: Boolean? = null,
    val direct: Boolean? = null,
    val inputId: String? = null,
    /** The display's two lines, 16 characters each; empty until the display has shown something. */
    val lcd: List<String> = emptyList(),
    /** The interposer board's sensor (devices/mr780/docs/interposer.md): the air at the board, not the valves. */
    val temperatureC: Double? = null,
    /** `low`, `medium` or `high`: the display's brightness, as DIM last set it. */
    val brightness: String? = null,
    /**
     * What the display shows while the interposer's Pico holds it (devices/mr780/firmware/glass.py): the owner's
     * names and welcome in place of the amp's own. Null while the display shows the amp's own text, [lcd].
     */
    val glass: List<String>? = null,
    /** The meters' model while they are on the display (a1, a3, b1), else null: the glass shows bars, not [lcd]. */
    val meters: String? = null,
    /** The board the meters' levels come from, while they are on the display: the app asks it for them too. */
    val levelsFrom: String? = null,
) {
    /** The two lines on the display as the owner sees them. */
    val shown get() = glass ?: lcd
    val on get() = power == "on"
    val standby get() = power == "standby"
    val warmingUp get() = on && warmupS != null
}

/** The state out of one `/events` message; an unreadable one counts as nothing known. */
fun ampState(json: JsonObject): AmpState = try {
    Wire.decodeFromJsonElement(json)
} catch (_: SerializationException) {
    AmpState()
} catch (_: IllegalArgumentException) {
    AmpState()
}

/**
 * What this bridge can do, read from its description: the bridge installed today has the remote's keys only, the one
 * on the interposer board adds the panel's (DIRECT, DIM, MONO) and the temperature. The app draws the whole panel
 * either way and leaves out of reach what the bridge doesn't list.
 */
class Amp(description: Description) {
    val keys: Set<String> = description.controls.flatMap { g -> g.keys.map { it.key } }.toSet()
    val inputs: List<SelectOption> = description.controls.firstNotNullOfOrNull { it.select }?.options.orEmpty()
    val hasVolume = description.controls.any { g -> g.steps.any { it.target == VOLUME } }
    val hasTemperature = description.state.any { it.id == "temperature_c" }

    fun has(key: String) = key in keys

    companion object {
        const val VOLUME = "volume"
    }
}

/**
 * How many volume steps wait to go out after one more turn of the knob by [by]. Turning back takes queued steps away
 * before adding any the other way. Up is capped low on purpose: each step is 1 dB on a real amplifier, and a slip of
 * the finger must not queue a jump.
 */
fun queued(pending: Int, by: Int): Int = (pending + by).coerceIn(-MAX_QUEUED_DOWN, MAX_QUEUED_UP)

/** Chosen: 3 dB is audible but never a shock; down is harmless, so it gets room. */
const val MAX_QUEUED_UP = 3
const val MAX_QUEUED_DOWN = 12

/** The inputs by what they are, for the input screen. An id not listed here goes under "Other". */
val INPUT_FAMILIES: List<Pair<String, List<String>>> = listOf(
    "Analogue" to listOf("phono", "cd", "dvd", "aux1", "aux2", "tape", "line_in"),
    "Digital" to listOf("opt1", "opt2", "coax1", "coax2", "usb_audio"),
    "Wireless and radio" to listOf("bluetooth", "fm", "dab"),
)

/** [options] by family, in each family's own order; what no family lists comes last, as "Other". */
fun byFamily(options: List<SelectOption>): List<Pair<String, List<SelectOption>>> {
    val byId = options.associateBy { it.id }
    val listed = INPUT_FAMILIES.map { (name, ids) -> name to ids.mapNotNull(byId::get) }
    val rest = options.filter { o -> INPUT_FAMILIES.none { o.id in it.second } }
    return (listed + ("Other" to rest)).filter { it.second.isNotEmpty() }
}

/**
 * Line 1 as the amp itself writes each input at rest (devices/mr780/docs/protocol.md, "The inputs, as line 1 names
 * them"): what the display shows when the owner hasn't named it. FM and DAB show the station instead, whatever the name.
 */
val AMP_LINE1: Map<String, String> = mapOf(
    "usb_audio" to "USB AUDIO", "bluetooth" to "BLUETOOTH", "phono" to "PHONO", "cd" to "CD", "dvd" to "DVD",
    "aux1" to "AUX 1", "aux2" to "AUX 2", "tape" to "TAPE", "line_in" to "LINE IN", "fm" to "FM    100.75MHz",
    "dab" to "DAB/DAB+", "opt1" to "DIGITAL OPT1", "opt2" to "DIGITAL OPT2", "coax1" to "DIGITAL COAX1",
    "coax2" to "DIGITAL COAX2",
)

/** The inputs the ◄◄ ►► keys act on, and the ones the tuning keys act on (devices/mr780/firmware/ir_codes.py). */
val TRANSPORT_INPUTS = setOf("bluetooth", "usb_audio")
val TUNER_INPUTS = setOf("fm", "dab")
