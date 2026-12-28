#!/usr/bin/env python3
"""Tests the amp turning itself on for a linked device that started playing (firmware/wake.py) and the base's HTTP
answer parsing (firmware/client.py) on the computer, with a fake amp, fake sources and a clock that jumps.

    python3 tools/test_wake.py
"""

import asyncio
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import client   # noqa: E402
import wake     # noqa: E402
from wake import Wake, linked   # noqa: E402

CD = {"name": "CDS300-D85E", "ip": "192.168.178.116", "event": "playing", "seq": 1}
TAPE = {"name": "KX393-D7A2", "ip": "192.168.178.118", "event": "playing", "seq": 1}
LINKS = {"cd": "CDS300-D85E", "tape": "KX393-D7A2"}


class Clock:
    def __init__(self):
        self.ms = 0

    def now(self):
        return self.ms

    async def sleep(self, ms):
        self.ms += ms
        await asyncio.sleep(0)


class FakeAmp:
    """The MR 780: power_on() turns it on, MAGNAT MR780 shows for 2 s, then the warm-up counts down from 30."""

    def __init__(self, clock, power="standby", input_id="aux1", countdown=True, turns_on=True):
        self.clock = clock
        self._power = power
        self._input = input_id
        self.countdown = countdown
        self.turns_on = turns_on
        self.on_ms = None
        self.refused = 0
        self.did = []

    def power(self):
        return self._power

    def warmup_s(self):
        if self.on_ms is None or not self.countdown:
            return None
        gone = self.clock.ms - self.on_ms
        return 30 - (gone - 2000) // 1000 if 2000 <= gone < 32000 else None

    def input_id(self):
        return self._input

    async def power_on(self):
        self.did.append("power_on")
        if self.turns_on:
            self._power = "on"
            self.on_ms = self.clock.ms
        return True

    async def select(self, iid):
        self.did.append("select_" + iid)
        if self.refused:                # a key was going out, or the amp stayed on another input
            self.refused -= 1
            return False
        self._input = iid
        return True


class Settings:
    def __init__(self, power=True, input=True, links=LINKS):
        self.cfg = {"links": dict(links), "on_play": {"power": power, "input": input}}


class Sources:
    """The other bridges: what the amp asked of each, in order."""

    def __init__(self, clock, dead=()):
        self.clock = clock
        self.dead = set(dead)
        self.asked = []

    async def request(self, ip, method, path, timeout_ms):
        await asyncio.sleep(0)
        self.asked.append((ip, path, self.clock.ms))
        if ip in self.dead:
            raise OSError("timeout")
        return 200, {}


wake.MARK = os.path.join(__import__("tempfile").mkdtemp(), "wake.txt")


def make(settings=None, dead=(), **amp):
    clock = Clock()
    fake = FakeAmp(clock, **amp)
    sources = Sources(clock, dead)
    w = Wake(settings or Settings(), fake, sources.request, lambda: "MR780-D8A4", now=clock.now, sleep=clock.sleep)
    return w, fake, sources, clock


async def settle(w, limit=3000):
    for _ in range(limit):
        if w.task is None:
            return
        await asyncio.sleep(0)
    raise AssertionError("the wake never ended")


HOLD = "/control?target=hold&on=1&by=MR780-D8A4"
GO = "/control?target=hold&on=0&by=MR780-D8A4"


def test_linked():
    assert linked(LINKS, "CDS300-D85E") == "cd"
    assert linked(LINKS, "SL3-0001") is None


async def test_standby_wakes_holds_and_lets_go():
    w, amp, sources, clock = make()
    w.heard(CD, "192.168.178.116")
    assert w.state() == {"for": "CDS300-D85E", "step": None}
    await settle(w)
    assert [(ip, path) for ip, path, _ in sources.asked] == [("192.168.178.116", HOLD), ("192.168.178.116", GO)]
    assert amp.did == ["power_on", "select_cd"], amp.did
    assert sources.asked[1][2] >= 32000, sources.asked      # let go only once the valves are warm
    assert w.state() is None and w.held == {}


async def test_a_refused_select_is_sent_again():
    w, amp, sources, _ = make()
    amp.refused = 1
    w.heard(CD, "192.168.178.116")
    await settle(w, 6000)
    assert amp.did == ["power_on", "select_cd", "select_cd"] and amp.input_id() == "cd"
    assert sources.asked[-1][1] == GO


async def test_a_wake_cut_by_a_restart_is_told():
    w, amp, sources, _ = make()
    assert w.cut is None
    w.heard(CD, "192.168.178.116")
    for _ in range(300):
        await asyncio.sleep(0)
    assert w.step == "warmup"
    again, _, _, _ = make()             # the bridge restarted here: the next start finds the step
    assert again.cut == "warmup"
    await settle(w)
    assert make()[0].cut is None        # a wake that ended leaves nothing


async def test_power_only_leaves_the_input():
    w, amp, sources, _ = make(Settings(input=False))
    w.heard(CD, "192.168.178.116")
    await settle(w)
    assert amp.did == ["power_on"] and amp.input_id() == "aux1"


