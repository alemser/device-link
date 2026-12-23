package com.alemser.cds300.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.Updates
import com.alemser.cds300.player.Player
import com.alemser.cds300.player.PlayerState
import com.alemser.cds300.player.Remote
import com.alemser.cds300.player.clock

/**
 * The player's front panel, top to bottom as on the CD-S300: the tray with its eject key, the display under it, the
 * transport keys, then what the panel doesn't have room for: the disc's tracks to touch and the remote's play modes.
 * [state] is null while nothing is known; the display is then dark and nothing is shown as stopped.
 */
@Composable
fun PlayerScreen(
    player: Player,
    state: PlayerState?,
    feed: Feed,
    remote: Remote,
    modifier: Modifier = Modifier,
    way: Way? = null,
    updates: Updates? = null,
    holdLine: String? = null,
) {
    fun reach(key: String) = player.has(key) && feed is Feed.Live && remote.pressing == null

    Column(modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 16.dp)) {
        updates?.let { UpdateStrip(it) }
        Nameplate(feed, way)
        Spacer(Modifier.height(22.dp))
        Tray(open = state?.open == true, onEject = { remote.press(EJECT) }, enabled = reach(EJECT))
        Spacer(Modifier.height(14.dp))
        Glass(Modifier.fillMaxWidth()) {
            Display(
                state?.lcd?.firstOrNull().orEmpty(), state?.lit.orEmpty(),
                Modifier.padding(horizontal = 16.dp, vertical = 18.dp), powered = state?.on == true,
            )
        }
        Spacer(Modifier.height(8.dp))
        if (state?.hold != null && holdLine != null) {
            HoldLine(holdLine)
        } else {
            Text(summary(state), Modifier.fillMaxWidth(), style = body(Deck.PrintDim, 12), textAlign = TextAlign.End)
        }
        Spacer(Modifier.height(22.dp))

        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.Bottom) {
            DeckKey({ remote.press(PREVIOUS) }, symbol = Symbol.PREVIOUS, enabled = reach(PREVIOUS), onLong = { remote.press(REWIND) },
                marked = remote.pressing == PREVIOUS || remote.pressing == REWIND, width = 50.dp)
            DeckKey({ remote.press(NEXT) }, symbol = Symbol.NEXT, enabled = reach(NEXT), onLong = { remote.press(FAST_FORWARD) },
                marked = remote.pressing == NEXT || remote.pressing == FAST_FORWARD, width = 50.dp)
            DeckKey({ remote.press(PLAY) }, symbol = Symbol.PLAY, enabled = reach(PLAY), tall = true, marked = state?.playing == true)
            DeckKey({ remote.press(PAUSE) }, symbol = Symbol.PAUSE, enabled = reach(PAUSE), tall = true, marked = state?.paused == true)
            DeckKey({ remote.press(STOP) }, symbol = Symbol.STOP, enabled = reach(STOP), tall = true, marked = state?.stopped == true)
        }
        Hint("Hold ⏮ or ⏭ to search within the track")
        AmpTalk(remote)

        val tracks = state?.disc?.tracks
        if (tracks != null && tracks > 0) {
            Section("Disc")
            Tracks(tracks, state.media.track, enabled = feed is Feed.Live && remote.pressing == null, onPick = remote::play)
        }

        Section("Play modes")
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            MODES.forEach { (key, word) -> DeckKey({ remote.press(key) }, word = word, enabled = reach(key), width = 50.dp, marked = remote.pressing == key) }
        }
        Spacer(Modifier.height(14.dp))
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            PANEL_KEYS.forEach { (key, word) -> DeckKey({ remote.press(key) }, word = word, enabled = reach(key), width = 70.dp, marked = remote.pressing == key) }
        }

        val trouble = remote.error ?: (feed as? Feed.Lost)?.let { "Not connected: ${it.why}. Trying again…" }
        if (trouble != null) {
            Spacer(Modifier.height(18.dp))
            Text(trouble, Modifier.fillMaxWidth(), style = body(Deck.Alert, 13), textAlign = TextAlign.Center)
        }
        updates?.let { FirmwareSection(it) }
    }
}

/** Under the display, in words: where the disc is, what the display shows only one way at a time. */
fun summary(state: PlayerState?): String {
    val tracks = state?.disc?.tracks
    val total = clock(state?.disc?.totalS)
    val disc = if (tracks != null) "$tracks tracks · $total" else ""
    return when (state?.transport) {
        null -> ""
        "open" -> "Tray open"
        "loading" -> "Reading the disc…"
        "playing", "paused" -> listOfNotNull(
            state.media.track?.let { if (tracks != null) "Track $it of $tracks" else "Track $it" },
            total.takeIf { it.isNotEmpty() }?.let { "disc $it" },
        ).joinToString(" · ")
        else -> disc
    }
}

/**
 * The top of the panel: the way back to (or across to) the amp's app, the model's printing, and the light that says
 * whether the app is in touch with the player.
 */
