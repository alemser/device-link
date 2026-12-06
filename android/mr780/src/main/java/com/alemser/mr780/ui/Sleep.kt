package com.alemser.mr780.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.mr780.amp.OwnRoutes
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.io.IOException

/**
 * The bridge's sleep timer (night.py), as the panel shows it: read once when the amp opens, then counted down here
 * between reads; the bridge keeps the real time, and does the fade and the standby with no phone around.
 */
class Sleep(private val routes: OwnRoutes?, private val scope: CoroutineScope) {
    var leftS by mutableStateOf<Int?>(null)
        private set
    var fade by mutableStateOf(true)
        private set
    var error by mutableStateOf<String?>(null)
        private set

    fun load() = scope.launch { ask { routes?.sleep() } }

    fun set(minutes: Int, fade: Boolean) = scope.launch { ask { routes?.sleep(minutes, fade) } }

    private suspend fun ask(call: suspend () -> com.alemser.mr780.amp.SleepTimer?) {
        try {
            call()?.let {
                leftS = it.leftS
                fade = it.fade
                error = null
            }
        } catch (e: IOException) {
            error = e.message
        }
    }

    /** A running timer, as if the bridge had said so: for the picture tests. */
    internal fun preset(left: Int) {
        leftS = left
    }

    /** One second gone by, on the phone's clock. */
    fun tick() {
        leftS = leftS?.let { if (it > 0) it - 1 else null }
    }
}

/** The SLEEP button, lit while the timer runs, with the time left under it; a touch offers the spans. */
@Composable
fun SleepControl(sleep: Sleep, enabled: Boolean) {
    var choosing by remember { mutableStateOf(false) }
    LaunchedEffect(sleep.leftS != null) {
        while (sleep.leftS != null) {
            delay(1_000)
            sleep.tick()
        }
    }
    Spacer(Modifier.height(24.dp))
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
        PanelButton("Sleep", { choosing = true }, enabled = enabled || sleep.leftS != null, lit = sleep.leftS != null,
            light = Panel.Amber, glyph = "☾", size = 42.dp)
        sleep.leftS?.let { left ->
            Column {
                Text(asTime(left), style = body(Panel.Amber, 20))
                Print(if (sleep.fade) "then fades to standby" else "then standby", color = Panel.PrintDim)
            }
        }
    }
    if (choosing) {
        var fade by remember { mutableStateOf(sleep.fade) }
        AlertDialog(
            onDismissRequest = { choosing = false },
            containerColor = Panel.MetalBottom,
            title = { Text("Sleep", style = body(Panel.Print, 18)) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    SPANS.forEach { minutes ->
                        Text("$minutes min", Modifier.fillMaxWidth().clickable {
                            sleep.set(minutes, fade)
                            choosing = false
                        }.padding(vertical = 10.dp), style = body(Panel.Print, 16))
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Fade over the last minute", Modifier.weight(1f), style = body(Panel.PrintDim))
                        Switch(fade, { fade = it }, colors = SwitchDefaults.colors(checkedThumbColor = Panel.Chassis,
                            checkedTrackColor = Panel.Amber))
                    }
                }
            },
            confirmButton = {
                if (sleep.leftS != null) {
                    TextButton(onClick = { sleep.set(0, fade); choosing = false }) { Print("Cancel the timer", size = 11.sp, color = Panel.Amber) }
                }
            },
            dismissButton = { TextButton(onClick = { choosing = false }) { Print("Close", size = 11.sp) } },
        )
    }
}

fun asTime(seconds: Int): String = if (seconds >= 3600) {
    "%d:%02d:%02d".format(seconds / 3600, seconds % 3600 / 60, seconds % 60)
} else {
    "%d:%02d".format(seconds / 60, seconds % 60)
}

private val SPANS = listOf(15, 30, 45, 60, 90, 120)
