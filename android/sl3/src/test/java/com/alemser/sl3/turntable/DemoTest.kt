package com.alemser.sl3.turntable

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** The turntable inside the app does what the operating instructions say of the real one. */
class DemoTest {
    private fun Demo.wait(seconds: Int) = repeat(seconds * 10) { tick(100) }

    @Test
    fun startsAtRestWithARecordOn() {
        val s = Demo().state
        assertEquals(STOPPED, s.transport)
        assertEquals(REST_MM, s.arm?.radiusMm)
        assertEquals(30, s.record?.sizeCm)
        assertNull(s.speedRpm)
        assertNull(s.media?.elapsedS)
        assertEquals(Demo.STYLUS_S, s.stylus?.downS)
    }

    @Test
    fun startTakesTheArmToTheLeadInAndPlays() {
        val demo = Demo()
        demo.key("play")
        assertEquals(STARTING, demo.state.transport)
        assertEquals(33, demo.state.speedRpm)
        var ticks = 0
        while (demo.state.transport == STARTING && ticks++ < 100) demo.tick(100)
        assertEquals(PLAYING, demo.state.transport)
        assertEquals(146f, demo.state.arm?.radiusMm)
        assertTrue("the arm's travel and the stylus coming down take a moment", ticks in 20..40)
        demo.wait(10)
        assertEquals(10, demo.state.media?.elapsedS)
        assertEquals(Demo.STYLUS_S + 10, demo.state.stylus?.downS)
        assertTrue(demo.state.arm!!.radiusMm!! < 146f)
    }

    @Test
    fun cueingLiftsTheStylusAndTheHoursStop() {
        val demo = Demo()
        demo.key("cue")                             // at rest: nothing to lift
        assertEquals(STOPPED, demo.state.transport)
        demo.key("play")
        demo.wait(5)
        demo.key("cue")
        assertEquals(PAUSED, demo.state.transport)
        val down = demo.state.stylus?.downS
        val at = demo.state.arm?.radiusMm
        demo.wait(30)
        assertEquals(down, demo.state.stylus?.downS)
        assertEquals(at, demo.state.arm?.radiusMm)
        demo.key("cue")
        assertEquals(PLAYING, demo.state.transport)
    }

    @Test
    fun theArmStepsAndSearchesWithTheStylusUp() {
        val demo = Demo()
        demo.key("play")
        demo.wait(10)
        demo.key("cue")
        val at = demo.state.arm!!.radiusMm!!
        demo.key("step_in")
        assertEquals(at - 1f, demo.state.arm!!.radiusMm!!, 0.11f)
        demo.key("search_in")
        demo.wait(1)
        assertEquals(SEARCHING, demo.state.transport)
        demo.key(SEARCH_END)
        assertEquals(PAUSED, demo.state.transport)
        assertTrue(demo.state.arm!!.radiusMm!! < at - 10f)
        demo.key("play")                            // lowers it there
        assertEquals(PLAYING, demo.state.transport)
        demo.key("speed_45")
        assertEquals(45, demo.state.speedRpm)
        demo.key("speed_auto")
        assertEquals(33, demo.state.speedRpm)
    }

    @Test
    fun theSideEndsAndTheArmGoesHome() {
        val demo = Demo()
        demo.key("play")
        demo.wait(184)
        assertEquals(RETURNING, demo.state.transport)
        demo.wait(6)
        assertEquals(STOPPED, demo.state.transport)
        assertEquals(REST_MM, demo.state.arm?.radiusMm)
    }

    @Test
    fun repeatPlaysTheSideAgainAndStopCancelsIt() {
        val demo = Demo()
        demo.key("repeat")
        demo.key("play")
        demo.wait(184)
        assertEquals(STARTING, demo.state.transport)
        demo.wait(6)
        assertEquals(PLAYING, demo.state.transport)
        demo.key("stop")
        assertEquals(RETURNING, demo.state.transport)
        assertEquals(false, demo.state.repeat)
    }

    @Test
    fun aSingleTurnsAt45AndNothingStartsOnAnEmptyPlatter() {
        val demo = Demo()
        demo.place(17)
        demo.key("play")
        assertEquals(45, demo.state.speedRpm)
        demo.wait(1)
        demo.place(null)                            // not with the arm over the record
        assertEquals(17, demo.state.record?.sizeCm)
        demo.key("stop")
        demo.wait(6)
        demo.place(null)
        assertEquals(false, demo.state.record?.on)
        demo.key("play")
        assertEquals(STOPPED, demo.state.transport)
    }

