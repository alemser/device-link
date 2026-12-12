package com.alemser.sl3.ui

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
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
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.sl3.turntable.PLAYING
import com.alemser.sl3.turntable.STOPPED
import com.alemser.sl3.turntable.TurntableState

/**
 * The SL-3 from above, as its owner sees it through the lid: the silver cabinet the size of a record jacket, the
 * platter filling it, and across the back the black upper cabinet that carries the arm. The state shows on the
 * turntable's own parts:
 *
 * - the record is there when the turntable's sensor finds one, at the size it measured, and turns at the speed in use;
 * - the cartridge stands where the stylus is, and the pointer in the groove scale's window above it, as on the SL-3;
 * - the stylus up (at rest, on its way, cueing) throws a shadow; down on the record it doesn't;
 * - [title] and [detail] are printed on the upper cabinet, with [time] (how long this side has played) at its right, and
 *   the speed in use at the front right, by the selector.
 *
 * [powered] false draws the turntable switched off: the pointer dark, nothing turning.
 */
@Composable
fun Plinth(state: TurntableState?, title: String, detail: String?, modifier: Modifier = Modifier, powered: Boolean = true, time: String? = null) {
    val live = state?.takeIf { powered }
    val turning = when {
        live?.turning != true -> 0f
        live.speedRpm == 45 -> DEG_PER_S_45
        else -> DEG_PER_S_33
    }
    var angle by remember { mutableFloatStateOf(FIRST_ANGLE) }
    LaunchedEffect(turning) {
        if (turning == 0f) return@LaunchedEffect
        var last = withFrameNanos { it }
        while (true) {
            val now = withFrameNanos { it }
            angle = (angle + turning * (now - last) / 1e9f) % 360f
            last = now
        }
    }
    val record = live?.record?.takeIf { it.on == true }
    val sizeMm = (record?.sizeCm ?: 30) * 5f
    // With no position from the bridge: at rest when stopped or unknown, otherwise where a side begins.
    val target = live?.arm?.radiusMm ?: if (live == null || live.transport == null || live.transport == STOPPED) REST_MM else sizeMm - LEAD_IN_MM
    val radius by animateFloatAsState(target.coerceIn(INNERMOST_MM, REST_MM), tween(600), label = "arm")
    val down = live?.transport == PLAYING

    Box(modifier.aspectRatio(1f)) {
        Canvas(Modifier.matchParentSize()) {
            val w = size.width
            val mm = w / CABINET_MM
            val centre = Offset(w / 2, size.height / 2)
            val band = size.height * BAND
            val corner = CornerRadius(9.dp.toPx())
            val body = Path().apply { addRoundRect(RoundRect(Rect(Offset.Zero, size), corner)) }

            // The cabinet on its shelf: a soft shadow under it, the moulding lit from the back edge.
            for (i in 1..4) drawRoundRect(Color.Black.copy(alpha = 0.05f), Offset(0f, i * 1.6.dp.toPx()), size, corner)
            drawRoundRect(Brush.verticalGradient(listOf(Panel.BodyTop, Panel.BodyBottom)), cornerRadius = corner)

            clipPath(body) {
                platter(centre, mm)
                if (record != null) record(centre, mm, sizeMm, angle) else bareMat(centre, mm)
                spindle(centre, mm)
                // The lid's clear acrylic: the room's light across it.
                val shine = Path().apply {
                    moveTo(w * 0.12f, band); lineTo(w * 0.40f, band); lineTo(w * 0.10f, size.height); lineTo(-w * 0.18f, size.height); close()
                }
                drawPath(shine, Color.White.copy(alpha = 0.05f))
                arm(centre.x + radius * mm, band, centre.y, mm, lifted = !down)
                upperCabinet(band, centre.x, mm, pointer = centre.x + radius * mm, lit = powered)
            }
            drawRoundRect(Brush.verticalGradient(listOf(Panel.Lit, Panel.Shade.copy(alpha = 0.7f))), cornerRadius = corner, style = Stroke(1.dp.toPx()))
        }
        // The upper cabinet's printing, at its left as the SL-3's own name is: here, what the turntable is doing.
        Column(
            Modifier.fillMaxWidth(0.5f).fillMaxHeight(BAND).padding(start = 16.dp, end = 4.dp),
            verticalArrangement = Arrangement.spacedBy(5.dp, Alignment.CenterVertically),
        ) {
            Print(title, size = 16.sp, color = Panel.CabinetPrint)
            if (detail != null) Print(detail, size = 8.5.sp, color = Panel.CabinetPrintDim)
        }
        if (time != null) {
            Column(
                Modifier.align(Alignment.TopEnd).fillMaxHeight(BAND * 0.62f).padding(end = 14.dp),
                horizontalAlignment = Alignment.End,
                verticalArrangement = Arrangement.spacedBy(4.dp, Alignment.CenterVertically),
            ) {
                Print(time, size = 16.sp, color = Panel.CabinetPrint)
                Print("this side", size = 8.sp, color = Panel.CabinetPrintDim)
            }
        }
        // The speed in use, where the selector is: the front right corner.
        Row(Modifier.align(Alignment.BottomEnd).padding(end = 10.dp, bottom = 8.dp), horizontalArrangement = Arrangement.spacedBy(7.dp)) {
            val speed = live?.speedRpm
            Print("33", size = 9.sp, color = if (speed == 33) Panel.Print else Panel.PrintOff)
            Print("45", size = 9.sp, color = if (speed == 45) Panel.Print else Panel.PrintOff)
        }
    }
}

