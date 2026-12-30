package com.alemser.sl3.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.Feed
import com.alemser.sl3.R
import com.alemser.sl3.turntable.Keys
import com.alemser.sl3.turntable.PAUSED
import com.alemser.sl3.turntable.PLAYING
import com.alemser.sl3.turntable.Playing
import com.alemser.sl3.turntable.RETURNING
import com.alemser.sl3.turntable.Remote
import com.alemser.sl3.turntable.SAID
import com.alemser.sl3.turntable.SEARCHING
import com.alemser.sl3.turntable.STARTING
import com.alemser.sl3.turntable.STOPPED
import com.alemser.sl3.turntable.Seeker
import com.alemser.sl3.turntable.Skipper
import com.alemser.sl3.turntable.TurntableState
import kotlinx.coroutines.delay
import java.text.DateFormat
import java.util.Date

/**
 * The turntable from above (Plinth.kt) and, under it, its front edge with the keys in the SL-3's order: the power
 * switch at the left; repeat, cueing, start and stop at the right. What the bridge reads shows on the turntable
 * itself: the record, the arm and its pointer, the words and the side's time on the upper cabinet, the speed by the
 * selector, repeat's lamp. A key is drawn pushed in while it goes out; under the front edge, what the app last sent.
 * Then the stylus's hours (Stylus.kt), when the bridge counts them. [stylusEditor] opens that section's editor, for
 * the pictures. [playing] is what a provider says is on the platter and
 * [seeker] what the app has seen of that side: with them the record's tracks show, and the arm goes to one
 * (RecordSection.kt). [provider] is the name of who names the record, found by the app by itself, and [idle] what it
 * says while it names none.
 */
@Composable
fun TurntableScreen(
    keys: Keys,
    state: TurntableState?,
    feed: Feed,
    remote: Remote,
    modifier: Modifier = Modifier,
    way: Way? = null,
    updates: Updates? = null,
    own: AppUpdates? = null,
    stylusEditor: String? = null,
    playing: Playing? = null,
    seeker: Seeker? = null,
    provider: String? = null,
    idle: String? = null,
) {
    fun reach(key: String) = keys.has(key) && feed is Feed.Live && state?.off != true && remote.pressing == null
    fun key(key: String) = { remote.press(key) }
    val on = feed is Feed.Live && state?.off != true
    val (title, detail) = words(state, feed)

    Column(modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 16.dp)) {
        UpdateStrip(own, updates)
        Nameplate(feed, way)
        Spacer(Modifier.height(18.dp))

        Plinth(state, title, detail, Modifier.fillMaxWidth(), powered = on, time = sideTime(state).takeIf { on })
        Spacer(Modifier.height(12.dp))

        FrontFace(Modifier.fillMaxWidth()) {
            // The keys share the width that is left, in the proportions of the SL-3's own: phones differ in width.
            PowerSwitch(on)
            Spacer(Modifier.width(14.dp))
            CapKey(key(REPEAT), "repeat", Modifier.weight(1f), enabled = reach(REPEAT), held = remote.pressing == REPEAT, led = on && state?.repeat == true)
            Spacer(Modifier.width(8.dp))
            CapKey(key(CUE), "cueing", Modifier.weight(1f), enabled = reach(CUE), held = remote.pressing == CUE)
            Spacer(Modifier.width(8.dp))
            // The arrows are the way each key sends the arm: start towards the spindle, stop back to its rest.
            CapKey(key(START), "◁ start", Modifier.weight(1.5f), enabled = reach(START), held = remote.pressing == START)
            Spacer(Modifier.width(14.dp))
            CapKey(key(STOP), "stop ▷", Modifier.weight(1.15f), enabled = reach(STOP), held = remote.pressing == STOP)
        }
        Spacer(Modifier.height(10.dp))
        Text(said(remote, state, on), Modifier.fillMaxWidth(), style = body(Panel.PrintDim, 12), textAlign = TextAlign.End)
        SpeedSelector(state?.speedSelect.takeIf { on }, ::reach, remote::press)

        // The record, when someone names it, and the arm sent across it: only with the stylus over the record.
        seeker?.note(playing, state)
        val radius = state?.arm?.radiusMm
        val size = state?.record?.sizeCm
        // The arm is sent only over a record. Its buttons stay on the page all the same, as a turntable's own do.
        val overRecord = on && (state?.transport == PLAYING || state?.transport == PAUSED)
        val over = overRecord && state?.arm?.seek == true && radius != null && size != null && remote.pressing == null
        // A step is the turntable's own, a short start or stop with the stylus up: the stylus stays up after it.
        val steps = state?.transport == PAUSED && reach(STEP_IN)
        // The touches of "previous" and "next" add up for a moment, and then the arm makes one journey.
        val skipper = remember(seeker) { Skipper() }
        val target = { way: Int -> if (playing != null && radius != null) skipper.target(seeker?.placed(playing, radius) ?: playing, way) else null }
        var going by remember { mutableStateOf<Int?>(null) }
        var touches by remember { mutableIntStateOf(0) }
        val send by rememberUpdatedState { track: Int ->
            if (over && playing != null && seeker != null) {
                // The first track begins where start puts the stylus down by itself.
                val first = track == 0 && playing.album.sides.getOrNull(playing.side)?.partial == false
                if (first) remote.press(START) else seeker.placeOf(track, playing, size!!, radius!!)?.let(remote::seek)
            }
        }
        LaunchedEffect(touches) {
            val track = going ?: return@LaunchedEffect
            delay(TOUCHES_MS)
            send(track)
            going = null
        }
        RecordSection(
            playing?.takeIf { on },
            reach = { track -> over && playing != null && seeker?.placeOf(track, playing, size!!, radius!!) != null },
            onTrack = { track -> if (over && playing != null) seeker?.placeOf(track, playing, size!!, radius!!)?.let(remote::seek) },
            steps = steps,
            onStep = { way -> remote.press(if (way > 0) STEP_IN else STEP_OUT) },
            searches = overRecord && reach(SEARCH_IN),
            onSearch = { way -> remote.hold(if (way > 0) SEARCH_IN else SEARCH_OUT) },
            onSearchEnd = remote::letGo,
            skips = { way -> over && playing != null && target(way)?.let { seeker?.placeOf(it, playing, size!!, radius!!) } != null },
            onSkip = { way -> if (playing != null) target(way)?.let { skipper.go(it, playing); going = it; touches++ } },
            going = going?.let { playing?.tracks?.getOrNull(it)?.title ?: "the next track" },
            provider = provider.takeIf { on },
            idle = idle.takeIf { on },
        )

        // The bridge knows the hours with the turntable switched off too.
        state?.stylus?.takeIf { feed is Feed.Live }?.let { StylusSection(it, enabled = remote.pressing == null, onSet = remote::stylusHours, opened = stylusEditor) }

        // No answer may be this turntable's ordinary "off": said plainly, not as an alarm.
        if (feed is Feed.Lost) {
            Spacer(Modifier.height(14.dp))
            Text("Switched off, or out of the Wi-Fi's reach. This page comes back by itself when the turntable answers.",
                Modifier.fillMaxWidth(), style = body(Panel.PrintDim, 13), textAlign = TextAlign.Center)
        }
        remote.error?.let {
            Spacer(Modifier.height(14.dp))
            Text(it, Modifier.fillMaxWidth(), style = body(Panel.Alert, 13), textAlign = TextAlign.Center)
        }
        if (updates != null) {
            FirmwareSection(updates)
        } else if (own != null) {
            Text(APP_VERSION, Modifier.padding(top = 32.dp), style = body(Panel.PrintDim, 12))
            LicencesButton()
        }
    }
}

