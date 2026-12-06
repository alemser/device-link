package com.alemser.mr780.ui

import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.SelectOption
import com.alemser.mr780.amp.Amp
import com.alemser.mr780.amp.AmpState
import com.alemser.mr780.amp.Remote
import com.alemser.mr780.amp.byFamily

/**
 * The amp's inputs, by family. The one the amp is on is lit; touching another sends the amp there, which takes a
 * few seconds (the bridge steps the amp's cycle one input at a time), and that one pulses until the amp arrives.
 */
@Composable
fun InputsScreen(amp: Amp, state: AmpState?, feed: Feed, remote: Remote, modifier: Modifier = Modifier) {
    val enabled = feed is Feed.Live && state?.standby != true && remote.pressing == null
    Column(
        modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 18.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Text("SOURCE", style = TextStyle(color = Panel.Print, fontSize = 19.sp, fontWeight = FontWeight.SemiBold, letterSpacing = 3.sp))
        Print(
            when {
                feed !is Feed.Live -> "Not connected"
                state?.standby == true -> "The amp is in standby"
                else -> "${amp.inputs.size} inputs"
            },
            color = Panel.PrintDim,
        )
        byFamily(amp.inputs).forEach { (family, options) ->
            Spacer(Modifier.height(8.dp))
            Print(family, color = Panel.PrintDim)
            options.chunked(COLUMNS).forEach { row ->
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    row.forEach { option ->
                        InputTile(option, current = option.id == state?.inputId && state.on, going = remote.pressing == option.key,
                            enabled = enabled, onClick = { remote.press(option.key) }, modifier = Modifier.weight(1f))
                    }
                    repeat(COLUMNS - row.size) { Spacer(Modifier.weight(1f)) }
                }
            }
        }
        remote.error?.let { Text(it, style = TextStyle(color = Panel.Alert, fontSize = 13.sp)) }
    }
}

@Composable
private fun InputTile(option: SelectOption, current: Boolean, going: Boolean, enabled: Boolean, onClick: () -> Unit, modifier: Modifier) {
    val pulse by rememberInfiniteTransition(label = "going").animateFloat(
        0.35f, 1f, infiniteRepeatable(tween(PULSE_MS), RepeatMode.Reverse), label = "pulse",
    )
    Glass(modifier.height(58.dp).clickable(enabled = enabled && !current, onClickLabel = "Select", onClick = onClick)) {
        Row(Modifier.align(Alignment.CenterStart).padding(horizontal = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Light(
                on = current || going,
                color = if (going) Panel.Amber else Panel.Ink,
                modifier = Modifier.graphicsLayer { alpha = if (going) pulse else 1f },
            )
            Text(
                option.name,
                Modifier.padding(start = 6.dp),
                style = TextStyle(
                    color = when {
                        current -> Panel.Ink
                        going -> Panel.Amber
                        enabled -> Panel.Print
                        else -> Panel.PrintOff
                    },
                    fontSize = 15.sp, fontWeight = if (current) FontWeight.SemiBold else FontWeight.Medium, letterSpacing = 1.6.sp,
                ),
                maxLines = 1,
            )
        }
    }
}

private const val COLUMNS = 2
private const val PULSE_MS = 600

