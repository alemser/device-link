package com.alemser.sp103.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import com.alemser.amplink.core.Font5x7
import com.alemser.sp103.amp.LCD_COLUMNS

/**
 * The amp's display, dot by dot: a backlit character LCD of 2 lines × 16 characters, each a cell of 5 × 8 square
 * dots (HD44780), dark on yellow-green, in its black frame. The dots that are off stay faintly visible, as on the
 * amp. [lit] false is the backlight off: the display as the app draws it while the amp is in standby or not known.
 * [rows] draws only the top lines (a name on its own).
 */
@Composable
fun Lcd(lines: List<String>, modifier: Modifier = Modifier, lit: Boolean = true, rows: Int = LCD_LINES) {
    val text = remember(lines, rows) { List(rows) { lines.getOrElse(it) { "" }.padEnd(LCD_COLUMNS).take(LCD_COLUMNS) } }
    Canvas(modifier.fillMaxWidth().aspectRatio(WIDTH_PITCHES / heightPitches(rows))) {
        val pitch = size.width / WIDTH_PITCHES
        val frame = FRAME * pitch
        val corner = CornerRadius(pitch * 1.2f)
        drawRoundRect(Color.Black, cornerRadius = CornerRadius(pitch * 2f))
        val glass = Size(size.width - 2 * frame, size.height - 2 * frame)
        drawRoundRect(
            if (lit) Brush.verticalGradient(listOf(Panel.Lcd, Color(0xFF9DBD42))) else Brush.verticalGradient(listOf(Panel.LcdDark, Color(0xFF242B12))),
            Offset(frame, frame), glass, corner,
        )
        // The frame's shadow falling on the top of the glass.
        drawRoundRect(Brush.verticalGradient(listOf(Color.Black.copy(alpha = 0.30f), Color.Transparent), frame, frame + pitch * 4),
            Offset(frame, frame), glass, corner)
        val dot = Size(pitch * DOT, pitch * DOT)
        val on = Panel.LcdInk.copy(alpha = if (lit) 0.94f else 0.55f)
        val off = Panel.LcdInk.copy(alpha = if (lit) 0.07f else 0.16f)
        val left0 = (frame + MARGIN * pitch)
        val top0 = (frame + MARGIN * pitch)
        for (line in 0 until rows) {
            for (column in 0 until LCD_COLUMNS) {
                val char = text[line][column]
                val glyph = if (char == BLOCK) FULL else Font5x7.columns(char)
                val left = left0 + column * (Font5x7.WIDTH + CHAR_GAP) * pitch
                val top = top0 + line * (CELL_HEIGHT + LINE_GAP) * pitch
                for (x in 0 until Font5x7.WIDTH) {
                    for (y in 0 until CELL_HEIGHT) {
                        val set = y < Font5x7.HEIGHT && glyph[x] shr y and 1 == 1
                        drawRect(if (set) on else off, Offset(left + x * pitch, top + y * pitch), dot)
                    }
                }
            }
        }
        drawRoundRect(Color.White.copy(alpha = 0.10f), cornerRadius = CornerRadius(pitch * 2f), style = Stroke(pitch * 0.25f))
    }
}

const val LCD_LINES = 2

/** The bar block the amp draws its level bars with, as the bridge writes it in `lcd` (devices/sp103/docs/api-state.md). */
private const val BLOCK = '■'
private val FULL = IntArray(Font5x7.WIDTH) { 0x7F }

/** A character cell is 8 dots high: 7 for the letter and the cursor's row under it. */
private const val CELL_HEIGHT = 8

/** In dot pitches: the gaps between characters and lines, the glass's margin round the text, and the black frame. */
private const val CHAR_GAP = 1f
private const val LINE_GAP = 1f
private const val MARGIN = 3.5f
private const val FRAME = 2.5f
private const val WIDTH_PITCHES = LCD_COLUMNS * Font5x7.WIDTH + (LCD_COLUMNS - 1) * CHAR_GAP + 2 * (MARGIN + FRAME)
private fun heightPitches(rows: Int) = rows * CELL_HEIGHT + (rows - 1) * LINE_GAP + 2 * (MARGIN + FRAME)

/** A dot's side, in pitches: the fine grid between the dots is what makes it read as an LCD. */
private const val DOT = 0.86f
