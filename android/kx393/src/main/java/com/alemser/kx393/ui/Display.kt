package com.alemser.kx393.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.kx393.deck.DeckState

/**
 * The deck's fluorescent display, laid out as on the KX-393: the four-digit tape counter in seven-segment figures,
 * the two-channel level meter, and the legends under it (REC, Dolby NR, the tape type). Under the counter, the one
 * thing the real display doesn't have: the transport's symbols, as the CD-S300 shows its own. Everything is drawn from
 * [state]: what the bridge doesn't read stays unlit, as segments that are there but not driven (the meter, Dolby
 * and the tape type today), and a counter it doesn't know shows dashes. [powered] false is the deck in standby: nothing lit.
 */
@Composable
fun Display(state: DeckState?, modifier: Modifier = Modifier, powered: Boolean = true) {
    Row(modifier, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
        Column(Modifier.width(112.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Counter(state?.counter, powered, Modifier.fillMaxWidth())
            Transport(state?.transport.takeIf { powered }, Modifier.fillMaxWidth().height(10.dp))
        }
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Meter(Modifier.fillMaxWidth().height(30.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Legend("REC", lit = powered && state?.transport in setOf("recording", "rec_pause"), colour = Panel.Rec)
                Legend("DOLBY ${state?.dolby?.uppercase()?.takeIf { it != "OFF" } ?: "NR"}", lit = powered && state?.dolby?.let { it != "off" } == true)
                Legend(tapeWord(state?.tape), lit = powered && state?.tape != null)
            }
        }
    }
}

private fun tapeWord(tape: String?) = when (tape) {
    "chrome" -> "II/CrO2"
    "metal" -> "IV/METAL"
    else -> "I/NORM"
}

@Composable
private fun Legend(text: String, lit: Boolean, colour: Color = Panel.Ink) {
    Text(
        text,
        style = TextStyle(color = if (lit) colour else Panel.InkUnlit.copy(alpha = 0.7f), fontSize = 9.sp, fontWeight = FontWeight.Medium, letterSpacing = 0.8.sp),
    )
}

/**
 * The transport's symbols, as segments: ◀◀ ▶ ▶▶ ■ ❚❚, each lit in the modes it stands for and faintly there in the
 * others. A wind of unknown direction lights both winds; recording lights ▶ under the REC legend, record pause ❚❚.
 */
@Composable
private fun Transport(mode: String?, modifier: Modifier) {
    Canvas(modifier) {
        val h = size.height
        val step = size.width / 5
        fun ink(vararg modes: String) = if (mode in modes) Panel.Ink else Panel.InkUnlit.copy(alpha = 0.45f)
        /** A triangle of height [h] pointing right (or left), its flat side at [x]. */
        fun arrow(x: Float, right: Boolean, colour: Color) {
            val tip = if (right) x + h * 0.8f else x - h * 0.8f
            drawPath(Path().apply { moveTo(x, 0f); lineTo(tip, h / 2); lineTo(x, h); close() }, colour)
        }
        val back = ink("rewinding", "winding")
        arrow(h * 0.8f, false, back); arrow(h * 1.6f, false, back)
        arrow(step + h * 0.6f, true, ink("playing", "recording"))
        val on = ink("fast_forward", "winding")
        arrow(2 * step + h * 0.2f, true, on); arrow(2 * step + h, true, on)
        drawRect(ink("stopped"), Offset(3 * step + h * 0.5f, h * 0.05f), androidx.compose.ui.geometry.Size(h * 0.9f, h * 0.9f))
        val pause = ink("rec_pause")
        drawRect(pause, Offset(4 * step + h * 0.5f, 0f), androidx.compose.ui.geometry.Size(h * 0.3f, h))
        drawRect(pause, Offset(4 * step + h * 1.05f, 0f), androidx.compose.ui.geometry.Size(h * 0.3f, h))
    }
}

/** The counter: four seven-segment figures, unknown shown as dashes (never as 0000, which would be a reading). */
@Composable
private fun Counter(value: Int?, powered: Boolean, modifier: Modifier) {
    val text = value?.let { "%04d".format(it % 10_000) } ?: "----"
    Canvas(modifier.aspectRatio(4 * DIGIT_W / DIGIT_H)) {
        val w = size.width / 4
        text.forEachIndexed { i, c -> segments(c, Offset(i * w, 0f), w, size.height, powered) }
    }
}

/** Which of the segments a to g each figure lights. */
private val SEGMENTS = mapOf(
    '0' to "abcdef", '1' to "bc", '2' to "abged", '3' to "abgcd", '4' to "fgbc", '5' to "afgcd",
    '6' to "afgedc", '7' to "abc", '8' to "abcdefg", '9' to "abcdfg", '-' to "g",
)

/** One seven-segment figure in a box of [w] × [h] at [at], slanted a little as such displays are. */
private fun DrawScope.segments(c: Char, at: Offset, w: Float, h: Float, powered: Boolean) {
    val on = if (powered) SEGMENTS[c].orEmpty() else ""
    val t = w * 0.13f                       // a segment's thickness
    val left = at.x + w * 0.14f
    val right = at.x + w * 0.80f
    val mid = h / 2
    val slant = w * 0.08f
    fun x(x: Float, y: Float) = x + slant * (1 - y / h)
    fun bar(id: Char, x1: Float, y1: Float, x2: Float, y2: Float) {
        // A long hexagon from (x1, y1) to (x2, y2), pointed at both ends so the segments meet at a mitre.
        val pts = if (y1 == y2) listOf(
            x1 + t * 0.6f to y1, x1 + t * 1.1f to y1 - t / 2, x2 - t * 1.1f to y1 - t / 2,
            x2 - t * 0.6f to y1, x2 - t * 1.1f to y1 + t / 2, x1 + t * 1.1f to y1 + t / 2,
        ) else listOf(
            x1 to y1 + t * 0.6f, x1 + t / 2 to y1 + t * 1.1f, x1 + t / 2 to y2 - t * 1.1f,
            x1 to y2 - t * 0.6f, x1 - t / 2 to y2 - t * 1.1f, x1 - t / 2 to y1 + t * 1.1f,
        )
        val p = Path().apply {
            pts.forEachIndexed { k, (px, py) -> if (k == 0) moveTo(x(px, py), py) else lineTo(x(px, py), py) }
            close()
        }
        val lit = id in on
        if (lit) drawPath(p, Panel.Ink.copy(alpha = 0.25f), style = androidx.compose.ui.graphics.drawscope.Stroke(t * 0.9f))
        drawPath(p, if (lit) Panel.Ink else Panel.InkUnlit.copy(alpha = 0.35f))
    }
    val top = t * 0.6f
    val bottom = h - t * 0.6f
    bar('a', left, top, right, top)
    bar('g', left, mid, right, mid)
    bar('d', left, bottom, right, bottom)
    bar('f', left, top, left, mid)
    bar('b', right, top, right, mid)
    bar('e', left, mid, left, bottom)
    bar('c', right, mid, right, bottom)
}

private const val DIGIT_W = 0.62f
private const val DIGIT_H = 1f

/**
 * The level meter: two rows of bars, left and right channel, the last ones the overload zone. Unlit: the bridge
 * doesn't read the levels (and may never: they are the display driver's own, devices/kx393/docs/research.md).
 */
@Composable
private fun Meter(modifier: Modifier) {
    Canvas(modifier.padding(vertical = 2.dp)) {
        val bars = METER_BARS
        val gap = size.width * 0.012f
        val bw = (size.width - gap * (bars - 1)) / bars
        val rowH = size.height * 0.36f
        for (row in 0..1) {
            val y = row * (size.height - rowH)
            for (i in 0 until bars) {
                val hot = i >= bars - OVER_BARS
                drawRect(
                    (if (hot) Panel.Rec else Panel.InkUnlit).copy(alpha = if (hot) 0.1f else 0.38f),
                    Offset(i * (bw + gap), y), androidx.compose.ui.geometry.Size(bw, rowH),
                )
            }
        }
    }
}

private const val METER_BARS = 16
private const val OVER_BARS = 3
