package com.alemser.amplink.core

import android.app.Activity
import android.app.ActivityOptions
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build

/**
 * The devices' own apps open one another, so that going from the amp to the CD player feels like turning to another
 * page of one app. Each app takes `devicelink://open/<model>` (the discovery model: `mr780`, `cds300`) with the action
 * [ACTION] in its manifest. The one opened goes on top of the one that opened it, in the same task: Android's back,
 * or the app's own way back ([Opened.back]), returns to where the owner was. Both cross with a fade, not the slide of
 * a change of app.
 */
object Siblings {
    const val ACTION = "com.alemser.devicelink.OPEN"
    private const val SCHEME = "devicelink"
    private const val EXTRA_HOST = "com.alemser.devicelink.HOST"
    private const val EXTRA_FROM = "com.alemser.devicelink.FROM"
    private const val EXTRA_FROM_MODEL = "com.alemser.devicelink.FROM_MODEL"

    /** The discovery model behind a bridge's name ("CDS300-D85E" → "cds300"). */
    fun modelOf(bridgeName: String) = bridgeName.substringBefore('-').lowercase()

    private fun intent(model: String) = Intent(ACTION, Uri.parse("$SCHEME://open/$model"))

    /** The amplifiers' own apps: each one's discovery model and the name it goes by. */
    val AMPS: List<Pair<String, String>> = listOf("mr780" to "MR 780", "sp103" to "SP103")

    /**
     * The amp's app a source's app offers when it was started on its own: the one it is linked to, or that last opened
     * it ([last], its model, as the source's app kept it), else the first one on the phone. Null when none is.
     */
    fun ampApp(context: Context, last: String?): Pair<String, String>? = ampApp(last) { installed(context, it) }

    internal fun ampApp(last: String?, installed: (String) -> Boolean): Pair<String, String>? {
        val there = AMPS.filter { installed(it.first) }
        return there.firstOrNull { it.first == last } ?: there.firstOrNull()
    }

    /** Whether the app for [model] is on this phone. */
    fun installed(context: Context, model: String): Boolean =
        context.packageManager.queryIntentActivities(intent(model), 0).isNotEmpty()

    /**
     * Opens the app for [model], at [host] if known (otherwise it uses the address it keeps), saying it was opened by
     * [from] (the opener's name, for its way back) and [fromModel]. False when that app isn't on the phone.
     */
    fun open(activity: Activity, model: String, host: String?, from: String, fromModel: String): Boolean {
        val go = intent(model).putExtra(EXTRA_HOST, host).putExtra(EXTRA_FROM, from).putExtra(EXTRA_FROM_MODEL, fromModel)
        return try {
            activity.startActivity(go, ActivityOptions.makeCustomAnimation(activity, android.R.anim.fade_in, android.R.anim.fade_out).toBundle())
            true
        } catch (_: ActivityNotFoundException) {
            false
        }
    }

    /** What [intent] says about the opener, or null when the app was started by itself (from the launcher). */
    fun opened(intent: Intent?): Opened? {
        if (intent?.action != ACTION) return null
        val from = intent.getStringExtra(EXTRA_FROM) ?: return null
        return Opened(from, intent.getStringExtra(EXTRA_FROM_MODEL).orEmpty(), intent.getStringExtra(EXTRA_HOST))
    }

    /** Back to the app that opened this one: it lies underneath, so closing this page shows it, with the same fade. */
    fun back(activity: Activity) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            // Set before finishing: Android reads it as the page closes.
            activity.overrideActivityTransition(Activity.OVERRIDE_TRANSITION_CLOSE, android.R.anim.fade_in, android.R.anim.fade_out)
            activity.finish()
        } else {
            activity.finish()
            @Suppress("DEPRECATION")
            activity.overridePendingTransition(android.R.anim.fade_in, android.R.anim.fade_out)
        }
    }
}

/** Who opened this app: [from] is the opener's name ("MR 780"), [model] its discovery model, [host] where to find the device. */
data class Opened(val from: String, val model: String, val host: String?)
