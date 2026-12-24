package com.alemser.sp103.ui

import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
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
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.AMPLIFIER
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.FoundBridge
import com.alemser.amplink.core.OnPlay
import com.alemser.amplink.core.SelectOption
import com.alemser.amplink.core.suggestions
import com.alemser.sp103.amp.AMP_NAME
import com.alemser.sp103.amp.Amp
import com.alemser.sp103.amp.AmpState
import com.alemser.sp103.amp.LCD_COLUMNS
import com.alemser.sp103.amp.Owner
import com.alemser.sp103.amp.Remote
import com.alemser.sp103.amp.inputsFor
import com.alemser.sp103.amp.lcdText
import com.alemser.sp103.amp.nameFor

/**
 * The amp's six inputs, each under the owner's name for it and with the DeviceLink device that plays into it. The
 * one the amp is on is lit; touching another sends the amp there. A long touch opens the input: its name, as the
 * display will show it, and the device on the network that plays into it. Devices found on the network and not linked
 * yet are offered at the top, each with the input it most likely belongs to, until linked or dismissed ([dismissed], the
 * devices' names; [onDismiss] adds one). Under the inputs, what a linked device starting to play does to the amp
 * (devices/sp103/firmware/wake.py).
 */
@Composable
fun SourceScreen(
    amp: Amp,
    state: AmpState?,
    feed: Feed,
    remote: Remote,
    owner: Owner,
    neighbours: List<FoundBridge>,
    modifier: Modifier = Modifier,
    dismissed: Set<String> = emptySet(),
    onDismiss: (String) -> Unit = {},
) {
    val enabled = feed is Feed.Live && state?.standby != true && remote.pressing == null
    var editing by remember { mutableStateOf<SelectOption?>(null) }
    val links = owner.linked()
    Column(
        modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 18.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Title("Source")
        Print(
            when {
                feed !is Feed.Live -> "Not connected"
                state?.standby == true -> "The amp is in standby · hold to name and link"
                owner.links -> "Touch to listen · hold to name and link"
                owner.settings != null -> "Touch to listen · hold to name"
                else -> "${amp.inputs.size} inputs"
            },
            color = Panel.PrintDim,
        )

        if (owner.links) {
            val offers = suggestions(neighbours, links, amp.inputs.map { it.id }, dismissed, ::inputsFor)
            if (offers.isNotEmpty()) {
                Spacer(Modifier.height(8.dp))
                Print("On the network", color = Panel.PrintDim)
            }
            offers.forEach { (device, input) ->
                val option = amp.inputs.first { it.id == input }
                Suggestion(device, owner.nameOf(option), enabled = !owner.saving, onDismiss = { onDismiss(device.name) }) {
                    owner.input(input, owner.named(input).ifEmpty { nameFor(device) }, device.name)
                }
            }
        }

        Spacer(Modifier.height(4.dp))
        amp.inputs.chunked(COLUMNS).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                row.forEach { option ->
                    val link = links[option.id]
                    val name = owner.nameOf(option)
                    InputTile(
                        name = name,
                        // The device's name, or only that it is there when the input is named after it.
                        linked = link?.let { l ->
                            val title = neighbours.firstOrNull { it.name == l }?.title ?: l
                            if (lcdText(title) == name) "linked" else title
                        },
                        online = link != null && neighbours.any { it.name == link },
                        current = option.id == state?.inputId && state.on,
                        going = remote.pressing == option.key,
                        enabled = enabled,
                        onClick = { remote.press(option.key) },
                        onHold = if (owner.settings != null) ({ editing = option }) else null,
                        modifier = Modifier.weight(1f),
                    )
                }
                repeat(COLUMNS - row.size) { Spacer(Modifier.weight(1f)) }
            }
        }
        (remote.error ?: owner.error)?.let { Text(it, style = TextStyle(color = Panel.Alert, fontSize = 13.sp)) }
        if (owner.links && links.isNotEmpty()) OnPlaySwitches(owner.onPlay, enabled = !owner.saving, owner::onPlay)
        if (owner.settings != null && !owner.links) {
            Text("Linking a device to an input comes with newer firmware for the amp's bridge.", style = body(Panel.PrintDim, 12))
        }
    }

    editing?.let { option ->
        InputEditor(option, owner, neighbours, onClose = { editing = null })
    }
}

/**
 * What a linked device starting to play does to the amp: kept on the amp's bridge, so it holds for a play on the
 * device's own panel, from its app or from anywhere else. Only shown with a device linked.
 */
@Composable
private fun OnPlaySwitches(onPlay: OnPlay, enabled: Boolean, change: (Boolean, Boolean) -> Unit) {
    Spacer(Modifier.height(14.dp))
    Print("When a linked device plays", color = Panel.PrintDim)
    Glass(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(start = 14.dp, end = 10.dp, top = 6.dp, bottom = 10.dp)) {
            OnPlaySwitch(
                "Turn the amp on",
                "From standby. The device waits the few seconds the amp takes, then starts.",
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
            checkedTrackColor = Panel.Lit, uncheckedThumbColor = Panel.SilverLow, uncheckedTrackColor = Panel.Glass,
            uncheckedBorderColor = Panel.GlassEdge))
    }
}

