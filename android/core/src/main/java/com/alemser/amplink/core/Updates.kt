package com.alemser.amplink.core

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.SystemClock
import android.provider.Settings
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.FileProvider
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import java.io.File
import java.io.IOException

/** Which app this is: [slug] names its releases (`app-<slug>-<versionCode>`), [name] is what the phone calls it. */
data class ThisApp(
    val slug: String,
    val name: String,
    /** What its device is called in a sentence: "amp", "player", "deck". */
    val device: String,
    val versionCode: Int,
)

/**
 * What is newer on GitHub than what runs here: the app (tools/publish_app.py) and its device's firmware
 * (tools/send.py --publish). Looked up when the app comes on show: two lists from GitHub, not repeated for
 * [LOOK_EVERY_MS]. The firmware goes to the bridge by [Updater]: only the files that changed, then the bridge's trial
 * and its own rollback. One thing at a time ([busy]): installing the app would cut a firmware update midway.
 * Each app draws this its own way (its ui/Updates.kt).
 */
class Updates(
    private val client: BridgeClient,
    private val firmware: String?,
    running: String?,
    private val scope: CoroutineScope,
    private val self: ThisApp,
    private val apps: AppUpdate = AppUpdate(tagPrefix = "app-${self.slug}-", apkName = self.slug),
    private val updater: Updater = Updater(),
    private val nowMs: () -> Long = SystemClock::elapsedRealtime,
) {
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

    /** A firmware release the device should take: newer than what it runs. */
    val firmwareOffer get() = check?.takeIf { it.offer == Offer.UPDATE && step !is UpdateStep.Done }?.release

    /** Why the app's own releases couldn't be read, or null. */
    var appLookup by mutableStateOf<String?>(null)
        private set
    private var lookedMs: Long? = null

    /** Looks for newer versions, at most once every [LOOK_EVERY_MS]: called each time the app comes on show. */
    fun look() = scope.launch {
        val now = nowMs()
        if (busy || lookedMs?.let { now - it < LOOK_EVERY_MS } == true) return@launch
        lookedMs = now
        try {
            app = apps.latest()?.takeIf { it.versionCode > self.versionCode }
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
        val place = firmware ?: return@launch run { lookup = "The ${self.device}'s bridge names no firmware place" }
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

    /** Hands the APK to Android's installer; returns a note to show, or null. */
    private fun install(context: Context, apk: File): String? {
        if (!context.packageManager.canRequestPackageInstalls()) {
            // Once: Android asks the owner to allow this app to install its updates.
            context.startActivity(
                Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${context.packageName}"))
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            )
            return "Allow installs from ${self.name}, then touch Update again"
        }
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.files", apk)
        context.startActivity(
            Intent(Intent.ACTION_VIEW)
                .setDataAndType(uri, "application/vnd.android.package-archive")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK),
        )
        return null
    }

    /** Where a firmware update stands, in words, or null when there is none. */
    val stepText: String?
        get() = when (val s = step) {
            is UpdateStep.Sending -> "Sending ${s.file} (${s.done + 1} of ${s.total})"
            UpdateStep.Restarting -> "The ${self.device}'s bridge restarts and tries the new firmware…"
            is UpdateStep.Done -> "Firmware updated to ${s.version}"
            is UpdateStep.RolledBack -> "The bridge went back to its previous firmware: ${s.why}"
            null -> null
        }

    /** How the firmware stands against the releases, in words; [where] is where this app has its Update button. */
    fun firmwareText(where: String): String {
        val found = check
        return stepText ?: when {
            found == null -> lookup ?: ""
            found.offer == Offer.UP_TO_DATE -> "Up to date"
            // Sent from a computer: an older release would undo it.
            found.offer == Offer.AHEAD -> "Newer than the newest release (${found.release.version})"
            else -> "Version ${found.release.version} is available: update from $where"
        }
    }

    private companion object {
        /** Chosen: GitHub allows 60 requests an hour without an account. */
        const val LOOK_EVERY_MS = 10 * 60 * 1000L
        /** The folder of the cache that each app's FileProvider shares with the installer. */
        const val UPDATES_DIR = "updates"
    }
}
