package com.alemser.sl3.turntable

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.alemser.amplink.core.Wire
import com.alemser.amplink.core.looksLikeOceano
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import okhttp3.Call
import okhttp3.Callback
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import java.io.IOException
import java.net.URLEncoder
import java.util.concurrent.TimeUnit
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/**
 * A "now playing" provider: something on the home network that knows what music is playing, which the turntable
 * cannot. The app finds it on the Wi-Fi by itself (core, OceanoFinder.kt) and asks it: nothing to set, and nothing shown of it
 * but its name beside the record it names (ui/RecordSection.kt).
 *
 * The first one is the Oceano, read as it is today, with nothing changed there (groove-catalog, on port 7073):
 *
 * - `GET /status`: `playback` (`active`, `artist`, `title`, `album`, `position_ms`, `duration_ms`, `media_format`,
 *   `track_position` such as "A1") and, once it has settled which pressing is on the platter, `playing_edition`
 *   (`source`, `release_id`).
 * - `GET /internal/v1/tracklists?source=&release_id=`: that pressing's tracks (`position`, `ordinal`, `title`,
 *   `duration_ms`, `track_id`), or `{}` when it has none. A route of the Oceano's own services: it may change.
 * - `GET /catalog/device-positions?equipment_id=&source=&release_id=`: where this turntable's arm stood in each of that
 *   pressing's tracks on its last plays (`position`, `points`: `track_ms`, `value`, `unit`). groove-rig tells it them.
 *
 * The Oceano names a track some seconds after it starts, and listens to everything the amplifier plays: a CD or a
 * tape shows here too, and is told apart by `media_format`. So it is asked only while the turntable plays ([hearing]):
 * then what the room hears is most likely this turntable.
 */
data class Answer(
    /** The record that is playing; null when nothing plays, or what plays is not a record. */
    val playing: Playing?,
    /** What the provider said, in a line: shown while it names no record. */
    val says: String,
)

@Serializable
data class OceanoStatus(val playback: OceanoPlayback = OceanoPlayback(), val playingEdition: OceanoEdition? = null)

@Serializable
data class OceanoPlayback(
    val active: Boolean = false,
    val artist: String? = null,
    val title: String? = null,
    val album: String? = null,
    val positionMs: Long? = null,
    val durationMs: Long? = null,
    val mediaFormat: String? = null,
    val trackPosition: String? = null,
    val trackId: Long? = null,
    val artworkUrl: String? = null,
)

@Serializable
data class OceanoEdition(val source: String? = null, val releaseId: String? = null)

@Serializable
data class OceanoTracklist(val tracklist: List<OceanoEntry> = emptyList())

@Serializable
data class OceanoEntry(val position: String? = null, val ordinal: Int = 0, val title: String? = null, val durationMs: Long? = null, val trackId: Long? = null)

@Serializable
data class OceanoPositions(val items: List<OceanoSlot> = emptyList())

@Serializable
data class OceanoSlot(val position: String? = null, val points: List<OceanoPoint> = emptyList())

@Serializable
data class OceanoPoint(val trackMs: Long = 0, val value: Float = 0f, val unit: String? = null)

/** The Oceano's name for the bridge called [name], as groove-rig makes it: "SL3-A81B" is `devicelink_sl3_a81b`. */
fun equipmentId(name: String): String = "devicelink_" + name.lowercase().replace(Regex("[^a-z0-9]+"), "_").trim('_')

/**
 * The Oceano's answer as the app's own: the record, the side that is up and the track on it. [list] is the pressing's
 * track list when the Oceano has one. Without it, or when the track playing is not found in it, the side is partial:
 * the one track, whose place on the side is not known. [kept] is where the arm stood on earlier plays. [base] is the Oceano's address: the cover's is given from it.
 */
