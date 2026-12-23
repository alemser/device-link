package com.alemser.mr780.ui

import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.FoundBridge
import com.alemser.amplink.core.OnPlay
import com.alemser.amplink.core.SelectOption
import com.alemser.mr780.amp.Amp
import com.alemser.mr780.amp.AmpState
import com.alemser.mr780.amp.Owner
import com.alemser.mr780.amp.Remote
import com.alemser.mr780.amp.byFamily
import com.alemser.mr780.amp.hiddenNow
import com.alemser.mr780.amp.nameFor
import com.alemser.mr780.amp.suggestions

/**
 * The amp's inputs, by family, each under the owner's name for it and with the device that plays into it. The one
 * the amp is on is lit; touching another sends the amp there, which takes a few seconds (the bridge steps the amp's
 * cycle one input at a time), and that one pulses until the amp arrives. A long touch opens the input: its name, as
 * the display will show it, and the device on the network that plays into it. Devices found on the network and not
 * linked yet are offered at the top, each with the input it most likely belongs to. One that is not wanted there
 * is hidden ([hidden], the devices' names, kept on the phone; [onHidden] changes it): it stays in every input's own
 * list, and a line under the offers brings the hidden ones back.
 */
@Composable
fun InputsScreen(
    amp: Amp,
    state: AmpState?,
    feed: Feed,
    remote: Remote,
    owner: Owner,
    neighbours: List<FoundBridge>,
    modifier: Modifier = Modifier,
    hidden: Set<String> = emptySet(),
    onHidden: (Set<String>) -> Unit = {},
) {
    val enabled = feed is Feed.Live && state?.standby != true && remote.pressing == null
    var editing by remember { mutableStateOf<SelectOption?>(null) }
    val settings = owner.settings
    Column(
        modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 18.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Title("Source")
        Print(
            when {
                feed !is Feed.Live -> "Not connected"
                state?.standby == true -> "The amp is in standby"
                settings != null -> "Touch to listen · hold to name and link"
                else -> "${amp.inputs.size} inputs"
            },
            color = Panel.PrintDim,
        )

        if (settings != null) {
            val offers = suggestions(neighbours, settings, amp.inputs.map { it.id }.toSet(), hidden)
            val away = hiddenNow(neighbours, settings, hidden)
            if (offers.isNotEmpty() || away.isNotEmpty()) {
                Spacer(Modifier.height(8.dp))
                Print("On the network", color = Panel.PrintDim)
            }
            offers.forEach { (device, input) ->
                val option = amp.inputs.first { it.id == input }
                Suggestion(device, owner.nameOf(input, option.name), enabled = !owner.saving,
                    onHide = { onHidden(hidden + device.name) }) {
                    owner.input(input, settings.inputs[input] ?: nameFor(device), device.name)
                }
            }
            if (away.isNotEmpty()) HiddenLine(away.size) { onHidden(hidden - away.map { it.name }.toSet()) }
        }

        byFamily(amp.inputs).forEach { (family, options) ->
            Spacer(Modifier.height(8.dp))
            Print(family, color = Panel.PrintDim)
            options.chunked(COLUMNS).forEach { row ->
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    row.forEach { option ->
                        val link = settings?.links?.get(option.id)
                        val name = owner.nameOf(option.id, option.name)
                        InputTile(
                            name = name,
                            // The device's name, or only that it is there when the input is named after it.
                            linked = link?.let { l ->
                                val title = neighbours.firstOrNull { it.name == l }?.title ?: l
                                if (title == name) "linked" else title
                            },
                            online = link != null && neighbours.any { it.name == link },
                            current = option.id == state?.inputId && state.on,
                            going = remote.pressing == option.key,
                            enabled = enabled,
                            onClick = { remote.press(option.key) },
                            onHold = if (settings != null) ({ editing = option }) else null,
                            modifier = Modifier.weight(1f),
                        )
                    }
                    repeat(COLUMNS - row.size) { Spacer(Modifier.weight(1f)) }
                }
            }
        }
        (remote.error ?: owner.error)?.let { Text(it, style = TextStyle(color = Panel.Alert, fontSize = 13.sp)) }
        if (settings != null && settings.links.isNotEmpty()) OnPlaySwitches(settings.onPlay, enabled = !owner.saving, owner::onPlay)
    }

    editing?.let { option ->
        InputEditor(option, owner, neighbours, onClose = { editing = null })
    }
}

/**
 * What a linked device starting to play does to the amp (devices/mr780/firmware/wake.py): kept on the amp's bridge, so
 * it holds for a play on the device's own panel, from its app or from anywhere else. Only shown with a device linked.
 */
