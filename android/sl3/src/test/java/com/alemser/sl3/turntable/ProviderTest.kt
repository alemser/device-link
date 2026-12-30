package com.alemser.sl3.turntable

import com.alemser.amplink.core.Wire
import com.alemser.amplink.core.looksLikeOceano
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.withTimeout
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * The Oceano read as it answers today. The first status below is what the board said on 2026-12-12 with nothing
 * playing; the others are written from groove-catalog's own types (internal/identitystatus/client.go,
 * internal/domain/enrich.go), not captured from a record playing: that waits for a turntable.
 */
class ProviderTest {
    private fun status(json: String) = Wire.decodeFromString<OceanoStatus>(json)
    private fun list(json: String) = Wire.decodeFromString<OceanoTracklist>(json).tracklist

    private val idle = """{"playback":{"active":false},"catalog_schema_version":41,"catalog_db_path":"/x.db","ui_build":"b"}"""
    private val vinyl = """{"playback":{"active":true,"epoch":7,"track_id":812,"artist":"An Artist","title":"Second Song","album":"An Album",
        "source":"local_index","position_ms":83000,"duration_ms":250000,"remaining_ms":167000,"media_format":"vinyl","track_position":"A2",
        "edition_locked":true},"catalog_schema_version":41,"playing_edition":{"source":"discogs","release_id":"1234","release_format":"vinyl","artist":"An Artist","album":"An Album"}}"""
    private val tracks = """{"tracklist":[
        {"position":"A1","ordinal":1,"title":"First Song","duration_ms":200000},
        {"position":"A2","ordinal":2,"title":"Second Song","duration_ms":250000,"track_id":812},
        {"position":"A3","ordinal":3,"title":"Third Song","duration_ms":310000},
        {"position":"B1","ordinal":4,"title":"Fourth Song","duration_ms":420000},
        {"position":"B2","ordinal":5,"title":"Fifth Song"}]}"""

    @Test
    fun nothingPlaying() {
        val answer = oceanoAnswer(status(idle), emptyList())
        assertNull(answer.playing)
        assertEquals("Nothing playing", answer.says)
    }

    @Test
    fun aRecordWithItsTrackListIsSplitIntoSides() {
        val answer = oceanoAnswer(status(vinyl), list(tracks))
        val playing = answer.playing!!
        assertEquals("discogs:1234", playing.album.id)
        assertEquals(listOf("A", "B"), playing.album.sides.map { it.name })
        assertEquals(listOf("First Song", "Second Song", "Third Song"), playing.tracks.map { it.title })
        assertEquals(0, playing.side)
        assertEquals(1, playing.track)
        assertEquals(283f, playing.sideS!!, 0.01f)              // 200 s of the first song, 83 s into the second
        assertEquals(167f, playing.remainingS!!, 0.01f)
        assertEquals(760, playing.album.sides[0].durationS)
        assertNull(playing.album.sides[1].durationS)            // a track of unknown length on side B
        assertEquals("An Artist — Second Song  ·  A2  ·  1:23 of 4:10  ·  vinyl", answer.says)
    }

    @Test
    fun withoutATrackListTheSideIsPartial() {
        val playing = oceanoAnswer(status(vinyl), emptyList()).playing!!
        assertTrue(playing.album.sides[0].partial)
        assertEquals("A", playing.album.sides[0].name)
        assertEquals(listOf(Track("Second Song", 250)), playing.tracks)
        assertNull(playing.sideS)
        assertEquals(167f, playing.remainingS!!, 0.01f)
    }

    @Test
    fun aListNumberedAsOnACdIsOneSide() {
        val numbered = list("""{"tracklist":[{"position":"1","ordinal":1,"title":"First Song","duration_ms":200000},
            {"position":"2","ordinal":2,"title":"Second Song","duration_ms":250000,"track_id":812}]}""")
        val playing = oceanoAnswer(status(vinyl), numbered).playing!!       // found by its track id: "A2" is not in the list
        assertEquals(1, playing.album.sides.size)
        assertNull(playing.album.sides[0].name)
        assertEquals(1, playing.track)
    }

