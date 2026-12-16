package com.alemser.sp103.amp

import com.alemser.amplink.core.Description
import com.alemser.amplink.core.FoundBridge
import com.alemser.amplink.core.SelectOption
import com.alemser.amplink.core.Wire
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.decodeFromJsonElement
import kotlinx.serialization.json.jsonPrimitive
import java.text.Normalizer
import java.util.Locale
import kotlin.math.abs

/** The model name the SP103's bridge answers discovery with (devices/sp103/firmware/device.py, NAME). */
const val MODEL = "sp103"

/** The balance as the amp's screen tells it: [db] 0 is the centre, [side] is null until the amp's bar shows one. */
@Serializable
data class Balance(val side: String? = null, val db: Double? = null)

/**
 * The amp's state, as its bridge publishes it (devices/sp103/docs/api-state.md). Null means not known: never off,
 * never zero. The bridge knows a value only once the amp has shown it, so the tone is null until someone changes it.
 */
@Serializable
data class AmpState(
    val power: String? = null,
    val volumeDb: Double? = null,
    /** The input's name as the amp itself writes it ("TAPE/AUX"), its stable id and the owner's name for it. */
    val input: String? = null,
    val inputId: String? = null,
    val inputName: String? = null,
    val bassDb: Double? = null,
    val trebleDb: Double? = null,
    val balance: Balance? = null,
    val loudness: Boolean? = null,
    val speakers: Boolean? = null,
    /** The controller's own two lines, 16 characters each: before the bridge swaps the owner's texts in. */
    val lcd: List<String> = emptyList(),
    /**
     * The bridge's own chip, in whole degrees: a few above the air inside the amp and not calibrated, so it shows the
     * amp warming and cooling more than how hot it is. Null from a bridge that doesn't read it.
     */
    val temperatureC: Double? = null,
) {
    val on get() = power == "on"
    val standby get() = power == "standby"
}

/** The state out of one `/events` message; an unreadable one counts as nothing known. */
fun ampState(json: JsonObject): AmpState = try {
    Wire.decodeFromJsonElement(json)
} catch (_: SerializationException) {
    AmpState()
} catch (_: IllegalArgumentException) {
    AmpState()
}

/** What the bridge can do, read from its description: the app leaves out of reach what the bridge doesn't list. */
class Amp(description: Description) {
    val keys: Set<String> = description.controls.flatMap { g -> g.keys.map { it.key } }.toSet()
    val inputs: List<SelectOption> = description.controls.firstNotNullOfOrNull { it.select }?.options.orEmpty()
    private val steps: Set<String> = description.controls.flatMap { g -> g.steps.map { it.target } }.toSet()
    private val switches: Set<String> = description.controls.flatMap { g -> g.switches.map { it.target } }.toSet()

    fun has(key: String) = key in keys
    fun steps(target: String) = target in steps
    fun switches(target: String) = target in switches

    companion object {
        const val POWER = "power_toggle"
        const val VOLUME = "volume"
        const val BASS = "bass"
        const val TREBLE = "treble"
        const val BALANCE = "balance"
        const val LOUDNESS = "loudness"
        const val SPEAKERS = "speakers"
    }
}

/** The printing over each input's button on the amp's front, by input id; an id not here shows the bridge's name. */
val PANEL_PRINT: Map<String, String> = mapOf(
    "phono" to "Phono", "tuner" to "Tuner", "tape_aux" to "Tape/Aux", "cd" to "CD", "dvd" to "DVD", "dab" to "DAB",
)

/** Each input as the amp itself names it, by input id: the bridge's settings key the owner's names by these. */
val AMP_NAME: Map<String, String> = mapOf(
    "phono" to "PHONO", "tuner" to "TUNER", "tape_aux" to "TAPE/AUX", "cd" to "CD", "dvd" to "DVD", "dab" to "DAB",
)

// ------------------------------------------------------------------------------------------ devices on the network

/**
 * The inputs a device of [kind] (docs/contract-v2.md, `kind`) most likely plays into, best first: how the app
 * suggests where a device found on the network belongs.
 */
fun inputsFor(kind: String): List<String> = when (kind) {
    "cd_player" -> listOf("cd", "dvd")
    "tape_deck" -> listOf("tape_aux")
    "turntable" -> listOf("phono", "tuner")
    "tuner" -> listOf("tuner", "dab")
    "streamer", "dac" -> listOf("dab", "dvd", "tape_aux")
    else -> listOf("dvd", "tape_aux", "dab")
}

/**
 * For each device found and not linked yet, the first free input it most likely plays into: the suggestions the
 * Source page offers in one touch. Other amplifiers, and inputs already linked, are left out. [links] is the device
 * linked to each input, by input id.
 */
fun suggestions(found: List<FoundBridge>, links: Map<String, String>, inputIds: List<String>): List<Pair<FoundBridge, String>> {
    val taken = links.keys.toMutableSet()
    return found.filter { it.kind != AMPLIFIER && it.name !in links.values }.mapNotNull { device ->
        inputsFor(device.kind).firstOrNull { it in inputIds && it !in taken }?.let { input ->
            taken += input
            device to input
        }
    }
}

const val AMPLIFIER = "amplifier"

/** The name a linked device gives its input: its full name, made to fit the display. */
fun nameFor(device: FoundBridge): String = lcdText(device.title)

// ------------------------------------------------------------------------------------------------------ the volume

