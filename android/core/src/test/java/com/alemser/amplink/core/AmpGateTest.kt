package com.alemser.amplink.core

import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/**
 * A source's app and the amp it plays into (AmpGate.kt): finding the amp by its links, what happens before a play
 * when the amp is on another input, and the Oceano that listens to the amp.
 */
class AmpGateTest {
    private lateinit var amp: MockWebServer
    private lateinit var oceano: MockWebServer
    private var state = """{"power": "on", "warmup_s": null, "input_id": "aux1"}"""
    private var settings = SETTINGS
    private val asked = mutableListOf<String>()

    @Before
    fun start() {
        amp = MockWebServer().apply {
            dispatcher = object : Dispatcher() {
                override fun dispatch(request: RecordedRequest): MockResponse {
                    asked += "${request.method} ${request.path}"
                    return MockResponse().setBody(if (request.path == "/settings") settings else state)
                }
            }
            start()
        }
        oceano = MockWebServer().apply { start() }
    }

    @After
    fun stop() {
        amp.shutdown()
        oceano.shutdown()
    }

    private val host get() = "${amp.hostName}:${amp.port}"
    private var searches = 0

    private fun gate(name: String = "CDS300-D85E", clock: () -> Long = { 0L }) = AmpGate(name, {
        searches++
        listOf(FoundBridge("CDS300-D85E", "cds300", "192.0.2.1", "Yamaha CD-S300", "cd_player"),
            FoundBridge("MR780-D8A4", "mr780", host, "Magnat MR 780", "amplifier"))
    }, clock = clock)

    @Test
    fun `the amp is the amplifier whose links name the device`() = runTest {
        val found = gate().amp()!!
        assertEquals(host, found.host)
        assertEquals("cd", found.inputId)
        assertEquals("Yamaha CD-S300", found.inputName)
        assertEquals("Magnat MR 780", found.label)
        assertEquals("mr780", found.model)
        assertEquals(OnPlay(power = true, input = true), found.onPlay)
        assertEquals(listOf("GET /settings"), asked)      // the player's own bridge was never asked: not an amplifier
    }

    @Test
    fun `the SP103's settings, flat ids beside the three objects, name the device too`() = runTest {
        settings = SP103_SETTINGS
        val found = gate("KX393-D7A2").amp()!!
        assertEquals("tape_aux", found.inputId)
        assertEquals("Yamaha KX-393", found.inputName)
        assertEquals(OnPlay(power = true, input = false), found.onPlay)
    }