fun oceanoAnswer(status: OceanoStatus, list: List<OceanoEntry>, base: String = "", kept: List<OceanoSlot> = emptyList()): Answer {
    val p = status.playback
    if (!p.active) return Answer(null, "Nothing playing")
    val title = p.title?.takeIf { it.isNotBlank() } ?: return Answer(null, "Something is playing, not named yet")
    val length = p.durationMs?.takeIf { it > 0 }?.let { (it / 1000).toInt() }
    val at = p.positionMs?.let { it / 1000f }
    val says = listOfNotNull(
        listOfNotNull(p.artist, title).joinToString(" — "),
        p.trackPosition,
        at?.let { a -> "%d:%02d".format(a.toInt() / 60, a.toInt() % 60) + (length?.let { " of %d:%02d".format(it / 60, it % 60) } ?: "") },
        p.mediaFormat,
    ).joinToString("  ·  ")
    // The Oceano hears the whole system. No format is a record not placed yet; any format but vinyl is another machine.
    if (p.mediaFormat != null && p.mediaFormat != "vinyl") return Answer(null, "$says (not a record)")

    val edition = status.playingEdition?.takeIf { !it.source.isNullOrBlank() && !it.releaseId.isNullOrBlank() }
    val id = edition?.let { "${it.source}:${it.releaseId}" } ?: "${p.artist}|${p.album}"
    val artwork = p.artworkUrl?.takeIf { it.isNotBlank() }?.let { if (it.startsWith("/")) base + it else it }
    val entries = list.sortedBy { it.ordinal }
    val here = entries.indexOfFirst { it.position != null && it.position.equals(p.trackPosition, ignoreCase = true) }
        .takeIf { it >= 0 }
        ?: entries.indexOfFirst { it.trackId != null && it.trackId == p.trackId }.takeIf { it >= 0 }
        ?: entries.indexOfFirst { it.title.equals(title, ignoreCase = true) }.takeIf { it >= 0 }
    if (here == null) {
        val side = Side(listOf(Track(title, length)), sideOf(p.trackPosition), partial = true)
        return Answer(Playing(Album(id, p.album, p.artist, listOf(side), artwork), 0, 0, at), says)
    }
    // The sides in playing order: a side is the letters before a position's number ("A1", "B2"). A list without
    // letters (numbered as on a CD) is taken as one side, which is wrong for a record with two: its second side's
    // tracks are then placed after the first's.
    val sides = mutableListOf<Pair<String?, MutableList<Int>>>()
    entries.forEachIndexed { i, e ->
        val name = sideOf(e.position)
        if (sides.isEmpty() || sides.last().first != name) sides += name to mutableListOf()
        sides.last().second += i
    }
    val side = sides.indexOfFirst { here in it.second }
    val album = Album(id, p.album, p.artist, sides.map { (name, rows) ->
        Side(rows.map { i ->
            val e = entries[i]
            Track(e.title?.takeIf { it.isNotBlank() } ?: e.position ?: "Track ${i + 1}",
                e.durationMs?.takeIf { it > 0 }?.let { (it / 1000).toInt() } ?: length.takeIf { i == here },
                beginsAt(kept.filter { e.position != null && it.position == e.position }.flatMap { it.points }
                    .filter { it.unit == ARM_UNIT }.map { ArmPoint(it.trackMs, it.value) }))
        }, name)
    }, artwork)
    return Answer(Playing(album, side, sides[side].second.indexOf(here), at), says)
}

/** What this turntable's arm is counted in, as its bridge declares it (docs/contract-v2.md). */
private const val ARM_UNIT = "pulse"

/** The side a position is on: "A" for "A1", "AA" for "AA2"; null for "3" or nothing. */
fun sideOf(position: String?): String? = position?.trim()?.takeWhile { it.isLetter() }?.uppercase()?.ifEmpty { null }

/**
 * An Oceano at [base], such as `http://192.168.1.20:7073`. It keeps the last pressing's track list and
 * the arm's places on it: asked once a record and once a track, not once a poll.
 */
class OceanoProvider(private val base: String, private val http: OkHttpClient = HTTP) {
    private var listOf: String? = null
    private var list: List<OceanoEntry> = emptyList()
    private var keptOf: Pair<String?, Long?>? = null
    private var kept: List<OceanoSlot> = emptyList()

    /** Whether an Oceano answers here at all: asked once of each thing the Wi-Fi announces. */
    suspend fun isThere(): Boolean = try {
        looksLikeOceano(http.get("$base/status"))
    } catch (_: IOException) {
        false
    }

    /** What plays, with the places kept of [device]'s arm: the name the bridge gives itself. */
    suspend fun ask(device: String): Answer {
        val status = read<OceanoStatus>("$base/status")
        val edition = status.playingEdition?.takeIf { status.playback.active && !it.source.isNullOrBlank() && !it.releaseId.isNullOrBlank() }
        val key = edition?.let { "${it.source}:${it.releaseId}" }
        if (key != listOf) {
            list = if (edition == null) emptyList() else try {
                read<OceanoTracklist>("$base/internal/v1/tracklists?source=${enc(edition.source)}&release_id=${enc(edition.releaseId)}").tracklist
            } catch (_: IOException) {
                emptyList()     // the list is an extra: what is playing still stands without it
            }
            listOf = key
            kept = emptyList()
        }
        // A play's place is told once the play is over: asked again when another track comes up.
        val track = key to status.playback.trackId
        if (edition != null && track != keptOf) {
            try {
                kept = read<OceanoPositions>("$base/catalog/device-positions?equipment_id=${enc(equipmentId(device))}&source=${enc(edition.source)}&release_id=${enc(edition.releaseId)}").items
            } catch (_: IOException) {
                // An extra too: what was known of this record stands, else the places are worked out.
            }
            keptOf = track
        }
        return oceanoAnswer(status, list, base, kept)
    }

    private fun enc(text: String?) = URLEncoder.encode(text.orEmpty(), "UTF-8")

    private suspend inline fun <reified T> read(url: String): T {
        val body = http.get(url)
        return try {
            Wire.decodeFromString<T>(body)
        } catch (e: SerializationException) {
            throw IOException("It answered something this app cannot read")
        } catch (e: IllegalArgumentException) {
            throw IOException("It answered something this app cannot read")
        }
    }

    private companion object {
        /** Chosen: the Oceano answers in well under a second at home; four is a board that is not there. */
        val HTTP: OkHttpClient = OkHttpClient.Builder().callTimeout(4, TimeUnit.SECONDS).build()
    }
}

