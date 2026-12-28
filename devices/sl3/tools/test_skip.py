#!/usr/bin/env python3
"""Tests what counts as a skip on the SL-3 (firmware/skip.py): the transports of nine real jumps, and made-up ones.

    python3 tools/test_skip.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

from skip import Skips  # noqa: E402


def told(*transports):
    """The places in the row where a skip starts."""
    skips = Skips()
    return [i for i, transport in enumerate(transports) if skips.seen(transport)]


# The real thing, 2026-12-28: every jump is told once, as the arm sets off. The stylus lifted and lowered in one place,
# the start and the stop are in there too, and tell nothing.
with open(os.path.join(HERE, "..", "captures", "2026-12-28-jumps.json")) as f:
    sides = [[transport for _, transport in side] for side in json.load(f)["sides"]]
assert [side.count("searching") for side in sides] == [6, 3]
for side in sides:
    assert told(*side) == [i for i, transport in enumerate(side) if transport == "searching"], side

# One journey, however many times the arm sets off before the stylus is down again.
assert told("playing", "paused", "searching", "paused", "searching", "paused", "playing", "searching") == [2, 7]
# Stop held on the turntable itself looks like a return, until the arm stands still over the record.
assert told("playing", "returning", "paused", "playing") == [2]
# A return, a start over, repeat at the side's end, the power gone: none.
assert told("playing", "returning", "stopped", "starting", "playing", "returning", "starting", "playing", None) == []
# Nothing was playing: nothing to leave.
assert told(None, "stopped", "searching", "stopped") == []
assert told("playing", "returning", "stopped", "searching") == []
print("all good")
