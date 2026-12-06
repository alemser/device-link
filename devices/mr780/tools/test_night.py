#!/usr/bin/env python3
"""Checks the sleep timer (firmware/night.py): the fade over the last minute, the standby, and letting go.

    python3 tools/test_night.py
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

from night import FADE_DB, FADE_S, Night   # noqa: E402

clock = [1000]
pressed = []
busy = [False]


def press(key):
    if busy[0]:
        return "busy"
    pressed.append(key)
    return None


def run(seconds, power="on"):
    for _ in range(seconds):
        clock[0] += 1
        n.tick(power)


n = Night(press, lambda: clock[0])
assert n.left_s() is None
n.set(2)
assert n.left_s() == 120
run(59)
assert pressed == []                                    # nothing before the last minute
run(61)
assert pressed.count("volume_down") == FADE_DB and pressed[-1] == "power_toggle"
assert n.left_s() is None                               # done: pressed once only
run(5)
assert pressed.count("power_toggle") == 1

# No fade: only the standby.
pressed.clear()
n.set(1, fade=False)
run(60)
assert pressed == ["power_toggle"]

# The amp went to standby some other way: the timer lets go.
pressed.clear()
n.set(1)
run(10, power="standby")
assert n.left_s() is None and pressed == []

# A busy line: the key waits for the next tick, nothing is lost.
pressed.clear()
n.set(1, fade=False)
busy[0] = True
run(65)
assert pressed == []
busy[0] = False
run(1)
assert pressed == ["power_toggle"]

# Cancel.
n.set(5)
n.set(0)
assert n.left_s() is None
assert FADE_S == 60

print("night: ok")