/**
 * A device on the network that isn't linked yet, and where it most likely plays in: linked in one touch, or
 * dismissed when it does not belong here.
 */
@Composable
private fun Suggestion(device: FoundBridge, input: String, enabled: Boolean, onDismiss: () -> Unit, onLink: () -> Unit) {
    Glass(Modifier.fillMaxWidth()) {
        Row(Modifier.padding(start = 14.dp, end = 4.dp, top = 8.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Light(on = true, color = Panel.PowerLight, size = 5.dp)
            Column(Modifier.weight(1f).padding(start = 6.dp)) {
                Text(device.title, style = body(Panel.Print, 15), maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text("Plays into $input?", style = body(Panel.PrintDim, 12), maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            TextButton(onClick = onDismiss) { Print("Dismiss", size = 11.sp, color = Panel.PrintDim) }
            TextButton(onClick = onLink, enabled = enabled) { Print("Link", size = 11.sp, color = Panel.Lit) }
        }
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
                color = if (going) Panel.Amber else Panel.Lit,
                modifier = Modifier.graphicsLayer { alpha = if (going) pulse else 1f },
            )
            Column(Modifier.padding(start = 6.dp)) {
                Text(
                    name,
                    style = TextStyle(
                        color = when {
                            current -> Panel.Lit
                            going -> Panel.Amber
                            enabled -> Panel.Print
                            else -> Panel.PrintDim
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

/**
 * One input, opened: its name as the display will draw it under the volume (shown as it is typed, only what the
 * display can show), and the device on the network that plays into it. Picking a device names the input after it,
 * unless the owner has typed a name of their own.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun InputEditor(option: SelectOption, owner: Owner, neighbours: List<FoundBridge>, onClose: () -> Unit) {
    val amps = AMP_NAME[option.id] ?: option.name
    var name by remember { mutableStateOf(owner.named(option.id)) }
    var link by remember { mutableStateOf(owner.linked()[option.id].orEmpty()) }
    // Devices that suit this input first, then the rest; never an amplifier.
    val devices = neighbours.filter { it.kind != AMPLIFIER }
        .sortedBy { d -> inputsFor(d.kind).indexOf(option.id).let { if (it < 0) Int.MAX_VALUE else it } }

    ModalBottomSheet(onDismissRequest = onClose, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = Panel.SatinBottom) {
        Column(Modifier.padding(horizontal = 22.dp).navigationBarsPadding(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Print(amps, color = Panel.PrintDim)
            Lcd(listOf("Volume -30.00 dB", name.ifEmpty { amps }))
            OutlinedTextField(
                value = name,
                onValueChange = { name = lcdText(it) },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                placeholder = { Text(amps, style = body(Panel.PrintOff)) },
                supportingText = { Text("${name.length} / $LCD_COLUMNS · what the display can draw", style = body(Panel.PrintDim, 11)) },
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Words),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = Panel.Lit, unfocusedBorderColor = Panel.GlassEdge, cursorColor = Panel.Lit,
                    focusedTextColor = Panel.Lit, unfocusedTextColor = Panel.Print,
                ),
            )

            if (owner.links) {
                Print("Plays into it", color = Panel.PrintDim)
                DeviceRow("Nothing on the network", null, selected = link.isEmpty()) { link = "" }
                devices.forEach { d ->
                    DeviceRow(d.title, kindWord(d.kind), selected = link == d.name) {
                        if (name.isEmpty() || neighbours.any { nameFor(it) == name }) name = nameFor(d)
                        link = d.name
                    }
                }
                if (link.isNotEmpty() && devices.none { it.name == link }) {
                    DeviceRow(link, "not on the network now", selected = true) {}
                }
                if (devices.isEmpty()) Text("No other DeviceLink device answered on this Wi-Fi.", style = body(Panel.PrintDim, 12))
            }

            Row(Modifier.fillMaxWidth().padding(bottom = 12.dp), horizontalArrangement = Arrangement.End) {
                TextButton(onClick = onClose) { Print("Cancel", size = 11.sp) }
                TextButton(onClick = { owner.input(option.id, name.trim(), link); onClose() }, enabled = !owner.saving) {
                    Print("Keep", size = 11.sp, color = Panel.Lit)
                }
            }
        }
    }
}

@Composable
private fun DeviceRow(title: String, detail: String?, selected: Boolean, onPick: () -> Unit) {
    Row(Modifier.fillMaxWidth().clickable(onClick = onPick).padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        Light(on = selected, color = Panel.Lit, size = 5.dp)
        Column(Modifier.padding(start = 6.dp)) {
            Text(title, style = body(if (selected) Panel.Lit else Panel.Print, 15))
            if (detail != null) Text(detail, style = body(Panel.PrintDim, 11))
        }
    }
}

private fun kindWord(kind: String) = when (kind) {
    "cd_player" -> "CD player"
    "tape_deck" -> "Cassette deck"
    "turntable" -> "Turntable"
    "tuner" -> "Tuner"
    "streamer" -> "Streamer"
    "dac" -> "DAC"
    else -> "Device"
}

private const val COLUMNS = 2
private const val PULSE_MS = 600
