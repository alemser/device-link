package com.alemser.sl3.turntable

import kotlin.math.abs
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min

/**
 * What is on the platter, as someone who knows the record says it: the turntable itself only knows a record's size.
 * The app asks a "now playing" provider (Provider.kt) and, with the arm's position from the bridge, works out where
 * on the record each track begins, so that the arm can be sent there.
 */
data class Track(
    val title: String,
    val durationS: Int? = null,
    /** Where this turntable's arm stands as the track begins ([beginsAt]); null when no earlier play told. */
    val beginsPulse: Int? = null,
)

/** Where the arm stood on an earlier play: [pulses] of its motor from the rest, [trackMs] into the track. */
data class ArmPoint(val trackMs: Long, val pulses: Float)

/**
 * The arm's count where a track begins, from where it stood early in the track on earlier plays; null when none tells.
 * The middle one of the plays, so that one wrong play among three does not count; of two, the earlier place. Rounded
 * down: up to one pulse early, as a track's first notes matter most.
 */
fun beginsAt(points: List<ArmPoint>): Int? {
    val starts = points.filter { it.trackMs in 0..NEAR_MS }.map { it.pulses - it.trackMs / PULSE_MS }.sorted()
    return starts.getOrNull((starts.size - 1) / 2)?.let { floor(it).toInt() }
}

/** Measured 2026-12-28 on one whole side: 3.0 to 3.4 s of music a pulse (devices/sl3/docs/measurements.md). The middle. */
private const val PULSE_MS = 3_200f

/** Chosen: this far into a track the spread of [PULSE_MS] is about one pulse. From further in, a point says too little. */
private const val NEAR_MS = 60_000L

/** Where to send the arm: a distance from the spindle, worked out, or a count of its motor's pulses, kept from an earlier play. */
sealed interface Place {
    data class Radius(val mm: Float) : Place
    data class Pulses(val count: Int) : Place
}

/**
 * One side of a record, in playing order. [name] is "A", "B"... when the provider knows it. A [partial] side is not
 * the whole side: the provider named the track that plays and not the ones around it, so nothing says where on the
 * side that track is.
 */
data class Side(val tracks: List<Track>, val name: String? = null, val partial: Boolean = false) {
    /** When each track begins, in seconds from the side's first groove; null from the first track of unknown length on. */
    val starts: List<Int?> =
        if (partial) tracks.map { null }
        else tracks.runningFold<Track, Int?>(0) { at, t -> if (at == null || t.durationS == null) null else at + t.durationS }.dropLast(1)

    val durationS: Int? = tracks.map { it.durationS }.let { all -> if (partial || all.any { it == null }) null else all.filterNotNull().sum() }
}

/** [id] is whatever the provider calls this record: what the app keeps apart one record's sightings from another's by. */
data class Album(
    val id: String? = null,
    val title: String? = null,
    val artist: String? = null,
    val sides: List<Side> = emptyList(),
    /** Where the provider keeps the record's cover, as a whole address. */
    val artwork: String? = null,
)

/** What is playing: which side of [album] is up, which of its tracks, and how far into that track. */
data class Playing(val album: Album, val side: Int = 0, val track: Int? = null, val positionS: Float? = null) {
    val tracks: List<Track> get() = album.sides.getOrNull(side)?.tracks.orEmpty()

    /** Seconds into the side, when the provider says the track and the place in it and every track before has a length. */
    val sideS: Float? get() {
        val start = track?.let { album.sides.getOrNull(side)?.starts?.getOrNull(it) } ?: return null
        return positionS?.let { start + it }
    }

    /** Seconds of the track that plays still to come. */
    val remainingS: Float? get() {
        val length = track?.let { tracks.getOrNull(it)?.durationS } ?: return null
        return positionS?.let { (length - it).coerceAtLeast(0f) }
    }
}

/**
 * Where on a record's side a moment of its music is: the stylus's distance from the spindle, some seconds in.
 *
 * A groove is a spiral, so the radius falls as the side plays; how fast depends on how the side was cut, and differs
 * from record to record. The map is a straight line through the last moment of this very side seen while it played
 * ([seen]: seconds into the side against the arm's radius), or through its lead-in groove when none was. Its slope is a
 * typical record's, and leans to this side's own the more of it has been seen: a short stretch says little, as a loud
 * passage is cut wider than a quiet one.
 *
 * It is an estimate, for a track with no place kept from an earlier play ([Track.beginsPulse]). On the one side recorded whole (2026-12-28, devices/sl3/docs/measurements.md) "next" would have
 * landed from 10 s before the track to 10 s into it. A seek aims a little early ([EARLY_S]) so that the beginning of a
 * track is not what gets lost.
 */
