package com.alemser.sp103.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.width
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
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.LocalNetwork
import com.alemser.amplink.core.discover
import com.alemser.sp103.amp.MODEL
import com.alemser.sp103.amp.centred
import kotlinx.coroutines.delay
import java.io.IOException

/**
 * Looking for the amp: the app asks the Wi-Fi who is a DeviceLink bridge (docs/contract-v2.md, Discovery) until an
 * SP103 answers. An address can be typed in instead, for a bridge discovery doesn't reach.
 */
@Composable
fun FindScreen(local: LocalNetwork, onFound: (String) -> Unit) {
    var address by remember { mutableStateOf("") }
    LaunchedEffect(Unit) {
        while (true) {
            val found = try {
                discover(open = local::wifiSocket).firstOrNull { it.model == MODEL }
            } catch (_: IOException) {
                null        // no Wi-Fi right now: ask again
            }
            if (found != null) {
                onFound(found.ip)
                return@LaunchedEffect
            }
            delay(SEARCH_EVERY_MS)
        }
    }
    Column(
        Modifier.fillMaxSize().safeDrawingPadding().padding(28.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Lcd(listOf(centred("SP103"), centred("Searching...")), Modifier.width(260.dp))
        Spacer(Modifier.height(28.dp))
        Print("Looking for the amp on this Wi-Fi", color = Panel.PrintDim)
        Spacer(Modifier.height(44.dp))
        OutlinedTextField(
            value = address,
            onValueChange = { address = it.trim() },
            label = { Text("Or its address") },
            placeholder = { Text("192.168.1.50") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Go),
            keyboardActions = KeyboardActions(onGo = { if (address.isNotEmpty()) onFound(address) }),
            colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = Panel.Lit, unfocusedBorderColor = Panel.GlassEdge,
                focusedLabelColor = Panel.Lit, unfocusedLabelColor = Panel.PrintDim, cursorColor = Panel.Lit,
            ),
            modifier = Modifier.fillMaxWidth(),
        )
        TextButton(onClick = { onFound(address) }, enabled = address.isNotEmpty()) { Print("Connect", size = 12.sp) }
        Spacer(Modifier.height(12.dp))
        Text(
            "The amp must be plugged in (standby is enough) and its bridge on the same Wi-Fi as this phone.",
            style = TextStyle(color = Panel.PrintDim, fontSize = 13.sp), textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(20.dp))
        LicencesButton()
    }
}

/** Chosen: each search already listens for about 2 s; a short rest between them keeps the radio quiet. */
private const val SEARCH_EVERY_MS = 2_000L
