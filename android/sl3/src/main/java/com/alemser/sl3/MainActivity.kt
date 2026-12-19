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
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.edit
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import com.alemser.amplink.core.LocalNetwork
import com.alemser.amplink.core.OceanoFinder
import com.alemser.amplink.core.Opened
import com.alemser.amplink.core.Siblings
import com.alemser.sl3.turntable.Listening
import com.alemser.sl3.turntable.MODEL
import com.alemser.sl3.turntable.OceanoProvider
import com.alemser.sl3.ui.AppUpdates
import com.alemser.sl3.ui.DemoHost
import com.alemser.sl3.ui.TurntableTheme
import com.alemser.sl3.ui.Faceplate
import com.alemser.sl3.ui.FindScreen
import com.alemser.sl3.ui.TurntableHost
import com.alemser.sl3.ui.Way
import kotlinx.coroutines.launch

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
 * amp's app, it takes the address the amp knows. Then straight to the turntable. With no turntable yet, the search
 * offers the demo: the app over a turntable inside it (ui/DemoScreen.kt).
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
    // The demo is kept too, so the app opens on it until the turntable is there; the amp's app opening this one for
    // a turntable it found ends it.
    var demo by remember {
        if (opened?.host != null) prefs.edit { remove(DEMO) }
        mutableStateOf(prefs.getBoolean(DEMO, false))
    }
    // The amp this device plays into, for the way across to it: the one whose app opened this one, until the amps
    // themselves say which of them is linked to the device (core AmpGate). Kept, for when none answers.
    var amp by remember { mutableStateOf(prefs.getString(AMP, null)) }

    fun playsInto(model: String) {
        if (Siblings.AMPS.none { it.first == model }) return
        prefs.edit { putString(AMP, model) }
        amp = model
    }
    LaunchedEffect(opened) { opened?.let { playsInto(it.model) } }
    val way = remember(opened, amp) { wayFor(activity, opened, amp) }

    fun keep(found: String?) {
        prefs.edit { putString(HOST, found) }
        host = found
    }

    fun show(on: Boolean) {
        prefs.edit { putBoolean(DEMO, on) }
        demo = on
    }

    // The app's own update is looked for whatever page is up: it needs GitHub, not the turntable.
    val scope = rememberCoroutineScope()
    val own = remember { AppUpdates(scope) }
    val owner = LocalLifecycleOwner.current
    LaunchedEffect(own, owner) { owner.repeatOnLifecycle(Lifecycle.State.STARTED) { own.look() } }

    // The "now playing" provider: the Oceanos on this Wi-Fi, found by their announcements and asked, while the app is
    // on show and a turntable's page is up. Nothing to set.
    val listening = remember {
        Listening(prefs.getString(OCEANOS, null).orEmpty().split(' ').filter { it.isNotEmpty() }, save = { prefs.edit { putString(OCEANOS, it.joinToString(" ")) } })
    }
    val finder = remember { OceanoFinder(context.applicationContext) { OceanoProvider(it).isThere() } }

    val at = host
    if (demo || at != null) {
        LaunchedEffect(listening, owner) {
            owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                launch { finder.watch(listening::found) }
                listening.run()
            }
        }
    }
    when {
        demo -> DemoHost(local, way, own, listening, onLeave = { show(false) }, onFound = { keep(it); show(false) })
        at == null -> FindScreen(local, own, onFound = ::keep, onDemo = { show(true) })
        else -> TurntableHost(at, way, own, listening, onAmp = ::playsInto, onLookAgain = { keep(null) })
    }
}

/** Back to the app that opened this one; or, started on its own, across to the amp's app when it is on the phone. */
private fun wayFor(activity: Activity, opened: Opened?, lastAmp: String?): Way? {
    if (opened != null) return Way(opened.from, back = true) { Siblings.back(activity) }
    val (amp, name) = Siblings.ampApp(activity, lastAmp) ?: return null
    return Way(name, back = false) { Siblings.open(activity, amp, null, NAME, MODEL) }
}

private const val PREFS = "sl3"
private const val HOST = "host"
private const val DEMO = "demo"
private const val OCEANOS = "oceanos"
private const val NAME = "SL-3"
private const val AMP = "amp"
