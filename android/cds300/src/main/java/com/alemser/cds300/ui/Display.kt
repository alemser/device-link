package com.alemser.cds300.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PointMode
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import com.alemser.amplink.core.Font5x7
import com.alemser.cds300.player.Icon

/**
 * The player's display, dot by dot: a vacuum fluorescent display of 12 characters, each 5 × 7 dots (V701,
 * 14-ST-68GINK, devices/cds300/docs/research.md), with the icons at its left: CD over ▶ and ❚❚, as the glass is laid
 * out. Lit dots are white and glow; unlit ones stay faintly there behind the glass. [powered] false is a dark display.
 */
@Composable
fun Display(text: String, lit: Set<Icon>, modifier: Modifier = Modifier, powered: Boolean = true) {
    val shown = remember(text) { text.padEnd(COLUMNS).take(COLUMNS) }
    Canvas(modifier.fillMaxWidth().aspectRatio(WIDTH / HEIGHT)) {
        val p = size.width / WIDTH
        val on = ArrayList<Offset>()
        val off = ArrayList<Offset>()
        val top = (HEIGHT - Font5x7.HEIGHT) * p
        for (column in 0 until COLUMNS) {
            val glyph = Font5x7.columns(shown[column])
            val left = (ICONS + column * (Font5x7.WIDTH + GAP)) * p
            for (x in 0 until Font5x7.WIDTH) {
                for (y in 0 until Font5x7.HEIGHT) {
                    val at = Offset(left + (x + 0.5f) * p, top + (y + 0.5f) * p)
                    if (powered && glyph[x] shr y and 1 == 1) on += at else off += at
                }
            }
        }
        drawPoints(off, PointMode.Points, Deck.InkUnlit.copy(alpha = if (powered) 0.32f else 0.16f), p * DOT, StrokeCap.Round)
        glow(on, p)
        fun ink(lit: Boolean) = if (powered && lit) Deck.Ink else Deck.InkUnlit.copy(alpha = 0.45f)
        // The icons, as segments: CD in small letters, then ▶ and ❚❚ the height of a character.
        cd(Offset(0.6f * p, 0.2f * p), p * 0.55f, ink(Icon.DISC in lit), powered && Icon.DISC in lit)
        val play = Path().apply { moveTo(0.6f * p, top); lineTo(6.2f * p, top + 3.5f * p); lineTo(0.6f * p, top + 7f * p); close() }
        drawPath(play, ink(Icon.PLAY in lit))
        drawRect(ink(Icon.PAUSE in lit), Offset(7.6f * p, top), Size(1.7f * p, 7f * p))
        drawRect(ink(Icon.PAUSE in lit), Offset(10.2f * p, top), Size(1.7f * p, 7f * p))
    }
}

/** Each lit dot again, wider and fainter, twice: the VFD's glow. */
private fun DrawScope.glow(dots: List<Offset>, p: Float) {
    drawPoints(dots, PointMode.Points, Deck.Ink.copy(alpha = 0.05f), p * 2.8f, StrokeCap.Round)
    drawPoints(dots, PointMode.Points, Deck.Ink.copy(alpha = 0.16f), p * 1.3f, StrokeCap.Round)
    drawPoints(dots, PointMode.Points, Deck.Ink, p * DOT, StrokeCap.Round)
}

/** "CD" in dots of [pitch] from [at]. */
private fun DrawScope.cd(at: Offset, pitch: Float, color: Color, lit: Boolean) {
    val dots = ArrayList<Offset>()
    "CD".forEachIndexed { i, c ->
        val glyph = Font5x7.columns(c)
        for (x in 0 until Font5x7.WIDTH) for (y in 0 until Font5x7.HEIGHT) {
            if (glyph[x] shr y and 1 == 1) dots += at + Offset((i * 6 + x + 0.5f) * pitch, (y + 0.5f) * pitch)
        }
    }
    if (lit) drawPoints(dots, PointMode.Points, color.copy(alpha = 0.2f), pitch * 1.6f, StrokeCap.Round)
    drawPoints(dots, PointMode.Points, color, pitch * 0.8f, StrokeCap.Round)
}

const val COLUMNS = 12

/** In dot pitches: the icons' room on the left, the gap between characters, and the whole glass. */
private const val ICONS = 14f
private const val GAP = 1.4f
private const val WIDTH = ICONS + COLUMNS * Font5x7.WIDTH + (COLUMNS - 1) * GAP
private const val HEIGHT = 12f
private const val DOT = 0.72f