    @Test
    fun aCdIsNotARecord() {
        val cd = status(vinyl.replace("\"media_format\":\"vinyl\"", "\"media_format\":\"cd\""))
        val answer = oceanoAnswer(cd, list(tracks))
        assertNull(answer.playing)
        assertTrue(answer.says, answer.says.endsWith("cd (not a record)"))
    }

    @Test
    fun anOceanoIsToldFromAPrinter() {
        assertTrue(looksLikeOceano(idle))
        assertEquals(false, looksLikeOceano("""{"status":"ok"}"""))
        assertEquals(false, looksLikeOceano("<html>HP ENVY</html>"))
        assertEquals("A", sideOf("a1"))
        assertNull(sideOf("12"))
    }

    @Test
    fun theTrackListIsAskedOnceARecord() = runTest {
        MockWebServer().use { server ->
            server.dispatcher = object : okhttp3.mockwebserver.Dispatcher() {
                override fun dispatch(request: okhttp3.mockwebserver.RecordedRequest) = when {
                    request.path == "/status" -> MockResponse().setBody(vinyl)
                    request.path!!.startsWith("/internal/v1/tracklists?source=discogs&release_id=1234") -> MockResponse().setBody(tracks)
                    else -> MockResponse().setResponseCode(404)
                }
            }
            val provider = OceanoProvider(server.url("/").toString().trimEnd('/'))
            assertTrue(provider.isThere())
            assertEquals(1, provider.ask(NAME).playing?.track)
            assertEquals(3, provider.ask(NAME).playing?.tracks?.size)
            assertEquals(5, server.requestCount)                // status three times, the list and the arm's places once
        }
    }

    /**
     * The points the board kept on 2026-12-30 for one side: of track 1, one early enough in none of three plays; of
     * track 2, two that agree; of track 3, one.
     */
    private val places = """{"items":[
        {"position":"B1","ordinal":101,"track_id":271,"points":[{"track_ms":186822,"value":81,"unit":"pulse","played_at":"2026-12-30T17:56:02Z"},
            {"track_ms":146950,"value":62,"unit":"pulse"},{"track_ms":186727,"value":90,"unit":"pulse"}]},
        {"position":"B2","ordinal":102,"track_id":272,"points":[{"track_ms":19218,"value":84,"unit":"pulse"},{"track_ms":32398,"value":88,"unit":"pulse"}]},
        {"position":"B3","ordinal":103,"track_id":273,"points":[{"track_ms":15395,"value":146,"unit":"pulse"}]},
        {"position":"B4","ordinal":104,"track_id":274,"points":[{"track_ms":1000,"value":146,"unit":"mm"}]}]}"""
    private val side = """{"tracklist":[{"position":"B1","ordinal":101,"title":"One","duration_ms":187000,"track_id":271},
        {"position":"B2","ordinal":102,"title":"Two","duration_ms":182000,"track_id":272},
        {"position":"B3","ordinal":103,"title":"Three","duration_ms":195000,"track_id":273},
        {"position":"B4","ordinal":104,"title":"Four","duration_ms":200000,"track_id":274}]}"""

    @Test
    fun theArmsPlacesOnEarlierPlaysSayWhereTheTracksBegin() = runTest {
        MockWebServer().use { server ->
            var status = vinyl.replace("812", "271").replace("A2", "B1")
            val asked = mutableListOf<String>()
            var broken = false
            server.dispatcher = object : okhttp3.mockwebserver.Dispatcher() {
                override fun dispatch(request: okhttp3.mockwebserver.RecordedRequest) = when {
                    request.path == "/status" -> MockResponse().setBody(status)
                    request.path!!.startsWith("/catalog/device-positions?") && !broken -> MockResponse().setBody(places).also { asked += request.path!! }
                    request.path!!.startsWith("/internal/v1/tracklists?") -> MockResponse().setBody(side)
                    else -> MockResponse().setResponseCode(404)
                }
            }
            val provider = OceanoProvider(server.base())
            suspend fun begins() = provider.ask(NAME).playing!!.tracks.map { it.beginsPulse }
            assertEquals(listOf(null, 77, 141, null), begins())
            begins()
            assertEquals(listOf("/catalog/device-positions?equipment_id=devicelink_sl3_a81b&source=discogs&release_id=1234"), asked)
            status = status.replace("271", "272").replace("B1", "B2")       // the next track: a play has ended
            begins()
            assertEquals(2, asked.size)
            broken = true                                                   // what was known of the record stands
            status = status.replace("272", "273").replace("B2", "B3")
            assertEquals(listOf(null, 77, 141, null), begins())
            status = status.replace("1234", "99")                           // not for another one
            assertEquals(listOf(null, null, null, null), begins())
        }
    }

