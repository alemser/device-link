package com.alemser.mr780.ui

// Made by devices/mr780/tools/meter_look.py from devices/mr780/firmware/meter.py: don't change it here.

/** A meter model as the display shows it: per line, its 8 custom characters (5 columns, bit 0 the top
 * row) and the 16 character codes (0 to 7 a custom one, else the font's). */
class MeterLook(val id: String, val glyphs: List<List<IntArray>?>, val codes: List<IntArray>)

val METER_LOOKS = listOf(
    MeterLook(
        "a1",
        listOf(
            listOf(intArrayOf(28, 28, 28, 28, 28), intArrayOf(28, 0, 0, 0, 0), intArrayOf(28, 28, 0, 0, 0), intArrayOf(28, 28, 28, 0, 0), intArrayOf(28, 28, 28, 28, 0), intArrayOf(0, 0, 62, 0, 0), intArrayOf(0, 0, 64, 0, 0), intArrayOf(28, 28, 92, 28, 28)),
            listOf(intArrayOf(28, 28, 28, 28, 28), intArrayOf(28, 0, 0, 0, 0), intArrayOf(28, 28, 0, 0, 0), intArrayOf(28, 28, 28, 0, 0), intArrayOf(28, 28, 28, 28, 0), intArrayOf(0, 0, 62, 0, 0), intArrayOf(0, 0, 64, 0, 0), intArrayOf(28, 28, 92, 28, 28)),
        ),
        listOf(intArrayOf(76, 0, 0, 0, 7, 0, 0, 3, 6, 32, 32, 5, 32, 6, 32, 6), intArrayOf(82, 0, 0, 0, 7, 0, 0, 0, 6, 32, 32, 6, 5, 6, 32, 6)),
    ),
    MeterLook(
        "a3",
        listOf(
            listOf(intArrayOf(7, 7, 7, 0, 0), intArrayOf(7, 7, 7, 7, 7), intArrayOf(112, 112, 112, 0, 0), intArrayOf(112, 112, 112, 112, 112), intArrayOf(119, 119, 119, 0, 0), intArrayOf(119, 119, 119, 7, 7), intArrayOf(119, 119, 119, 112, 112), intArrayOf(119, 119, 119, 119, 119)),
            listOf(intArrayOf(29, 16, 124, 0, 124), intArrayOf(68, 124, 0, 0, 0), intArrayOf(117, 84, 92, 0, 124), intArrayOf(73, 124, 64, 0, 124), intArrayOf(1, 124, 84, 116, 0), intArrayOf(1, 68, 84, 124, 0), intArrayOf(1, 124, 68, 124, 0), intArrayOf(0, 0, 0, 0, 0)),
        ),
        listOf(intArrayOf(7, 7, 7, 7, 7, 7, 7, 2, 32, 32, 32, 32, 32, 32, 32, 32), intArrayOf(0, 1, 32, 32, 2, 1, 32, 32, 3, 1, 32, 4, 32, 5, 32, 6)),
    ),
    MeterLook(
        "b1",
        listOf(
            listOf(intArrayOf(0, 64, 64, 64, 0), intArrayOf(0, 64, 64, 64, 0), intArrayOf(0, 96, 96, 96, 0), intArrayOf(0, 112, 112, 112, 0), intArrayOf(0, 120, 120, 120, 0), intArrayOf(0, 124, 124, 124, 0), intArrayOf(0, 126, 126, 126, 0), intArrayOf(0, 127, 127, 127, 0)),
            listOf(intArrayOf(0, 64, 64, 64, 0), intArrayOf(0, 64, 64, 64, 0), intArrayOf(0, 96, 96, 96, 0), intArrayOf(0, 112, 112, 112, 0), intArrayOf(0, 120, 120, 120, 0), intArrayOf(0, 124, 124, 124, 0), intArrayOf(0, 126, 126, 126, 0), intArrayOf(0, 127, 127, 127, 0)),
        ),
        listOf(intArrayOf(2, 1, 1, 0, 2, 32, 1, 32, 0, 0, 0, 32, 32, 32, 32, 32), intArrayOf(7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 6, 6, 5, 5, 6)),
    ),
)
