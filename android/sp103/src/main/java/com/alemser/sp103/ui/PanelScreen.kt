package com.alemser.sp103.ui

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
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.Updates
import com.alemser.sp103.amp.Amp
import com.alemser.sp103.amp.AmpState
import com.alemser.sp103.amp.Owner
import com.alemser.sp103.amp.PANEL_PRINT
import com.alemser.sp103.amp.Remote
import com.alemser.sp103.amp.shownLines
import com.alemser.sp103.amp.temperatureText

/**
 * The amp's front panel: the display, the Control knob, the six input buttons in their row, Function, the headphone
 * socket and Power. [state] is null while nothing is known (not connected yet, or the connection lost): the panel is
 * then drawn dark, and nothing is shown as off.
 */
@Composable
fun PanelScreen(
    amp: Amp,
    state: AmpState?,
    feed: Feed,
    remote: Remote,
    owner: Owner,
    onSound: () -> Unit,
    onDisplay: () -> Unit,
    onSource: () -> Unit,
    modifier: Modifier = Modifier,
    updates: Updates? = null,
    back: Pair<String, () -> Unit>? = null,
    linked: String? = null,
    onOpenLinked: (() -> Unit)? = null,
) {
    // In standby the amp takes the power key only; with the state unknown everything stays in reach.
    val awake = state?.standby != true
    val free = feed is Feed.Live && remote.pressing == null

    Column(
        modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 18.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        updates?.let { UpdateStrip(it) }
        Nameplate(feed, back)
        Spacer(Modifier.height(14.dp))
        Lcd(shownLines(state, owner.settings), Modifier.clickable(onClickLabel = "Display", onClick = onDisplay), lit = state?.on == true)
        Spacer(Modifier.height(22.dp))

        Print("Control", color = Panel.PrintDim)
        Spacer(Modifier.height(6.dp))
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.SpaceBetween) {
            val volume = amp.steps(Amp.VOLUME) && feed is Feed.Live && awake
            PanelButton("", { remote.turn(-1) }, enabled = volume, glyph = "−")
            ControlKnob(
                volumeDb = state?.volumeDb,
                pending = remote.pendingVolume,
                enabled = volume,
                onTurn = remote::turn,
                modifier = Modifier.weight(1f).padding(horizontal = 14.dp),
            )
            PanelButton("", { remote.turn(1) }, enabled = volume, glyph = "+")
        }
        Spacer(Modifier.height(24.dp))

        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Top) {
            amp.inputs.forEach { option ->
                val going = remote.pressing == option.key
                PanelButton(
                    PANEL_PRINT[option.id] ?: option.name,
                    { remote.press(option.key) },
                    Modifier.weight(1f),
                    enabled = free && awake,
                    lit = going || (option.id == state?.inputId && state.on),
                    light = if (going) Panel.Amber else Panel.Lit,
                    size = 40.dp,
                    printSize = 8.sp,
                )
            }
        }
        Spacer(Modifier.height(12.dp))
        Source(amp, state, onSource, linked, onOpenLinked)
        Spacer(Modifier.height(24.dp))

        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.Top) {
            // On the amp Function walks through bass, treble, balance, loudness and the speakers: here it opens them.
            PanelButton("Function", onSound)
            Modes(state, onSound)
            Headphone()
            PanelButton("Power", { remote.press(Amp.POWER) }, enabled = free && amp.has(Amp.POWER), lit = state?.on == true,
                light = Panel.PowerLight)
        }

        temperatureText(state?.temperatureC)?.let {
            // Small print at the foot of the panel: it is the bridge's chip, not a reading of the amp itself.
            Spacer(Modifier.height(20.dp))
            Print("Inside, at the bridge  $it", Modifier.fillMaxWidth(), color = Panel.PrintDim)
        }

        val trouble = remote.error ?: (feed as? Feed.Lost)?.let { "Not connected: ${it.why}. Trying again…" }
        if (trouble != null) {
            Spacer(Modifier.height(18.dp))
            Text(trouble, style = TextStyle(color = Panel.Alert, fontSize = 13.sp), textAlign = TextAlign.Center)
        }
    }
}

/**
 * The top of the panel: the line that waves across the amp's front, the model's name as it is printed there, and the
 * light that says whether the app is in touch with the amp.
 */
