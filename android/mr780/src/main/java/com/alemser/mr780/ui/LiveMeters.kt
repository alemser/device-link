package com.alemser.mr780.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameMillis
import androidx.compose.ui.Modifier
import com.alemser.mr780.amp.AmpState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.isActive
import kotlinx.coroutines.withContext
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.SocketTimeoutException
import java.util.concurrent.atomic.AtomicReference

/**
 * The display as the owner sees it: the meters, live, while the Pico has them on the glass (state `meters`), else
 * the text. The app asks the same board as the Pico for the levels and moves and draws them as the Pico does, so the
 * two show the same bars.
 */
@Composable
fun Tube(state: AmpState?, modifier: Modifier = Modifier) {
    val model = state?.meters
    val board = state?.levelsFrom
    val powered = state?.on == true
    val level = vfdLevel(state?.brightness)
    if (model != null && board != null && powered) {
        LiveMeters(board, model, modifier, level)
    } else {
        Vfd(state?.shown.orEmpty(), modifier, powered = powered, level = level)
    }
}

@Composable
private fun LiveMeters(board: String, model: String, modifier: Modifier, level: Float) {
    val look = remember(model) { METER_LOOKS.firstOrNull { it.id == model } ?: METER_LOOKS.last() }
    var lines by remember(model) { mutableStateOf(List(2) { " ".repeat(16) }) }
    val latest = remember(board) { AtomicReference<Pair<Long, MeterFrame>?>(null) }
    LaunchedEffect(board) { listen(board, latest) }
    LaunchedEffect(board, model) {
        val scale = LevelScale()
        val meters = Ballistics()
        var placed: Pair<Long, MeterFrame>? = null
        var raw = Triple(-1000, -1000, null as IntArray?)
        while (isActive) {
            withFrameMillis { now ->
                val heard = latest.get()
                if (heard != null && heard !== placed) {
                    placed = heard
                    raw = scale.place(heard.first, heard.second)
                }
                if (heard == null || System.currentTimeMillis() - heard.first > STALE_MS) {
                    raw = Triple(-1000, -1000, IntArray(16))     // nothing heard: the bars fall
                }
                meters.follow(now, raw.first, raw.second, raw.third)
                lines = meterCodes(look.id, meters).map { codes -> String(CharArray(codes.size) { codes[it].toChar() }) }
            }
        }
    }
    Vfd(lines, modifier, level = level, custom = look.glyphs)
}

/** Asks [board]'s relay for the levels every 2 s, as the Pico does (levels.py), and keeps the latest frame. */
private suspend fun listen(board: String, latest: AtomicReference<Pair<Long, MeterFrame>?>) = withContext(Dispatchers.IO) {
    val address = runCatching { InetAddress.getByName(board) }.getOrNull() ?: return@withContext
    DatagramSocket().use { socket ->
        socket.soTimeout = RECEIVE_TIMEOUT_MS
        val buf = ByteArray(64)
        var askedAt = 0L
        while (isActive) {
            val now = System.currentTimeMillis()
            if (now - askedAt >= ASK_EVERY_MS) {
                askedAt = now
                runCatching { socket.send(DatagramPacket(SUBSCRIBE, SUBSCRIBE.size, address, PORT)) }
            }
            val packet = DatagramPacket(buf, buf.size)
            try {
                socket.receive(packet)
            } catch (_: SocketTimeoutException) {
                continue
            } catch (_: java.io.IOException) {
                Thread.sleep(RECEIVE_TIMEOUT_MS.toLong())
                continue
            }
            if (packet.address != address) continue
            meterFrame(packet.data, packet.length)?.let { latest.set(System.currentTimeMillis() to it) }
        }
    }
}

private const val PORT = 7092
private val SUBSCRIBE = "MRV1".toByteArray()
private const val ASK_EVERY_MS = 2_000L
private const val RECEIVE_TIMEOUT_MS = 300
private const val STALE_MS = 1_000L