/** The amp's volume scale (devices/sp103/docs/api-state.md): −78.75 to 0 dB, 1.25 dB a step. */
const val VOLUME_STEP_DB = 1.25
const val VOLUME_MIN_DB = -78.75
const val VOLUME_MAX_DB = 0.0

/**
 * How many volume steps wait to go out after one more turn of the knob by [by]. Turning back takes queued steps away
 * before adding any the other way. Up is capped low on purpose: a slip of the finger must not queue a jump.
 */
fun queued(pending: Int, by: Int): Int = (pending + by).coerceIn(-MAX_QUEUED_DOWN, MAX_QUEUED_UP)

/** Chosen: 4 steps are 5 dB, audible but never a shock; down is harmless, so it gets room. */
const val MAX_QUEUED_UP = 4
const val MAX_QUEUED_DOWN = 16

/** The volume the knob shows: what the amp last showed plus the steps still going out, kept on the amp's scale. */
fun volumeShown(volumeDb: Double?, pending: Int): Double? =
    volumeDb?.let { (it + pending * VOLUME_STEP_DB).coerceIn(VOLUME_MIN_DB, VOLUME_MAX_DB) }

/** "41 °C", or null when the bridge says no temperature. */
fun temperatureText(celsius: Double?): String? = celsius?.let { String.format(Locale.US, "%.0f °C", it) }

/** "−21.25", "0.00": as the amp's display writes the volume, with a real minus sign. */
fun volumeText(db: Double?): String {
    db ?: return "– –"
    return (if (db < 0) "−" else "") + String.format(Locale.US, "%.2f", abs(db))
}

// -------------------------------------------------------------------------------------------------------- the tone

/** The amp's bass and treble scale: −14 to +14 dB, 2 dB a step. */
const val TONE_RANGE_DB = 14.0

/** "+2 dB", "−4 dB", "0 dB"; "– –" while the amp hasn't shown it. */
fun toneText(db: Double?): String {
    val whole = db?.toInt() ?: return "– –"
    return when {
        whole < 0 -> "−${abs(whole)} dB"
        whole > 0 -> "+$whole dB"
        else -> "0 dB"
    }
}

/**
 * Where the balance sits, in dB off the centre: negative to the left, positive to the right. Null while it isn't
 * known, and also while the amp has it off centre without saying which way (under 5 dB its bar shows no side).
 */
fun balanceLean(balance: Balance?): Double? {
    val db = abs(balance?.db ?: return null)
    return when {
        db == 0.0 -> 0.0
        balance.side == "L" -> -db
        balance.side == "R" -> db
        else -> null
    }
}

/** "Centre", "L 10.00 dB", or the bare "2.50 dB" while the amp doesn't say which side. */
fun balanceText(balance: Balance?): String {
    val db = abs(balance?.db ?: return "– –")
    if (db == 0.0) return "Centre"
    val amount = String.format(Locale.US, "%.2f dB", db)
    return balance.side?.let { "$it $amount" } ?: amount
}

// ------------------------------------------------------------------------------------------------ the display's text

/** One line of the amp's display (HD44780, 16 × 2). */
const val LCD_COLUMNS = 16

/**
 * [text] as the display can show it: accents taken off ("Café" → "Cafe"), anything else it has no character for
 * dropped, at most 16 characters. The bridge refuses the rest (devices/sp103/firmware/names.py, `_text`), so the app
 * makes the text fit as it is typed.
 */
fun lcdText(text: String): String =
    Normalizer.normalize(text, Normalizer.Form.NFD)
        .replace(Regex("\\p{Mn}+"), "")
        .map { if (it == 'ß') "ss" else it.toString() }.joinToString("")
        .filter { it in ' '..'}' && it != '\\' }
        .take(LCD_COLUMNS)

/** A line as the bridge centres it: the boot and about screens. */
fun centred(text: String): String {
    val t = text.take(LCD_COLUMNS)
    return (" ".repeat((LCD_COLUMNS - t.length) / 2) + t).padEnd(LCD_COLUMNS)
}

/**
 * The two lines as the amp's display shows them. `lcd` in the state is what the controller wrote; the bridge then
 * swaps in the owner's texts (devices/sp103/firmware/names.py, `rewrite`), and this does the same swap: the input's
 * name on the volume screen, and the boot and about screens from [settings] (the bridge's flat `/settings`, or null
 * while they aren't read). The VU meter is drawn by the bridge alone and is not in the state: while it is on the amp,
 * this still shows the controller's screen.
 */
fun shownLines(state: AmpState?, settings: JsonObject?): List<String> {
    val lines = state?.lcd.orEmpty()
    val one = lines.getOrNull(0) ?: return lines
    val two = lines.getOrNull(1) ?: return lines
    fun own(id: String) = settings?.get(id)?.jsonPrimitive?.content.orEmpty()
    fun screen(name: String) = listOf(
        own("$name.0").let { if (it.isEmpty()) one else centred(it) },
        own("$name.1").let { if (it.isEmpty()) two else centred(it) },
    )
    val name = state?.inputName
    return when {
        one.startsWith("Volume ") && name != null && two.trim() == state.input -> listOf(one, name.padEnd(LCD_COLUMNS).take(LCD_COLUMNS))
        one.trim() == "ACOUSTIC" && two.trim() == "SOLUTIONS" -> screen("boot")
        one.trim() == "Amplifier SP103" && two.trim().startsWith("SW version ") -> screen("about")
        else -> lines
    }
}
