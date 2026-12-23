"""Generates interposer.kicad_sch (rev 3) from the netlist below, the one in docs/interposer-rev3.md.

Every pin gets a short wire stub and a net label; nothing is drawn as long wires, so the netlist here is the whole
truth and the drawing only has to be readable. Run with python3 -I gen_schematic.py, then check_schematic.py.

What rev 3 changes from rev 2.2, and why (docs/interposer-rev3.md has the full reasoning):
- Lines 4-18 and 21 pass straight from J1 to J2 and nothing ties them to the board's ground. Only lines 19 and 20
  (measured grounds) are the board's GND. Line 4, 5 and 17 carry no part at all.
- U1 runs from line 18 (the standby 5 V) through 100 ohms, taken before the fuse, not from line 4 (a logic line).
- No button pressers, no knob or line 4 taps: the board only reads lines 1-3 and 6, writes lines 1-3 through U1,
  and reads or pulls line 21 (the remote's line) through 1k.
- F1 (350 mA resettable fuse) between line 18 and the Pico.
Rev 3.1 (for the fab's economic assembly, nothing soldered by hand): the temperature sensor and its pull-ups are gone,
and the Pico sits on four SMD sockets (gen_footprint.py).
Rev 3.2 (review of 2026-12-23): the readers R1-R3 are 4.7k, not 22k (RP2350 erratum E9). Same tracks and placement.
"""
import os, sys, uuid as _uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import symbol, pins

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "interposer.kicad_sch")
ROOT = "6d1e0b6a-5f0e-4c43-9a8e-780780780783"
_n = [0]
def uid():
    _n[0] += 1
    return str(_uuid.uuid5(_uuid.UUID(ROOT), str(_n[0])))

R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
# Footprint of the 21-way JUSHUO AFA07; the part fitted is HDGC 1.0K-FX-21PWB (LCSC C2914080), same housing, as on
# rev 2.2. gen_pcb.py widens the two mounting pads to take either part's tabs.
FFC = "Connector_FFC-FPC:JUSHUO_AFA07-S21FCA-00_1x21-1MP_P1.0mm_Horizontal"
TPFP = "TestPoint:TestPoint_Pad_D1.0mm"
# The Pico's footprint without pins 9-12 and 29-32 (footprints/, made by gen_footprint.py): the board fits four 1x8
# sockets, and the lines to the display pass between them, under the middle of the Pico.
PICO_FP = "interposer:RaspberryPi_Pico_4x8_SMD_Sockets"
GAP_PINS = (9, 10, 11, 12, 29, 30, 31, 32)

GROUND_LINES = (19, 20)       # measured: 00.8 to CN5 DGND on the bare main board (2026-12-21)

def line_net(side, n):
    if n in GROUND_LINES: return "GND"
    if n <= 3: return "L%d_%s" % (n, side)
    return "L%d" % n

PARTS = {}
def part(ref, lib, sym, value, fp, nets, pos):
    PARTS[ref] = dict(lib=lib, sym=sym, value=value, fp=fp, nets=nets, pos=pos)

j1 = {str(n): line_net("M", n) for n in range(1, 22)}; j1["MP"] = "GND"
# J2 takes the display's flat reversed, as on rev 2.2: pad k carries line 22-k, so the straight lines don't cross.
j2 = {str(k): line_net("D", 22 - k) for k in range(1, 22)}; j2["MP"] = "GND"
part("J1", "Connector_Generic_MountingPin", "Conn_01x21_MountingPin", "TO CN8 (main board)", FFC, j1, (40.64, 101.6))
part("J2", "Connector_Generic_MountingPin", "Conn_01x21_MountingPin", "TO DISPLAY (reversed)", FFC, j2, (40.64, 215.9))
# U1, 74HCT157: channel n passes line n. I0 = the main board (through 1k), I1 = the Pico (through 1k), S low = main
# board (4.7k pull-down), /E grounded, channel 4 unused with its inputs grounded.
part("U1", "74xx", "74LS157", "74HCT157", "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
     {"1": "SEL", "2": "L1_I", "3": "L1_P", "4": "L1_Y", "5": "L2_I", "6": "L2_P", "7": "L2_Y", "8": "GND",
      "9": "L3_Y", "10": "L3_P", "11": "L3_I", "12": None, "13": "GND", "14": "GND", "15": "GND", "16": "VU1"},
     (139.7, 76.2))