class GrooveMap(private val sizeCm: Int, sideDurationS: Int?, seen: List<Pair<Float, Float>> = emptyList()) {
    private val leadIn = sizeCm * 5f - LEAD_IN_MM

    /** Millimetres towards the spindle for each second played, and the radius where the side's music begins. */
    val pitch: Float
    private val start: Float

    init {
        val first = seen.minByOrNull { it.first }
        val last = seen.maxByOrNull { it.first }
        val small = sizeCm == 17
        val typicalS = if (small) TYPICAL_SIDE_17_S else TYPICAL_SIDE_S
        val typical = (leadIn - if (small) TYPICAL_END_17_MM else TYPICAL_END_MM) / typicalS
        // A side longer than usual is cut finer: it has to fit.
        val fits = sideDurationS?.takeIf { it > 0 }?.let { (leadIn - INNERMOST_MM) / it } ?: typical
        val seenS = if (first != null && last != null) last.first - first.first else 0f
        val seenMm = if (first != null && last != null) (first.second - last.second).coerceAtLeast(0f) else 0f
        val weightS = typicalS * TYPICAL_WEIGHT
        pitch = (min(typical, fits) * weightS + seenMm) / (weightS + seenS)
        start = last?.let { it.second + pitch * it.first } ?: leadIn
    }

    /** The radius to send the arm to for [sideS] seconds into the side: a little early, and kept on the record. */
    fun radius(sideS: Float): Float = (start - pitch * (sideS - EARLY_S)).coerceIn(INNERMOST_MM, leadIn)

    /**
     * The same from where the stylus is now: [seconds] further into the music (or back, when negative) than
     * [radiusMm]. Only the pitch can be wrong here, not where the side begins, so this is the better figure whenever
     * the provider says where in the music the stylus is.
     */
    fun from(radiusMm: Float, seconds: Float): Float = (radiusMm - pitch * (seconds - EARLY_S)).coerceIn(INNERMOST_MM, leadIn)

    companion object {
        /** Aim this much before the moment asked for: the estimate is rough, and a track's first notes matter most. */
        const val EARLY_S = 6f

        // Typical, not measured on this turntable: where a record's first groove is in from its edge, where a full
        // side's music ends, how long a side is, and the smallest radius a record is cut to.
        private const val LEAD_IN_MM = 4f
        private const val TYPICAL_END_MM = 65f
        private const val TYPICAL_END_17_MM = 54f
        private const val TYPICAL_SIDE_S = 1200f
        private const val TYPICAL_SIDE_17_S = 240f
        const val INNERMOST_MM = 50f

        /** Chosen: the typical slope counts as much as a quarter of a side seen (five minutes of an LP). */
        private const val TYPICAL_WEIGHT = 0.25f
    }
}

/**
 * What the app has seen of the side that is playing: the first and the latest moment when it knew both where the
 * music was (the provider) and where the stylus was (the bridge). From them, [GrooveMap] places the side's tracks.
 * Forgotten when another record or side comes up. A seek does not spoil it: where a moment of the music lies on the
 * record does not change with how the stylus got there.
 *
 * The provider can be left behind by the arm: when a track began again at once, the Oceano went on counting from its
 * first beginning (2026-12-28). So once the stylus has been up, a place in the music far from where the arm is does not
 * count, and the arm's own does ([here]). With the stylus down all along, it is the provider that has found its mistake.
 */
class Seeker {
    private var side: Pair<String?, Int>? = null
    private var first: Pair<Float, Float>? = null
    private var last: Pair<Float, Float>? = null
    private var lifted = false

    fun note(playing: Playing?, state: TurntableState?) {
        val now = playing?.let { it.album.id to it.side }
        if (now != side) {
            side = now
            first = null
            last = null
            lifted = false
        }
        if (state?.transport != PLAYING) lifted = true
        val at = playing?.sideS ?: return
        val radius = state?.arm?.radiusMm?.takeIf { state.transport == PLAYING } ?: return
        if (behind(playing, at, radius)) {
            if (lifted) return
            first = null
        }
        lifted = false
        if (first == null) first = at to radius
        last = at to radius
    }

    /** Seconds into the side by the arm alone, from the last moment seen; null when none was. */
    private fun byArm(playing: Playing, radiusMm: Float): Float? =
        last?.let { (at, radius) -> at + (radius - radiusMm) / map(playing, LP_CM).pitch }

    private fun behind(playing: Playing, at: Float, radiusMm: Float): Boolean {
        val arm = byArm(playing, radiusMm) ?: return false
        return abs(at - arm) > max(FAR_S, FAR_PART * abs(arm - last!!.first))
    }

