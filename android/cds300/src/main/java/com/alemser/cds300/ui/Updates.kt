package com.alemser.cds300.ui

import android.content.Context
import android.content.Intent
import android.os.SystemClock
import android.net.Uri
import android.provider.Settings
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.FileProvider
import com.alemser.amplink.core.AppRelease
import com.alemser.amplink.core.AppUpdate
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Check
import com.alemser.amplink.core.NoRelease
import com.alemser.amplink.core.Offer
import com.alemser.amplink.core.UpdateStep
import com.alemser.amplink.core.Updater
import com.alemser.cds300.BuildConfig
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import java.io.File
import java.io.IOException

/**
 * What is newer on GitHub than what runs here: this app (releases `app-cds300-<versionCode>`, tools/publish_app.py
 * --app cds300) and the player's firmware (releases `cds300-<version>`, devices/cds300/tools/send.py --publish). Looked up
 * once when the player opens: two requests to GitHub, nothing repeated. The firmware goes to the bridge as the DeviceLink
 * app sends it (core Updater: only the files that changed, then the bridge's trial and its own rollback).
 */
class Updates(private val client: BridgeClient, private val firmware: String?, running: String?, private val scope: CoroutineScope) {
    private val apps = AppUpdate(tagPrefix = TAG_PREFIX, apkName = "cds300")
    private val updater = Updater()

    var running by mutableStateOf(running)
        private set
    var app by mutableStateOf<AppRelease?>(null)
        private set
    var check by mutableStateOf<Check?>(null)
        private set
    /** Why there is nothing to say about the firmware (no release yet, GitHub unreachable), or null. */
    var lookup by mutableStateOf<String?>("Looking for updates…")
        private set
    var step by mutableStateOf<UpdateStep?>(null)
        private set
    var busy by mutableStateOf(false)
        private set
    var note by mutableStateOf<String?>(null)
        private set

    /** A firmware release the player should take: newer than what it runs. */
    val firmwareOffer get() = check?.takeIf { it.offer == Offer.UPDATE && step !is UpdateStep.Done }?.release

    /** Why the app's own releases couldn't be read, or null. */
    var appLookup by mutableStateOf<String?>(null)
        private set
    private var lookedMs: Long? = null

    /** Looks for newer versions, at most once every [LOOK_EVERY_MS]: called each time the app comes on show. */
    fun look() = scope.launch {
        val now = SystemClock.elapsedRealtime()
        if (busy || lookedMs?.let { now - it < LOOK_EVERY_MS } == true) return@launch
        lookedMs = now
        try {
            app = apps.latest()?.takeIf { it.versionCode > BuildConfig.VERSION_CODE }
            appLookup = null
        } catch (e: IOException) {
            lookedMs = null     // asked again the next time the app comes on show
            appLookup = "Couldn't look for a new version of this app: ${e.message ?: "no answer"}"
        }
        // The bridge may have been updated since the app opened.
        try {
            running = client.updateStatus().version
        } catch (_: IOException) {
        }
        val place = firmware ?: return@launch run { lookup = "The player's bridge names no firmware place" }
        lookup = try {
            check = updater.check(place, running)
            null
        } catch (e: NoRelease) {
            "No firmware release published yet"
        } catch (e: IOException) {
            lookedMs = null
            "Couldn't look for updates: ${e.message ?: "no answer"}"
        }
    }

    fun updateFirmware() {
        val place = firmware ?: return
        if (busy) return
        busy = true
        note = null
        scope.launch {
            try {
                // Asked again now: the offer may be hours old, and what was newest then can be older than what runs.
                val version = client.updateStatus().version
                running = version
                val found = updater.check(place, version)
                check = found
                if (found.offer != Offer.UPDATE) return@launch
                val outcome = updater.install(client, found.release, found.assets) { step = it }
                if (outcome is UpdateStep.Done) running = outcome.version
            } catch (e: IOException) {
                step = null     // the Update button comes back
                note = e.message ?: "The update failed; nothing was applied"
            } finally {
                busy = false
            }
        }
    }

    fun updateApp(context: Context) {
        val found = app ?: return
        if (busy) return
        busy = true
        note = null
        scope.launch {
            note = try {
                install(context, apps.download(found, File(context.cacheDir, UPDATES_DIR)))
            } catch (e: IOException) {
                e.message ?: "The download failed"
            } finally {
                busy = false
            }
        }
    }

    private companion object {
        const val TAG_PREFIX = "app-cds300-"
        const val LOOK_EVERY_MS = 10 * 60 * 1000L
        const val UPDATES_DIR = "updates"
    }
}

/** Hands the APK to Android's installer; returns a note to show, or null. */
private fun install(context: Context, apk: File): String? {
    if (!context.packageManager.canRequestPackageInstalls()) {
        // Once: Android asks the owner to allow this app to install its updates.
        context.startActivity(
            Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${context.packageName}"))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        )
        return "Allow installs from CD-S300, then touch Update again"
    }
    val uri = FileProvider.getUriForFile(context, "${context.packageName}.files", apk)
    context.startActivity(
        Intent(Intent.ACTION_VIEW)
            .setDataAndType(uri, "application/vnd.android.package-archive")
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK),
    )
    return null
}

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
                    Text(stepText(step) ?: "New firmware for the player", Modifier.weight(1f).padding(start = 6.dp),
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
        val check = updates.check
        Text(
            stepText(updates.step) ?: when {
                check == null -> updates.lookup ?: ""
                check.offer == Offer.UP_TO_DATE -> "Up to date"
                // Sent from a computer: an older release would undo it.
                check.offer == Offer.AHEAD -> "Newer than the newest release (${check.release.version})"
                else -> "Version ${check.release.version} is available: update from the top of the panel"
            },
            style = body(Deck.PrintDim, 12),
        )
        Text("This app: version ${BuildConfig.VERSION_CODE}", style = body(Deck.PrintDim, 12))
        updates.appLookup?.let { Text(it, style = body(Deck.PrintDim, 12)) }
    }
}

private fun stepText(step: UpdateStep?): String? = when (step) {
    is UpdateStep.Sending -> "Sending ${step.file} (${step.done + 1} of ${step.total})"
    UpdateStep.Restarting -> "The player's bridge restarts and tries the new firmware…"
    is UpdateStep.Done -> "Firmware updated to ${step.version}"
    is UpdateStep.RolledBack -> "The bridge went back to its previous firmware: ${step.why}"
    null -> null
}
