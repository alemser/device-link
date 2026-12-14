package com.alemser.amplink.core

import android.content.Context
import androidx.core.content.edit

/**
 * The Oceanos on this Wi-Fi, for a source's app (AmpGate.kt): found by their announcements while the app is on show
 * ([watch], over [OceanoFinder]) and kept between runs, so a play right after the app opens doesn't wait for the
 * Wi-Fi's announcements. Only asked when the amp is on another input ([heard]); there is nothing to set.
 */
class OceanoBook(context: Context, private val listener: OceanoListener = OceanoListener()) {
    private val prefs = context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
    private val finder = OceanoFinder(context.applicationContext) { listener.isOceano(it) }
    private val found = prefs.getString(KEY, null).orEmpty().split(' ').filter { it.isNotEmpty() }.toMutableList()

    /** Listens for Oceanos until cancelled: call it while the app is on show. */
    suspend fun watch(): Nothing = finder.watch { base ->
        synchronized(found) {
            if (base !in found) {
                found += base
                // A board that moved leaves its old address behind: each costs a timeout when asked, so few are kept.
                while (found.size > MAX) found.removeAt(0)
                prefs.edit { putString(KEY, found.joinToString(" ")) }
            }
        }
    }

    /** What the Oceano that listens to the amp of [ask] hears. */
    suspend fun heard(ask: Ask): Heard = listener.heard(synchronized(found) { found.toList() }, ask.amp.host)

    private companion object {
        const val PREFS = "oceanos"
        const val KEY = "oceanos"
        const val MAX = 3
    }
}
