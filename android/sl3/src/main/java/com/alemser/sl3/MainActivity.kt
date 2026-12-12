package com.alemser.sl3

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
import com.alemser.sl3.turntable.MODEL
import com.alemser.sl3.ui.TurntableTheme
import com.alemser.sl3.ui.Faceplate
import com.alemser.sl3.ui.FindScreen
import com.alemser.sl3.ui.TurntableHost
import com.alemser.sl3.ui.Way

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT), SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT))
        val opened = Siblings.opened(intent)
        setContent {
            TurntableTheme {
                Faceplate(Modifier.fillMaxSize()) { Root(this, opened) }
            }
        }
    }
}

/**
 * The app is for one turntable. The first time it looks for it on the Wi-Fi and keeps where it found it; opened by the
 * amp's app, it takes the address the amp knows. Then straight to the turntable.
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
    val way = remember(opened) { wayFor(activity, opened) }

    fun keep(found: String?) {
        prefs.edit { putString(HOST, found) }
        host = found
    }

    when (val at = host) {
        null -> FindScreen(local, onFound = ::keep)
        else -> TurntableHost(at, way, onLookAgain = { keep(null) })
    }
}

/** Back to the app that opened this one; or, started on its own, across to the amp's app when it is on the phone. */
private fun wayFor(activity: Activity, opened: Opened?): Way? = when {
    opened != null -> Way(opened.from, back = true) { Siblings.back(activity) }
    Siblings.installed(activity, AMP) -> Way(AMP_NAME, back = false) { Siblings.open(activity, AMP, null, NAME, MODEL) }
    else -> null
}

private const val PREFS = "sl3"
private const val HOST = "host"
private const val NAME = "SL-3"
private const val AMP = "mr780"
private const val AMP_NAME = "MR 780"