pico = {str(p): None for p in range(1, 41)}
pico.update({"1": "GP0", "2": "GP1", "34": "GP28",          # writer: to U1's I1 for lines 1, 2, 3
             "4": "GP2", "5": "GP3", "6": "GP4",            # reader: lines 1, 2, 3 on the main board's side
             "7": "GP5",                                    # U1's S
             "14": "GP10",                                  # line 6, the standby flag
             "15": "GP11",                                  # line 21, the remote's line (open drain)
             "39": "VSYS", "33": "GND"})                    # rev 3.1: no temperature sensor, 3V3 unused
for g in (3, 8, 13, 18, 23, 28, 38): pico[str(g)] = "GND"
for g in GAP_PINS: assert pico[str(g)] is None
part("A1", "MCU_Module", "RaspberryPi_Pico_W", "Pico 2 WH (4 sockets)", PICO_FP, pico, (330.2, 101.6))

R = [# readers: 4.7k, under the 8.2k that RP2350 erratum E9 needs to read a low. The PIO reads these pins all the time, so
     # their input buffers can't be switched off between reads. Rev 3.1 had 22k: the pad's 120 uA could hold a low near 2 V
     ("R1", "4.7k", "L1_M", "GP2"), ("R2", "4.7k", "L2_M", "GP3"), ("R3", "4.7k", "L3_M", "GP4"),
     ("R4", "1k", "GP0", "L1_P"), ("R5", "1k", "GP1", "L2_P"), ("R6", "1k", "GP28", "L3_P"),
     ("R7", "100", "L1_Y", "L1_D"), ("R8", "100", "L2_Y", "L2_D"), ("R9", "100", "L3_Y", "L3_D"),
     ("R10", "1k", "GP5", "SEL"), ("R11", "4.7k", "SEL", "GND"),
     ("R12", "1k", "L1_M", "L1_I"), ("R13", "1k", "L2_M", "L2_I"), ("R14", "1k", "L3_M", "L3_I"),
     # S and the writer inputs: 1k + 4.7k to ground (5.7k, under the 8.2k of erratum E9), so a Pico in reset, crashed or
     # in BOOTSEL (pads back to inputs, E9 can hold them near 2.2 V) leaves S low: the display gets the main board.
     # Driven high: 3.3 x 4.7/5.7 = 2.7 V, above the 74HCT157 2.0 V threshold.
     ("R15", "4.7k", "L1_P", "GND"), ("R16", "4.7k", "L2_P", "GND"), ("R17", "4.7k", "L3_P", "GND"),
     # line 6: 4.7k, under the 8.2k that RP2350 erratum E9 needs to read a low reliably
     ("R18", "4.7k", "L6", "GP10"),
     # line 21: 1k (rev 2.2 had 220 R). A pull to ground through 1k takes at most 5 mA from whatever drives the line
     ("R19", "1k", "L21", "GP11"),
     # U1's supply from line 18 BEFORE F1: a fault on the Pico side trips F1 without taking U1 (and the display's lines
     # 1-3) with it. 100 R limits what a failed U1 can take from the standby 5 V to 50 mA.
     ("R22", "100", "L18", "VU1")]
C = [("C1", "100n", C0603, "VU1", "GND"), ("C2", "1u", C0603, "VU1", "GND"), ("C3", "10u", C0805, "L18F", "GND"),
     ("C4", "22u", C0805, "VSYS", "GND"), ("C5", "100n", C0603, "VSYS", "GND")]

