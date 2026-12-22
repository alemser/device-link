package com.alemser.mr780.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.PointMode
import androidx.compose.ui.graphics.StrokeCap
import com.alemser.amplink.core.Font5x7

/**
 * The amp's display, dot by dot: a vacuum fluorescent display of 2 lines × 16 characters, each character 5 × 7 dots
 * (devices/mr780/docs/research.md). Lit dots are white and glow; the unlit ones stay faintly visible behind the
 * glass, as on the amp. [rows] draws only the top lines (a name on its own). [level] is the brightness DIM sets, 0 to 1; [powered] false is the display in standby: no
 * dot lit, the grid barely there. [custom]: each line's own characters, codes 0 to 7 (the meters, MeterLook.kt).
 */
@Composable
fun Vfd(
    lines: List<String>,
    modifier: Modifier = Modifier,
    powered: Boolean = true,
    level: Float = 1f,
    rows: Int = VFD_LINES,
    custom: List<List<IntArray>?>? = null,
) {
    val text = remember(lines, rows) { List(rows) { lines.getOrElse(it) { "" }.padEnd(VFD_COLUMNS).take(VFD_COLUMNS) } }
    Canvas(modifier.fillMaxWidth().aspectRatio(WIDTH_PITCHES / heightPitches(rows))) {
        val pitch = size.width / WIDTH_PITCHES
        val lit = ArrayList<Offset>()
        val unlit = ArrayList<Offset>()
        for (line in 0 until rows) {
            for (column in 0 until VFD_COLUMNS) {
                val code = text[line][column].code
                val glyph = custom?.getOrNull(line)?.takeIf { code < CUSTOM_CODES }?.get(code) ?: Font5x7.columns(text[line][column])
                val left = column * (Font5x7.WIDTH + CHAR_GAP) * pitch
                val top = line * (Font5x7.HEIGHT + LINE_GAP) * pitch
                for (x in 0 until Font5x7.WIDTH) {
                    for (y in 0 until Font5x7.HEIGHT) {
                        val at = Offset(left + (x + 0.5f) * pitch, top + (y + 0.5f) * pitch)
                        if (powered && glyph[x] shr y and 1 == 1) lit += at else unlit += at
                    }
                }
            }
        }
        drawPoints(unlit, PointMode.Points, Panel.InkUnlit.copy(alpha = if (powered) UNLIT_ALPHA else UNLIT_ALPHA_OFF),
            strokeWidth = pitch * DOT, cap = StrokeCap.Round)
        // The glow: each lit dot again, wider and fainter, twice.
        drawPoints(lit, PointMode.Points, Panel.Ink.copy(alpha = 0.05f * level), strokeWidth = pitch * 2.8f, cap = StrokeCap.Round)
        drawPoints(lit, PointMode.Points, Panel.Ink.copy(alpha = 0.16f * level), strokeWidth = pitch * 1.3f, cap = StrokeCap.Round)
        drawPoints(lit, PointMode.Points, Panel.Ink.copy(alpha = 0.35f + 0.65f * level), strokeWidth = pitch * DOT, cap = StrokeCap.Round)
    }
}

const val VFD_COLUMNS = 16
/** The display's custom characters, per line: codes 0 to 7 (devices/mr780/docs/protocol.md). */
private const val CUSTOM_CODES = 8
const val VFD_LINES = 2

/** The gaps between characters and between the two lines, in dot pitches: as the glass looks, not measured. */
private const val CHAR_GAP = 1.3f
private const val LINE_GAP = 2.4f
private const val WIDTH_PITCHES = VFD_COLUMNS * Font5x7.WIDTH + (VFD_COLUMNS - 1) * CHAR_GAP
private fun heightPitches(rows: Int) = rows * Font5x7.HEIGHT + (rows - 1) * LINE_GAP

/** A dot's diameter, in pitches. */
private const val DOT = 0.70f
private const val UNLIT_ALPHA = 0.40f
private const val UNLIT_ALPHA_OFF = 0.20f

/** The brightness a `brightness` state value stands for; anything else (unknown) is full. */
fun vfdLevel(brightness: String?): Float = when (brightness) {
    "low" -> 0.35f
    "medium" -> 0.65f
    else -> 1f
}
