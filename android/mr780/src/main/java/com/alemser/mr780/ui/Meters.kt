package com.alemser.mr780.ui

import kotlin.math.log10
import kotlin.math.max
import kotlin.math.min

/*
 * The meters as the display draws them, for the app to draw the same live (devices/mr780/firmware/meter.py and
 * levels.py, line by line). Whole numbers where the Pico uses them, so both round alike: the test replays the
 * Pico's own steps (src/test/resources/meter-vectors.json, made by devices/mr780/tools/meter_look.py) and must get
 * every character the same.
 */

/**
 * How the meters move: a bar rises at once and empties the scale in 0.5 s; the L and R peaks hold 1 s, then fall 43 dB
 * a second; a band's peak holds 0.6 s. Levels in tenths of a dB, bands in thousandths of the column.
 */
class Ballistics {
    private var l10 = -400
    private var r10 = -400
    private var pl10 = -400
    private var pr10 = -400
    private var hl = 0
    private var hr = 0
    private var last: Long? = null
    val b = IntArray(BANDS)
    val pb = IntArray(BANDS)
    private val hb = IntArray(BANDS)

    val l get() = l10 / 10.0
    val r get() = r10 / 10.0
    val pl get() = pl10 / 10.0
    val pr get() = pr10 / 10.0

    /** One step towards these levels; [rawB] null leaves the bands alone. */
    fun follow(tMs: Long, rawL: Int, rawR: Int, rawB: IntArray?) {
        val dt = last?.let { (tMs - it).coerceIn(5, 200).toInt() } ?: 26
        last = tMs
        val fall = 860 * dt / 1000
        l10 = if (rawL > l10) rawL else max(rawL, l10 - fall)
        r10 = if (rawR > r10) rawR else max(rawR, r10 - fall)
        if (l10 >= pl10) {
            pl10 = l10; hl = 1000
        } else {
            hl -= dt
            if (hl < 0) pl10 -= 430 * dt / 1000
        }
        if (r10 >= pr10) {
            pr10 = r10; hr = 1000
        } else {
            hr -= dt
            if (hr < 0) pr10 -= 430 * dt / 1000
        }
        if (rawB == null) return
        val bfall = 1000 * dt / 450
        for (i in 0 until BANDS) {
            val v = rawB[i]
            val bar = if (v > b[i]) v else max(v, b[i] - bfall)
            b[i] = bar
            if (bar >= pb[i]) {
                pb[i] = bar; hb[i] = 600
            } else {
                hb[i] -= dt
                if (hb[i] < 0) pb[i] -= 900 * dt / 1000
            }
        }
    }
}

/**
 * The relay's levels on the meters' scale, as the Pico places them: dBFS under a top 3 dB above the loudest frame,
 * which rises at once and falls 1 dB a second; bands 0..255 to 0..1000.
 */
class LevelScale {
    var top10 = -150
        private set
    private var heardAt: Long? = null

    /** The levels of one frame, in tenths of a dB under the top, for [Ballistics.follow]. */
    fun place(nowMs: Long, frame: MeterFrame): Triple<Int, Int, IntArray?> {
        val dt = heardAt?.let { (nowMs - it).coerceIn(10, 200).toInt() } ?: 46
        heardAt = nowMs
        val l10 = tenthsDb(frame.left)
        val r10 = tenthsDb(frame.right)
        if (frame.music) {
            val want = max(l10, r10) + AUTO_HEADROOM_10
            val top = if (want > top10) want else max(want, top10 - AUTO_FALL_10_S * dt / 1000)
            top10 = top.coerceIn(AUTO_TOP_MIN_10, AUTO_TOP_MAX_10)
        }
        val bands = frame.bands?.let { b -> IntArray(BANDS) { b[it] * 1000 / 255 } }
        return Triple(l10 - top10, r10 - top10, bands)
    }

    companion object {
        const val AUTO_HEADROOM_10 = 30
        const val AUTO_FALL_10_S = 10
        const val AUTO_TOP_MIN_10 = -400
        const val AUTO_TOP_MAX_10 = 0

        fun tenthsDb(rms: Float): Int = if (rms <= 0.00001f) -1000 else (200 * log10(rms.toDouble())).toInt()
    }
}

/** One frame from the relay (devices/mr780/docs/vu.md): L and R the RMS 0..1, the bands 0..255 when there. */
class MeterFrame(val left: Float, val right: Float, val music: Boolean, val bands: IntArray?)

