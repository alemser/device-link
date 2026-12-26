#!/usr/bin/env python3
"""Tests the input select (firmware/inputs.py) on the computer, with a fake IR line and a fake clock.

    python3 tools/test_inputs.py
"""

import asyncio
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import inputs   # noqa: E402

IDS = inputs.IDS
assert IDS[:4] == ("usb_audio", "bluetooth", "phono", "cd") and len(IDS) == 15

# plan(): the shorter way round, forward on a tie (15 is odd: no ties), wrapping both ways.
assert inputs.plan("cd", "cd") == (None, 0)
assert inputs.plan("phono", "cd") == ("next_input", 1)
assert inputs.plan("cd", "phono") == ("prev_input", 1)
assert inputs.plan("usb_audio", "coax2") == ("prev_input", 1)          # wraps backwards
assert inputs.plan("coax2", "usb_audio") == ("next_input", 1)          # wraps forwards
assert inputs.plan("usb_audio", "line_in") == ("prev_input", 7)         # line_in is 8 forward, 7 back

# after_raw(): an arming press doesn't move; a step within the open window does; 2-5 s is unknown.
assert inputs.after_raw("cd", "next_input", None, False) == "cd"
assert inputs.after_raw("cd", "next_input", 6000, False) == "cd"
assert inputs.after_raw("cd", "next_input", 1500, True) == "dvd"
assert inputs.after_raw("cd", "next_input", 800, True) == "cd"         # ignored right after arming
assert inputs.after_raw("cd", "prev_input", 600, False) == "phono"
assert inputs.after_raw("cd", "next_input", 3000, False) is None
assert inputs.after_raw(None, "next_input", 600, False) is None


class Clock:
    def __init__(self):
        self.t = 100_000

    def now(self):
        return self.t

    async def sleep(self, ms):
        self.t += int(ms)


class FakeRemote:
    def __init__(self, clock):
        self.clock = clock
        self.sent = []                  # (time, key)

    def sending(self):
        return False

    def send(self, key):
        self.sent.append((self.clock.t, key))


def run(coro):
    return asyncio.run(coro)


with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "input.json")
    clock = Clock()
    remote = FakeRemote(clock)
    changes = []
    sel = inputs.Selector(remote, lambda: changes.append(sel.current), path=path, now=clock.now, sleep=clock.sleep)
    assert sel.current is None and sel.name() is None

    # First choice with nothing tracked: only learns where the amp is; no IR.
    assert run(sel.select("phono")) is None
    assert sel.current == "phono" and remote.sent == [] and changes == ["phono"]

    # phono -> coax1: shorter backwards (phono is 2, coax1 is 13: back 4, forward 11). Arm, settle, 4 steps 600 ms
    # apart.
    t0 = clock.t
    assert run(sel.select("coax1")) is None
    keys = [k for _, k in remote.sent]
    times = [t - t0 for t, _ in remote.sent]
    assert keys == ["prev_input"] * 5, keys
    assert times == [0, 1500, 2100, 2700, 3300], times
    assert sel.current == "coax1" and changes[-1] == "coax1"

    # Right after (selector still open): no arming press, first step STEP_MS after the last press.
    remote.sent.clear()
    t0 = clock.t
    assert run(sel.select("coax2")) is None
    assert [(t - t0, k) for t, k in remote.sent] == [(600, "next_input")], remote.sent
    assert sel.current == "coax2"

    # 3 s later (maybe open, maybe closed): waits until surely closed, then arms.
    remote.sent.clear()
    clock.t += 3000
    t0 = clock.t
    assert run(sel.select("usb_audio")) is None          # coax2 -> usb_audio: forward 1, wraps
    assert [(t - t0, k) for t, k in remote.sent] == [(2000, "next_input"), (3500, "next_input")], remote.sent

    # Already there: nothing sent.
    remote.sent.clear()
    assert run(sel.select("usb_audio")) is None and remote.sent == []
    assert run(sel.select("nope")) == "unknown input"

    # A raw next_input long after: only arms (no move); one within the window: moves.
    clock.t += 10_000
    sel.raw("next_input")
    assert sel.current == "usb_audio"
    clock.t += 1500
    sel.raw("next_input")
    assert sel.current == "bluetooth"

    # Remembered across restarts.
    again = inputs.Selector(remote, lambda: None, path=path, now=clock.now, sleep=clock.sleep)
    assert again.current == "bluetooth"

    # 2026-11-23: stepping through the inputs, the amp stopped at OPT 1 while the presses said usb_audio. Once the
    # display names the input, it is the input: a select's guess and raw presses no longer move it.
    sel.seen("opt1")
    assert sel.current == "opt1" and sel.read
    clock.t += 10_000
    remote.sent.clear()
    assert run(sel.select("usb_audio")) == "the amp stayed on OPT 1"
    assert [k for _, k in remote.sent[:5]] == ["next_input"] * 5, remote.sent  # opt1 -> usb_audio: arming + 4 steps
    assert sel.current == "opt1", "the display, not the guess, says where the amp landed"
    sel.seen("usb_audio")
    assert sel.current == "usb_audio"
    clock.t += 1500
    sel.raw("next_input")
    assert sel.current == "usb_audio", "a raw press waits for the display"
    sel.seen("nope")
    assert sel.current == "usb_audio", "an id outside the cycle is ignored"

