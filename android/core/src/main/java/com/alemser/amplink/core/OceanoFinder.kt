package com.alemser.amplink.core

import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import android.os.Build
import androidx.annotation.RequiresApi
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.flow.firstOrNull
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.jsonObject
import java.net.Inet4Address
import java.util.concurrent.Executor
import kotlin.coroutines.resume

/**
 * Finds the Oceanos on this Wi-Fi with nothing typed: each announces itself as plain HTTP (`_http._tcp`, as printers
 * and much else do), so everything that does is resolved to its address and asked [isThere] (the app's own reading of
 * the Oceano's `/status`); what answers as an Oceano is one. The same way the Groove app finds its board
 * (groove-android, core/CatalogDiscovery.kt). Used by the SL-3's app (what is playing) and the CD-S300's (whether
 * anything is).
 *
 * The address kept is the IPv4 one: Android resolves an announcement to an address, not to its `.local` name. A
 * resolve can finish with IPv6 alone, so from Android 14 the service is watched until its IPv4 address arrives.
 */
class OceanoFinder(context: Context, private val isThere: suspend (String) -> Boolean) {
    private val nsd = context.getSystemService(NsdManager::class.java)

    /** NsdManager resolves one service at a time before Android 14. */
    private val resolving = Mutex()

    /** Browses for as long as it is collected, and calls [onFound] with the address of each Oceano that answers. */
    suspend fun watch(onFound: (String) -> Unit): Nothing = coroutineScope {
        val seen = HashSet<String>()
        announcements().collect { service ->
            if (seen.add(service.serviceName)) launch {
                val base = oceanoAt(service)
                if (base != null) onFound(base) else seen.remove(service.serviceName)
            }
        }
        error("the browse ended")
    }

    private fun announcements() = callbackFlow {
        val listener = object : NsdManager.DiscoveryListener {
            override fun onServiceFound(service: NsdServiceInfo) {
                trySend(service)
            }

            override fun onServiceLost(service: NsdServiceInfo) = Unit
            override fun onDiscoveryStarted(serviceType: String) = Unit
            override fun onDiscoveryStopped(serviceType: String) = Unit
            override fun onStartDiscoveryFailed(serviceType: String, errorCode: Int) = Unit
            override fun onStopDiscoveryFailed(serviceType: String, errorCode: Int) = Unit
        }
        nsd.discoverServices(SERVICE_TYPE, NsdManager.PROTOCOL_DNS_SD, listener)
        awaitClose { runCatching { nsd.stopServiceDiscovery(listener) } }
    }

    /** Android announces a service once, so a failed attempt is tried again here or the board is never found. */
    private suspend fun oceanoAt(service: NsdServiceInfo): String? {
        repeat(ATTEMPTS) { attempt ->
            if (attempt > 0) delay(RETRY_MS)
            val base = resolve(service)
            if (base != null && isThere(base)) return base
        }
        return null
    }

    private suspend fun resolve(service: NsdServiceInfo): String? =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            withTimeoutOrNull(RESOLVE_MS) { watchForIpv4(service) }
        } else {
            resolving.withLock { withTimeoutOrNull(RESOLVE_MS) { resolveOnce(service) } }
        }

    @RequiresApi(Build.VERSION_CODES.UPSIDE_DOWN_CAKE)
    private suspend fun watchForIpv4(service: NsdServiceInfo): String? = callbackFlow {
        var registered = true
        val callback = object : NsdManager.ServiceInfoCallback {
            override fun onServiceInfoCallbackRegistrationFailed(errorCode: Int) {
                registered = false
                close()
            }

            override fun onServiceUpdated(info: NsdServiceInfo) {
                info.hostAddresses.firstOrNull { it is Inet4Address }?.hostAddress?.let { trySend("http://$it:${info.port}") }
            }

            override fun onServiceLost() = Unit
            override fun onServiceInfoCallbackUnregistered() = Unit
        }
        nsd.registerServiceInfoCallback(service, Executor { it.run() }, callback)
        awaitClose { if (registered) runCatching { nsd.unregisterServiceInfoCallback(callback) } }
    }.firstOrNull()

    @Suppress("DEPRECATION") // Android 13 and older have no other way to resolve.
    private suspend fun resolveOnce(service: NsdServiceInfo): String? = suspendCancellableCoroutine { waiting ->
        nsd.resolveService(service, object : NsdManager.ResolveListener {
            override fun onServiceResolved(info: NsdServiceInfo) =
                waiting.resume((info.host as? Inet4Address)?.hostAddress?.let { "http://$it:${info.port}" })

            override fun onResolveFailed(info: NsdServiceInfo, errorCode: Int) = waiting.resume(null)
        })
    }

    private companion object {
        const val SERVICE_TYPE = "_http._tcp."

        // Chosen, as in the Groove app: a sleeping printer cannot stall a resolve for longer than five seconds, and
        // three attempts two seconds apart cover a multicast answer dropped on the Wi-Fi.
        const val RESOLVE_MS = 5_000L
        const val ATTEMPTS = 3
        const val RETRY_MS = 2_000L
    }
}

/** True for a `/status` answer shaped like the Oceano's: plenty of other things on a home network speak HTTP. */
fun looksLikeOceano(body: String): Boolean = try {
    "catalog_schema_version" in Wire.parseToJsonElement(body).jsonObject
} catch (_: SerializationException) {
    false
} catch (_: IllegalArgumentException) {
    false
}