internal suspend fun OkHttpClient.get(url: String): String = suspendCancellableCoroutine { waiting ->
    val request = try {
        Request.Builder().url(url).build()
    } catch (e: IllegalArgumentException) {
        waiting.resumeWithException(IOException("Not an address: $url"))
        return@suspendCancellableCoroutine
    }
    val call = newCall(request)
    waiting.invokeOnCancellation { call.cancel() }
    call.enqueue(object : Callback {
        override fun onFailure(call: Call, e: IOException) {
            if (waiting.isActive) waiting.resumeWithException(e)
        }

        override fun onResponse(call: Call, response: Response) {
            val outcome = runCatching {
                response.use { if (it.isSuccessful) it.body?.string().orEmpty() else throw IOException("It answered ${it.code}") }
            }
            if (waiting.isActive) outcome.fold(waiting::resume, waiting::resumeWithException)
        }
    })
}

/** What to do about the provider, by what the turntable is doing. */
enum class Hearing {
    /** The stylus is down: ask who is playing. */
    ASK,

    /** The stylus is up or the arm on its way, the same record on the platter: ask nothing, keep what was said. */
    KEEP,

    /** At rest, switched off or not known: ask nothing, and what was said is of a record that may be gone. */
    FORGET,
}

fun hearing(state: TurntableState?): Hearing = when {
    state?.transport == PLAYING -> Hearing.ASK
    state?.turning == true -> Hearing.KEEP
    else -> Hearing.FORGET
}

/**
 * The Oceanos found on the Wi-Fi, and what they last said. A home may have more than one board: the one that names a
 * record is heard, else the first that answers. [saved] and [save] keep the addresses between runs, so the app does
 * not wait for the Wi-Fi's announcements every time; one that stops answering is dropped, and found again by its
 * announcement if it is still there under another address. Looked for and asked only while [follow] is told to.
 */
class Listening(
    saved: List<String>,
    private val save: (List<String>) -> Unit,
    private val open: (String) -> OceanoProvider = { OceanoProvider(it) },
    private val now: () -> Long = { System.nanoTime() / 1_000_000 },
) {
    private val providers = LinkedHashMap<String, OceanoProvider>().apply { saved.forEach { put(it, open(it)) } }
    private val misses = HashMap<String, Int>()
    private val said = HashMap<String, Answer>()

    /** The last answer heard, and the address it came from; null while no Oceano answers. */
    var answer by mutableStateOf<Answer?>(null)
        private set
    var from by mutableStateOf<String?>(null)
        private set

    /** When [answer] was heard, on the phone's running clock, in milliseconds: its place in the track is from then. */
    var heardMs by mutableStateOf(0L)
        private set

    /** Since when nobody is asked, on the same clock: the music stands still with the stylus up. Null while asking. */
    private var heldMs by mutableStateOf<Long?>(null)

    /** How long the music has gone on since [answer] was heard, in milliseconds. */
    val sinceMs: Long get() = (heldMs ?: now()) - heardMs

    val addresses: List<String> get() = providers.keys.toList()

    /** An Oceano answered at [base] (core, OceanoFinder.kt). */
    fun found(base: String) {
        misses.remove(base)
        if (base in providers) return
        providers[base] = open(base)
        save(addresses)
    }

    suspend fun ask(device: String) {
        val fresh = HashSet<String>()
        for ((base, provider) in providers.toList()) {
            try {
                said[base] = provider.ask(device)
                fresh += base
                misses.remove(base)
            } catch (_: IOException) {
                // One answer lost on the Wi-Fi is not a record taken off: what the board last said stands until the
                // board is given up.
                if ((misses[base] ?: 0) + 1 >= MISSES) {
                    providers.remove(base)
                    misses.remove(base)
                    said.remove(base)
                    save(addresses)
                } else {
                    misses[base] = (misses[base] ?: 0) + 1
                }
            }
        }
        val heard = providers.keys.firstOrNull { said[it]?.playing != null } ?: providers.keys.firstOrNull { it in said }
        if (heard == null || heard in fresh) heardMs = now()
        answer = heard?.let(said::get)
        from = heard
    }

    /** Does what [hearing] says until cancelled, for the turntable whose bridge is called [device]. [watch] looks for Oceanos and calls back with each one's address. */
    suspend fun follow(hearing: Hearing, device: String, watch: suspend ((String) -> Unit) -> Unit) {
        when (hearing) {
            Hearing.ASK -> try {
                heldMs?.let { heardMs += now() - it }
                heldMs = null
                coroutineScope {
                    launch { watch(::found) }
                    while (true) {
                        ask(device)
                        delay(EVERY_MS)
                    }
                }
            } finally {
                heldMs = now()
            }
            Hearing.KEEP -> Unit
            Hearing.FORGET -> {
                said.clear()
                answer = null
                from = null
            }
        }
    }

    private companion object {
        /** Chosen: often enough to follow a track's time and its change, seldom enough for a small board. */
        const val EVERY_MS = 3_000L

        /** Chosen: a board that restarts misses an answer or two; three in a row is an address gone stale. */
        const val MISSES = 3
    }
}
