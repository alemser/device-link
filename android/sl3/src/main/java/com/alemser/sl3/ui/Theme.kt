package com.alemser.sl3.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.random.Random

/**
 * The SL-3's own colours: a silver cabinet the size of a record jacket, the black upper cabinet that carries the arm
 * across the back, a black rubber mat, and red LEDs. One look, the turntable's, whatever the phone's light or dark
 * setting. The other devices' apps are black front panels; this one is silver, seen from above.
 */
object Panel {
    val Chassis = Color(0xFFCBCDD0)
    val MetalTop = Color(0xFFDCDDDF)
    val MetalBottom = Color(0xFFC0C2C6)

    /** The cabinet's moulding: lighter than the ground it lies on, lit from the top edge. */
    val BodyTop = Color(0xFFE9EAEB)
    val BodyBottom = Color(0xFFD0D2D5)
    val Lit = Color(0xFFFBFBFC)
    val Shade = Color(0xFF85888E)

    /** The printing on the silver, and the same grey lightened for what is out of reach. */
    val Print = Color(0xFF1A1B1E)
    val PrintDim = Color(0xFF55585F)
    val PrintOff = Color(0xFF9A9DA3)
    /** Out of reach on the front face, which is darker than the cabinet's top. */
    val PrintFaint = Color(0xFF83868C)

    /** The upper cabinet: black, with its printing in silver. */
    val Cabinet = Color(0xFF131315)
    val CabinetTop = Color(0xFF232327)
    val CabinetPrint = Color(0xFFDCDEE1)
    val CabinetPrintDim = Color(0xFF858890)
    val Window = Color(0xFF050506)
    val WindowEdge = Color(0xFF3A3B41)

    /** The platter: turned aluminium at the rim, the rubber mat, a record. */
    val Mat = Color(0xFF111113)
    val Vinyl = Color(0xFF09090A)
    val Label = Color(0xFFC9472B)
    val LabelDark = Color(0xFF8E2C18)
    val LabelPrint = Color(0xFFF3E6D2)

    /** The keys: silver caps set in the front face. */
    val Front = Color(0xFFB4B7BB)
    val FrontBottom = Color(0xFFA2A5AA)
    val KeyTop = Color(0xFFF4F5F6)
    val KeyBottom = Color(0xFFD2D4D7)

    val Led = Color(0xFFFF3B2A)
    val LedOff = Color(0xFF5B2A26)
    val Ink = Color(0xFFB3261A)
    val Live = Color(0xFF17A257)
    val Alert = Color(0xFFB3261A)
}

private val Scheme = lightColorScheme(
    primary = Panel.Print,
    onPrimary = Panel.Lit,
    background = Panel.Chassis,
    onBackground = Panel.Print,
    surface = Panel.Chassis,
    onSurface = Panel.Print,
    surfaceContainer = Panel.MetalBottom,
    onSurfaceVariant = Panel.PrintDim,
    error = Panel.Alert,
)

@Composable
fun TurntableTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = Scheme, content = content)
}

/** The printing: small capitals, spaced, in the plain sans of the turntable's lettering. */
fun printStyle(size: TextUnit = 10.sp, color: Color = Panel.Print) = TextStyle(
    color = color,
    fontSize = size,
    fontFamily = FontFamily.SansSerif,
    fontWeight = FontWeight.Normal,
    letterSpacing = size * 0.12f,
)

@Composable
fun Print(text: String, modifier: Modifier = Modifier, size: TextUnit = 10.sp, color: Color = Panel.Print) {
    Text(text.uppercase(), modifier, style = printStyle(size, color), maxLines = 1)
}

/** Running text (notes, errors): not printing, so not in capitals. */
fun body(color: Color = Panel.Print, size: Int = 14) = TextStyle(color = color, fontSize = size.sp)

/** Brushed silver with fine horizontal scratches: the same on every draw, so the ground never shimmers. */
fun Modifier.brushed(): Modifier = drawWithCache {
    val base = Brush.verticalGradient(listOf(Panel.MetalTop, Panel.MetalBottom))
    val random = Random(SCRATCH_SEED)
    val pitch = 1.1f * density
    val scratches = List((size.height / pitch).toInt()) { i -> Triple(i * pitch, random.nextFloat() * 0.06f, random.nextBoolean()) }
    onDrawBehind {
        drawRect(base)
        scratches.forEach { (y, alpha, light) ->
            drawLine((if (light) Color.White else Color.Black).copy(alpha = alpha), Offset(0f, y), Offset(size.width, y), pitch * 0.5f)
        }
    }
}

private const val SCRATCH_SEED = 3

@Composable
fun Faceplate(modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    Box(modifier.brushed()) { content() }
}

/** A plate set into the silver, for a message: a shade darker, its edge lit from below as a recess is. */
@Composable
fun Plate(modifier: Modifier = Modifier, content: @Composable BoxScope.() -> Unit) {
    val shape = RoundedCornerShape(10.dp)
    Box(
        modifier
            .clip(shape)
            .background(Color.Black.copy(alpha = 0.07f))
            .border(1.dp, Brush.verticalGradient(listOf(Panel.Shade.copy(alpha = 0.7f), Panel.Lit)), shape),
        content = content,
    )
}

/** A small LED: glowing when [on], a dark lens when off. */
@Composable
fun Light(on: Boolean, color: Color, modifier: Modifier = Modifier, size: Dp = 5.dp, off: Color = Panel.Shade) {
    Box(
        modifier.size(size * 3).drawBehind {
            val r = size.toPx() / 2
            if (on) drawCircle(Brush.radialGradient(listOf(color.copy(alpha = 0.5f), Color.Transparent), radius = r * 3f), r * 3f)
            drawCircle(Color.Black.copy(alpha = 0.35f), r + 1f)
            drawCircle(if (on) color else off, r)
            if (on) drawCircle(Color.White.copy(alpha = 0.6f), r * 0.35f, center.copy(x = center.x - r * 0.25f, y = center.y - r * 0.25f))
        },
    )
}
