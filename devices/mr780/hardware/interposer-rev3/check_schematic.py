"""Checks interposer.kicad_sch (rev 3) against the design: exports KiCad's own netlist and compares it with
expected_nets.json (written by gen_schematic.py), then checks the safety rules of docs/interposer-rev3.md.

python3 -I check_schematic.py   (needs KiCad's kicad-cli)
"""
import json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sexp import parse

CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
out = os.path.join(tempfile.mkdtemp(), "interposer.net")
subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", out,
                os.path.join(HERE, "interposer.kicad_sch")], check=True, capture_output=True)
tree = parse(open(out).read())

import collections
got = collections.defaultdict(list)       # a net that has vanished (merged into another) reads as empty: its rule fails
for sec in tree:
    if isinstance(sec, list) and sec[0] == "nets":
        for net in sec[1:]:
            name = [c for c in net if isinstance(c, list) and c[0] == "name"][0][1].strip('"').lstrip("/")
            nodes = sorted("%s.%s" % ([c for c in n if c[0] == "ref"][0][1].strip('"'),
                                      [c for c in n if c[0] == "pin"][0][1].strip('"'))
                           for n in net if isinstance(n, list) and n[0] == "node")
            got[name] = nodes

want = json.load(open(os.path.join(HERE, "expected_nets.json")))
bad = 0
for name in sorted(set(want) | set(got)):
    if name.startswith("unconnected-"): continue
    if name.startswith("Net-("):
        print("UNNAMED NET", name, got[name]); bad += 1; continue
    if want.get(name) != got.get(name):
        print("MISMATCH", name, "\n  want", want.get(name), "\n  got ", got.get(name)); bad += 1

def net_of(pin):
    return [n for n, ps in got.items() if pin in ps and not n.startswith("unconnected-")]

def rule(ok, text):
    global bad
    if not ok: print("RULE", text); bad += 1

# 1. Lines 4-21 straight, J1 pad n to J2 pad 22-n; lines 1-3 never straight.
for n in range(4, 22):
    a, b = net_of("J1.%d" % n), net_of("J2.%d" % (22 - n))
    rule(a == b and a, "straight line %d: J1 %s, J2 %s" % (n, a, b))
for n in range(1, 4):
    rule(net_of("J1.%d" % n) == ["L%d_M" % n] and net_of("J2.%d" % (22 - n)) == ["L%d_D" % n], "line %d through U1" % n)
# 2. Only lines 19 and 20 on the board's ground. Lines 4, 5 and 17 carry nothing but the two connectors and a test point.
for n in range(1, 22):
    rule((net_of("J1.%d" % n) == ["GND"]) == (n in (19, 20)), "line %d and GND" % n)
for n in (4, 5, 17):
    rule(sorted(p for p in got["L%d" % n] if not p.startswith("TP")) == sorted(["J1.%d" % n, "J2.%d" % (22 - n)]),
         "line %d must carry no part: %s" % (n, got["L%d" % n]))
# 3. What else touches each amp line, and only through what.
TOUCH = {"L6": {"R18.1"}, "L18": {"F1.1", "R22.1"}, "L21": {"R19.1"},
         "L1_M": {"R1.1", "R12.1"}, "L2_M": {"R2.1", "R13.1"}, "L3_M": {"R3.1", "R14.1"},
         "L1_D": {"R7.2"}, "L2_D": {"R8.2"}, "L3_D": {"R9.2"}}
for n in range(4, 22):
    if n in (19, 20): continue
    net = "L%d" % n
    extra = {p for p in got[net] if not p.startswith(("J1.", "J2.", "TP"))}
    rule(extra == TOUCH.get(net, set()), "%s touches %s" % (net, sorted(extra)))
for net in ("L1_M", "L2_M", "L3_M", "L1_D", "L2_D", "L3_D"):
    extra = {p for p in got[net] if not p.startswith(("J1.", "J2.", "TP"))}
    rule(extra == TOUCH[net], "%s touches %s" % (net, sorted(extra)))
VALUES = {"R1": "4.7k", "R2": "4.7k", "R3": "4.7k", "R4": "1k", "R5": "1k", "R6": "1k",
          "R15": "4.7k", "R16": "4.7k", "R17": "4.7k", "R12": "1k", "R13": "1k", "R14": "1k", "R7": "100", "R8": "100",
          "R9": "100", "R18": "4.7k", "R19": "1k", "R22": "100", "R11": "4.7k", "R10": "1k"}
