"""Generates interposer.kicad_sch from the netlist below (the one in docs/interposer.md).

Every pin gets a short wire stub and a net label; nothing is drawn as long wires, so the netlist here is the whole
truth and the drawing only has to be readable. Run with python3 -I gen_schematic.py, then check_schematic.py.
"""
import os, sys, uuid as _uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import symbol, pins

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "interposer.kicad_sch")
ROOT = "6d1e0b6a-5f0e-4c43-9a8e-780780780780"
_n = [0]
def uid():
    _n[0] += 1
    return str(_uuid.uuid5(_uuid.UUID(ROOT), str(_n[0])))

# ---- parts: ref -> (lib, symbol, value, footprint, {pin number: net}) ----------------------------------------------
R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
# The part fitted is HDGC 1.0K-FX-21PWB (LCSC C2914080): JLCPCB does not stock the 21-way JUSHUO. Same housing and
# pitch; gen_pcb.py widens this footprint's two mounting pads to take either part's tabs (docs/interposer.md).
FFC = "Connector_FFC-FPC:JUSHUO_AFA07-S21FCA-00_1x21-1MP_P1.0mm_Horizontal"
TPFP = "TestPoint:TestPoint_Pad_D1.0mm"

def line_net(side, n):
    if n in (5, 17, 19, 20): return "GND"
    if n <= 3: return ["CS", "CLK", "DATA"][n - 1] + "_" + side
    return "L%d" % n

PARTS = {}
def part(ref, lib, sym, value, fp, nets, pos):
    PARTS[ref] = dict(lib=lib, sym=sym, value=value, fp=fp, nets=nets, pos=pos)

j1 = {str(n): line_net("M", n) for n in range(1, 22)}; j1["MP"] = "GND"
# J2 takes the display's flat reversed: pad k carries line 22-k. Two identical connectors on the same face would
# otherwise cross all 18 straight lines; the flat type (same-side or opposite-side contacts) that delivers this order
# is chosen at bring-up by a beep test (docs/interposer.md).
j2 = {str(k): line_net("D", 22 - k) for k in range(1, 22)}; j2["MP"] = "GND"
part("J1", "Connector_Generic_MountingPin", "Conn_01x21_MountingPin", "TO CN8 (main board)", FFC, j1, (40.64, 101.6))
part("J2", "Connector_Generic_MountingPin", "Conn_01x21_MountingPin", "TO DISPLAY (reversed)", FFC, j2, (40.64, 215.9))
part("U1", "74xx", "74LS157", "74HCT157", "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
     {"1": "SEL", "2": "CS_I", "3": "CS_P", "4": "CS_Y", "5": "CLK_I", "6": "CLK_P", "7": "CLK_Y", "8": "GND",
      "9": "DATA_Y", "10": "DATA_P", "11": "DATA_I", "12": None, "13": "GND", "14": "GND", "15": "GND", "16": "L4"},
     (139.7, 76.2))
pico = {str(p): None for p in range(1, 41)}
pico.update({"4": "GP2", "5": "GP3", "6": "GP4", "7": "GP5", "9": "GP6", "10": "GP7", "11": "GP8", "12": "GP9",
             "14": "GP10", "15": "GP11", "16": "GP12", "17": "GP13", "19": "GP14", "20": "GP15", "21": "GP16",
             "22": "GP17", "39": "VSYS",
             # rev 2: UART pads, the knobs, I2C (temperature + pads), ADC (knob dividers, line 18 monitor)
             "1": "GP0", "2": "GP1", "24": "GP18", "25": "GP19", "26": "GP20", "27": "GP21",
             "31": "GP26", "32": "GP27", "34": "GP28", "36": "3V3", "33": "AGND"})
for g in (3, 8, 13, 18, 23, 28, 38): pico[str(g)] = "GND"
part("A1", "MCU_Module", "RaspberryPi_Pico_W", "Pico 2 WH (socket)", "Module:RaspberryPi_Pico_Common_THT", pico,
     (330.2, 101.6))

