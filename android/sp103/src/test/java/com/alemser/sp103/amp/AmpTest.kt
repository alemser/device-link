package com.alemser.sp103.amp

import com.alemser.amplink.core.Description
import com.alemser.amplink.core.FoundBridge
import com.alemser.amplink.core.Wire
import kotlinx.serialization.json.JsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * The app against the bridge's own description, settings and state: `sp103-device.json` is what
 * devices/sp103/firmware/device.py writes, `sp103-fields.json` and `sp103-settings.json` what the amp's bridge served
 * at `/settings/fields` and `/settings` on 2026-12-16, with the CD player linked to CD and "turn the amp on" set, as
 * the Source page saves them.
 */
class AmpTest {
    private fun resource(name: String) = checkNotNull(javaClass.getResource("/$name")).readText()
    private val amp = Amp(Wire.decodeFromString<Description>(resource("sp103-device.json")))
    private val fields = Wire.decodeFromString<List<Field>>(resource("sp103-fields.json"))
    private val settings = Wire.parseToJsonElement(resource("sp103-settings.json")) as JsonObject

    private fun state(json: String) = ampState(Wire.parseToJsonElement(json) as JsonObject)

    @Test
    fun `the bridge lists what the panel offers`() {
        assertTrue(amp.has(Amp.POWER))
        assertTrue(listOf(Amp.VOLUME, Amp.BASS, Amp.TREBLE, Amp.BALANCE).all(amp::steps))
        assertTrue(amp.switches(Amp.LOUDNESS) && amp.switches(Amp.SPEAKERS))
        assertEquals(listOf("phono", "tuner", "tape_aux", "cd", "dvd", "dab"), amp.inputs.map { it.id })
        assertTrue(amp.inputs.all { it.id in PANEL_PRINT })
        assertEquals("select_tape_aux", amp.inputs[2].key)
    }

    @Test
    fun `the state is read as the bridge writes it`() {
        val s = state("""{"power": "on", "volume_db": -20.0, "input": "DAB", "input_id": "dab", "input_name": "AirPlay/BT",
            "bass_db": 2, "treble_db": 0, "balance": {"side": "L", "db": -5.0}, "loudness": false, "speakers": true,
            "screen": "normal", "firmware": "1.0", "lcd": ["Volume -20.00 dB", "DAB             "], "updated_at": 3747990, "version": 5}""")
        assertTrue(s.on)
        assertEquals(-20.0, s.volumeDb)
        assertEquals(2.0, s.bassDb)
        assertEquals("L", s.balance?.side)
        assertEquals(false, s.loudness)
    }

    @Test
    fun `what the bridge doesn't know yet stays unknown`() {
        val s = state("""{"power": "standby", "volume_db": -70.0, "bass_db": null, "balance": null, "loudness": null,
            "lcd": ["                ", "                "]}""")
        assertTrue(s.standby)
        assertNull(s.bassDb)
        assertNull(s.balance)
        assertNull(s.loudness)
        assertEquals("– –", toneText(s.bassDb))
        assertEquals("– –", balanceText(s.balance))
        assertNull(balanceLean(s.balance))
        assertEquals(AmpState(), state("""{"power": 3}"""))
    }

    @Test
    fun `the volume is written as the amp's display writes it`() {
        assertEquals("−21.25", volumeText(-21.25))
        assertEquals("0.00", volumeText(0.0))
        assertEquals("– –", volumeText(null))
    }

    @Test
    fun `the knob shows the steps still going out, within the amp's scale`() {
        assertEquals(-17.5, volumeShown(-20.0, 2))
        assertEquals(0.0, volumeShown(-1.25, 3))
        assertEquals(-78.75, volumeShown(-77.5, -4))
        assertNull(volumeShown(null, 2))
    }

    @Test
    fun `turning up queues few steps, and turning back takes them away`() {
        assertEquals(MAX_QUEUED_UP, queued(MAX_QUEUED_UP, 1))
        assertEquals(1, queued(2, -1))
        assertEquals(-MAX_QUEUED_DOWN, queued(-MAX_QUEUED_DOWN, -3))
    }

