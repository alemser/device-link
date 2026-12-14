package com.alemser.kx393.ui

import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.alemser.amplink.core.questionFor
import com.alemser.kx393.deck.Remote

/**
 * Under the display while the deck is held for the amp (the bridges' own doing, devices/mr780/firmware/wake.py):
 * what the amp is doing, and its warm-up's seconds (core's holdLine).
 */
@Composable
fun HoldLine(line: String) {
    Text(line, Modifier.fillMaxWidth(), style = body(Panel.Amber, 13), textAlign = TextAlign.Center)
}

/** What the remote has to tell or ask about the amp: music on its other input, or whether to switch it. */
@Composable
fun AmpTalk(remote: Remote) {
    remote.notice?.let { notice ->
        Spacer(Modifier.height(14.dp))
        Text(notice, Modifier.fillMaxWidth(), style = body(Panel.Amber, 13), textAlign = TextAlign.Center)
        TextButton(onClick = remote::dismiss, modifier = Modifier.fillMaxWidth()) { Print("OK", size = 11.sp) }
    }
    remote.question?.let { ask ->
        AlertDialog(
            onDismissRequest = { remote.answer(false) },
            containerColor = Panel.MetalTop,
            title = { Text("The amplifier is on", style = body(Panel.Print, 17)) },
            text = { Text(questionFor(ask), style = body(Panel.Print, 14)) },
            confirmButton = { TextButton(onClick = { remote.answer(true) }) { Print("Switch and play", size = 11.sp) } },
            dismissButton = { TextButton(onClick = { remote.answer(false) }) { Print("Not now", size = 11.sp, color = Panel.PrintDim) } },
        )
    }
}
