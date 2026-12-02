"""Checks interposer.kicad_sch against the design: exports KiCad's own netlist and compares it with expected_nets.json
(written by gen_schematic.py), then checks the rules of docs/interposer.md that matter most.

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

got = {}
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
    if name.startswith("unconnected-") or name.startswith("Net-("):
        if not name.startswith("unconnected-"):
            print("UNNAMED NET", name, got[name]); bad += 1
        continue
    if want.get(name) != got.get(name):
        print("MISMATCH", name, "\n  want", want.get(name), "\n  got ", got.get(name)); bad += 1

def net_of(pin):
    return [n for n, ps in got.items() if pin in ps]

# Rules from docs/interposer.md
for n in range(4, 22):
    a, b = net_of("J1.%d" % n), net_of("J2.%d" % (22 - n))
    if a != b or not a: print("RULE straight line %d: J1 %s, J2 %s" % (n, a, b)); bad += 1
for n in range(1, 4):
    if net_of("J1.%d" % n) == net_of("J2.%d" % (22 - n)): print("RULE line %d must go through U1" % n); bad += 1
    if net_of("J2.%d" % (22 - n)) != [["CS_D", "CLK_D", "DATA_D"][n - 1]]: print("RULE J2 line %d" % n); bad += 1
checks = [("U1.16", "L4"), ("U1.1", "SEL"), ("R11.2", "GND"), ("R11.1", "SEL"), ("D1.2", "L18"), ("D1.1", "VSYS"),
          ("A1.39", "VSYS"), ("A1.4", "GP2"), ("A1.5", "GP3"), ("A1.6", "GP4"), ("A1.7", "GP5"), ("A1.9", "GP6"),
          ("U1.2", "CS_I"), ("U1.5", "CLK_I"), ("U1.11", "DATA_I"), ("U1.15", "GND"), ("J1.5", "GND")]
for pin, net in checks:
    if net_of(pin) != [net]: print("RULE %s should be on %s, is on %s" % (pin, net, net_of(pin))); bad += 1
# U1's I0 inputs reach lines 1-3 only through their 4.7k (rev 2.2): U1 is unpowered while the main board still
# drives those lines, around every power-on and power-off
for r, line, pin in (("R47", "CS", "U1.2"), ("R48", "CLK", "U1.5"), ("R49", "DATA", "U1.11")):
    if net_of(r + ".1") != [line + "_M"] or sorted(got.get(line + "_I", [])) != sorted([r + ".2", pin]) \
            or pin in got.get(line + "_M", []):
        print("RULE", r, "between", line + "_M", "and", pin); bad += 1
for k in range(6):
    # each presser reaches its line only through its 470 R (review 1)
    btn = "BTN%d" % (7 + k)
    if net_of("Q%d.3" % (k + 1)) != [btn] or net_of("Q%d.2" % (k + 1)) != ["GND"] \
            or sorted(got.get(btn, [])) != sorted(["Q%d.3" % (k + 1), "R%d.2" % (27 + k)]) \
            or net_of("R%d.1" % (27 + k)) != ["L%d" % (7 + k)]:
        print("RULE Q%d" % (k + 1)); bad += 1
# the ADC pins (GP26-28) are not 5 V-tolerant: only through dividers
for adc, top, bottom in (("GP26", "R42", "R43"), ("GP27", "R38", "R39"), ("GP28", "R40", "R41")):
    if sorted(got.get(adc, [])) != sorted({"GP26": ["A1.31"], "GP27": ["A1.32"], "GP28": ["A1.34"]}[adc] + [top + ".2", bottom + ".1"]):
        print("RULE divider", adc, got.get(adc)); bad += 1
for n in ("CS_P", "CLK_P", "DATA_P"):
    if not any(p.startswith(("R33", "R34", "R35")) for p in got.get(n, [])): print("RULE pull-down", n); bad += 1

print("OK: %d nets match, all rules hold" % len(want) if not bad else "%d problems" % bad)
sys.exit(1 if bad else 0)
