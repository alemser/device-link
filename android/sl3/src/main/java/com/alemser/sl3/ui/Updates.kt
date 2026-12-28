package com.alemser.sl3.ui

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.Settings
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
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
import com.alemser.amplink.core.openLicences
import com.alemser.sl3.BuildConfig
import com.alemser.sl3.R
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import java.io.File
import java.io.IOException

/**
 * This app's own update, from GitHub (releases `app-sl3-<versionCode>`, tools/publish_app.py --app sl3). It needs no
 * turntable, so every page offers it: the search and "switched off" too, and the app can be brought up to
 * date before the bridge exists. One request to GitHub when the app comes on show, and not again within the hour.
 */
class AppUpdates(private val scope: CoroutineScope, private val now: () -> Long = System::currentTimeMillis) {
    private val apps = AppUpdate(tagPrefix = TAG_PREFIX, apkName = "sl3")
    private var lookedMs: Long? = null

    /** A release newer than this app, or null. */
    var app by mutableStateOf<AppRelease?>(null)
        private set
    var busy by mutableStateOf(false)
        private set
    var note by mutableStateOf<String?>(null)
        private set

    suspend fun look() {
        if (lookedMs?.let { now() - it < LOOK_EVERY_MS } == true) return
        lookedMs = now()
        try {
            app = apps.latest()?.takeIf { it.versionCode > BuildConfig.VERSION_CODE }
        } catch (_: IOException) {
            lookedMs = null     // GitHub out of reach: asked again the next time the app comes on show
        }
    }

    fun update(context: Context) {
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

    /** For the pictures: as if [release] had been found. */
    internal fun preset(release: AppRelease) {
        app = release
    }

    private companion object {
        const val TAG_PREFIX = "app-sl3-"
        const val UPDATES_DIR = "updates"
        const val LOOK_EVERY_MS = 3_600_000L
    }
}

/**
 * The turntable's firmware against its releases on GitHub (`sl3-<version>`, devices/sl3/tools/send.py --publish).
 * Looked up once when the turntable opens. The firmware goes to the bridge as every app here sends it (core
 * Updater: only the files that changed, then the bridge's trial and its own rollback).
 */
class Updates(private val client: BridgeClient, private val firmware: String?, running: String?, private val scope: CoroutineScope) {
    private val updater = Updater()

    var running by mutableStateOf(running)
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

    /** A firmware release the turntable should take: newer than what it runs. */
    val firmwareOffer get() = check?.takeIf { it.offer == Offer.UPDATE && step !is UpdateStep.Done }?.release

    fun look() = scope.launch {
        val place = firmware ?: return@launch run { lookup = "The turntable's bridge names no firmware place" }
        lookup = try {
            check = updater.check(place, running)
            null
        } catch (e: NoRelease) {
            "No firmware release published yet"
        } catch (e: IOException) {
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
}

/** Hands the APK to Android's installer; returns a note to show, or null. */
private fun install(context: Context, apk: File): String? {
    if (!context.packageManager.canRequestPackageInstalls()) {
        // Once: Android asks the owner to allow this app to install its updates.
        context.startActivity(
            Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${context.packageName}"))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        )
        return "Allow installs from ${context.getString(R.string.app_name)}, then touch Update again"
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
 * At the top of the page, only when there is something new: a plate set into the silver with a small red light. The
 * firmware's progress shows here too while it goes out. With no turntable ([updates] null) it is the app's alone.
 */
@Composable
fun UpdateStrip(own: AppUpdates?, updates: Updates? = null) {
    val context = LocalContext.current
    val firmware = updates?.firmwareOffer
    val app = own?.app
    val step = updates?.step
    if (firmware == null && app == null && step == null) return
    Plate(Modifier.fillMaxWidth().padding(bottom = 14.dp)) {
        Column(Modifier.padding(start = 14.dp, end = 4.dp, top = 6.dp, bottom = 6.dp)) {
            if (firmware != null || step != null) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Light(on = true, color = if (step is UpdateStep.RolledBack) Panel.Alert else Panel.Led)
                    Text(stepText(step) ?: "New firmware for the turntable", Modifier.weight(1f).padding(start = 6.dp),
                        style = body(Panel.Print, 14), maxLines = 2)
                    if (updates != null && firmware != null && step == null) {
                        TextButton(onClick = updates::updateFirmware, enabled = !updates.busy) {
                            Print("Update", size = 11.sp, color = Panel.Ink)
                        }
                    }
                }
            }
            if (own != null && app != null) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Light(on = true, color = Panel.Led)
                    Text("New version of this app (${app.versionCode})", Modifier.weight(1f).padding(start = 6.dp),
                        style = body(Panel.Print, 14))
                    TextButton(onClick = { own.update(context) }, enabled = !own.busy) {
                        Print("Update", size = 11.sp, color = Panel.Ink)
                    }
                }
            }
            listOfNotNull(updates?.note, own?.note).forEach { Text(it, Modifier.padding(bottom = 6.dp), style = body(Panel.Alert, 12)) }
        }
    }
}

/** The page's last section: which firmware the turntable runs, and how it stands against the releases. */
@Composable
fun FirmwareSection(updates: Updates) {
    Column(Modifier.padding(top = 32.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Print("Firmware", color = Panel.PrintDim)
        Text("Version ${updates.running ?: "?"}", style = body(Panel.Print))
        val check = updates.check
        Text(
            stepText(updates.step) ?: when {
                check == null -> updates.lookup ?: ""
                check.offer == Offer.UP_TO_DATE -> "Up to date"
                // Sent from a computer: an older release would undo it.
                check.offer == Offer.AHEAD -> "Newer than the newest release (${check.release.version})"
                else -> "Version ${check.release.version} is available: update from the top of the page"
            },
            style = body(Panel.PrintDim, 12),
        )
        Text(APP_VERSION, style = body(Panel.PrintDim, 12))
        LicencesButton()
    }
}

/** The app's licence and the credits of the libraries in it: next to the version, and with no device found too. */
@Composable
fun LicencesButton() {
    val context = LocalContext.current
    TextButton(onClick = { openLicences(context) }, contentPadding = PaddingValues(0.dp)) {
        Print("Licences", size = 11.sp, color = Panel.Ink)
    }
}

/** Which copy of the app this is: what its releases are numbered by. */
val APP_VERSION = "This app: version ${BuildConfig.VERSION_CODE}"

private fun stepText(step: UpdateStep?): String? = when (step) {
    is UpdateStep.Sending -> "Sending ${step.file} (${step.done + 1} of ${step.total})"
    UpdateStep.Restarting -> "The turntable's bridge restarts and tries the new firmware…"
    is UpdateStep.Done -> "Firmware updated to ${step.version}"
    is UpdateStep.RolledBack -> "The bridge went back to its previous firmware: ${step.why}"
    null -> null
}
