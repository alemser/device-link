package com.alemser.mr780.ui

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.lerp
import com.alemser.mr780.amp.AmpState

/**
 * The amp's two valves behind the glass, glowing as much as [heat] says (0 cold, 1 fully warm). They take a moment
 * to follow a change, as filaments do, and breathe very slightly while lit.
 */
@Composable
fun Valves(heat: Float, modifier: Modifier = Modifier) {
    val warmth by animateFloatAsState(heat, tween(HEAT_MS), label = "valve heat")
    val breath by rememberInfiniteTransition(label = "valve breath").animateFloat(
        1f - BREATH, 1f, infiniteRepeatable(tween(BREATH_MS, easing = LinearEasing), RepeatMode.Reverse), label = "breath",
    )
    Canvas(modifier) {
        val glow = warmth * (if (warmth > 0f) breath else 1f)
        val each = Size(size.width * 0.42f, size.height)
        valve(Offset(size.width * 0.04f, 0f), each, glow)
        valve(Offset(size.width * 0.54f, 0f), each, glow)
        // The divider between the two, as in the amp's window.
        drawLine(Color.White.copy(alpha = 0.07f), Offset(size.width / 2, size.height * 0.04f),
            Offset(size.width / 2, size.height * 0.96f), strokeWidth = size.width * 0.008f)
    }
}

/** One valve in the box [at], [box]: its halo, the glass, the plate inside with the heater's light. */
private fun DrawScope.valve(at: Offset, box: Size, glow: Float) {
    val centre = Offset(at.x + box.width / 2, at.y + box.height * 0.56f)
    if (glow > 0f) {
        drawCircle(
            Brush.radialGradient(
                listOf(Panel.ValveHot.copy(alpha = 0.60f * glow), Panel.ValveDeep.copy(alpha = 0.26f * glow), Color.Transparent),
                centre, box.height * 0.62f,
            ),
            box.height * 0.62f, centre,
        )
    }
    // The glass: a dome on a straight body.
    val body = Rect(at.x + box.width * 0.14f, at.y + box.height * 0.06f, at.x + box.width * 0.86f, at.y + box.height * 0.98f)
    val dome = CornerRadius(body.width / 2, body.width * 0.46f)
    val glass = Path().apply { addRoundRect(RoundRect(body, topLeft = dome, topRight = dome)) }
    drawPath(glass, Brush.verticalGradient(
        listOf(lerp(Color(0xFF151517), Panel.ValveDeep, 0.30f * glow), lerp(Color(0xFF0B0B0C), Panel.ValveHot, 0.42f * glow)),
        body.top, body.bottom,
    ))
    // The plate: grey metal when cold, lit from inside when warm.
    val plate = Rect(centre.x - body.width * 0.25f, at.y + box.height * 0.34f, centre.x + body.width * 0.25f, at.y + box.height * 0.84f)
    drawRect(
        Brush.verticalGradient(
            listOf(lerp(Color(0xFF2A2A2D), Panel.ValveHot, 0.75f * glow), lerp(Color(0xFF1B1B1D), Panel.ValveDeep, 0.85f * glow)),
            plate.top, plate.bottom,
        ),
        plate.topLeft, plate.size,
    )
    // The mica discs above and below the plate.
    for (y in listOf(plate.top - box.height * 0.035f, plate.bottom + box.height * 0.035f)) {
        drawLine(lerp(Color(0xFF3A3A3E), Panel.ValveCore, 0.55f * glow), Offset(body.left + body.width * 0.12f, y),
            Offset(body.right - body.width * 0.12f, y), strokeWidth = box.height * 0.018f)
    }
    if (glow > 0f) {
        // The heater: the bright line down the middle, and its bloom.
        drawRect(
            Brush.horizontalGradient(
                listOf(Color.Transparent, Panel.ValveCore.copy(alpha = 0.95f * glow), Color.Transparent),
                centre.x - plate.width * 0.30f, centre.x + plate.width * 0.30f,
            ),
            Offset(centre.x - plate.width * 0.30f, plate.top + plate.height * 0.06f),
            Size(plate.width * 0.60f, plate.height * 0.88f),
        )
    }
    drawPath(glass, Brush.verticalGradient(listOf(Color.White.copy(alpha = 0.30f), Color.White.copy(alpha = 0.06f)),
        body.top, body.bottom), style = Stroke(box.width * 0.022f))
    // The room's light on the glass: one soft streak down the left side.
    drawLine(Color.White.copy(alpha = 0.10f), Offset(body.left + body.width * 0.20f, body.top + body.height * 0.22f),
        Offset(body.left + body.width * 0.20f, body.bottom - body.height * 0.10f), strokeWidth = box.width * 0.035f)
}

/** How warm the valves look for [state]: cold in standby, rising through the warm-up's countdown, full once on. */
fun valveHeat(state: AmpState?): Float = when {
    state == null || !state.on -> 0f
    state.warmupS != null -> WARM_UP_START + (1f - WARM_UP_START) * (1f - (state.warmupS / WARM_UP_S).coerceIn(0f, 1f))
    else -> 1f
}

/** The countdown starts near 30 (devices/mr780/docs/protocol.md). */
private const val WARM_UP_S = 30f

/** Chosen by eye: the heaters already show a little as soon as the amp switches on. */
private const val WARM_UP_START = 0.18f
private const val HEAT_MS = 1800
private const val BREATH = 0.05f
private const val BREATH_MS = 2600
