package com.alemser.sl3.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.repeatOnLifecycle
import com.alemser.amplink.core.AmpGate
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.LocalNetwork
import com.alemser.amplink.core.OceanoFinder
import com.alemser.amplink.core.discover
import com.alemser.sl3.R
import com.alemser.sl3.turntable.BridgeLink
import com.alemser.sl3.turntable.Keys
import com.alemser.sl3.turntable.Listening
import com.alemser.sl3.turntable.MODEL
import com.alemser.sl3.turntable.Remote
import com.alemser.sl3.turntable.Seeker
import com.alemser.sl3.turntable.hearing
import com.alemser.sl3.turntable.turntableState
import kotlinx.coroutines.delay
import java.io.IOException

/**
 * The turntable at [host]: its description read once, then the page over one live state. The only place that keeps
 * the bridge's `/events` open, and only while the app is on show (docs/contract-v2.md, "For the app").
 */
@Composable
fun TurntableHost(host: String, way: Way?, own: AppUpdates?, listening: Listening, finder: OceanoFinder, onAmp: (String) -> Unit, onLookAgain: () -> Unit) {
    val client = remember(host) { BridgeClient(host) }
    var description by remember(client) { mutableStateOf<Description?>(null) }
    var error by remember(client) { mutableStateOf<String?>(null) }
    LaunchedEffect(client) {
        error = null
        while (description == null) {
            try {
                description = client.description()
            } catch (e: IOException) {
                // The SL-3 has no standby: its power switch cuts the bridge too. No answer is the ordinary "off".
                error = e.message ?: "no answer"
                delay(RETRY_MS)
            }
        }
    }
    val found = description
    if (found == null) {
        Off(host, error, way, onLookAgain, own)
    } else {
        Live(client, remember(found) { Keys(found) }, found, way, own, listening, finder, onAmp)
    }
}

@Composable
private fun Live(
    client: BridgeClient, keys: Keys, description: Description, way: Way?, own: AppUpdates?, listening: Listening,
    finder: OceanoFinder, onAmp: (String) -> Unit,
) {
    val stream = remember(client) { client.feed() }
    val feed by stream.collectAsStateWithLifecycle(Feed.Connecting)
    val state = (feed as? Feed.Live)?.state?.let(::turntableState)
    val scope = rememberCoroutineScope()
    val remote = remember(client) { Remote(BridgeLink(client), scope) }
    val updates = remember(client) { Updates(client, description.firmware, description.bridgeVersion, scope) }
    LaunchedEffect(updates) { updates.look() }
    // The way across leads to the amp whose links name this turntable.
    val context = LocalContext.current
    val local = remember { LocalNetwork(context.applicationContext) }
    val gate = remember(client) { AmpGate(description.name, { discover(open = local::wifiSocket) }) }
    val shown = LocalLifecycleOwner.current
    LaunchedEffect(gate, shown) { shown.repeatOnLifecycle(Lifecycle.State.STARTED) { gate.amp()?.let { onAmp(it.model) } } }
    // The Oceano hears the whole system: it is looked for and asked only while this turntable plays.
    val hearing = hearing(state)
    LaunchedEffect(listening, finder, hearing, shown) {
        shown.repeatOnLifecycle(Lifecycle.State.STARTED) { listening.follow(hearing, description.name, finder::watch) }
    }
    val seeker = remember(client) { Seeker() }
    TurntableScreen(
        keys, state, feed, remote, Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding().imePadding(), way, updates, own,
        playing = listening.live(), seeker = seeker,
        provider = PROVIDER.takeIf { listening.answer != null }, idle = listening.answer?.says,
    )
}

/**
 * The bridge isn't answering, which on this turntable is what "switched off" looks like: the power switch cuts
 * everything. Keep trying: the page opens by itself a few seconds after the turntable is switched on.
 */