// The turntable's sizes, in millimetres (the operating instructions' specification: 31.5 cm square, a 30 cm platter).
private const val CABINET_MM = 315f
private const val PLATTER_MM = 146f
/** The stylus's distance from the spindle with the arm on its rest: just outside a 30 cm record. Chosen for the drawing. */
const val REST_MM = 151.5f
private const val INNERMOST_MM = 45f
private const val LEAD_IN_MM = 4f
/** How much of the cabinet's depth the upper cabinet covers. Scaled from the operating instructions' photograph. */
private const val BAND = 0.30f
private const val DEG_PER_S_33 = 200f       // 33⅓ turns a minute
private const val DEG_PER_S_45 = 270f
private const val FIRST_ANGLE = 24f

private val Aluminium = listOf(
    Color(0xFFECEDEE), Color(0xFFB2B5B9), Color(0xFFF6F6F7), Color(0xFFA9ACB1),
    Color(0xFFECEDEE), Color(0xFFB2B5B9), Color(0xFFF6F6F7), Color(0xFFA9ACB1), Color(0xFFECEDEE),
)

/** The platter: turned aluminium at its rim, the rubber mat on it. */
private fun DrawScope.platter(centre: Offset, mm: Float) {
    val r = PLATTER_MM * mm
    drawCircle(Color.Black.copy(alpha = 0.22f), r + 2.5.dp.toPx(), centre)
    drawCircle(Brush.sweepGradient(Aluminium, centre), r, centre)
    drawCircle(Color.Black.copy(alpha = 0.5f), r * 0.972f, centre)
    drawCircle(Panel.Mat, r * 0.965f, centre)
}

/** The mat with nothing on it: its concentric ribs and the recess a record's label sits over. */
private fun DrawScope.bareMat(centre: Offset, mm: Float) {
    val line = Stroke(1.dp.toPx())
    var r = 58f
    while (r < PLATTER_MM - 8f) {
        drawCircle(Color.White.copy(alpha = 0.045f), r * mm, centre, style = line)
        r += 7f
    }
    drawCircle(Color(0xFF19191C), 52f * mm, centre)
    drawCircle(Color.White.copy(alpha = 0.07f), 52f * mm, centre, style = line)
    drawCircle(sheen(centre, 0.05f), (PLATTER_MM - 6f) * mm, centre)
}

/** The light a black disc catches: two bright wedges, opposite each other, that stay where they are while it turns. */
private fun sheen(centre: Offset, alpha: Float): Brush {
    val bright = Color.White.copy(alpha = alpha)
    val none = Color.Transparent
    return Brush.sweepGradient(
        0f to none, 0.07f to none, 0.125f to bright, 0.18f to none,
        0.57f to none, 0.625f to bright, 0.68f to none, 1f to none,
        center = centre,
    )
}

