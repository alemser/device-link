package com.alemser.cds300.ui

import android.content.Context
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshots.SnapshotStateList
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.edit
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.repeatOnLifecycle
import com.alemser.amplink.core.AmpGate
import com.alemser.amplink.core.AmpNow
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.LocalNetwork
import com.alemser.amplink.core.OceanoFinder
import com.alemser.amplink.core.OceanoListener
import com.alemser.amplink.core.discover
import com.alemser.amplink.core.holdLine
import com.alemser.cds300.player.MODEL
import com.alemser.cds300.player.Player
import com.alemser.cds300.player.Remote
import com.alemser.cds300.player.playerState
import kotlinx.coroutines.delay
import java.io.IOException

/**
 * The player at [host]: its description read once, then the panel over one live state. The only place that keeps the
 * bridge's `/events` open, and only while the app is on show (docs/contract-v2.md, "For the app").
 */
@Composable
fun PlayerHost(host: String, way: Way?, onLookAgain: () -> Unit) {
    val client = remember(host) { BridgeClient(host) }
    var description by remember(client) { mutableStateOf<Description?>(null) }
    var error by remember(client) { mutableStateOf<String?>(null) }
    LaunchedEffect(client) {
        error = null
        while (description == null) {
            try {
                description = client.description()
            } catch (e: IOException) {
                // The bridge lives off the player's mains: off, it is gone. Keep asking, so switching on is enough.
                error = e.message ?: "no answer"
                delay(RETRY_MS)
            }
        }
    }
    val found = description
    if (found == null) {
        Off(host, error, way, onLookAgain)
    } else {
        Live(client, remember(found) { Player(found) }, found, way)
    }
}

@Composable
private fun Live(client: BridgeClient, player: Player, description: Description, way: Way?) {
    val stream = remember(client) { client.feed() }
    val feed by stream.collectAsStateWithLifecycle(Feed.Connecting)
    val state = (feed as? Feed.Live)?.state?.let(::playerState)
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val local = remember { LocalNetwork(context.applicationContext) }
    val gate = remember(client) { AmpGate(description.name, { discover(open = local::wifiSocket) }) }
    val oceanos = rememberOceanos()
    val listener = remember { OceanoListener() }
    val remote = remember(client) { Remote(client, scope, gate) { listener.heard(oceanos.toList(), it.amp.host) } }
    val updates = remember(client) { Updates(client, description.firmware, description.bridgeVersion, scope) }
    LaunchedEffect(updates) { updates.look() }
    // The amp is looked for as the panel opens, so the first play doesn't wait for the Wi-Fi's answers.
    LaunchedEffect(gate) { gate.amp() }
    PlayerScreen(player, state, feed, remote, Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding(), way, updates,
        heldLine(gate, held = state?.hold != null))
}

/**
 * The line under the display while the player is held: the amp's own state, read each second, says whether it is
 * turning on or how many seconds of warm-up are left. Null when the player is not held.
 */
@Composable
private fun heldLine(gate: AmpGate, held: Boolean): String? {
    var label by remember(gate) { mutableStateOf("amplifier") }
    var now by remember(gate) { mutableStateOf<AmpNow?>(null) }
    LaunchedEffect(gate, held) {
        now = null
        if (!held) return@LaunchedEffect
        val amp = gate.amp() ?: return@LaunchedEffect
        label = amp.label
        while (true) {
            now = try {
                gate.now(amp.host)
            } catch (_: IOException) {
                null
            }
            delay(HOLD_POLL_MS)
        }
    }
    return if (held) holdLine(now, label) else null
}

/**
 * The Oceanos on this Wi-Fi, found by their announcements while the panel is on show (core's OceanoFinder) and kept
 * between runs, so a play right after the app opens doesn't wait for the Wi-Fi's announcements. Only asked when the
 * amp is on another input (Remote): nothing to set.
 */
@Composable
private fun rememberOceanos(): SnapshotStateList<String> {
    val context = LocalContext.current
    val prefs = remember { context.getSharedPreferences(OCEANOS_PREFS, Context.MODE_PRIVATE) }
    val found = remember { mutableStateListOf<String>().apply { addAll(prefs.getString(OCEANOS, null).orEmpty().split(' ').filter { it.isNotEmpty() }) } }
    val finder = remember { OceanoFinder(context.applicationContext) { OceanoListener().isOceano(it) } }
    val owner = LocalLifecycleOwner.current
    LaunchedEffect(finder, owner) {
        owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            finder.watch { base ->
                if (base !in found) {
                    found += base
                    // A board that moved leaves its old address behind: each costs a timeout when asked, so few are kept.
                    while (found.size > MAX_OCEANOS) found.removeAt(0)
                    prefs.edit { putString(OCEANOS, found.joinToString(" ")) }
                }
            }
        }
    }
    return found
}

