#!/usr/bin/env python3
"""Checks the bridge's description (firmware/device.py) against the DeviceLink contract api 2, against the commands the
bridge takes, and against the copy the app's tests draw from.

    python3 tools/test_device.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import control  # noqa: E402
import device   # noqa: E402

APPS = os.path.join(HERE, "..", "..", "..", "android", "sl3", "src", "test", "resources", "sl3-device.json")

raw = json.dumps(device.describe("abcd1234", "SL3-1A2B"))
d = json.loads(raw)
assert d["api"] == 2 and d["kind"] == "turntable" and d["model"] == "Technics SL-3"
assert d["name"] == "SL3-1A2B" and d["bridge_version"] == "abcd1234"
assert d["firmware"] == "alemser/device-link/sl3"
assert d["features"] == ["control", "update", "wifi_setup"]
listed = [k if isinstance(k, str) else k["key"] for g in d["controls"] for k in g["keys"]]
assert sorted(listed) == sorted(control.NAMES), "the remote lists what the bridge takes, no more and no less"
assert d["position"] == {"state": "arm.pulses", "unit": "pulse"}
assert "arm.pulses" not in [f["id"] for f in d["state"]], "the contract: the position is not among the fields to show"
from table import Table  # noqa: E402
assert "pulses" in Table(lambda a, b: a - b).published()["arm"], "the position points at a field the state has"
assert "settings" not in d, "the contract: device, state and remote only"
# Small enough to serve from a Pico in one go (contract: under 1.5 KB).
assert len(raw) < 1500, len(raw)
assert device.NAME == "sl3"         # tools/send.py and discovery use this name
with open(APPS) as f:
    assert json.load(f) == d, "android/sl3's sl3-device.json is this description"
print("all good (%d bytes)" % len(raw))
