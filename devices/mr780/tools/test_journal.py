#!/usr/bin/env python3
"""Checks the amp's journal (firmware/journal.py): hours, cold starts, the time by input, saving and the valve reset.

    python3 tools/test_journal.py
"""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import journal   # noqa: E402
from journal import Journal   # noqa: E402

os.chdir(tempfile.mkdtemp())
j = Journal()
assert j.data == journal.empty()

# The bridge starts with the amp already on: no cold start counted, the time counted.
assert not j.tick(10, "on", False, "cd")
assert j.data["cold_starts"] == 0 and j.data["on_s"] == 10 and j.data["inputs"] == {"cd": 10}
# To standby: saved at once.
assert j.tick(10, "standby", False, "cd")
j.save()
assert j.data["on_s"] == 10
# Standby to on is a cold start; the warm-up counts as valve time, not listening time.
assert j.tick(10, "on", True, "cd")             # a cold start is saved at once
j.tick(10, "on", False, "phono")
assert j.data["cold_starts"] == 1 and j.data["valve_cold_starts"] == 1
assert j.data["valves_s"] == 30 and j.data["inputs"] == {"cd": 10, "phono": 10}
# An unknown power (the bridge not reading LIGA) counts nothing and doesn't make the next "on" a cold start.
j.tick(10, None, False, "phono")
j.tick(10, "on", False, "phono")
assert j.data["cold_starts"] == 1 and j.data["on_s"] == 40
# Saved every SAVE_S of counting.
saves = sum(j.tick(10, "on", False, "cd") for _ in range(journal.SAVE_S // 10))
assert saves >= 1

# New valves: their counts start again, the amp's don't; it survives a restart.
j.reset_valves()
assert j.data["valves_s"] == 0 and j.data["valve_cold_starts"] == 0 and j.data["cold_starts"] == 1
on = j.data["on_s"]
assert Journal().data["on_s"] == on

# A broken or odd file gives what can be read of it.
with open(journal.FILE, "w") as f:
    json.dump({"on_s": 50, "valves_s": -3, "cold_starts": "x", "inputs": {"cd": 7, "tape": 1.5}}, f)
assert Journal().data == {"on_s": 50, "valves_s": 0, "cold_starts": 0, "valve_cold_starts": 0, "inputs": {"cd": 7}}
with open(journal.FILE, "w") as f:
    f.write("[1, 2")
assert Journal().data == journal.empty()

# The owner's estimate of the use before the journal; the amp's total never under its valves'.
j = Journal()
j.estimate(valves_h=800)
assert j.data["valves_s"] == 800 * 3600 and j.data["on_s"] == 800 * 3600
j.estimate(on_h=1200)
assert j.data["on_s"] == 1200 * 3600 and j.data["valves_s"] == 800 * 3600
assert Journal().data["on_s"] == 1200 * 3600
# Saved whole or not at all: no temporary file left behind.
assert not os.path.exists(journal.FILE + ".tmp")

print("journal: ok")