/**
 * The bridge isn't answering. The CD-S300 has no standby (its power key switches the mains), so this is almost always
 * the player switched off: say so, keep trying, and offer to look afresh in case it moved.
 */
@Composable
private fun Off(host: String, error: String?, way: Way?, onLookAgain: () -> Unit) {
    Column(Modifier.fillMaxSize().statusBarsPadding().padding(20.dp)) {
        if (way != null) Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.End) { WayChip(way) }
        Column(
            Modifier.fillMaxSize().padding(8.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            Glass(Modifier.fillMaxWidth()) {
                Display("", emptySet(), Modifier.padding(horizontal = 16.dp, vertical = 18.dp), powered = false)
            }
            Spacer(Modifier.height(28.dp))
            Text("CD-S300", style = TextStyle(color = Deck.Print, fontSize = 22.sp, letterSpacing = 4.sp))
            Spacer(Modifier.height(10.dp))
            if (error == null) {
                Print("Opening the player at $host", color = Deck.PrintDim)
            } else {
                Text("The player seems to be off.", style = body(Deck.Print, 15), textAlign = TextAlign.Center)
                Spacer(Modifier.height(6.dp))
                Text("Switch it on at its power key: this page opens by itself when its bridge answers.",
                    style = body(Deck.PrintDim, 13), textAlign = TextAlign.Center)
                Spacer(Modifier.height(18.dp))
                TextButton(onClick = onLookAgain) { Print("Look for it on the Wi-Fi again", size = 11.sp) }
                Print("At $host", size = 9.sp, color = Deck.PrintOff)
            }
        }
    }
}

/**
 * The first time: the app asks the Wi-Fi who is a DeviceLink bridge until a CD-S300 answers (docs/contract-v2.md,
 * Discovery), or takes an address typed in.
 */
@Composable
fun FindScreen(local: LocalNetwork, onFound: (String) -> Unit) {
    var address by remember { mutableStateOf("") }
    LaunchedEffect(Unit) {
        while (true) {
            val found = try {
                discover(open = local::wifiSocket).firstOrNull { it.model == MODEL }
            } catch (_: IOException) {
                null
            }
            if (found != null) {
                onFound(found.ip)
                return@LaunchedEffect
            }
            delay(RETRY_MS)
        }
    }
    Column(
        Modifier.fillMaxSize().safeDrawingPadding().padding(28.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Glass(Modifier.fillMaxWidth()) {
            Display("  SEARCHING ", emptySet(), Modifier.padding(horizontal = 16.dp, vertical = 18.dp))
        }
        Spacer(Modifier.height(28.dp))
        Text("CD-S300", style = TextStyle(color = Deck.Print, fontSize = 22.sp, letterSpacing = 4.sp))
        Spacer(Modifier.height(10.dp))
        Print("Looking for the player on this Wi-Fi", color = Deck.PrintDim)
        Spacer(Modifier.height(40.dp))
        OutlinedTextField(
            value = address,
            onValueChange = { address = it.trim() },
            label = { Text("Or its address") },
            placeholder = { Text("192.168.1.50") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Go),
            keyboardActions = KeyboardActions(onGo = { if (address.isNotEmpty()) onFound(address) }),
            colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = Deck.Print, unfocusedBorderColor = Deck.GlassEdge,
                focusedLabelColor = Deck.Print, unfocusedLabelColor = Deck.PrintDim, cursorColor = Deck.Print,
            ),
            modifier = Modifier.fillMaxWidth(),
        )
        TextButton(onClick = { onFound(address) }, enabled = address.isNotEmpty()) { Print("Connect", size = 12.sp) }
        Spacer(Modifier.height(12.dp))
        Text("The player must be switched on, its bridge on the same Wi-Fi as this phone.",
            style = body(Deck.PrintDim, 13), textAlign = TextAlign.Center)
    }
}

/** Chosen: each search already listens for about 2 s; the bridge needs some seconds to join the Wi-Fi after power-on. */
private const val RETRY_MS = 3_000L

/** Chosen: the warm-up counts in seconds, and the amp's bridge answers a state in a few ms. */
private const val HOLD_POLL_MS = 1_000L

private const val OCEANOS_PREFS = "cds300"
private const val OCEANOS = "oceanos"
private const val MAX_OCEANOS = 3
