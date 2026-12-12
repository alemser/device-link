package com.alemser.sl3.turntable

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.delay
import java.io.IOException
import kotlin.math.abs
import kotlin.math.min

/**
 * An SL-3 inside the app, for seeing the app with no turntable on the Wi-Fi: before the bridge is wired, or away from
 * home. It takes the four keys as the operating instructions describe a short press of each, sends its arm where it
 * is told, and publishes the state the wired bridge will (devices/sl3/docs/plan.md, "What the bridge publishes").
 * Nothing leaves the phone.
 *
 * It is the same turntable as devices/sl3/tools/simulator.py, with one difference: a side here lasts minutes, not
 * twenty, so that its end (the arm going home, or the side again with repeat) comes while someone is watching. How
 * fast the arm travels and where a side ends are made up to look right, there as here: none is measured yet.
 *
 * The demo is also its own "now playing" provider ([playing]): it knows its record, and where its stylus is on it. A
 * real provider hears the music and takes some seconds to name it; this one knows at once.
 */
class Demo(stylusS: Long = STYLUS_S) : Link {
    private var transport = STOPPED
    private var record: Int? = 30       // its diameter in cm, or null: nothing on the platter
    private var radius = REST_MM
    private var target = REST_MM        // where the arm is going, while starting or searching
    private var repeat = false
    private var elapsedMs = 0L
    private var loweringMs = 0L
    private var downMs = stylusS * 1000
    private var totalMs = stylusS * 1000

    var state by mutableStateOf(read())
        private set

    /** What is playing, as a provider would say it; null while no music comes off the record. */
    var playing by mutableStateOf(heard())
        private set

    /** A key goes out as it does to the bridge, which holds the key's line for a moment before it answers. */
    override suspend fun press(key: String) {
        delay(KEY_MS)
        key(key)
    }

    override suspend fun stylusHours(hours: Float) {
        downMs = (hours * 3_600_000).toLong()
        publish()
    }

    override suspend fun seek(radiusMm: Float) {
        delay(KEY_MS)
        arm(radiusMm)
    }

    /** A short press of one of the four keys. */
    fun key(name: String) {
        when (name) {
            "play" -> record?.let {                 // with no record, start does nothing
                transport = STARTING                // during play too: back to the start of the side
                target = leadIn(it)
                elapsedMs = 0
                loweringMs = LOWER_MS
            }
            "stop" -> {
                if (transport != STOPPED) transport = RETURNING
                repeat = false                      // stop cancels repeat
            }
            "cue" -> transport = when (transport) {
                PLAYING -> PAUSED
                PAUSED -> PLAYING
                else -> transport
            }
            "repeat" -> repeat = !repeat
            else -> throw IOException("no such key: $name")
        }
        publish()
    }

    /** The stylus up, the arm to [radiusMm] and the stylus down there: only over the record, and kept on its music. */
    fun arm(radiusMm: Float) {
        val size = record ?: return
        if (transport != PLAYING && transport != PAUSED) return
        target = radiusMm.coerceIn(sideEnd(size) + 1f, leadIn(size))
        transport = SEARCHING
        loweringMs = LOWER_MS
        publish()
    }

    /** A hand changes what is on the platter, which nobody does with the arm away from its rest. */
    fun place(size: Int?) {
        if (transport != STOPPED) return
        record = size
        publish()
    }

    /** The turntable, [ms] later. */
    fun tick(ms: Long) {
        val s = ms / 1000f
        val size = record
        when (transport) {
            // To the lead-in groove (from the rest, or back out when start is pressed during a side) or to where a
            // search was sent; there, the stylus comes down.
            STARTING, SEARCHING -> {
                val step = ARM_MM_S * s
                if (abs(radius - target) <= step) {
                    radius = target
                    loweringMs -= ms
                    if (loweringMs <= 0) transport = PLAYING
                } else {
                    radius += if (radius < target) step else -step
                }
            }
            PLAYING -> if (size != null) {
                val end = sideEnd(size)
                elapsedMs += ms
                downMs += ms
                totalMs += ms
                radius -= pitch(size) * s
                if (radius <= end) {                // the run-out groove: home, or the side again with repeat
                    transport = if (repeat) STARTING else RETURNING
                    target = leadIn(size)
                    elapsedMs = 0
                    loweringMs = LOWER_MS
                }
            }
            RETURNING -> {
                radius = min(REST_MM, radius + ARM_MM_S * s)
                if (radius >= REST_MM) transport = STOPPED
            }
        }
        publish()
    }

    /** The turntable running, for as long as this is collected: the demo stands still while nobody looks. */
    suspend fun run(): Nothing {
        while (true) {
            delay(TICK_MS)
            tick(TICK_MS)
        }
    }

    private fun publish() {
        state = read()
        playing = heard()
    }

    private fun read() = TurntableState(
        transport = transport,
        arm = Arm(Math.round(radius * 10) / 10f, seek = true),
        record = Record(on = record != null, sizeCm = record),
        // The speed the turntable picks by itself: 45 for a 17 cm record, 33 for the others.
        speedRpm = record?.takeIf { transport != STOPPED }?.let { if (it == 17) 45 else 33 },
        repeat = repeat,
        media = Media((elapsedMs / 1000).toInt().takeIf { transport == PLAYING || transport == PAUSED || transport == SEARCHING }),
        stylus = Stylus(downS = downMs / 1000, totalS = totalMs / 1000),
    )

    /** The record's music where the stylus is: the demo's groove is a straight line from the lead-in to the side's end. */
    private fun heard(): Playing? {
        val size = record ?: return null
        if (transport != PLAYING && transport != PAUSED && transport != SEARCHING) return null
        val album = if (size == 17) SINGLE else ALBUM
        val sideS = ((leadIn(size) - radius) / pitch(size)).coerceAtLeast(0f)
        val track = album.sides[0].trackAt(sideS) ?: 0
        return Playing(album, side = 0, track = track, positionS = sideS - (album.sides[0].starts[track] ?: 0))
    }

    companion object {
        /** Every key of the wired bridge: the demo is the app as it will be. */
        val KEYS = Keys(setOf("play", "stop", "cue", "repeat"))

        /** Chosen: a stylus part-way through its life, so the hours read like hours. */
        const val STYLUS_S = 476_640L

        /**
         * The demo's records, made up: nobody's music. Their sides add up to [sideS], and the tracks are named after
         * the turntable.
         */
        val ALBUM = Album("demo-lp", "Demo Record", "The Turntable", listOf(Side(listOf(
            Track("Lead-in", 38), Track("Thirty-Three and a Third", 41), Track("Cueing", 29), Track("Hall Effect", 36), Track("Run-out", 36),
        ), "A")))
        val SINGLE = Album("demo-single", "Demo Single", "The Turntable", listOf(Side(listOf(Track("Forty-Five", 90)), "A")))

        private const val TICK_MS = 100L
        private const val KEY_MS = 250L

        // Made up, to look right, as in devices/sl3/tools/simulator.py.
        private const val ARM_MM_S = 18f
        private const val LEAD_IN_MM = 4f
        private const val LOWER_MS = 2_000L         // the stylus coming down, once the arm is where it was going

        private fun leadIn(size: Int) = size * 5 - LEAD_IN_MM
        private fun sideEnd(size: Int) = if (size == 17) 52f else 60f

        /** A side in the demo, in seconds: short on purpose. */
        private fun sideS(size: Int) = if (size == 17) 90f else 180f

        /** Millimetres towards the spindle for each second played. */
        private fun pitch(size: Int) = (leadIn(size) - sideEnd(size)) / sideS(size)
    }
}
