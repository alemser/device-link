package com.alemser.sp103.ui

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
import com.alemser.sp103.amp.VOLUME_MAX_DB
import com.alemser.sp103.amp.VOLUME_MIN_DB
import com.alemser.sp103.amp.volumeShown
import com.alemser.sp103.amp.volumeText
import kotlin.math.PI
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.sin

/**
 * The amp's Control knob: turned aluminium, in a ring of marks that light up to the volume. Dragging round it turns
 * it: every [STEP_DEGREES] is one step of 1.25 dB ([onTurn] with +1 or −1), with a tick under the finger. The number
 * engraved in the middle is the volume the amp's display last showed, plus the steps still going out.
 */
@Composable
fun ControlKnob(
    volumeDb: Double?,
    pending: Int,
    enabled: Boolean,
    onTurn: (Int) -> Unit,
    modifier: Modifier = Modifier,
) {
    val haptics = LocalHapticFeedback.current
    val turn by rememberUpdatedState(onTurn)
    val live by rememberUpdatedState(enabled)
    val shown = volumeShown(volumeDb, pending)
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
            knob(if (enabled) 1f else 0.42f)
        }
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            val ink = Panel.Engraved.copy(alpha = if (enabled) 1f else 0.75f)
            Text(volumeText(shown), style = TextStyle(color = ink, fontSize = 38.sp, fontWeight = FontWeight.Light))
            Print("dB", size = 11.sp, color = ink.copy(alpha = ink.alpha * 0.7f))
        }
    }
}

/** The ring of marks round the knob, lit up to the volume. */
private fun DrawScope.marks(volumeDb: Double?, strength: Float) {
    val centre = Offset(size.width / 2, size.height / 2)
    val outer = size.minDimension / 2 * 0.985f
    val inner = size.minDimension / 2 * 0.925f
    val reach = volumeDb?.let { ((it - VOLUME_MIN_DB) / (VOLUME_MAX_DB - VOLUME_MIN_DB)).coerceIn(0.0, 1.0) }
    for (i in 0 until MARKS) {
        val along = i / (MARKS - 1f)
        val a = (RING_START_DEGREES + along * RING_SWEEP_DEGREES) * PI.toFloat() / 180f
        val lit = reach != null && along <= reach
        val from = Offset(centre.x + cos(a) * inner, centre.y + sin(a) * inner)
        val to = Offset(centre.x + cos(a) * outer, centre.y + sin(a) * outer)
        if (lit) {
            drawLine(Panel.Lit.copy(alpha = 0.16f * strength), from, to, strokeWidth = size.minDimension * 0.022f, cap = StrokeCap.Round)
        }
        drawLine(if (lit) Panel.Lit.copy(alpha = strength) else Panel.PrintOff.copy(alpha = 0.8f),
            from, to, strokeWidth = size.minDimension * 0.007f, cap = StrokeCap.Round)
    }
}

/** The knob itself: its shadow on the panel, the chamfered rim, and the turned face with its fan of reflections. */
private fun DrawScope.knob(strength: Float) {
    val centre = Offset(size.width / 2, size.height / 2)
    val radius = size.minDimension / 2 * 0.80f
    drawCircle(
        Brush.radialGradient(listOf(Color.Black.copy(alpha = 0.9f), Color.Transparent),
            centre + Offset(0f, radius * 0.10f), radius * 1.22f),
        radius * 1.22f, centre + Offset(0f, radius * 0.10f),
    )
    // Under the knob: without it a dulled knob would let the panel show through.
    drawCircle(Color(0xFF09090A), radius, centre)
    drawCircle(Brush.linearGradient(listOf(Color.White, Panel.SilverLow, Color(0xFF4B4C50)),
        Offset(centre.x, centre.y - radius), Offset(centre.x, centre.y + radius)), radius, centre, alpha = strength)
    val face = radius * 0.94f
    val shade = Color(0xFF8D8E93)
    // Two bright fans opposite each other with two softer ones between, as lamp light falls on turned metal.
    drawCircle(Brush.sweepGradient(
        0.00f to Panel.Silver, 0.07f to shade, 0.17f to Panel.Silver, 0.25f to Panel.SilverHigh, 0.33f to Panel.Silver,
        0.43f to shade, 0.50f to Panel.Silver, 0.57f to shade, 0.67f to Panel.Silver, 0.75f to Color.White,
        0.83f to Panel.Silver, 0.93f to shade, 1.00f to Panel.Silver,
        center = centre,
    ), face, centre, alpha = strength)
    // The face is slightly domed: a touch darker towards the rim, with a fine groove just inside it.
    drawCircle(Brush.radialGradient(0.6f to Color.Transparent, 1f to Color.Black.copy(alpha = 0.22f), center = centre, radius = face), face, centre)
    drawCircle(Color.Black.copy(alpha = 0.30f), face * 0.985f, centre, style = Stroke(radius * 0.012f))
    // A calm centre so the number reads on it.
    drawCircle(Brush.radialGradient(listOf(Panel.Silver.copy(alpha = 0.85f * strength), Color.Transparent), centre, face * 0.72f),
        face * 0.72f, centre)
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

/** One mark for every two of the amp's 64 volume steps, and one for the bottom of the scale. */
private const val MARKS = 33
private const val RING_START_DEGREES = 135f
private const val RING_SWEEP_DEGREES = 270f