@Composable
private fun Nameplate(feed: Feed, way: Way?) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text("CD-S300", style = TextStyle(color = Deck.Print, fontSize = 20.sp, fontWeight = FontWeight.Normal, letterSpacing = 3.sp))
            Print("Natural Sound Compact Disc Player", size = 8.sp, color = Deck.PrintDim)
        }
        if (way != null) WayChip(way)
        Light(on = feed !is Feed.Connecting, color = if (feed is Feed.Live) Deck.Live else Deck.Alert)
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
            .background(Color.White.copy(alpha = 0.06f))
            .clickable(onClickLabel = way.name, onClick = way.go)
            .padding(horizontal = 12.dp, vertical = 7.dp),
    ) {
        Print(if (way.back) "‹  ${way.name}" else "${way.name}  ›", size = 10.sp)
    }
}

/** The tray: a long dark slot with the eject key at its right end. Open, the disc's edge shows in it. */
@Composable
private fun Tray(open: Boolean, onEject: () -> Unit, enabled: Boolean) {
    Row(Modifier.fillMaxWidth().height(30.dp), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        Box(Modifier.weight(1f).height(30.dp).clip(RoundedCornerShape(2.dp)).background(Deck.Slot)) {
            Canvas(Modifier.fillMaxWidth().height(30.dp)) {
                drawRect(Brush.verticalGradient(listOf(Color(0xFF2A2B2F), Color(0xFF16171A))),
                    Offset(2.dp.toPx(), 2.dp.toPx()), size.copy(width = size.width - 4.dp.toPx(), height = size.height - 4.dp.toPx()))
                if (open) {
                    // Out of the slot: the tray's dark well, and the arc of a disc catching the light.
                    drawRect(Color(0xFF060607), Offset(size.width * 0.18f, 3.dp.toPx()),
                        size.copy(width = size.width * 0.64f, height = size.height - 6.dp.toPx()))
                    drawArc(
                        Brush.sweepGradient(listOf(Color(0xFFB8C4D8), Color(0xFFE6D2F0), Color(0xFFBFE8E0), Color(0xFFB8C4D8))),
                        200f, 140f, useCenter = false,
                        topLeft = Offset(size.width * 0.28f, 6.dp.toPx()),
                        size = androidx.compose.ui.geometry.Size(size.width * 0.44f, size.width * 0.44f),
                        style = androidx.compose.ui.graphics.drawscope.Stroke(3.dp.toPx()),
                    )
                }
            }
        }
        Box(
            Modifier.width(74.dp).height(30.dp).clip(RoundedCornerShape(2.dp)).background(Deck.Key)
                .clickable(enabled = enabled, onClickLabel = Symbol.EJECT.label, onClick = onEject),
            contentAlignment = Alignment.Center,
        ) {
            Canvas(Modifier.size(14.dp, 11.dp)) { drawSymbol(Symbol.EJECT, if (enabled) Deck.Print else Deck.PrintOff) }
        }
    }
}

/** The disc's tracks, numbered as on the display, six to a row: touch one to play it (the remote's number keys). */
@Composable
private fun Tracks(count: Int, current: Int?, enabled: Boolean, onPick: (Int) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        (1..count).chunked(PER_ROW).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                for (n in row) {
                    val here = n == current
                    Glass(
                        Modifier.weight(1f).height(40.dp).clickable(enabled = enabled, onClickLabel = "Track $n") { onPick(n) },
                        corner = 4.dp,
                    ) {
                        Text(
                            "%02d".format(n), Modifier.align(Alignment.Center),
                            style = TextStyle(color = if (here) Deck.Ink else Deck.PrintDim, fontSize = 16.sp,
                                fontWeight = if (here) FontWeight.Medium else FontWeight.Light, letterSpacing = 1.sp),
                        )
                        if (here) Light(on = true, color = Deck.Ink, modifier = Modifier.align(Alignment.TopEnd), size = 3.dp)
                    }
                }
                repeat(PER_ROW - row.size) { Spacer(Modifier.weight(1f)) }
            }
        }
    }
}

private const val PER_ROW = 6

@Composable
internal fun Section(title: String) {
    Spacer(Modifier.height(28.dp))
    Print(title, color = Deck.PrintDim)
    Box(Modifier.padding(top = 6.dp, bottom = 14.dp).fillMaxWidth().height(1.dp).background(Deck.GlassEdge))
}

@Composable
private fun Hint(text: String) {
    Spacer(Modifier.height(6.dp))
    Text(text, Modifier.fillMaxWidth(), style = body(Deck.PrintOff, 11), textAlign = TextAlign.Center)
}

// The keys, by the names the bridge gives them (devices/cds300/firmware/ir_codes.py).
private const val PREVIOUS = "previous"
private const val NEXT = "next"
private const val REWIND = "rewind"
private const val FAST_FORWARD = "fast_forward"
private const val PLAY = "play"
private const val PAUSE = "pause"
private const val STOP = "stop"
private const val EJECT = "eject"

/** The remote's play-mode keys, under the panel's own words for them. */
private val MODES = listOf("repeat" to "Repeat", "shuffle" to "Random", "repeat_a_b" to "A–B", "display" to "Time", "dimmer" to "Dimmer")

/** The keys on the panel's left side (the power key is a mains switch: no app reaches it). */
private val PANEL_KEYS = listOf("cd_usb" to "CD/USB", "pure_direct" to "Pure Direct", "folder_down" to "Folder −", "folder_up" to "Folder +")
