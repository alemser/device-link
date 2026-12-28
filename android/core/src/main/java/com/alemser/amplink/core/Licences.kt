package com.alemser.amplink.core

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

/** Opens the app's licence, and the credits and licences of the libraries inside it, over the page on show. */
fun openLicences(context: Context) = context.startActivity(Intent(context, LicencesActivity::class.java))

/**
 * The repository's NOTICE and LICENSE, which core/build.gradle.kts packs into every app: the libraries' licences ask
 * that whoever receives the app receives them too. A window over the app, the same in every one: "Close", a touch
 * outside it or Android's back closes it.
 */
class LicencesActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val edge = (EDGE_DP * resources.displayMetrics.density).toInt()
        val text = TextView(this).apply {
            id = android.R.id.text1
            text = FILES.joinToString("\n\n\n") { name -> reflow(assets.open(name).bufferedReader().use { it.readText() }) }
            textSize = TEXT_SP
            setTextIsSelectable(true)
            setPadding(edge, edge, edge, edge)
        }
        val close = Button(this, null, android.R.attr.borderlessButtonStyle).apply {
            id = android.R.id.closeButton
            setText(R.string.close)
            setOnClickListener { finish() }
        }
        setContentView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(ScrollView(context).apply { addView(text) }, LinearLayout.LayoutParams(MATCH_PARENT, 0, 1f))
            addView(close, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        })
        val screen = resources.displayMetrics
        window.setLayout((screen.widthPixels * OF_THE_SCREEN).toInt(), (screen.heightPixels * OF_THE_SCREEN).toInt())
    }

    private companion object {
        val FILES = listOf("NOTICE", "LICENSE")
        const val EDGE_DP = 20              // chosen: the text off the window's edge
        const val TEXT_SP = 13f             // chosen: small print, still read without zooming
        const val OF_THE_SCREEN = 0.85f     // chosen: the app stays in sight around it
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
