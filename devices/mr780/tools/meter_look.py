#!/usr/bin/env python3
"""Writes the app's pictures of the meters (android/mr780/.../ui/MeterLook.kt) from firmware/meter.py: each model's
custom characters, line by line, and one moment of the made-up music drawn with them; and the vectors the app's test
replays (src/test/resources/meter-vectors.json), so its live meters move and draw exactly as the display's.

    python3 tools/meter_look.py            # write the file
    python3 tools/meter_look.py --check    # fail if the file is not what meter.py makes (the tests run this)
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import meter    # noqa: E402

OUT = os.path.join(HERE, "..", "..", "..", "android", "mr780", "src", "main", "java", "com", "alemser", "mr780", "ui",
                   "MeterLook.kt")
VECTORS = os.path.join(HERE, "..", "..", "..", "android", "mr780", "src", "test", "resources", "meter-vectors.json")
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


def vectors():
    """The app's meters must move and draw as the Pico's (android/mr780/.../amp/Meters.kt): 4 s of made-up music,
    each step's levels in and every model's 16 + 16 codes out, for its test to replay."""
    class Rec(meter.Sim):
        def follow(self, t_ms, raw_l, raw_r, raw_b):
            super().follow(t_ms, raw_l, raw_r, raw_b)
            steps.append({"t": t_ms, "l": raw_l, "r": raw_r, "b": list(raw_b),
                          "codes": {m: meter.RENDER[m](self) for m in meter.MODELS}})
    steps = []
    sim = Rec()
    t = 0
    for k in range(160):
        sim.step(t)
        t += 21 + (k * 7) % 17       # uneven steps, as the app's frames come
    return json.dumps({"steps": steps}, separators=(",", ":")) + "\n"


def main():
    outputs = ((OUT, kotlin()), (VECTORS, vectors()))
    if "--check" in sys.argv:
        for path, text in outputs:
            with open(path) as f:
                if f.read() != text:
                    sys.exit("%s is not what meter.py makes: run tools/meter_look.py" % os.path.basename(path))
        print("MeterLook.kt and meter-vectors.json: up to date")
        return
    for path, text in outputs:
        with open(path, "w") as f:
            f.write(text)
        print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main()
