package com.alemser.sl3.ui

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.produceState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.sl3.turntable.Listening
import com.alemser.sl3.turntable.Playing
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlin.math.min

/**
 * The record that is playing, when a "now playing" provider names it: its sleeve on a plate set into the silver (the
 * cover, the track under the stylus and how far into it), and under it the side's tracks. Touching a track sends the arm to
 * where it begins ([onTrack]), for the tracks whose place can be worked out ([reach]). Then the previous and the next
 * track ([onSkip]: -1 or +1, while [skips] says there is one), with [going] the name of the one about to be gone to; and the arm by hand: a step
 * towards the spindle (forward in the music) or away from it ([onStep]: +1 forward, -1 back); held down, it searches.
 * Like the keys of the turntable itself, these buttons are always there: out of reach while the arm cannot be sent,
 * which is at rest, on its way, or with a bridge that does not move it.
 *
 * [provider] is who names the record ("Oceano"), found by the app with nothing set: a lamp and its name beside the
 * heading are all that shows of it. [idle] is what it says while it names no record.
 *
 * Where a track begins is worked out, not read (turntable/Tracks.kt, GrooveMap): the arm lands a little before it.
 */
@Composable
fun RecordSection(
    playing: Playing?,
    reach: (Int) -> Boolean,
    onTrack: (Int) -> Unit,
    steps: Boolean,
    onStep: (Int) -> Unit,
    searches: Boolean,
    onSearch: (Int) -> Unit,
    onSearchEnd: () -> Unit,
    skips: (Int) -> Boolean,
    onSkip: (Int) -> Unit,
    going: String? = null,
    provider: String? = null,
    idle: String? = null,
) {
    Spacer(Modifier.height(22.dp))
    Row(verticalAlignment = Alignment.CenterVertically) {
        Print(if (playing == null && provider == null) "Arm" else "Record", Modifier.weight(1f), color = Panel.PrintDim)
        if (provider != null) {
            Light(on = true, color = Panel.Live)
            Print(provider, size = 9.sp, color = Panel.PrintDim)
        }
    }
    Box(Modifier.padding(top = 6.dp, bottom = 12.dp).fillMaxWidth().height(1.dp).background(Panel.Shade.copy(alpha = 0.5f)))

    if (playing != null) {
        Sleeve(playing)
        Spacer(Modifier.height(8.dp))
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
                track.durationS?.let { Text(clock(it), Modifier.padding(start = 8.dp), style = body(if (now) Panel.Print else Panel.PrintDim, 12)) }
            }
        }
    } else if (idle != null) {
        Text(idle, Modifier.padding(bottom = 4.dp), style = body(Panel.PrintDim, 13))
    }

    Row(Modifier.fillMaxWidth().padding(top = 12.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        CapKey({ onSkip(-1) }, "previous track", Modifier.weight(1f), enabled = skips(-1), height = 44.dp)
        CapKey({ onSkip(1) }, "next track", Modifier.weight(1f), enabled = skips(1), height = 44.dp)
    }
    Text(going?.let { "Going to $it" }.orEmpty(), Modifier.fillMaxWidth(), style = body(Panel.PrintDim, 12), maxLines = 1, overflow = TextOverflow.Ellipsis)
    Row(Modifier.fillMaxWidth().padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        // The arrows are the arm's own, as on the keys: towards the spindle is forward in the music.
        ArmChip("◁ Forward", steps, { onStep(1) }, searches, { onSearch(1) }, onSearchEnd)
        ArmChip("Back ▷", steps, { onStep(-1) }, searches, { onSearch(-1) }, onSearchEnd)
    }
    Text("A touch: a small step, with the stylus up. Held: the arm goes on until you let go.",
        Modifier.padding(top = 8.dp), style = body(Panel.PrintDim, 12))
}

/**
 * One of the arm's two buttons, with the two uses of the turntable's own keys: a touch is a step ([onStep]), and held down
 * it searches ([onSearch]) until the finger is off ([onSearchEnd]).
 */
@Composable
private fun ArmChip(words: String, steps: Boolean, onStep: () -> Unit, searches: Boolean, onSearch: () -> Unit, onSearchEnd: () -> Unit) {
    // The gesture outlives the drawings in between (a search puts the buttons out of reach): it reads the latest of each.
    val canStep by rememberUpdatedState(steps)
    val canSearch by rememberUpdatedState(searches)
    val step by rememberUpdatedState(onStep)
    val search by rememberUpdatedState(onSearch)
    val end by rememberUpdatedState(onSearchEnd)
    Box(
        Modifier
            .pointerInput(Unit) {
                var searching = false
                detectTapGestures(
                    onPress = { tryAwaitRelease(); if (searching) { searching = false; end() } },
                    onLongPress = { if (canSearch) { searching = true; search() } },
                    onTap = { if (canStep) step() },
                )
            }
            .semantics { role = Role.Button; onClick(words) { if (canStep) step(); canStep } }
            .clip(RoundedCornerShape(50))
            .background(Color.Black.copy(alpha = 0.08f))
            .padding(horizontal = 14.dp, vertical = 8.dp),
    ) {
        Print(words, size = 10.sp, color = if (steps || searches) Panel.Print else Panel.PrintOff)
    }
}

