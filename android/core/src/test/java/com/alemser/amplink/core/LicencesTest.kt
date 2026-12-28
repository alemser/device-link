package com.alemser.amplink.core

import org.junit.Assert.assertEquals
import org.junit.Test

class LicencesTest {
    @Test
    fun `paragraphs and items are one line each, and the rules go`() = assertEquals(
        "Heading\n\nA line that goes on.\n\n- One item, on two lines.\n- Another.",
        reflow("Heading\n-------\n\n   A line\n   that goes on.\n  \n- One item,\n  on two lines.\n- Another.\n"),
    )
}
