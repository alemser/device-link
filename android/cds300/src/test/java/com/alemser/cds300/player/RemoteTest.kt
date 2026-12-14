package com.alemser.cds300.player

import com.alemser.amplink.core.AmpGate
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.FoundBridge
import com.alemser.amplink.core.Heard
import com.alemser.amplink.core.Wire
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.serialization.json.JsonObject
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/**
 * A play from the app with the MR 780 on another input: the amp is looked at first (core's AmpGate), and the player
 * only ever gets the same play key as from anywhere else.
 */
class RemoteTest {
    private lateinit var player: MockWebServer
    private lateinit var amp: MockWebServer
    private val toPlayer = mutableListOf<String>()
    private val toAmp = mutableListOf<String>()
    private var ampState = """{"power": "on", "input_id": "aux1"}"""

    private fun server(log: MutableList<String>, body: (String) -> String) = MockWebServer().apply {
        dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                log += "${request.method} ${request.path}"
                return MockResponse().setBody(body(request.path.orEmpty()))
            }
        }
        start()
    }

    @Before
    fun start() {
        player = server(toPlayer) { """{"power": "on", "transport": "playing"}""" }
        amp = server(toAmp) { if (it == "/settings") SETTINGS else ampState }
    }

    @After
    fun stop() {
        player.shutdown()
        amp.shutdown()
    }

    private fun remote(listen: suspend () -> Heard): Remote {
        val gate = AmpGate("CDS300-D85E", { listOf(FoundBridge("MR780-D8A4", "mr780", "${amp.hostName}:${amp.port}", "Magnat MR 780", "amplifier")) })
        return Remote(BridgeClient("${player.hostName}:${player.port}"), TestScope(UnconfinedTestDispatcher()), gate) { listen() }
    }

    private fun Remote.settle() {
        repeat(300) { if (pressing == null) return; Thread.sleep(10) }
    }

    @Test
    fun `the hold reads from the state`() {
        val s = playerState(Wire.parseToJsonElement("""{"power": "on", "transport": "paused", "hold": {"by": "MR780-D8A4"}}""") as JsonObject)
        assertEquals(Hold("MR780-D8A4"), s.hold)
        assertNull(playerState(Wire.parseToJsonElement("""{"power": "on"}""") as JsonObject).hold)
    }

    @Test
    fun `the amp on the CD, or in standby, and the play just goes`() {
        ampState = """{"power": "standby", "input_id": "aux1"}"""
        val r = remote { error("nobody is asked") }
        r.press("play")
        r.settle()
        assertEquals(listOf("POST /control?target=key&name=play"), toPlayer)
        assertTrue(toAmp.none { it.startsWith("POST") })
    }

    @Test
    fun `nothing heard on the other input, the amp is switched and the CD plays`() {
        val r = remote { Heard.Quiet }
        r.press("play")
        r.settle()
        assertEquals("POST /control?target=key&name=select_cd", toAmp.last())
        assertEquals(listOf("POST /control?target=key&name=play"), toPlayer)
        assertNull(r.question)
        assertNull(r.notice)
    }

    @Test
    fun `music on the other input, nothing changes and the person is told`() {
        val r = remote { Heard.Playing("Just Like Heaven · Cure*") }
        r.press("play")
        r.settle()
        assertTrue(toPlayer.isEmpty() && toAmp.none { it.startsWith("POST") })
        assertTrue(r.notice!!.startsWith("Something is playing on Rega Planar 2: Just Like Heaven"))
        r.dismiss()
        assertNull(r.notice)
    }

    @Test
    fun `no Oceano to ask, the person decides`() {
        val r = remote { Heard.NoOceano }
        r.press("play")
        r.settle()
        assertEquals("Rega Planar 2", r.question?.input)
        assertTrue(toPlayer.isEmpty())
        r.answer(true)
        r.settle()
        assertEquals("POST /control?target=key&name=select_cd", toAmp.last())
        assertEquals(listOf("POST /control?target=key&name=play"), toPlayer)
        assertNull(r.question)
    }

    @Test
    fun `not now, and nothing is sent`() {
        val r = remote { Heard.NoOceano }
        r.press("play")
        r.settle()
        r.answer(false)
        r.settle()
        assertTrue(toPlayer.isEmpty() && toAmp.none { it.startsWith("POST") })
    }

    private companion object {
        const val SETTINGS = """{"inputs": {"cd": "Yamaha CD-S300", "aux1": "Rega Planar 2"},
            "links": {"cd": "CDS300-D85E"}, "on_play": {"power": true, "input": true}}"""
    }
}
