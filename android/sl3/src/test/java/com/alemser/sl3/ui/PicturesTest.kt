package com.alemser.sl3.ui

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.view.View
import android.widget.TextView
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.unit.dp
import com.alemser.amplink.core.AppRelease
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.LicencesActivity
import com.alemser.amplink.core.Wire
import com.alemser.sl3.R
import com.alemser.sl3.turntable.Album
import com.alemser.sl3.turntable.BridgeLink
import com.alemser.sl3.turntable.Keys
import com.alemser.sl3.turntable.Playing
import com.alemser.sl3.turntable.Remote
import com.alemser.sl3.turntable.Seeker
import com.alemser.sl3.turntable.Side
import com.alemser.sl3.turntable.Track
import com.alemser.sl3.turntable.turntableState
import com.github.takahirom.roborazzi.captureRoboImage
import kotlinx.serialization.json.JsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Draws the turntable's page to build/pictures/, one PNG per case, without a phone and without the turntable. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w411dp-h891dp-420dpi")
class PicturesTest {
    @get:Rule
    val compose = createComposeRule()

    private fun keys(file: String) = Keys(Wire.decodeFromString<Description>(checkNotNull(javaClass.getResource(file)).readText()))

    /** The bridge with every wire in (devices/sl3/docs/plan.md, "What the bridge publishes"). */
    private val wired = keys("/sl3-device.json")

    private fun picture(name: String, state: String?, sent: String? = null, way: Way? = null, pressing: Keys = wired, stylusEditor: String? = null,
        playing: Playing? = null, idle: String? = null) {
        val feed = state?.let { Feed.Live(Wire.parseToJsonElement(it) as JsonObject) } ?: Feed.Lost("no route to host")
        compose.mainClock.autoAdvance = false       // the record turns for ever while a side plays
        compose.setContent {
            TurntableTheme {
                Faceplate(Modifier.fillMaxSize()) {
                    val remote = Remote(BridgeLink(BridgeClient("127.0.0.1:9")), rememberCoroutineScope())
                    if (sent != null) remote.preset(sent, 1_765_140_000_000)
                    TurntableScreen(pressing, (feed as? Feed.Live)?.state?.let(::turntableState), feed, remote, way = way, stylusEditor = stylusEditor,
                        playing = playing, seeker = Seeker(), provider = PROVIDER.takeIf { idle != null }, idle = idle)
                }
            }
        }
        compose.onRoot().captureRoboImage("build/pictures/$name.png")
    }

    /** The versions, and the way to the licences. Nothing is looked up: the update check waits for look(). */
    @Test
    fun firmware() {
        compose.setContent {
            TurntableTheme { Faceplate { Column(Modifier.padding(20.dp)) { FirmwareSection(Updates(BridgeClient("127.0.0.1:9"), null, "de4d8d2f", rememberCoroutineScope())) } } }
        }
        compose.onRoot().captureRoboImage("build/pictures/firmware.png")
        compose.onNodeWithText("LICENCES").performClick()
        val opened = shadowOf(RuntimeEnvironment.getApplication()).nextStartedActivity
        assertEquals(LicencesActivity::class.java.name, opened.component?.className)
    }

    /** The window every app opens from there (core Licences.kt), with the texts packed into this app. */
    @Test
    fun licences() {
        val page = Robolectric.buildActivity(LicencesActivity::class.java).setup().get()
        val text = page.findViewById<TextView>(android.R.id.text1).text
        assertTrue("Public Suffix List" in text && "OkHttp" in text && "END OF TERMS AND CONDITIONS" in text)
        page.window.decorView.captureRoboImage("build/pictures/licences.png")
        page.findViewById<View>(android.R.id.closeButton).performClick()
        assertTrue(page.isFinishing)
    }

    /** A bridge that reads nothing and lists no key (firmware from before 2026-12-27). */
    @Test
    fun today() = picture("turntable-today", """{"power": null, "updated_at": 1, "version": 0}""", pressing = keys("/sl3-today-device.json"))

    @Test
    fun noRecord() = picture("turntable-no-record", """{"transport": "stopped", "record": {"on": false}, "arm": {"radius_mm": 151.5}, "repeat": false, "stylus": {"down_s": 476640, "total_s": 512000}}""",
        way = Way("MR 780", back = false) {})

