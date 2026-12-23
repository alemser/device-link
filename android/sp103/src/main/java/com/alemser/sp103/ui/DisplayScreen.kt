package com.alemser.sp103.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.snapshots.SnapshotStateMap
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.Updates
import com.alemser.sp103.amp.AmpState
import com.alemser.sp103.amp.Field
import com.alemser.sp103.amp.LCD_COLUMNS
import com.alemser.sp103.amp.Owner
import com.alemser.sp103.amp.centred
import com.alemser.sp103.amp.groups
import com.alemser.sp103.amp.lcdText
import com.alemser.sp103.amp.shownLines
import kotlinx.serialization.json.JsonPrimitive

/**
 * The display's own page: the display large, as it is now, and everything the bridge lets the owner put on it: the
 * inputs' names, the boot and about screens and the VU meter. The settings are the bridge's own
 * list (`GET /settings/fields`, devices/sp103/firmware/settings.py), drawn in its groups and its order; a change is
 * kept on the bridge and applied to the amp's display at once. They were only on the bridge's web page before.
 */
@Composable
fun DisplayScreen(state: AmpState?, owner: Owner, modifier: Modifier = Modifier, updates: Updates? = null) {
    val settings = owner.settings
    // What is typed and not kept yet, by setting.
    val drafts = remember { mutableStateMapOf<String, String>() }
    Column(
        modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 18.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Title("Display")
        Lcd(shownLines(state, settings), lit = state?.on == true)
        Text("The VU meter is drawn by the amp's bridge and shows on the amp only.", style = body(Panel.PrintDim, 12))

        if (settings == null) {
            Text(owner.error ?: "Reading the display's settings…", style = body(if (owner.error != null) Panel.Alert else Panel.PrintDim, 13))
        } else {
            groups(owner.fields.filterNot { it.id.startsWith(Owner.LINKS) || it.id.startsWith(Owner.ON_PLAY) }, settings).forEach { (group, fields) ->
                Section(group)
                // The two-line screens are shown whole, as the amp will centre them.
                if (fields.size == LCD_LINES && fields.all { it.type == TEXT && it.placeholder != null }) {
                    Lcd(fields.map { f -> centred((drafts[f.id] ?: owner.text(f.id)).ifEmpty { f.placeholder.orEmpty() }) })
                }
                fields.forEach { field ->
                    when (field.type) {
                        BOOL -> Toggle(field, owner)
                        ENUM -> Choice(field, owner)
                        INT -> Stepper(field, owner)
                        else -> Typed(field, owner, drafts)
                    }
                    if (owner.errorAt == field.id) owner.error?.let { Text(it, style = body(Panel.Alert, 12)) }
                }
            }
        }
        updates?.let { FirmwareSection(it) }
    }
}

/** A line for the display, or an address: typed, then kept with the keyboard's Done or the Keep beside it. */
@Composable
private fun Typed(field: Field, owner: Owner, drafts: SnapshotStateMap<String, String>) {
    val saved = owner.text(field.id)
    val text = drafts[field.id] ?: saved
    val line = field.type == TEXT
    fun keep() {
        val wanted = text.trim()
        if (wanted == saved) drafts.remove(field.id) else owner.change(field.id, JsonPrimitive(wanted)) { drafts.remove(field.id) }
    }
    field.hint?.let { Text(it, style = body(Panel.PrintDim, 12)) }
    OutlinedTextField(
        value = text,
        onValueChange = { typed -> drafts[field.id] = if (line) lcdText(typed) else typed.filter { it.isDigit() || it == '.' }.take(IP_LENGTH) },
        modifier = Modifier.fillMaxWidth(),
        singleLine = true,
        label = { Text(field.label) },
        placeholder = { Text(field.placeholder ?: if (line) "" else "192.168.1.50", style = body(Panel.PrintOff)) },
        supportingText = {
            if (line) Text("${text.length} / ${field.max ?: LCD_COLUMNS}", style = body(Panel.PrintDim, 11))
        },
        trailingIcon = if (text.trim() != saved) ({
            TextButton(onClick = ::keep, enabled = !owner.saving) { Print("Keep", size = 11.sp, color = Panel.Lit) }
        }) else null,
        keyboardOptions = KeyboardOptions(
            capitalization = if (line) KeyboardCapitalization.Words else KeyboardCapitalization.None,
            keyboardType = if (line) KeyboardType.Text else KeyboardType.Decimal,
            imeAction = ImeAction.Done,
        ),
        keyboardActions = KeyboardActions(onDone = { keep() }),
        colors = OutlinedTextFieldDefaults.colors(
            focusedBorderColor = Panel.Lit, unfocusedBorderColor = Panel.GlassEdge, cursorColor = Panel.Lit,
            focusedTextColor = Panel.Lit, unfocusedTextColor = Panel.Print,
            focusedLabelColor = Panel.Lit, unfocusedLabelColor = Panel.PrintDim,
        ),
    )
}

