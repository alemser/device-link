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

/**
 * The amp's display, dot by dot: a vacuum fluorescent display of 2 lines × 16 characters, each character 5 × 7 dots
 * (devices/mr780/docs/research.md). Lit dots are white and glow; the unlit ones stay faintly visible behind the
 * glass, as on the amp. [rows] draws only the top lines (a name on its own). [level] is the brightness DIM sets, 0 to 1; [powered] false is the display in standby: no
 * dot lit, the grid barely there.
 */
@Composable
fun Vfd(lines: List<String>, modifier: Modifier = Modifier, powered: Boolean = true, level: Float = 1f, rows: Int = VFD_LINES) {
    val text = remember(lines, rows) { List(rows) { lines.getOrElse(it) { "" }.padEnd(VFD_COLUMNS).take(VFD_COLUMNS) } }
    Canvas(modifier.fillMaxWidth().aspectRatio(WIDTH_PITCHES / heightPitches(rows))) {
        val pitch = size.width / WIDTH_PITCHES
        val lit = ArrayList<Offset>()
        val unlit = ArrayList<Offset>()
        for (line in 0 until rows) {
            for (column in 0 until VFD_COLUMNS) {
                val glyph = Font5x7.columns(text[line][column])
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

/**
 * The classic 5 × 7 character set of dot-matrix displays, ASCII 32 to 126: five column bytes per character, bit 0
 * the top dot. The amp's own glyphs are in its display's controller and were never read out; these are the common
 * ones, which is what such displays use.
 */
object Font5x7 {
    const val WIDTH = 5
    const val HEIGHT = 7
    private const val FIRST = 32

    private const val GLYPHS =
        "0000000000" + "00005F0000" + "0007000700" + "147F147F14" + "242A7F2A12" + "2313086462" + "3649552250" +
        "0005030000" + "001C224100" + "0041221C00" + "14083E0814" + "08083E0808" + "0050300000" + "0808080808" +
        "0060600000" + "2010080402" + "3E5149453E" + "00427F4000" + "4261514946" + "2141454B31" + "1814127F10" +
        "2745454539" + "3C4A494930" + "0171090503" + "3649494936" + "064949291E" + "0036360000" + "0056360000" +
        "0814224100" + "1414141414" + "0041221408" + "0201510906" + "324979413E" + "7E1111117E" + "7F49494936" +
        "3E41414122" + "7F4141221C" + "7F49494941" + "7F09090901" + "3E4149497A" + "7F0808087F" + "00417F4100" +
        "2040413F01" + "7F08142241" + "7F40404040" + "7F020C027F" + "7F0408107F" + "3E4141413E" + "7F09090906" +
        "3E4151215E" + "7F09192946" + "4649494931" + "01017F0101" + "3F4040403F" + "1F2040201F" + "3F4038403F" +
        "6314081463" + "0708700807" + "6151494543" + "007F414100" + "0204081020" + "0041417F00" + "0402010204" +
        "4040404040" + "0001020400" + "2054545478" + "7F48444438" + "3844444420" + "384444487F" + "3854545418" +
        "087E090102" + "0C5252523E" + "7F08040478" + "00447D4000" + "2040443D00" + "7F10284400" + "00417F4000" +
        "7C04180478" + "7C08040478" + "3844444438" + "7C14141408" + "081414187C" + "7C08040408" + "4854545420" +
        "043F444020" + "3C4040207C" + "1C2040201C" + "3C4030403C" + "4428102844" + "0C5050503C" + "4464544C44" +
        "0008364100" + "00007F0000" + "0041360800" + "0804081008"

    private val table: List<IntArray> = GLYPHS.chunked(WIDTH * 2).map { glyph ->
        IntArray(WIDTH) { glyph.substring(it * 2, it * 2 + 2).toInt(16) }
    }
    private val unknown = table['?'.code - FIRST]

    /** The five columns of [char], left to right; a character outside the set shows as "?". */
    fun columns(char: Char): IntArray = table.getOrNull(char.code - FIRST) ?: unknown
}
