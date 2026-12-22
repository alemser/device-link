package com.alemser.mr780.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardOptions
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
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.FoundBridge
import com.alemser.amplink.core.SelectOption
import com.alemser.mr780.amp.AMP_LINE1
import com.alemser.mr780.amp.DISPLAY_COLUMNS
import com.alemser.mr780.amp.MODEL
import com.alemser.mr780.amp.Owner
import com.alemser.mr780.amp.TURNTABLE_INPUTS
import com.alemser.mr780.amp.hasTurntable
import com.alemser.mr780.amp.centred
import com.alemser.mr780.amp.displayText
import com.alemser.mr780.amp.inputsFor
import com.alemser.mr780.amp.nameFor

/**
 * One input, opened: its name as the display will draw it (the glass shows it as it is typed, only what the display
 * can show), and the device on the network that plays into it. Picking a device names the input after it, unless the
 * owner has typed a name of their own.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun InputEditor(option: SelectOption, owner: Owner, neighbours: List<FoundBridge>, onClose: () -> Unit) {
    val settings = owner.settings ?: return
    var name by remember { mutableStateOf(settings.inputs[option.id] ?: "") }
    var link by remember { mutableStateOf(settings.links[option.id] ?: "") }
    var turntable by remember { mutableStateOf(hasTurntable(settings, option.id)) }
    // Devices that suit this input first, then the rest; never the amp itself.
    val devices = neighbours.filter { it.model != MODEL }
        .sortedBy { d -> inputsFor(d.kind).indexOf(option.id).let { if (it < 0) Int.MAX_VALUE else it } }

    ModalBottomSheet(onDismissRequest = onClose, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = Panel.MetalBottom) {
        Column(Modifier.padding(horizontal = 22.dp).navigationBarsPadding(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Print(option.name, color = Panel.PrintDim)
            Glass(Modifier.fillMaxWidth()) {
                Vfd(listOf(centred(name.ifEmpty { AMP_LINE1[option.id] ?: option.name.uppercase() })), Modifier.padding(14.dp), rows = 1)
            }
            OutlinedTextField(
                value = name,
                onValueChange = { name = displayText(it) },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                placeholder = { Text(option.name, style = body(Panel.PrintOff)) },
                supportingText = { Text("${name.length} / $DISPLAY_COLUMNS · what the display can draw", style = body(Panel.PrintDim, 11)) },
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Words),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = Panel.Ink, unfocusedBorderColor = Panel.GlassEdge, cursorColor = Panel.Ink,
                    focusedTextColor = Panel.Ink, unfocusedTextColor = Panel.Print,
                ),
            )

            Print("Plays into it", color = Panel.PrintDim)
            DeviceRow("Nothing on the network", null, selected = link.isEmpty()) { link = "" }
            devices.forEach { d ->
                DeviceRow(d.title, kindWord(d.kind), selected = link == d.name) {
                    if (name.isEmpty() || neighbours.any { nameFor(it) == name }) name = nameFor(d)
                    link = d.name
                    if (d.kind == "turntable" && option.id in TURNTABLE_INPUTS) turntable = true
                }
            }
            if (link.isNotEmpty() && devices.none { it.name == link }) {
                DeviceRow(link, "not on the network now", selected = true) {}
            }
            if (devices.isEmpty()) Text("No other DeviceLink device answered on this Wi-Fi.", style = body(Panel.PrintDim, 12))

            if (option.id == "phono" || option.id in TURNTABLE_INPUTS) {
                StylusChoice(option.id, turntable) { turntable = it }
            }

            Row(Modifier.fillMaxWidth().padding(bottom = 12.dp), horizontalArrangement = Arrangement.End) {
                TextButton(onClick = onClose) { Print("Cancel", size = 11.sp) }
                TextButton(onClick = {
                    owner.input(option.id, name.trim(), link, turntable.takeIf { option.id in TURNTABLE_INPUTS })
                    onClose()
                }, enabled = !owner.saving) {
                    Print("Keep", size = 11.sp, color = Panel.Ink)
                }
            }
        }
    }
}

/**
 * Whether a turntable plays into the input: then line 2 of the display shows the stylus's wear while the amp leaves it
 * blank, as the Oceano board counts it. PHONO always has one, so there it is only said, with nothing to switch.
 */
@Composable
private fun StylusChoice(input: String, on: Boolean, onChange: (Boolean) -> Unit) {
    Print("Turntable", color = Panel.PrintDim)
    Glass(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(start = 14.dp, end = 10.dp, top = 10.dp, bottom = 10.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f).padding(end = 12.dp)) {
                    Text("A turntable plays into it", style = body(Panel.Print, 15))
                    Text(
                        if (input == "phono") "Always, on PHONO: line 2 shows the stylus's wear, as the Oceano counts it."
                        else "Line 2 shows the stylus's wear, as the Oceano counts it, whenever the amp leaves it blank.",
                        style = body(Panel.PrintDim, 12),
                    )
                }
                Switch(
                    checked = on, onCheckedChange = onChange, enabled = input != "phono",
                    colors = SwitchDefaults.colors(checkedThumbColor = Panel.Chassis, checkedTrackColor = Panel.Amber),
                )
            }
        }
    }
}

@Composable
private fun DeviceRow(title: String, detail: String?, selected: Boolean, onPick: () -> Unit) {
    Row(Modifier.fillMaxWidth().clickable(onClick = onPick).padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        Light(on = selected, color = Panel.Ink, size = 5.dp)
        Column(Modifier.padding(start = 6.dp)) {
            Text(title, style = body(if (selected) Panel.Ink else Panel.Print, 15))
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
    "amplifier" -> "Amplifier"
    else -> "Device"
}
