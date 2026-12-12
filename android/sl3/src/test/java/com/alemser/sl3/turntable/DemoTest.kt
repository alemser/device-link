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
}