# Two-pin passives: (ref, value, footprint, net on pin 1, net on pin 2)
R = [("R1", "1k", R0603, "CS_M", "GP2"), ("R2", "1k", R0603, "CLK_M", "GP3"), ("R3", "1k", R0603, "DATA_M", "GP4"),
     ("R4", "4.7k", R0603, "GP7", "CS_P"), ("R5", "4.7k", R0603, "GP8", "CLK_P"), ("R6", "4.7k", R0603, "GP9", "DATA_P"),
     ("R7", "100", R0603, "CS_Y", "CS_D"), ("R8", "100", R0603, "CLK_Y", "CLK_D"), ("R9", "100", R0603, "DATA_Y", "DATA_D"),
     ("R10", "4.7k", R0603, "GP10", "SEL"), ("R11", "47k", R0603, "SEL", "GND"), ("R12", "1k", R0603, "L4", "GP5"),
     ("R13", "4.7k", R0603, "L6", "GP17"), ("R26", "220", R0603, "L21", "GP6")]
for k in range(6):
    R.append(("R%d" % (14 + k), "100", R0603, "GP%d" % (11 + k), "G%d" % (1 + k)))
    R.append(("R%d" % (20 + k), "100k", R0603, "G%d" % (1 + k), "GND"))
# rev 2 (review 1): 470 R in series with each presser, so a press never bypasses a series resistor the panel
# may have; 100k pull-downs on U1's I1 inputs, defined with no Pico.
for k in range(6):
    R.append(("R%d" % (27 + k), "470", R0603, "L%d" % (7 + k), "BTN%d" % (7 + k)))
R += [("R33", "100k", R0603, "CS_P", "GND"), ("R34", "100k", R0603, "CLK_P", "GND"), ("R35", "100k", R0603, "DATA_P", "GND"),
      # SOURCE encoder (digital, 5 V-tolerant pads), read only
      ("R36", "100k", R0603, "L15", "GP18"), ("R37", "100k", R0603, "L16", "GP19"),
      # VOLUME (endless pot, maybe analogue): 200k/100k into the ADC pins, which are not 5 V-tolerant
      ("R38", "200k", R0603, "L13", "GP27"), ("R39", "100k", R0603, "GP27", "GND"),
      ("R40", "200k", R0603, "L14", "GP28"), ("R41", "100k", R0603, "GP28", "GND"),
      # line 18 monitor: 20k/10k, 5.03 V -> 1.68 V
      ("R42", "20k", R0603, "L18", "GP26"), ("R43", "10k", R0603, "GP26", "GND"),
      # I2C pull-ups (TMP102 and the expansion pads)
      ("R44", "4.7k", R0603, "3V3", "GP20"), ("R45", "4.7k", R0603, "3V3", "GP21"),
      # the Pico's analogue ground to GND (a resistor, so ERC does not see two power outputs joined)
      ("R46", "0", R0603, "AGND", "GND"),
      # rev 2.2: U1's I0 inputs through 4.7k. The main board holds CS and CLK high for ~0.8 s before line 4 rises at
      # power-on and for ~2.9 s after it falls at power-off (captures/power-*-liga-2026-12-02): U1 is unpowered then,
      # and without these its input clamp diodes would take whatever the main board's pins can source.
      ("R47", "4.7k", R0603, "CS_M", "CS_I"), ("R48", "4.7k", R0603, "CLK_M", "CLK_I"),
      ("R49", "4.7k", R0603, "DATA_M", "DATA_I")]
C = [("C1", "100n", C0603, "L4", "GND"), ("C2", "10u", C0805, "L18", "GND"), ("C3", "22u", C0805, "VSYS", "GND"),
     ("C4", "100n", C0603, "VSYS", "GND"), ("C5", "100n", C0603, "3V3", "GND")]