/** A relay datagram, or null when it is not one: 28 bytes, "MV", version 1. */
fun meterFrame(data: ByteArray, length: Int = data.size): MeterFrame? {
    if (length != FRAME_SIZE || data[0] != 'M'.code.toByte() || data[1] != 'V'.code.toByte() || data[2] != 1.toByte()) return null
    val flags = data[3].toInt()
    fun float(at: Int) = Float.fromBits(
        (data[at].toInt() and 0xFF) or ((data[at + 1].toInt() and 0xFF) shl 8) or
            ((data[at + 2].toInt() and 0xFF) shl 16) or ((data[at + 3].toInt() and 0xFF) shl 24),
    )
    val bands = if (flags and FLAG_BANDS != 0) IntArray(BANDS) { data[12 + it].toInt() and 0xFF } else null
    return MeterFrame(float(4), float(8), flags and FLAG_MUSIC != 0, bands)
}

/** The 16 + 16 character codes [model] shows for [s]: codes 0 to 7 its custom characters, 32 a space. */
fun meterCodes(model: String, s: Ballistics): List<IntArray> = when (model) {
    "a1" -> listOf(a1Line('L', s.l, s.pl), a1Line('R', s.r, s.pr))
    "a3" -> a3(s)
    else -> b1(s)
}

private fun xOf(db: Double): Double {
    if (db <= DB[0]) return 0.0
    for (i in 1 until DB.size) {
        if (db <= DB[i]) return XS[i - 1] + (db - DB[i - 1]) / (DB[i] - DB[i - 1]) * (XS[i] - XS[i - 1])
    }
    return 80.0
}

private fun cellOf(db: Double) = 1 + min(74, (xOf(db) / 80 * 75 + 0.5).toInt()) / 5

private fun a1Line(name: Char, level: Double, peak: Double): IntArray {
    val codes = IntArray(CELLS) { SPACE }
    codes[0] = name.code
    val n = (5 + xOf(level) / 80 * 75 + 0.5).toInt() - 5
    val marks = MARKS_DB.map { cellOf(it) }.toSet()
    val peakCell = cellOf(peak)
    for (cell in 1 until CELLS) {
        val lit = (n - (cell - 1) * 5).coerceIn(0, 5)
        codes[cell] = when {
            lit == 5 -> if (cell in marks) A1_FULL_MARK else A1_FULL
            lit > 0 -> lit
            cell == peakCell -> A1_PEAK
            cell in marks -> A1_MARK
            else -> SPACE
        }
    }
    return codes
}

private fun a3(s: Ballistics): List<IntArray> {
    val nl = (xOf(s.l) / 80 * 32 + 0.5).toInt()
    val nr = (xOf(s.r) / 80 * 32 + 0.5).toInt()
    val line = IntArray(CELLS) { cell ->
        val l = (nl - 2 * cell).coerceIn(0, 2)
        val r = (nr - 2 * cell).coerceIn(0, 2)
        if (l == 0 && r == 0) SPACE else A3_PAIRS.indexOf(l to r)
    }
    return listOf(line, RULER_CODES)
}

private fun b1(s: Ballistics): List<IntArray> {
    val top = IntArray(CELLS)
    val bottom = IntArray(CELLS)
    for (i in 0 until CELLS) {
        val h = Math.floorDiv(s.b[i] * 14 + 500, 1000)
        val p = Math.floorDiv(s.pb[i] * 14 + 500, 1000)
        val hi = max(0, h - 7)
        val lo = min(h, 7)
        top[i] = if (hi > 0) hi else if (p > 7 && p > h) BAND_PEAK else SPACE
        bottom[i] = if (lo > 0) lo else SPACE
    }
    return listOf(top, bottom)
}

const val FRAME_SIZE = 28
private const val FLAG_MUSIC = 1
private const val FLAG_BANDS = 4
private const val BANDS = 16
private const val CELLS = 16
private const val SPACE = 32
private val DB = doubleArrayOf(-40.0, -20.0, -10.0, -6.0, -3.0, 0.0, 3.0)
private val XS = doubleArrayOf(0.0, 20.0, 40.0, 55.0, 65.0, 75.0, 80.0)
private val MARKS_DB = listOf(-20.0, -10.0, -6.0, -3.0, 0.0)
private const val A1_FULL = 0
private const val A1_PEAK = 5
private const val A1_MARK = 6
private const val A1_FULL_MARK = 7
private val A3_PAIRS = listOf(1 to 0, 2 to 0, 0 to 1, 0 to 2, 1 to 1, 2 to 1, 1 to 2, 2 to 2)
private const val BAND_PEAK = 0

/** a3's line 2, the scale: the same in every step (meter.py, RULER_CODES). */
private val RULER_CODES: IntArray get() = METER_LOOKS.first { it.id == "a3" }.codes[1]
