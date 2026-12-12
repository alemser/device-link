package com.alemser.sl3.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.sl3.turntable.Stylus
import java.util.Locale

/**
 * The stylus's hours: how long it has been down on a record, counted by the turntable's bridge from its own "playing"
 * line, so to the second and with nothing else switched on. The owner says when a stylus is new (back to zero) or
 * corrects the figure (a used stylus came with hours on it); either opens the same small editor, and "Set" is the
 * confirmation. [opened] starts with the editor open on that text, for the pictures.
 */
@Composable
fun StylusSection(stylus: Stylus, enabled: Boolean, onSet: (Float) -> Unit, opened: String? = null) {
    var typing by remember { mutableStateOf(opened) }
    Spacer(Modifier.height(22.dp))
    Print("Stylus", color = Panel.PrintDim)
    Box(Modifier.padding(top = 6.dp, bottom = 12.dp).fillMaxWidth().height(1.dp).background(Panel.Shade.copy(alpha = 0.5f)))

    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Row(verticalAlignment = Alignment.Bottom) {
                Text(hoursText(stylus.hours), style = TextStyle(color = Panel.Print, fontSize = 30.sp, fontWeight = FontWeight.Light, letterSpacing = 1.sp))
                Print("hours", Modifier.padding(start = 8.dp, bottom = 6.dp), size = 9.sp, color = Panel.PrintDim)
            }
            Text("stylus down, counted by the turntable", style = body(Panel.PrintDim, 12))
        }
        if (typing == null) {
            Column(horizontalAlignment = Alignment.End, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Chip("New stylus", enabled) { typing = "0" }
                Chip("Correct", enabled) { typing = stylus.hours?.let(::hoursText).orEmpty().takeIf { it != NONE }.orEmpty() }
            }
        }
    }

    typing?.let { text ->
        val hours = typedHours(text)
        fun set() {
            if (hours != null && enabled) {
                onSet(hours)
                typing = null
            }
        }
        // The editor opens at the foot of the page, under the fold on most phones: the page scrolls it into view.
        // The field takes the keyboard as the editor opens.
        val place = remember { BringIntoViewRequester() }
        val focus = remember { FocusRequester() }
        LaunchedEffect(Unit) {
            runCatching { focus.requestFocus() }
            place.bringIntoView()
        }
        Plate(Modifier.fillMaxWidth().padding(top = 12.dp).bringIntoViewRequester(place)) {
            Column(Modifier.padding(start = 14.dp, end = 8.dp, top = 12.dp, bottom = 8.dp)) {
                Text(
                    if (hours == 0f) "A new stylus: its hours start again from zero." else "The hours this stylus has already played.",
                    style = body(Panel.Print, 13),
                )
                Row(Modifier.padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    OutlinedTextField(
                        value = text,
                        onValueChange = { typing = it.take(8) },
                        singleLine = true,
                        suffix = { Text("h") },
                        isError = hours == null,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal, imeAction = ImeAction.Done),
                        keyboardActions = KeyboardActions(onDone = { set() }),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedBorderColor = Panel.Print, unfocusedBorderColor = Panel.Shade, cursorColor = Panel.Print,
                            errorBorderColor = Panel.Alert, focusedTextColor = Panel.Print, unfocusedTextColor = Panel.Print,
                        ),
                        modifier = Modifier.width(130.dp).focusRequester(focus),
                    )
                    Spacer(Modifier.weight(1f))
                    Chip("Cancel", true) { typing = null }
                    Spacer(Modifier.width(8.dp))
                    Chip("Set", hours != null && enabled, strong = true) { set() }
                }
            }
        }
    }
}

/** A small printed button: a pill a shade darker than the silver; [strong] is the one that does something. */
@Composable
fun Chip(words: String, enabled: Boolean, strong: Boolean = false, onClick: () -> Unit) {
    Box(
        Modifier
            .clip(RoundedCornerShape(50))
            .background(if (strong && enabled) Panel.Print else Color.Black.copy(alpha = 0.08f))
            .clickable(enabled = enabled, role = Role.Button, onClickLabel = words, onClick = onClick)
            .padding(horizontal = 14.dp, vertical = 8.dp),
    ) {
        Print(words, size = 10.sp, color = when {
            !enabled -> Panel.PrintOff
            strong -> Panel.Lit
            else -> Panel.Print
        })
    }
}

private const val NONE = "—"
private const val MOST_HOURS = 100_000f     // the bridge refuses more (devices/sl3/firmware/stylus.py, MAX_HOURS)

/** Hours to a tenth, with a point whatever the phone's language, so that it reads back in the editor; "—" unknown. */
fun hoursText(hours: Float?): String = hours?.let { String.format(Locale.US, "%.1f", it) } ?: NONE

/** The hours typed in the editor (a comma or a point for the decimals), or null when it is not a sensible figure. */
fun typedHours(text: String): Float? =
    text.trim().replace(',', '.').takeIf { Regex("""\d{1,6}(\.\d{0,2})?""").matches(it) }?.toFloatOrNull()?.takeIf { it in 0f..MOST_HOURS }
