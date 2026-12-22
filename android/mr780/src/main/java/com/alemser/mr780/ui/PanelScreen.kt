package com.alemser.mr780.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.Feed
import com.alemser.mr780.amp.Amp
import com.alemser.mr780.amp.AmpState
import com.alemser.mr780.amp.Heat
import com.alemser.mr780.amp.Remote
import com.alemser.mr780.amp.TRANSPORT_INPUTS
import com.alemser.mr780.amp.TUNER_INPUTS
import com.alemser.mr780.amp.Limits
import com.alemser.mr780.amp.Owner
import com.alemser.mr780.amp.heat
import java.util.Locale

/**
 * The amp's front panel: the glass with the display and the valves, the volume knob, and the buttons under their
 * printing. [state] is null while nothing is known (not connected yet, or the connection lost): the panel is then
 * drawn dark, and nothing is shown as off.
 */
@Composable
fun PanelScreen(
    amp: Amp,
    state: AmpState?,
    feed: Feed,
    remote: Remote,
    owner: Owner,
    sleep: Sleep,
    onInputs: () -> Unit,
    onValves: () -> Unit,
    modifier: Modifier = Modifier,
    linked: String? = null,
    updates: Updates? = null,
    onOpenLinked: (() -> Unit)? = null,
    back: Pair<String, () -> Unit>? = null,
) {
    // In standby the amp takes the power key only; with the state unknown everything stays in reach.
    val awake = state?.standby != true
    fun reach(key: String) = amp.has(key) && feed is Feed.Live && remote.pressing == null

    Column(
        modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 18.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        updates?.let { UpdateStrip(it) }
        Nameplate(feed, back)
        Spacer(Modifier.height(16.dp))
        Window(amp, state, owner.settings?.temperature ?: Limits(), onValves)
        Spacer(Modifier.height(26.dp))

        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.SpaceBetween) {
            val volume = amp.hasVolume && feed is Feed.Live && awake
            PanelButton("", { remote.turn(-1) }, enabled = volume, glyph = "−")
            VolumeKnob(
                volumeDb = state?.volumeDb,
                muted = state?.muted == true,
                pending = remote.pendingVolume,
                enabled = volume,
                onTurn = remote::turn,
                modifier = Modifier.weight(1f).padding(horizontal = 6.dp),
            )
            PanelButton("", { remote.turn(1) }, enabled = volume, glyph = "+")
        }
        Spacer(Modifier.height(26.dp))

        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.Top) {
            PanelButton("On/Stby", { remote.press(POWER) }, enabled = reach(POWER), lit = state?.on == true, light = Panel.PowerLight)
            PanelButton("Mute", { remote.press(MUTE) }, enabled = reach(MUTE) && awake, lit = state?.muted == true, light = Panel.Amber)
            PanelButton("Direct", { remote.press(DIRECT) }, enabled = reach(DIRECT) && awake, lit = state?.direct == true)
            PanelButton("Dim", { remote.press(DIM) }, enabled = reach(DIM) && awake)
            PanelButton("Mono", { remote.press(MONO) }, enabled = reach(MONO) && awake)
        }
        Spacer(Modifier.height(24.dp))

        Source(amp, state, owner, linked, enabled = feed is Feed.Live && remote.pressing == null && awake, remote, onInputs, onOpenLinked)
        val input = state?.inputId
        if (input != null && awake) {
            if (input in TRANSPORT_INPUTS) KeyPair(remote, "Track", PREVIOUS, NEXT, ::reach)
            if (input in TUNER_INPUTS) KeyPair(remote, "Tuning", TUNE_DOWN, TUNE_UP, ::reach)
        }

        SleepControl(sleep, enabled = feed is Feed.Live && state?.on == true)

        val trouble = remote.error ?: (feed as? Feed.Lost)?.let { "Not connected: ${it.why}. Trying again…" }
        if (trouble != null) {
            Spacer(Modifier.height(18.dp))
            Text(trouble, style = TextStyle(color = Panel.Alert, fontSize = 13.sp), textAlign = TextAlign.Center)
        }
    }
}

/** The printing at the top of the panel, and the light that says whether the app is in touch with the amp. */
@Composable
private fun Nameplate(feed: Feed, back: Pair<String, () -> Unit>?) {
    if (back != null) {
        Row(Modifier.fillMaxWidth().padding(bottom = 12.dp)) {
            Box(
                Modifier.clip(RoundedCornerShape(50)).background(Color.White.copy(alpha = 0.06f))
                    .clickable(onClickLabel = back.first, onClick = back.second).padding(horizontal = 12.dp, vertical = 7.dp),
            ) { Print("‹  ${back.first}", size = 10.sp) }
        }
    }
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text("MR 780", style = TextStyle(color = Panel.Print, fontSize = 19.sp, fontWeight = FontWeight.SemiBold, letterSpacing = 3.sp))
        Spacer(Modifier.width(12.dp))
        Print("Stereophonic Tube Receiver", Modifier.weight(1f), size = 9.sp, color = Panel.PrintDim)
        Light(
            on = feed !is Feed.Connecting,
            color = if (feed is Feed.Live) Panel.PowerLight else Panel.Alert,
        )
    }
}

/** The glass: the display across the top; under it the valves, with the temperature or the warm-up beside them. */
@Composable
private fun Window(amp: Amp, state: AmpState?, limits: Limits, onValves: () -> Unit) {
    Glass(Modifier.fillMaxWidth().clickable(onClickLabel = "Valves", onClick = onValves)) {
        Column(Modifier.padding(start = 16.dp, end = 16.dp, top = 18.dp, bottom = 12.dp)) {
            // In standby the display has no power; the bridge still holds its last lines, which are not on the glass.
            Vfd(state?.shown.orEmpty(), powered = state?.on == true, level = vfdLevel(state?.brightness))
            Spacer(Modifier.height(16.dp))
            Row(Modifier.fillMaxWidth().height(96.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Reading(amp, state, limits)
                }
                Valves(valveHeat(state), Modifier.width(132.dp).fillMaxHeight())
            }
        }
    }
}

