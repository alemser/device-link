package com.alemser.mr780.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.background
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Feed
import com.alemser.mr780.amp.Amp
import com.alemser.mr780.amp.Remote
import com.alemser.mr780.amp.ampState
import java.io.IOException

/**
 * The amp at [host]: its description read once, then its screens over one live state. The only place that keeps the
 * bridge's `/events` open, and only while the app is on show (docs/contract-v2.md, "For the app").
 */
@Composable
fun AmpScreen(host: String, onLookAgain: () -> Unit) {
    val client = remember(host) { BridgeClient(host) }
    var description by remember(client) { mutableStateOf<Description?>(null) }
    var error by remember(client) { mutableStateOf<String?>(null) }
    var attempt by remember(client) { mutableIntStateOf(0) }
    LaunchedEffect(client, attempt) {
        error = null
        try {
            description = client.description()
        } catch (e: IOException) {
            error = e.message ?: "The amp's bridge didn't answer"
        }
    }
    val found = description
    if (found == null) {
        Unreachable(host, error, onRetry = { attempt++ }, onLookAgain = onLookAgain)
    } else {
        Screens(client, remember(found) { Amp(found) })
    }
}

@Composable
private fun Screens(client: BridgeClient, amp: Amp) {
    val stream = remember(client) { client.feed() }
    val feed by stream.collectAsStateWithLifecycle(Feed.Connecting)
    val state = (feed as? Feed.Live)?.state?.let(::ampState)
    val scope = rememberCoroutineScope()
    val remote = remember(client) { Remote(client, scope) }
    var tab by rememberSaveable { mutableStateOf(Tab.PANEL) }
    BackHandler(enabled = tab != Tab.PANEL) { tab = Tab.PANEL }

    Column(Modifier.fillMaxSize().statusBarsPadding()) {
        val page = Modifier.weight(1f).fillMaxWidth()
        when (tab) {
            Tab.PANEL -> PanelScreen(amp, state, feed, remote, onInputs = { tab = Tab.INPUTS }, modifier = page)
            Tab.INPUTS -> InputsScreen(amp, state, feed, remote, modifier = page)
        }
        Tabs(tab, onPick = { tab = it })
    }
}

private enum class Tab(val label: String) { PANEL("Panel"), INPUTS("Source") }

/** The bar at the bottom: one word per screen, the current one under a small light. */
@Composable
private fun Tabs(current: Tab, onPick: (Tab) -> Unit) {
    Column(Modifier.fillMaxWidth().background(Color.Black.copy(alpha = 0.45f)).navigationBarsPadding()) {
        Box(Modifier.fillMaxWidth().height(1.dp).background(Panel.GlassEdge.copy(alpha = 0.6f)))
        Row(Modifier.fillMaxWidth()) {
            Tab.entries.forEach { tab ->
                Column(
                    Modifier.weight(1f).clickable(onClickLabel = tab.label) { onPick(tab) }.padding(top = 4.dp, bottom = 12.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Light(on = tab == current, color = Panel.Ink, size = 4.dp)
                    Print(tab.label, size = 11.sp, color = if (tab == current) Panel.Print else Panel.PrintDim)
                }
            }
        }
    }
}

/** The bridge isn't answering at the address the app kept: try it again, or look for the amp afresh. */
@Composable
private fun Unreachable(host: String, error: String?, onRetry: () -> Unit, onLookAgain: () -> Unit) {
    Column(
        Modifier.fillMaxSize().padding(28.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Valves(heat = 0f, Modifier.width(132.dp).height(96.dp))
        Spacer(Modifier.height(28.dp))
        if (error == null) {
            Print("Opening the amp at $host", color = Panel.PrintDim)
        } else {
            Text(error, style = TextStyle(color = Panel.Alert, fontSize = 14.sp), textAlign = TextAlign.Center)
            Spacer(Modifier.height(6.dp))
            Print("At $host", color = Panel.PrintDim)
            Spacer(Modifier.height(18.dp))
            TextButton(onClick = onRetry) { Print("Try again", size = 12.sp) }
            TextButton(onClick = onLookAgain) { Print("Look for the amp again", size = 12.sp) }
        }
    }
}
