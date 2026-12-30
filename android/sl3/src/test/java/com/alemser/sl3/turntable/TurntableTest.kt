package com.alemser.sl3.turntable

import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.Wire
import com.alemser.sl3.ui.hoursText
import com.alemser.sl3.ui.sideTime
import com.alemser.sl3.ui.typedHours
import com.alemser.sl3.ui.words
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.yield
import kotlinx.serialization.json.JsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import kotlinx.coroutines.test.runTest
import org.junit.Test
import java.io.IOException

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
    fun switchedOffAtTheTurntable() {
        val s = state("""{"power": "standby", "transport": null, "record": {"on": null, "size_cm": null}, "speed_select": "auto"}""")
        assertTrue(s.off)
        assertEquals("Off" to "at its power switch", words(s, live("{}")))
        assertFalse(state("""{"power": "on", "transport": "stopped"}""").off)
    }

    /** What went to the bridge, in order. */
    @Test
    fun theArmIsSentToARadiusOrToACount() = runTest {
        okhttp3.mockwebserver.MockWebServer().use { bridge ->
            repeat(2) { bridge.enqueue(okhttp3.mockwebserver.MockResponse().setBody("{}")) }
            val link = BridgeLink(com.alemser.amplink.core.BridgeClient("${bridge.hostName}:${bridge.port}"))
            link.seek(Place.Radius(135.26f))
            link.seek(Place.Pulses(77))
            assertEquals(listOf("/arm?radius_mm=135.3", "/arm?pulses=77"), List(2) { bridge.takeRequest().path })
        }
    }

    private class Line(val fail: Set<String> = emptySet()) : Link {
        val sent = mutableListOf<String>()
        override suspend fun press(key: String) { sent += key; if (key in fail) throw IOException("lost") }
        override suspend fun stylusHours(hours: Float) = Unit
        override suspend fun seek(place: Place) = Unit
    }

    @Test
    fun aHeldKeyIsAlwaysLetGo() = runBlocking {
        val line = Line()
        val remote = Remote(line, this)
        remote.hold("search_in")
        yield()
        assertEquals(listOf("search_in"), line.sent)
        assertEquals("search_in", remote.pressing)
        remote.press("play")                        // another key waits for the finger to be off
        yield()
        assertEquals(listOf("search_in"), line.sent)
        remote.letGo()
        while (remote.pressing != null) yield()
        assertEquals(listOf("search_in", SEARCH_END), line.sent)

        // The start's answer lost: the bridge may be holding the key all the same, so the end goes out.
        val bad = Line(fail = setOf("search_out"))
        val second = Remote(bad, this)
        second.hold("search_out")
        while (second.pressing != null) yield()
        assertEquals(listOf("search_out", SEARCH_END), bad.sent)
        assertEquals("lost", second.error)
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
        assertEquals("Connecting" to null, words(null, Feed.Connecting))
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
        for (key in SAID.keys + SEARCH_END) assertTrue(key, wired.has(key))
        assertFalse(keys("/sl3-today-device.json").has("play"))
    }
}