x0, y0 = 127.0, 165.1
for i, (ref, val, a, b) in enumerate(R):
    part(ref, "Device", "R", val, R0603, {"1": a, "2": b}, (x0 - 60.96 + (i % 18) * 17.78, y0 + (i // 18) * 33.02))
for i, (ref, val, fp, a, b) in enumerate(C):
    part(ref, "Device", "C", val, fp, {"1": a, "2": b}, (x0 - 60.96 + i * 17.78, y0 + 2 * 33.02))
part("F1", "Device", "Polyfuse", "350mA", "Fuse:Fuse_1206_3216Metric", {"1": "L18", "2": "L18F"},
     (x0 - 60.96 + 7 * 17.78, y0 + 2 * 33.02))
part("D1", "Device", "D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", {"1": "VSYS", "2": "L18F"},
     (x0 - 60.96 + 9 * 17.78, y0 + 2 * 33.02))
# One test point, GND, in a corner outside the Pico. The lines are probed at the flats' free ends on the bench and at
# the amp's own joints in the connection test (docs/connection-test-guide); points under the Pico can't be reached.
TPN = ["GND"]
for i, n in enumerate(TPN):
    part("TP%d" % (i + 1), "Connector", "TestPoint", n, TPFP, {"1": n}, (254.0 + i * 13.97, 33.02))
for i in range(4):
    part("H%d" % (i + 1), "Mechanical", "MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", {},
         (254.0 + i * 13.97, 55.88))
for i, n in enumerate(["L18", "VSYS", "VU1"]):
    part("#FLG0%d" % (i + 1), "power", "PWR_FLAG", "PWR_FLAG", "", {"1": n}, (190.5 + i * 22.86, 38.1))

# ---- library symbols, flattened as eeschema embeds them -------------------------------------------------------------
def q(s): return '"%s"' % s
def emit(e, ind=1):
    if not isinstance(e, list): return e
    kids = [c for c in e if isinstance(c, list)]
    head = " ".join(emit(c) for c in e if not isinstance(c, list))
    if not kids: return "(" + head + ")"
    return "(" + head + "".join("\n" + "\t" * (ind + 1) + emit(c, ind + 1) for c in kids) + ")"

def flat(lib, name):
    s = symbol(lib, name)
    ext = [c for c in s if isinstance(c, list) and c[0] == "extends"]
    if ext:
        parent = symbol(lib, ext[0][1].strip('"'))
        props = {c[1]: c for c in s if isinstance(c, list) and c[0] == "property"}
        out = ["symbol", q(lib + ":" + name)]
        for c in parent[2:]:
            if isinstance(c, list) and c[0] == "property" and c[1] in props: out.append(props.pop(c[1]))
            elif isinstance(c, list) and c[0] == "symbol":
                out.append(["symbol", c[1].replace(parent[1].strip('"'), name, 1)] + c[2:])
            else: out.append(c)
        extra = list(props.values())
        at = max(i for i, c in enumerate(out) if isinstance(c, list) and c[0] == "property") + 1
        return out[:at] + extra + out[at:], pins(parent)
    return ["symbol", q(lib + ":" + name)] + s[2:], pins(s)

LIBS, PINS = {}, {}
for p in PARTS.values():
    key = p["lib"] + ":" + p["sym"]
    if key not in LIBS: LIBS[key], PINS[key] = flat(p["lib"], p["sym"])

# ---- the sheet ------------------------------------------------------------------------------------------------------
DIR = {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}
body = []
def fmt(v): return ("%.4f" % v).rstrip("0").rstrip(".")
def label(name, x, y, rot):
    just = "left" if rot in (0, 90) else "right"
    body.append('(label %s (at %s %s %d) (effects (font (size 1.27 1.27)) (justify %s bottom)) (uuid %s))'
                % (q(name), fmt(x), fmt(y), rot, just, q(uid())))
def wire(x1, y1, x2, y2):
    body.append('(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid %s))'
                % (fmt(x1), fmt(y1), fmt(x2), fmt(y2), q(uid())))

for ref, p in PARTS.items():
    key = p["lib"] + ":" + p["sym"]
    sx, sy = p["pos"]
    hidden_ref = ref.startswith("#")
    no_bom = hidden_ref or ref.startswith(("TP", "H"))
    props = [("Reference", ref, sx + 2.54, sy - 2.54, hidden_ref), ("Value", p["value"], sx + 2.54, sy + 2.54, False),
             ("Footprint", p["fp"], sx, sy, True), ("Datasheet", "~", sx, sy, True)]
    s = ['(symbol (lib_id %s) (at %s %s 0) (unit 1) (exclude_from_sim no) (in_bom %s) (on_board %s) (dnp no) (uuid %s)'
         % (q(key), fmt(sx), fmt(sy), "no" if no_bom else "yes", "no" if hidden_ref else "yes", q(uid()))]
    for n, v, x, y, h in props:
        s.append('\t(property %s %s (at %s %s 0) (effects (font (size 1.27 1.27)) (justify left)%s))'
                 % (q(n), q(v), fmt(x), fmt(y), " (hide yes)" if h else ""))
    seen = set()
    for pin in PINS[key]:
        s.append('\t(pin %s (uuid %s))' % (q(pin["num"]), q(uid())))
        px, py = sx + pin["x"], sy - pin["y"]
        net = p["nets"].get(pin["num"])
        if (px, py) in seen: continue
        seen.add((px, py))
        if net is None:
            body.append('(no_connect (at %s %s) (uuid %s))' % (fmt(px), fmt(py), q(uid())))
            continue
        out = int((pin["a"] + 180) % 360)
        dx, dy = DIR[out]
        ex, ey = px + dx * 2.54, py + dy * 2.54
        wire(px, py, ex, ey)
        label(net, ex, ey, out)
    s.append('\t(instances (project "interposer" (path %s (reference %s) (unit 1))))' % (q("/" + ROOT), q(ref)))
    body.append("\n".join(s) + ")")

notes = [("MR 780 interposer rev 3: lines 4-18 and 21 straight from J1 pad n to J2 pad 22-n; only lines 19, 20 on GND.", 25.4, 20.32),
         ("Lines 1-3 through U1 (S low = main board). U1 runs from line 18 through R22, the Pico through F1 (350 mA) and D1.", 25.4, 25.4),
         ("No pressers, no taps on lines 4, 5, 17. Full notes: devices/mr780/docs/interposer-rev3.md", 25.4, 30.48)]
for t, x, y in notes:
    body.append('(text %s (exclude_from_sim no) (at %s %s 0) (effects (font (size 2 2)) (justify left bottom)) (uuid %s))'
                % (q(t), fmt(x), fmt(y), q(uid())))

doc = ['(kicad_sch', '\t(version 20251024)', '\t(generator "eeschema")', '\t(generator_version "10.0")',
       '\t(uuid %s)' % q(ROOT), '\t(paper "A3")',
       '\t(title_block (title "MR 780 interposer") (date "2026-12-23") (rev "3.2"))',
       '\t(lib_symbols\n\t\t' + "\n\t\t".join(emit(v, 2) for v in LIBS.values()) + ')']
doc += ["\t" + b for b in body]
doc += ['\t(sheet_instances (path "/" (page "1")))', '\t(embedded_fonts no)', ')']
open(OUT, "w").write("\n".join(doc) + "\n")

import json
nets = {}
for ref, p in PARTS.items():
    if ref.startswith("#"): continue
    for pin, net in p["nets"].items():
        if net: nets.setdefault(net, set()).add("%s.%s" % (ref, pin))
json.dump({k: sorted(v) for k, v in nets.items()}, open(os.path.join(HERE, "expected_nets.json"), "w"), indent=1,
          sort_keys=True)
print("wrote", OUT, len(PARTS), "parts", len(nets), "nets")