    @Test
    fun `the balance leans to the side the amp names`() {
        assertEquals(-5.0, balanceLean(Balance("L", -5.0)))
        assertEquals(10.0, balanceLean(Balance("R", -10.0)))
        assertEquals(0.0, balanceLean(Balance(null, 0.0)))
        assertNull(balanceLean(Balance(null, -2.5)))        // off centre, the amp's bar not saying which way yet
        assertEquals("Centre", balanceText(Balance(null, 0.0)))
        assertEquals("L 5.00 dB", balanceText(Balance("L", -5.0)))
        assertEquals("2.50 dB", balanceText(Balance(null, -2.5)))
    }

    @Test
    fun `typed text is made to fit the display`() {
        assertEquals("Cafe Muller", lcdText("Café Müller"))
        assertEquals("Rega Planar 2 (m", lcdText("Rega Planar 2 (mk II)"))
        assertEquals("ab", lcdText("a\\~b"))            // the display's own characters for these are others
        assertEquals("     SP103      ", centred("SP103"))
    }

    @Test
    fun `the display shows the owner's name for the input, as the bridge swaps it in`() {
        val s = state("""{"power": "on", "input": "TUNER", "input_name": "Rega Planar 2", "lcd": ["Volume -20.00 dB", "TUNER           "]}""")
        assertEquals(listOf("Volume -20.00 dB", "Rega Planar 2   "), shownLines(s, null))
        // A menu screen passes through as the controller wrote it.
        val bass = state("""{"power": "on", "input": "TUNER", "input_name": "Rega Planar 2", "lcd": ["Bass   2 dB     ", "■■■■■■■■■       "]}""")
        assertEquals(bass.lcd, shownLines(bass, settings))
    }

    @Test
    fun `the about screen is the owner's, centred`() {
        val s = state("""{"power": "on", "lcd": ["Amplifier SP103 ", "SW version 1.0  "]}""")
        assertEquals(listOf("   Oceano Amp   ", "    AS SP103    "), shownLines(s, settings))
        assertEquals(s.lcd, shownLines(s, null))
    }

    @Test
    fun `a device found on the network is offered the input it most likely plays into`() {
        val cd = FoundBridge("CDS300-D85E", "cds300", "192.168.178.116", "Yamaha CD-S300", "cd_player")
        val deck = FoundBridge("KX393-D7A2", "kx393", "192.168.178.118", "Yamaha KX-393", "tape_deck")
        val other = FoundBridge("MR780-D8A4", "mr780", "192.168.178.117", "Magnat MR 780", "amplifier")
        val ids = amp.inputs.map { it.id }
        assertEquals(listOf(cd to "cd", deck to "tape_aux"), suggestions(listOf(cd, deck, other), emptyMap(), ids))
        // Linked already: not offered again; its input taken: the next likely one.
        assertEquals(listOf(deck to "tape_aux"), suggestions(listOf(cd, deck), mapOf("cd" to "CDS300-D85E"), ids))
        assertEquals(listOf(cd to "dvd"), suggestions(listOf(cd), mapOf("cd" to "SOMETHING-0001"), ids))
        assertEquals("Yamaha CD-S300", nameFor(cd))
        assertTrue(ids.all { it in AMP_NAME })
    }

    @Test
    fun `the bridge's chip temperature is read when it is there`() {
        assertEquals(41.0, ampState(Wire.parseToJsonElement("""{"power": "on", "temperature_c": 41.0}""") as JsonObject).temperatureC)
        assertEquals("41 °C", temperatureText(41.0))
        assertNull(temperatureText(ampState(Wire.parseToJsonElement("""{"power": "on"}""") as JsonObject).temperatureC))
    }

    @Test
    fun `the settings come in the bridge's groups, and only those that apply`() {
        val shown = groups(fields, settings)
        assertEquals(listOf("Input names", "Boot screen", "About screen", "VU meter", "Linked devices"), shown.map { it.first })
        // The VU is off in these settings, so its layout waits. Nothing asks for the board's address: the bridge finds it.
        assertEquals(listOf("vu.on"), shown.first { it.first == "VU meter" }.second.map { it.id })
        val layout = fields.first { it.id == "vu.layout" }
        assertEquals("Yamaha KX-393", layout.labels[layout.values.indexOf("kx393")])
    }
}
