package com.alemser.sp103.amp

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.alemser.amplink.core.BridgeClient
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.io.IOException

/**
 * The commands to the amp, one request at a time: the bridge answers "busy" to a second one, and a tone step takes
 * a second or two (the bridge walks the amp's Function menu, devices/sp103/firmware/control.py). A key or a setting
 * touched while another is going out is dropped; the knob's steps queue up ([queued]) and go out one by one.
 */
class Remote(private val client: BridgeClient, private val scope: CoroutineScope) {
    private val line = Mutex()
    private var volumeJob: Job? = null

    /** The key or the setting going out now, if any: the screen marks it and holds the others. */
    var pressing by mutableStateOf<String?>(null)
        private set

    /** Volume steps still to go out; negative is down. */
    var pendingVolume by mutableIntStateOf(0)
        private set

    var error by mutableStateOf<String?>(null)
        private set

    fun press(key: String) = send(key) { client.press(key) }

    /** One step of bass, treble or balance. */
    fun step(target: String, up: Boolean) = send(target) { client.step(target, up) }

    /** Loudness or the speakers, on or off. */
    fun switch(target: String, on: Boolean) = send(target) { client.switch(target, on) }

    private fun send(what: String, request: suspend () -> Unit) {
        if (pressing != null) return
        pressing = what
        error = null
        scope.launch {
            try {
                line.withLock { request() }
            } catch (e: IOException) {
                error = e.message ?: NO_ANSWER
            } finally {
                pressing = null
            }
        }
    }

    /** The knob turned by [by] steps. */
    fun turn(by: Int) {
        pendingVolume = queued(pendingVolume, by)
        if (volumeJob?.isActive == true) return
        error = null
        volumeJob = scope.launch {
            try {
                while (pendingVolume != 0) {
                    val up = pendingVolume > 0
                    line.withLock { client.step(Amp.VOLUME, up) }
                    // The knob may have turned back meanwhile: take the step off only if it still points this way.
                    if (pendingVolume != 0 && (pendingVolume > 0) == up) pendingVolume -= if (up) 1 else -1
                }
            } catch (e: IOException) {
                pendingVolume = 0
                error = e.message ?: NO_ANSWER
            }
        }
    }

    private companion object {
        const val NO_ANSWER = "The amp's bridge didn't answer"
    }
}
