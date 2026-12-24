package com.alemser.amplink.core

import android.content.SharedPreferences
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.edit

/** The contract's `kind` of an amplifier (docs/contract-v2.md): never a source for another one. */
const val AMPLIFIER = "amplifier"

/**
 * What an amp's app offers to link: for each device [found] and not linked yet, the first free input it most likely
 * plays into. [links] is the device linked to each input, by input id; [inputsFor] is the amp's own, the inputs a kind of
 * device plays into, best first. Left out: other amplifiers, inputs already linked, and the devices the owner
 * [dismissed] (their names), which are linked from an input's own list from then on.
 */
fun suggestions(
    found: List<FoundBridge>, links: Map<String, String>, inputIds: Collection<String>, dismissed: Set<String>,
    inputsFor: (kind: String) -> List<String>,
): List<Pair<FoundBridge, String>> {
    val taken = links.keys.toMutableSet()
    return found.filter { it.kind != AMPLIFIER && it.name !in links.values && it.name !in dismissed }.mapNotNull { device ->
        inputsFor(device.kind).firstOrNull { it in inputIds && it !in taken }?.let { input ->
            taken += input
            device to input
        }
    }
}

/**
 * The devices dismissed from an amp's offers, by name. On the phone ([prefs], the app's), not on the bridge: the bridge
 * keeps what it acts on (the links); this is only how the page is kept tidy.
 */
class Dismissed(private val prefs: SharedPreferences) {
    var names by mutableStateOf(prefs.getStringSet(KEY, null)?.toSet() ?: emptySet())
        private set

    fun add(name: String) {
        names = names + name
        prefs.edit { putStringSet(KEY, names) }
    }

    private companion object {
        const val KEY = "hidden_devices"        // the name the MR 780's app 241 gave it
    }
}