    @Test
    fun ready() = picture("turntable-ready", """{"transport": "stopped", "record": {"on": true, "size_cm": 30}, "arm": {"radius_mm": 151.5}, "repeat": false, "stylus": {"down_s": 476640, "total_s": 512000}}""")

    @Test
    fun starting() = picture("turntable-starting",
        """{"transport": "starting", "record": {"on": true, "size_cm": 30}, "speed_rpm": 33, "arm": {"radius_mm": 149}, "repeat": false, "stylus": {"down_s": 476640, "total_s": 512000}}""", sent = "play")

    /** A side of an LP, a third of the way in, opened from the amp's phono input. */
    @Test
    fun playing() = picture("turntable-playing",
        """{"transport": "playing", "record": {"on": true, "size_cm": 30}, "speed_rpm": 33, "arm": {"radius_mm": 118.5}, "repeat": false,
            "media": {"elapsed_s": 462}, "stylus": {"down_s": 476640, "total_s": 512000}}""",
        sent = "play", way = Way("MR 780", back = true) {})

    /** The search, the day a newer app is on GitHub: offered with no turntable at all. */
    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h780dp-480dpi")
    fun find() {
        compose.setContent {
            TurntableTheme {
                Faceplate(Modifier.fillMaxSize()) {
                    val own = AppUpdates(rememberCoroutineScope()).apply { preset(AppRelease(999, "https://example.invalid/sl3-999.apk", "")) }
                    FindPage(own, onFound = {})
                }
            }
        }
        compose.onRoot().captureRoboImage("build/pictures/find.png")
    }

    /** A side playing and an Oceano naming it: the sleeve, the side's tracks, the one under the stylus lit. */
    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h1300dp-480dpi")
    fun record() = picture("turntable-record", """{"power": "on", "transport": "playing", "record": {"on": true, "size_cm": 30}, "speed_rpm": 33,
        "speed_select": "auto", "repeat": false, "media": {"elapsed_s": 385}, "stylus": {"down_s": 4200, "total_s": 4200}}""",
        way = Way("MR 780", back = true) {}, playing = Playing(sleeved(), side = 1, track = 1, positionS = 52f), idle = "")

    /** The same with a bridge that sends the arm to a place: the tracks and "Next" can be touched. */
    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h1300dp-480dpi")
    fun recordSeek() = picture("turntable-record-seek", """{"power": "on", "transport": "playing", "record": {"on": true, "size_cm": 30}, "speed_rpm": 33,
        "speed_select": "auto", "repeat": false, "media": {"elapsed_s": 385}, "arm": {"radius_mm": 121.5, "seek": true}, "stylus": {"down_s": 4200, "total_s": 4200}}""",
        playing = Playing(sleeved(), side = 1, track = 1, positionS = 52f), idle = "")

    /** A side playing, an Oceano found, and nothing named yet. */
    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h1100dp-480dpi")
    fun recordNone() = picture("turntable-record-none", """{"power": "on", "transport": "playing", "record": {"on": true, "size_cm": 30}, "speed_rpm": 33,
        "speed_select": "auto", "repeat": false, "media": {"elapsed_s": 5}, "stylus": {"down_s": 4200, "total_s": 4200}}""",
        idle = "Something is playing, not named yet")

    /** A made-up record with a made-up cover, already fetched. */
    private fun sleeved(): Album {
        val url = "http://192.168.1.20:7073/cover"
        val cover = Bitmap.createBitmap(300, 300, Bitmap.Config.ARGB_8888)
        Canvas(cover).apply {
            drawColor(0xFF1F3A5F.toInt())
            val paint = Paint(Paint.ANTI_ALIAS_FLAG)
            paint.color = 0xFFE8B04A.toInt(); drawCircle(210f, 110f, 70f, paint)
            paint.color = 0xFFD9D4C7.toInt(); drawRect(0f, 200f, 300f, 300f, paint)
            paint.color = 0xFF12233A.toInt(); drawRect(30f, 225f, 190f, 240f, paint); drawRect(30f, 255f, 130f, 266f, paint)
        }
        Covers.seen[url] = cover.asImageBitmap()
        return Album("made-up", "An Album Of Songs", "An Artist", listOf(
            Side(listOf(Track("First Song", 391), Track("Second Song", 512), Track("Third Song", 379)), "A"),
            Side(listOf(Track("A Song With A Rather Long Name To It", 333), Track("Fifth Song", 372), Track("Sixth Song", 428), Track("Last Song", 266)), "B"),
        ), url)
    }