async def test_left_alone():
    for settings, amp_args, msg in (
            (Settings(), {"power": "on"}, CD),                          # on and warm, on another input: someone listens
            (Settings(power=False), {}, CD),                             # the owner did not turn it on
            (Settings(), {}, {"name": "SL3-0001", "event": "playing"}),  # not linked to any input
            (Settings(), {}, {"name": "CDS300-D85E", "event": "stopped"}),
            (Settings(), {}, dict(CD, event="skip")),                    # it was playing already
            (Settings(), {"power": None}, CD)):                          # the amp's own state not known yet
        w, amp, sources, _ = make(settings, **amp_args)
        w.heard(msg, "192.168.178.116")
        assert w.task is None and amp.did == [] and sources.asked == [], (amp_args, msg)


async def test_already_warming_waits_for_the_valves():
    w, amp, sources, clock = make(power="on")
    amp.on_ms = 0
    clock.ms = 10000                                        # someone turned it on 10 s ago
    w.heard(CD, "192.168.178.116")
    await settle(w)
    assert amp.did == ["select_cd"]                         # no power key: it is a toggle
    assert sources.asked[-1][1] == GO and sources.asked[-1][2] >= 32000


async def test_a_source_that_does_not_answer_still_gets_the_amp():
    w, amp, sources, _ = make(dead=("192.168.178.116",))
    w.heard(CD, "192.168.178.116")
    await settle(w)
    assert amp.did == ["power_on", "select_cd"]


async def test_the_amp_never_comes_on():
    w, amp, sources, clock = make(turns_on=False)
    w.heard(CD, "192.168.178.116")
    await settle(w)
    assert amp.did == ["power_on"]
    assert sources.asked[-1][1] == GO                       # the music is let through rather than kept
    assert clock.ms <= wake.POWER_MS + 1000


async def test_switched_off_mid_warm_up():
    w, amp, sources, clock = make()
    w.heard(CD, "192.168.178.116")
    for _ in range(300):
        await asyncio.sleep(0)
    assert w.step == "warmup"
    amp._power = "standby"                                  # the person switched it off again
    await settle(w)
    assert amp.did == ["power_on"] and sources.asked[-1][1] == GO
    assert clock.ms < 30000


async def test_countdown_never_read_waits_the_usual_length():
    w, amp, sources, clock = make(countdown=False)
    w.heard(CD, "192.168.178.116")
    await settle(w)
    assert amp.did == ["power_on", "select_cd"] and sources.asked[-1][2] >= wake.WARMUP_GUESS_MS


async def test_a_second_source_waits_too_and_takes_the_input():
    w, amp, sources, _ = make()
    w.heard(CD, "192.168.178.116")
    for _ in range(100):
        await asyncio.sleep(0)
    w.heard(TAPE, "192.168.178.118")
    w.heard(TAPE, "192.168.178.118")                        # said again: held once
    await settle(w)
    paths = [(ip, path) for ip, path, _ in sources.asked]
    assert paths.count(("192.168.178.118", HOLD)) == 1
    assert ("192.168.178.116", GO) in paths and ("192.168.178.118", GO) in paths
    assert amp.did == ["power_on", "select_tape"]           # the latest to start is the one heard


async def test_a_fault_mid_wake_still_lets_the_source_go():
    w, amp, sources, _ = make()

    async def broken(iid):
        raise RuntimeError("ir line")
    amp.select = broken
    w.heard(CD, "192.168.178.116")
    await settle(w)
    assert w.state() is None and w.held == {}
    assert sources.asked[-1][1] == GO


async def test_a_source_that_answers_nonsense_is_left_to_play():
    w, amp, sources, _ = make()

    async def odd(ip, method, path, timeout_ms):
        raise ValueError("not an answer")
    w.request = odd
    w.heard(CD, "192.168.178.116")
    await settle(w)
    assert amp.did == ["power_on", "select_cd"] and w.state() is None


def test_client_parse():
    ok = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 2\r\n\r\n" + b'{"power": "on"}'
    assert client.parse(ok) == (200, {"power": "on"})
    assert client.parse(b'HTTP/1.1 400 Bad Request\r\n\r\n{"error": "unknown target"}')[0] == 400
    for junk in (b"", b"HTTP/1.1 200 OK\r\n\r\nnot json", b"nonsense"):
        try:
            client.parse(junk)
            raise AssertionError(junk)
        except OSError:
            pass


def main():
    test_linked()
    test_client_parse()
    for t in (test_standby_wakes_holds_and_lets_go, test_a_wake_cut_by_a_restart_is_told, test_a_refused_select_is_sent_again,
              test_power_only_leaves_the_input, test_left_alone, test_a_fault_mid_wake_still_lets_the_source_go,
              test_a_source_that_answers_nonsense_is_left_to_play,
              test_already_warming_waits_for_the_valves, test_a_source_that_does_not_answer_still_gets_the_amp,
              test_the_amp_never_comes_on, test_switched_off_mid_warm_up,
              test_countdown_never_read_waits_the_usual_length, test_a_second_source_waits_too_and_takes_the_input):
        asyncio.run(t())
    print("wake: all good")


if __name__ == "__main__":
    main()
