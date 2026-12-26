package com.alemser.sp103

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
import com.alemser.sp103.ui.AmpScreen
import com.alemser.sp103.ui.Faceplate
import com.alemser.sp103.ui.FindScreen
import com.alemser.sp103.ui.Sp103Theme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // The panel is black whatever the phone's theme: light icons on the system bars, always.
        enableEdgeToEdge(SystemBarStyle.dark(Color.TRANSPARENT), SystemBarStyle.dark(Color.TRANSPARENT))
        val opened = Siblings.opened(intent)
        setContent {
            Sp103Theme {
                Faceplate(Modifier.fillMaxSize()) { Root(this, opened) }
            }
        }
    }
}

/**
 * The app is for one amp. The first time, it looks for it on the Wi-Fi (or takes an address typed in) and keeps
 * where it found it; from then on it opens straight on the panel.
 */
@Composable
private fun Root(activity: Activity, opened: Opened?) {
    val context = LocalContext.current
    val prefs = remember { context.getSharedPreferences(PREFS, Context.MODE_PRIVATE) }
    val local = remember { LocalNetwork(context.applicationContext) }
    var host by remember { mutableStateOf(prefs.getString(HOST, null)) }

    fun keep(found: String?) {
        prefs.edit { putString(HOST, found) }
        host = found
    }

    when (val at = host) {
        null -> FindScreen(local, onFound = ::keep)
        else -> AmpScreen(at, local, onLookAgain = { keep(null) }, activity = activity, opened = opened)
    }
}

internal const val PREFS = "sp103"
private const val HOST = "host"
