#!/usr/bin/env python3
"""Writes the app's pictures of the meters (android/mr780/.../ui/MeterLook.kt) from firmware/meter.py: each model's
custom characters, line by line, and one moment of the made-up music drawn with them. The app shows exactly what
the display would.

    python3 tools/meter_look.py            # write the file
    python3 tools/meter_look.py --check    # fail if the file is not what meter.py makes (the tests run this)
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import meter    # noqa: E402

OUT = os.path.join(HERE, "..", "..", "..", "android", "mr780", "src", "main", "java", "com", "alemser", "mr780", "ui",
                   "MeterLook.kt")
MOMENT_MS = 6140                # a moment of the made-up music with every model's bars well up


def kotlin():
    out = ["package com.alemser.mr780.ui", "",
           "// Made by devices/mr780/tools/meter_look.py from devices/mr780/firmware/meter.py: don't change it here.", "",
           "/** A meter model as the display shows it: per line, its 8 custom characters (5 columns, bit 0 the top",
           " * row) and the 16 character codes (0 to 7 a custom one, else the font's). */",
           "class MeterLook(val id: String, val glyphs: List<List<IntArray>?>, val codes: List<IntArray>)", "",
           "val METER_LOOKS = listOf("]
    for model in meter.MODELS:
        sim = meter.Sim()
        for t in range(0, MOMENT_MS + 1, 26):
            sim.step(t)
        codes = meter.RENDER[model](sim)
        glyphs = []
        for line in meter.GLYPHS[model]:
            if line is None:
                glyphs.append("null")
            else:
                glyphs.append("listOf(" + ", ".join("intArrayOf(%s)" % ", ".join(str(b) for b in g) for g in line) + ")")
        out.append('    MeterLook(\n        "%s",\n        listOf(\n            %s,\n            %s,\n        ),' % (
            model, glyphs[0], glyphs[1]))
        out.append("        listOf(%s)," % ", ".join("intArrayOf(%s)" % ", ".join(str(c) for c in line) for line in codes))
        out.append("    ),")
    out.append(")")
    return "\n".join(out) + "\n"


def main():
    text = kotlin()
    if "--check" in sys.argv:
        with open(OUT) as f:
            if f.read() != text:
                sys.exit("MeterLook.kt is not what meter.py makes: run tools/meter_look.py")
        print("MeterLook.kt: up to date")
        return
    with open(OUT, "w") as f:
        f.write(text)
    print("wrote", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
