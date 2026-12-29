#!/usr/bin/env python3
"""Tests the state reader (firmware/table.py): the turntable's lines as recorded on 2026-12-27, played back, and what has
not been recorded (a single, no record, the end of a side) made up from the manuals.

    python3 tools/test_table.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

from table import ARM_SETTLE_MS, Table, pulses_at, radius_at  # noqa: E402

STEP = 20
AT_REST = dict(arm_in=1, arm_out=1, rest=1, playing=1, record=1, size=0, repeat=1)


class Bench:
    def __init__(self):
        self.table = Table(lambda a, b: a - b)
        self.now = 0
        self.lines = dict(AT_REST)
        self.speed_v = 0.0
        self.pulses = 0                 # the arm's, as lines.py counts them
        self.pulsed = None              # a line that is low for a part of each turn of the platter
        self.seen = []                  # the transports, in order

    def run(self, seconds, **lines):
        self.lines.update(lines)
        for _ in range(int(seconds * 1000 / STEP)):
            self.now += STEP
            look = dict(self.lines)
            if self.pulsed:
                look[self.pulsed] = 0 if self.now % 1800 < 300 else 1
            self.table.update(self.now, look, self.speed_v, self.pulses)
            if not self.seen or self.seen[-1] != self.table.transport:
                self.seen.append(self.table.transport)
        return self.table.published()

    def bursts(self, seconds, line="arm_in", every=0.3):
        """The arm driven in short bursts, as on its way in and while the servo follows the groove."""
        for _ in range(int(seconds / every)):
            self.run(0.04, **{line: 0})
            self.run(every - 0.04, **{line: 1})

    def start(self):
        """From a press of start to some seconds of music."""
        self.run(1)
        self.table.start_due(True)
        self.run(5.8)
        self.bursts(1.5)
        self.run(0.2, rest=0)
        self.run(0.2, playing=0)
        self.bursts(3)
        return self.table.published()

    def home(self):
        """The stylus up, and the arm out to its rest."""
        self.run(1.6, playing=1)
        self.run(0.6, arm_out=0)
        self.run(1.5, arm_out=1, rest=1)


# The recording: start, cueing up and down, start again in the middle of the side, stop.
with open(os.path.join(HERE, "..", "captures", "2026-12-27-start-cue-start-stop.json")) as f:
    real = json.load(f)
table = Table(lambda a, b: a - b)
levels, changes, keys = dict(real["levels"]), list(real["changes"]), list(real["keys"])
seen, down_ms, rested = [], 0, []
for now in range(real["start"] - 3000, changes[-1][0] + 3000, STEP):
    while changes and changes[0][0] <= now:
        _, line, level = changes.pop(0)
        levels[line] = level
    while keys and keys[0][0] <= now:
        name = keys.pop(0)[1]
        if name in ("play", "stop"):
            table.start_due(name == "play")
    table.update(now, levels, 0.02, 0)
    down_ms += STEP * table.down
    if not seen or seen[-1][0] != table.transport:
        seen.append((table.transport, now))
        rested.append(table.at_rest)
assert [t for t, _ in seen] == [None, "stopped", "starting", "playing", "paused", "playing", "returning", "starting",
                                "playing", "returning", "stopped"], seen
at = dict((t, now) for t, now in reversed(seen))
assert at["starting"] - 267985 <= STEP and at["playing"] - 275606 < 200, "from the press; from the stylus landing"
assert 11500 < down_ms < 13000, down_ms
assert table.published()["repeat"] is False and table.record_on and table.size_cm == 30 and table.at_rest

# At rest: stopped; a record can't be told yet.
b = Bench()
d = b.run(1)
assert d["power"] == "on" and d["transport"] == "stopped", d
assert d["record"] == {"on": None, "size_cm": None} and d["repeat"] is False and d["speed_rpm"] == 33
assert d["media"]["elapsed_s"] is None

# A whole side: started, played, home. Never "paused" on the way, and the servo's bursts are not a movement.
b = Bench()
d = b.start()
assert d["transport"] == "playing" and d["record"] == {"on": True, "size_cm": 30}, d
b.bursts(20)
assert b.table.transport == "playing" and 22 <= b.table.published()["media"]["elapsed_s"] <= 24
b.home()
d = b.table.published()
assert d["transport"] == "stopped" and d["media"]["elapsed_s"] is None
assert b.seen == [None, "stopped", "starting", "playing", "returning", "stopped"], b.seen
assert d["record"]["on"] is True, "the record is still there"

# Cueing: "playing" until what the stylus went up for is known, but the side's time stands still from the first moment.
b = Bench()
b.start()
before = b.run(5)["media"]["elapsed_s"]
b.run(1.5, playing=1)
assert b.table.transport == "playing" and b.table.lifting()
d = b.run(10)
assert d["transport"] == "paused" and not b.table.lifting() and d["media"]["elapsed_s"] - before <= 1, d
b.bursts(0.6)                               # a step, or the arm settling as the stylus goes down
assert b.table.transport == "paused"
d = b.run(2, playing=0)
assert d["transport"] == "playing" and before + 1 <= d["media"]["elapsed_s"] <= before + 3
assert b.seen[-3:] == ["playing", "paused", "playing"]

# A search held by the bridge: in bursts at first, then all the way; paused soon after it ends.
b.run(3, playing=1)
b.table.searching = True
b.bursts(1, "arm_out")
assert b.table.transport == "searching"
b.run(2, arm_out=0)
b.table.searching = False
assert b.run(0.4)["transport"] == "searching"
assert b.run(1, arm_out=1)["transport"] == "paused"
assert b.run(1, arm_in=0)["transport"] == "searching", "start held on the turntable itself"
b.run(1, arm_in=1)
b.run(0.6, arm_out=0)
b.run(1.5, arm_out=1, rest=1)
assert b.table.transport == "stopped"

# Stop held on the turntable itself, from the groove: a return, until the arm stands still over the record.
b.start()
b.run(1, playing=1)
assert b.run(2, arm_out=0)["transport"] == "returning"
assert b.run(3, arm_out=1)["transport"] == "paused"

# Repeat at the end of a side: home, and in again with no key pressed. Its lamp is lit all along.
b = Bench()
b.start()
b.run(5, repeat=0)
b.home()
assert b.table.transport == "starting"
b.run(6)
b.bursts(1.5)
b.run(0.2, rest=0)
d = b.run(2, playing=0)
assert b.seen[-4:] == ["playing", "returning", "starting", "playing"], b.seen
assert d["media"]["elapsed_s"] in (1, 2) and d["repeat"] is True, d
assert b.run(0.3, repeat=1)["repeat"] is False

# A start called off, or one that never comes.
b = Bench()
b.run(1)
b.table.start_due(True)
assert b.run(3)["transport"] == "starting"
b.table.start_due(False)
assert b.run(0.1)["transport"] == "stopped"
b.table.start_due(True)
assert b.run(13)["transport"] == "stopped"

# No record: the platter turns, the arm stays, the line goes low once a turn.
b = Bench()
b.run(1)
b.pulsed = "record"
b.table.start_due(True)
d = b.run(6)
assert d["transport"] == "stopped" and d["record"] == {"on": False, "size_cm": None}, d
# One is put on and started: known once the platter has turned.
b.pulsed = None
assert b.start()["record"]["on"] is True

# A single: the size line stays high, and the speed line says 45. With a 30 cm record it may have low pulses.
b = Bench()
b.lines["size"], b.speed_v = 1, 0.67
d = b.start()
assert d["record"]["size_cm"] == 17 and d["speed_rpm"] == 45, d
b = Bench()
b.lines["size"], b.pulsed = 1, "size"
assert b.start()["record"]["size_cm"] == 30

# The power switch: both arm lines low. Nothing is known, and nothing from before comes back with it.
b = Bench()
b.start()
d = b.run(1, **{name: 0 for name in AT_REST if name != "playing"}, playing=1)
assert d["power"] == "standby" and d["transport"] is None and d["record"]["on"] is None and d["repeat"] is None, d
assert b.table.on_ms == 0
d = b.run(1, **AT_REST)
assert d["power"] == "on" and d["transport"] == "stopped" and d["record"]["on"] is None
assert 800 <= b.table.on_ms <= 1000

# The bridge starts in the middle of a side.
b = Bench()
assert b.run(1, rest=0, playing=0)["transport"] == "playing"

# Where the stylus is: 15 pulses at the lead-in and 461 at the side's end, counted on 2026-12-27 (docs/measurements.md).
b = Bench()
assert b.table.published()["arm"] == {"radius_mm": None, "pulses": None} and b.table.pulses is None
assert all(pulses_at(radius_at(n)) == n for n in range(-8, 500))
assert b.run(1)["arm"] == {"radius_mm": 151.5, "pulses": None}
b.pulses = 15
assert b.start()["arm"]["radius_mm"] == 148.5, "within a 30 cm record's edge, 150 mm"
b.pulses = 461
assert b.run(1)["arm"]["radius_mm"] == 59.3
# On the way home a pulse comes every 23 ms: told twice a second, not at each one.
b.run(1.6, playing=1)
told = []
for _ in range(100):
    b.pulses -= 1
    told.append(b.run(0.02, arm_out=0)["arm"]["radius_mm"])
    assert b.table.pulses == b.pulses, "the count itself is fresh at every look: a seek ends on it"
assert 4 <= len(set(told)) <= 5, set(told)
b.pulses = 1                                # one is left over at the rest
assert b.run(1.5, arm_out=1, rest=1)["arm"] == {"radius_mm": 151.5, "pulses": None}
# Not known when the count has no beginning: the bridge started, or the power came back, with the arm off its rest.
b = Bench()
b.pulses = 40
assert b.run(9, rest=0, playing=0)["arm"] == {"radius_mm": None, "pulses": None}
b = Bench()
b.start()
off = dict((name, 0) for name in AT_REST if name != "playing")
assert b.run(1, **dict(off, playing=1))["arm"] == {"radius_mm": None, "pulses": None}
assert b.run(1, **dict(AT_REST, rest=0))["arm"] == {"radius_mm": None, "pulses": None}
assert b.run(1.5, rest=1)["arm"] == {"radius_mm": 151.5, "pulses": None}

# The arm's pulses are told only while the stylus reads music there, once it has settled.
SETTLED = ARM_SETTLE_MS / 1000 + 0.6                # and the arm's place is told twice a second
b = Bench()
b.run(1)
b.pulses = 15
assert b.start()["arm"]["pulses"] is None, "just come down"
b.pulses = 17
assert b.run(SETTLED)["arm"]["pulses"] == 17
b.pulses = 18
assert b.run(0.6)["arm"] == {"radius_mm": radius_at(18), "pulses": 18}
assert b.run(0.3, playing=1)["arm"]["pulses"] is None, "lifting: the transport still says playing"
assert b.run(3)["transport"] == "paused" and b.table.published()["arm"]["pulses"] is None
b.pulses = 60
assert b.run(1.5, arm_in=0)["transport"] == "searching" and b.table.published()["arm"]["pulses"] is None
assert b.run(3, arm_in=1)["arm"]["pulses"] is None
b.pulses = 64                                       # the landing takes the slack back
assert b.run(0.5, playing=0)["arm"]["pulses"] is None
assert b.run(SETTLED)["arm"]["pulses"] == 64
assert b.run(1.5, playing=1, arm_out=0)["transport"] == "returning" and b.table.published()["arm"]["pulses"] is None
# No more is told than the radius already tells: both change in the same look.
b = Bench()
b.run(1)
b.pulses = 15
b.start()
b.run(SETTLED)
before, changes = b.table.published()["arm"], 0
for _ in range(300):
    b.pulses += 1 if _ % 50 == 0 else 0
    now = b.run(0.02)["arm"]
    if now != before:
        assert now["radius_mm"] != before["radius_mm"] and now["pulses"] != before["pulses"], (before, now)
        before, changes = now, changes + 1
assert changes == 6, changes

# Nothing new, nothing published.
b = Bench()
b.run(1)
assert b.table.update(b.now + STEP, dict(AT_REST), 0.0, 0) is False
print("all good")
