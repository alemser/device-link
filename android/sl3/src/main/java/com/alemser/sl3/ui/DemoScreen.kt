package com.alemser.sl3.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.LocalNetwork
import com.alemser.sl3.turntable.Demo
import com.alemser.sl3.turntable.Listening
import com.alemser.sl3.turntable.Playing
import com.alemser.sl3.turntable.STOPPED
import com.alemser.sl3.turntable.Remote
import com.alemser.sl3.turntable.STOPPED
import com.alemser.sl3.turntable.Seeker
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject

/**
 * The app over the turntable inside it (turntable/Demo.kt), for seeing it with no SL-3 on the Wi-Fi. The demo runs
 * only while the app is on show, and keeps the screen on while its record turns. It keeps asking the Wi-Fi for the real turntable, without leaving by itself: when one
 * answers, the plate at the top offers it ([onFound] with its address).
 */
@Composable
fun DemoHost(local: LocalNetwork, way: Way?, own: AppUpdates?, listening: Listening?, onLeave: () -> Unit, onFound: (String) -> Unit) {
    val demo = remember { Demo() }
    var found by remember { mutableStateOf<String?>(null) }
    val owner = LocalLifecycleOwner.current
    LaunchedEffect(demo, owner) {
        owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            launch { found = find(local, LOOK_REST_MS) }
            demo.run()
        }
    }
    // A side is minutes with nothing to touch, and the demo stops with the screen: the phone stays awake while the
    // demo's record turns, and sleeps as usual with the arm on its rest. The real turntable's page leaves it alone.
    val view = LocalView.current
    val turning = demo.state.turning
    DisposableEffect(view, turning) {
        view.keepScreenOn = turning
        onDispose { view.keepScreenOn = false }
    }
    val scope = rememberCoroutineScope()
    val remote = remember(demo) { Remote(demo, scope) }
    DemoScreen(demo, remote, Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding().imePadding(), way, found?.let { { onFound(it) } }, onLeave, own,
        real = listening?.live(), provider = PROVIDER.takeIf { listening?.answer != null }, idle = listening?.answer?.says,
    )
}

/**
 * [onOpen] is there once the real turntable has answered. [real] is the record a real provider names in the house,
 * if any: the demo takes it for its own platter in place of its made-up one, so that the tracks touched are the
 * record's. With the demo's arm on its rest the page shows what the house is hearing; once the demo's stylus is down,
 * the place in the record is the demo's.
 */
@Composable
fun DemoScreen(
    demo: Demo,
    remote: Remote,
    modifier: Modifier = Modifier,
    way: Way? = null,
    onOpen: (() -> Unit)? = null,
    onLeave: () -> Unit = {},
    own: AppUpdates? = null,
    real: Playing? = null,
    provider: String? = null,
    idle: String? = null,
) {
    val seeker = remember(demo) { Seeker() }
    val resting = demo.state.transport == STOPPED
    LaunchedEffect(demo, real?.album, real?.side, resting) { demo.lend(real?.album, real?.side ?: 0) }
    TurntableScreen(
        Demo.KEYS, demo.state, LIVE, remote, modifier, way, own = own, above = { DemoPlate(demo, onOpen, onLeave) },
        playing = demo.playing ?: real, seeker = seeker, provider = provider, idle = idle.takeIf { real == null },
    )
}

/**
 * Says this is not the turntable, in a place nobody misses, and holds what a hand does and no key can: what is on the
 * platter. A record is changed with the arm on its rest, here as on the turntable.
 */
@Composable
private fun DemoPlate(demo: Demo, onOpen: (() -> Unit)?, onLeave: () -> Unit) {
    val record = demo.state.record
    val atRest = demo.state.transport == STOPPED
    Plate(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(start = 14.dp, end = 8.dp, top = 8.dp, bottom = 10.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Print("Demo", size = 11.sp)
                    Text(if (onOpen == null) "No turntable here: one inside the app." else "Your SL-3 answered on the Wi-Fi.", style = body(Panel.PrintDim, 12))
                }
                if (onOpen == null) Chip("Leave", true, onClick = onLeave) else Chip("Open it", true, strong = true, onClick = onOpen)
            }
            Spacer(Modifier.height(8.dp))
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Print("Platter", Modifier.padding(end = 4.dp), size = 9.sp, color = Panel.PrintDim)
                PLATTER.forEach { (words, size) ->
                    val on = if (size == null) record?.on == false else record?.sizeCm == size
                    Chip(words, enabled = atRest || on, strong = on) { demo.place(size) }
                }
            }
        }
    }
    Spacer(Modifier.height(16.dp))
}

/** What a hand can put on the demo's platter: an LP, a single (45 rpm, with its adaptor) or nothing. */
private val PLATTER = listOf("30 cm" to 30, "17 cm" to 17, "Empty" to null)

/** The demo's turntable always answers. */
private val LIVE = Feed.Live(JsonObject(emptyMap()))

/** Chosen: slower than the first search, the demo may stay open for a long time. */
private const val LOOK_REST_MS = 10_000L
