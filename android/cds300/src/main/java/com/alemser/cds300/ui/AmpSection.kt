package com.alemser.cds300.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.width
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.cds300.player.Hold
import com.alemser.cds300.player.PlayerRoutes
import com.alemser.cds300.player.PlayerSettings
import com.alemser.cds300.player.Remote
import com.alemser.cds300.player.holdLine
import com.alemser.cds300.player.questionFor
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import java.io.IOException

/**
 * The bridge's own settings (devices/cds300/firmware/settings.py): what a play does with the MR 780. Read when the
 * panel opens; each switch is saved on the bridge at once, so a play on the player's own panel follows it too.
 */
class AmpSettings(private val routes: PlayerRoutes, private val scope: CoroutineScope, initial: PlayerSettings? = null) {
    /** Null until the bridge has answered. */
    var settings by mutableStateOf(initial)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var saving by mutableStateOf(false)
        private set

    suspend fun load() {
        try {
            settings = routes.settings()
            error = null
        } catch (e: IOException) {
            error = e.message ?: "The player's bridge didn't answer"
        }
    }

    fun change(new: PlayerSettings) {
        if (saving) return
        saving = true
        scope.launch {
            try {
                settings = routes.change(new)
                error = null
            } catch (e: IOException) {
                error = e.message ?: "The player's bridge didn't answer"
            } finally {
                saving = false
            }
        }
    }
}

/** At the foot of the panel: the two switches, each with what it does in a line. */
@Composable
fun AmpSection(model: AmpSettings) {
    Section("With the MR 780")
    val s = model.settings
    Toggle(
        "Turn the amplifier on",
        "A play with the MR 780 in standby turns it on and waits for its valves to warm up, about 30 s, before the " +
            "music starts. A play on the player's own panel too: it pauses, and starts the track again from 0:00.",
        on = s?.ampPower == true, enabled = s != null && !model.saving,
    ) { model.change(s!!.copy(ampPower = it)) }
    Spacer(Modifier.height(16.dp))
    Toggle(
        "Switch it to the CD",
        "Puts the MR 780 on the CD's input before playing. When it is already on another input, it only switches " +
            "when nothing is playing there; if it can't tell, it asks.",
        on = s?.ampInput == true, enabled = s != null && !model.saving,
    ) { model.change(s!!.copy(ampInput = it)) }
    model.error?.let {
        Spacer(Modifier.height(10.dp))
        Text(it, Modifier.fillMaxWidth(), style = body(Deck.Alert, 12), textAlign = TextAlign.Center)
    }
}

@Composable
private fun Toggle(title: String, what: String, on: Boolean, enabled: Boolean, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(title, style = body(if (enabled) Deck.Print else Deck.PrintDim, 15))
            Text(what, style = body(Deck.PrintDim, 12))
        }
        Spacer(Modifier.width(14.dp))
        Switch(
            checked = on, onCheckedChange = onChange, enabled = enabled,
            colors = SwitchDefaults.colors(
                checkedThumbColor = Deck.Chassis, checkedTrackColor = Deck.Ink,
                uncheckedThumbColor = Deck.PrintDim, uncheckedTrackColor = Deck.Key, uncheckedBorderColor = Deck.KeyEdge,
            ),
        )
    }
}

/** Under the display while the bridge holds the play: what the amp is doing, and the warm-up's seconds. */
@Composable
fun HoldLine(hold: Hold) {
    Text(holdLine(hold), Modifier.fillMaxWidth(), style = body(Deck.Amber, 13), textAlign = TextAlign.Center)
}

/** What the remote has to tell or ask about the amp: music on its other input, or whether to switch it. */
@Composable
fun AmpTalk(remote: Remote) {
    remote.notice?.let { notice ->
        Spacer(Modifier.height(14.dp))
        Text(notice, Modifier.fillMaxWidth(), style = body(Deck.Amber, 13), textAlign = TextAlign.Center)
        TextButton(onClick = remote::dismiss, modifier = Modifier.fillMaxWidth()) { Print("OK", size = 11.sp) }
    }
    remote.question?.let { ask ->
        AlertDialog(
            onDismissRequest = { remote.answer(false) },
            containerColor = Deck.MetalTop,
            title = { Text("The amplifier is on", style = body(Deck.Print, 17)) },
            text = { Text(questionFor(ask), style = body(Deck.Print, 14)) },
            confirmButton = { TextButton(onClick = { remote.answer(true) }) { Print("Switch and play", size = 11.sp) } },
            dismissButton = { TextButton(onClick = { remote.answer(false) }) { Print("Not now", size = 11.sp, color = Deck.PrintDim) } },
        )
    }
}
