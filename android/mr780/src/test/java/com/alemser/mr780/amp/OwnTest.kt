package com.alemser.mr780.amp

import com.alemser.amplink.core.FoundBridge
import com.alemser.amplink.core.Wire
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The app's side of the bridge's own routes (devices/mr780/firmware: settings.py, journal.py, night.py). */
class OwnTest {
    @Test
    fun `the bridge's settings, journal and timer read as it writes them`() {
        val s = Wire.decodeFromString<AmpSettings>("""{"inputs": {"cd": "Yamaha CD-S300"}, "links": {"cd": "CDS300-1A2B"},
            "welcome": "Boa noite", "temperature": {"warn_c": 55.0, "hot_c": 65.0}}""")
        assertEquals("Yamaha CD-S300", s.inputs["cd"])
        assertEquals("CDS300-1A2B", s.links["cd"])
        assertEquals(Limits(55.0, 65.0), s.temperature)
        val j = Wire.decodeFromString<Journal>("""{"on_s": 4320000, "valves_s": 2880000, "cold_starts": 480,
            "valve_cold_starts": 320, "inputs": {"phono": 1944000}}""")
        assertEquals(2_880_000L, j.valvesS)
        assertEquals(320, j.valveColdStarts)
        assertEquals(SleepTimer(1799, true), Wire.decodeFromString<SleepTimer>("""{"left_s": 1799, "fade": true}"""))
        assertEquals(SleepTimer(null, false), Wire.decodeFromString<SleepTimer>("""{"left_s": null, "fade": false}"""))
    }

    @Test
    fun `the stylus's wear shows on PHONO and on the inputs the owner chose`() {
        val s = Wire.decodeFromString<AmpSettings>("""{"turntables": ["aux1"]}""")
        assertEquals(listOf("aux1"), s.turntables)
        assertTrue(hasTurntable(s, "phono") && hasTurntable(s, "aux1"))
        assertFalse(hasTurntable(s, "aux2") || hasTurntable(s, "usb_audio"))
        assertTrue(hasTurntable(null, "phono"))
        assertEquals(emptyList<String>(), Wire.decodeFromString<AmpSettings>("{}").turntables)
        assertFalse("phono" in TURNTABLE_INPUTS || "fm" in TURNTABLE_INPUTS || "opt1" in TURNTABLE_INPUTS)
    }

    @Test
    fun `the standby supply reads as the board sends it, against its low mark`() {
        val s = Wire.decodeFromString<Supply>("""{"rail_v": 4.77, "rail_min_v": 4.76, "rail_max_v": 4.84,
            "temperature_c": 21.125, "volume_v": [0.3, 0.26], "sensor": "ok"}""")       // GET /board, 2026-12-14
        assertEquals(Supply(4.77, 4.76, 4.84), s)
        assertEquals(Rail.STEADY, rail(s))
        assertEquals(Rail.DIPPED, rail(s.copy(lowestV = 4.31)))
        assertEquals(Rail.LOW, rail(s.copy(nowV = 4.49)))
        assertEquals(Rail.STEADY, rail(Supply(nowV = 4.5)))
        assertEquals(Rail.UNKNOWN, rail(null))
        assertEquals(Rail.UNKNOWN, rail(Wire.decodeFromString<Supply>("""{"rail_v": null}""")))
    }

    @Test
    fun `display text keeps to what the VFD draws, 16 to a line`() {
        assertEquals("Cafe Rega", displayText("Café Rega"))
        assertEquals("Strasse", displayText("Straße"))
        assertEquals("Joao", displayText("João\t"))
        assertEquals("1234567890123456", displayText("12345678901234567890"))
        assertEquals("   Boa noite    ", centred("Boa noite"))
        assertEquals(16, centred("x").length)
    }

