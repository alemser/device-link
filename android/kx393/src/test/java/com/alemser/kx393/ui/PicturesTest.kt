package com.alemser.kx393.ui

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
import com.alemser.kx393.R
import com.alemser.kx393.deck.Keys
import com.alemser.kx393.deck.Remote
import com.alemser.kx393.deck.deckState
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

/** Draws the deck's panel to build/pictures/, one PNG per case, without a phone. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = "w411dp-h891dp-420dpi")
class PicturesTest {
    @get:Rule
    val compose = createComposeRule()

    private val keys = Keys(Wire.decodeFromString<Description>(checkNotNull(javaClass.getResource("/kx393-device.json")).readText()))

    private fun picture(name: String, state: String?, sent: String? = null, way: Way? = null, holdLine: String? = null) {
        val feed = state?.let { Feed.Live(Wire.parseToJsonElement(it) as JsonObject) } ?: Feed.Lost("no route to host")
        compose.mainClock.autoAdvance = false       // the cassette's hubs turn for ever while the deck plays
        compose.setContent {
            DeckTheme {
                Faceplate(Modifier.fillMaxSize()) {
                    val remote = Remote(BridgeClient("127.0.0.1:9"), rememberCoroutineScope())
                    if (sent != null) remote.preset(sent, 1_765_140_000_000)
                    DeckScreen(keys, (feed as? Feed.Live)?.state?.let(::deckState), feed, remote, way = way, holdLine = holdLine)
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

    /** Nothing known yet (the bridge just started): only the last key the app sent. */
    @Test
    fun unknown() = picture("deck-unknown", """{"version": 3, "updated_at": 1, "power": null}""", sent = "play", way = Way("MR 780", back = true) {})

    /** What the bridge reads today: power, transport and the counter. */
    @Test
    fun playing() = picture("deck-playing", """{"power": "on", "transport": "playing", "counter": 113}""", sent = "play", way = Way("MR 780", back = false) {})

    /** Held, stopped, while the MR 780's valves warm up. */
    @Test
    fun waiting() = picture("deck-waiting", """{"power": "on", "transport": "stopped", "counter": 2, "hold": {"by": "MR780-D8A4"}}""",
        sent = "play", holdLine = holdLine(AmpNow("on", 22, "tape"), "Magnat MR 780"))

    @Test
    fun standby() = picture("deck-standby", """{"power": "standby"}""", sent = "power_toggle")

    /** With the display's lines read too, some day. */
    @Test
    fun withReader() = picture("deck-reader", """{"power": "on", "transport": "recording", "counter": 412, "tape": "chrome", "dolby": "c"}""")

    @Test
    fun lost() = picture("deck-lost", null)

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
