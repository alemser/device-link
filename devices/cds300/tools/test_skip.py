#!/usr/bin/env python3
"""Tests what counts as a skip on the CD-S300 (firmware/skip.py), through the display's own reader (vfd.Player): on
texts made up in the form captured and mapped on the device (docs/protocol.md), and on a capture of the player itself.

    python3 tools/test_skip.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import vfd      # noqa: E402
from skip import Skips  # noqa: E402

PLAYING, PAUSED, STOPPED = [vfd.ICON_PLAY, vfd.ICON_DISC], [vfd.ICON_PAUSE, vfd.ICON_DISC], [vfd.ICON_DISC]
TOTALS = " 12   61:37 "


class Bench:
    def __init__(self):
        self.player = vfd.Player()
        self.skips = Skips(lambda a, b: a - b)
        self.now = 0

    def shows(self, track, elapsed_s, lit=PLAYING, after_ms=1000):
        return self.reads("%3d   %2d:%02d " % (track, elapsed_s // 60, elapsed_s % 60), lit, after_ms)

    def reads(self, text, lit=PLAYING, after_ms=1000):
        """The display's next text; True when a skip is told."""
        self.now += after_ms
        self.player.update(text, lit)
        return self.skips.seen(self.player, self.now)

    def key(self, name, after_ms=1000, asked=True):
        self.now += after_ms
        return self.skips.key(name, self.player.state["transport"], self.now, asked)


def at(track, elapsed_s, lit=PLAYING):
    b = Bench()
    assert not b.shows(track, elapsed_s, lit)
    return b


# A disc played through, from the totals to the totals again: every track ends by itself.
b = Bench()
told = [b.reads(TOTALS, STOPPED), b.reads(TOTALS)]
for track in range(1, 13):
    told += [b.shows(track, s) for s in range(0, 185)]
assert not any(told + [b.reads(TOTALS, STOPPED), b.reads(TOTALS), b.shows(1, 0)])

# From the panel or the remote: what playing on can't give.
assert at(5, 80).shows(4, 0), "an earlier track"
assert at(5, 80).shows(8, 0), "over several"
assert at(5, 80).shows(5, 0), "the start of the same one"
assert not at(5, 80).shows(5, 60), "a search back inside the track"
# To the next one it looks the same as the track ending: not known, and not told.
assert not at(5, 80).shows(6, 0)
# Paused, no track ends by itself.
assert at(5, 80, PAUSED).shows(6, 0, PAUSED)
assert not at(5, 80).shows(5, 80, PAUSED) and not at(5, 80, PAUSED).shows(5, 80)
assert not at(5, 80).shows(6, 0, PAUSED), "paused just as the track changed"
# The disc's totals, shown for a moment, are no place on it.
b = Bench()
b.reads(TOTALS, STOPPED)
assert not b.shows(5, 80) and not b.reads(TOTALS) and b.shows(3, 0)
# Stopped, or another disc: nothing to leave.
b = at(5, 80)
assert not b.reads(TOTALS, STOPPED) and not b.shows(2, 0, STOPPED) and not b.shows(2, 0)

# A mode's icon is lit (repeat, shuffle, the time remaining; docs/protocol.md): a jump may be the player's own.
MODE = PLAYING + ["13.2.0"]
assert not at(5, 80, MODE).shows(2, 0, MODE) and not at(5, 80, MODE).shows(5, 0, MODE)
b = at(5, 80, MODE)
assert not b.shows(2, 0) and b.shows(1, 0), "told again once the icon is off"

# Through the bridge: told as the key goes out, and what the display then shows is the same skip.
for key, track in (("next", 6), ("next", 9), ("previous", 4), ("previous", 5), ("digit_2", 2)):
    b = at(5, 80)
    assert b.key(key) and not b.shows(track, 0, after_ms=1500), (key, track)
    assert not b.shows(track, 1) and not b.shows(track, 2) and b.shows(1, 0), (key, track)
b = at(5, 80, MODE)
assert b.key("next"), "the person asked, whatever the mode"
b = at(5, 80)
assert b.key("next") and b.key("next", after_ms=300), "two presses, two skips"
b = at(5, 80)
assert b.key("digit_1") and not b.key("digit_2", after_ms=300), "track 12: one skip"
# The end of a hold (hold.py): the bridge itself keys the same track in again, then play. Nobody skipped.
for track in (5, 12):
    b = at(track, 2, PAUSED)
    for digit in str(track):
        assert not b.key("digit_" + digit, after_ms=150, asked=False), track
    b.key("play", after_ms=150, asked=False)
    assert not b.shows(track, 0, PAUSED, after_ms=400) and not b.shows(track, 0) and not b.shows(track, 1), track
    assert b.key("digit_3", after_ms=300), "the person's own number, right after"
    assert at(track, 2, PAUSED).shows(track, 0, PAUSED), "the same from the panel is one"
# Long after a key, when the clock's difference has turned over (6 days, firmware-base/README.md), it explains nothing.
b = at(5, 80)
b.key("next")
b.shows(6, 0)
b.skips.since = lambda a, b: -1000
assert b.shows(3, 0)
# Not a skip: the other keys, and any key with nothing playing.
for key in ("play", "pause", "stop", "rewind", "fast_forward", "repeat", "shuffle", "eject", "enter"):
    assert not at(5, 80).key(key), key
b = Bench()
b.reads(TOTALS, STOPPED)
assert not b.key("next") and not b.key("digit_3")
assert not Bench().key("next"), "the display can't be read: nothing says it plays"


# As the player really showed it (captures/2026-12-28-skips.json): the modes, a track that ends by itself, every skip, and
# a hold on a track of one digit and of two.
def replay(asked):
    """The capture through the reader, its keys asked for through the bridge or, with asked False, from the remote (the
    display alone). What was told, each with the last key or hold before it and the track showing."""
    b, told, last = Bench(), [], None
    for row in LOG:
        b.now = row[0]
        if row[1] == "shows":
            b.player.update(row[2], _lit(row[3]))
            if b.skips.seen(b.player, b.now):
                told.append((last, b.player.state["track"]))
            continue
        last = row[1]
        keys = [last[4:]] if last.startswith("key ") else []
        if last == "hold on=0":
            keys = ["digit_" + c for c in str(b.player.state["track"])] + ["play"]     # ponte.py, hold_resume
        for key in keys:
            by_person = last.startswith("key ")
            if (asked or not by_person) and b.skips.key(key, b.player.state["transport"], b.now, by_person):
                told.append((last, b.player.state["track"]))
    return told


def _lit(icons):
    screen = vfd.Screen()
    screen.ram[12], screen.ram[13] = 0, 1
    screen.custom = {0: bytes.fromhex(icons)[:5], 1: bytes.fromhex(icons)[5:]}
    return screen.lit()


with open(os.path.join(HERE, "..", "captures", "2026-12-28-skips.json")) as f:
    LOG = json.load(f)["log"]
through = replay(asked=True)
assert through == [("key next", 2), ("key previous", 3), ("key digit_1", 3), ("key digit_5", 12), ("key next", 5),
                   ("key digit_5", 6), ("key digit_1", 5)], through
# From the remote, all but the next that looks like the track ending. Two digits show two tracks: told twice.
remote = replay(asked=False)
assert remote == [("key previous", 3), ("key digit_1", 1), ("key digit_2", 12), ("key digit_5", 5), ("key next", 6),
                  ("key digit_5", 5), ("key digit_1", 1), ("key digit_2", 12)], remote
print("all good")
