"""Writes footprints/interposer.pretty/RaspberryPi_Pico_4x8_SMD_Sockets.kicad_mod from KiCad's own Pico footprint.

Rev 3.1: the Pico 2 WH plugs into four SMD 1x8 female headers that the fab solders with everything else (economic
assembly, nothing soldered by hand): HANXIA HX PM2.54-1x8P TP H8.5-ZQ, LCSC C48641756, 8.5 mm high, staggered legs.

Land pattern from its drawing (datasheet, "A type, left front", recommended PCB layout, top view): pads 1.02 x 3.00 mm,
2.54 mm along the row, alternating sides, the two rows of pads 6.00 mm across their outer ends (centres 1.50 mm either
side of the row's axis). Seen from the top with the row running left to right, the leftmost leg is on the near side
(down in the drawing). An 8-leg strip turned 180 degrees gives the same pattern, so only the mirror image (the "B
type, right front", C46635844) would not fit.

Here the rows run along +y (the Pico footprint's own axes, y down). Turning the drawing by +90 degrees puts its
leftmost leg at the lowest y and its near side at -x, so in each strip the leg with the lowest y is at x - 1.50, the
next at x + 1.50, and so on.

Also, as before: pins 9-12 and 29-32 have no socket and no pad (the lines to the display pass under the middle of the
Pico); the USB cable keep-out is dropped (it lies beyond the board edge); the courtyard is on User.1, because parts sit
under the socketed Pico. The antenna keep-out is kept. python3 -I gen_footprint.py
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sexp import parse

SRC = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/Module.pretty/RaspberryPi_Pico_Common_THT.kicad_mod"
NAME = "RaspberryPi_Pico_4x8_SMD_Sockets"
STRIPS = (range(1, 9), range(13, 21), range(21, 29), range(33, 41))
PAD_ALONG, PAD_ACROSS, STAGGER = 1.02, 3.00, 1.50
OUT = os.path.join(HERE, "footprints", "interposer.pretty", NAME + ".kicad_mod")


def emit(e):
    if not isinstance(e, list): return e
    return "(" + " ".join(emit(c) for c in e) + ")"


def at(pad):
    a = [c for c in pad if isinstance(c, list) and c[0] == "at"][0]
    return float(a[1]), float(a[2])


fp = parse(open(SRC).read())
fp[1] = '"%s"' % NAME
pos, out = {}, []
for c in fp:
    if isinstance(c, list) and c[0] == "pad":
        if c[1].strip('"').isdigit(): pos[int(c[1].strip('"'))] = at(c)
        continue                                             # every pad of the original goes; ours are added below
    if isinstance(c, list) and c[0] == "zone":
        name = [x for x in c if isinstance(x, list) and x[0] == "name"]
        if name and "USB" in name[0][1]: continue
        # the sockets' inner pads reach 3 mm under the module, into the antenna area at pins 18, 20, 22 and 24 (as the
        # metal of a header's pins would, 8.5 mm below the antenna): pads allowed there; tracks, vias and pour are not
        for k in c:
            if isinstance(k, list) and k[0] == "keepout":
                k[:] = [x if x != ["pads", "not_allowed"] else ["pads", "allowed"] for x in k]
    if isinstance(c, list) and c[0] == "attr":
        c = ["attr", "smd"]
    if isinstance(c, list) and c[0].startswith("fp_") and ["layer", '"F.CrtYd"'] in c:
        c = [x if x != ["layer", '"F.CrtYd"'] else ["layer", '"User.1"'] for x in c]
    out.append(c)
assert sorted(pos) == list(range(1, 41)), sorted(pos)

pads = []
for strip in STRIPS:
    for k, pin in enumerate(sorted(strip, key=lambda p: pos[p][1])):
        x, y = pos[pin]
        dx = -STAGGER if k % 2 == 0 else STAGGER
        pads.append(["pad", '"%d"' % pin, "smd", "roundrect", ["at", "%.3f" % (x + dx), "%.3f" % y],
                     ["size", "%.2f" % PAD_ACROSS, "%.2f" % PAD_ALONG],
                     ["layers", '"F.Cu"', '"F.Paste"', '"F.Mask"'], ["roundrect_rratio", "0.15"]])
# the pads go where the original's were, before the graphics, as KiCad writes them
first = next(i for i, c in enumerate(out) if isinstance(c, list) and c[0] in ("zone", "model", "embedded_fonts"))
out[first:first] = pads
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w").write(emit(out) + "\n")
print("wrote", OUT, len(pads), "SMD pads")
for p in pads[:3] + pads[8:9] + pads[16:19]:
    print(" ", p[1], p[4][1:])