    @Test
    fun ofTwoBoardsTheOneThatNamesARecordIsHeard() = runTest {
        MockWebServer().use { quiet ->
            MockWebServer().use { playing ->
                quiet.dispatcher = answering(idle)
                playing.dispatcher = answering(vinyl)
                val saved = mutableListOf<List<String>>()
                val listening = Listening(emptyList(), { saved += it })
                assertNull(listening.answer)
                listening.found(quiet.base())
                listening.ask(NAME)
                assertEquals("Nothing playing", listening.answer?.says)
                assertEquals(quiet.base(), listening.from)
                listening.found(playing.base())
                listening.found(playing.base())             // announced again: nothing new
                listening.ask(NAME)
                assertEquals(playing.base(), listening.from)
                assertEquals("Second Song", listening.answer?.playing?.tracks?.single()?.title)
                assertEquals(listOf(listOf(quiet.base()), listOf(quiet.base(), playing.base())), saved)
            }
        }
    }

    @Test
    fun aBoardThatStopsAnsweringIsDroppedAfterThreeMisses() = runTest {
        val gone = MockWebServer().apply { start() }
        val base = gone.base()
        gone.shutdown()
        var kept = listOf(base)
        val listening = Listening(kept, { kept = it })
        repeat(2) { listening.ask(NAME) }
        assertEquals(listOf(base), listening.addresses)
        listening.ask(NAME)
        assertEquals(emptyList<String>(), listening.addresses)
        assertEquals(emptyList<String>(), kept)
        assertNull(listening.answer)
    }

    @Test
    fun oneAnswerLostIsNotARecordTakenOff() = runTest {
        val board = MockWebServer().apply { dispatcher = answering(vinyl); start() }
        val listening = Listening(listOf(board.base()), {})
        listening.ask(NAME)
        assertEquals("Second Song", listening.answer?.playing?.tracks?.single()?.title)
        board.shutdown()
        repeat(2) { listening.ask(NAME) }
        assertEquals("Second Song", listening.answer?.playing?.tracks?.single()?.title)
        listening.ask(NAME)
        assertNull(listening.answer)
    }