/**
 * A record of [sizeMm] radius turned by [angle]: the grooves, the gaps between songs, and a label with enough on it
 * to see it turn. What is drawn on it says nothing about the real record: the turntable only knows its size.
 */
private fun DrawScope.record(centre: Offset, mm: Float, sizeMm: Float, angle: Float) {
    val single = sizeMm < 100f
    val label = if (single) 44f else 50f
    val firstGroove = sizeMm - 4f
    val lastGroove = label + 9f
    drawCircle(Color.Black.copy(alpha = 0.35f), sizeMm * mm + 1.5.dp.toPx(), centre)
    drawCircle(Panel.Vinyl, sizeMm * mm, centre)
    val thin = Stroke(0.8.dp.toPx())
    var r = firstGroove
    var i = 0
    while (r > lastGroove) {
        drawCircle(Color.White.copy(alpha = if (i % 3 == 0) 0.07f else 0.035f), r * mm, centre, style = thin)
        r -= 1.7f
        i++
    }
    // The gaps between songs: smooth, so darker, at uneven distances as on a real side.
    for (gap in if (single) listOf(0.55f) else listOf(0.17f, 0.36f, 0.52f, 0.71f, 0.86f)) {
        drawCircle(Color.Black, (firstGroove - (firstGroove - lastGroove) * gap) * mm, centre, style = Stroke(1.4.dp.toPx()))
    }
    drawCircle(sheen(centre, 0.16f), firstGroove * mm, centre)
    drawCircle(Color.White.copy(alpha = 0.10f), sizeMm * mm, centre, style = thin)
    rotate(angle, centre) {
        drawCircle(Panel.Label, label * mm, centre)
        // Two-tone, as many labels are: a darker segment across the top with the maker's name in it.
        drawArc(Panel.LabelDark, 205f, 130f, false, Offset(centre.x - label * mm, centre.y - label * mm), Size(label * 2 * mm, label * 2 * mm))
        drawCircle(Panel.LabelDark, (label - 3f) * mm, centre, style = thin)
        drawRect(Panel.LabelPrint, Offset(centre.x - 16f * mm, centre.y - label * 0.74f * mm), Size(32f * mm, 4.5f * mm))
        drawRect(Panel.LabelPrint.copy(alpha = 0.8f), Offset(centre.x - 22f * mm, centre.y + label * 0.30f * mm), Size(44f * mm, 1.8f * mm))
        drawRect(Panel.LabelPrint.copy(alpha = 0.6f), Offset(centre.x - 15f * mm, centre.y + label * 0.44f * mm), Size(30f * mm, 1.4f * mm))
        drawRect(Panel.LabelPrint.copy(alpha = 0.6f), Offset(centre.x - 10f * mm, centre.y + label * 0.56f * mm), Size(20f * mm, 1.4f * mm))
        // A single's wide hole, filled by the 45 rpm adaptor.
        if (single) drawCircle(Brush.sweepGradient(Aluminium, centre), 19f * mm, centre)
    }
}

private fun DrawScope.spindle(centre: Offset, mm: Float) {
    val r = 3.6f * mm
    drawCircle(Color.Black.copy(alpha = 0.5f), r + 1.dp.toPx(), centre)
    drawCircle(Brush.radialGradient(listOf(Color.White, Color(0xFF9C9FA5)), Offset(centre.x - r * 0.3f, centre.y - r * 0.3f), r * 1.4f), r, centre)
}

/**
 * The arm, reaching forward from the upper cabinet to the line through the spindle, with the cartridge at its end
 * and the stylus at ([x], [y]). [lifted] throws its shadow further: the stylus is off the record.
 */
