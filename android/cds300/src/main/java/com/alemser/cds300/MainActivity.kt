package com.alemser.cds300

import android.app.Activity
import android.content.Context
import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.edit
import com.alemser.amplink.core.LocalNetwork
import com.alemser.amplink.core.Opened
import com.alemser.amplink.core.Siblings
import com.alemser.cds300.player.MODEL
import com.alemser.cds300.ui.DeckTheme
import com.alemser.cds300.ui.Faceplate
import com.alemser.cds300.ui.FindScreen
import com.alemser.cds300.ui.PlayerHost
import com.alemser.cds300.ui.Way

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(SystemBarStyle.dark(Color.TRANSPARENT), SystemBarStyle.dark(Color.TRANSPARENT))
        val opened = Siblings.opened(intent)
        setContent {
            DeckTheme {
                Faceplate(Modifier.fillMaxSize()) { Root(this, opened) }
            }
        }
    }
}

/**
 * The app is for one player. The first time it looks for it on the Wi-Fi and keeps where it found it; opened by the
 * amp's app, it takes the address the amp knows. Then straight to the panel.
 */
@Composable
private fun Root(activity: Activity, opened: Opened?) {
    val context = LocalContext.current
    val prefs = remember { context.getSharedPreferences(PREFS, Context.MODE_PRIVATE) }
    val local = remember { LocalNetwork(context.applicationContext) }
    var host by remember {
        opened?.host?.let { prefs.edit { putString(HOST, it) } }
        mutableStateOf(prefs.getString(HOST, null))
    }
    val way = remember(opened) {
        // The amp whose app opened this one is the amp this device plays into: kept, for the way across to it.
        opened?.model?.takeIf { m -> Siblings.AMPS.any { it.first == m } }?.let { prefs.edit { putString(AMP, it) } }
        wayFor(activity, opened, prefs.getString(AMP, null))
    }

    fun keep(found: String?) {
        prefs.edit { putString(HOST, found) }
        host = found
    }

    when (val at = host) {
        null -> FindScreen(local, onFound = ::keep)
        else -> PlayerHost(at, way, onLookAgain = { keep(null) })
    }
}

/** Back to the app that opened this one; or, started on its own, across to the amp's app when it is on the phone. */
private fun wayFor(activity: Activity, opened: Opened?, lastAmp: String?): Way? {
    if (opened != null) return Way(opened.from, back = true) { Siblings.back(activity) }
    val (amp, name) = Siblings.ampApp(activity, lastAmp) ?: return null
    return Way(name, back = false) { Siblings.open(activity, amp, null, NAME, MODEL) }
}

private const val PREFS = "cds300"
private const val HOST = "host"
private const val NAME = "CD-S300"
private const val AMP = "amp"
