package com.alemser.sp103.amp

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.alemser.amplink.core.OnPlay
import com.alemser.amplink.core.SelectOption
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonPrimitive
import java.io.IOException

/**
 * The owner's choices as the bridge keeps them (settings.py), shared by every screen: read once when the amp opens,
 * changed one setting at a time. [settings] stays null until read, and the screens then offer nothing to change.
 */
class Owner(private val routes: OwnRoutes, private val scope: CoroutineScope) {
    var settings by mutableStateOf<JsonObject?>(null)
        private set
    var fields by mutableStateOf<List<Field>>(emptyList())
        private set

    /** Why the last read or change failed, and the setting it was about (null for a read). */
    var error by mutableStateOf<String?>(null)
        private set
    var errorAt by mutableStateOf<String?>(null)
        private set
    var saving by mutableStateOf(false)
        private set

    private var loading = false

    /**
     * Reads the settings if they aren't read yet: called when the amp opens, on every page change and when the
     * connection comes back, so a bridge that was restarting or updating when the app opened is asked again.
     */
    fun load() {
        if (settings != null || loading) return
        loading = true
        scope.launch {
            try {
                fields = routes.fields()
                settings = routes.settings()
                error = null
            } catch (e: IOException) {
                error = e.message
                errorAt = null
            } finally {
                loading = false
            }
        }
    }

    /** Sets [id] to [value]; [then] runs once the bridge has kept it. */
    fun change(id: String, value: JsonPrimitive, then: () -> Unit = {}) = change(buildJsonObject { put(id, value) }, id, then)

    /** Several settings in one go, by id; a refusal is shown at [at]. */
    private fun change(changes: JsonObject, at: String?, then: () -> Unit = {}) {
        if (saving) return
        saving = true
        error = null
        scope.launch {
            try {
                settings = routes.change(changes)
                then()
                // The bridge labels some settings with the inputs' names: a new name is a new list.
                if (changes.keys.any { it.startsWith(INPUT_NAMES) }) {
                    fields = try {
                        routes.fields()
                    } catch (_: IOException) {
                        fields              // the change itself was kept: the old labels do until the next read
                    }
                }
            } catch (e: IOException) {
                error = e.message ?: "The amp's bridge didn't answer"
                errorAt = at
            } finally {
                saving = false
            }
        }
    }

    // ------------------------------------------------------------------------------------------ linked devices

    /**
     * Whether this bridge keeps links (devices/sp103/firmware/wake.py, since 2026-12-16): an older firmware has no
     * such settings, and the Source page then offers the inputs only.
     */
    val links: Boolean get() = settings?.containsKey("$LINKS$A_LINKED_INPUT") == true

    /** The device linked to each input, by input id: its discovery name ("CDS300-D85E"). */
    fun linked(): Map<String, String> = settings.orEmpty().filterKeys { it.startsWith(LINKS) }
        .mapKeys { it.key.removePrefix(LINKS) }.mapValues { it.value.jsonPrimitive.content }.filterValues { it.isNotEmpty() }

    /** The owner's name for input [id], "" while it keeps the amp's own. */
    fun named(id: String): String = text(INPUT_NAMES + (AMP_NAME[id] ?: id))

    /** What to call [option] now: the owner's name as the bridge keeps it, else the amp's own. */
    fun nameOf(option: SelectOption): String =
        if (settings == null) option.name else named(option.id).ifEmpty { AMP_NAME[option.id] ?: option.name }

    /** [id]'s name and linked device together: "" clears either. */
    fun input(id: String, name: String, link: String) = change(buildJsonObject {
        put(INPUT_NAMES + (AMP_NAME[id] ?: id), JsonPrimitive(name))
        put(LINKS + id, JsonPrimitive(link))
    }, at = LINKS + id)

    /** What a linked device starting to play does: turn the amp on, and put it on that device's input. */
    val onPlay: OnPlay get() = OnPlay(flag(ON_PLAY_POWER), flag(ON_PLAY_INPUT))

    fun onPlay(power: Boolean, input: Boolean) = change(buildJsonObject {
        put(ON_PLAY_POWER, JsonPrimitive(power))
        put(ON_PLAY_INPUT, JsonPrimitive(input))
    }, at = ON_PLAY_POWER)

    fun text(id: String): String = settings?.get(id)?.jsonPrimitive?.content.orEmpty()
    fun flag(id: String): Boolean = settings?.get(id)?.jsonPrimitive?.booleanOrNull == true
    fun number(id: String): Int? = settings?.get(id)?.jsonPrimitive?.intOrNull

    /** The settings as if the bridge had answered them: for the picture tests, which have no bridge. */
    internal fun preset(given: JsonObject, described: List<Field>) {
        settings = given
        fields = described
    }

    companion object {
        private const val INPUT_NAMES = "inputs."
        private const val A_LINKED_INPUT = "cd"
        private const val ON_PLAY_POWER = "on_play.power"
        private const val ON_PLAY_INPUT = "on_play.input"

        /** The settings the Source page draws itself: the Display page leaves them out of its list. */
        const val LINKS = "links."
        const val ON_PLAY = "on_play."
    }
}
