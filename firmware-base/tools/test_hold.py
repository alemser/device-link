#!/usr/bin/env python3
"""Tests a source that can be held (firmware/hold.py) on the computer, with a fake device and a clock that jumps.

This file belongs to the shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    python3 tools/test_hold.py
"""

import asyncio
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import hold     # noqa: E402
import web      # noqa: E402


class Clock:
    def __init__(self):
        self.ms = 0

    def now(self):
        return self.ms

    async def sleep(self, ms):
        self.ms += ms
        await asyncio.sleep(0)


class Device:
    """A player: pause() and resume() are its own keys; announce() is what wifi.py would broadcast."""

    def __init__(self):
        self.did = []
        self.said = []
        self.changes = 0

    async def pause(self):
        self.did.append("pause")

    async def resume(self):
        self.did.append("resume")

    async def announce(self, event):
        self.said.append(event)


def make(**kw):
    clock, dev = Clock(), Device()
    h = hold.Hold(dev.pause, dev.resume, announce=dev.announce, now=clock.now, sleep=clock.sleep, **kw)
    h.on_change = lambda: setattr(dev, "changes", dev.changes + 1)
    return h, dev, clock


async def spin(n=20):
    for _ in range(n):
        await asyncio.sleep(0)


async def test_playing_is_announced_once():
    h, dev, _ = make()
    h.seen("playing")                   # the bridge's first look at the device: not a start
    h.seen("stopped")
    h.seen("playing")
    h.seen("playing")
    await spin()
    assert dev.said == ["playing"], dev.said
    h.seen("paused")
    h.seen("playing")                   # going on after a pause is a start too: the amp may have gone to standby
    await spin()
    assert dev.said == ["playing", "playing"]


async def test_a_device_first_seen_long_after_the_start_is_announced():
    h, dev, clock = make()              # a deck: nothing is known of it until the person moves something
    clock.ms = hold.BOOT_MS
    h.seen("playing")
    await spin()
    assert dev.said == ["playing"]


async def test_a_deck_waits_stopped():
    h, dev, _ = make(waits_stopped=True)
    h.seen("stopped")
    h.seen("playing")
    await h.start("amp")
    h.seen("stopped")                   # the hold's own stop: still held
    assert h.state() == {"by": "amp"}
    h.drop()                            # the deck was switched off
    assert h.state() is None and await h.release() is False
    assert dev.did == ["pause"]
    h.drop()                            # nothing held: nothing happens


async def test_play_pressed_while_held_ends_the_hold():
    h, dev, clock = make()
    h.seen("playing")
    await h.start("amp")
    h.seen("paused")
    h.seen("playing")                   # the transport still settling after the hold's own key: still held
    h.seen("paused")
    assert h.state() == {"by": "amp"}
    clock.ms += hold.SETTLE_MS
    h.seen("playing")                   # the person, on the panel
    assert h.state() is None and await h.release() is False
    assert dev.did == ["pause"]


async def test_a_pause_that_fails_holds_nothing():
    h, dev, _ = make()

    async def broken():
        raise RuntimeError("line busy")
    h.pause = broken
    h.seen("playing")
    assert await h.start("amp") is False and h.state() is None


async def test_a_resume_that_fails_is_tried_again():
    h, dev, _ = make()
    calls = []

    async def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("line busy")
    h.resume = flaky
    h.seen("playing")
    await h.start("amp")
    assert await h.release() is True and len(calls) == 2 and h.state() is None


async def test_hold_and_release():
    h, dev, clock = make()
    h.seen("stopped")
    h.seen("playing")
    await spin()
    assert await h.start("MR780-D8A4") is True
    assert h.state() == {"by": "MR780-D8A4"} and dev.did == ["pause"]
    h.seen("paused")                    # the bridge's own pause
    assert h.state() is not None
    assert await h.release() is True
    assert dev.did == ["pause", "resume"] and h.state() is None
    h.seen("playing")                   # the bridge's own resume: not announced again
    await spin()
    assert dev.said == ["playing"], dev.said
    assert await h.release() is False   # not held any more: nothing happens
    assert dev.did == ["pause", "resume"]


async def test_nothing_to_hold_when_not_playing():
    h, dev, _ = make()
    h.seen("stopped")
    assert await h.start("amp") is False
    assert dev.did == [] and h.state() is None


async def test_a_stop_ends_the_hold():
    h, dev, _ = make()
    h.seen("stopped")
    h.seen("playing")
    await h.start("amp")
    h.seen("paused")
    h.seen("stopped")                   # the person's stop
    assert h.state() is None
    assert await h.release() is False   # the amp lets go later: the player stays stopped
    assert dev.did == ["pause"]


async def test_a_hold_never_outlasts_its_time():
    h, dev, clock = make()
    h.seen("stopped")
    h.seen("playing")
    await h.start("amp")
    await spin(400)                     # the clock jumps a second on each of the expiry's sleeps
    assert dev.did == ["pause", "resume"], dev.did
    assert clock.ms >= hold.HOLD_MAX_S * 1000 and h.state() is None


async def test_a_released_hold_does_not_expire_a_later_one():
    h, dev, clock = make()
    h.seen("stopped")
    h.seen("playing")
    await h.start("amp")
    await h.release()
    h.transport = "playing"
    clock.ms += hold.OWN_MS
    await h.start("amp")
    await spin(10)                      # the first hold's expiry has seen it is not its own, and left
    assert dev.did == ["pause", "resume", "pause"] and h.state() == {"by": "amp"}


class Writer:
    def __init__(self):
        self.data = b""

    def write(self, data):
        self.data += data

    async def drain(self):
        pass


class State:
    def __init__(self, h):
        self.h = h

    def to_dict(self):
        return {"transport": self.h.transport, "hold": self.h.state()}


async def call(h, query):
    w = Writer()
    await h.handle(web.Request("POST", "/control?" + query, {}, None), w, State(h))
    head, _, body = w.data.partition(b"\r\n\r\n")
    return int(head.split()[1]), json.loads(body)


async def test_the_route():
    h, dev, _ = make()
    h.seen("stopped")
    h.seen("playing")
    assert await call(h, "target=hold&on=1&by=MR780-D8A4") == (200, {"transport": "playing", "hold": {"by": "MR780-D8A4"}})
    assert await call(h, "target=hold&on=0") == (200, {"transport": "playing", "hold": None})
    assert dev.did == ["pause", "resume"]
    assert (await call(h, "target=hold"))[0] == 400


def main():
    for t in (test_playing_is_announced_once, test_a_device_first_seen_long_after_the_start_is_announced,
              test_a_deck_waits_stopped, test_play_pressed_while_held_ends_the_hold,
              test_a_pause_that_fails_holds_nothing, test_a_resume_that_fails_is_tried_again, test_hold_and_release, test_nothing_to_hold_when_not_playing,
              test_a_stop_ends_the_hold, test_a_hold_never_outlasts_its_time,
              test_a_released_hold_does_not_expire_a_later_one, test_the_route):
        asyncio.run(t())
    print("hold: all good")


if __name__ == "__main__":
    main()
