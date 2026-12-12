package com.alemser.sl3.turntable

import com.alemser.amplink.core.Wire
import kotlinx.coroutines.test.runTest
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
            assertEquals(1, provider.ask().playing?.track)
            assertEquals(3, provider.ask().playing?.tracks?.size)
            assertEquals(4, server.requestCount)                // status three times, the list once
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
                assertNull(listening.line)
                listening.found(quiet.base())
                listening.ask()
                assertEquals("Oceano at ${quiet.hostName}: Nothing playing", listening.line)
                listening.found(playing.base())
                listening.found(playing.base())             // announced again: nothing new
                listening.ask()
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
        repeat(2) { listening.ask() }
        assertEquals(listOf(base), listening.addresses)
        listening.ask()
        assertEquals(emptyList<String>(), listening.addresses)
        assertEquals(emptyList<String>(), kept)
        assertNull(listening.answer)
    }

    private fun MockWebServer.base() = url("/").toString().trimEnd('/')

    private fun answering(status: String) = object : okhttp3.mockwebserver.Dispatcher() {
        override fun dispatch(request: okhttp3.mockwebserver.RecordedRequest) =
            if (request.path == "/status") MockResponse().setBody(status) else MockResponse().setBody("{}")
    }
}
