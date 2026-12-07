package com.alemser.kx393.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * The symbols silk-screened over the deck's keys, in thin outline: the KX-393 prints them on a strip above each pair
 * of keys (□ ▷, ◁ INTRO SCAN ▷, ◁◁ ▷▷).
 */
enum class Symbol(val label: String) {
    STOP("Stop"), PLAY("Play"), BACK("Back"), FORWARD("Forward"), REWIND("Rewind"), FAST_FORWARD("Fast forward"),
    PREVIOUS("Search back"), NEXT("Search forward"),
}

/**
 * One of the deck's keys: wide, flat and black, as the KX-393's transport keys are, with its symbol or words above
 * it. [wordColour] prints the words in another colour (REC/PAUSE is red on the deck). [marked] lights the small lamp
 * under it: the key going out now.
 */
@Composable
fun DeckKey(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    symbol: Symbol? = null,
    words: String? = null,
    enabled: Boolean = true,
    height: Dp = 42.dp,
    wordColour: Color = Panel.Print,
    marked: Boolean = false,
) {
    val source = remember { MutableInteractionSource() }
    val pressed by source.collectIsPressedAsState()
    val ink = if (enabled) Panel.Print else Panel.PrintOff
    Column(modifier, horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(7.dp)) {
        Box(Modifier.height(13.dp), contentAlignment = Alignment.Center) {
            when {
                symbol != null -> Canvas(Modifier.size(width = if (symbol in WIDE) 22.dp else 12.dp, height = 10.dp)) { drawSymbol(symbol, ink) }
                words != null -> Print(words, size = 9.sp, color = if (enabled) wordColour else Panel.PrintOff)
            }
        }
        Box(
            Modifier
                .fillMaxWidth()
                .height(height)
                .clip(RoundedCornerShape(2.dp))
                .clickable(source, indication = null, enabled = enabled, role = Role.Button, onClickLabel = symbol?.label ?: words, onClick = onClick)
                .drawBehind { drawKey(pressed) },
        )
        Light(on = marked, color = Panel.Amber, size = 3.dp)
    }
}

private val WIDE = setOf(Symbol.REWIND, Symbol.FAST_FORWARD, Symbol.PREVIOUS, Symbol.NEXT)

/** The key's body: the slot it sits in, then the plastic with a bright top lip, pushed in when pressed. */
private fun DrawScope.drawKey(pressed: Boolean) {
    val r = CornerRadius(2.dp.toPx())
    drawRoundRect(Color.Black, cornerRadius = r)
    val inset = 1.5.dp.toPx()
    val top = inset + if (pressed) 1.5.dp.toPx() else 0f
    drawRoundRect(
        Brush.verticalGradient(if (pressed) listOf(Color(0xFF0D0D0F), Panel.Key) else listOf(Color(0xFF45464B), Panel.Key, Color(0xFF0C0C0E))),
        topLeft = Offset(inset, top),
        size = Size(size.width - 2 * inset, size.height - inset - top),
        cornerRadius = r,
    )
    // The lip: a thin bright line along the key's top edge, as the light catches it.
    if (!pressed) drawLine(Color.White.copy(alpha = 0.12f), Offset(inset * 2, top + 0.5f), Offset(size.width - inset * 2, top + 0.5f), 1f)
}

/** Draws [symbol] filling the canvas, in thin outline. */
fun DrawScope.drawSymbol(symbol: Symbol, color: Color) {
    val w = size.width
    val h = size.height
    val line = Stroke(width = 1.1.dp.toPx())
    fun triangle(left: Float, width: Float, right: Boolean) {
        val p = Path().apply {
            if (right) { moveTo(left, 0f); lineTo(left + width, h / 2); lineTo(left, h) } else { moveTo(left + width, 0f); lineTo(left, h / 2); lineTo(left + width, h) }
            close()
        }
        drawPath(p, color, style = line)
    }
    val t = h * 0.8f
    when (symbol) {
        Symbol.STOP -> drawRect(color, Offset(w * 0.05f, h * 0.05f), Size(w * 0.9f, h * 0.9f), style = line)
        Symbol.PLAY, Symbol.FORWARD -> triangle(w * 0.15f, w * 0.7f, true)
        Symbol.BACK -> triangle(w * 0.15f, w * 0.7f, false)
        Symbol.REWIND -> { triangle(w / 2 - t, t, false); triangle(w / 2 - t * 0.05f, t, false) }
        Symbol.FAST_FORWARD -> { triangle(w / 2 - t * 0.95f, t, true); triangle(w / 2, t, true) }
        Symbol.PREVIOUS -> {
            drawLine(color, Offset(w / 2 - t * 1.1f, 0f), Offset(w / 2 - t * 1.1f, h), line.width)
            triangle(w / 2 - t, t, false); triangle(w / 2 - t * 0.05f, t, false)
        }
        Symbol.NEXT -> {
            triangle(w / 2 - t * 0.95f, t, true); triangle(w / 2, t, true)
            drawLine(color, Offset(w / 2 + t * 1.05f, 0f), Offset(w / 2 + t * 1.05f, h), line.width)
        }
    }
}
