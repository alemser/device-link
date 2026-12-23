package com.alemser.kx393.ui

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
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.Updates
import com.alemser.kx393.deck.DeckState
import com.alemser.kx393.deck.Keys
import com.alemser.kx393.deck.Remote
import com.alemser.kx393.deck.SAID
import java.text.DateFormat
import java.util.Date

/**
 * The deck's front panel: STANDBY/ON beside the cassette door, the display, then the keys as the KX-393 groups them
 * at its right (□ ▷, intro scan, ◁◁ ▷▷, REC/PAUSE and MUTE), and the counter's reset. What the bridge reads of the
 * deck shows in four places: the lamp under the key of the mode it is in (and under STANDBY/ON while it is on), the
 * cassette's hubs turning, the counter, and the mode's symbol in the display; under it, what the app last sent.
 */
@Composable
fun DeckScreen(
    keys: Keys,
    state: DeckState?,
    feed: Feed,
    remote: Remote,
    modifier: Modifier = Modifier,
    way: Way? = null,
    updates: Updates? = null,
    holdLine: String? = null,
) {
    fun reach(key: String) = keys.has(key) && feed is Feed.Live && remote.pressing == null
    fun key(key: String) = { remote.press(key) }
    val mode = state?.transport?.takeIf { state.on }
    /** The lamp under [key]: the key going out now, or the mode the deck is in. */
    fun lamp(key: String, vararg modes: String) = remote.pressing == key || mode in modes

    Column(modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 16.dp)) {
        updates?.let { UpdateStrip(it) }
        Nameplate(feed, way)
        Spacer(Modifier.height(20.dp))

        Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
            DeckKey(key(POWER), Modifier.width(84.dp), words = "Standby/On", enabled = reach(POWER), height = 50.dp,
                marked = remote.pressing == POWER || state?.on == true)
            CassetteDoor(Modifier.weight(1f).height(108.dp), turning = TURNS[mode] ?: 0f)
        }
        Spacer(Modifier.height(18.dp))

        Glass(Modifier.fillMaxWidth()) {
            Display(state, Modifier.padding(horizontal = 16.dp, vertical = 16.dp), powered = state?.on != false)
        }
        Spacer(Modifier.height(8.dp))
        if (state?.hold != null && holdLine != null) {
            HoldLine(holdLine)
        } else {
            Text(said(remote, state), Modifier.fillMaxWidth(), style = body(Panel.PrintDim, 12), textAlign = TextAlign.End)
        }

        Section("Transport")
        Pair({ DeckKey(key(STOP), it, symbol = Symbol.STOP, enabled = reach(STOP), marked = remote.pressing == STOP) },
            { DeckKey(key(PLAY), it, symbol = Symbol.PLAY, enabled = reach(PLAY), marked = lamp(PLAY, "playing", "recording")) })
        Pair({ DeckKey(key(INTRO_BACK), it, words = "◁ Intro scan", enabled = reach(INTRO_BACK), marked = remote.pressing == INTRO_BACK) },
            { DeckKey(key(INTRO_FORWARD), it, words = "Intro scan ▷", enabled = reach(INTRO_FORWARD), marked = remote.pressing == INTRO_FORWARD) })
        Pair({ DeckKey(key(REWIND), it, symbol = Symbol.REWIND, enabled = reach(REWIND), marked = lamp(REWIND, "rewinding", "winding")) },
            { DeckKey(key(FAST_FORWARD), it, symbol = Symbol.FAST_FORWARD, enabled = reach(FAST_FORWARD), marked = lamp(FAST_FORWARD, "fast_forward", "winding")) })
        Pair({ DeckKey(key(PREVIOUS), it, symbol = Symbol.PREVIOUS, enabled = reach(PREVIOUS), marked = remote.pressing == PREVIOUS) },
            { DeckKey(key(NEXT), it, symbol = Symbol.NEXT, enabled = reach(NEXT), marked = remote.pressing == NEXT) })
        Hint("The last pair searches for the gap between songs")

        Section("Record")
        Pair({ DeckKey(key(RECORD), it, words = "Rec/Pause", wordColour = Panel.Rec, enabled = reach(RECORD), marked = lamp(RECORD, "rec_pause", "recording")) },
            { DeckKey(key(REC_MUTE), it, words = "Rec mute", enabled = reach(REC_MUTE), marked = remote.pressing == REC_MUTE) })
        Hint("Not tried on the deck yet: try them first with a tape you can record over")

        Section("Counter")
        Row(Modifier.fillMaxWidth()) {
            DeckKey(key(COUNTER_RESET), Modifier.width(120.dp), words = "Reset", enabled = reach(COUNTER_RESET), marked = remote.pressing == COUNTER_RESET)
        }

        AmpTalk(remote)
        val trouble = remote.error ?: (feed as? Feed.Lost)?.let { "Not connected: ${it.why}. Trying again…" }
        if (trouble != null) {
            Spacer(Modifier.height(18.dp))
            Text(trouble, Modifier.fillMaxWidth(), style = body(Panel.Alert, 13), textAlign = TextAlign.Center)
        }
        updates?.let { FirmwareSection(it) }
    }
}

/** How fast the cassette's hubs turn in each mode, in degrees a second; a wind of unknown direction turns forward. */
private val TURNS = mapOf("playing" to 90f, "recording" to 90f, "fast_forward" to 900f, "winding" to 900f, "rewinding" to -900f)

/** Under the display: what the deck was last told, and when. */
fun said(remote: Remote, state: DeckState?): String = remote.last?.let { "Sent ${SAID[it.key] ?: it.key} at ${DateFormat.getTimeInstance(DateFormat.SHORT).format(Date(it.atMs))}" }
    ?: if (state?.known == true) "" else "The deck doesn't report its state yet"