/**
 * What the upper cabinet says: the turntable's mode in one or two words, and under it the record's size and the speed
 * as the turntable found them. Repeat is not said here: its lamp says it, as on the turntable, and half the cabinet's
 * width on a narrow phone has no room for a third word.
 */
fun words(state: TurntableState?, feed: Feed): Pair<String, String?> {
    if (feed is Feed.Lost) return "Off" to "or out of reach"
    if (feed is Feed.Connecting) return "Connecting" to null
    if (state?.off == true) return "Off" to "at its power switch"
    if (state?.known != true) return "On" to "state not read yet"
    val title = when (state.transport) {
        STOPPED -> when (state.record?.on) {
            true -> "Ready"
            false -> "No record"
            null -> "At rest"
        }
        STARTING -> "Starting"
        PLAYING -> "Playing"
        PAUSED -> "Stylus up"
        SEARCHING -> "Searching"
        RETURNING -> "Returning"
        else -> "On"
    }
    val record = state.record?.takeIf { it.on == true }
    val detail = listOfNotNull(
        record?.sizeCm?.let { "$it cm" },
        when (state.speedRpm) { 33 -> "33⅓ rpm"; 45 -> "45 rpm"; else -> null },
    ).joinToString("  ·  ")
    return title to detail.ifEmpty { null }
}

/** How long this side has played, as "12:40"; null at rest or while the bridge doesn't count it. */
fun sideTime(state: TurntableState?): String? {
    val s = state?.media?.elapsedS?.takeIf { state.turning } ?: return null
    return "%d:%02d".format(s / 60, s % 60)
}

/** Under the front edge: what the turntable was last told, and when. */
fun said(remote: Remote, state: TurntableState?, on: Boolean): String =
    remote.last?.let { "Sent ${SAID[it.key] ?: it.key} at ${DateFormat.getTimeInstance(DateFormat.SHORT).format(Date(it.atMs))}" }
        ?: if (!on || state?.known == true) "" else "The turntable doesn't report its state yet"

@Composable
private fun Nameplate(feed: Feed, way: Way?) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(stringResource(R.string.app_name), style = TextStyle(color = Panel.Print, fontSize = 20.sp, letterSpacing = 3.sp))
            Print("DC Servo Automatic Turntable System", size = 8.sp, color = Panel.PrintDim)
        }
        if (way != null) WayChip(way)
        Light(on = feed !is Feed.Connecting, color = if (feed is Feed.Live) Panel.Live else Panel.Alert)
    }
}

/**
 * The other app, one touch away: "‹ MR 780" when the amp's app opened this one (back to it), "MR 780 ›" when this
 * app was started on its own and the amp's app is on the phone (across to it).
 */
data class Way(val name: String, val back: Boolean, val go: () -> Unit)

@Composable
fun WayChip(way: Way) {
    Box(
        Modifier
            .padding(end = 6.dp)
            .clip(RoundedCornerShape(50))
            .background(Color.Black.copy(alpha = 0.08f))
            .clickable(onClickLabel = way.name, onClick = way.go)
            .padding(horizontal = 12.dp, vertical = 7.dp),
    ) {
        Print(if (way.back) "‹  ${way.name}" else "${way.name}  ›", size = 10.sp)
    }
}

/** Chosen: how long the arm waits for another touch of "previous" or "next". */
private const val TOUCHES_MS = 900L

// The keys, by the names the bridge gives them (devices/sl3/docs/plan.md, "What the bridge publishes").
private const val START = "play"
private const val STOP = "stop"
private const val CUE = "cue"
private const val REPEAT = "repeat"
private const val STEP_IN = "step_in"
private const val STEP_OUT = "step_out"
private const val SEARCH_IN = "search_in"
private const val SEARCH_OUT = "search_out"
