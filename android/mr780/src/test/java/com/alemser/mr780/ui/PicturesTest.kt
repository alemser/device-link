package com.alemser.mr780.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.unit.dp
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.FoundBridge
import com.alemser.amplink.core.LicencesActivity
import com.alemser.amplink.core.OnPlay
import com.alemser.amplink.core.SelectOption
import com.alemser.amplink.core.Wire
import com.alemser.mr780.R
import com.alemser.mr780.amp.Amp
import com.alemser.mr780.amp.AmpSettings
import com.alemser.mr780.amp.Journal
import com.alemser.mr780.amp.OwnRoutes
import com.alemser.mr780.amp.Owner
import com.alemser.mr780.amp.Remote
import com.alemser.mr780.amp.Supply
import com.alemser.mr780.amp.TemperatureLog
import com.alemser.mr780.amp.Vu
import com.alemser.mr780.amp.ampState
import com.github.takahirom.roborazzi.captureRoboImage
import kotlin.math.sin
import kotlinx.serialization.json.JsonObject
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * Draws the app's screens to build/pictures/, one PNG per state of the amp, without a phone: the way to look at a
 * change to the panel's drawing. The states are the bridge's own JSON (devices/mr780/tools/simulator.py).
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w411dp-h891dp-420dpi")
class PicturesTest {
    @get:Rule
    val compose = createComposeRule()

    private fun amp(bridge: String) = Amp(Wire.decodeFromString<Description>(
        checkNotNull(javaClass.getResource("/mr780-$bridge-device.json")).readText()))

    private enum class Page { PANEL, SOURCE, VALVES, DISPLAY }

    private fun picture(
        name: String, bridge: String, state: String?, page: Page = Page.PANEL, owned: AmpSettings? = OWNED,
        dismissed: Set<String> = emptySet(),
    ) {
        val feed = state?.let { Feed.Live(Wire.parseToJsonElement(it) as JsonObject) } ?: Feed.Lost("no route to host")
        val amp = amp(bridge)
        compose.setContent {
            Mr780Theme {
                Faceplate(Modifier.fillMaxSize()) {
                    val scope = rememberCoroutineScope()
                    val remote = Remote(BridgeClient("127.0.0.1:9"), scope)
                    // Nothing answers at port 9: the owner's settings are given, as the bridge would have answered.
                    val owner = Owner(OwnRoutes("127.0.0.1:9"), scope).also { if (owned != null) it.preset(owned) }
                    val sleep = Sleep(null, scope).also { if (name == "panel-playing") it.preset(1_680) }
                    val shown = (feed as? Feed.Live)?.state?.let(::ampState)
                    when (page) {
                        Page.PANEL -> PanelScreen(amp, shown, feed, remote, owner, sleep, onInputs = {}, onValves = {},
                            linked = if (shown?.inputId == "cd") "Yamaha CD-S300  ·  04  02:31" else null,
                            onOpenLinked = if (shown?.inputId == "cd") ({}) else null)
                        Page.SOURCE -> InputsScreen(amp, shown, feed, remote, owner, NEIGHBOURS, dismissed = dismissed)
                        Page.VALVES -> ValvesScreen(amp, shown, owner, alerts = true, onAlerts = {}, preset = Triple(JOURNAL, DAY, SUPPLY.takeIf { amp.hasTemperature }))
                        Page.DISPLAY -> DisplayScreen(amp, shown, feed, remote, owner)
                    }
                }
            }
        }
        compose.onRoot().captureRoboImage("build/pictures/$name.png")
    }

    /** The versions, and the way to the licences. Nothing is looked up: the update check waits for look(). */
    @Test
    fun firmware() {
        compose.setContent {
            Mr780Theme { Faceplate { Column(Modifier.padding(20.dp)) { FirmwareSection(updatesFor(BridgeClient("127.0.0.1:9"), null, "de4d8d2f", rememberCoroutineScope())) } } }
        }
        compose.onRoot().captureRoboImage("build/pictures/firmware.png")
        compose.onNodeWithText("LICENCES").performClick()
        val opened = shadowOf(RuntimeEnvironment.getApplication()).nextStartedActivity
        assertEquals(LicencesActivity::class.java.name, opened.component?.className)
    }

    @Test
    fun playing() = picture("panel-playing", "board", PLAYING)

    @Test
    fun volume() = picture("panel-volume", "board", VOLUME)

    @Test
    fun warmingUp() = picture("panel-warming-up", "board", WARMING_UP)

    @Test
    fun standby() = picture("panel-standby", "board", STANDBY)

    @Test
    fun today() = picture("panel-today", "today", TODAY)

    /** The launcher icon as a round mask cuts it (most launchers), large enough to judge. */
    @Test
    fun icon() {
        compose.setContent {
            androidx.compose.foundation.layout.Box(Modifier.size(216.dp).clip(CircleShape)) {
                Image(painterResource(R.drawable.ic_background), null, Modifier.fillMaxSize())
                Image(painterResource(R.drawable.ic_foreground), null, Modifier.fillMaxSize())
            }
        }
        compose.onRoot().captureRoboImage("build/pictures/icon.png")
    }

    @Test
    fun lost() = picture("panel-lost", "board", null)

    @Test
    fun inputs() = picture("source", "board", PLAYING, Page.SOURCE)

    /** The one device on offer dismissed: nothing is left above the inputs. */
    @Test
    fun inputsDismissed() = picture("source-dismissed", "board", PLAYING, Page.SOURCE, dismissed = setOf("NODE-0F12"))

