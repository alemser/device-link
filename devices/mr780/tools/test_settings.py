#!/usr/bin/env python3
"""Checks the bridge's own settings (firmware/settings.py): what is accepted, what is refused, and the names in /device.

    python3 tools/test_settings.py
"""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import device     # noqa: E402
import settings   # noqa: E402
from settings import Invalid, patch   # noqa: E402


def refused(changes, cfg=None):
    try:
        patch(cfg or settings.default(), changes)
    except Invalid as e:
        return str(e)
    raise AssertionError("accepted: %r" % (changes,))


base = settings.default()
assert base == {"inputs": {}, "links": {}, "welcome": "", "temperature": {"warn_c": 55.0, "hot_c": 65.0},
                "on_play": {"power": False, "input": False},    # the amp never turns itself on until the owner says so
                "vu": {"on": False, "model": "a1"},             # the meters off until the owner turns them on
                "turntables": []}                               # PHONO only, until the owner adds an input

# The inputs besides PHONO with a turntable: only analogue line inputs, kept in the knob's order, the list replaced
cfg = patch(base, {"turntables": ["aux2", "cd", "aux2"]})
assert cfg["turntables"] == ["cd", "aux2"] and base["turntables"] == []
assert patch(cfg, {"turntables": []})["turntables"] == []
for never in ("phono", "usb_audio", "bluetooth", "fm", "dab", "opt1", "coax2", "nope"):
    assert "can't have a turntable" in refused({"turntables": [never]}), never
assert "must be a list" in refused({"turntables": "aux1"})

# The meters on the display: on or off, and which model; each on its own.
cfg = patch(base, {"vu": {"on": True}})
assert cfg["vu"] == {"on": True, "model": "a1"} and base["vu"]["on"] is False
assert patch(cfg, {"vu": {"model": "b1"}})["vu"] == {"on": True, "model": "b1"}
assert "true or false" in refused({"vu": {"on": "yes"}})
assert "one of a1, a3, b1" in refused({"vu": {"model": "b3"}})
assert "no vu setting" in refused({"vu": {"layout": "a1"}})
assert "must be an object" in refused({"vu": True})

# What the amp does when a linked device starts playing (wake.py): each switch on its own.
cfg = patch(base, {"on_play": {"power": True}})
assert cfg["on_play"] == {"power": True, "input": False} and base["on_play"]["power"] is False
assert "true or false" in refused({"on_play": {"power": 1}})
assert "no on_play setting" in refused({"on_play": {"volume": True}})
assert "must be an object" in refused({"on_play": True})

# Names and links, by input; "" clears; the ends are stripped; the old object is left alone.
cfg = patch(base, {"inputs": {"cd": "  Yamaha CD-S300 "}, "links": {"cd": "CDS300-1A2B"}, "welcome": "Hello"})
assert cfg["inputs"] == {"cd": "Yamaha CD-S300"} and cfg["links"] == {"cd": "CDS300-1A2B"}
assert cfg["welcome"] == "Hello" and base["inputs"] == {}
cfg = patch(cfg, {"inputs": {"cd": ""}, "links": {"cd": " "}})
assert cfg["inputs"] == {} and cfg["links"] == {}

# What the VFD can't draw, or doesn't fit, is refused with a message for the app.
assert "longer than 16" in refused({"inputs": {"cd": "x" * 17}})
assert "can't show" in refused({"inputs": {"cd": "Café"}})
assert "can't show" in refused({"welcome": "tab\there"})
assert "no input" in refused({"inputs": {"cd2": "x"}})
assert "must be text" in refused({"inputs": {"cd": 3}})
assert "device's name" in refused({"links": {"cd": "a b"}})
assert "no setting" in refused({"volume": 3})

# Temperatures: numbers in range, the warning below the alarm; all of a PATCH or nothing.
cfg = patch(base, {"temperature": {"warn_c": 50, "hot_c": 60.5}})
assert cfg["temperature"] == {"warn_c": 50.0, "hot_c": 60.5}
assert "below the alarm" in refused({"temperature": {"warn_c": 70}})
assert "between" in refused({"temperature": {"hot_c": 120}})
assert "must be a number" in refused({"temperature": {"hot_c": True}})
assert "no temperature setting" in refused({"temperature": {"max": 3}})
assert "below the alarm" in refused({"inputs": {"cd": "Fine"}, "temperature": {"warn_c": 80}})

# load(): no file, a broken file and a half-valid file.
os.chdir(tempfile.mkdtemp())
assert settings.load() == base
with open(settings.FILE, "w") as f:
    f.write("{not json")
assert settings.load() == base
with open(settings.FILE, "w") as f:
    json.dump({"inputs": {"phono": "Rega Planar 3"}, "welcome": "é", "temperature": {"warn_c": 99}}, f)
assert settings.load() == patch(base, {"inputs": {"phono": "Rega Planar 3"}})
settings.save(cfg)
assert settings.load() == cfg

# /device: a named input shows its name; the others keep the amp's.
device.names = {"phono": "Rega Planar 3"}
options = {o["id"]: o["name"] for o in device.describe("v", "MR780-TEST")["controls"][3]["select"]["options"]}
assert options["phono"] == "Rega Planar 3" and options["cd"] == "CD"
device.names = {}

print("settings: ok")
