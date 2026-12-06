package com.alemser.mr780.ui

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onRoot
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.Wire
import com.alemser.mr780.amp.Amp
import com.alemser.mr780.amp.Remote
import com.alemser.mr780.amp.ampState
import com.github.takahirom.roborazzi.captureRoboImage
import kotlinx.serialization.json.JsonObject
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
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

    private fun picture(name: String, bridge: String, state: String?, inputs: Boolean = false) {
        val feed = state?.let { Feed.Live(Wire.parseToJsonElement(it) as JsonObject) } ?: Feed.Lost("no route to host")
        val amp = amp(bridge)
        compose.setContent {
            Mr780Theme {
                Faceplate(Modifier.fillMaxSize()) {
                    val remote = Remote(BridgeClient("127.0.0.1:9"), rememberCoroutineScope())
                    val shown = (feed as? Feed.Live)?.state?.let(::ampState)
                    if (inputs) InputsScreen(amp, shown, feed, remote) else PanelScreen(amp, shown, feed, remote, onInputs = {})
                }
            }
        }
        compose.onRoot().captureRoboImage("build/pictures/$name.png")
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

    @Test
    fun lost() = picture("panel-lost", "board", null)

    @Test
    fun inputs() = picture("inputs", "board", PLAYING, inputs = true)

    private companion object {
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
