package com.alemser.amplink.core

import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** What an app says and does about updates, against a fake GitHub and a fake bridge on one server. */
class UpdatesTest {
    private lateinit var server: MockWebServer
    private var now = 1_000L
    private var running = "aaaa1111"
    private var releases = ""
    private var githubUp = true

    @Before
    fun start() {
        server = MockWebServer()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val path = request.path!!
                return when {
                    path == "/update" -> MockResponse().setBody("""{"version": "$running", "state": "ok"}""")
                    !githubUp -> MockResponse().setResponseCode(503)
                    path.startsWith("/repos/alemser/device-link/releases?") -> MockResponse().setBody(releases)
                    path == "/repos/alemser/device-link/releases/tags/mr780-aaaa1111" -> MockResponse().setBody("{}")
                    path == "/firmware.json" -> MockResponse().setBody("""{"version": "bbbb2222", "files": {}}""")
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }
        server.start()
        releases = """[
            {"tag_name": "app-mr780-243", "published_at": "2026-12-23T10:00:00Z",
             "assets": [{"name": "mr780-243.apk", "browser_download_url": "${url()}/mr780-243.apk"}]},
            {"tag_name": "mr780-bbbb2222", "published_at": "2026-12-23T09:00:00Z",
             "assets": [{"name": "firmware.json", "browser_download_url": "${url()}/firmware.json"}]}]"""
    }

    @After
    fun stop() = server.shutdown()

    private fun url() = server.url("").toString().trimEnd('/')

    private fun look(app: Int = 242, firmware: String? = "alemser/device-link/mr780", check: suspend (Updates) -> Unit) =
        runBlocking {
            val updates = Updates(
                BridgeClient("${server.hostName}:${server.port}"), firmware, null, this,
                ThisApp("mr780", "MR 780", "amp", app),
                AppUpdate(api = url(), tagPrefix = "app-mr780-", apkName = "mr780"), Updater(api = url()), { now },
            )
            updates.look().join()
            check(updates)
        }

    @Test
    fun offersWhatIsNewer() = look {
        assertEquals(243, it.app?.versionCode)
        assertEquals("bbbb2222", it.firmwareOffer?.version)
        assertEquals("aaaa1111", it.running)
        assertEquals("Version bbbb2222 is available: update from the panel", it.firmwareText("the panel"))
    }

    @Test
    fun offersNothingWhenBothAreTheNewest() {
        running = "bbbb2222"
        look(app = 243) {
            assertNull(it.app)
            assertNull(it.firmwareOffer)
            assertEquals("Up to date", it.firmwareText("the panel"))
        }
    }

    @Test
    fun neverOffersAnOlderReleaseToFirmwareSentFromAComputer() {
        running = "cccc3333"
        look {
            assertNull(it.firmwareOffer)
            assertEquals("Newer than the newest release (bbbb2222)", it.firmwareText("the panel"))
            it.updateFirmware()
        }
        val sent = generateSequence { server.takeRequest(0, java.util.concurrent.TimeUnit.SECONDS) }
        assertTrue("nothing goes to the bridge", sent.all { it.method == "GET" })
    }

    @Test
    fun asksGithubAgainOnlyAfterTenMinutes() = look {
        val asked = server.requestCount
        now += 9 * 60_000
        it.look().join()
        assertEquals(asked, server.requestCount)
        now += 60_000
        it.look().join()
        assertTrue(server.requestCount > asked)
    }

    @Test
    fun saysWhyWhenGithubIsOutOfReachAndAsksAgainNextTime() {
        githubUp = false
        look {
            assertTrue(it.appLookup!!.startsWith("Couldn't look for a new version of this app"))
            assertTrue(it.firmwareText("the panel").startsWith("Couldn't look for updates"))
            githubUp = true
            it.look().join()
            assertNull(it.appLookup)
            assertNotNull(it.firmwareOffer)
        }
    }

    @Test
    fun namesTheDeviceWhenItsBridgeNamesNoPlace() = look(firmware = null) {
        assertEquals("The amp's bridge names no firmware place", it.firmwareText("the panel"))
        assertFalse(it.busy)
    }
}
