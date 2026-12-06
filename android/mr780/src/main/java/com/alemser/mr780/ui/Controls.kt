package com.alemser.mr780.ui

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
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * One of the panel's round black buttons, with its printing above it as on the amp. [lit] adds the small light under
 * it: null for a button that has none, false for one that is off. A button out of reach ([enabled] false) is still
 * drawn, its printing faded.
 */
@Composable
fun PanelButton(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    lit: Boolean? = null,
    light: Color = Panel.Ink,
    glyph: String? = null,
    size: Dp = 46.dp,
) {
    val source = remember { MutableInteractionSource() }
    val pressed by source.collectIsPressedAsState()
    Column(modifier, horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(7.dp)) {
        if (label.isNotEmpty()) Print(label, color = if (enabled) Panel.Print else Panel.PrintOff)
        Box(
            Modifier
                .size(size)
                .clip(CircleShape)
                .clickable(source, indication = null, enabled = enabled, role = Role.Button, onClickLabel = label, onClick = onClick)
                .drawBehind {
                    val r = this.size.minDimension / 2
                    // The bright bezel the button sits in, then the button's own domed black.
                    drawCircle(Brush.verticalGradient(listOf(Color(0xFF5A5A60), Color(0xFF151516))), r)
                    drawCircle(
                        Brush.radialGradient(
                            if (pressed) listOf(Color(0xFF0A0A0B), Color(0xFF161618)) else listOf(Color(0xFF2E2E32), Color(0xFF09090A)),
                            center + Offset(0f, if (pressed) 0f else -r * 0.35f), r * 1.25f,
                        ),
                        r * 0.86f,
                    )
                    drawCircle(Color.Black.copy(alpha = 0.6f), r * 0.86f, style = Stroke(r * 0.05f))
                },
            contentAlignment = Alignment.Center,
        ) {
            if (glyph != null) {
                Text(glyph, style = TextStyle(color = if (enabled) Panel.Print else Panel.PrintOff, fontSize = 15.sp,
                    fontWeight = FontWeight.Medium))
            }
        }
        if (lit != null) Light(on = lit && enabled, color = light)
    }
}

/** A small panel light: glowing when [on], a dark lens when off. */
@Composable
fun Light(on: Boolean, color: Color, modifier: Modifier = Modifier, size: Dp = 6.dp) {
    Box(
        modifier.size(size * 3).drawBehind {
            val r = size.toPx() / 2
            if (on) drawCircle(Brush.radialGradient(listOf(color.copy(alpha = 0.55f), Color.Transparent), radius = r * 3f), r * 3f)
            drawCircle(if (on) color else Color(0xFF232326), r)
        },
    )
}

/**
 * The strip of black glass on the amp's front: bevelled edge, and the room's light falling across its top corner.
 * The display, the valves and what sits with them go inside.
 */
@Composable
fun Glass(modifier: Modifier = Modifier, content: @Composable BoxScope.() -> Unit) {
    val shape = RoundedCornerShape(14.dp)
    Box(
        modifier
            .clip(shape)
            .background(Panel.Glass)
            .border(1.dp, Brush.verticalGradient(listOf(Panel.GlassEdge, Color(0xFF121214))), shape)
            .drawWithContent {
                drawContent()
                drawRect(Brush.linearGradient(
                    listOf(Color.White.copy(alpha = 0.055f), Color.Transparent),
                    Offset.Zero, Offset(size.width * 0.55f, size.height * 0.9f),
                ))
            },
        content = content,
    )
}
