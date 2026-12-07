package com.alemser.cds300.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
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
import androidx.compose.ui.graphics.drawscope.DrawStyle
import androidx.compose.ui.graphics.drawscope.Fill
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** The symbols silk-screened over the player's keys, in the panel's thin outline style. */
enum class Symbol(val label: String) {
    PREVIOUS("Previous"), NEXT("Next"), PLAY("Play"), PAUSE("Pause"), STOP("Stop"), EJECT("Open or close the tray"),
}

/**
 * One of the player's keys: a matt black rectangle with a lighter top edge, its symbol or word printed above it, as
 * on the panel. [tall] keys are the play, pause and stop ones. [onLong] is a second action on a long touch (the
 * ⏮/⏪ key's search). [marked] adds a small light over the key (the one going out now).
 */
@OptIn(ExperimentalFoundationApi::class)
@Composable
fun DeckKey(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    symbol: Symbol? = null,
    word: String? = null,
    enabled: Boolean = true,
    tall: Boolean = false,
    onLong: (() -> Unit)? = null,
    width: Dp = 46.dp,
    marked: Boolean = false,
) {
    val source = remember { MutableInteractionSource() }
    val pressed by source.collectIsPressedAsState()
    val ink = if (enabled) Deck.Print else Deck.PrintOff
    Column(modifier, horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Box(Modifier.height(14.dp), contentAlignment = Alignment.Center) {
            when {
                symbol != null -> Canvas(Modifier.size(width = if (symbol == Symbol.PREVIOUS || symbol == Symbol.NEXT) 44.dp else 16.dp, height = 10.dp)) {
                    drawSymbol(symbol, ink)
                }
                word != null -> Print(word, size = 9.sp, color = ink)
            }
        }
        val shape = RoundedCornerShape(3.dp)
        Box(
            Modifier
                .width(width)
                .height(if (tall) 66.dp else 40.dp)
                .clip(shape)
                .combinedClickable(
                    interactionSource = source, indication = null, enabled = enabled, role = Role.Button,
                    onClickLabel = symbol?.label ?: word, onLongClick = onLong, onClick = onClick,
                )
                .drawBehind { drawKey(pressed) },
        )
        Light(on = marked, color = Deck.Amber, size = 4.dp)
    }
}

/** The key's body: the recess it sits in, then the plastic, lit from above, darker when pressed in. */
private fun DrawScope.drawKey(pressed: Boolean) {
    val r = CornerRadius(3.dp.toPx())
    drawRoundRect(Color.Black, cornerRadius = r)
    val inset = 1.5.dp.toPx()
    drawRoundRect(
        Brush.verticalGradient(
            if (pressed) listOf(Color(0xFF0C0C0E), Deck.Key) else listOf(Deck.KeyEdge, Deck.Key, Color(0xFF0E0E10)),
        ),
        topLeft = Offset(inset, inset + if (pressed) 1.dp.toPx() else 0f),
        size = Size(size.width - 2 * inset, size.height - 2 * inset),
        cornerRadius = r,
    )
}

/** Draws [symbol] filling the canvas, in thin outline as the panel prints it (the eject one filled, as on its key). */
fun DrawScope.drawSymbol(symbol: Symbol, color: Color) {
    val w = size.width
    val h = size.height
    val line = Stroke(width = 1.1.dp.toPx())
    fun triangle(left: Float, width: Float, pointsRight: Boolean, style: DrawStyle = line) {
        val p = Path().apply {
            if (pointsRight) {
                moveTo(left, 0f); lineTo(left + width, h / 2); lineTo(left, h); close()
            } else {
                moveTo(left + width, 0f); lineTo(left, h / 2); lineTo(left + width, h); close()
            }
        }
        drawPath(p, color, style = style)
    }
    when (symbol) {
        Symbol.PLAY -> triangle(w * 0.15f, w * 0.7f, true)
        Symbol.PAUSE -> {
            drawRect(color, Offset(w * 0.15f, 0f), Size(w * 0.25f, h), style = line)
            drawRect(color, Offset(w * 0.6f, 0f), Size(w * 0.25f, h), style = line)
        }
        Symbol.STOP -> drawRect(color, Offset(w * 0.05f, h * 0.05f), Size(w * 0.9f, h * 0.9f), style = line)
        Symbol.EJECT -> {
            val p = Path().apply { moveTo(w * 0.5f, 0f); lineTo(w, h * 0.62f); lineTo(0f, h * 0.62f); close() }
            drawPath(p, color, style = Fill)
            drawRect(color, Offset(0f, h * 0.8f), Size(w, h * 0.2f))
        }
        Symbol.PREVIOUS -> skipAndSearch(color, line.width)
        // The same, mirrored (▷▷/▷▷|), but for the slash, which leans the same way on both keys.
        Symbol.NEXT -> {
            scale(-1f, 1f) { skipAndSearch(color, line.width, slash = false) }
            slash(color, line.width)
        }
    }
}


/** ⏮/⏪: a bar and two triangles, a slash, two triangles: skip and search on one key, as the panel prints it. */
private fun DrawScope.skipAndSearch(color: Color, stroke: Float, slash: Boolean = true) {
    val h = size.height
    val t = h * 0.8f
    val line = Stroke(width = stroke)
    fun left(at: Float) = drawPath(Path().apply { moveTo(at + t, 0f); lineTo(at, h / 2); lineTo(at + t, h); close() }, color, style = line)
    val half = size.width / 2
    drawLine(color, Offset(stroke / 2, 0f), Offset(stroke / 2, h), stroke)
    left(stroke * 2); left(stroke * 2 + t * 0.9f)
    if (slash) slash(color, stroke)
    left(half + h * 0.45f); left(half + h * 0.45f + t * 0.9f)
}
private fun DrawScope.slash(color: Color, stroke: Float) {
    val h = size.height
    drawLine(color, Offset(size.width / 2 + h * 0.25f, 0f), Offset(size.width / 2 - h * 0.25f, h), stroke)
}
