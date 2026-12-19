package com.alemser.amplink.core

import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.IOException
import java.util.concurrent.TimeUnit

/*
 * A source's app and the amplifier the source plays into (a CD player's, a deck's, a turntable's app; the amp is the
 * MR 780 or the SP103, whichever's links name the source).
 *
 * The bridges settle the waiting between themselves: the source announces that it started playing, and an amp in
 * standby turns itself on and holds the source through its warm-up (docs/contract-v2.md, Announcements and Hold;
 * devices/mr780/firmware/wake.py, and devices/sp103/firmware/wake.py, which has no warm-up to wait for). What is left for the app is what only a person can decide: the amp is already on,
 * on another input. Nobody switches it by itself, since someone may be listening. So before a play the app looks:
 *
 * - the Oceano that listens to this amp hears nothing: the app switches the amp to the source's input, and plays;
 * - it hears music: nothing changes, and the app says so;
 * - there is no such Oceano on the Wi-Fi: the app asks the person.
 *
 * All of it only with the amp's "on_play.input" on (the owner's switch, in the amp's app). The app also reads the
 * amp's warm-up while the source is held, to show it counting down.
 */

/** The amp's switches for what a linked device's play does (devices/mr780/firmware/settings.py, "on_play"). */
@Serializable
data class OnPlay(val power: Boolean = false, val input: Boolean = false)

/**
 * What an amp's bridge keeps of its own, as far as a source's app reads it: `GET /settings`. The SP103's carries these
 * three beside its own flat ids (devices/sp103/firmware/settings.py, `served`).
 */
@Serializable
internal data class AmpOwn(
    val inputs: Map<String, String> = emptyMap(),
    val links: Map<String, String> = emptyMap(),
    val onPlay: OnPlay = OnPlay(),
)

/** The amp's state, as far as a source's app reads it: `GET /state`. */
@Serializable
data class AmpNow(val power: String? = null, val warmupS: Int? = null, val inputId: String? = null)

/** The amp a device plays into: where its bridge is, and the input linked to the device. */
data class LinkedAmp(
    val host: String,
    /** "Magnat MR 780". */
    val label: String,
    val inputId: String,
    /** The owner's name for that input, "Yamaha CD-S300". */
    val inputName: String,
    val onPlay: OnPlay,
    /** The owner's names for the amp's inputs, by id. */
    val inputs: Map<String, String> = emptyMap(),
    /** Its discovery model, "mr780": which app is the amp's ([Siblings.AMPS]). */
    val model: String = "",
)

/** The amp is on another input: what the person is told or asked before a play. */
data class Ask(val amp: LinkedAmp, val inputId: String?) {
    /** The owner's name for the input the amp is on, "Rega Planar 2". */
    val input: String get() = inputId?.let { amp.inputs[it] ?: it.uppercase() } ?: "another input"
}

/** What a play came to, before it was sent ([AmpGate.ready]). */
sealed interface Play {
    data object Go : Play
    data class Told(val notice: String) : Play
    data class Asked(val ask: Ask) : Play
}

/** What the Oceano that listens to the amp hears: there is none on the Wi-Fi, nothing, or something playing. */
sealed interface Heard {
    data object NoOceano : Heard
    data object Quiet : Heard
    data class Playing(val what: String?) : Heard
}

/**
 * The amp linked to the device called [deviceName] (its discovery name, "CDS300-D85E"), over its bridge's routes.
 * [bridges] is who answers discovery now (core's [discover]); the amp is the amplifier whose links name the device.
 */