@Composable
private fun OnPlaySwitches(onPlay: OnPlay, enabled: Boolean, change: (Boolean, Boolean) -> Unit) {
    Spacer(Modifier.height(14.dp))
    Print("When a linked device plays", color = Panel.PrintDim)
    Glass(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(start = 14.dp, end = 10.dp, top = 6.dp, bottom = 10.dp)) {
            OnPlaySwitch(
                "Turn the amp on",
                "From standby. The device waits for the valves to warm up, about 30 s, then starts.",
                onPlay.power, enabled,
            ) { change(it, onPlay.input) }
            OnPlaySwitch(
                "Switch to its input",
                "When the amp turns on for it. An amp already on is never switched by itself: the device's app asks.",
                onPlay.input, enabled,
            ) { change(onPlay.power, it) }
        }
    }
}

@Composable
private fun OnPlaySwitch(title: String, what: String, on: Boolean, enabled: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.padding(top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f).padding(end = 12.dp)) {
            Text(title, style = body(Panel.Print, 15))
            Text(what, style = body(Panel.PrintDim, 12))
        }
        Switch(on, onChange, enabled = enabled, colors = SwitchDefaults.colors(checkedThumbColor = Panel.Chassis,
            checkedTrackColor = Panel.Amber))
    }
}

/**
 * A device on the network that isn't linked yet, and where it most likely plays in: linked in one touch, or hidden
 * when it does not belong here.
 */
@Composable
private fun Suggestion(device: FoundBridge, input: String, enabled: Boolean, onHide: () -> Unit, onLink: () -> Unit) {
    Glass(Modifier.fillMaxWidth()) {
        Row(Modifier.padding(start = 14.dp, end = 4.dp, top = 8.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Light(on = true, color = Panel.PowerLight, size = 5.dp)
            Column(Modifier.weight(1f).padding(start = 6.dp)) {
                Text(device.title, style = body(Panel.Print, 15), maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text("Plays into $input?", style = body(Panel.PrintDim, 12), maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            TextButton(onClick = onHide) { Print("Hide", size = 11.sp, color = Panel.PrintDim) }
            TextButton(onClick = onLink, enabled = enabled) { Print("Link", size = 11.sp, color = Panel.Ink) }
        }
    }
}

/** The devices hidden from the offers and on the network now: how many, and the way back. */
@Composable
private fun HiddenLine(count: Int, onShow: () -> Unit) {
    Row(Modifier.fillMaxWidth().padding(start = 14.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Print(if (count == 1) "1 device hidden" else "$count devices hidden", Modifier.weight(1f), color = Panel.PrintDim)
        TextButton(onClick = onShow) { Print("Show", size = 11.sp, color = Panel.PrintDim) }
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun InputTile(
    name: String,
    linked: String?,
    online: Boolean,
    current: Boolean,
    going: Boolean,
    enabled: Boolean,
    onClick: () -> Unit,
    onHold: (() -> Unit)?,
    modifier: Modifier,
) {
    val pulse by rememberInfiniteTransition(label = "going").animateFloat(
        0.35f, 1f, infiniteRepeatable(tween(PULSE_MS), RepeatMode.Reverse), label = "pulse",
    )
    Glass(
        modifier.height(64.dp).combinedClickable(
            enabled = (enabled && !current) || onHold != null,
            onClickLabel = "Select",
            onLongClickLabel = "Name and link",
            onClick = { if (enabled && !current) onClick() },
            onLongClick = onHold,
        ),
    ) {
        Row(Modifier.align(Alignment.CenterStart).padding(horizontal = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Light(
                on = current || going,
                color = if (going) Panel.Amber else Panel.Ink,
                modifier = Modifier.graphicsLayer { alpha = if (going) pulse else 1f },
            )
            Column(Modifier.padding(start = 6.dp)) {
                Text(
                    name,
                    style = TextStyle(
                        color = when {
                            current -> Panel.Ink
                            going -> Panel.Amber
                            enabled -> Panel.Print
                            else -> Panel.PrintOff
                        },
                        fontSize = 15.sp, fontWeight = if (current) FontWeight.SemiBold else FontWeight.Medium,
                        // The amp's short capitals spaced like the panel's printing; the owner's longer names closer.
                        letterSpacing = if (name.length > 8) 0.3.sp else 1.6.sp,
                    ),
                    maxLines = 1,
                    softWrap = false,
                    overflow = TextOverflow.Ellipsis,
                )
                if (linked != null) {
                    Text(
                        (if (online) "● " else "○ ") + linked,
                        style = body(if (online) Panel.PowerLight.copy(alpha = 0.8f) else Panel.PrintDim, 11),
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
        }
    }
}

private const val COLUMNS = 2
private const val PULSE_MS = 600