    /**
     * What the board said on 2026-12-13 with a record playing on the owner's turntable, and that pressing's track
     * list: the first answers captured, not written. Only the cover's address is shortened.
     */
    @Test
    fun aRecordAsTheBoardSaidIt() {
        val said = status("""{"playback":{"active":true,"epoch":93,"track_id":282,"artist":"Tears For Fears","title":"Swords And Knives",
            "album":"The Seeds Of Love","source":"local_index","identify_attempt":1,"position_ms":187364,"duration_ms":372000,
            "remaining_ms":184636,"listener_started_at":"2026-12-13T00:30:49.292571046Z","identified_at":"2026-12-13T00:31:00.648270048Z",
            "confidence":0.9329044117647058,"artwork_url":"/catalog/artwork/remote?url=https%3A%2F%2Fexample.org%2Fcover.jpeg",
            "artwork_version":"2026-12-07T19:17:42.940814995Z","media_format":"vinyl","track_position":"B2","edition_locked":true},
            "catalog_schema_version":18,"catalog_db_path":"/var/lib/groove-catalog/catalog.db","identity_status_url":"http://127.0.0.1:7071/status",
            "playing_edition":{"source":"user","release_id":"cabe49a9-9806-40b1-80a4-45af926f3e10","release_format":"vinyl",
            "artist":"Tears For Fears","album":"The Seeds Of Love"},"ui_build":"a0373053b6d8"}""")
        val pressing = list("""{"tracklist":[
            {"position":"A1","ordinal":1,"title":"Woman In Chains","duration_ms":391000,"track_id":277},
            {"position":"A2","ordinal":2,"title":"Badman's Song","duration_ms":512000,"track_id":278},
            {"position":"A3","ordinal":3,"title":"Sowing The Seeds Of Love","duration_ms":379000,"track_id":279},
            {"position":"A4","ordinal":4,"title":"Advice For The Young At Heart","duration_ms":290000,"track_id":280},
            {"position":"B1","ordinal":101,"title":"Standing On The Corner Of The Third World","duration_ms":333000,"track_id":281},
            {"position":"B2","ordinal":102,"title":"Swords And Knives","duration_ms":372000,"track_id":282},
            {"position":"B3","ordinal":103,"title":"Year Of The Knife","duration_ms":428000,"track_id":283},
            {"position":"B4","ordinal":104,"title":"Famous Last Words","duration_ms":266000,"track_id":284}]}""")
        val playing = oceanoAnswer(said, pressing, "http://192.168.1.20:7073").playing!!
        assertEquals("The Seeds Of Love", playing.album.title)
        assertEquals("http://192.168.1.20:7073/catalog/artwork/remote?url=https%3A%2F%2Fexample.org%2Fcover.jpeg", playing.album.artwork)
        assertEquals(listOf("A", "B"), playing.album.sides.map { it.name })
        assertEquals(1, playing.side)
        assertEquals(1, playing.track)
        assertEquals(listOf("Standing On The Corner Of The Third World", "Swords And Knives", "Year Of The Knife", "Famous Last Words"), playing.tracks.map { it.title })
        assertEquals(333 + 187.364f, playing.sideS!!, 0.01f)
        assertEquals(1399, playing.album.sides[1].durationS)
    }

    /** The Oceano hears the whole system: only with this turntable's stylus down is what it names this record. */
    @Test
    fun theOceanoIsAskedOnlyWhileTheTurntablePlays() {
        assertEquals(Hearing.ASK, hearing(TurntableState(power = "on", transport = PLAYING)))
        for (up in listOf(STARTING, PAUSED, SEARCHING, RETURNING)) assertEquals(up, Hearing.KEEP, hearing(TurntableState(transport = up)))
        for (still in listOf(null, TurntableState(), TurntableState(transport = STOPPED), TurntableState(power = STANDBY)))
            assertEquals("$still", Hearing.FORGET, hearing(still))
    }

    @Test
    fun aRecordIsKeptWithTheStylusUpAndForgottenAtRest() = runBlocking {
        MockWebServer().use { board ->
            board.dispatcher = answering(vinyl)
            var clock = 1_000L
            var watches = 0
            val listening = Listening(listOf(board.base()), {}, now = { clock })
            suspend fun follow(hearing: Hearing) = listening.follow(hearing, NAME) { watches++ }

            follow(Hearing.FORGET)
            follow(Hearing.KEEP)
            assertEquals(0, board.requestCount)             // nothing asked, nothing looked for
            assertEquals(0, watches)

            val playing = launch { follow(Hearing.ASK) }
            withTimeout(5_000) { while (listening.answer == null) delay(5) }
            clock += 2_000
            playing.cancelAndJoin()                         // the stylus goes up, two seconds later
            val asked = board.requestCount
            assertEquals(1, watches)
            follow(Hearing.KEEP)
            clock += 60_000
            assertEquals("Second Song", listening.answer?.playing?.tracks?.single()?.title)
            assertEquals(2_000L, listening.sinceMs)         // the music stands still meanwhile

            follow(Hearing.FORGET)
            assertNull(listening.answer)
            assertEquals(asked, board.requestCount)
        }
    }

    private companion object {
        /** A bridge's name, as it gives it. */
        const val NAME = "SL3-A81B"
    }

    private fun MockWebServer.base() = url("/").toString().trimEnd('/')

    private fun answering(status: String) = object : okhttp3.mockwebserver.Dispatcher() {
        override fun dispatch(request: okhttp3.mockwebserver.RecordedRequest) =
            if (request.path == "/status") MockResponse().setBody(status) else MockResponse().setBody("{}")
    }
}
