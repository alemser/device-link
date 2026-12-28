package com.alemser.cds300.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.unit.dp
import com.alemser.amplink.core.AmpNow
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.LicencesActivity
import com.alemser.amplink.core.Wire
import com.alemser.amplink.core.holdLine
import com.alemser.cds300.R
import com.alemser.cds300.player.Player
import com.alemser.cds300.player.Remote
import com.alemser.cds300.player.playerState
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

/** Draws the player's panel to build/pictures/, one PNG per state, without a phone. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w411dp-h891dp-420dpi")
class PicturesTest {
    @get:Rule
    val compose = createComposeRule()

    private val player = Player(Wire.decodeFromString<Description>(
        checkNotNull(javaClass.getResource("/cds300-device.json")).readText()))

    private fun picture(name: String, state: String?, way: Way? = null, holdLine: String? = null) {
        val feed = state?.let { Feed.Live(Wire.parseToJsonElement(it) as JsonObject) } ?: Feed.Lost("no route to host")
        compose.setContent {
            DeckTheme {
                Faceplate(Modifier.fillMaxSize()) {
                    val scope = rememberCoroutineScope()
                    val remote = Remote(BridgeClient("127.0.0.1:9"), scope)
                    PlayerScreen(player, (feed as? Feed.Live)?.state?.let(::playerState), feed, remote, way = way, holdLine = holdLine)
                }
            }
        }
        compose.onRoot().captureRoboImage("build/pictures/$name.png")
    }

    /** The versions, and the way to the licences. Nothing is looked up: the update check waits for look(). */
    @Test
    fun firmware() {
        compose.setContent {
            DeckTheme { Faceplate { Column(Modifier.padding(20.dp)) { FirmwareSection(updatesFor(BridgeClient("127.0.0.1:9"), null, "de4d8d2f", rememberCoroutineScope())) } } }
        }
        compose.onRoot().captureRoboImage("build/pictures/firmware.png")
        compose.onNodeWithText("LICENCES").performClick()
        val opened = shadowOf(RuntimeEnvironment.getApplication()).nextStartedActivity
        assertEquals(LicencesActivity::class.java.name, opened.component?.className)
    }

    @Test
    fun playing() = picture("player-playing", PLAYING, Way("MR 780", back = true) {})

    @Test
    fun stopped() = picture("player-stopped", STOPPED, Way("MR 780", back = false) {})

    @Test
    fun open() = picture("player-open", """{"power": "on", "lcd": ["    OPEN    "], "icons": "00000000000000000000", "transport": "open"}""")

    /** Held, paused, while the MR 780's valves warm up. */
    @Test
    fun waiting() = picture("player-waiting", WAITING, holdLine = holdLine(AmpNow("on", 22, "cd"), "Magnat MR 780"))

    @Test
    fun lost() = picture("player-lost", null)

    @Test
    fun icon() {
        compose.setContent {
            androidx.compose.foundation.layout.Box(Modifier.size(216.dp).clip(RoundedCornerShape(48.dp))) {
                Image(painterResource(R.drawable.ic_background), null, Modifier.fillMaxSize())
                Image(painterResource(R.drawable.ic_foreground), null, Modifier.fillMaxSize())
            }
        }
        compose.onRoot().captureRoboImage("build/pictures/icon.png")
    }

    private companion object {
        const val PLAYING = """{"power": "on", "lcd": ["  3    2:17 "], "icons": "00000000000804000000", "transport": "playing",
            "media": {"track": 3, "elapsed_s": 137}, "disc": {"tracks": 12, "total_s": 3697}}"""
        const val WAITING = """{"power": "on", "lcd": ["  1    0:01 "], "icons": "0000000000000C000000", "transport": "paused",
            "media": {"track": 1, "elapsed_s": 1}, "disc": {"tracks": 12, "total_s": 3697},
            "hold": {"by": "MR780-D8A4"}}"""
        const val STOPPED = """{"power": "on", "lcd": [" 12   61:37 "], "icons": "00000000000004000000", "transport": "stopped",
            "media": {"track": null, "elapsed_s": null}, "disc": {"tracks": 12, "total_s": 3697}}"""
    }
}
