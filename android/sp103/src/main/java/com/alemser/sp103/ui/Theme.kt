package com.alemser.sp103.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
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
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * The SP103's own colours: its front as its owner painted it, satin black, with the parts the paint left as they
 * were: the turned aluminium of the knob and the buttons, the yellow-green of the display's backlight and of the
 * small light by Power. The app has one look, the amp's; it doesn't follow the phone's light or dark setting.
 */
object Panel {
    val Chassis = Color(0xFF0C0C0D)
    val SatinTop = Color(0xFF202022)
    val SatinBottom = Color(0xFF121213)

    /** A window cut into the panel: what the display and the small readouts sit in. */
    val Glass = Color(0xFF060607)
    val GlassEdge = Color(0xFF2E2E31)

    /** The printing on the panel, and the same white dimmed for what is out of reach. */
    val Print = Color(0xFFDADADC)
    val PrintDim = Color(0xFF7C7C80)
    val PrintOff = Color(0xFF47474B)

    /** The display: its backlight lit and off, and its dark dots (devices/sp103/firmware/device.py, `glass`, `ink`). */
    val Lcd = Color(0xFFA9C94A)
    val LcdDark = Color(0xFF2B3316)
    val LcdInk = Color(0xFF1B2410)

    /** Anything in the app that is lit: the backlight's green, a little brighter so it reads on black. */
    val Lit = Color(0xFFC3E35A)

    /** The bare aluminium: its highlight, its body and its shade, and what is engraved on it. */
    val SilverHigh = Color(0xFFF1F1F3)
    val Silver = Color(0xFFBDBEC2)
    val SilverLow = Color(0xFF77787D)
    val Engraved = Color(0xFF1D1D20)

    val PowerLight = Color(0xFFB4F23A)
    val Amber = Color(0xFFFFB347)
    val Alert = Color(0xFFFF453A)
}

private val Scheme = darkColorScheme(
    primary = Panel.Print,
    onPrimary = Panel.Chassis,
    secondary = Panel.Lit,
    background = Panel.Chassis,
    onBackground = Panel.Print,
    surface = Panel.Chassis,
    onSurface = Panel.Print,
    surfaceContainer = Panel.SatinBottom,
    onSurfaceVariant = Panel.PrintDim,
    error = Panel.Alert,
)

@Composable
fun Sp103Theme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = Scheme, content = content)
}

/** The panel's printing: small capitals, widely spaced, as silk-screened over each button. */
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

fun body(colour: Color, size: Int = 14) = TextStyle(color = colour, fontSize = size.sp, letterSpacing = 0.3.sp)

/** A screen's title, as the panel prints its model name. */
@Composable
fun Title(text: String) {
    Text(text.uppercase(), style = TextStyle(color = Panel.Print, fontSize = 19.sp, fontWeight = FontWeight.SemiBold, letterSpacing = 3.sp))
}

@Composable
fun Section(text: String) {
    Spacer(Modifier.height(4.dp))
    Print(text, color = Panel.PrintDim)
}

/**
 * Satin black paint: no grain and no hard reflection, only the room's light spread wide and soft across it, brighter
 * towards the top where a lamp would be.
 */
fun Modifier.satin(): Modifier = drawWithCache {
    val base = Brush.verticalGradient(listOf(Panel.SatinTop, Panel.SatinBottom))
    val sheen = Brush.linearGradient(
        0f to Color.Transparent, 0.45f to Color.White.copy(alpha = SHEEN), 0.9f to Color.Transparent,
        start = Offset(0f, 0f), end = Offset(size.width, size.height * 0.55f),
    )
    onDrawBehind {
        drawRect(base)
        drawRect(sheen)
    }
}

/** Chosen by eye: satin shows a sheen, never a reflection. */
private const val SHEEN = 0.045f

/** Lays [content] on the painted panel. */
@Composable
fun Faceplate(modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    Box(modifier.satin()) { content() }
}
