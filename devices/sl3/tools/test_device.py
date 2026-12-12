#!/usr/bin/env python3
"""Checks the bridge's description (firmware/device.py) against the DeviceLink contract api 2.

    python3 tools/test_device.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import device   # noqa: E402

raw = json.dumps(device.describe("abcd1234", "SL3-1A2B"))
d = json.loads(raw)
assert d["api"] == 2 and d["kind"] == "turntable" and d["model"] == "Technics SL-3"
assert d["name"] == "SL3-1A2B" and d["bridge_version"] == "abcd1234"
assert d["firmware"] == "alemser/device-link/sl3"
# Nothing is wired yet: no remote, so no "control" feature, and no state field. Each joins with its wire.
assert d["features"] == ["update", "wifi_setup"]
assert d["state"] == [] and d["controls"] == []
assert "settings" not in d, "the contract: device, state and remote only"
# Small enough to serve from a Pico in one go (contract: under 1.5 KB).
assert len(raw) < 1500, len(raw)
assert device.NAME == "sl3"         # tools/send.py and discovery use this name
print("all good (%d bytes)" % len(raw))
