package com.alemser.kx393.ui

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
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.LocalNetwork
import com.alemser.amplink.core.discover
import com.alemser.kx393.deck.Keys
import com.alemser.kx393.deck.MODEL
import com.alemser.kx393.deck.Remote
import com.alemser.kx393.deck.deckState
import kotlinx.coroutines.delay
import java.io.IOException

/**
 * The deck at [host]: its description read once, then the panel over one live state. The only place that keeps the
 * bridge's `/events` open, and only while the app is on show (docs/contract-v2.md, "For the app").
 */
@Composable
fun DeckHost(host: String, way: Way?, onLookAgain: () -> Unit) {
    val client = remember(host) { BridgeClient(host) }
    var description by remember(client) { mutableStateOf<Description?>(null) }
    var error by remember(client) { mutableStateOf<String?>(null) }
    LaunchedEffect(client) {
        error = null
        while (description == null) {
            try {
                description = client.description()
            } catch (e: IOException) {
                // The bridge stays up in standby: no answer means the deck unplugged, or the Wi-Fi out of reach.
                error = e.message ?: "no answer"
                delay(RETRY_MS)
            }
        }
    }
    val found = description
    if (found == null) {
        Off(host, error, way, onLookAgain)
    } else {
        Live(client, remember(found) { Keys(found) }, found, way)
    }
}

@Composable
private fun Live(client: BridgeClient, keys: Keys, description: Description, way: Way?) {
    val stream = remember(client) { client.feed() }
    val feed by stream.collectAsStateWithLifecycle(Feed.Connecting)
    val state = (feed as? Feed.Live)?.state?.let(::deckState)
    val scope = rememberCoroutineScope()
    val remote = remember(client) { Remote(client, scope) }
    val updates = remember(client) { Updates(client, description.firmware, description.bridgeVersion, scope) }
    LaunchedEffect(updates) { updates.look() }
    DeckScreen(keys, state, feed, remote, Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding(), way, updates)
}

/** The bridge isn't answering: it stays on in standby, so the deck is unplugged or out of the Wi-Fi's reach. Keep trying. */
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
                Display(null, Modifier.padding(horizontal = 16.dp, vertical = 16.dp), powered = false)
            }
            Spacer(Modifier.height(28.dp))
            Text("KX-393", style = TextStyle(color = Panel.Print, fontSize = 22.sp, letterSpacing = 4.sp))
            Spacer(Modifier.height(10.dp))
            if (error == null) {
                Print("Opening the deck at $host", color = Panel.PrintDim)
            } else {
                Text("The deck's bridge doesn't answer.", style = body(Panel.Print, 15), textAlign = TextAlign.Center)
                Spacer(Modifier.height(6.dp))
                Text("It stays on in standby, so the deck is unplugged or out of the Wi-Fi's reach. This page opens by itself when it answers.",
                    style = body(Panel.PrintDim, 13), textAlign = TextAlign.Center)
                Spacer(Modifier.height(18.dp))
                TextButton(onClick = onLookAgain) { Print("Look for it on the Wi-Fi again", size = 11.sp) }
                Print("At $host", size = 9.sp, color = Panel.PrintOff)
            }
        }
    }
}

/**
 * The first time: the app asks the Wi-Fi who is a DeviceLink bridge until a KX-393 answers (docs/contract-v2.md,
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
            Display(null, Modifier.padding(horizontal = 16.dp, vertical = 16.dp))
        }
        Spacer(Modifier.height(28.dp))
        Text("KX-393", style = TextStyle(color = Panel.Print, fontSize = 22.sp, letterSpacing = 4.sp))
        Spacer(Modifier.height(10.dp))
        Print("Looking for the deck on this Wi-Fi", color = Panel.PrintDim)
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
                focusedBorderColor = Panel.Print, unfocusedBorderColor = Panel.GlassEdge,
                focusedLabelColor = Panel.Print, unfocusedLabelColor = Panel.PrintDim, cursorColor = Panel.Print,
            ),
            modifier = Modifier.fillMaxWidth(),
        )
        TextButton(onClick = { onFound(address) }, enabled = address.isNotEmpty()) { Print("Connect", size = 12.sp) }
        Spacer(Modifier.height(12.dp))
        Text("The deck must be plugged in, its bridge on the same Wi-Fi as this phone.",
            style = body(Panel.PrintDim, 13), textAlign = TextAlign.Center)
    }
}

/** Chosen: each search already listens for about 2 s; a short rest between them keeps the radio quiet. */
private const val RETRY_MS = 3_000L