    @Test
    fun `an amp that does not link the device is passed over, and of two that do the one that is on is taken`() = runTest {
        val other = MockWebServer()
        var links = "{}"
        var power = "standby"
        other.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest) =
                MockResponse().setBody(if (request.path == "/settings") "{\"links\": $links}" else "{\"power\": \"$power\"}")
        }
        other.start()
        val both = listOf(FoundBridge("MR780-D8A4", "mr780", "${other.hostName}:${other.port}", "Magnat MR 780", "amplifier"),
            FoundBridge("SP103-D7C8", "sp103", host, "SP103", "amplifier"))
        suspend fun model() = AmpGate("CDS300-D85E", { both }).amp()?.model
        assertEquals("sp103", model())
        links = "{\"cd\": \"CDS300-D85E\"}"
        assertEquals("sp103", model())
        power = "on"
        state = "{\"power\": \"standby\"}"
        assertEquals("mr780", model())
        other.shutdown()
    }

    @Test
    fun `the amp's app offered is the one that last opened this app, else the first on the phone`() {
        assertEquals("mr780" to "MR 780", Siblings.ampApp(null) { true })
        assertEquals("sp103" to "SP103", Siblings.ampApp("sp103") { true })
        assertEquals("sp103" to "SP103", Siblings.ampApp("mr780") { it == "sp103" })
        assertEquals(null, Siblings.ampApp("sp103") { false })
    }

    @Test
    fun `a device linked to no amp does not search the Wi-Fi on every play`() = runTest {
        var now = 0L
        val g = gate("SL3-0001") { now }
        assertNull(g.amp())
        assertNull(g.before())
        assertEquals(1, searches)
        now = 61_000
        assertNull(g.amp())
        assertEquals(2, searches)
    }

    @Test
    fun `an amp once found is asked at its address, with no new search`() = runTest {
        val g = gate()
        g.amp()
        g.amp()
        assertEquals(1, searches)
    }

    @Test
    fun `on another input, the play waits for an answer`() = runTest {
        val ask = gate().before()!!
        assertEquals("aux1", ask.inputId)
        assertEquals("Rega Planar 2", ask.input)
        assertEquals("The Magnat MR 780 is on Rega Planar 2. Switch it to Yamaha CD-S300 and play?", questionFor(ask))
        assertEquals("Something is playing on Rega Planar 2: Side A · Pink Floyd. Stop it first, then play.",
            noticeFor(ask, Heard.Playing("Side A · Pink Floyd")))
    }

    @Test
    fun `nothing stands before a play on the right input, in standby, or with the switch off`() = runTest {
        state = """{"power": "on", "input_id": "cd"}"""
        assertNull(gate().before())
        state = """{"power": "standby", "input_id": "aux1"}"""      // the bridges' own business (wake.py)
        assertNull(gate().before())
        state = """{"power": "on", "input_id": "aux1"}"""
        settings = SETTINGS.replace(""""input": true""", """"input": false""")
        assertNull(gate().before())
    }

    @Test
    fun `quiet on the other input, the amp is switched and the play goes`() = runTest {
        assertEquals(Play.Go, gate().ready { Heard.Quiet })
        assertEquals("POST /control?target=key&name=select_cd", asked.last())
    }

    @Test
    fun `music on the other input, nothing changes`() = runTest {
        val way = gate().ready { Heard.Playing("Just Like Heaven · Cure*") } as Play.Told
        assertTrue(way.notice.startsWith("Something is playing on Rega Planar 2: Just Like Heaven"))
        assertFalse(asked.any { it.startsWith("POST") })
    }

    @Test
    fun `no Oceano to ask, the person decides`() = runTest {
        val g = gate()
        val way = g.ready { Heard.NoOceano } as Play.Asked
        assertFalse(asked.any { it.startsWith("POST") })
        g.switch(way.ask.amp)
        assertEquals("POST /control?target=key&name=select_cd", asked.last())
    }

    @Test
    fun `the hold's line says what the amp is doing`() {
        assertEquals("Turning the Magnat MR 780 on…", holdLine(AmpNow("standby"), "Magnat MR 780"))
        assertEquals("Warming up the Magnat MR 780 · 22 s", holdLine(AmpNow("on", 22), "Magnat MR 780"))
        assertEquals("Waiting for the amplifier…", holdLine(null))
        assertEquals("Waiting for the amplifier…", holdLine(AmpNow("on")))
    }

    @Test
    fun `only the Oceano whose rig reads this amp is asked what it hears`() {
        assertTrue(listensTo("""{"configured": true, "url": "http://192.168.178.117/events"}""", "192.168.178.117"))
        assertFalse(listensTo("""{"configured": true, "url": "http://192.168.178.99/events"}""", "192.168.178.117"))
        assertFalse(listensTo("""{"configured": false}""", "192.168.178.117"))
        assertEquals(Heard.Quiet, heardIn("""{"playback": {"active": false}}"""))
        assertEquals(Heard.Playing("Just Like Heaven · Cure*"),
            heardIn("""{"playback": {"active": true, "title": "Just Like Heaven", "artist": "Cure*"}}"""))
        assertEquals(Heard.Playing(null), heardIn("""{"playback": {"active": true}}"""))
    }

    @Test
    fun `an Oceano is known by its status, and one that reads no amp is not the one`() = runTest {
        val listener = OceanoListener()
        val base = "http://${oceano.hostName}:${oceano.port}"
        // The rig is on another port of the same board: here nothing answers there, so this board is not the one.
        assertEquals(Heard.NoOceano, listener.heard(listOf(base), "192.168.178.117"))
        oceano.enqueue(MockResponse().setBody("""{"catalog_schema_version": 3, "playback": {"active": false}}"""))
        assertTrue(listener.isOceano(base))
        oceano.enqueue(MockResponse().setBody("""{"status": "ok"}"""))
        assertFalse(listener.isOceano(base))
    }

    private companion object {
        const val SETTINGS = """{"inputs": {"cd": "Yamaha CD-S300", "aux1": "Rega Planar 2"},
            "links": {"cd": "CDS300-D85E", "tape": "KX393-D7A2"}, "welcome": "",
            "temperature": {"warn_c": 55, "hot_c": 65}, "on_play": {"power": true, "input": true}}"""

        /** As devices/sp103/firmware/settings.py serves it (`served`), cut to what matters here. */
        const val SP103_SETTINGS = """{"inputs.TAPE/AUX": "Yamaha KX-393", "links.tape_aux": "KX393-D7A2", "on_play.power": true,
            "on_play.input": false, "vu.on": false, "vu.layout": "bars",
            "inputs": {"tape_aux": "Yamaha KX-393"}, "links": {"tape_aux": "KX393-D7A2"},
            "on_play": {"power": true, "input": false}}"""
    }
}
