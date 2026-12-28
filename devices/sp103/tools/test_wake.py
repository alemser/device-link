#!/usr/bin/env python3
"""Tests the amp turning itself on for a linked device that started playing (firmware/wake.py) on the computer, with
a fake amp, fake sources and a clock that jumps.

    python3 tools/test_wake.py
"""

import asyncio
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import names    # noqa: E402
from wake import Wake, linked   # noqa: E402

CD = {"name": "CDS300-D85E", "ip": "192.168.178.116", "event": "playing", "seq": 1}
TAPE = {"name": "KX393-D7A2", "ip": "192.168.178.118", "event": "playing", "seq": 1}
LINKS = {"cd": "CDS300-D85E", "tape_aux": "KX393-D7A2"}


class Clock:
    def __init__(self):
        self.ms = 0

    def now(self):
        return self.ms

    async def sleep(self, ms):
        self.ms += ms
        await asyncio.sleep(0)


class FakeAmp:
    """The SP103: the power key toggles it, a select key puts it on that input; `deaf` keys are missed first."""

    def __init__(self, power="standby", input_id="dab", turns_on=True, deaf=0, busy=0):
        self._power = power
        self._input = input_id
        self.turns_on = turns_on
        self.deaf = deaf
        self.busy = busy
        self.did = []

    def power(self):
        return self._power

    def input_id(self):
        return self._input

    async def key(self, name):
        if self.busy:
            self.busy -= 1
            return False
        self.did.append(name)
        if name == "power_toggle":
            if self.turns_on:
                self._power = "on" if self._power == "standby" else "standby"
        elif self.deaf:
            self.deaf -= 1
        elif self._power == "on":
            self._input = name[len("select_"):]
        return True


def config(power=True, input=True, links=LINKS):
    return names.validate({"links": links, "on_play": {"power": power, "input": input}})


class Sources:
    """The other bridges: what the amp asked of each, in order."""

    def __init__(self, dead=()):
        self.dead = set(dead)
        self.asked = []

    async def request(self, ip, method, path, timeout_ms):
        await asyncio.sleep(0)
        self.asked.append((ip, path))
        if ip in self.dead:
            raise OSError("timeout")
        return 200, {}


def make(cfg=None, dead=(), **amp):
    clock = Clock()
    fake = FakeAmp(**amp)
    sources = Sources(dead)
    cfg = cfg or config()
    w = Wake(lambda: cfg, fake, sources.request, lambda: "SP103-D4FE", now=clock.now, sleep=clock.sleep)
    return w, fake, sources, clock


async def settle(w, limit=3000):
    for _ in range(limit):
        if w.task is None:
            return
        await asyncio.sleep(0)
    raise AssertionError("the wake never ended")


HOLD = "/control?target=hold&on=1&by=SP103-D4FE"
GO = "/control?target=hold&on=0&by=SP103-D4FE"
CD_IP, TAPE_IP = "192.168.178.116", "192.168.178.118"


def test_linked():
    assert linked(LINKS, "CDS300-D85E") == "cd"
    assert linked(LINKS, "SL3-0001") is None


async def test_standby_wakes_holds_selects_and_lets_go():
    w, amp, sources, clock = make()
    w.heard(CD, CD_IP)
    await settle(w)
    assert sources.asked == [(CD_IP, HOLD), (CD_IP, GO)], sources.asked
    assert amp.did == ["power_toggle", "select_cd"], amp.did
    assert amp.power() == "on" and amp.input_id() == "cd"
    assert clock.ms < 10000, "this amp has no warm-up: the hold lasts seconds (%d ms)" % clock.ms
    assert w.held == {}


async def test_already_on_its_input_sends_no_select():
    w, amp, _, _ = make(input_id="cd")
    w.heard(CD, CD_IP)
    await settle(w)
    assert amp.did == ["power_toggle"], amp.did


async def test_a_select_the_amp_missed_is_sent_again():
    w, amp, sources, _ = make(deaf=1)
    w.heard(CD, CD_IP)
    await settle(w)
    assert amp.did == ["power_toggle", "select_cd", "select_cd"], amp.did
    assert amp.input_id() == "cd" and sources.asked[-1] == (CD_IP, GO)


async def test_a_busy_control_is_tried_again():
    w, amp, _, _ = make(busy=2)
    w.heard(CD, CD_IP)
    await settle(w)
    assert amp.did == ["power_toggle", "select_cd"] and amp.power() == "on"


async def test_an_amp_that_is_on_is_left_alone():
    w, amp, sources, _ = make(power="on")
    w.heard(CD, CD_IP)
    assert w.task is None and amp.did == [] and sources.asked == []


async def test_power_not_known_is_left_alone():
    w, amp, sources, _ = make(power=None)       # the Pico restarted with the amp in standby: the key is a toggle
    w.heard(CD, CD_IP)
    assert w.task is None and amp.did == [] and sources.asked == []


async def test_the_owners_switches():
    w, amp, sources, _ = make(cfg=config(power=False))
    w.heard(CD, CD_IP)
    assert w.task is None and amp.did == [] and sources.asked == []
    w, amp, _, _ = make(cfg=config(input=False))
    w.heard(CD, CD_IP)
    await settle(w)
    assert amp.did == ["power_toggle"] and amp.input_id() == "dab", "on, and left on the input it was on"


async def test_only_linked_devices_and_only_playing():
    w, amp, sources, _ = make()
    w.heard({"name": "SL3-0001", "event": "playing"}, "192.168.178.120")
    for event in ("stopped", "skip"):
        w.heard(dict(CD, event=event), CD_IP)
    assert w.task is None and amp.did == [] and sources.asked == []


async def test_an_amp_that_never_comes_on_lets_the_source_go():
    w, amp, sources, _ = make(turns_on=False)
    w.heard(CD, CD_IP)
    await settle(w)
    assert amp.did == ["power_toggle"] and sources.asked == [(CD_IP, HOLD), (CD_IP, GO)]


async def test_a_source_that_does_not_answer_still_gets_the_amp():
    w, amp, sources, _ = make(dead=[CD_IP])
    w.heard(CD, CD_IP)
    await settle(w)
    assert amp.power() == "on" and amp.input_id() == "cd"


async def test_a_second_source_waits_too_and_takes_the_input():
    w, amp, sources, _ = make()
    w.heard(CD, CD_IP)
    w.heard(TAPE, TAPE_IP)
    w.heard(TAPE, TAPE_IP)                      # heard again: held once
    await settle(w)
    assert sources.asked.count((TAPE_IP, HOLD)) == 1 and (TAPE_IP, GO) in sources.asked and (CD_IP, GO) in sources.asked
    assert amp.did == ["power_toggle", "select_tape_aux"], amp.did


async def test_a_wake_can_run_again():
    w, amp, sources, _ = make()
    w.heard(CD, CD_IP)
    await settle(w)
    amp._power, amp._input = "standby", "dab"
    w.heard(dict(CD, seq=2), CD_IP)
    await settle(w)
    assert amp.did == ["power_toggle", "select_cd"] * 2


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for name, test in tests:
        if asyncio.iscoroutinefunction(test):
            asyncio.run(test())
        else:
            test()
    print("ok: %d tests" % len(tests))


main()
