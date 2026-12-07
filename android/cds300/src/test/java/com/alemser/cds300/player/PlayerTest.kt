package com.alemser.cds300.player

import com.alemser.amplink.core.Wire
import kotlinx.serialization.json.JsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** The app's side of the CD-S300's /state (devices/cds300/firmware/ponte.py, State; vfd.py, the icon map). */
class PlayerTest {
    private fun state(json: String) = playerState(Wire.parseToJsonElement(json) as JsonObject)

    @Test
    fun `the state reads as the bridge writes it`() {
        val s = state("""{"power": "on", "lcd": ["  3    2:17 "], "icons": "00000000000800000000", "transport": "playing",
            "media": {"track": 3, "elapsed_s": 137}, "disc": {"tracks": 12, "total_s": 3697}, "updated_at": 1, "version": 4}""")
        assertTrue(s.playing && s.on)
        assertEquals(3, s.media.track)
        assertEquals(137, s.media.elapsedS)
        assertEquals(12, s.disc.tracks)
        assertEquals(setOf(Icon.PLAY), s.lit)
        assertEquals("61:37", clock(s.disc.totalS))
        // Off (no display reader): power null, nothing known, nothing shown as stopped.
        val off = state("""{"power": null, "lcd": [], "updated_at": 1, "version": 0}""")
        assertEquals(null, off.transport)
        assertEquals(emptySet<Icon>(), off.lit)
    }

    @Test
    fun `icons from the bits, and from the transport when there are none`() {
        assertEquals(setOf(Icon.PAUSE, Icon.DISC), litIcons("0000000000000C000000"))
        assertEquals(setOf(Icon.DISC), state("""{"power": "on", "transport": "stopped"}""").lit)
    }

    @Test
    fun `a track is picked with one number key per digit`() {
        assertEquals(listOf("digit_7"), digitsFor(7))
        assertEquals(listOf("digit_1", "digit_2"), digitsFor(12))
    }
}
