#!/usr/bin/env python3
"""Checks the state reader's logic (firmware/deck.py) with the line readings taken on the deck (2026-12-09).

    python3 tools/test_deck.py
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import deck   # noqa: E402
from deck import Deck   # noqa: E402


class Bench:
    """A deck fed tick by tick: run(seconds, pulses a second, levels)."""

    def __init__(self):
        self.d = Deck()
        self.edges = 0.0
        self.seen = []

    def run(self, seconds, hz=0, motor=0, bias=1, rec_pb=1):
        for _ in range(int(seconds * 1000 / deck.TICK_MS)):
            self.edges += hz * deck.TICK_MS / 1000
            self.d.update(motor, bias, rec_pb, int(self.edges))
            if not self.seen or self.seen[-1] != self.d.transport:
                self.seen.append(self.d.transport)
        return self.d


# Nothing moving since the Pico started: on or standby, the lines look the same.
b = Bench()
d = b.run(5)
assert d.power is None and d.transport is None and d.counter is None

# The motor alone says on.
d = b.run(2, motor=1)
assert (d.power, d.transport) == ("on", "stopped")

# Playing: 3 pulses a second. Stopping: the motor stays on for a while, then goes low; still on.
d = b.run(5, hz=3, motor=1)
assert d.transport == "playing"
d = b.run(6, motor=0)
assert (d.power, d.transport) == ("on", "stopped")

# A wind the bridge started has the key's direction, from its first second (the reels take time to speed up),
# and never shows as playing on its way down.
b.seen = []
d.pressed("fast_forward")
b.run(1, hz=4, motor=1)
d = b.run(5, hz=35, motor=1)
assert d.transport == "fast_forward"
b.run(1, hz=5, motor=1)
d = b.run(5, motor=1)
assert d.transport == "stopped" and b.seen == ["stopped", "fast_forward", "stopped"], b.seen
d.pressed("rewind")
d = b.run(4, hz=30, motor=1)
assert d.transport == "rewinding"
b.run(5)

# A wind started on the panel: no direction.
d = b.run(4, hz=35, motor=1)
assert d.transport == "winding"
b.run(5)

# A search winds, then plays on by itself.
d.pressed("next")
d = b.run(4, hz=35, motor=1)
assert d.transport == "fast_forward"
d = b.run(6, hz=3, motor=1)
assert d.transport == "playing"
b.run(5)

# Rec pause and rec (the schematic's levels).
d = b.run(2, motor=1, rec_pb=0)
assert d.transport == "rec_pause"
d = b.run(3, hz=3, motor=1, rec_pb=0, bias=0)
assert d.transport == "recording"
b.run(5)

# STANDBY/ON through the bridge is followed; pressed while unknown, it stays unknown.
d.pressed("power_toggle")
d = b.run(3)
assert (d.power, d.transport) == ("standby", None)
d.pressed("power_toggle")
d = b.run(1)
assert (d.power, d.transport) == ("on", "stopped")
fresh = Deck()
fresh.pressed("power_toggle")
fresh.update(0, 1, 1, 0)
assert fresh.power is None
# Movement in "standby" means someone switched it on at the panel.
d.pressed("power_toggle")
b.run(2)
d = b.run(3, hz=3, motor=1)
assert (d.power, d.transport) == ("on", "playing")
b.run(5)

# STANDBY/ON on the deck's own panel (KEY1 low, not the bridge's): judged by what follows. Stopped and on, nothing
# moves: standby. In standby, nothing moves: on. Not before PANEL_TICKS.
d = b.run(6, motor=0)
assert (d.power, d.transport) == ("on", "stopped")
d.panel_pressed()
d = b.run(1)
assert d.power == "on"
d = b.run(1)
assert (d.power, d.transport) == ("standby", None)
d.panel_pressed()
d = b.run(2)
assert (d.power, d.transport) == ("on", "stopped")
# PLAY on the panel: the reels start, so it was not STANDBY/ON.
d.panel_pressed()
b.run(0.5, motor=1)
d = b.run(3, hz=3, motor=1)
assert (d.power, d.transport) == ("on", "playing")
# Pressed while playing (STOP, or STANDBY/ON: the lines can't tell): stopped, still on.
d.panel_pressed()
d = b.run(6)
assert (d.power, d.transport) == ("on", "stopped")
# Pressed while the power is not known: still not known.
fresh = Deck()
fresh.update(0, 1, 1, 0)
fresh.panel_pressed()
for _ in range(5):
    fresh.update(0, 1, 1, 0)
assert fresh.power is None
# update() says the state changed, so /events carries it.
d.panel_pressed()
changed = [d.update(0, 1, 1, int(b.edges)) for _ in range(deck.PANEL_TICKS)]
assert changed[-1] and d.power == "standby"
d.panel_pressed()
b.run(2)

# The counter: only after the bridge's reset, in steps of PULSES_PER_COUNT, down when rewinding, lost at a wind
# of unknown direction, and never published while the ratio is not measured.
assert d.counter is None
ratio, deck.PULSES_PER_COUNT = deck.PULSES_PER_COUNT, 4
try:
    d.pressed("counter_reset")
    assert d.counter == 0
    d = b.run(10, hz=3, motor=1)
    assert d.counter == 7, d.counter                # 30 pulses
    b.run(5)
    d.pressed("rewind")
    d = b.run(2, hz=30, motor=1)
    b.run(5)
    assert d.counter == 9992, d.counter             # 30 - 60 = -30 pulses: the deck's counter wraps under 0000
    d = b.run(3, hz=35, motor=1)
    assert d.transport == "winding" and d.counter is None
finally:
    deck.PULSES_PER_COUNT = ratio
print("all good")