@Composable
private fun Nameplate(feed: Feed, back: Pair<String, () -> Unit>?) {
    if (back != null) {
        Row(Modifier.fillMaxWidth().padding(bottom = 8.dp)) {
            Box(
                Modifier.clip(RoundedCornerShape(50)).background(Color.White.copy(alpha = 0.06f))
                    .clickable(onClickLabel = back.first, onClick = back.second).padding(horizontal = 12.dp, vertical = 7.dp),
            ) { Print("‹  ${back.first}", size = 10.sp) }
        }
    }
    Wave(Modifier.fillMaxWidth().height(26.dp))
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(
            buildAnnotatedString {
                withStyle(SpanStyle(fontWeight = FontWeight.Black)) { append("SP") }
                withStyle(SpanStyle(fontWeight = FontWeight.Light)) { append("103") }
            },
            style = TextStyle(color = Panel.Print, fontSize = 22.sp, fontStyle = FontStyle.Italic),
        )
        Spacer(Modifier.width(12.dp))
        Print("Amplifier", Modifier.weight(1f), size = 9.sp, color = Panel.PrintDim)
        Light(
            on = feed !is Feed.Connecting,
            color = if (feed is Feed.Live) Panel.PowerLight else Panel.Alert,
        )
    }
}

/** The amp's one ornament: a fine line that rises and falls across the whole front, over the display and the knob. */
@Composable
private fun Wave(modifier: Modifier) {
    Canvas(modifier) {
        val w = size.width
        val h = size.height
        val line = Path().apply {
            moveTo(0f, h * 0.20f)
            cubicTo(w * 0.07f, h * 0.95f, w * 0.13f, h * 1.05f, w * 0.20f, h * 0.55f)
            cubicTo(w * 0.30f, h * -0.15f, w * 0.40f, h * 0.10f, w * 0.50f, h * 0.70f)
            cubicTo(w * 0.58f, h * 1.15f, w * 0.64f, h * 0.10f, w * 0.74f, h * 0.05f)
            cubicTo(w * 0.86f, h * 0.00f, w * 0.93f, h * 0.60f, w, h * 0.85f)
        }
        // Pressed into the paint: a dark line with the light caught on its lower edge.
        drawPath(line, Color.Black.copy(alpha = 0.55f), style = Stroke(1.4.dp.toPx()))
        drawPath(line.apply { translate(Offset(0f, 1.dp.toPx())) }, Color.White.copy(alpha = 0.13f), style = Stroke(0.8.dp.toPx()))
    }
}

/**
 * Under the input buttons: the owner's name for the input the amp is on, as the amp's display writes it under the
 * volume. It stays readable with the amp in standby, when the display itself is blank.
 */
@Composable
private fun Source(amp: Amp, state: AmpState?, onSource: () -> Unit, linked: String?, onOpenLinked: (() -> Unit)?) {
    val name = state?.inputName ?: amp.inputs.firstOrNull { it.id == state?.inputId }?.name
    Glass(Modifier.fillMaxWidth().height(42.dp).clickable(onClickLabel = "Source", onClick = onSource)) {
        Text(
            name ?: "– –",
            Modifier.align(Alignment.Center).padding(horizontal = 12.dp),
            style = TextStyle(color = if (state?.on == true) Panel.Lit else Panel.PrintDim, fontSize = 16.sp,
                fontWeight = FontWeight.Medium, letterSpacing = 1.5.sp),
            maxLines = 1, overflow = TextOverflow.Ellipsis,
        )
    }
    // What the linked device says, under the input; its name too, unless the input is already named after it.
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

const val LINK_SEPARATOR = "  ·  "

/** Loudness and the speakers at a glance, beside Function, which changes them. */
@Composable
private fun Modes(state: AmpState?, onSound: () -> Unit) {
    Column(Modifier.clickable(onClickLabel = "Sound", onClick = onSound).padding(top = 14.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
        listOf("Loudness" to state?.loudness, "Speakers" to state?.speakers).forEach { (label, on) ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                Light(on = on == true && state?.on == true, color = Panel.Lit, size = 5.dp)
                Print(label, size = 9.sp, color = if (on == null) Panel.PrintOff else Panel.PrintDim)
            }
        }
    }
}

/** The headphone socket: on the panel because it is on the amp's, and nothing to touch. */
@Composable
private fun Headphone() {
    Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(7.dp)) {
        Print("Headphone", color = Panel.PrintDim)
        Canvas(Modifier.size(46.dp)) {
            val r = size.minDimension / 2
            drawCircle(Brush.verticalGradient(listOf(Color(0xFF050506), Color(0xFF3A3A3E))), r * 0.80f)
            drawCircle(Brush.verticalGradient(listOf(Color(0xFF2C2C30), Color(0xFF0E0E10))), r * 0.70f)
            drawCircle(Panel.SilverLow, r * 0.40f, style = Stroke(r * 0.07f))
            drawCircle(Color.Black, r * 0.34f)
        }
    }
}
