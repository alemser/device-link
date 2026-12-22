"""Writes the net classes into interposer.kicad_pro, where KiCad reads them when it loads the board (the board file's
own settings are overridden by the project's). python3 -I set_netclasses.py

Default 0.25 mm tracks, 0.2 mm clearance. Power (GND, line 18 before and after F1, VSYS, U1's supply):
0.4 mm tracks. Isolated (lines 4, 5, 17): 0.4 mm tracks; 0.8 mm from the Pico and ground (kicad_dru).
"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, "interposer.kicad_pro")
pro = json.load(open(P))
ns = pro["net_settings"]
default = next(c for c in ns["classes"] if c["name"] == "Default")
default.update(track_width=0.25, clearance=0.2, via_diameter=0.6, via_drill=0.3)
power = dict(default, name="Power", track_width=0.4, via_diameter=0.8, via_drill=0.4, priority=0)
# Isolated: lines 4, 5 and 17, the three that rev 2.2 got wrong (line 17 is 14 V AC). Their 0.8 mm from the Pico's pins
# and from ground is in interposer.kicad_dru; their tracks are drawn and locked by gen_pcb.py.
iso = dict(default, name="Isolated", track_width=0.4, clearance=0.2, via_diameter=0.8, via_drill=0.4, priority=0)
power["priority"] = 1
ns["classes"] = [default, power, iso]
ns["netclass_patterns"] = ([{"netclass": "Power", "pattern": p} for p in ("/GND", "/L18", "/L18F", "/VSYS", "/VU1")] +
                           [{"netclass": "Isolated", "pattern": p} for p in ("/L4", "/L5", "/L17")])
pro["meta"]["filename"] = "interposer.kicad_pro"
json.dump(pro, open(P, "w"), indent=2)
print("net classes written to", P)