/** The record's sleeve, on a plate of the panel's own silver: cover, track, and a line that fills as it plays. */
@Composable
private fun Sleeve(playing: Playing) {
    val album = playing.album
    val side = album.sides.getOrNull(playing.side)
    val track = playing.track?.let { playing.tracks.getOrNull(it) }
    Plate(Modifier.fillMaxWidth()) { Column(Modifier.padding(14.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Cover(album.artwork, Modifier.size(84.dp))
            Column(Modifier.padding(start = 14.dp).weight(1f)) {
                val where = listOfNotNull(side?.name?.let { "Side $it" }, playing.track?.takeIf { playing.tracks.size > 1 }?.let { "Track ${it + 1}" })
                if (where.isNotEmpty()) Print(where.joinToString("  ·  "), Modifier.padding(bottom = 5.dp), size = 9.sp, color = Panel.PrintDim)
                Text(
                    track?.title ?: album.title.orEmpty(),
                    style = body(Panel.Print, 18).copy(fontWeight = FontWeight.Light, lineHeight = 22.sp),
                    maxLines = 2, overflow = TextOverflow.Ellipsis,
                )
                album.artist?.let { Text(it, Modifier.padding(top = 4.dp), style = body(Panel.Print, 13), maxLines = 1, overflow = TextOverflow.Ellipsis) }
                album.title?.takeIf { track != null }?.let { Text(it, style = body(Panel.PrintDim, 12), maxLines = 1, overflow = TextOverflow.Ellipsis) }
            }
        }
        val at = playing.positionS
        if (at != null) {
            val length = track?.durationS
            Row(Modifier.padding(top = 14.dp), verticalAlignment = Alignment.CenterVertically) {
                Print(clock(at.toInt()), size = 9.sp, color = Panel.Print)
                Box(Modifier.padding(horizontal = 10.dp).weight(1f).height(2.dp).clip(RoundedCornerShape(50)).background(Panel.Shade.copy(alpha = 0.45f))) {
                    if (length != null && length > 0) Box(Modifier.fillMaxHeight().fillMaxWidth((at / length).coerceIn(0f, 1f)).background(Panel.Led))
                }
                if (length != null) Print(clock(length), size = 9.sp, color = Panel.PrintDim)
            }
        }
    } }
}

/** The cover the provider has for the record; until it comes, or when there is none, a record on a plain sleeve. */
@Composable
private fun Cover(url: String?, modifier: Modifier = Modifier) {
    val image = url?.let { Covers.seen[it] }
    LaunchedEffect(url) { if (url != null && image == null) Covers.fetch(url) }
    val shape = RoundedCornerShape(3.dp)
    val frame = modifier.clip(shape).border(1.dp, Color.Black.copy(alpha = 0.28f), shape)
    if (image != null) {
        Image(image, contentDescription = null, modifier = frame, contentScale = ContentScale.Crop)
    } else {
        Box(
            frame.background(Brush.linearGradient(listOf(Color(0xFF2C2D32), Color(0xFF1A1B1E)))).drawBehind {
                val centre = Offset(size.width * 0.5f, size.height * 0.5f)
                val r = size.minDimension * 0.36f
                drawCircle(Panel.Vinyl, r, centre)
                drawCircle(Color.White.copy(alpha = 0.07f), r * 0.8f, centre, style = Stroke(1f))
                drawCircle(Color.White.copy(alpha = 0.05f), r * 0.62f, centre, style = Stroke(1f))
                drawCircle(Panel.Label, r * 0.4f, centre)
                drawCircle(Panel.Cabinet, r * 0.06f, centre)
            },
        )
    }
}

/** The covers fetched, by address: a record's cover is asked for once, and a few are kept. */
internal object Covers {
    val seen = mutableStateMapOf<String, ImageBitmap>()

    /** Chosen: a cover comes through the Oceano from a far server the first time, so it gets longer than a status. */
    private val http = OkHttpClient.Builder().callTimeout(15, TimeUnit.SECONDS).build()

    suspend fun fetch(url: String) {
        val image = withContext(Dispatchers.IO) {
            try {
                http.newCall(Request.Builder().url(url).build()).execute().use { answer ->
                    val bytes = answer.body?.bytes()?.takeIf { answer.isSuccessful } ?: return@use null
                    // Shown 84 dp wide: a cover of 600 pixels is halved until it is near what the screen draws.
                    val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                    BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
                    var sample = 1
                    while (bounds.outWidth / (sample * 2) >= COVER_PX) sample *= 2
                    BitmapFactory.decodeByteArray(bytes, 0, bytes.size, BitmapFactory.Options().apply { inSampleSize = sample })?.asImageBitmap()
                }
            } catch (_: IOException) {
                null
            } catch (_: IllegalArgumentException) {
                null    // not an address
            }
        } ?: return
        if (seen.size >= KEPT) seen.keys.firstOrNull()?.let(seen::remove)
        seen[url] = image
    }

    private const val COVER_PX = 300
    private const val KEPT = 8
}

/**
 * The provider's record with its place moved on by the phone's clock between two answers, so that the time runs
 * instead of stepping every few seconds, and stands still while the stylus is up. It never runs past the
 * track's end, nor far past the last answer.
 */
@Composable
fun Listening.live(): Playing? {
    val said = answer?.playing
    val heard = heardMs
    return produceState(said, said, heard) {
        value = said
        val from = said?.positionS ?: return@produceState
        val length = said.track?.let { said.tracks.getOrNull(it)?.durationS }?.toFloat()
        while (true) {
            delay(500)
            val on = min(sinceMs / 1000f, RUN_ON_S)
            value = said.copy(positionS = if (length != null) min(from + on, length) else from + on)
        }
    }.value
}

/** Chosen: about three missed answers, after which the provider is given up and its record leaves the page. */
private const val RUN_ON_S = 10f

/** Seconds as "3:07". */
fun clock(seconds: Int): String = "%d:%02d".format(seconds / 60, seconds % 60)
