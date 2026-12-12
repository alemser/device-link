package com.alemser.sl3.turntable

import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.Wire
import com.alemser.sl3.ui.hoursText
import com.alemser.sl3.ui.sideTime
import com.alemser.sl3.ui.typedHours
import com.alemser.sl3.ui.words
import kotlinx.serialization.json.JsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class TurntableTest {
    private fun state(json: String) = turntableState(Wire.parseToJsonElement(json) as JsonObject)
    private fun live(json: String) = Feed.Live(Wire.parseToJsonElement(json) as JsonObject)

    @Test
    fun readsTheStateTheBridgeWillPublish() {
        val s = state("""{"transport": "playing", "record": {"on": true, "size_cm": 30}, "speed_rpm": 33, "arm": {"radius_mm": 118.5}, "repeat": true,
            "media": {"elapsed_s": 462}, "stylus": {"down_s": 476640, "total_s": 512000}, "version": 7}""")
        assertEquals(PLAYING, s.transport)
        assertEquals(true, s.record?.on)
        assertEquals(30, s.record?.sizeCm)
        assertEquals(33, s.speedRpm)
        assertEquals(118.5f, s.arm?.radiusMm)
        assertEquals(true, s.repeat)
        assertTrue(s.known)
        assertTrue(s.turning)
        assertEquals("7:42", sideTime(s))
        assertEquals("132.4", hoursText(s.stylus?.hours))
        assertEquals(512000L, s.stylus?.totalS)
        assertNull(sideTime(s.copy(transport = STOPPED)))
    }

    @Test
    fun todaysBridgeSaysNothing() {
        val s = state("""{"power": null, "updated_at": 12, "version": 0}""")
        assertFalse(s.known)
        assertFalse(s.turning)
        assertEquals("On" to "state not read yet", words(s, live("{}")))
    }

    @Test
    fun aWrongTypeCountsAsNothingKnown() {
        assertFalse(state("""{"transport": "playing", "record": "yes"}""").known)
    }

    @Test
    fun thePlatterStandsStillOnlyAtRest() {
        assertFalse(state("""{"transport": "stopped"}""").turning)
        for (mode in listOf(STARTING, PLAYING, PAUSED, RETURNING)) assertTrue(mode, state("""{"transport": "$mode"}""").turning)
    }

    @Test
    fun theUpperCabinetsWords() {
        val feed = live("{}")
        assertEquals("No record" to null, words(state("""{"transport": "stopped", "record": {"on": false}}"""), feed))
        assertEquals("Ready" to "30 cm", words(state("""{"transport": "stopped", "record": {"on": true, "size_cm": 30}}"""), feed))
        assertEquals("Playing" to "17 cm  ·  45 rpm",
            words(state("""{"transport": "playing", "record": {"on": true, "size_cm": 17}, "speed_rpm": 45, "repeat": true}"""), feed))
        assertEquals("Stylus up" to "33⅓ rpm", words(state("""{"transport": "paused", "speed_rpm": 33}"""), feed))
        assertEquals("Off" to "or out of reach", words(null, Feed.Lost("no route")))
        assertNull(words(state("""{"transport": "returning"}"""), feed).second)
    }

    @Test
    fun theHoursTypedForTheStylus() {
        assertEquals(0f, typedHours("0"))
        assertEquals(110.5f, typedHours(" 110,5 "))
        assertEquals(110.5f, typedHours("110.5"))
        for (bad in listOf("", "abc", "-1", "1e9", "NaN", "Infinity")) assertNull(bad, typedHours(bad))
        assertEquals("—", hoursText(null))
        assertEquals("0.0", hoursText(0f))
    }

    @Test
    fun theKeysTheBridgeLists() {
        fun keys(file: String) = Keys(Wire.decodeFromString<Description>(checkNotNull(javaClass.getResource(file)).readText()))
        val wired = keys("/sl3-device.json")
        for (key in listOf("play", "stop", "cue", "repeat")) assertTrue(key, wired.has(key))
        assertFalse(keys("/sl3-today-device.json").has("play"))
    }
}
