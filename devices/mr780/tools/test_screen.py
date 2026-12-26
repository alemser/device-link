#!/usr/bin/env python3
"""Replays the amp's real captures (captures/*-2026-11-23.*) through the framer and firmware/screen.py.

    python3 tools/test_screen.py

The captures are raw samples of A, B and C. sniffer_words() turns them into what clocked_bus.py's PIO hands over: MARKER
when A (chip select) falls, then one word per byte taken on B's rising edges, LSB first, a byte cut short by A rising
dropped.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import capture   # noqa: E402
import device    # noqa: E402
import screen    # noqa: E402
from clocked_bus import MARKER, Framer   # noqa: E402

CAPTURES = os.path.join(HERE, "..", "captures")


def sniffer_words(name, day="2026-11-23", cs=0, data=2):
    """`cs` and `data`: which of A, B, C (0-2) carries the chip select and the data. The seven wires of 2026-11-23
    had them on A and C; the interposer has them the other way round (docs/protocol.md, The lines)."""
    with open(os.path.join(CAPTURES, "%s-%s.json" % (name, day))) as f:
        info = json.load(f)
    with open(os.path.join(CAPTURES, "%s-%s.bin" % (name, day)), "rb") as f:
        samples = capture.parse(f.read(), info["samples"])
    out, bits, prev = [], None, samples[0]
    for s in samples[1:]:
        a, b, c = s >> cs & 1, s >> 1 & 1, s >> data & 1
        if prev >> cs & 1 and not a:            # A falls: a frame begins
            out.append(MARKER)
            bits = []
        elif a:
            bits = None                         # A high: no frame (a partial byte is dropped)
        elif bits is not None and b and not prev >> 1 & 1:
            bits.append(c)                      # B rises: C holds the bit
            if len(bits) == 8:
                out.append(sum(v << i for i, v in enumerate(bits)) << 24)
                bits = []
        prev = s
    return out


def replay(name, scr=None, **where):
    """The screen after a capture, and whether the capture changed it."""
    scr = scr or screen.Screen()
    framer = Framer(screen.FRAME_BYTES)       # as display.py builds it
    changed = False
    for w in sniffer_words(name, **where):
        frame = framer.feed(w)
        if frame is not None:
            changed |= scr.apply(frame)
    return scr, changed


def check(name, lines, **want):
    scr, _ = replay(name)
    assert scr.lines == lines, (name, scr.lines)
    for k, v in want.items():
        assert getattr(scr, k) == v, (name, k, getattr(scr, k), v)
    return scr


BLANK = screen.BLANK
check("on-idle", ["    USB AUDIO   ", BLANK], input_id="usb_audio", volume_db=None, muted=None, warmup_s=None)
check("on-idle-131ms", ["    USB AUDIO   ", BLANK], input_id="usb_audio")
check("volume-up-36db", ["    USB AUDIO   ", "   Volume  -36dB"], volume_db=-36.0)
check("volume-down-37db", ["    USB AUDIO   ", "   Volume  -37dB"], volume_db=-37.0)
check("mute-on", ["    USB AUDIO   ", "    Mute On     "], muted=True)
check("mute-off", ["    USB AUDIO   ", "    Mute Off    "], muted=False)
check("selector-open-usb", ["<   USB AUDIO  >", BLANK], input_id="usb_audio")
check("opt1-no-signal", ["  DIGITAL OPT1  ", "    No Signal   "], input_id="opt1")
check("standby-entering", ["    STANDBY     ", BLANK], input_id=None)
check("warm-up-19", [" MAGNAT  MR780  ", "  WARM UP  19   "], warmup_s=19, input_id=None)

# Through the interposer (2026-12-14) the data is on A and the chip select on C, as display.py tells the sniffer.
scr, _ = replay("on-tape-interposer", day="2026-12-14", cs=2, data=0)
assert scr.lines == ["      TAPE      ", BLANK] and scr.input_id == "tape", scr.lines
scr, _ = replay("line4-low-volume-up", day="2026-12-14", cs=2, data=0)
assert scr.lines == ["      TAPE      ", BLANK], scr.lines
assert not replay("on-tape-interposer", day="2026-12-14")[0].seen, "the old order reads nothing from it"

# The scroll starts mid-frame: the first, partial frame is not a line; the scrolled text is kept as shown.
scr, _ = replay("usb-sample-rate-scroll")
assert scr.lines[0] == "    USB AUDIO   " and "Rate Not" in scr.lines[1] and scr.input_id == "usb_audio", scr.lines

# Standby after 15 s and the tuner's pause: no frames at all, so nothing changes and nothing is seen.
for quiet in ("standby-15s", "fm-no-transfers"):
    scr, changed = replay(quiet)
    assert not changed and not scr.seen and scr.lines == [BLANK, BLANK], quiet

def line_frame(line, text):
    """The frame the amp sends to write text on line (0 or 1): screen.LINE_COMMANDS, 0x00, right to left."""
    cmd = next(c for c, n in screen.LINE_COMMANDS.items() if n == line)
    return bytearray([cmd, 0]) + bytes(reversed(text.ljust(screen.COLUMNS).encode()))


# A DAB station keeps the input; FM's frequency names FM; the warm-up ends when line 2 moves on.
scr, _ = replay("opt1-no-signal")
for line, text in ((0, "DAB/DAB+"), (0, "Onic 80s"), (1, "   No Service   ")):
    scr.apply(line_frame(line, text))
assert scr.input_id == "dab" and scr.lines[0] == "Onic 80s        ", scr.lines

# DIRECT, as the panel button showed it on the amp (2026-11-23): off, then on.
assert scr.direct is None
scr.apply(line_frame(1, "   Direct off   "))
assert scr.direct is False and scr.muted is None
scr.apply(line_frame(1, "   Direct on    "))
assert scr.direct is True

# Mute, as line 2 showed it on FM on 2026-12-25: 2.9 s after Mute Off the amp put its old Mute On back for 57 ms, then
# the station's name. The amp was playing, and the bridge went on saying muted.
def muted_after(*texts):
    scr = screen.Screen()
    for text in texts:
        scr.apply(line_frame(1, text))
    return scr.muted


MUTE_ON, MUTE_OFF, STATION, VOLUME = "    Mute On     ", "    Mute Off    ", "  XMAS          ", "   Volume  -49dB"
assert muted_after(STATION, MUTE_ON, MUTE_OFF, MUTE_ON, STATION) is False
for texts, want in (((MUTE_ON,), True), ((MUTE_ON, BLANK), False), ((STATION,), None),
                    ((MUTE_ON, VOLUME), True), ((MUTE_ON, VOLUME, MUTE_ON), True), ((MUTE_ON, VOLUME, BLANK), False),
                    ((MUTE_ON, "   Direct on    "), True), ((MUTE_ON, "    PHONES      "), True)):
    assert muted_after(*texts) is want, (texts, want)

# DIM, one press at a time from the lowest, as the amp sent it (2026-11-23): medium, high, low. It shows in
# GET /display only: not a change of the text.
assert scr.debug()["brightness"] is None
for level, want in ((0x70, "medium"), (0xFF, "high"), (0x20, "low")):
    assert not scr.apply(bytearray([screen.BRIGHTNESS_COMMAND, level])) and scr.debug()["brightness"] == want
assert scr.debug()["other"] == {}, "a brightness frame is read, not kept as unknown"

# A frame that isn't a line write or a known command is kept for GET /display, OTHER_KEPT kinds at most.
scr.apply(bytearray([0x44]))
scr.apply(bytearray([0x44]))
for i in range(screen.OTHER_KEPT + 3):
    scr.apply(bytearray([0x50, i]))
d = scr.debug()
assert d["other"]["44"] == 2 and len(d["other"]) == screen.OTHER_KEPT and d["lines"] == scr.lines, d
assert screen.input_shown("FM    100.75MHz ") == "fm"
assert screen.warm_up_shown("    Mute Off    ") is None and screen.volume_shown("Volume  MIN dB") is None

# The same frame again is no change (the amp resends every ~26 ms); a frame that isn't a line write is ignored.
scr, _ = replay("on-idle")
assert not replay("on-idle", scr)[1]
assert screen.line_of(bytearray([0x90, 1] + [32] * 16)) is None
assert screen.line_of(bytearray([0x44, 0] + [32] * 16)) is None
assert screen.line_of(bytearray([0x90, 0] + [32] * 15)) is None

# Every input in the cycle has a name on the display.
assert set(screen.SHOWN.values()) == {i for i, _ in device.INPUTS}
print("all good")
