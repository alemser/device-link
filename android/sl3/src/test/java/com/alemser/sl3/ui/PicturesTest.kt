package com.alemser.sl3.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.unit.dp
import com.alemser.amplink.core.AppRelease
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.Wire
import com.alemser.sl3.R
import com.alemser.sl3.turntable.Keys
import com.alemser.sl3.turntable.BridgeLink
import com.alemser.sl3.turntable.Demo
import com.alemser.sl3.turntable.Remote
import com.alemser.sl3.turntable.turntableState
import com.github.takahirom.roborazzi.captureRoboImage
import kotlinx.serialization.json.JsonObject
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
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

    private fun picture(name: String, state: String?, sent: String? = null, way: Way? = null, pressing: Keys = wired, stylusEditor: String? = null) {
        val feed = state?.let { Feed.Live(Wire.parseToJsonElement(it) as JsonObject) } ?: Feed.Lost("no route to host")
        compose.mainClock.autoAdvance = false       // the record turns for ever while a side plays
        compose.setContent {
            TurntableTheme {
                Faceplate(Modifier.fillMaxSize()) {
                    val remote = Remote(BridgeLink(BridgeClient("127.0.0.1:9")), rememberCoroutineScope())
                    if (sent != null) remote.preset(sent, 1_765_140_000_000)
                    TurntableScreen(pressing, (feed as? Feed.Live)?.state?.let(::turntableState), feed, remote, way = way, stylusEditor = stylusEditor)
                }
            }
        }
        compose.onRoot().captureRoboImage("build/pictures/$name.png")
    }

    /** What the bridge says today, with no wire in: it is alive, so the turntable is on, and nothing else. */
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

    /** The search, with its way into the demo, the day a newer app is on GitHub: offered with no turntable at all. */
    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h780dp-480dpi")
    fun find() {
        compose.setContent {
            TurntableTheme {
                Faceplate(Modifier.fillMaxSize()) {
                    val own = AppUpdates(rememberCoroutineScope()).apply { preset(AppRelease(999, "https://example.invalid/sl3-999.apk", "")) }
                    FindPage(own, onFound = {}, onDemo = {})
                }
            }
        }
        compose.onRoot().captureRoboImage("build/pictures/find.png")
    }

    /** The demo, a minute into a side, on the narrower phone: its plate must fit there too. */
    @Test
    @Config(sdk = [34], qualifiers = "w360dp-h780dp-480dpi")
    fun demo() = demoPicture("demo", found = false) { key("play"); repeat(630) { tick(100) } }

    /** The demo at rest with a single on the platter, the day the real turntable answers. */
    @Test
    fun demoFound() = demoPicture("demo-found", found = true) { place(17) }

    private fun demoPicture(name: String, found: Boolean, setUp: Demo.() -> Unit) {
        val demo = Demo().apply(setUp)
        compose.mainClock.autoAdvance = false
        compose.setContent {
            TurntableTheme {
                Faceplate(Modifier.fillMaxSize()) {
                    DemoScreen(demo, Remote(demo, rememberCoroutineScope()), onOpen = ({}).takeIf { found })
                }
            }
        }
        compose.onRoot().captureRoboImage("build/pictures/$name.png")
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
