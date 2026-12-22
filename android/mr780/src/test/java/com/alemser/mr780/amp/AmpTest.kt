package com.alemser.mr780.amp

import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Wire
import com.alemser.amplink.core.Font5x7
import com.alemser.mr780.ui.volumeText
import kotlinx.serialization.json.JsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * The app against the bridge's own descriptions and state: `mr780-today-device.json` is what the bridge installed
 * today serves, `mr780-board-device.json` what it will with the interposer board (both written by
 * devices/mr780/tools/simulator.py from firmware/device.py).
 */
class AmpTest {
    private fun amp(bridge: String) = Amp(Wire.decodeFromString<Description>(
        checkNotNull(javaClass.getResource("/mr780-$bridge-device.json")).readText()))

    private fun state(json: String) = ampState(Wire.parseToJsonElement(json) as JsonObject)

    @Test
    fun `today's bridge has the remote's keys and no panel keys or temperature`() {
        val amp = amp("today")
        assertTrue(amp.has("power_toggle") && amp.has("mute") && amp.has("tune_up"))
        assertFalse(amp.has("direct") || amp.has("dim") || amp.has("mono"))
        assertTrue(amp.hasVolume)
        assertFalse(amp.hasTemperature)
        assertEquals(15, amp.inputs.size)
        assertEquals("select_phono", amp.inputs.first { it.id == "phono" }.key)
    }

    @Test
    fun `the board adds the panel's keys and the temperature`() {
        val amp = amp("board")
        assertTrue(amp.has("direct") && amp.has("dim") && amp.has("mono"))
        assertTrue(amp.hasTemperature)
    }

    @Test
    fun `every input is in exactly one family`() {
        val families = byFamily(amp("board").inputs)
        assertEquals(listOf("Analogue", "Digital", "Wireless and radio"), families.map { it.first })
        assertEquals(15, families.sumOf { it.second.size })
    }

    @Test
    fun `the state is read as the bridge writes it`() {
        val s = state("""{"power": "on", "warmup_s": 19, "volume_db": -36.0, "muted": false, "direct": null,
            "input": "CD", "input_id": "cd", "lcd": [" MAGNAT  MR780  ", "  WARM UP  19   "], "updated_at": 5, "version": 3,
            "temperature_c": 28.5, "brightness": "low"}""")
        assertTrue(s.on && s.warmingUp)
        assertEquals(-36.0, s.volumeDb)
        assertEquals("cd", s.inputId)
        assertNull(s.direct)
        assertEquals(28.5, s.temperatureC)
        assertEquals(2, s.lcd.size)
        assertNull(s.glass)
        assertEquals(s.lcd, s.shown)
    }

    @Test
    fun `the display as the owner sees it, with the interposer's names`() {
        val s = state("""{"power": "on", "lcd": ["       CD       ", "   Volume  -30dB"],
            "glass": [" Yamaha CD-S300 ", "   Volume  -30dB"]}""")
        assertEquals(" Yamaha CD-S300 ", s.shown[0])
        assertEquals("       CD       ", s.lcd[0])
    }

    @Test
    fun `unknown is not off`() {
        val s = state("""{"power": null, "lcd": []}""")
        assertFalse(s.on)
        assertFalse(s.standby)
        assertNull(s.muted)
        assertNull(s.temperatureC)
    }

    @Test
    fun `the knob queues few steps up and turning back takes them away`() {
        assertEquals(1, queued(0, 1))
        assertEquals(MAX_QUEUED_UP, queued(MAX_QUEUED_UP, 1))
        assertEquals(MAX_QUEUED_UP, queued(0, 50))
        assertEquals(1, queued(3, -2))
        assertEquals(-MAX_QUEUED_DOWN, queued(0, -50))
    }

    @Test
    fun `the volume reads as on the amp`() {
        assertEquals("−36", volumeText(-36.0))
        assertEquals("0", volumeText(0.0))
        assertEquals("+2", volumeText(2.0))
        assertEquals("– –", volumeText(null))
    }

    @Test
    fun `the display's character set covers printable ASCII`() {
        // "I": a centre column of seven dots between two bars; a space lights nothing.
        assertEquals(listOf(0x00, 0x41, 0x7F, 0x41, 0x00), Font5x7.columns('I').toList())
        assertTrue(Font5x7.columns(' ').all { it == 0 })
        assertTrue((' '..'~').all { Font5x7.columns(it).size == Font5x7.WIDTH })
        assertEquals(Font5x7.columns('?').toList(), Font5x7.columns('é').toList())
        assertFalse(Font5x7.columns('~').toList() == Font5x7.columns('?').toList())
    }
}
