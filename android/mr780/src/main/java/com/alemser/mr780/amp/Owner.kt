package com.alemser.mr780.amp

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import java.io.IOException

/**
 * The owner's choices as the bridge keeps them (settings.py), shared by every screen: read once when the amp opens,
 * changed one PATCH at a time. [settings] stays null until read; a bridge without the route (an older firmware)
 * leaves it null and the screens offer nothing to change.
 */
class Owner(val routes: OwnRoutes, private val scope: CoroutineScope) {
    var settings by mutableStateOf<AmpSettings?>(null)
        private set
    var error by mutableStateOf<String?>(null)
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
                settings = routes.settings()
                error = null
            } catch (e: IOException) {
                error = e.message
            } finally {
                loading = false
            }
        }
    }

    fun change(changes: JsonObject, then: () -> Unit = {}) {
        if (saving) return
        saving = true
        error = null
        scope.launch {
            try {
                settings = routes.change(changes)
                then()
            } catch (e: IOException) {
                error = e.message ?: "The amp's bridge didn't answer"
            } finally {
                saving = false
            }
        }
    }

    /**
     * [input]'s name and linked device together: "" clears either. [turntable], when given, adds the input to or takes
     * it off the inputs that show the stylus's wear.
     */
    fun input(input: String, name: String, link: String, turntable: Boolean? = null) = change(buildJsonObject {
        put("inputs", buildJsonObject { put(input, JsonPrimitive(name)) })
        put("links", buildJsonObject { put(input, JsonPrimitive(link)) })
        val current = settings?.turntables.orEmpty()
        if (turntable != null && turntable != (input in current)) {
            val chosen = if (turntable) current + input else current - input
            put("turntables", JsonArray(chosen.map { JsonPrimitive(it) }))
        }
    })

    /** What a linked device starting to play does: turn the amp on, and put it on that device's input. */
    fun onPlay(power: Boolean, input: Boolean) = change(buildJsonObject {
        put("on_play", buildJsonObject {
            put("power", JsonPrimitive(power))
            put("input", JsonPrimitive(input))
        })
    })

    fun welcome(text: String) = change(buildJsonObject { put("welcome", JsonPrimitive(text)) })

    /** The meters on the display: on or off, or another model. */
    fun vu(on: Boolean? = null, model: String? = null) = change(buildJsonObject {
        put("vu", buildJsonObject {
            on?.let { put("on", JsonPrimitive(it)) }
            model?.let { put("model", JsonPrimitive(it)) }
        })
    })

    fun limits(limits: Limits) = change(buildJsonObject {
        put("temperature", buildJsonObject {
            put("warn_c", JsonPrimitive(limits.warnC))
            put("hot_c", JsonPrimitive(limits.hotC))
        })
    })

    /** The settings as if the bridge had answered them: for the picture tests, which have no bridge. */
    internal fun preset(given: AmpSettings) {
        settings = given
    }

    /** The input's name: the owner's, else the amp's own. */
    fun nameOf(id: String, original: String) = settings?.inputs?.get(id) ?: original
}
