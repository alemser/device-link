package com.alemser.cds300.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.ThisApp
import com.alemser.amplink.core.UpdateStep
import com.alemser.amplink.core.Updates
import com.alemser.amplink.core.openLicences
import com.alemser.cds300.BuildConfig
import kotlinx.coroutines.CoroutineScope

private val APP = ThisApp(slug = "cds300", name = "CD-S300", device = "player", versionCode = BuildConfig.VERSION_CODE)

/** This app's and its player's updates (core [Updates]); how they are drawn is below. */
fun updatesFor(client: BridgeClient, firmware: String?, running: String?, scope: CoroutineScope) =
    Updates(client, firmware, running, scope, APP)

/**
 * At the top of the panel, only when there is something new: a strip of glass with a small amber light, as a player
 * would show a message. The firmware's progress shows here too while it goes out.
 */
@Composable
fun UpdateStrip(updates: Updates) {
    val context = LocalContext.current
    val firmware = updates.firmwareOffer
    val app = updates.app
    val step = updates.step
    if (firmware == null && app == null && step == null) return
    Glass(Modifier.fillMaxWidth().padding(bottom = 14.dp), corner = 10.dp) {
        Column(Modifier.padding(start = 14.dp, end = 4.dp, top = 6.dp, bottom = 6.dp)) {
            if (firmware != null || step != null) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Light(on = true, color = if (step is UpdateStep.RolledBack) Deck.Alert else Deck.Amber)
                    Text(updates.stepText ?: "New firmware for the player", Modifier.weight(1f).padding(start = 6.dp),
                        style = body(Deck.Print, 14), maxLines = 2)
                    if (firmware != null && step == null) {
                        TextButton(onClick = updates::updateFirmware, enabled = !updates.busy) {
                            Print("Update", size = 11.sp, color = Deck.Ink)
                        }
                    }
                }
            }
            if (app != null) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Light(on = true, color = Deck.Amber)
                    Text("New version of this app (${app.versionCode})", Modifier.weight(1f).padding(start = 6.dp),
                        style = body(Deck.Print, 14))
                    TextButton(onClick = { updates.updateApp(context) }, enabled = !updates.busy) {
                        Print("Update", size = 11.sp, color = Deck.Ink)
                    }
                }
            }
            updates.note?.let { Text(it, Modifier.padding(bottom = 6.dp), style = body(Deck.Alert, 12)) }
        }
    }
}

/** The panel's last section: which firmware the player runs, and how it stands against the releases. */
@Composable
fun FirmwareSection(updates: Updates) {
    Column(Modifier.padding(top = 32.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Print("Firmware", color = Deck.PrintDim)
        Text("Version ${updates.running ?: "?"}", style = body(Deck.Print))
        Text(
            updates.firmwareText("the top of the panel"),
            style = body(Deck.PrintDim, 12),
        )
        Text("This app: version ${BuildConfig.VERSION_CODE}", style = body(Deck.PrintDim, 12))
        updates.appLookup?.let { Text(it, style = body(Deck.PrintDim, 12)) }
        LicencesButton()
    }
}

/** The app's licence and the credits of the libraries in it: next to the version, and with no device found too. */
@Composable
fun LicencesButton() {
    val context = LocalContext.current
    TextButton(onClick = { openLicences(context) }, contentPadding = PaddingValues(0.dp)) {
        Print("Licences", size = 11.sp, color = Deck.Ink)
    }
}
