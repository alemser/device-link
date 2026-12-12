package com.alemser.sl3.turntable

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class TracksTest {
    private val side = Side(listOf(Track("One", 200), Track("Two", 300), Track("Three", 700)), "A")
    private val album = Album("x", "Album", "Artist", listOf(side))

    @Test
    fun aSideKnowsWhenItsTracksBegin() {
        assertEquals(listOf(0, 200, 500), side.starts)
        assertEquals(1200, side.durationS)
        assertEquals(1, side.trackAt(250f))
        assertEquals(2, side.trackAt(500f))
        assertEquals(450f, Playing(album, 0, 1, 250f).sideS)
    }

    @Test
    fun aTrackOfUnknownLengthHidesWhatComesAfterIt() {
        val vague = Side(listOf(Track("One", 200), Track("Two"), Track("Three", 100)))
        assertEquals(listOf(0, 200, null), vague.starts)
        assertNull(vague.durationS)
        assertNull(Playing(Album(sides = listOf(vague)), 0, 2, 10f).sideS)
    }

    @Test
    fun withNothingSeenASideRunsFromItsLeadInToATypicalEnd() {
        val map = GrooveMap(30, 1200)
        assertFalse(map.measured)
        assertEquals(146f, map.radius(0f), 0.01f)               // never outside the lead-in
        // 81 mm of music in 1200 s: 600 s in is 40.5 mm in, less the six seconds aimed early.
        assertEquals(146f - 40.5f + 6 * 81f / 1200, map.radius(600f), 0.01f)
        assertEquals(map.radius(600f), GrooveMap(30, null).radius(600f), 0.01f)     // no lengths: a side of twenty minutes
    }

    @Test
    fun twoSightingsOfTheSideGiveItsOwnLine() {
        // A side cut to end at 80 mm: 66 mm in 1200 s. Seen 100 s and 400 s in.
        val pitch = 66f / 1200
        val map = GrooveMap(30, 1200, listOf(100f to 146f - 100 * pitch, 400f to 146f - 400 * pitch))
        assertTrue(map.measured)
        assertEquals(146f - (900 - 6) * pitch, map.radius(900f), 0.01f)
        assertEquals(pitch, map.pitch, 0.0001f)
    }

    @Test
    fun oneSightingMovesTheTypicalLineOntoTheRecord() {
        // The music begins 2 mm further in than a lead-in groove usually is.
        val map = GrooveMap(30, 1200, listOf(60f to 144f - 60 * 81f / 1200))
        assertEquals(144f - (600 - 6) * 81f / 1200, map.radius(600f), 0.01f)
    }

    @Test
    fun fromWhereTheStylusIsOnlyThePitchCounts() {
        val seeker = Seeker()
        val playing = Playing(album, 0, 1, 100f)                // 300 s into the side, 200 s of "Two" left
        // Nothing seen, and the stylus not where the typical line would have it: counted from the stylus all the same.
        assertEquals(120f - (200 - 6) * 81f / 1200, seeker.radiusOf(2, playing, 30, 120f)!!, 0.01f)
        assertEquals(120f + (100 + 6) * 81f / 1200, seeker.radiusOf(1, playing, 30, 120f)!!, 0.01f)     // back to its beginning
        assertEquals(seeker.radiusOf(2, playing, 30, 120f)!!, seeker.next(playing, 30, 120f)!!, 0.01f)
        assertNull(seeker.radiusOf(7, playing, 30, 120f))
    }

    @Test
    fun aPartialSideReachesOnlyTheTrackThatPlaysAndTheNext() {
        val seeker = Seeker()
        val alone = Playing(Album("z", sides = listOf(Side(listOf(Track("Only", 240)), "B", partial = true))), 0, 0, 60f)
        assertNull(alone.sideS)
        assertEquals(180f, alone.remainingS!!, 0.01f)
        assertEquals(100f + (60 + 6) * 81f / 1200, seeker.radiusOf(0, alone, 30, 100f)!!, 0.01f)
        assertEquals(100f - (180 - 6) * 81f / 1200, seeker.next(alone, 30, 100f)!!, 0.01f)
        seeker.note(alone, TurntableState(transport = PLAYING, arm = Arm(100f)))
        assertFalse(seeker.map(alone, 30).measured)             // its place on the side is not known: no sighting
    }

    @Test
    fun theSeekerForgetsWhenAnotherSideComesUp() {
        val seeker = Seeker()
        val state = TurntableState(transport = PLAYING, arm = Arm(140f))
        seeker.note(Playing(album, 0, 0, 100f), state)
        assertTrue(seeker.map(Playing(album, 0, 0, 100f), 30).measured)
        val other = Playing(album.copy(id = "y"), 0, 0, 5f)
        seeker.note(other, state.copy(transport = PAUSED))      // stylus up: where it hangs says nothing
        assertFalse(seeker.map(other, 30).measured)
    }
}