vals = {}
for sec in tree:
    if isinstance(sec, list) and sec[0] == "components":
        for c in sec[1:]:
            f = {x[0]: x[1].strip('"') for x in c if isinstance(x, list) and len(x) > 1 and isinstance(x[1], str)}
            vals[f["ref"]] = f.get("value")
for r, v in VALUES.items(): rule(vals.get(r) == v, "%s should be %s, is %s" % (r, v, vals.get(r)))
# 4. Power: line 18 -> R22 -> U1 VCC, and line 18 -> F1 -> D1 -> VSYS. Nothing else takes power from the amp. U1 is
#    fed before F1, so a fault on the Pico side that trips F1 leaves the display its lines 1-3.
rule(net_of("F1.2") == ["L18F"] and set(got["L18F"]) == {"F1.2", "C3.1", "D1.2"}, "L18F")
rule(net_of("R22.1") == ["L18"], "U1 fed from line 18 before F1")
# 4b. Erratum E9: every Pico input sees at most 8.2k to whatever drives it low; S and the writer inputs are pulled
#     down with 1k + 4.7k = 5.7k
def ohms(v): return float(v[:-1]) * 1000 if v.endswith("k") else float(v)
for r in ("R1", "R2", "R3", "R18", "R19"): rule(ohms(vals[r]) <= 8200, r + " over 8.2k: the Pico can't read a low (E9)")
for r in ("R11", "R15", "R16", "R17"): rule(vals.get(r) == "4.7k", r + " must stay 4.7k (E9)")
rule(set(got["VU1"]) == {"R22.2", "U1.16", "C1.1", "C2.1"}, "VU1")
rule(set(got["VSYS"]) == {"D1.1", "A1.39", "C4.1", "C5.1"}, "VSYS")
# 5. The mux: S pulled down (main board by default), I0 through 1k from the main board, I1 through 1k from the Pico
#    with 4.7k pull-downs, outputs through 100 R to the display.
rule(set(got["SEL"]) == {"R10.2", "R11.1", "U1.1"} and net_of("R11.2") == ["GND"], "SEL")
rule(set(got["GP5"]) == {"A1.7", "R10.1"}, "S from GP5 through R10")
for n, i0, i1, y, rin, rp, rpd, ry in ((1, "U1.2", "U1.3", "U1.4", "R12", "R4", "R15", "R7"),
                                         (2, "U1.5", "U1.6", "U1.7", "R13", "R5", "R16", "R8"),
                                         (3, "U1.11", "U1.10", "U1.9", "R14", "R6", "R17", "R9")):
    rule(set(got["L%d_I" % n]) == {rin + ".2", i0}, "L%d_I" % n)
    rule(set(got["L%d_P" % n]) == {rp + ".2", rpd + ".1", i1} and net_of(rpd + ".2") == ["GND"], "L%d_P" % n)
    rule(set(got["L%d_Y" % n]) == {ry + ".1", y}, "L%d_Y" % n)
for p in ("U1.8", "U1.13", "U1.14", "U1.15"): rule(net_of(p) == ["GND"], p + " to GND")
# 6. The Pico pins that have no socket, and the four at the antenna end, carry nothing.
for p in (9, 10, 11, 12, 29, 30, 31, 32, 19, 20, 21, 22): rule(not net_of("A1.%d" % p), "A1.%d must be unconnected" % p)
# 7. Rev 3.1: the minimum. Nothing on the Pico's 3V3 or I2C pins, no parts beyond the list.
for p in (26, 27, 36): rule(not net_of("A1.%d" % p), "A1.%d must be unconnected (rev 3.1)" % p)
rule(set(vals) == {"J1", "J2", "U1", "A1", "F1", "D1", "TP1", "H1", "H2", "H3", "H4"}
     | {"R%d" % i for i in range(1, 20)} | {"R22"} | {"C%d" % i for i in range(1, 6)}, "parts: %s" % sorted(vals))

print("OK: %d nets match, all rules hold" % len(want) if not bad else "%d problems" % bad)
sys.exit(1 if bad else 0)
