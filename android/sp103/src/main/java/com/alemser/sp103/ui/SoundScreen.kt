package com.alemser.sp103.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.Feed
import com.alemser.sp103.amp.Amp
import com.alemser.sp103.amp.AmpState
import com.alemser.sp103.amp.Remote
import com.alemser.sp103.amp.TONE_RANGE_DB
import com.alemser.sp103.amp.balanceLean
import com.alemser.sp103.amp.balanceText
import com.alemser.sp103.amp.toneText

/**
 * What the amp keeps behind its Function button: bass, treble, balance, loudness and the speakers. Each touch asks
 * the bridge for the result and the bridge does the clicks (devices/sp103/firmware/control.py), a second or two a
 * step, during which the amp's display walks through its menus; one at a time, and only with the amp on. A value the
 * amp hasn't shown since its bridge started is not known, and is drawn so.
 */
@Composable
fun SoundScreen(amp: Amp, state: AmpState?, feed: Feed, remote: Remote, modifier: Modifier = Modifier) {
    val reach = feed is Feed.Live && state?.on == true && remote.pressing == null
    Column(
        modifier.verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 18.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Title("Sound")
        Print(
            when {
                feed !is Feed.Live -> "Not connected"
                state?.standby == true -> "The amp is in standby"
                state?.on != true -> "Waiting for the amp"
                else -> "One touch, one step"
            },
            color = Panel.PrintDim,
        )

        Tone("Bass", toneText(state?.bassDb), state?.bassDb?.div(TONE_RANGE_DB), Amp.BASS, amp, remote, reach)
        Tone("Treble", toneText(state?.trebleDb), state?.trebleDb?.div(TONE_RANGE_DB), Amp.TREBLE, amp, remote, reach)
        Tone("Balance", balanceText(state?.balance), balanceLean(state?.balance)?.div(BALANCE_SCALE_DB), Amp.BALANCE, amp, remote, reach,
            down = "‹", up = "›", ends = "L" to "R")

        Spacer(Modifier.height(4.dp))
        Glass(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(start = 14.dp, end = 10.dp, top = 6.dp, bottom = 10.dp)) {
                Mode("Loudness", "Lifts the bass and the treble for quiet listening.", state?.loudness, Amp.LOUDNESS, amp, remote, reach)
                Mode("Speakers", "Off for the headphones alone. The amp turns them back on each time it leaves standby.",
                    state?.speakers, Amp.SPEAKERS, amp, remote, reach)
            }
        }
        if (state?.on == true && listOf(state.bassDb, state.trebleDb, state.balance, state.loudness).any { it == null }) {
            Text("The amp says a setting only when it shows it. What reads – – hasn't been on its display since its bridge last started; " +
                "one step either way brings it up.", style = body(Panel.PrintDim, 12))
        }
        remote.error?.let { Text(it, style = body(Panel.Alert, 13)) }
    }
}

/**
 * One of the three stepped settings: its name and value, a scale with its centre marked, and a key at each end.
 * [along] is where the value sits on the scale, −1 to 1, or null when it isn't known.
 */
@Composable
private fun Tone(
    label: String,
    value: String,
    along: Double?,
    target: String,
    amp: Amp,
    remote: Remote,
    reach: Boolean,
    down: String = "−",
    up: String = "+",
    ends: Pair<String, String>? = null,
) {
    val going = remote.pressing == target
    val enabled = reach && amp.steps(target)
    Glass(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(horizontal = 14.dp, vertical = 12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Light(on = going, color = Panel.Amber, size = 5.dp)
                Print(label, Modifier.weight(1f), size = 11.sp, color = if (going) Panel.Amber else Panel.Print)
                Text(value, style = TextStyle(color = if (along == null && value == "– –") Panel.PrintDim else Panel.Lit, fontSize = 20.sp,
                    fontWeight = FontWeight.Light))
            }
            Spacer(Modifier.height(8.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                PanelButton("", { remote.step(target, up = false) }, enabled = enabled, glyph = down, size = 40.dp)
                Scale(along, ends, Modifier.weight(1f).padding(horizontal = 12.dp).height(34.dp))
                PanelButton("", { remote.step(target, up = true) }, enabled = enabled, glyph = up, size = 40.dp)
            }
        }
    }
}

/** A scale with its centre marked and lit from the centre out to the value. */
@Composable
private fun Scale(along: Double?, ends: Pair<String, String>?, modifier: Modifier) {
    Column(modifier, verticalArrangement = Arrangement.Center) {
        Canvas(Modifier.fillMaxWidth().height(18.dp)) {
            val y = size.height / 2
            val mid = size.width / 2
            for (i in 0..SCALE_MARKS) {
                val x = size.width * i / SCALE_MARKS
                val tall = i == SCALE_MARKS / 2
                drawLine(if (tall) Panel.PrintDim else Panel.PrintOff, Offset(x, y - if (tall) size.height / 2 else size.height / 5),
                    Offset(x, y + if (tall) size.height / 2 else size.height / 5), strokeWidth = 1.dp.toPx())
            }
            if (along != null) {
                val x = mid + (mid * along.coerceIn(-1.0, 1.0)).toFloat()
                drawLine(Panel.Lit.copy(alpha = 0.35f), Offset(mid, y), Offset(x, y), strokeWidth = 5.dp.toPx(), cap = StrokeCap.Round)
                drawCircle(Panel.Lit.copy(alpha = 0.25f), 8.dp.toPx(), Offset(x, y))
                drawCircle(Panel.Lit, 4.dp.toPx(), Offset(x, y))
            }
        }
        if (ends != null) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Print(ends.first, size = 9.sp, color = Panel.PrintDim)
                Print(ends.second, size = 9.sp, color = Panel.PrintDim)
            }
        }
    }
}

@Composable
private fun Mode(title: String, what: String, on: Boolean?, target: String, amp: Amp, remote: Remote, reach: Boolean) {
    Row(Modifier.padding(top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f).padding(end = 12.dp)) {
            Text(title + if (on == null) "  · not known yet" else "", style = body(if (remote.pressing == target) Panel.Amber else Panel.Print, 15))
            Text(what, style = body(Panel.PrintDim, 12))
        }
        Switch(on == true, { remote.switch(target, it) }, enabled = reach && amp.switches(target),
            colors = SwitchDefaults.colors(checkedThumbColor = Panel.Chassis, checkedTrackColor = Panel.Lit,
                uncheckedThumbColor = Panel.SilverLow, uncheckedTrackColor = Panel.Glass, uncheckedBorderColor = Panel.GlassEdge,
                disabledCheckedTrackColor = Panel.Lit.copy(alpha = 0.3f), disabledCheckedThumbColor = Panel.Chassis))
    }
}

private const val SCALE_MARKS = 14

/**
 * The balance scale's ends. The amp's own runs to −78.75 dB a side, which no one listens at; chosen so the first
 * 20 dB, where it is ever set, take the whole scale, and anything beyond sits at the end.
 */
private const val BALANCE_SCALE_DB = 20.0
