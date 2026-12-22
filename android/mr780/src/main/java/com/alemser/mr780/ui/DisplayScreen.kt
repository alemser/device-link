package com.alemser.mr780.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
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
import com.alemser.amplink.core.Feed
import com.alemser.mr780.amp.AMP_LINE1
import com.alemser.mr780.amp.Amp
import com.alemser.mr780.amp.TUNER_INPUTS
import com.alemser.mr780.amp.AmpState
import com.alemser.mr780.amp.DISPLAY_COLUMNS
import com.alemser.mr780.amp.Owner
import com.alemser.mr780.amp.Remote
import com.alemser.mr780.amp.centred
import com.alemser.mr780.amp.displayText

/**
 * The display's own page: the glass large, as it is now; its brightness; what it says while the valves warm up; and
 * every input's name as line 1 will show it. With the interposer board the Pico writes these on the glass itself
 * (docs/interposer.md); before it, they live in the apps only, and the page says so.
 */
@Composable
fun DisplayScreen(
    amp: Amp,
    state: AmpState?,
    feed: Feed,
    remote: Remote,
    owner: Owner,
    modifier: Modifier = Modifier,
    updates: Updates? = null,
) {
    val writes = amp.has(DIM)             // the board's keys come with the board's writer
    val settings = owner.settings
    var welcome by remember(settings?.welcome) { mutableStateOf(settings?.welcome.orEmpty()) }
    Column(
        modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 18.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Title("Display")
        Glass(Modifier.fillMaxWidth()) {
            Vfd(state?.shown.orEmpty(), Modifier.padding(horizontal = 12.dp, vertical = 22.dp), powered = state?.on == true,
                level = vfdLevel(state?.brightness))
        }
        if (amp.has(DIM)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Print("Brightness", Modifier.weight(1f), color = Panel.PrintDim)
                listOf("low", "medium", "high").forEach { level ->
                    Light(on = state?.brightness == level, color = Panel.Ink, size = 5.dp)
                }
                Spacer(Modifier.width(10.dp))
                PanelButton("", { remote.press(DIM) }, enabled = feed is Feed.Live && state?.on == true && remote.pressing == null,
                    glyph = "☼", size = 38.dp)
            }
        }
        if (!writes) {
            Text("Names and the welcome reach the glass with the interposer board. Until then the apps show them.",
                style = body(Panel.PrintDim, 13))
        }

        if (settings != null) {
            Section("While the valves warm up")
            Glass(Modifier.fillMaxWidth()) {
                Vfd(listOf(centred(welcome.ifEmpty { "MAGNAT  MR780" }), centred("WARM UP  30")), Modifier.padding(14.dp))
            }
            OutlinedTextField(
                value = welcome,
                onValueChange = { welcome = displayText(it) },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                placeholder = { Text("MAGNAT  MR780", style = body(Panel.PrintOff)) },
                supportingText = { Text("${welcome.length} / $DISPLAY_COLUMNS", style = body(Panel.PrintDim, 11)) },
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Words),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = Panel.Ink, unfocusedBorderColor = Panel.GlassEdge, cursorColor = Panel.Ink,
                    focusedTextColor = Panel.Ink, unfocusedTextColor = Panel.Print,
                ),
            )
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                if (settings.welcome.isNotEmpty()) {
                    TextButton(onClick = { welcome = ""; owner.welcome("") }, enabled = !owner.saving) { Print("The amp's own", size = 11.sp) }
                }
                TextButton(onClick = { owner.welcome(welcome.trim()) }, enabled = !owner.saving && welcome.trim() != settings.welcome) {
                    Print("Keep", size = 11.sp, color = Panel.Ink)
                }
            }

            Section("Line 1, by input")
            amp.inputs.forEach { option ->
                // The tuners' line 1 is the station: the writer leaves it alone.
                val own = settings.inputs[option.id]?.takeIf { option.id !in TUNER_INPUTS }
                val amps = AMP_LINE1[option.id] ?: option.name.uppercase()
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(option.name, Modifier.weight(0.34f), style = body(Panel.PrintDim, 12))
                    Glass(Modifier.weight(0.66f)) {
                        Vfd(listOf(centred(own ?: amps)), Modifier.padding(horizontal = 8.dp, vertical = 6.dp), rows = 1,
                            level = if (own != null) 1f else 0.45f)
                    }
                }
            }
            Text("Hold an input on the Source page to rename it or link the device that plays into it.", style = body(Panel.PrintDim, 12))
        }
        owner.error?.let { Text(it, style = body(Panel.Alert, 13)) }
        updates?.let { FirmwareSection(it) }
    }
}

private const val DIM = "dim"
