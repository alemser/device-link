package com.alemser.mr780.ui

import androidx.compose.foundation.clickable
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
import com.alemser.mr780.amp.Vu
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
        state?.meters?.let { model ->
            Text("The meters are on the glass now (${METER_NAMES[model]?.first ?: model}).", style = body(Panel.PrintDim, 12))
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

        if (settings != null && writes) {
            Meters(settings.vu, owner)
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

/** Each model's name and what it shows. */
private val METER_NAMES = mapOf(
    "a1" to ("Left and right" to "One channel a line, on a needle meter's scale; the peak holds a second."),
    "a3" to ("Left and right, with the scale" to "Both channels on line 1, the decibels under them."),
    "b1" to ("Bands" to "The music in 16 bands, bass on the left; each peak falls on its own."),
)

/**
 * The meters on the display while music plays: on or off, and the model, each drawn as the glass would show it.
 * The levels come from the Oceano, which hears the amp's REC OUT; when the amp changes its screen (volume, input) its
 * own text comes back for a few seconds.
 */
@Composable
private fun Meters(vu: Vu, owner: Owner) {
    Section("Meters")
    Row(verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f).padding(end = 12.dp)) {
            Text("While music plays", style = body(Panel.Print, 15))
            Text("Bars on the glass, from what the Oceano hears. A touch on the amp brings its own screen back for a moment.",
                style = body(Panel.PrintDim, 12))
        }
        Switch(vu.on, { owner.vu(on = it) }, enabled = !owner.saving,
            colors = SwitchDefaults.colors(checkedThumbColor = Panel.Chassis, checkedTrackColor = Panel.Ink))
    }
    METER_LOOKS.forEach { look ->
        val chosen = look.id == vu.model
        val (name, what) = METER_NAMES[look.id] ?: (look.id to "")
        Column(
            Modifier.fillMaxWidth().clickable(enabled = !owner.saving && !chosen) { owner.vu(model = look.id) }
                .padding(vertical = 4.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Light(on = chosen, color = Panel.Ink, size = 5.dp)
                Column(Modifier.padding(start = 8.dp)) {
                    Text(name, style = body(if (chosen) Panel.Ink else Panel.Print, 15))
                    Text(what, style = body(Panel.PrintDim, 12))
                }
            }
            Glass(Modifier.fillMaxWidth()) {
                Vfd(look.codes.map { line -> String(CharArray(line.size) { line[it].toChar() }) },
                    Modifier.padding(horizontal = 10.dp, vertical = 12.dp), custom = look.glyphs,
                    level = if (chosen && vu.on) 1f else 0.45f)
            }
        }
    }
}