@Composable
private fun Toggle(field: Field, owner: Owner) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f).padding(end = 12.dp)) {
            Text(field.label, style = body(Panel.Print, 15))
            field.hint?.let { Text(it, style = body(Panel.PrintDim, 12)) }
        }
        Switch(owner.flag(field.id), { owner.change(field.id, JsonPrimitive(it)) }, enabled = !owner.saving,
            colors = SwitchDefaults.colors(checkedThumbColor = Panel.Chassis, checkedTrackColor = Panel.Lit,
                uncheckedThumbColor = Panel.SilverLow, uncheckedTrackColor = Panel.Glass, uncheckedBorderColor = Panel.GlassEdge))
    }
}

/** One of a few: each on its own line, the chosen one lit. */
@Composable
private fun Choice(field: Field, owner: Owner) {
    val chosen = owner.text(field.id)
    Glass(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(horizontal = 12.dp, vertical = 8.dp)) {
            Print(field.label, color = Panel.PrintDim)
            field.values.forEachIndexed { i, value ->
                Row(
                    Modifier.fillMaxWidth().clickable(enabled = !owner.saving && value != chosen) { owner.change(field.id, JsonPrimitive(value)) }
                        .padding(vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Light(on = value == chosen, color = Panel.Lit, size = 5.dp)
                    Text(field.labels.getOrNull(i) ?: value, Modifier.padding(start = 6.dp),
                        style = body(if (value == chosen) Panel.Lit else Panel.Print, 15))
                }
            }
            field.hint?.let { Text(it, Modifier.padding(top = 4.dp), style = body(Panel.PrintDim, 12)) }
        }
    }
}

@Composable
private fun Stepper(field: Field, owner: Owner) {
    val value = owner.number(field.id) ?: return
    fun step(by: Int) = owner.change(field.id, JsonPrimitive((value + by).coerceIn(field.min ?: Int.MIN_VALUE, field.max ?: Int.MAX_VALUE)))
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Column(Modifier.weight(1f)) {
            Text(field.label, style = body(Panel.Print, 15))
            field.hint?.let { Text(it, style = body(Panel.PrintDim, 12)) }
        }
        PanelButton("", { step(-1) }, enabled = !owner.saving && value > (field.min ?: Int.MIN_VALUE), glyph = "−", size = 36.dp)
        Text("$value", style = body(Panel.Lit, 20))
        PanelButton("", { step(1) }, enabled = !owner.saving && value < (field.max ?: Int.MAX_VALUE), glyph = "+", size = 36.dp)
    }
}

// The field types the bridge sends (settings.py); `ip` and anything newer are typed as text.
private const val TEXT = "text"
private const val BOOL = "bool"
private const val ENUM = "enum"
private const val INT = "int"

/** "255.255.255.255" */
private const val IP_LENGTH = 15
