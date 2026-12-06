package com.alemser.mr780.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.sp
import kotlin.random.Random

/**
 * The MR 780's own colours, taken from its front panel: brushed black aluminium, a strip of black glass, the
 * display's white, the valves' orange and the small green light by ON/STBY. The app has one look, the amp's; it
 * doesn't follow the phone's light or dark setting.
 */
object Panel {
    val Chassis = Color(0xFF0A0A0B)
    val MetalTop = Color(0xFF1D1D1F)
    val MetalBottom = Color(0xFF111112)
    val Glass = Color(0xFF040405)
    val GlassEdge = Color(0xFF2B2B2E)

    /** The printing on the panel, and the same white dimmed for what is out of reach. */
    val Print = Color(0xFFDCDCDE)
    val PrintDim = Color(0xFF77777B)
    val PrintOff = Color(0xFF45454A)

    /** The display: its lit dots, and the unlit ones, which show faintly red behind the glass. */
    val Ink = Color(0xFFEFF4FF)
    val InkUnlit = Color(0xFF4A211B)

    val ValveCore = Color(0xFFFFD9A8)
    val ValveHot = Color(0xFFFF6A1F)
    val ValveDeep = Color(0xFFE0260A)

    val PowerLight = Color(0xFF3DFF7A)
    val Amber = Color(0xFFFFB347)
    val Alert = Color(0xFFFF453A)
}

private val Scheme = darkColorScheme(
    primary = Panel.Print,
    onPrimary = Panel.Chassis,
    secondary = Panel.ValveHot,
    background = Panel.Chassis,
    onBackground = Panel.Print,
    surface = Panel.Chassis,
    onSurface = Panel.Print,
    surfaceContainer = Panel.MetalBottom,
    onSurfaceVariant = Panel.PrintDim,
    error = Panel.Alert,
)

@Composable
fun Mr780Theme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = Scheme, content = content)
}

/** The panel's printing: small capitals, widely spaced, as silk-screened under each button. */
fun printStyle(size: TextUnit = 10.sp, color: Color = Panel.Print) = TextStyle(
    color = color,
    fontSize = size,
    fontFamily = FontFamily.SansSerif,
    fontWeight = FontWeight.Medium,
    letterSpacing = size * 0.16f,
)

@Composable
fun Print(text: String, modifier: Modifier = Modifier, size: TextUnit = 10.sp, color: Color = Panel.Print) {
    Text(text.uppercase(), modifier, style = printStyle(size, color), maxLines = 1)
}

/**
 * Brushed aluminium: a soft gradient with fine horizontal scratches of uneven brightness. The scratches are the same
 * on every draw (a fixed seed), so the panel doesn't shimmer when something on it changes.
 */
fun Modifier.brushed(): Modifier = drawWithCache {
    val base = Brush.verticalGradient(listOf(Panel.MetalTop, Panel.MetalBottom))
    val random = Random(SCRATCH_SEED)
    val pitch = SCRATCH_PITCH_DP * density
    val scratches = List((size.height / pitch).toInt()) { i ->
        Triple(i * pitch, random.nextFloat() * SCRATCH_ALPHA, random.nextBoolean())
    }
    onDrawBehind {
        drawRect(base)
        scratches.forEach { (y, alpha, light) ->
            drawLine(
                (if (light) Color.White else Color.Black).copy(alpha = alpha),
                Offset(0f, y), Offset(size.width, y), strokeWidth = pitch * 0.5f,
            )
        }
    }
}

private const val SCRATCH_SEED = 780
private const val SCRATCH_PITCH_DP = 1.1f

/** Chosen by eye: enough to read as brushed metal, not enough to compete with the printing. */
private const val SCRATCH_ALPHA = 0.055f

/** Lays [content] on the brushed panel. */
@Composable
fun Faceplate(modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    Box(modifier.brushed()) { content() }
}
