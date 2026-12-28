package com.alemser.amplink.core

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.os.Bundle
import android.widget.ScrollView
import android.widget.TextView

/** Opens the page with the app's licence, and the credits and licences of the libraries inside it. */
fun openLicences(context: Context) = context.startActivity(Intent(context, LicencesActivity::class.java))

/**
 * The repository's NOTICE and LICENSE, which core/build.gradle.kts packs into every app: the libraries' licences ask
 * that whoever receives the app receives them too. A plain page of text, the same in every app.
 */
class LicencesActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val edge = (EDGE_DP * resources.displayMetrics.density).toInt()
        val text = TextView(this).apply {
            text = FILES.joinToString("\n\n\n") { name -> reflow(assets.open(name).bufferedReader().use { it.readText() }) }
            textSize = TEXT_SP
            setTextColor(Color.LTGRAY)
            setTextIsSelectable(true)
            setPadding(edge, edge, edge, edge)
        }
        setContentView(ScrollView(this).apply {
            fitsSystemWindows = true
            setBackgroundColor(Color.BLACK)
            addView(text)
        })
    }

    private companion object {
        val FILES = listOf("NOTICE", "LICENSE")
        const val EDGE_DP = 20      // chosen: off the glass's rounded corners
        const val TEXT_SP = 14f     // chosen: read comfortably at arm's length
    }
}

/**
 * A text broken for an 80-column screen, for a phone's width: each paragraph and each "- " item on one line, the
 * rules under the headings gone.
 */
internal fun reflow(text: String): String = text.trim().split(Regex("\\n\\s*\\n")).joinToString("\n\n") { paragraph ->
    paragraph.lines().map(String::trim).filterNot { it.isNotEmpty() && it.all { c -> c == '-' } }
        .reduceOrNull { all, line -> if (line.startsWith("- ")) "$all\n$line" else "$all $line" }.orEmpty()
}