@Composable
fun Off(host: String, error: String?, way: Way?, onLookAgain: () -> Unit, own: AppUpdates? = null) {
    Column(Modifier.fillMaxSize().statusBarsPadding().padding(20.dp)) {
        UpdateStrip(own)
        if (way != null) Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.End) { WayChip(way) }
        Column(
            Modifier.fillMaxSize().padding(8.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            Plinth(null, if (error == null) "Opening" else "Off", null, Modifier.fillMaxWidth(0.82f), powered = false)
            Spacer(Modifier.height(26.dp))
            if (error == null) {
                Print("${stringResource(R.string.app_name)}, at $host", color = Panel.PrintDim)
            } else {
                Text("The turntable is switched off.", style = body(Panel.Print, 15), textAlign = TextAlign.Center)
                Spacer(Modifier.height(6.dp))
                Text("Its power switch cuts everything, the bridge too, so the app cannot switch it on. This page opens by itself a few seconds after you do.",
                    style = body(Panel.PrintDim, 13), textAlign = TextAlign.Center)
                Spacer(Modifier.height(18.dp))
                TextButton(onClick = onLookAgain) { Print("Look for it on the Wi-Fi again", size = 11.sp) }
                Print("At $host", size = 9.sp, color = Panel.PrintOff)
            }
        }
    }
}

/**
 * The first time: the app asks the Wi-Fi who is a DeviceLink bridge until an SL-3 answers (docs/contract-v2.md,
 * Discovery), or takes an address typed in.
 */
@Composable
fun FindScreen(local: LocalNetwork, own: AppUpdates?, onFound: (String) -> Unit) {
    LaunchedEffect(Unit) { onFound(find(local)) }
    FindPage(own, onFound)
}

/** The search's page, which asks the Wi-Fi nothing itself. */
@Composable
fun FindPage(own: AppUpdates?, onFound: (String) -> Unit) {
    var address by remember { mutableStateOf("") }
    Column(
        Modifier.fillMaxSize().safeDrawingPadding().padding(28.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        UpdateStrip(own)
        Plinth(null, "Looking", null, Modifier.fillMaxWidth(0.82f), powered = false)
        Spacer(Modifier.height(26.dp))
        Print("Looking for the ${stringResource(R.string.app_name)}", color = Panel.PrintDim)
        Spacer(Modifier.height(32.dp))
        OutlinedTextField(
            value = address,
            onValueChange = { address = it.trim() },
            label = { Text("Or its address") },
            placeholder = { Text("192.168.1.50") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Go),
            keyboardActions = KeyboardActions(onGo = { if (address.isNotEmpty()) onFound(address) }),
            colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = Panel.Print, unfocusedBorderColor = Panel.Shade,
                focusedLabelColor = Panel.Print, unfocusedLabelColor = Panel.PrintDim, cursorColor = Panel.Print,
            ),
            modifier = Modifier.fillMaxWidth(),
        )
        TextButton(onClick = { onFound(address) }, enabled = address.isNotEmpty()) { Print("Connect", size = 12.sp) }
        Spacer(Modifier.height(12.dp))
        Text("The turntable must be switched on, its bridge on the same Wi-Fi as this phone.",
            style = body(Panel.PrintDim, 13), textAlign = TextAlign.Center)
        Spacer(Modifier.height(20.dp))
        Print(APP_VERSION, size = 9.sp, color = Panel.PrintOff)
        LicencesButton()
    }
}

/** Asks the Wi-Fi who is a DeviceLink bridge, again and again, until an SL-3 answers: its address. */
private suspend fun find(local: LocalNetwork): String {
    while (true) {
        val found = try {
            discover(open = local::wifiSocket).firstOrNull { it.model == MODEL }
        } catch (_: IOException) {
            null
        }
        if (found != null) return found.ip
        delay(RETRY_MS)
    }
}

/** Chosen: each search already listens for about 2 s; a short rest between them keeps the radio quiet. */
private const val RETRY_MS = 3_000L

/** The provider's name on the page. */
const val PROVIDER = "Oceano"