/** Two keys side by side, as the deck pairs them. */
@Composable
private fun Pair(left: @Composable (Modifier) -> Unit, right: @Composable (Modifier) -> Unit) {
    Row(Modifier.fillMaxWidth().padding(bottom = 10.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        left(Modifier.weight(1f))
        right(Modifier.weight(1f))
    }
}

@Composable
private fun Nameplate(feed: Feed, way: Way?) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text("KX-393", style = TextStyle(color = Panel.Print, fontSize = 20.sp, letterSpacing = 3.sp))
            Print("Natural Sound Stereo Cassette Deck", size = 8.sp, color = Panel.PrintDim)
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
            .background(Color.White.copy(alpha = 0.06f))
            .clickable(onClickLabel = way.name, onClick = way.go)
            .padding(horizontal = 12.dp, vertical = 7.dp),
    ) {
        Print(if (way.back) "‹  ${way.name}" else "${way.name}  ›", size = 10.sp)
    }
}

/**
 * The cassette door: smoked glass over a cassette, its two hubs and the tape between them. The hubs turn at
 * [turning] degrees a second (0: still), as the bridge reads the deck; whether there is a tape it cannot tell.
 */
@Composable
private fun CassetteDoor(modifier: Modifier, turning: Float = 0f) {
    var angle by remember { mutableFloatStateOf(0f) }
    LaunchedEffect(turning) {
        if (turning == 0f) return@LaunchedEffect
        var last = withFrameNanos { it }
        while (true) {
            val now = withFrameNanos { it }
            angle = (angle + turning * (now - last) / 1e9f) % 360f
            last = now
        }
    }
    Canvas(modifier.clip(RoundedCornerShape(4.dp)).background(Color(0xFF0B0B0C))) {
        val w = size.width
        val h = size.height
        // The door's frame, and the window cut in it.
        drawRect(Brush.verticalGradient(listOf(Color(0xFF1A1A1C), Color(0xFF0E0E10))))
        val win = Offset(w * 0.12f, h * 0.16f)
        val winSize = Size(w * 0.76f, h * 0.46f)
        // The cassette behind it: its shell, the label band and the tape window with the two hubs.
        drawRoundRect(Color(0xFF151517), win, winSize, CornerRadius(4.dp.toPx()))
        val tape = Offset(w * 0.3f, h * 0.27f)
        val tapeSize = Size(w * 0.4f, h * 0.24f)
        drawRoundRect(Color(0xFF060606), tape, tapeSize, CornerRadius(3.dp.toPx()))
        drawRect(Color(0xFF2C1A10), Offset(tape.x, tape.y + tapeSize.height * 0.62f), Size(tapeSize.width, tapeSize.height * 0.2f))
        val r = tapeSize.height * 0.42f
        hub(Offset(tape.x + tapeSize.width * 0.2f, tape.y + tapeSize.height / 2), r, angle)
        hub(Offset(tape.x + tapeSize.width * 0.8f, tape.y + tapeSize.height / 2), r, angle)
        // Smoked glass and its reflection.
        drawRoundRect(Color.Black.copy(alpha = 0.35f), win, winSize, CornerRadius(4.dp.toPx()))
        drawRoundRect(Color(0xFF34343A), win, winSize, CornerRadius(4.dp.toPx()), style = Stroke(1.dp.toPx()))
        drawLine(Color.White.copy(alpha = 0.07f), Offset(win.x + winSize.width * 0.55f, win.y), Offset(win.x + winSize.width * 0.35f, win.y + winSize.height), w * 0.03f)
        // The little head-stabilizer wedge printed under the window.
        val y = h * 0.78f
        drawLine(Panel.PrintDim, Offset(w * 0.42f, y), Offset(w * 0.58f, y - h * 0.04f), 1.dp.toPx())
        drawLine(Panel.PrintDim, Offset(w * 0.42f, y), Offset(w * 0.58f, y), 1.dp.toPx())
        drawLine(Panel.PrintDim, Offset(w * 0.58f, y - h * 0.04f), Offset(w * 0.58f, y), 1.dp.toPx())
    }
}

/** A reel hub: a white ring with its six teeth. */
private fun DrawScope.hub(at: Offset, r: Float, angle: Float = 0f) {
    drawCircle(Color(0xFFBDBDC2), r, at, style = Stroke(r * 0.22f))
    for (i in 0 until 6) {
        rotate(i * 60f - angle, at) { drawLine(Color(0xFFBDBDC2), Offset(at.x, at.y - r * 0.85f), Offset(at.x, at.y - r * 0.5f), r * 0.18f) }
    }
}

@Composable
private fun Section(title: String) {
    Spacer(Modifier.height(24.dp))
    Print(title, color = Panel.PrintDim)
    Box(Modifier.padding(top = 6.dp, bottom = 12.dp).fillMaxWidth().height(1.dp).background(Panel.GlassEdge))
}

@Composable
private fun Hint(text: String) {
    Text(text, Modifier.fillMaxWidth(), style = body(Panel.PrintOff, 11), textAlign = TextAlign.Center)
}

// The keys, by the names the bridge gives them (devices/kx393/firmware/device.py).
private const val POWER = "power_toggle"
private const val PLAY = "play"
private const val STOP = "stop"
private const val REWIND = "rewind"
private const val FAST_FORWARD = "fast_forward"
private const val PREVIOUS = "previous"
private const val NEXT = "next"
private const val INTRO_BACK = "intro_scan_back"
private const val INTRO_FORWARD = "intro_scan_forward"
private const val RECORD = "record"
private const val REC_MUTE = "rec_mute"
private const val COUNTER_RESET = "counter_reset"