x0, y0 = 127.0, 165.1
for i, (ref, val, fp, a, b) in enumerate(sorted(R, key=lambda r: int(r[0][1:]))):
    part(ref, "Device", "R", val, fp, {"1": a, "2": b}, (x0 - 60.96 + (i % 18) * 17.78, y0 + (i // 18) * 33.02))
for i, (ref, val, fp, a, b) in enumerate(C):
    part(ref, "Device", "C", val, fp, {"1": a, "2": b}, (x0 - 60.96 + i * 17.78, y0 + 3 * 33.02))
part("D1", "Device", "D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", {"1": "VSYS", "2": "L18"},
     (x0 - 60.96 + 5 * 17.78, y0 + 3 * 33.02))
for k in range(6):
    part("Q%d" % (k + 1), "Transistor_FET", "BSS138", "BSS138", "Package_TO_SOT_SMD:SOT-23",
         {"1": "G%d" % (k + 1), "2": "GND", "3": "BTN%d" % (7 + k)}, (x0 - 60.96 + (7 + k) * 17.78, y0 + 3 * 33.02))
# LM75B in SOIC-8, not a TMP102: the TMP102's SOT-563 pads sit 0.15 mm apart, closer than the router's clearance.
# A0-A2 to GND: address 0x48. O.S. (thermostat output) unused.
part("U2", "Sensor_Temperature", "LM75B", "LM75B (0x48)", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
     {"1": "GP20", "2": "GP21", "3": None, "4": "GND", "5": "GND", "6": "GND", "7": "GND", "8": "3V3"}, (215.9, 76.2))
# UART and I2C pads: plated holes only, nothing fitted (a header can be added by hand later)
part("J3", "Connector_Generic", "Conn_01x06", "UART/I2C pads", "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical",
     {"1": "GND", "2": "3V3", "3": "GP0", "4": "GP1", "5": "GP20", "6": "GP21"}, (256.54, 76.2))
# Lines 7-12 are probed on the Q drains; 13-16 (the knobs) are not driven by the board.
TPN = ["CS_M", "CLK_M", "DATA_M", "CS_D", "CLK_D", "DATA_D", "SEL", "L4", "L18", "L21", "GND"]
for i, n in enumerate(TPN):
    part("TP%d" % (i + 1), "Connector", "TestPoint", n, TPFP, {"1": n}, (254.0 + i * 13.97, 33.02))
for i, n in enumerate(["L4", "L18", "VSYS"]):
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
    props = [("Reference", ref, sx + 2.54, sy - 2.54, hidden_ref), ("Value", p["value"], sx + 2.54, sy + 2.54, False),
             ("Footprint", p["fp"], sx, sy, True), ("Datasheet", "~", sx, sy, True)]
    s = ['(symbol (lib_id %s) (at %s %s 0) (unit 1) (exclude_from_sim no) (in_bom %s) (on_board %s) (dnp %s) (uuid %s)'
         % (q(key), fmt(sx), fmt(sy), "no" if hidden_ref or ref.startswith("TP") or ref == "J3" else "yes",
            "no" if hidden_ref else "yes", "yes" if ref == "J3" else "no", q(uid()))]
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

notes = [("MR 780 interposer: lines 4-21 straight from J1 pad n to J2 pad 22-n; lines 1-3 through U1 (S low = main board).", 25.4, 20.32),
         ("U1 is powered from L4 (the display's switched 5 V): off in standby with the display.", 25.4, 25.4),
         ("Pico on line 18 through D1. Full notes: devices/mr780/docs/interposer.md", 25.4, 30.48)]
for t, x, y in notes:
    body.append('(text %s (exclude_from_sim no) (at %s %s 0) (effects (font (size 2 2)) (justify left bottom)) (uuid %s))'
                % (q(t), fmt(x), fmt(y), q(uid())))

doc = ['(kicad_sch', '\t(version 20251024)', '\t(generator "eeschema")', '\t(generator_version "10.0")',
       '\t(uuid %s)' % q(ROOT), '\t(paper "A3")',
       '\t(title_block (title "MR 780 interposer") (date "2026-12-02") (rev "2.2"))',
       '\t(lib_symbols\n\t\t' + "\n\t\t".join(emit(v, 2) for v in LIBS.values()) + ')']
doc += ["\t" + b for b in body]
doc += ['\t(sheet_instances (path "/" (page "1")))', '\t(embedded_fonts no)', ')']
open(OUT, "w").write("\n".join(doc) + "\n")

# The expected netlist, for check_schematic.py
import json
nets = {}
for ref, p in PARTS.items():
    if ref.startswith("#"): continue
    for pin, net in p["nets"].items():
        if net: nets.setdefault(net, set()).add("%s.%s" % (ref, pin))
json.dump({k: sorted(v) for k, v in nets.items()}, open(os.path.join(HERE, "expected_nets.json"), "w"), indent=1,
          sort_keys=True)
print("wrote", OUT, len(PARTS), "parts", len(nets), "nets")
