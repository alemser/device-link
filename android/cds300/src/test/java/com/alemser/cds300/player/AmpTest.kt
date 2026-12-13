package com.alemser.cds300.player

import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Wire
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.JsonObject
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/**
 * The play that waits for the MR 780 (devices/cds300/firmware/autoplay.py), the app's side: the bridge's own routes,
 * the Oceano that listens to the amp, and what the person is told or asked.
 */
class AmpTest {
    private lateinit var bridge: MockWebServer
    private lateinit var oceano: MockWebServer

    @Before
    fun start() {
        bridge = MockWebServer().apply { start() }
        oceano = MockWebServer().apply { start() }
    }

    @After
    fun stop() {
        bridge.shutdown()
        oceano.shutdown()
    }

    private val host get() = "${bridge.hostName}:${bridge.port}"

    private fun json(code: Int, body: String) = MockResponse().setResponseCode(code).setBody(body)

    private val ask = """{"error": "amp on another input", "input_id": "aux1", "input": "Rega Planar 2", "cd_input": "cd",
        "cd_input_name": "Yamaha CD-S300", "amp_ip": "192.168.178.117"}"""

    @Test
    fun `the hold reads from the state and says what the amp is doing`() {
        val s = playerState(Wire.parseToJsonElement("""{"power": "on", "transport": "stopped",
            "hold": {"step": "warmup", "warmup_s": 22}}""") as JsonObject)
        assertEquals(Hold("warmup", 22), s.hold)
        assertEquals("Warming up the MR 780 · 22 s", holdLine(s.hold!!))
        assertEquals("Turning the MR 780 on…", holdLine(Hold("power")))
        assertEquals("Switching the MR 780 to the CD…", holdLine(Hold("input")))
        assertNull(playerState(Wire.parseToJsonElement("""{"power": "on"}""") as JsonObject).hold)
    }

    @Test
    fun `settings and play go to the bridge's own routes`() = runTest {
        val routes = PlayerRoutes(host)
        bridge.enqueue(json(200, """{"amp_power": false, "amp_input": true}"""))
        assertEquals(PlayerSettings(ampPower = false, ampInput = true), routes.settings())
        bridge.enqueue(json(200, """{"amp_power": true, "amp_input": true}"""))
        assertEquals(PlayerSettings(true, true), routes.change(PlayerSettings(true, true)))
        bridge.takeRequest()
        val patch = bridge.takeRequest()
        assertEquals("PATCH", patch.method)
        assertEquals("""{"amp_power":true,"amp_input":true}""", patch.body.readUtf8())

        bridge.enqueue(json(200, """{"power": "on"}"""))
        assertNull(routes.play())
        assertEquals("/control?target=key&name=play", bridge.takeRequest().path)
        bridge.enqueue(json(409, ask))
        val asked = routes.play()!!
        assertEquals("Rega Planar 2", asked.input)
        assertEquals("192.168.178.117", asked.ampIp)
        bridge.takeRequest()
        bridge.enqueue(json(200, """{"power": "on"}"""))
        assertNull(routes.play(switch = true))
        assertEquals("/control?target=key&name=play&switch=1", bridge.takeRequest().path)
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
    fun `the person is told or asked in a line`() {
        val a = Ask(input = "Rega Planar 2", cdInputName = "Yamaha CD-S300")
        assertEquals("Something is playing on Rega Planar 2: Side A · Pink Floyd. Stop it first, then play the CD.",
            noticeFor(a, Heard.Playing("Side A · Pink Floyd")))
        assertEquals("The MR 780 is on Rega Planar 2. Switch it to Yamaha CD-S300 and play?", questionFor(a))
    }

    private fun remote(listen: suspend (Ask) -> Heard): Pair<Remote, TestScope> {
        val scope = TestScope(UnconfinedTestDispatcher())
        return Remote(BridgeClient(host), scope, PlayerRoutes(host), listen) to scope
    }

    private fun Remote.settle() {
        repeat(200) { if (pressing == null) return; Thread.sleep(10) }
    }

    @Test
    fun `nothing heard on the other input, the amp is switched and the CD plays`() {
        val (r, _) = remote { Heard.Quiet }
        bridge.enqueue(json(409, ask))
        bridge.enqueue(json(200, """{"power": "on"}"""))
        r.press("play")
        r.settle()
        assertEquals("/control?target=key&name=play", bridge.takeRequest().path)
        assertEquals("/control?target=key&name=play&switch=1", bridge.takeRequest().path)
        assertNull(r.question)
        assertNull(r.notice)
    }

    @Test
    fun `music on the other input, nothing changes and the person is told`() {
        val (r, _) = remote { Heard.Playing("Just Like Heaven · Cure*") }
        bridge.enqueue(json(409, ask))
        r.press("play")
        r.settle()
        assertEquals(1, bridge.requestCount)
        assertTrue(r.notice!!.startsWith("Something is playing on Rega Planar 2: Just Like Heaven"))
        r.dismiss()
        assertNull(r.notice)
    }

    @Test
    fun `no Oceano to ask, the person decides`() {
        val (r, _) = remote { Heard.NoOceano }
        bridge.enqueue(json(409, ask))
        r.press("play")
        r.settle()
        assertEquals("Rega Planar 2", r.question?.input)
        bridge.enqueue(json(200, """{"power": "on"}"""))
        r.answer(true)
        r.settle()
        bridge.takeRequest()
        assertEquals("/control?target=key&name=play&switch=1", bridge.takeRequest().path)
        assertNull(r.question)
    }

    @Test
    fun `the Oceano is found by its rig reading the amp's bridge`() = runTest {
        val listener = Listener()
        val base = "http://${oceano.hostName}:${oceano.port}"
        assertEquals(Heard.NoOceano, listener.heard(listOf(base), null))
        // The rig is on another port of the same board: here nothing answers there, so this board is not the one.
        assertEquals(Heard.NoOceano, listener.heard(listOf(base), "192.168.178.117"))
        oceano.enqueue(json(200, """{"catalog_schema_version": 3, "playback": {"active": false}}"""))
        assertTrue(listener.isOceano(base))
        oceano.enqueue(json(200, """{"status": "ok"}"""))
        assertFalse(listener.isOceano(base))
    }
}
