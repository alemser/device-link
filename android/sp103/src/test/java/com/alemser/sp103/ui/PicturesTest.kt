package com.alemser.sp103.ui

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
import com.alemser.amplink.core.Wire
import com.alemser.sp103.R
import com.alemser.sp103.amp.Amp
import com.alemser.sp103.amp.Field
import com.alemser.sp103.amp.OwnRoutes
import com.alemser.sp103.amp.Owner
import com.alemser.sp103.amp.Remote
import com.alemser.sp103.amp.ampState
import com.github.takahirom.roborazzi.captureRoboImage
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
 * change to the panel's drawing. The states are the bridge's own JSON (devices/sp103/docs/api-state.md).
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w411dp-h891dp-420dpi")
class PicturesTest {
    @get:Rule
    val compose = createComposeRule()

    private fun resource(name: String) = checkNotNull(javaClass.getResource("/$name")).readText()

    private enum class Page { PANEL, SOURCE, SOUND, DISPLAY }

    private fun picture(name: String, state: String?, page: Page = Page.PANEL, dismissed: Set<String> = emptySet()) {
        val feed = state?.let { Feed.Live(Wire.parseToJsonElement(it) as JsonObject) } ?: Feed.Lost("no route to host")
        val amp = Amp(Wire.decodeFromString<Description>(resource("sp103-device.json")))
        val settings = Wire.parseToJsonElement(resource("sp103-settings.json")) as JsonObject
        val fields = Wire.decodeFromString<List<Field>>(resource("sp103-fields.json"))
        compose.setContent {
            Sp103Theme {
                Faceplate(Modifier.fillMaxSize()) {
                    val scope = rememberCoroutineScope()
                    // Nothing answers at port 9: the owner's settings are given, as the bridge would have answered.
                    val remote = Remote(BridgeClient("127.0.0.1:9"), scope)
                    val owner = Owner(OwnRoutes("127.0.0.1:9"), scope).also { it.preset(settings, fields) }
                    val shown = (feed as? Feed.Live)?.state?.let(::ampState)
                    when (page) {
                        Page.PANEL -> PanelScreen(amp, shown, feed, remote, owner, onSound = {}, onDisplay = {}, onSource = {},
                            linked = if (shown?.inputId == "cd") "Yamaha CD-S300  ·  04  02:31" else null,
                            onOpenLinked = if (shown?.inputId == "cd") ({}) else null)
                        Page.SOURCE -> SourceScreen(amp, shown, feed, remote, owner, NEIGHBOURS, dismissed = dismissed)
                        Page.SOUND -> SoundScreen(amp, shown, feed, remote)
                        Page.DISPLAY -> DisplayScreen(shown, owner)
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
            Sp103Theme { Faceplate { Column(Modifier.padding(20.dp)) { FirmwareSection(updatesFor(BridgeClient("127.0.0.1:9"), null, "de4d8d2f", rememberCoroutineScope())) } } }
        }
        compose.onRoot().captureRoboImage("build/pictures/firmware.png")
        compose.onNodeWithText("LICENCES").performClick()
        val opened = shadowOf(RuntimeEnvironment.getApplication()).nextStartedActivity
        assertEquals(LicencesActivity::class.java.name, opened.component?.className)
    }

    @Test
    fun playing() = picture("panel-playing", PLAYING)

    @Test
    fun standby() = picture("panel-standby", STANDBY)

    @Test
    fun notConnected() = picture("panel-not-connected", null)

    @Test
    fun linkedPlaying() = picture("panel-linked", CD_PLAYING)

    @Test
    fun source() = picture("source", CD_PLAYING, Page.SOURCE)

    /** The device on offer dismissed: nothing is left above the inputs. */
    @Test
    fun sourceDismissed() = picture("source-dismissed", CD_PLAYING, Page.SOURCE, dismissed = NEIGHBOURS.map { it.name }.toSet())

    @Test
    fun sound() = picture("sound", PLAYING, Page.SOUND)

    @Test
    fun soundNotKnown() = picture("sound-not-known", JUST_ON, Page.SOUND)

    /** The whole page, on a screen tall enough to hold it. */
    @Test
    @Config(sdk = [34], qualifiers = "w411dp-h2700dp-420dpi")
    fun display() = picture("display", BASS_MENU, Page.DISPLAY)

    @Test
    fun icon() {
        compose.setContent {
            Image(painterResource(R.drawable.ic_background), null, Modifier.size(216.dp).clip(CircleShape))
            Image(painterResource(R.drawable.ic_foreground), null, Modifier.size(216.dp).clip(CircleShape))
        }
        compose.onRoot().captureRoboImage("build/pictures/icon.png")
    }

    private companion object {
        val NEIGHBOURS = listOf(
            FoundBridge("CDS300-D85E", "cds300", "192.168.178.116", "Yamaha CD-S300", "cd_player"),
            FoundBridge("KX393-D7A2", "kx393", "192.168.178.118", "Yamaha KX-393", "tape_deck"),
        )
        const val CD_PLAYING = """{"power": "on", "volume_db": -31.25, "input": "CD", "input_id": "cd", "input_name": "Yamaha CD-S300",
            "bass_db": 2, "treble_db": 0, "balance": {"side": null, "db": 0.0}, "loudness": false, "speakers": true,
            "screen": "normal", "lcd": ["Volume -31.25 dB", "CD              "]}"""
        const val PLAYING = """{"power": "on", "volume_db": -31.25, "input": "TUNER", "input_id": "tuner", "input_name": "Rega Planar 2",
            "bass_db": 2, "treble_db": -2, "balance": {"side": "L", "db": -5.0}, "loudness": false, "speakers": true,
            "screen": "normal", "lcd": ["Volume -31.25 dB", "TUNER           "], "temperature_c": 41.0}"""
        const val STANDBY = """{"power": "standby", "volume_db": -70.0, "input": "DAB", "input_id": "dab", "input_name": "AirPlay/BT",
            "bass_db": null, "treble_db": null, "balance": null, "loudness": null, "speakers": true, "screen": "standby",
            "lcd": ["                ", "                "]}"""
        const val JUST_ON = """{"power": "on", "volume_db": -70.0, "input": "DAB", "input_id": "dab", "input_name": "AirPlay/BT",
            "bass_db": null, "treble_db": null, "balance": null, "loudness": null, "speakers": true, "screen": "normal",
            "lcd": ["Volume -70.00 dB", "DAB             "]}"""
        const val BASS_MENU = """{"power": "on", "volume_db": -31.25, "input": "CD", "input_id": "cd", "input_name": "Yamaha CD-S300",
            "bass_db": 4, "treble_db": 0, "balance": {"side": null, "db": 0.0}, "loudness": true, "speakers": true,
            "screen": "bass", "lcd": ["Bass   4 dB     ", "■■■■■■■■■■      "]}"""
    }
}