class AmpGate(
    private val deviceName: String,
    private val bridges: suspend () -> List<FoundBridge>,
    private val http: OkHttpClient = HTTP,
    private val clock: () -> Long = System::currentTimeMillis,
) {
    /** The last amp found: asked again at its address before the Wi-Fi is searched afresh. */
    private var known: FoundBridge? = null

    /** When the Wi-Fi was last searched: a search takes a couple of seconds, and a play must not wait on each. */
    private var searched: Long? = null

    /** The amp this device is linked to, read now; null when there is none, or it doesn't answer. */
    suspend fun amp(): LinkedAmp? {
        known?.let { last -> linkedAt(last)?.let { return it } }
        searched?.let { if (clock() - it < SEARCH_EVERY_MS) return null }
        searched = clock()
        val found = try {
            bridges()
        } catch (_: IOException) {
            emptyList()
        }
        val linked = found.filter { it.kind == AMPLIFIER }.mapNotNull { bridge -> linkedAt(bridge)?.let { bridge to it } }
        // Two amps may name the device (one kept its link after the device moved): the one that is on is in use.
        val (bridge, amp) = (if (linked.size > 1) linked.firstOrNull { isOn(it.second.host) } else null)
            ?: linked.firstOrNull() ?: (null to null)
        known = bridge
        return amp
    }

    private suspend fun isOn(host: String) = try {
        now(host).power == "on"
    } catch (_: IOException) {
        false
    }

    private suspend fun linkedAt(bridge: FoundBridge): LinkedAmp? = try {
        val own = decode<AmpOwn>(http.fetch(Request.Builder().url("http://${bridge.ip}/settings").build()))
        own.links.entries.firstOrNull { it.value == deviceName }?.key?.let { input ->
            LinkedAmp(bridge.ip, bridge.title, input, own.inputs[input] ?: input.uppercase(), own.onPlay, own.inputs,
                bridge.model.ifEmpty { Siblings.modelOf(bridge.name) })
        }
    } catch (_: IOException) {
        null
    } catch (_: IllegalArgumentException) {
        null                // an address OkHttp doesn't take
    }

    /** The amp's state now. */
    suspend fun now(host: String): AmpNow = decode(http.fetch(Request.Builder().url("http://$host/state").build()))

    /**
     * Before a play: null to go ahead, or the [Ask] when the amp is on, on another input, and its owner wants it
     * switched for a play. An amp in standby is the bridges' own business; one that doesn't answer is no reason to
     * keep the music.
     */
    suspend fun before(): Ask? {
        val amp = amp() ?: return null
        if (!amp.onPlay.input) return null
        val now = try {
            now(amp.host)
        } catch (_: IOException) {
            return null
        }
        return if (now.power == "on" && now.inputId != amp.inputId) Ask(amp, now.inputId) else null
    }

    /**
     * Before a play, all of it: [Play.Go] when the device may play (the amp was switched to its input on the way,
     * when [listen] heard nothing on the other one), [Play.Told] when music is playing there, [Play.Asked] when
     * nobody can tell and the person decides ([switch], then play).
     */
    suspend fun ready(listen: suspend (Ask) -> Heard): Play {
        val ask = before() ?: return Play.Go
        return when (val heard = listen(ask)) {
            Heard.Quiet -> {
                switch(ask.amp)
                Play.Go
            }
            is Heard.Playing -> Play.Told(noticeFor(ask, heard))
            Heard.NoOceano -> Play.Asked(ask)
        }
    }

    /** Puts the amp on the device's input: the amp's own input select (some seconds on the MR 780). */
    suspend fun switch(amp: LinkedAmp) {
        val url = "http://${amp.host}/control?target=key&name=select_${amp.inputId}"
        http.fetch(Request.Builder().url(url).post(ByteArray(0).toRequestBody()).build())
    }

    private companion object {
        const val AMPLIFIER = "amplifier"

        /** Chosen: a link made in the amp's app shows up here within a minute, and a play never waits twice. */
        const val SEARCH_EVERY_MS = 60_000L

        /** Chosen: the amp's input select answers once it has stepped there, up to ~10 s on the MR 780. */
        val HTTP: OkHttpClient = OkHttpClient.Builder().connectTimeout(3, TimeUnit.SECONDS).callTimeout(15, TimeUnit.SECONDS).build()
    }
}

/**
 * Asks the Oceanos found on the Wi-Fi ([OceanoFinder]) whether music is playing on an amp. Only the board whose
 * groove-rig reads that amp counts (`GET :7075/observe/amplifier`, its `url` at the amp's bridge): another board
 * hears another amp. Then that board's `/status` (`playback.active`). Nothing to set: with no such board on the
 * Wi-Fi, the app asks the person instead. Routes of the Oceano's own services: they may change, and then the app
 * falls back to asking.
 */
class OceanoListener(private val http: OkHttpClient = HTTP) {
    /** Whether an Oceano answers at [base], such as `http://192.168.178.125:7073` (for [OceanoFinder]). */
    suspend fun isOceano(base: String): Boolean = try {
        looksLikeOceano(http.fetch(Request.Builder().url("$base/status").build()))
    } catch (_: IOException) {
        false
    } catch (_: IllegalArgumentException) {
        false
    }

    suspend fun heard(oceanos: Collection<String>, ampIp: String): Heard {
        for (base in oceanos) {
            val host = base.toHttpUrlOrNull()?.host ?: continue
            try {
                val observe = http.fetch(Request.Builder().url("http://$host:$RIG_PORT/observe/amplifier").build())
                if (!listensTo(observe, ampIp)) continue
                return heardIn(http.fetch(Request.Builder().url("$base/status").build()))
            } catch (_: IOException) {
                continue
            }
        }
        return Heard.NoOceano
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

/** Why a play was left undone: the Oceano hears music on the amp's other input. */
fun noticeFor(ask: Ask, heard: Heard.Playing): String =
    "Something is playing on ${ask.input}${heard.what?.let { ": $it" }.orEmpty()}. Stop it first, then play."

/** The question when no Oceano can tell: the amp is on another input. */
fun questionFor(ask: Ask): String = "The ${ask.amp.label} is on ${ask.input}. Switch it to ${ask.amp.inputName} and play?"

/** The line a source's panel shows while its bridge is held for the amp: what the amp is doing, from its state. */
fun holdLine(amp: AmpNow?, label: String = "amplifier"): String = when {
    amp == null -> "Waiting for the $label…"
    amp.power == "standby" -> "Turning the $label on…"
    amp.warmupS != null -> "Warming up the $label · ${amp.warmupS} s"
    else -> "Waiting for the $label…"
}
