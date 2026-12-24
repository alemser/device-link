package com.alemser.amplink.core

import android.content.SharedPreferences
import org.junit.Assert.assertEquals
import org.junit.Test
import java.lang.reflect.Proxy

class OffersTest {
    private val cd = FoundBridge("CDS300-1A2B", "cds300", "192.168.1.31", "Yamaha CD-S300", "cd_player")
    private val deck = FoundBridge("KX393-77C1", "kx393", "192.168.1.33", "Yamaha KX-393", "tape_deck")
    private val oceano = FoundBridge("OCEANO-5631", "oceano", "192.168.1.41", "Oceano", "streamer")
    private val amp = FoundBridge("SP103-D4FE", "sp103", "192.168.1.40", "Acoustic Solutions SP103", "amplifier")
    private val ids = listOf("cd", "dvd", "tape")

    private fun offered(vararg found: FoundBridge, links: Map<String, String> = emptyMap(), dismissed: Set<String> = emptySet()) =
        suggestions(found.toList(), links, ids, dismissed) { kind ->
            when (kind) {
                "cd_player" -> listOf("cd", "dvd")
                "tape_deck" -> listOf("tape")
                else -> listOf("dvd")
            }
        }

    @Test
    fun `each device is offered the first free input it plays into`() {
        assertEquals(listOf(cd to "cd", deck to "tape", oceano to "dvd"), offered(cd, deck, oceano))
        // Its input taken: the next that suits, and never the same input twice.
        assertEquals(listOf(cd to "dvd"), offered(cd, oceano, links = mapOf("cd" to "SOMETHING-0001")))
        // Linked already: not offered again. Another amplifier plays into no input.
        assertEquals(listOf(deck to "tape"), offered(cd, deck, amp, links = mapOf("cd" to cd.name)))
    }

    @Test
    fun `a dismissed device is not offered, and leaves its input to the others`() {
        assertEquals(listOf(deck to "tape"), offered(cd, deck, dismissed = setOf(cd.name, "GONE-0000")))
        assertEquals(listOf(oceano to "dvd"),
            offered(cd, oceano, links = mapOf("cd" to "SOMETHING-0001"), dismissed = setOf(cd.name)))
    }

    @Test
    fun `what was dismissed stays so the next time the app opens`() {
        val kept = mutableMapOf<String, Any?>()
        Dismissed(phone(kept)).run {
            assertEquals(emptySet<String>(), names)
            add(cd.name)
            add(deck.name)
            assertEquals(setOf(cd.name, deck.name), names)
        }
        assertEquals(setOf(cd.name, deck.name), Dismissed(phone(kept)).names)
        // The name the MR 780's app 241 gave it: what its owner dismissed then must stay dismissed.
        assertEquals(setOf("hidden_devices"), kept.keys)
    }

    /** The phone's store for one app, as far as [Dismissed] uses it. */
    private fun phone(kept: MutableMap<String, Any?>): SharedPreferences {
        lateinit var editor: SharedPreferences.Editor
        editor = fake { name, args -> if (name == "putStringSet") kept[args[0] as String] = args[1]; editor }
        return fake { name, args -> if (name == "getStringSet") kept[args[0] as String] ?: args[1] else editor }
    }

    private inline fun <reified T> fake(crossinline does: (String, Array<Any?>) -> Any?): T =
        Proxy.newProxyInstance(T::class.java.classLoader, arrayOf(T::class.java)) { _, method, args ->
            does(method.name, args ?: emptyArray()).takeIf { method.returnType != Void.TYPE }
        } as T
}
