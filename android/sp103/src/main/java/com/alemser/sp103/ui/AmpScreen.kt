package com.alemser.sp103.ui

import android.app.Activity
import android.content.Context
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.alemser.amplink.core.AMPLIFIER
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Dismissed
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.FoundBridge
import com.alemser.amplink.core.LocalNetwork
import com.alemser.amplink.core.discover
import com.alemser.amplink.core.Opened
import com.alemser.amplink.core.Siblings
import com.alemser.sp103.PREFS
import com.alemser.sp103.amp.Amp
import com.alemser.sp103.amp.MODEL
import com.alemser.sp103.amp.OwnRoutes
import com.alemser.sp103.amp.Owner
import com.alemser.sp103.amp.Remote
import com.alemser.sp103.amp.ampState
import com.alemser.sp103.amp.centred
import java.io.IOException

/**
 * The amp at [host]: its description read once, then its screens over one live state. The only place that keeps the
 * bridge's `/events` open, and only while the app is on show (docs/contract-v2.md, "For the app").
 */
@Composable
fun AmpScreen(host: String, local: LocalNetwork?, onLookAgain: () -> Unit, activity: Activity? = null, opened: Opened? = null) {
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
        Screens(client, remember(found) { Amp(found) }, local, found, activity, opened)
    }
}

@Composable
private fun Screens(client: BridgeClient, amp: Amp, local: LocalNetwork?, description: Description, activity: Activity?, opened: Opened?) {
    val context = LocalContext.current
    val stream = remember(client) { client.feed() }
    val feed by stream.collectAsStateWithLifecycle(Feed.Connecting)
    val state = (feed as? Feed.Live)?.state?.let(::ampState)
    val scope = rememberCoroutineScope()
    val remote = remember(client) { Remote(client, scope) }
    val owner = remember(client) { Owner(OwnRoutes(client.host), scope) }
    var tab by rememberSaveable { mutableStateOf(Tab.PANEL) }
    BackHandler(enabled = tab != Tab.PANEL) { tab = Tab.PANEL }

    val updates = remember(client) { updatesFor(client, description.firmware, description.bridgeVersion, scope) }
    val shown = LocalLifecycleOwner.current
    LaunchedEffect(updates, shown) { shown.repeatOnLifecycle(Lifecycle.State.STARTED) { updates.look() } }
    LaunchedEffect(owner, tab, feed is Feed.Live) { owner.load() }
    // The other DeviceLink devices: asked once when the amp opens and once each time the Source page does (the
    // contract's discovery runs only while a list is on show).
    var neighbours by remember { mutableStateOf<List<FoundBridge>>(emptyList()) }
    LaunchedEffect(tab == Tab.SOURCE) {
        if (local == null) return@LaunchedEffect
        neighbours = try {
            discover(open = local::wifiSocket).filter { it.kind != AMPLIFIER }
        } catch (_: IOException) {
            neighbours
        }
    }
    // What the device playing into the current input says: one read when the input changes.
    val linkName = state?.inputId?.let { owner.linked()[it] }
    val linkedDevice = neighbours.firstOrNull { it.name == linkName }
    var linked by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(linkName, linkedDevice) {
        linked = linkedDevice?.let { d ->
            val line = try {
                OwnRoutes(d.ip).state().lcd.firstOrNull()?.trim()
            } catch (_: IOException) {
                null
            }
            listOfNotNull(d.title, line?.takeIf { it.isNotEmpty() }).joinToString(LINK_SEPARATOR)
        } ?: linkName
    }
    // The linked device's own app, one touch away from its input; back instead, when that app is the one that opened
    // this (no ever-growing stack of the two apps).
    val linkModel = linkName?.let(Siblings::modelOf)
    val canOpen = remember(linkModel) { activity != null && linkModel != null && Siblings.installed(context, linkModel) }
    val openLinked: (() -> Unit)? = if (canOpen && activity != null && linkModel != null) {
        {
            if (opened?.model == linkModel) Siblings.back(activity)
            else Siblings.open(activity, linkModel, linkedDevice?.ip, NAME, MODEL)
        }
    } else null
    val dismissed = remember { Dismissed(context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)) }
    // The way back to the app that opened this one (core Siblings.kt), when one did.
    val back: Pair<String, () -> Unit>? = if (opened != null && activity != null) opened.from to { Siblings.back(activity) } else null

    Column(Modifier.fillMaxSize().statusBarsPadding()) {
        val page = Modifier.weight(1f).fillMaxWidth()
        when (tab) {
            Tab.PANEL -> PanelScreen(amp, state, feed, remote, owner, onSound = { tab = Tab.SOUND }, onDisplay = { tab = Tab.DISPLAY },
                onSource = { tab = Tab.SOURCE }, modifier = page, updates = updates, back = back, linked = linked,
                onOpenLinked = openLinked)
            Tab.SOURCE -> SourceScreen(amp, state, feed, remote, owner, neighbours, modifier = page, dismissed = dismissed.names,
                onDismiss = dismissed::add)
            Tab.SOUND -> SoundScreen(amp, state, feed, remote, modifier = page)
            Tab.DISPLAY -> DisplayScreen(state, owner, modifier = page, updates = updates)
        }
        Tabs(tab, onPick = { tab = it })
    }
}

private enum class Tab(val label: String) { PANEL("Panel"), SOURCE("Source"), SOUND("Sound"), DISPLAY("Display") }

private const val NAME = "SP103"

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
                    Light(on = tab == current, color = Panel.Lit, size = 4.dp)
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
        Lcd(listOf(centred("SP103"), centred(if (error == null) "Opening..." else "No answer")), Modifier.width(260.dp), lit = error == null)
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