    /** Seconds into the side where the stylus is: the provider's word, unless the arm has left it behind. */
    private fun here(playing: Playing, radiusMm: Float): Float? {
        val at = playing.sideS ?: return null
        return if (lifted && behind(playing, at, radiusMm)) byArm(playing, radiusMm) else at
    }

    /** [playing], with the track under the stylus where the arm has left the provider behind. */
    fun placed(playing: Playing, radiusMm: Float): Playing {
        val at = here(playing, radiusMm)?.takeIf { it != playing.sideS } ?: return playing
        val starts = playing.album.sides[playing.side].starts
        val track = starts.indexOfLast { it != null && it <= at }.coerceAtLeast(0)
        return playing.copy(track = track, positionS = (at - (starts[track] ?: 0)).coerceAtLeast(0f))
    }

    fun map(playing: Playing, sizeCm: Int) =
        GrooveMap(sizeCm, playing.album.sides.getOrNull(playing.side)?.durationS, listOfNotNull(first, last).distinct())

    /**
     * The radius worked out for the beginning of [track] of the side that is up, the stylus being at [radiusMm] now;
     * null when its place cannot be worked out. Counted from where the stylus is whenever the provider says where in
     * the music that is: on a whole side, any track; on a partial one, the track that plays (back to its beginning)
     * and the one after it (by what is left of this one).
     */
    fun radiusOf(track: Int, playing: Playing, sizeCm: Int, radiusMm: Float?): Float? {
        val side = playing.album.sides.getOrNull(playing.side) ?: return null
        if (track !in side.tracks.indices) return null
        val map = map(playing, sizeCm)
        val start = side.starts[track]
        val here = radiusMm?.let { here(playing, it) }
        val ahead: Float? = when {
            radiusMm == null || playing.track == null -> null
            start != null && here != null -> start - here
            track == playing.track -> playing.positionS?.let { -it }
            else -> null
        }
        return ahead?.let { map.from(radiusMm!!, it) } ?: start?.let { map.radius(it.toFloat()) }
    }

    /** The beginning of whatever comes after the track that plays, listed or not: by what is left of this one. */
    private fun next(playing: Playing, sizeCm: Int, radiusMm: Float): Float? = playing.remainingS?.let { map(playing, sizeCm).from(radiusMm, it) }

    /**
     * Where to send the arm for the beginning of [track], from the list or as [Skipper] gives it: the place kept from
     * earlier plays, else the one worked out; null when there is neither.
     */
    fun placeOf(track: Int, playing: Playing, sizeCm: Int, radiusMm: Float): Place? =
        playing.tracks.getOrNull(track)?.beginsPulse?.let(Place::Pulses)
            ?: (if (track == playing.tracks.size) next(playing, sizeCm, radiusMm) else radiusOf(track, playing, sizeCm, radiusMm))?.let(Place::Radius)

    companion object {
        /** Chosen: the provider's place and the arm's further apart than this, or than this part of the way since both were seen, are two places. */
        private const val FAR_S = 45f
        private const val FAR_PART = 0.2f

        /** A track begun again is a matter of an LP's side; on a single there is mostly one track. */
        private const val LP_CM = 30
    }
}

/**
 * Which track "previous" and "next" mean. Touches add up: two of "next" go two tracks on, in one journey of the arm. The
 * arm lands a little early and the provider needs some seconds to name what it hears, so for [GOAL_MS] after a touch the
 * track asked for counts as the one that plays.
 */
class Skipper(private val now: () -> Long = System::currentTimeMillis) {
    private var goal: Int? = null
    private var side: Pair<String?, Int>? = null
    private var atMs = 0L

    /** The track to go to: [way] +1 for the next, -1 for the beginning of this one or, just after it, the one before. */
    fun target(playing: Playing, way: Int): Int? {
        val track = playing.track ?: return null
        val asked = goal?.takeIf { side == playing.album.id to playing.side && now() - atMs < GOAL_MS }
        val to = when {
            asked != null -> asked + way
            way < 0 && (playing.positionS ?: 0f) >= AGAIN_S -> track
            else -> track + way
        }.coerceAtLeast(0)
        val partial = playing.album.sides.getOrNull(playing.side)?.partial == true
        return to.takeIf { it < playing.tracks.size || (partial && it == track + 1) }
    }

    fun go(track: Int, playing: Playing) {
        goal = track
        side = playing.album.id to playing.side
        atMs = now()
    }

    private companion object {
        /** Chosen: about 15 s for the arm to get there and 7 to 20 for the Oceano to name the track, and some more. */
        const val GOAL_MS = 45_000L

        /** Chosen: this far into a track, "previous" is its beginning. Over the seconds the arm may land early or late. */
        const val AGAIN_S = 20f
    }
}