/** Beside the valves: the countdown while they warm up, otherwise the board's temperature where there is one. */
@Composable
private fun Reading(amp: Amp, state: AmpState?, limits: Limits) {
    val big = TextStyle(color = Panel.Ink, fontSize = 34.sp, fontWeight = FontWeight.Light)
    val level = heat(state?.temperatureC, limits)
    val warmup = state?.warmupS
    val temperature = state?.temperatureC
    when {
        state?.on == true && warmup != null -> {
            Print("Warming up", color = Panel.Amber)
            Text("$warmup s", style = big)
        }
        temperature != null -> {
            Print(heatWord(level).ifEmpty { "Inside the amp" }, color = if (level == Heat.NORMAL) Panel.PrintDim else heatColour(level))
            Text(String.format(Locale.US, "%.1f °C", temperature), style = big.copy(color = heatColour(level)))
        }
        // The bridge installed today has no sensor: say nothing rather than show an empty reading.
        amp.hasTemperature -> Print("Temperature not read yet", color = Panel.PrintOff)
    }
    Print(
        when (state?.power) {
            "on" -> if (warmup != null) "Valves heating" else "On"
            "standby" -> "Standby"
            else -> ""
        },
        color = if (state?.on == true) Panel.Print else Panel.PrintDim,
    )
}

/**
 * SOURCE: the input the amp is on, between two keys that move one input back or forward in the amp's cycle. Each is
 * the neighbour's own select key, so one touch is one input (the amp's own next/prev key first only opens its
 * selector, devices/mr780/firmware/inputs.py). Touching the name opens the inputs.
 */
@Composable
private fun Source(
    amp: Amp,
    state: AmpState?,
    owner: Owner,
    linked: String?,
    enabled: Boolean,
    remote: Remote,
    onInputs: () -> Unit,
    onOpenLinked: (() -> Unit)?,
) {
    val at = amp.inputs.indexOfFirst { it.id == state?.inputId }
    fun neighbour(by: Int) = amp.inputs.getOrNull(at)?.let { amp.inputs[(at + by + amp.inputs.size) % amp.inputs.size] }
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
        PanelButton("", { neighbour(-1)?.let { remote.press(it.key) } }, enabled = enabled && at >= 0, glyph = "‹")
        Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(7.dp)) {
            Print("Source")
            Glass(Modifier.fillMaxWidth().height(46.dp).clickable(onClickLabel = "Inputs", onClick = onInputs)) {
                Text(
                    amp.inputs.getOrNull(at)?.let { owner.nameOf(it.id, it.name) } ?: "– –",
                    Modifier.align(Alignment.Center),
                    style = TextStyle(color = if (state?.on == true) Panel.Ink else Panel.PrintDim, fontSize = 17.sp,
                        fontWeight = FontWeight.Medium, letterSpacing = 2.sp),
                )
            }
        }
        PanelButton("", { neighbour(1)?.let { remote.press(it.key) } }, enabled = enabled && at >= 0, glyph = "›")
    }
    // What the linked device says, under the input; its name too, unless the input is already named after it.
    val name = amp.inputs.getOrNull(at)?.let { owner.nameOf(it.id, it.name) }
    val says = linked?.removePrefix("$name$LINK_SEPARATOR")?.takeIf { it.isNotEmpty() && it != name }
    if (onOpenLinked != null && state?.on == true) {
        // The linked device's own app: what it says, and a way into it.
        Spacer(Modifier.height(10.dp))
        Row(
            Modifier.clip(RoundedCornerShape(50)).background(Color.White.copy(alpha = 0.06f))
                .clickable(onClickLabel = "Open ${linked ?: name}", onClick = onOpenLinked)
                .padding(horizontal = 14.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(says ?: name.orEmpty(), Modifier.weight(1f, fill = false), style = body(Panel.Print, 12), maxLines = 1)
            Print("   Open  ›", size = 10.sp, color = Panel.PrintDim)
        }
    } else if (says != null && state?.on == true) {
        Spacer(Modifier.height(8.dp))
        Text(says, style = body(Panel.PrintDim, 12), maxLines = 1)
    }
}

/** Two keys that go together under one word: ◄◄ ►► on Bluetooth and USB, tuning down and up on the tuner. */
@Composable
private fun KeyPair(remote: Remote, label: String, down: String, up: String, reach: (String) -> Boolean) {
    Spacer(Modifier.height(22.dp))
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(22.dp)) {
        PanelButton("", { remote.press(down) }, enabled = reach(down), glyph = "◀◀", size = 42.dp)
        Box(Modifier.width(72.dp), contentAlignment = Alignment.Center) { Print(label, color = Panel.PrintDim) }
        PanelButton("", { remote.press(up) }, enabled = reach(up), glyph = "▶▶", size = 42.dp)
    }
}

const val LINK_SEPARATOR = "  ·  "

// The keys, by the names the bridge gives them (devices/mr780/firmware/ir_codes.py; the panel's with the board).
private const val POWER = "power_toggle"
private const val MUTE = "mute"
private const val DIRECT = "direct"
private const val DIM = "dim"
private const val MONO = "mono"
private const val PREVIOUS = "previous"
private const val NEXT = "next"
private const val TUNE_DOWN = "tune_down"
private const val TUNE_UP = "tune_up"
