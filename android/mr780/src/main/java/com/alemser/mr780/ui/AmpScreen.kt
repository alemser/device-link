package com.alemser.mr780.ui

import android.Manifest
import android.app.Activity
import android.content.Context
import android.os.Build
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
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
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.edit
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.alemser.amplink.core.BridgeClient
import com.alemser.amplink.core.Description
import com.alemser.amplink.core.Feed
import com.alemser.amplink.core.FoundBridge
import com.alemser.amplink.core.LocalNetwork
import com.alemser.amplink.core.Opened
import com.alemser.amplink.core.Siblings
import com.alemser.amplink.core.discover
import com.alemser.mr780.alerts.HeatWatch
import com.alemser.mr780.amp.MODEL
import com.alemser.mr780.amp.OwnRoutes
import com.alemser.mr780.amp.Owner
import com.alemser.mr780.amp.Amp
import com.alemser.mr780.amp.Remote
import com.alemser.mr780.amp.ampState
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
    val routes = remember(client) { OwnRoutes(client.host) }
    val owner = remember(client) { Owner(routes, scope) }
    val sleep = remember(client) { Sleep(routes, scope) }
    var tab by rememberSaveable { mutableStateOf(Tab.PANEL) }
    BackHandler(enabled = tab != Tab.PANEL) { tab = Tab.PANEL }

    LaunchedEffect(owner, feed is Feed.Live) { sleep.load() }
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
            discover(open = local::wifiSocket).filter { it.model != MODEL }
        } catch (_: IOException) {
            neighbours
        }
    }
    // What the device playing into the current input says: one read when the input changes.
    val linkName = state?.inputId?.let { owner.settings?.links?.get(it) }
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
    val back: Pair<String, () -> Unit>? = if (opened != null && activity != null) opened.from to { Siblings.back(activity) } else null

    val prefs = remember { context.getSharedPreferences(PREFS, Context.MODE_PRIVATE) }
    var alerts by remember { mutableStateOf(prefs.getBoolean(ALERTS, false)) }
    fun alertsOn(on: Boolean) {
        alerts = on
        prefs.edit { putBoolean(ALERTS, on) }
        HeatWatch.watch(context, on)
    }
    // The devices dismissed from the Source page's offers, by name. On the phone, not on the bridge: the bridge keeps what
    // it acts on (the links); this is only how the page is kept tidy.
    var dismissed by remember { mutableStateOf(prefs.getStringSet(DISMISSED, null)?.toSet() ?: emptySet()) }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted -> alertsOn(granted) }

    Column(Modifier.fillMaxSize().statusBarsPadding()) {
        val page = Modifier.weight(1f).fillMaxWidth()
        when (tab) {
            Tab.PANEL -> PanelScreen(amp, state, feed, remote, owner, sleep, onInputs = { tab = Tab.SOURCE },
                onValves = { tab = Tab.VALVES }, modifier = page, linked = linked, updates = updates,
                onOpenLinked = openLinked, back = back)
            Tab.SOURCE -> InputsScreen(amp, state, feed, remote, owner, neighbours, modifier = page, dismissed = dismissed,
                onDismiss = { name ->
                    dismissed = dismissed + name
                    prefs.edit { putStringSet(DISMISSED, dismissed) }
                })
            Tab.VALVES -> ValvesScreen(amp, state, owner, alerts, onAlerts = { on ->
                if (on && !HeatWatch.canNotify(context) && Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                    permission.launch(Manifest.permission.POST_NOTIFICATIONS)
                } else {
                    alertsOn(on)
                }
            }, modifier = page)
            Tab.DISPLAY -> DisplayScreen(amp, state, feed, remote, owner, modifier = page, updates = updates)
        }
        Tabs(tab, onPick = { tab = it })
    }
}

private enum class Tab(val label: String) { PANEL("Panel"), SOURCE("Source"), VALVES("Valves"), DISPLAY("Display") }

private const val PREFS = "mr780"
private const val NAME = "MR 780"
private const val ALERTS = "heat_alerts"
private const val DISMISSED = "hidden_devices"     // the name app 241 gave it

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
