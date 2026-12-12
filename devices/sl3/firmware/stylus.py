"""The stylus's hours: how long the stylus has been down on a record, counted by the turntable itself.

groove-catalog works a stylus's wear out from the records the Oceano recognises (its docs/stylus-policy.md): an
estimate. The bridge reads the turntable's own "playing" line (docs/plan.md, "The wiring"): low exactly while the
stylus is on the record. So it can count the real time, with or without the Oceano.

Two counts, in /state as `stylus`:

    down_s      seconds on the stylus that is fitted now. The owner sets it: 0 for a new stylus, or the hours a
                used one came with (set(), POST /stylus?hours=N).
    total_s     seconds since the bridge was installed, never set back: an odometer. Whoever keeps a stylus's
                history elsewhere (groove-catalog) takes the difference between two readings as exact wear, whatever
                was set here in between.

Kept in stylus.json, which updates over Wi-Fi leave alone (ota.py carries .py files only). The SL-3's power switch
cuts the Pico without warning, so the file is written when the stylus lifts (the end of a side, cueing up) and every
SAVE_EVERY_MS while it is down: a power cut loses that much at most. That is about a dozen small writes for an
evening of records.

Not wired into ponte.py yet: nothing reads the "playing" line until its wire is in (docs/plan.md, step 6). update()
is to be called every TICK_MS by the state reader. Runs the same in MicroPython (Pico) and CPython
(tools/test_stylus.py).
"""

import json
import os

FILE = "stylus.json"
TICK_MS = 500
SAVE_EVERY_MS = 5 * 60 * 1000       # chosen: the most a power cut can lose, against a write every five minutes of play
MAX_HOURS = 100000                  # set() refuses more: a typing slip, not a stylus


def _load(path):
    """(down_ms, total_ms) from the file; zeros when it is missing or unreadable (a first start, a cut mid-write)."""
    try:
        with open(path) as f:
            d = json.load(f)
        return max(0, int(d["down_ms"])), max(0, int(d["total_ms"]))
    except (OSError, ValueError, KeyError, TypeError):
        return 0, 0


def _save(path, down_ms, total_ms):
    """Written beside the file and renamed over it: a power cut leaves the old file or the new one, never half."""
    tmp = path + ".new"
    with open(tmp, "w") as f:
        json.dump({"down_ms": down_ms, "total_ms": total_ms}, f)
    os.rename(tmp, path)


class Stylus:
    def __init__(self, path=FILE):
        self.path = path
        self.down_ms, self.total_ms = _load(path)
        self._unsaved = 0           # ms counted since the last write
        self._was_down = False
        self.writes = 0             # for the tests and a /lines page: how often the file was written

    def update(self, playing):
        """One tick of the state reader: `playing` is the "playing" line's meaning (True: the stylus is down)."""
        if playing:
            self.down_ms += TICK_MS
            self.total_ms += TICK_MS
            self._unsaved += TICK_MS
        lifted = self._was_down and not playing
        self._was_down = bool(playing)
        if self._unsaved and (lifted or self._unsaved >= SAVE_EVERY_MS):
            self.save()

    def save(self):
        _save(self.path, self.down_ms, self.total_ms)
        self._unsaved = 0
        self.writes += 1

    def set(self, hours):
        """The hours on the stylus fitted now: 0 for a new one. Raises ValueError for what is not a sensible number."""
        hours = float(hours)                # ValueError for text
        if not 0 <= hours <= MAX_HOURS:     # False for nan too
            raise ValueError("hours must be between 0 and %d" % MAX_HOURS)
        self.down_ms = int(hours * 3600000)
        self.save()

    def to_dict(self):
        return {"down_s": self.down_ms // 1000, "total_s": self.total_ms // 1000}
