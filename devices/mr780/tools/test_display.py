#!/usr/bin/env python3
"""Tests display.py's reader on the computer: a line frame the same as its line's last is only counted (screen.frames,
on_line_again), never decoded again; a changed one, and any other frame, goes through as before.

    python3 tools/test_display.py
"""

import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))
sys.modules["clocked_bus"] = types.SimpleNamespace(Framer=object, Sniffer=object, MARKER=0xFFFFFFFF)

import display  # noqa: E402
import screen   # noqa: E402


def line(cmd, text):
    return bytearray([cmd, 0] + [ord(c) for c in reversed(text.ljust(16))])


class Feeder:
    """Stands in for the framer: each 'word' is already a frame."""

    def feed(self, frame):
        return frame


d = display.Display.__new__(display.Display)
d.screen, d.framer, d.on_change = screen.Screen(), Feeder(), None
d.on_frame = d.on_line_again = None
d.last = {}
handed, again = [], [0]
d.on_frame = lambda f: handed.append(bytes(f))
d.on_line_again = lambda: again.__setitem__(0, again[0] + 1)

decoded = [0]
real = screen.line_of


def counting(frame):
    decoded[0] += 1
    return real(frame)


screen.line_of = counting

assert d._feed(line(0x90, "  CD"), 0) is True
assert d._feed(line(0x10, " -30dB"), 0) is True
n = decoded[0]
for _ in range(50):                                     # two seconds of the same screen
    assert d._feed(line(0x90, "  CD"), 0) is False
    assert d._feed(line(0x10, " -30dB"), 0) is False
assert decoded[0] == n, "repeats are not decoded"
assert again[0] == 100 and len(handed) == 2 and d.screen.frames == 102
assert d._feed(line(0x10, " -29dB"), 0) is True and d.screen.lines[1] == " -29dB".ljust(16)
assert len(handed) == 3
dim = bytearray([0x50, 0x20])
d._feed(dim, 0)
d._feed(dim, 0)
assert handed[-2:] == [bytes(dim)] * 2, "other frames always handed on"
assert d._feed(line(0x90, "  CD"), 0) is False and again[0] == 101       # line 1 unchanged all along

p = open(os.path.join(HERE, "..", "firmware", "ponte.py")).read()
assert "state.display.on_line_again = g.on_line_again" in p
print("all good")
