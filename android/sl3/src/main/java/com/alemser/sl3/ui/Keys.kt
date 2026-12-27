package com.alemser.sl3.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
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
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * The cabinet's front edge, turned up to face the owner: a strip in the shade of the cabinet above it, the power
 * switch at its left and the keys at its right, in the SL-3's order.
 */
@Composable
fun FrontFace(modifier: Modifier = Modifier, content: @Composable RowScope.() -> Unit) {
    Row(
        modifier
            .drawBehind {
                val r = CornerRadius(6.dp.toPx())
                for (i in 1..3) drawRoundRect(Color.Black.copy(alpha = 0.05f), Offset(0f, i * 1.5.dp.toPx()), size, r)
                drawRoundRect(Brush.verticalGradient(listOf(Panel.Front, Panel.FrontBottom)), cornerRadius = r)
                drawRoundRect(Brush.verticalGradient(listOf(Panel.Lit.copy(alpha = 0.8f), Panel.Shade.copy(alpha = 0.6f))), cornerRadius = r, style = Stroke(1.dp.toPx()))
            }
            .padding(horizontal = 12.dp, vertical = 14.dp),
        verticalAlignment = Alignment.Bottom,
        content = content,
    )
}

/**
 * One of the turntable's keys: a flat silver cap with its word printed above it. [held] draws it pushed in: the key
 * going out now. [led] is the lamp under it, for the one key that has one (repeat); null leaves the place empty.
 */
@Composable
fun CapKey(
    onClick: () -> Unit,
    words: String,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    held: Boolean = false,
    led: Boolean? = null,
    height: Dp = 60.dp,
) {
    val source = remember { MutableInteractionSource() }
    val pressed by source.collectIsPressedAsState()
    Column(modifier, horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Print(words, size = 8.5.sp, color = if (enabled) Panel.Print else Panel.PrintFaint)
        Box(
            Modifier
                .fillMaxWidth()
                .height(height)
                .clip(RoundedCornerShape(3.dp))
                .clickable(source, indication = null, enabled = enabled, role = Role.Button, onClickLabel = words.trim('◁', '▷', ' '), onClick = onClick)
                .drawBehind { drawCap(pressed || held) },
        )
        if (led != null) Light(on = led, color = Panel.Led, size = 4.dp, off = Panel.LedOff) else Spacer(Modifier.size(12.dp))
    }
}

/**
 * The turntable's speed selector: auto, 33 or 45, the one in force ([select]) printed dark. It works while the selector on
 * the turntable itself stands at auto; otherwise the bridge says so.
 */
@Composable
fun SpeedSelector(select: String?, reach: (String) -> Boolean, onKey: (String) -> Unit) {
    Row(Modifier.fillMaxWidth().padding(top = 10.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Print("Speed", Modifier.weight(1f), size = 9.sp, color = Panel.PrintDim)
        listOf("auto" to "Auto", "33" to "33⅓", "45" to "45").forEach { (value, words) ->
            Chip(words, enabled = reach("speed_$value"), strong = select == value) { onKey("speed_$value") }
        }
    }
}

/**
 * The power switch, which the app can only look at. Drawn pushed in with its lamp lit while the turntable is on.
 */
@Composable
fun PowerSwitch(on: Boolean, modifier: Modifier = Modifier) {
    Column(modifier, horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Print("power", size = 8.5.sp, color = Panel.PrintDim)
        Box(Modifier.width(34.dp).height(60.dp).drawBehind { drawCap(on) })
        Light(on = on, color = Panel.Led, size = 4.dp, off = Panel.LedOff)
    }
}

/** The cap in its slot: lit along its top edge, sunk a little and in shade when [down]. */
private fun DrawScope.drawCap(down: Boolean) {
    val r = CornerRadius(3.dp.toPx())
    drawRoundRect(Color(0xFF63666C), cornerRadius = r)
    val inset = 1.dp.toPx()
    val top = inset + if (down) 2.dp.toPx() else 0f
    val cap = Size(size.width - 2 * inset, size.height - inset - top)
    drawRoundRect(
        Brush.verticalGradient(if (down) listOf(Color(0xFFB2B5B9), Color(0xFFC9CBCE)) else listOf(Panel.KeyTop, Color(0xFFE2E3E5), Panel.KeyBottom), top, size.height),
        topLeft = Offset(inset, top), size = cap, cornerRadius = r,
    )
    if (down) {
        drawRoundRect(Brush.verticalGradient(listOf(Color.Black.copy(alpha = 0.22f), Color.Transparent), top, top + 7.dp.toPx()), Offset(inset, top), cap, r)
    } else {
        drawLine(Color.White, Offset(inset * 3f, top + 1f), Offset(size.width - inset * 3f, top + 1f), 1.dp.toPx())
        drawLine(Color.Black.copy(alpha = 0.14f), Offset(inset * 3f, size.height - inset - 1f), Offset(size.width - inset * 3f, size.height - inset - 1f), 1.dp.toPx())
    }
}