    /** Nothing linked yet: every device found is offered, each with Dismiss beside Link. */
    @Test
    fun inputsOffers() = picture("source-offers", "board", PLAYING, Page.SOURCE, owned = AmpSettings())

    /** The whole Source page on a tall screen: what a linked device's play does sits at its foot. */
    @Test
    @Config(qualifiers = "w411dp-h1400dp-420dpi")
    fun inputsFoot() = picture("source-foot", "board", PLAYING, Page.SOURCE)

    @Test
    fun valves() = picture("valves", "board", PLAYING, Page.VALVES)

    @Test
    fun valvesHot() = picture("valves-hot", "board", HOT, Page.VALVES)

    @Test
    fun valvesToday() = picture("valves-today", "today", TODAY, Page.VALVES)

    @Test
    fun display() = picture("display", "board", PLAYING, Page.DISPLAY)

    @Test
    fun displayMeters() = picture("display-meters", "board", PLAYING, Page.DISPLAY, OWNED.copy(vu = Vu(on = true, model = "b1")))

    @Test
    fun hot() = picture("panel-hot", "board", HOT)

    /** PHONO, with the Pico holding the display: the owner's name on line 1, the stylus's wear on line 2. */
    @Test
    fun stylus() = picture("panel-stylus", "board", STYLUS)

    /** An input opened, with the turntable switch at its foot. */
    @Test
    @Config(qualifiers = "w411dp-h1400dp-420dpi")
    fun stylusEditor() {
        compose.setContent {
            Mr780Theme {
                val owner = Owner(OwnRoutes("127.0.0.1:9"), rememberCoroutineScope()).also { it.preset(OWNED) }
                InputEditor(SelectOption("aux1", "AUX 1", "select_aux1"), owner, NEIGHBOURS, onClose = {})
            }
        }
        compose.onRoot().captureRoboImage("build/pictures/input-turntable.png")
    }

    private companion object {
        val OWNED = AmpSettings(
            inputs = mapOf("cd" to "Yamaha CD-S300", "phono" to "Rega Planar 3", "tape" to "Technics RS-B"),
            links = mapOf("cd" to "CDS300-1A2B", "tape" to "KX393-77C1"),
            welcome = "Boa noite",
            onPlay = OnPlay(power = true, input = false),
        )
        val NEIGHBOURS = listOf(
            FoundBridge("CDS300-1A2B", "cds300", "192.168.1.31", "Yamaha CD-S300", "cd_player"),
            FoundBridge("KX393-77C1", "kx393", "192.168.1.33", "Kenwood KX-393", "tape_deck"),
            FoundBridge("NODE-0F12", "node", "192.168.1.32", "Network streamer", "streamer"),
            FoundBridge("MR780-D85E", "mr780", "192.168.1.30", "Magnat MR 780", "amplifier"),
        )
        val JOURNAL = Journal(onS = 4_323_600, valvesS = 2_880_000, coldStarts = 481, valveColdStarts = 320,
            inputs = mapOf("phono" to 1_944_000L, "cd" to 1_296_000L, "tape" to 432_000L, "usb_audio" to 300_000L, "fm" to 90_000L))
        val SUPPLY = Supply(nowV = 4.77, lowestV = 4.76, highestV = 4.84)     // as the amp's board read on 2026-12-14
        val DAY = TemperatureLog(300, List(288) { i ->
            val hour = i * 300 / 3600.0
            (if (hour in 18.0..23.0) 46.0 else 27.0) + sin(i / 7.0) * 0.8
        })
        const val HOT = """{"power": "on", "warmup_s": null, "volume_db": -20.0, "muted": false, "direct": false,
            "input": "PHONO", "input_id": "phono", "lcd": [" Rega Planar 3  ", "                "], "temperature_c": 66.25,
            "brightness": "high"}"""
        const val STYLUS = """{"power": "on", "warmup_s": null, "volume_db": -36.0, "muted": false, "direct": false,
            "input": "Rega Planar 3", "input_id": "phono", "lcd": ["     PHONO      ", "                "],
            "glass": ["  Rega Planar 3 ", "Stylus  136h 14%"], "meters": null, "temperature_c": 41.375,
            "brightness": "high"}"""
        const val PLAYING = """{"power": "on", "warmup_s": null, "volume_db": -36.0, "muted": false, "direct": true,
            "input": "CD", "input_id": "cd", "lcd": ["       CD       ", "                "], "temperature_c": 41.375,
            "brightness": "high"}"""
        const val VOLUME = """{"power": "on", "warmup_s": null, "volume_db": -24.0, "muted": true, "direct": false,
            "input": "BT", "input_id": "bluetooth", "lcd": ["   BLUETOOTH    ", "    Mute On     "],
            "temperature_c": 44.0, "brightness": "medium"}"""
        const val WARMING_UP = """{"power": "on", "warmup_s": 19, "volume_db": -36.0, "muted": false, "direct": false,
            "input": "CD", "input_id": "cd", "lcd": [" MAGNAT  MR780  ", "  WARM UP  19   "], "temperature_c": 28.5,
            "brightness": "high"}"""
        const val STANDBY = """{"power": "standby", "warmup_s": null, "volume_db": -36.0, "muted": false,
            "direct": false, "input": "CD", "input_id": "cd", "lcd": ["    STANDBY     ", "                "],
            "temperature_c": 27.125, "brightness": "high"}"""
        const val TODAY = """{"power": "on", "warmup_s": null, "volume_db": -31.0, "muted": false, "direct": null,
            "input": "FM", "input_id": "fm", "lcd": ["FM    100.75MHz ", "   Volume  -31dB"]}"""
    }
}