    /** A narrower phone (360 dp, a Galaxy S): the keys still fit their words. */
    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h780dp-480dpi")
    fun narrow() = picture("turntable-narrow",
        """{"transport": "playing", "record": {"on": true, "size_cm": 30}, "speed_rpm": 33, "arm": {"radius_mm": 118.5}, "repeat": true,
            "media": {"elapsed_s": 462}, "stylus": {"down_s": 476640, "total_s": 512000}}""",
        sent = "play", way = Way("MR 780", back = true) {})

    @Test
    fun single() = picture("turntable-single",
        """{"transport": "playing", "record": {"on": true, "size_cm": 17}, "speed_rpm": 45, "arm": {"radius_mm": 71}, "repeat": true, "media": {"elapsed_s": 95},
            "stylus": {"down_s": 476640, "total_s": 512000}}""", sent = "repeat")

    @Test
    fun stylusUp() = picture("turntable-stylus-up",
        """{"transport": "paused", "record": {"on": true, "size_cm": 30}, "speed_rpm": 33, "arm": {"radius_mm": 92}, "repeat": false, "media": {"elapsed_s": 781},
            "stylus": {"down_s": 476640, "total_s": 512000}}""", sent = "cue")

    @Test
    fun returning() = picture("turntable-returning",
        """{"transport": "returning", "record": {"on": true, "size_cm": 30}, "speed_rpm": 33, "arm": {"radius_mm": 131}, "repeat": false, "stylus": {"down_s": 476640, "total_s": 512000}}""", sent = "stop")

    /** A new stylus goes in: the hours are about to be set to zero. */
    @Test
    fun newStylus() = picture("turntable-new-stylus",
        """{"transport": "stopped", "record": {"on": false}, "arm": {"radius_mm": 151.5}, "repeat": false, "stylus": {"down_s": 2134800, "total_s": 2170000}}""",
        stylusEditor = "0")

    /** The bridge as it is: no arm radius yet, a speed held, the stylus up. The arm's two buttons are the turntable's own. */
    @Test
    fun noRadius() = picture("turntable-no-radius",
        """{"power": "on", "transport": "paused", "record": {"on": true, "size_cm": 30}, "speed_rpm": 45, "speed_select": "45", "repeat": false,
            "media": {"elapsed_s": 781}, "stylus": {"down_s": 4200, "total_s": 4200}}""", sent = "cue")

    /** The turntable's switch is off and its bridge, on a supply of its own, still answers. */
    @Test
    fun standby() = picture("turntable-standby",
        """{"power": "standby", "transport": null, "record": {"on": null, "size_cm": null}, "speed_rpm": null, "speed_select": "auto", "repeat": null,
            "media": {"elapsed_s": null}, "stylus": {"down_s": 4200, "total_s": 4200}}""")

    /** Switched off while the app was open: the bridge went with it. */
    @Test
    fun lost() = picture("turntable-lost", null)

    /** Switched off when the app opens. */
    @Test
    fun off() {
        compose.setContent {
            TurntableTheme {
                Faceplate(Modifier.fillMaxSize()) { Off("192.168.178.130", "failed to connect", Way("MR 780", back = true) {}, onLookAgain = {}) }
            }
        }
        compose.onRoot().captureRoboImage("build/pictures/turntable-off.png")
    }

    @Test
    fun icon() {
        compose.setContent {
            Box(Modifier.size(216.dp).clip(RoundedCornerShape(48.dp))) {
                Image(painterResource(R.drawable.ic_background), null, Modifier.fillMaxSize())
                Image(painterResource(R.drawable.ic_foreground), null, Modifier.fillMaxSize())
            }
        }
        compose.onRoot().captureRoboImage("build/pictures/icon.png")
    }
}
