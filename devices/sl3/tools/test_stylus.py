#!/usr/bin/env python3
"""Checks the stylus's hours counter (firmware/stylus.py): what it counts, when it writes, what survives a power cut.

    python3 tools/test_stylus.py
"""

import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import stylus   # noqa: E402
from stylus import Stylus   # noqa: E402

TICKS_A_SECOND = 1000 // stylus.TICK_MS


def run(s, seconds, playing):
    for _ in range(int(seconds * TICKS_A_SECOND)):
        s.update(playing)


with tempfile.TemporaryDirectory() as folder:
    path = os.path.join(folder, "stylus.json")

    # A first start: no file, nothing counted, nothing written while the arm rests.
    s = Stylus(path)
    assert s.to_dict() == {"down_s": 0, "total_s": 0}
    run(s, 600, False)
    assert s.writes == 0 and not os.path.exists(path)

    # A side of 20 minutes: counted to the second, written every five minutes and when the stylus lifts.
    run(s, 20 * 60, True)
    assert s.to_dict() == {"down_s": 1200, "total_s": 1200}
    assert s.writes == 4, s.writes
    run(s, 1, False)
    assert s.writes == 4, "the fourth write fell on the last tick: nothing new to write when it lifted"

    # Cueing up in the middle of a song: the time so far is written at once, and time lifted is not counted.
    run(s, 90, True)
    run(s, 30, False)
    assert s.to_dict()["down_s"] == 1290 and s.writes == 5
    run(s, 3600, False)
    assert s.writes == 5, "at rest it never writes"

    # The power switch cuts the Pico in the middle of a side: what was written last is what it starts from.
    run(s, 7 * 60, True)                    # one write at five minutes, two minutes not written yet
    assert s.writes == 6 and s.to_dict()["down_s"] == 1290 + 420
    after = Stylus(path)
    assert after.to_dict() == {"down_s": 1290 + 300, "total_s": 1290 + 300}, after.to_dict()
    assert not os.path.exists(path + ".new")

    # A new stylus: its hours go to zero, the odometer keeps going.
    after.set(0)
    run(after, 600, True)
    run(after, 1, False)
    assert after.to_dict() == {"down_s": 600, "total_s": 1590 + 600}
    # A used stylus that came with 110.5 hours.
    after.set("110.5")
    assert after.to_dict() == {"down_s": 397800, "total_s": 2190}
    assert Stylus(path).to_dict() == after.to_dict(), "set() writes at once"

    # What is not a sensible number is refused and changes nothing.
    for bad in ("abc", "", "-1", "nan", "inf", str(stylus.MAX_HOURS + 1)):
        try:
            after.set(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("accepted %r" % bad)
    assert after.to_dict()["down_s"] == 397800

    # A file cut short or holding nonsense counts as a first start, and the next write repairs it.
    for junk in ('{"down_ms": 12', '{"down_ms": "x", "total_ms": 3}', "[]", ""):
        with open(path, "w") as f:
            f.write(junk)
        broken = Stylus(path)
        assert broken.to_dict() == {"down_s": 0, "total_s": 0}, junk
    run(broken, 2, True)
    run(broken, 1, False)
    with open(path) as f:
        assert json.load(f) == {"down_ms": 2000, "total_ms": 2000}

print("all good")
