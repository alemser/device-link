package com.alemser.mr780.ui

import com.alemser.amplink.core.Wire
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.ByteBuffer
import java.nio.ByteOrder

class MetersTest {
    /** The Pico's own steps (meter-vectors.json, from meter.py): every model, every character, the same. */
    @Test
    fun movesAndDrawsAsThePico() {
        val steps = (Wire.parseToJsonElement(checkNotNull(javaClass.getResource("/meter-vectors.json")).readText()) as JsonObject)
            .getValue("steps").jsonArray
        assertTrue(steps.size > 100)
        val meters = Ballistics()
        steps.forEachIndexed { k, element ->
            val step = element.jsonObject
            val bands = step.getValue("b").jsonArray.map { it.jsonPrimitive.int }.toIntArray()
            meters.follow(step.getValue("t").jsonPrimitive.long, step.getValue("l").jsonPrimitive.int,
                step.getValue("r").jsonPrimitive.int, bands)
            val codes = step.getValue("codes").jsonObject
            for (model in listOf("a1", "a3", "b1")) {
                val want = codes.getValue(model).jsonArray
                val got = meterCodes(model, meters)
                for (line in 0..1) {
                    assertArrayEquals("step $k, $model, line ${line + 1}",
                        want[line].jsonArray.map { it.jsonPrimitive.int }.toIntArray(), got[line])
                }
            }
        }
    }

    private fun datagram(l: Float, r: Float, flags: Int, bands: IntArray? = null): ByteArray =
        ByteBuffer.allocate(FRAME_SIZE).order(ByteOrder.LITTLE_ENDIAN).apply {
            put('M'.code.toByte()); put('V'.code.toByte()); put(1); put(flags.toByte())
            putFloat(l); putFloat(r)
            bands?.forEach { put(it.toByte()) }
        }.array()

    @Test
    fun readsTheRelaysFrame() {
        val f = assertNotNull(meterFrame(datagram(0.125f, 0.5f, 1 or 2 or 4, IntArray(16) { it * 17 })))
        assertEquals(0.125f, f.left)
        assertEquals(0.5f, f.right)
        assertTrue(f.music)
        assertEquals(255, f.bands!![15])
        assertNull("no bands flag, no bands", meterFrame(datagram(0.1f, 0.1f, 1))!!.bands)
        assertNull("too short", meterFrame(ByteArray(12)))
        assertNull("another version", meterFrame(datagram(0.1f, 0.1f, 1).also { it[2] = 2 }))
    }

    /** As levels.py: the top 3 dB over the loudest frame, up at once, down 1 dB a second, held while no music. */
    @Test
    fun placesTheLevelsAsThePico() {
        val scale = LevelScale()
        val loud = LevelScale.tenthsDb(0.5f)
        val (l, _, bands) = scale.place(0, MeterFrame(0.5f, 0.25f, true, IntArray(16) { 255 }))
        assertEquals(loud + 30, scale.top10)
        assertEquals(-30, l)
        assertEquals(1000, bands!![0])
        repeat(10) { scale.place(100L * (it + 1), MeterFrame(0.01f, 0.01f, true, null)) }
        assertEquals(loud + 30 - 10, scale.top10)
        val top = scale.top10
        scale.place(5_000, MeterFrame(0.001f, 0.001f, false, null))
        assertEquals("no music: the top stays", top, scale.top10)
    }

    private fun <T> assertNotNull(value: T?): T {
        assertNotNull(null, value)
        return value!!
    }
}
