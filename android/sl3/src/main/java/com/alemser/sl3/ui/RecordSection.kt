package com.alemser.sl3.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.sl3.turntable.Playing

/**
 * The record that is playing, when a "now playing" provider names it: the side's tracks, the one under the stylus
 * with a lamp and how far into it. Touching a track sends the arm to where it begins ([onTrack]), for the tracks
 * whose place can be worked out ([reach]). Under the tracks, the arm by hand: a step towards the spindle (forward in
 * the music) or away from it ([onStep]: +1 forward, -1 back), and on to whatever follows this track ([onNext]).
 * They show whenever the bridge can move the arm ([armed]) and are out of reach while it cannot be sent just now
 * ([over] false: the stylus not over the record, or the arm already on its way), so the page does not jump about.
 *
 * Where a track begins is worked out, not read (turntable/Tracks.kt, GrooveMap): the arm lands a little before it.
 */
@Composable
fun RecordSection(playing: Playing?, armed: Boolean, over: Boolean, reach: (Int) -> Boolean, onTrack: (Int) -> Unit, onStep: (Int) -> Unit, onNext: (() -> Unit)?) {
    if (playing == null && !armed) return
    Spacer(Modifier.height(22.dp))
    Print(if (playing == null) "Arm" else "Record", color = Panel.PrintDim)
    Box(Modifier.padding(top = 6.dp, bottom = 10.dp).fillMaxWidth().height(1.dp).background(Panel.Shade.copy(alpha = 0.5f)))

    if (playing != null) {
        val album = playing.album
        val side = album.sides.getOrNull(playing.side)
        Text(listOfNotNull(album.title, album.artist).joinToString("  ·  "), style = body(Panel.Print, 14), maxLines = 1, overflow = TextOverflow.Ellipsis)
        side?.name?.let { Print("Side $it", Modifier.padding(top = 2.dp, bottom = 4.dp), size = 9.sp, color = Panel.PrintDim) }
        playing.tracks.forEachIndexed { i, track ->
            val now = i == playing.track
            Row(
                Modifier
                    .fillMaxWidth()
                    .then(if (reach(i)) Modifier.clickable(role = Role.Button, onClickLabel = "Play ${track.title}") { onTrack(i) } else Modifier)
                    .padding(vertical = 7.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Light(on = now, color = Panel.Led, off = Panel.Shade.copy(alpha = 0.35f))
                Print("${i + 1}", Modifier.width(22.dp), size = 10.sp, color = if (now) Panel.Print else Panel.PrintDim)
                Text(track.title, Modifier.weight(1f), style = body(if (now) Panel.Print else Panel.PrintDim, 14), maxLines = 1, overflow = TextOverflow.Ellipsis)
                val length = track.durationS?.let(::clock)
                val at = playing.positionS?.takeIf { now }?.let { clock(it.toInt()) }
                Text(listOfNotNull(at, length).joinToString(" / "), Modifier.padding(start = 8.dp), style = body(if (now) Panel.Print else Panel.PrintDim, 12))
            }
        }
    }

    if (armed) {
        Row(Modifier.fillMaxWidth().padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            // The arrows are the arm's own, as on the keys: towards the spindle is forward in the music.
            Chip("◁ Forward", over) { onStep(1) }
            Chip("Back ▷", over) { onStep(-1) }
            Spacer(Modifier.weight(1f))
            if (playing != null) Chip("Next", over && onNext != null) { onNext?.invoke() }
        }
    }
}

/** Seconds as "3:07". */
fun clock(seconds: Int): String = "%d:%02d".format(seconds / 60, seconds % 60)

/** One step of the arm by hand, in millimetres: on an LP, about half a minute of music. */
const val ARM_STEP_MM = 2f
