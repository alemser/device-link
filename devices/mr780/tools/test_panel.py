#!/usr/bin/env python3
"""Tests the panel presser (firmware/panel.py) on the computer: which gate each key drives, that a press is a pulse
that always ends at 0, and the refusals.

    python3 tools/test_panel.py
"""

import asyncio
import os
import re
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.join(HERE, "..", "firmware")
sys.path.insert(0, FW)

time.ticks_ms = lambda: int(time.monotonic() * 1000)
time.ticks_diff = lambda a, b: a - b
time.ticks_add = lambda a, b: a + b


class Gate:
    def __init__(self, n):
        self.n, self.v, self.history = n, 0, []

    def value(self, *v):
        if v:
            self.v = v[0]
            self.history.append(v[0])
        return self.v


hold = types.ModuleType("hold")
hold.held = [Gate(n) for n in range(7, 17)]
sys.modules["hold"] = hold
import panel    # noqa: E402

# The map, against docs/interposer.md's pin table: GP11-GP16 drive Q1-Q6 on lines 7-12
LINE_OF = {11: 7, 12: 8, 13: 9, 14: 10, 15: 11, 16: 12}
assert {k: LINE_OF[p] for k, p in panel.KEYS.items()} == {"direct": 12, "dim": 11, "mono": 9}
assert 11 not in panel.KEYS.values(), "ON/STBY is the remote's"


async def real_sleep(ms):
    await asyncio.sleep(ms / 1000)
asyncio.sleep_ms = real_sleep

panel.PAUSE_MS, panel.WATCH_MS = 10, 200


class Screen:
    def __init__(self):
        self.lines = ["    BLUETOOTH   ", "AlePhone        "]
        self.brightness, self.direct, self.warmup_s = None, None, None


power = types.SimpleNamespace(state="on")
scr = Screen()
p = panel.Panel(power, scr)


async def run():
    async def amp_reacts():
        await asyncio.sleep(0.08)
        scr.lines[1], scr.direct = "   Direct on    ", True
    task = asyncio.create_task(amp_reacts())
    r = await p.press("direct")
    await task
    g = hold.held[16 - 7]
    assert g.n == 16 and g.history == [1, 0, 0] and g.v == 0, g.history
    assert panel.PRESS_MS <= r["held_ms"] < panel.PRESS_MS + 60, r
    assert r["line2_seen"] == ["   Direct on    "] and r["after"]["direct"] is True, r
    assert all(x.v == 0 and (x.n == 16 or not x.history) for x in hold.held)
    # refusals: nothing is driven
    for key, setup, why in (("on", None, "no such"), ("power_toggle", None, "no such"),
                            ("dim", ("state", "standby"), "not on"), ("dim", ("warm", 12), "warming")):
        if setup and setup[0] == "state":
            power.state = setup[1]
        if setup and setup[0] == "warm":
            power.state, scr.warmup_s = "on", setup[1]
        try:
            await p.press(key)
            raise AssertionError(key)
        except ValueError as e:
            assert why in str(e), e
    assert hold.held[15 - 7].history == []
    # a press that fails midway still ends at 0
    power.state, scr.warmup_s = "on", None

    async def boom(ms):
        raise RuntimeError("cancelled")
    asyncio.sleep_ms = boom
    try:
        await p.press("mono")
    except RuntimeError:
        pass
    asyncio.sleep_ms = real_sleep
    m = hold.held[13 - 7]
    assert m.v == 0 and m.history[0] == 1 and m.history[-1] == 0 and not p.busy, m.history

asyncio.run(run())

# SAFETY: only hold.py's gates, set to 1 in exactly one place, followed by a finally that sets 0
src = open(os.path.join(FW, "panel.py")).read()
code = re.sub(r'"""[\s\S]*?"""', "", "\n".join(l.split("  #")[0] for l in src.splitlines()))
assert "Pin(" not in code and "mem32" not in code
assert re.findall(r"gate\.value\((\d)\)", code) == ["1", "0", "0"]
assert re.search(r"gate\.value\(1\)[\s\S]*?finally:\s*\n\s*gate\.value\(0\)", code)
# /device lists only the proven keys, in a group of their own; /control presses them through the panel
assert panel.PROVEN == ("direct",) and set(panel.PROVEN) <= set(panel.KEYS)
import device   # noqa: E402
assert not any(g["group"] == "panel" for g in device.describe("v", "n")["controls"])
device.panel_keys = panel.PROVEN
assert device.describe("v", "n")["controls"][-1] == {"group": "panel", "keys": ["direct"]}
assert device.check() == ([], [])
sys.modules["web"] = types.SimpleNamespace(hex_byte=lambda s: None)
import control  # noqa: E402
c = control.Control(types.SimpleNamespace(), types.SimpleNamespace(sending=lambda: False))
pressed = []


class FakePanel:
    async def press(self, key):
        pressed.append(key)
        if key == "direct" and len(pressed) > 1:
            raise ValueError("busy")
c.panel = FakePanel()
assert asyncio.run(c._press_any("direct")) is None and pressed == ["direct"]
assert asyncio.run(c._press_any("direct")) == "busy"
device.panel_keys = ()
assert asyncio.run(c._press_any("direct")) == "unknown key" and pressed == ["direct", "direct"]

# DIM is the writer's brightness, one step of the amp's cycle per press: high -> low -> medium -> high
sys.modules["rp2"] = types.ModuleType("rp2")
import writer   # noqa: E402
levels = []


class FakeWriter:
    screen = types.SimpleNamespace(brightness=None)

    async def brightness(self, level):
        levels.append(level)
        self.screen.brightness = {0x20: "low", 0x70: "medium", 0xFF: "high"}[level]
        return {"switched": True, "read_back_ok": True}
c.writer = FakeWriter()
assert asyncio.run(c._press_any("dim")) == "unknown key", "not offered, not pressed"
device.panel_keys = ("direct", "dim")
for _ in range(4):
    assert asyncio.run(c._press_any("dim")) is None
assert levels == [0x20, 0x70, 0xFF, 0x20], levels
assert writer.next_level("custom") == 0xFF and writer.next_level(None) == 0x20
assert device.describe("v", "n")["controls"][-1] == {"group": "panel", "keys": ["direct", "dim"]}
device.panel_keys = ()

p_src = open(os.path.join(FW, "ponte.py")).read()
assert re.search(r"def _panel\(\):\n\s+from panel import Panel", p_src) and 'start("panel", _panel)' in p_src
print("all good")