    @Test
    fun `heat against the limits, and an alert once per level on the way up`() {
        val limits = Limits(55.0, 65.0)
        assertEquals(Heat.UNKNOWN, heat(null, limits))
        assertEquals(Heat.NORMAL, heat(54.9, limits))
        assertEquals(Heat.WARM, heat(55.0, limits))
        assertEquals(Heat.HOT, heat(65.0, limits))

        assertEquals(true to Heat.WARM, alert(Heat.WARM, Heat.NORMAL))
        assertEquals(false to Heat.WARM, alert(Heat.WARM, Heat.WARM))           // told already
        assertEquals(true to Heat.HOT, alert(Heat.HOT, Heat.WARM))
        assertEquals(false to Heat.HOT, alert(Heat.WARM, Heat.HOT))             // cooling, still warm: quiet
        assertEquals(false to Heat.NORMAL, alert(Heat.NORMAL, Heat.HOT))        // back to normal: ready to tell again
        assertEquals(false to Heat.HOT, alert(Heat.UNKNOWN, Heat.HOT))          // no reading: nothing changes
    }

    @Test
    fun `hours read like a service log`() {
        assertEquals("12 min", hours(720))
        assertEquals("3 h 20 min", hours(12_000))
        assertEquals("5 h", hours(18_000))
        assertEquals("1 200 h", hours(4_320_000))
        val s = shares(Journal(inputs = mapOf("cd" to 100L, "phono" to 300L, "fm" to 0L)))
        assertEquals(listOf("phono", "cd"), s.map { it.first })
        assertEquals(0.75f, s[0].third, 0.001f)
    }

    @Test
    fun `devices on the network are offered the input they most likely play into`() {
        val cd = FoundBridge("CDS300-1A2B", "cds300", "192.168.1.31", "Yamaha CD-S300", "cd_player")
        val deck = FoundBridge("KX393-77C1", "kx393", "192.168.1.33", "Kenwood KX-393", "tape_deck")
        val amp = FoundBridge("MR780-D85E", MODEL, "192.168.1.30", "Magnat MR 780", "amplifier")
        val ids = setOf("cd", "coax1", "tape", "aux1")
        assertEquals(listOf(cd to "cd", deck to "tape"), suggestions(listOf(cd, deck, amp), AmpSettings(), ids))
        // Linked already: not offered again; its input taken: the next one that suits.
        assertEquals(listOf(deck to "tape"), suggestions(listOf(cd, deck), AmpSettings(links = mapOf("cd" to "CDS300-1A2B")), ids))
        val other = cd.copy(name = "CDS300-9999")
        assertEquals(listOf(other to "coax1"), suggestions(listOf(other), AmpSettings(links = mapOf("cd" to "CDS300-1A2B")), ids))
        // Another amplifier plays into no input: never offered. A device the owner hid is not offered either, and is
        // what "show" brings back while it is on the network; once linked it is neither.
        val sp103 = FoundBridge("SP103-D4FE", "sp103", "192.168.1.40", "Acoustic Solutions SP103", "amplifier")
        val oceano = FoundBridge("OCEANO-5631", "oceano", "192.168.1.41", "Oceano SP103", "streamer")
        assertEquals(listOf(cd to "cd", oceano to "coax1"), suggestions(listOf(cd, sp103, oceano), AmpSettings(), ids))
        val hidden = setOf("OCEANO-5631", "GONE-0000")
        assertEquals(listOf(cd to "cd"), suggestions(listOf(cd, sp103, oceano), AmpSettings(), ids, hidden))
        assertEquals(listOf(oceano), hiddenNow(listOf(cd, sp103, oceano), AmpSettings(), hidden))
        assertEquals(emptyList<FoundBridge>(), hiddenNow(listOf(cd), AmpSettings(), hidden))
        val linked = AmpSettings(links = mapOf("coax1" to "OCEANO-5631"))
        assertEquals(emptyList<FoundBridge>(), hiddenNow(listOf(oceano), linked, hidden))
        assertEquals("Yamaha CD-S300", nameFor(cd))
        assertTrue(inputsFor("turntable") == listOf("phono"))
        assertFalse("phono" in inputsFor("cd_player"))
    }
}
