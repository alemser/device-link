package com.alemser.mr780.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin

/**
 * The amp's big volume knob: turned aluminium with its fan of reflections, in a ring of marks that light up to the
 * volume. Dragging round it turns it: every [STEP_DEGREES] is one step ([onTurn] with +1 or −1), with a tick under
 * the finger. The number in the middle is the volume the amp's display last showed, plus the steps still going out.
 */
@Composable
fun VolumeKnob(
    volumeDb: Double?,
    muted: Boolean,
    pending: Int,
    enabled: Boolean,
    onTurn: (Int) -> Unit,
    modifier: Modifier = Modifier,
) {
    val haptics = LocalHapticFeedback.current
    val turn by rememberUpdatedState(onTurn)
    val live by rememberUpdatedState(enabled)
    val shown = volumeDb?.let { it + pending }
    Box(
        modifier
            .aspectRatio(1f)
            .semantics { contentDescription = "Volume" }
            .pointerInput(Unit) {
                var last = 0f
                var turned = 0f
                detectDragGestures(
                    onDragStart = {
                        last = angle(it, size.width / 2f, size.height / 2f)
                        turned = 0f
                    },
                ) { change, _ ->
                    val now = angle(change.position, size.width / 2f, size.height / 2f)
                    turned += shortest(now - last)
                    last = now
                    val steps = (turned / STEP_DEGREES).toInt()
                    if (steps != 0 && live) {
                        turned -= steps * STEP_DEGREES
                        haptics.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                        turn(steps)
                    }
                }
            },
        contentAlignment = Alignment.Center,
    ) {
        Canvas(Modifier.fillMaxSize()) {
            marks(shown, if (enabled) 1f else 0.35f)
            knob(if (enabled) 1f else 0.55f)
        }
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            val ink = if (!enabled) Panel.PrintOff else if (muted) Panel.Amber else Panel.Ink
            Text(
                when {
                    muted -> "MUTE"
                    shown == null -> "– –"
                    else -> volumeText(shown)
                },
                style = TextStyle(color = ink, fontSize = if (muted) 30.sp else 44.sp, fontWeight = FontWeight.Light,
                    letterSpacing = if (muted) 4.sp else 0.sp),
            )
            Print(if (muted) volumeText(shown) + " dB" else "dB", size = 11.sp, color = if (enabled) Panel.PrintDim else Panel.PrintOff)
        }
    }
}

/** "−36", "0", "+2": whole decibels, as the amp's display shows them, with a real minus sign. */
fun volumeText(db: Double?): String {
    val whole = db?.roundToInt() ?: return "– –"
    return when {
        whole < 0 -> "−" + abs(whole)
        whole > 0 -> "+$whole"
        else -> "0"
    }
}

/** The ring of marks round the knob, lit up to the volume. */
private fun DrawScope.marks(volumeDb: Double?, strength: Float) {
    val centre = Offset(size.width / 2, size.height / 2)
    val outer = size.minDimension / 2 * 0.985f
    val inner = size.minDimension / 2 * 0.925f
    val reach = volumeDb?.let { ((it - RING_MIN_DB) / (RING_MAX_DB - RING_MIN_DB)).coerceIn(0.0, 1.0) }
    for (i in 0 until MARKS) {
        val along = i / (MARKS - 1f)
        val a = (RING_START_DEGREES + along * RING_SWEEP_DEGREES) * PI.toFloat() / 180f
        val lit = reach != null && along <= reach
        val from = Offset(centre.x + cos(a) * inner, centre.y + sin(a) * inner)
        val to = Offset(centre.x + cos(a) * outer, centre.y + sin(a) * outer)
        if (lit) {
            drawLine(Panel.Ink.copy(alpha = 0.16f * strength), from, to, strokeWidth = size.minDimension * 0.022f, cap = StrokeCap.Round)
        }
        drawLine(if (lit) Panel.Ink.copy(alpha = strength) else Panel.PrintOff.copy(alpha = 0.8f),
            from, to, strokeWidth = size.minDimension * 0.007f, cap = StrokeCap.Round)
    }
}

/** The knob itself: its shadow on the panel, the bright rim, and the turned face with its fan of reflections. */
private fun DrawScope.knob(strength: Float) {
    val centre = Offset(size.width / 2, size.height / 2)
    val radius = size.minDimension / 2 * 0.80f
    drawCircle(
        Brush.radialGradient(listOf(Color.Black.copy(alpha = 0.85f), Color.Transparent),
            centre + Offset(0f, radius * 0.10f), radius * 1.22f),
        radius * 1.22f, centre + Offset(0f, radius * 0.10f),
    )
    drawCircle(Brush.linearGradient(listOf(Color(0xFF8E8E94), Color(0xFF1A1A1C)),
        Offset(centre.x, centre.y - radius), Offset(centre.x, centre.y + radius)), radius, centre, alpha = strength)
    val face = radius * 0.955f
    val dark = Color(0xFF0B0B0C)
    val mid = Color(0xFF29292C)
    val bright = Color(0xFF7C7C83)
    // Two bright fans opposite each other with two faint ones between, as lamp light falls on turned metal.
    drawCircle(Brush.sweepGradient(
        0.00f to mid, 0.07f to dark, 0.17f to mid, 0.25f to Color(0xFF55555A), 0.33f to mid, 0.43f to dark,
        0.50f to mid, 0.57f to dark, 0.67f to mid, 0.75f to bright, 0.83f to mid, 0.93f to dark, 1.00f to mid,
        center = centre,
    ), face, centre, alpha = strength)
    // The face is slightly dished: darker towards the rim, with a fine groove just inside it.
    drawCircle(Brush.radialGradient(listOf(Color.Transparent, Color.Black.copy(alpha = 0.50f)), centre, face), face, centre)
    drawCircle(Color.Black.copy(alpha = 0.55f), face * 0.985f, centre, style = Stroke(radius * 0.012f))
    // A dark centre so the number reads on it.
    drawCircle(Brush.radialGradient(listOf(Color.Black.copy(alpha = 0.78f), Color.Transparent), centre, face * 0.74f),
        face * 0.74f, centre)
}

/** The angle of [point] round the centre, in degrees. */
private fun angle(point: Offset, cx: Float, cy: Float): Float =
    atan2(point.y - cy, point.x - cx) * 180f / PI.toFloat()

/** [degrees] as the shorter way round, so crossing ±180° doesn't count as a full turn back. */
private fun shortest(degrees: Float): Float = when {
    degrees > 180f -> degrees - 360f
    degrees < -180f -> degrees + 360f
    else -> degrees
}

/** Chosen by feel: about 26 steps a turn, coarse enough that a touch doesn't move the volume. */
private const val STEP_DEGREES = 14f
private const val MARKS = 49
private const val RING_START_DEGREES = 135f
private const val RING_SWEEP_DEGREES = 270f

/**
 * The volumes at the two ends of the ring of marks. The amp's own range was never measured end to end (the display
 * has shown −37 to +02 dB, devices/mr780/docs/protocol.md), so this is a picture of roughly where the volume is, not
 * a scale: anything quieter than the low end shows as empty.
 */
private const val RING_MIN_DB = -70.0
private const val RING_MAX_DB = 2.0
