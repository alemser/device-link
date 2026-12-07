package com.alemser.cds300.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.draw.drawWithContent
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
 * The CD-S300's own colours, from its black front panel: brushed aluminium with a faint blue cast, thin white
 * silk-screen, the display's cool white behind black glass, and the amber light over the power key. One look, the
 * player's, whatever the phone's light or dark setting.
 */
object Deck {
    val Chassis = Color(0xFF0B0B0D)
    val MetalTop = Color(0xFF212226)
    val MetalBottom = Color(0xFF121316)
    val Glass = Color(0xFF040506)
    val GlassEdge = Color(0xFF2A2B30)

    /** The silk-screen, and the same white dimmed for what is out of reach. */
    val Print = Color(0xFFE6E7EA)
    val PrintDim = Color(0xFF7E8086)
    val PrintOff = Color(0xFF44464C)

    /** The display: its lit dots (the bridge's own `ink`, devices/cds300/firmware/device.py), and the unlit ones. */
    val Ink = Color(0xFFE9F1FF)
    val InkUnlit = Color(0xFF1E2532)

    /** The keys: matt black plastic, a lighter top edge. */
    val Key = Color(0xFF17181B)
    val KeyEdge = Color(0xFF3A3B40)
    val Slot = Color(0xFF030304)

    val Amber = Color(0xFFFFB02E)
    val Live = Color(0xFF6CF2A0)
    val Alert = Color(0xFFFF453A)
}

private val Scheme = darkColorScheme(
    primary = Deck.Print,
    onPrimary = Deck.Chassis,
    background = Deck.Chassis,
    onBackground = Deck.Print,
    surface = Deck.Chassis,
    onSurface = Deck.Print,
    surfaceContainer = Deck.MetalBottom,
    onSurfaceVariant = Deck.PrintDim,
    error = Deck.Alert,
)

@Composable
fun DeckTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = Scheme, content = content)
}

/** The panel's printing: small capitals, spaced, in the thin sans the player uses. */
fun printStyle(size: TextUnit = 10.sp, color: Color = Deck.Print) = TextStyle(
    color = color,
    fontSize = size,
    fontFamily = FontFamily.SansSerif,
    fontWeight = FontWeight.Normal,
    letterSpacing = size * 0.12f,
)

@Composable
fun Print(text: String, modifier: Modifier = Modifier, size: TextUnit = 10.sp, color: Color = Deck.Print) {
    Text(text.uppercase(), modifier, style = printStyle(size, color), maxLines = 1)
}

/** Running text on the panel (notes, errors): not printing, so not in capitals. */
fun body(color: Color = Deck.Print, size: Int = 14) = TextStyle(color = color, fontSize = size.sp)

/** Brushed aluminium with fine horizontal scratches: the same on every draw, so the panel never shimmers. */
fun Modifier.brushed(): Modifier = drawWithCache {
    val base = Brush.verticalGradient(listOf(Deck.MetalTop, Deck.MetalBottom))
    val random = Random(SCRATCH_SEED)
    val pitch = 1.1f * density
    val scratches = List((size.height / pitch).toInt()) { i -> Triple(i * pitch, random.nextFloat() * 0.05f, random.nextBoolean()) }
    onDrawBehind {
        drawRect(base)
        scratches.forEach { (y, alpha, light) ->
            drawLine((if (light) Color.White else Color.Black).copy(alpha = alpha), Offset(0f, y), Offset(size.width, y), pitch * 0.5f)
        }
    }
}

private const val SCRATCH_SEED = 300

@Composable
fun Faceplate(modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    Box(modifier.brushed()) { content() }
}

/** The display's window: black glass in a thin bevel, the room's light across one corner. */
@Composable
fun Glass(modifier: Modifier = Modifier, corner: Dp = 6.dp, content: @Composable BoxScope.() -> Unit) {
    val shape = RoundedCornerShape(corner)
    Box(
        modifier
            .clip(shape)
            .background(Deck.Glass)
            .border(1.dp, Brush.verticalGradient(listOf(Color(0xFF050506), Deck.GlassEdge)), shape)
            .drawWithContent {
                drawContent()
                drawRect(Brush.linearGradient(listOf(Color.White.copy(alpha = 0.05f), Color.Transparent),
                    Offset.Zero, Offset(size.width * 0.5f, size.height)))
            },
        content = content,
    )
}

/** A small panel light: glowing when [on], a dark lens when off. */
@Composable
fun Light(on: Boolean, color: Color, modifier: Modifier = Modifier, size: Dp = 5.dp) {
    Box(
        modifier.size(size * 3).drawBehind {
            val r = size.toPx() / 2
            if (on) drawCircle(Brush.radialGradient(listOf(color.copy(alpha = 0.55f), Color.Transparent), radius = r * 3f), r * 3f)
            drawCircle(if (on) color else Color(0xFF26272B), r)
        },
    )
}