    @Test
    fun aNewStylusStartsFromZeroAndTheTotalStays() {
        val demo = Demo()
        kotlinx.coroutines.test.runTest { demo.stylusHours(0f) }
        assertEquals(0L, demo.state.stylus?.downS)
        assertEquals(Demo.STYLUS_S, demo.state.stylus?.totalS)
    }

    @Test
    fun namesWhatPlaysOnlyWhileMusicComesOffTheRecord() {
        val demo = Demo()
        assertNull(demo.playing)
        demo.key("play")
        demo.wait(3)
        assertEquals("Lead-in", demo.playing?.let { it.tracks[it.track!!].title })
        demo.wait(40)
        assertEquals(1, demo.playing?.track)
        demo.key("stop")
        demo.wait(6)
        assertNull(demo.playing)
    }

    @Test
    fun theArmGoesWhereItIsSentAndPlaysThere() {
        val demo = Demo()
        demo.arm(100f)                              // at rest: nothing to search
        assertEquals(STOPPED, demo.state.transport)
        demo.key("play")
        demo.wait(5)
        demo.arm(100f)
        assertEquals(SEARCHING, demo.state.transport)
        demo.wait(1)
        assertEquals(SEARCHING, demo.state.transport)
        demo.wait(5)
        assertEquals(PLAYING, demo.state.transport)
        assertTrue(demo.state.arm!!.radiusMm!! in 98f..100f)
        demo.arm(10f)                               // never past the side's end
        demo.wait(6)
        assertTrue(demo.state.arm!!.radiusMm!! > 60f)
    }

    @Test
    fun theAppFindsATrackOfTheDemoRecord() {
        val demo = Demo()
        val seeker = Seeker()
        demo.key("play")
        repeat(50) { demo.tick(100); seeker.note(demo.playing, demo.state) }         // a few seconds heard: one sighting
        demo.arm(seeker.radiusOf(3, demo.playing!!, 30, demo.state.arm?.radiusMm)!!)
        repeat(80) { demo.tick(100); seeker.note(demo.playing, demo.state) }
        assertEquals(PLAYING, demo.state.transport)
        // "Hall Effect" begins 108 s into the side. The arm lands before it, and not by much: the end of "Cueing".
        val side = demo.playing!!.sideS!!
        assertTrue("landed $side s into the side", side in 90f..108f)
        // With two sightings far apart, the map is the demo's own line: six seconds early, as aimed.
        demo.arm(seeker.radiusOf(1, demo.playing!!, 30, demo.state.arm?.radiusMm)!!)
        repeat(80) { demo.tick(100) }
        val again = demo.playing!!.sideS!! - 2f      // two seconds played since the stylus came down, give or take
        assertTrue("landed $again s into the side", again in 28f..38f)
    }

    @Test
    fun aRecordLentToTheDemoPlaysAtItsOwnLength() {
        val demo = Demo()
        val seeker = Seeker()
        val album = Album("x", "An Album", "An Artist", listOf(
            Side(listOf(Track("One", 300), Track("Two", 300)), "A"),
            Side(listOf(Track("Three", 200), Track("Four", 400)), "B"),
        ))
        demo.lend(album, 1)
        demo.key("play")
        repeat(60) { demo.tick(100) }
        val playing = demo.playing!!
        assertEquals(album, playing.album)
        assertEquals(1, playing.side)
        assertEquals(0, playing.track)
        assertTrue("${playing.positionS} s into it", playing.positionS!! in 1f..5f)     // the demo's stylus, just down
        demo.lend(null)                                         // not with the stylus on it
        assertEquals(album, demo.playing!!.album)
        // "Four" begins 200 s into a side of ten minutes: the arm lands a little before it, and is in it soon after.
        demo.arm(seeker.next(playing, 30, demo.state.arm!!.radiusMm!!)!!)
        repeat(60) { demo.tick(100) }
        assertTrue("landed ${demo.playing!!.sideS} s into the side", demo.playing!!.sideS!! in 185f..200f)
        repeat(150) { demo.tick(100) }
        assertEquals(1, demo.playing!!.track)
        demo.key("stop")
        repeat(100) { demo.tick(100) }
        demo.lend(null)
        demo.key("play")
        repeat(60) { demo.tick(100) }
        assertEquals(Demo.ALBUM, demo.playing!!.album)
    }
}