with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "input.json")
    # input.json holding valid JSON of the wrong shape is a missing file: raised, it stopped the bridge at import
    for bad in ("[]", "null", "7", '"cd"', '{"input": ["cd"]}', '{"input": 3}', "{"):
        with open(path, "w") as f:
            f.write(bad)
        assert inputs.Selector(FakeRemote(Clock()), lambda: None, path=path).current is None, bad

    # A press 6.2 to 12.4 days old: ticks_diff comes out negative, and select() waited days with busy held, every
    # remote key answering "busy". It counts as no press at all: an arming press, and the steps.
    clock = Clock()
    remote = FakeRemote(clock)
    sel = inputs.Selector(remote, lambda: None, path=path, now=clock.now, sleep=clock.sleep)
    sel.seen("cd")
    assert run(sel.select("dvd")) and remote.sent
    sel.seen("dvd")
    del remote.sent[:]
    clock.t -= 469_000_000              # what ticks_diff makes of 7 days
    t0 = clock.t
    assert run(sel.select("cd")) and not sel.busy
    assert clock.t - t0 < 15_000, "no wait of days"
    assert remote.sent[1][0] - remote.sent[0][0] == inputs.ARM_SETTLE_MS, "the arming press, then the step"
    # and one the seconds clock says is old, whatever ticks_diff makes of it
    sel.last_ms, sel.last_s = clock.t - 100, inputs._secs() - inputs.LONG_AGO_S - 1
    assert sel._since() is None and sel.last_ms is None
    sel.last_ms, sel.last_s = clock.t - 100, inputs._secs()
    assert sel._since() == 100


# Measured 2026-12-24: a press 626 ms after the arming one moved the selector.
OPENING_MS = 600


class FakeAmp(FakeRemote):
    """The amp's selector as the display shows it: a press opens it when closed, is ignored right after that, else
    steps. The presses numbered in `lost` (from 0) never reach it."""

    def __init__(self, clock, at, lost=()):
        super().__init__(clock)
        self.at, self.lost = at, set(lost)
        self.last = self.opened = None

    def send(self, key):
        n, t = len(self.sent), self.clock.t
        super().send(key)
        if n in self.lost:
            return
        if self.last is None or t - self.last >= inputs.CLOSED_MS:
            self.opened = t
        elif t - self.opened >= OPENING_MS:
            self.at = IDS[(IDS.index(self.at) + (1 if key == "next_input" else -1)) % len(IDS)]
        self.last = t
        self.sel.seen(self.at)


def amp_at(d, at, lost=()):
    clock = Clock()
    amp = FakeAmp(clock, at, lost)
    amp.sel = inputs.Selector(amp, lambda: None, path=os.path.join(d, "amp.json"), now=clock.now, sleep=clock.sleep)
    amp.sel.seen(at)
    return amp


# The amp misses presses while another remote is in use. Recorded on 2026-12-24 (docs/measurements.md): 6 of 24.
with tempfile.TemporaryDirectory() as d:
    for start, target, lost in (("usb_audio", "aux1", {0}),         # 19:52:57, it stopped at DVD
                                ("dvd", "aux1", {0}),               # 19:53:22, it stayed at DVD
                                ("tape", "cd", {4}),                # 19:54:08, it stopped at DVD
                                ("cd", "phono", {0, 1}),            # 19:54:23, it stayed at CD
                                ("cd", "phono", {0})):              # 19:54:30, the same again
        amp = amp_at(d, start, lost)
        t0 = amp.clock.t
        assert run(amp.sel.select(target)) is None and amp.at == target, (start, target, amp.at)
        assert amp.clock.t - t0 < 15_000, "the app waits 15 s for the answer"

    # Nothing missed: no press more than the arming one and the steps.
    amp = amp_at(d, "cd")
    assert run(amp.sel.select("phono")) is None and len(amp.sent) == 2 and amp.at == "phono"

    # An amp that takes nothing: said, naming where it is, inside the time the app waits, and the next key can go out.
    amp = amp_at(d, "cd", range(1000))
    t0 = amp.clock.t
    assert run(amp.sel.select("line_in")) == "the amp stayed on CD"
    assert amp.clock.t - t0 < 15_000 and not amp.sel.busy

print("all good")
