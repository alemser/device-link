package com.alemser.sp103.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * One of the panel's round aluminium buttons, with its printing above it as on the amp. [lit] adds a small light
 * under it: null for a button that has none, false for one that is off. A button out of reach ([enabled] false) is
 * still drawn, duller, its printing faded: nothing on the panel ever disappears.
 */
@Composable
fun PanelButton(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    lit: Boolean? = null,
    light: Color = Panel.Lit,
    glyph: String? = null,
    size: Dp = 46.dp,
    printSize: TextUnit = 10.sp,
) {
    val source = remember { MutableInteractionSource() }
    val pressed by source.collectIsPressedAsState()
    Column(modifier, horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(7.dp)) {
        if (label.isNotEmpty()) Print(label, size = printSize, color = if (enabled) Panel.Print else Panel.PrintOff)
        Box(
            Modifier
                .size(size)
                .clip(CircleShape)
                .clickable(source, indication = null, enabled = enabled, role = Role.Button, onClickLabel = label.ifEmpty { glyph }, onClick = onClick)
                .drawBehind {
                    val r = this.size.minDimension / 2
                    val strength = if (enabled) 1f else DULL
                    // The dark recess the button sits in, then the button's own domed aluminium, lit from above.
                    drawCircle(Brush.verticalGradient(listOf(Color(0xFF050506), Color(0xFF3A3A3E))), r)
                    drawCircle(
                        Brush.radialGradient(
                            if (pressed) listOf(Panel.Silver, Panel.SilverLow) else listOf(Panel.SilverHigh, Panel.Silver, Panel.SilverLow),
                            center + Offset(0f, if (pressed) 0f else -r * 0.45f), r * 1.35f,
                        ),
                        r * 0.86f, alpha = strength,
                    )
                    drawCircle(Color.Black.copy(alpha = 0.35f), r * 0.86f, style = Stroke(r * 0.04f))
                },
            contentAlignment = Alignment.Center,
        ) {
            if (glyph != null) {
                Text(glyph, style = TextStyle(color = Panel.Engraved.copy(alpha = if (enabled) 1f else 0.7f), fontSize = 16.sp,
                    fontWeight = FontWeight.SemiBold))
            }
        }
        if (lit != null) Light(on = lit, color = light)
    }
}

/** How much of its shine a button out of reach keeps. Chosen: clearly duller, still plainly a button. */
private const val DULL = 0.38f

/** A small panel light: glowing when [on], a dark lens when off. */
@Composable
fun Light(on: Boolean, color: Color, modifier: Modifier = Modifier, size: Dp = 6.dp) {
    Box(
        modifier.size(size * 3).drawBehind {
            val r = size.toPx() / 2
            if (on) drawCircle(Brush.radialGradient(listOf(color.copy(alpha = 0.55f), Color.Transparent), radius = r * 3f), r * 3f)
            drawCircle(if (on) color else Color(0xFF29292C), r)
        },
    )
}

/**
 * A window cut into the panel: black, with a bevelled edge that catches the light along its bottom. The readouts and
 * the lists sit in these.
 */
@Composable
fun Glass(modifier: Modifier = Modifier, content: @Composable BoxScope.() -> Unit) {
    val shape = RoundedCornerShape(12.dp)
    Box(
        modifier
            .clip(shape)
            .background(Panel.Glass)
            .border(1.dp, Brush.verticalGradient(listOf(Color(0xFF0A0A0B), Panel.GlassEdge)), shape),
        content = content,
    )
}
