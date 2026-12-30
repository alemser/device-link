package com.alemser.sl3.turntable

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TracksTest {
    private val side = Side(listOf(Track("One", 200), Track("Two", 300), Track("Three", 700)), "A")
    private val album = Album("x", "Album", "Artist", listOf(side))

    @Test
    fun aSideKnowsWhenItsTracksBegin() {
        assertEquals(listOf(0, 200, 500), side.starts)
        assertEquals(1200, side.durationS)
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
        assertEquals(146f, map.radius(0f), 0.01f)               // never outside the lead-in
        // 81 mm of music in 1200 s: 600 s in is 40.5 mm in, less the six seconds aimed early.
        assertEquals(146f - 40.5f + 6 * 81f / 1200, map.radius(600f), 0.01f)
        assertEquals(map.radius(600f), GrooveMap(30, null).radius(600f), 0.01f)     // no lengths: the same
        assertEquals(map.pitch, GrooveMap(30, 700).pitch, 0.0001f)                  // a short side isn't cut wider
        assertEquals(96f / 1800, GrooveMap(30, 1800).pitch, 0.0001f)                // a long one has to fit
    }

    @Test
    fun theMoreIsSeenOfTheSideTheMoreTheLineIsItsOwn() {
        // A side cut to end at 80 mm: 66 mm in 1200 s. Seen from 100 s in, for five minutes and then for fifteen.
        val own = 66f / 1200
        val typical = 81f / 1200
        fun seen(to: Float) = GrooveMap(30, 1200, listOf(100f to 146f - 100 * own, to to 146f - to * own))
        assertEquals((typical + own) / 2, seen(400f).pitch, 0.0001f)
        assertEquals(typical / 4 + own * 3 / 4, seen(1000f).pitch, 0.0001f)
        assertEquals(146f - 400 * own - (500 - 6) * seen(400f).pitch, seen(400f).radius(900f), 0.01f)
        // The pulses' coarseness in the first seconds hardly moves it.
        assertEquals(typical, GrooveMap(30, 1200, listOf(10f to 145f, 15f to 144f)).pitch, typical * 0.04f)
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
        assertNull(seeker.radiusOf(7, playing, 30, 120f))
    }

    @Test
    fun aKeptPlaceIsGoneToAndTheRestIsWorkedOut() {
        val known = Side(listOf(Track("One", 200), Track("Two", 300, beginsPulse = 77), Track("Three", 700)), "A")
        val playing = Playing(album.copy(sides = listOf(known)), 0, 0, 30f)
        val seeker = Seeker()
        assertEquals(Place.Pulses(77), seeker.placeOf(1, playing, 30, 144f))
        assertEquals(Place.Radius(seeker.radiusOf(2, playing, 30, 144f)!!), seeker.placeOf(2, playing, 30, 144f))
        assertNull(seeker.placeOf(7, playing, 30, 144f))
    }

    @Test
    fun aTrackBeginsWhereTheMiddleOfItsPlaysSays() {
        assertNull(beginsAt(emptyList()))
        assertNull(beginsAt(listOf(ArmPoint(146_950, 62f))))                                    // too far in to tell
        assertEquals(77, beginsAt(listOf(ArmPoint(19_218, 84f), ArmPoint(32_398, 88f))))        // two plays, 2026-12-30
        assertEquals(77, beginsAt(listOf(ArmPoint(19_218, 84f), ArmPoint(10_000, 120f), ArmPoint(32_398, 88f))))    // one is wrong
    }

    @Test
    fun aPartialSideReachesOnlyTheTrackThatPlaysAndTheNext() {
        val seeker = Seeker()
        val alone = Playing(Album("z", sides = listOf(Side(listOf(Track("Only", 240)), "B", partial = true))), 0, 0, 60f)
        assertNull(alone.sideS)
        assertEquals(180f, alone.remainingS!!, 0.01f)
        assertEquals(100f + (60 + 6) * 81f / 1200, seeker.radiusOf(0, alone, 30, 100f)!!, 0.01f)
        assertEquals(100f - (180 - 6) * 81f / 1200, (seeker.placeOf(1, alone, 30, 100f) as Place.Radius).mm, 0.01f)
        seeker.note(alone, TurntableState(transport = PLAYING, arm = Arm(100f)))
        assertEquals(GrooveMap(30, null).radius(300f), seeker.map(alone, 30).radius(300f), 0.01f)   // its place on the side is not known: no sighting
    }

    @Test
    fun theSeekerForgetsWhenAnotherSideComesUp() {
        val seeker = Seeker()
        val state = TurntableState(transport = PLAYING, arm = Arm(140f))
        seeker.note(Playing(album, 0, 0, 100f), state)
        val typical = GrooveMap(30, 1200).radius(300f)
        assertNotEquals(typical, seeker.map(Playing(album, 0, 0, 100f), 30).radius(300f), 0.1f)
        val other = Playing(album.copy(id = "y"), 0, 0, 5f)
        seeker.note(other, state.copy(transport = PAUSED))      // stylus up: where it hangs says nothing
        assertEquals(typical, seeker.map(other, 30).radius(300f), 0.01f)
    }

    @Test
    fun onceTheStylusHasBeenUpAProviderLeftBehindIsNotBelieved() {
        val pitch = 81f / 1200
        fun radius(s: Float) = 146f - s * pitch
        fun state(s: Float, transport: String = PLAYING) = TurntableState(transport = transport, arm = Arm(radius(s)))
        val seeker = Seeker()
        seeker.note(Playing(album, 0, 1, 10f), state(210f))
        seeker.note(Playing(album, 0, 1, 180f), state(380f))
        // "Two" from its beginning again. The Oceano goes on counting: 200 s in, with the stylus 10 s in.
        seeker.note(Playing(album, 0, 1, 190f), state(300f, SEARCHING))
        val stale = Playing(album, 0, 1, 200f)
        seeker.note(stale, state(210f))
        assertEquals(radius(500f - 6), seeker.radiusOf(2, stale, 30, radius(210f))!!, 0.2f)
        // It finds the place again: believed again.
        seeker.note(Playing(album, 0, 1, 30f), state(230f))
        assertEquals(radius(500f - 6), seeker.radiusOf(2, Playing(album, 0, 1, 30f), 30, radius(230f))!!, 0.2f)
        // The stylus down all along, and the provider names another track: it had been wrong.
        seeker.note(Playing(album, 0, 2, 100f), state(235f))
        assertEquals(radius(235f) + (100 + 6) * pitch, seeker.radiusOf(2, Playing(album, 0, 2, 100f), 30, radius(235f))!!, 0.2f)
    }

    @Test
    fun theTrackIsTheOneUnderTheStylusWhenTheProviderIsLeftBehind() {
        // 2026-12-28, side A of a record on the turntable: "next" at 31 s of the first track, and 47 s after landing the
        // Oceano still counted the first track, at 87 s.
        val lengths = listOf(203, 215, 240, 183, 120, 304)
        val record = Album("p", sides = listOf(Side(lengths.map { Track("$it", it) }, "A")))
        fun state(mm: Float, transport: String = PLAYING) = TurntableState(transport = transport, arm = Arm(mm))
        val seeker = Seeker()
        seeker.note(Playing(record, 0, 0, 15f), state(147.9f))
        seeker.note(Playing(record, 0, 0, 31f), state(146.7f))
        seeker.note(Playing(record, 0, 0, 40f), state(140f, SEARCHING))
        val stale = Playing(record, 0, 0, 87f)
        seeker.note(stale, state(132.7f))
        val here = seeker.placed(stale, 132.7f)
        assertEquals(1, here.track)
        assertEquals(2, Skipper { 0L }.target(here, 1))
        assertEquals(1, Skipper { 0L }.target(here, -1))
        // Nothing amiss: the provider's own word.
        val fresh = Playing(record, 0, 0, 31f)
        assertEquals(fresh, Seeker().placed(fresh, 146.7f))
    }

    @Test
    fun previousIsThisTrackAgainAndThenTheOneBefore() {
        val skipper = Skipper { 0L }
        assertEquals(1, skipper.target(Playing(album, 0, 1, 100f), -1))
        assertEquals(0, skipper.target(Playing(album, 0, 1, 5f), -1))
        assertEquals(0, skipper.target(Playing(album, 0, 0, 5f), -1))       // the side again
        assertEquals(2, skipper.target(Playing(album, 0, 1, 100f), 1))
        assertNull(skipper.target(Playing(album, 0, 2, 100f), 1))           // nothing after the last
        assertNull(skipper.target(Playing(album, 0, null), 1))
        val alone = Playing(Album("z", sides = listOf(Side(listOf(Track("Only", 240)), "B", partial = true))), 0, 0, 60f)
        assertEquals(1, skipper.target(alone, 1))                           // there may be one that the provider didn't list
    }

    @Test
    fun touchesAddUpAndTheTrackAskedForCountsUntilItIsNamed() {
        var now = 0L
        val skipper = Skipper { now }
        val playing = Playing(album, 0, 0, 100f)
        skipper.go(skipper.target(playing, 1)!!, playing)
        assertEquals(2, skipper.target(playing, 1))                         // two touches: two tracks on
        now = 30_000                                                        // landed early: "One" is still named
        assertEquals(2, skipper.target(playing, 1))
        assertEquals(0, skipper.target(playing, -1))
        assertEquals(1, skipper.target(playing.copy(album = album.copy(id = "y")), 1))
        now = 60_000
        assertEquals(1, skipper.target(playing, 1))
    }
}
