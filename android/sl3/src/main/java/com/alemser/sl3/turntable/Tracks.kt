package com.alemser.sl3.turntable

/**
 * What is on the platter, as someone who knows the record says it: the turntable itself only knows a record's size.
 * The app asks a "now playing" provider (Provider.kt) and, with the arm's position from the bridge, works out where
 * on the record each track begins, so that the arm can be sent there.
 */
data class Track(val title: String, val durationS: Int? = null)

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
 * from record to record. The map is a straight line through what is known, in this order of worth:
 *
 * 1. Two moments of this very side seen while it played ([seen]: seconds into the side against the arm's radius).
 * 2. One such moment, and a typical end for the side.
 * 3. Nothing seen: the side from its lead-in groove to a typical end, by its tracks' lengths (a typical length when
 *    they are not known).
 *
 * It is an estimate: a loud passage is cut wider than a quiet one, so the line is off by some grooves in the middle
 * of a side. A seek aims a little early ([EARLY_S]) so that the beginning of a track is not what gets lost.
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
        val typical = (leadIn - if (small) TYPICAL_END_17_MM else TYPICAL_END_MM) /
            (sideDurationS?.takeIf { it > 0 }?.toFloat() ?: if (small) TYPICAL_SIDE_17_S else TYPICAL_SIDE_S)
        val own = if (first != null && last != null && last.first - first.first >= APART_S) {
            ((first.second - last.second) / (last.first - first.first)).takeIf { it > 0 }
        } else {
            null
        }
        pitch = own ?: typical
        start = last?.let { it.second + pitch * it.first } ?: leadIn
    }

    /** True when the line comes from this side's own playing, not only from typical figures. */
    val measured = seen.isNotEmpty()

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

        /** Two sightings closer than this are one: the arm's pulses are too coarse to take a slope from them. */
        private const val APART_S = 60f
    }
}

/**
 * What the app has seen of the side that is playing: the first and the latest moment when it knew both where the
 * music was (the provider) and where the stylus was (the bridge). From them, [GrooveMap] places the side's tracks.
 * Forgotten when another record or side comes up. A seek does not spoil it: where a moment of the music lies on the
 * record does not change with how the stylus got there.
 */
class Seeker {
    private var side: Pair<String?, Int>? = null
    private var first: Pair<Float, Float>? = null
    private var last: Pair<Float, Float>? = null

    fun note(playing: Playing?, state: TurntableState?) {
        val now = playing?.let { it.album.id to it.side }
        if (now != side) {
            side = now
            first = null
            last = null
        }
        val at = playing?.sideS ?: return
        val radius = state?.arm?.radiusMm?.takeIf { state.transport == PLAYING } ?: return
        if (first == null) first = at to radius
        last = at to radius
    }

    fun map(playing: Playing, sizeCm: Int) =
        GrooveMap(sizeCm, playing.album.sides.getOrNull(playing.side)?.durationS, listOfNotNull(first, last).distinct())

    /**
     * Where to send the arm for the beginning of [track] of the side that is up, the stylus being at [radiusMm] now;
     * null when its place cannot be worked out. Counted from where the stylus is whenever the provider says where in
     * the music that is: on a whole side, any track; on a partial one, the track that plays (back to its beginning)
     * and the one after it (by what is left of this one).
     */
    fun radiusOf(track: Int, playing: Playing, sizeCm: Int, radiusMm: Float?): Float? {
        val side = playing.album.sides.getOrNull(playing.side) ?: return null
        if (track !in side.tracks.indices) return null
        val map = map(playing, sizeCm)
        val start = side.starts[track]
        val here = playing.sideS
        val ahead: Float? = when {
            radiusMm == null || playing.track == null -> null
            start != null && here != null -> start - here
            track == playing.track -> playing.positionS?.let { -it }
            track == playing.track + 1 -> playing.remainingS
            else -> null
        }
        return ahead?.let { map.from(radiusMm!!, it) } ?: start?.let { map.radius(it.toFloat()) }
    }

    /** The beginning of whatever comes after the track that plays, listed or not: by what is left of this one. */
    fun next(playing: Playing, sizeCm: Int, radiusMm: Float): Float? = playing.remainingS?.let { map(playing, sizeCm).from(radiusMm, it) }
}

/** The track that [sideS] falls in. */
fun Side.trackAt(sideS: Float): Int? = starts.indexOfLast { it != null && it <= sideS }.takeIf { it >= 0 }