private fun DrawScope.arm(x: Float, from: Float, y: Float, mm: Float, lifted: Boolean) {
    val tube = 3.4f * mm
    val shell = Size(10f * mm, 21f * mm)
    val shellTop = y - 17f * mm
    val r = CornerRadius(1.2f * mm)
    val away = if (lifted) Offset(3.dp.toPx(), 5.dp.toPx()) else Offset(1.dp.toPx(), 1.5.dp.toPx())
    val shadow = Color.Black.copy(alpha = if (lifted) 0.28f else 0.45f)
    drawRect(shadow, Offset(x - tube / 2 + away.x, from), Size(tube, shellTop - from + away.y))
    drawRoundRect(shadow, Offset(x - shell.width / 2 + away.x, shellTop + away.y), shell, r)

    drawRect(Brush.horizontalGradient(listOf(Color(0xFF5A5B61), Color(0xFF242427)), x - tube / 2, x + tube / 2), Offset(x - tube / 2, from), Size(tube, shellTop - from))
    drawRoundRect(Brush.verticalGradient(listOf(Color(0xFF2E2E32), Color(0xFF141416)), shellTop, shellTop + shell.height), Offset(x - shell.width / 2, shellTop), shell, r)
    drawRoundRect(Color(0xFF54555B), Offset(x - shell.width / 2, shellTop), shell, r, style = Stroke(0.8.dp.toPx()))
    // The plug-in connector's silver collar, and the mark over the stylus.
    drawRect(Color(0xFFC3C5C9), Offset(x - shell.width / 2 + 0.8.dp.toPx(), shellTop + 2.2f * mm), Size(shell.width - 1.6.dp.toPx(), 2f * mm))
    drawLine(Color(0xFFE9EAEC), Offset(x, y - 3f * mm), Offset(x, y + 2.2f * mm), 1.2.dp.toPx())
}

/**
 * The black upper cabinet across the back, with the record groove scale's window over the record's right-hand half:
 * a line every centimetre from the spindle, and the [pointer] where the stylus is.
 */
private fun DrawScope.upperCabinet(band: Float, centreX: Float, mm: Float, pointer: Float, lit: Boolean) {
    drawRect(Brush.verticalGradient(listOf(Panel.CabinetTop, Panel.Cabinet), 0f, band), Offset.Zero, Size(size.width, band))
    drawRect(Brush.verticalGradient(listOf(Color.Black.copy(alpha = 0.34f), Color.Transparent), band, band + 8.dp.toPx()), Offset(0f, band), Size(size.width, 8.dp.toPx()))
    drawLine(Color.White.copy(alpha = 0.16f), Offset(0f, band - 0.5f), Offset(size.width, band - 0.5f), 1.dp.toPx())

    val left = centreX - 3f * mm
    val right = minOf(centreX + (REST_MM + 2.5f) * mm, size.width - 5.dp.toPx())
    val height = 22.dp.toPx()
    val top = band - height - 13.dp.toPx()
    val r = CornerRadius(2.dp.toPx())
    drawRoundRect(Panel.Window, Offset(left, top), Size(right - left, height), r)
    drawRoundRect(Brush.verticalGradient(listOf(Color.Black, Panel.WindowEdge), top, top + height), Offset(left, top), Size(right - left, height), r, style = Stroke(1.dp.toPx()))
    var at = 10
    while (at <= 150) {
        val long = at % 50 == 0
        val half = (if (long) 6.5.dp else 3.5.dp).toPx()
        val x = centreX + at * mm
        drawLine(Panel.CabinetPrintDim.copy(alpha = if (long) 0.95f else 0.6f), Offset(x, top + height / 2 - half), Offset(x, top + height / 2 + half), 1.dp.toPx())
        at += 10
    }
    val x = pointer.coerceIn(left + 2.dp.toPx(), right - 2.dp.toPx())
    if (lit) {
        val glow = 7.dp.toPx()
        drawRect(Brush.horizontalGradient(listOf(Color.Transparent, Panel.Led.copy(alpha = 0.45f), Color.Transparent), x - glow, x + glow),
            Offset(x - glow, top + 1.dp.toPx()), Size(glow * 2, height - 2.dp.toPx()))
    }
    drawLine(if (lit) Panel.Led else Panel.LedOff, Offset(x, top + 2.dp.toPx()), Offset(x, top + height - 2.dp.toPx()), 2.dp.toPx())
}
