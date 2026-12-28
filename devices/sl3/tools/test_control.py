#!/usr/bin/env python3
"""Tests the network commands (firmware/control.py) on the computer, with a fake turntable behind fake keys.

    python3 tools/test_control.py
"""

import asyncio
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import control   # noqa: E402
import web       # noqa: E402

# The waits, all 100 times shorter.
for name in ("PRESS_MS", "GAP_MS", "LIFT_MAX_MS", "LAND_MAX_MS", "LANDED_MS", "SEARCH_END_MAX_MS", "HOLD_MAX_MS", "BEFORE_CUE_MS",
             "SEEK_STALL_MS"):
    setattr(control, name, max(10, getattr(control, name) // 100))


class Table:
    def __init__(self, transport):
        self.power, self.on_ms, self.transport, self.searching = "on", 60000, transport, False
        self.up, self.due = False, None
        self.pulses, self.size_cm = 100, 30

    def lifting(self):
        return self.up

    def start_due(self, due):
        self.due = due


class Turntable:
    """The keys, and what the real turntable does when they are let go."""

    def __init__(self, table):
        self.table, self.down, self.speed, self.stands = table, None, None, "auto"
        self.sent = []
        self.lands = True

    def press(self, key):
        assert self.down is None
        self.down = key
        self.sent.append(key)

    def release(self):
        if self.down == "cueing" and self.lands:
            self.table.transport = {"paused": "playing", "playing": "paused"}.get(self.table.transport)
        self.down = None

    def hold_speed(self, speed):
        self.speed = speed

    def selector(self):
        assert self.speed is None and self.down is None
        return self.stands


class Stylus:
    hours = None

    def set(self, hours):
        self.hours = float(hours)

    def to_dict(self):
        return {"down_s": self.hours}


class State:
    def __init__(self, transport):
        self.table, self.stylus = Table(transport), Stylus()

    def to_dict(self):
        return {"transport": self.table.transport}


class Writer:
    def __init__(self):
        self.data = b""

    def write(self, data):
        self.data += data

    async def drain(self):
        pass


async def ask(ctl, path, method="POST"):
    """(status, body) of a request, as web.Publisher hands it to the route."""
    writer = Writer()
    await ctl.handle(web.Request(method, path, {}, None), writer)
    head, _, body = writer.data.partition(b"\r\n\r\n")
    return int(head.split()[1]), json.loads(body)


def key(name):
    return "/control?target=key&name=" + name


def bench(transport):
    state = State(transport)
    table = Turntable(state.table)
    return control.Control(state, table, lambda: None), table


async def travel(table, stops):
    """The arm on its way, a pulse at a time, until the bridge lets go of the key: that must be at pulse `stops`."""
    way = 1 if stops > table.pulses else -1
    while table.searching:
        assert table.pulses != stops + way, "went past %d" % stops
        table.pulses += way
        await asyncio.sleep(0.012 if table.pulses == stops else 0)
    assert table.pulses == stops, (table.pulses, stops)


async def one(transport, name, lands=True):
    ctl, table = bench(transport)
    table.lands = lands
    status, body = await ask(ctl, key(name))
    assert table.down is None or name in control.SEARCHES, "left down"
    assert not ctl.busy
    return status, body.get("error"), table.sent


async def main():
    # Each name, from where it makes sense, and the turntable's keys it takes.
    for transport, name, keys in (
            ("stopped", "play", ["start"]), ("playing", "play", ["start"]), ("paused", "play", ["cueing"]),
            ("playing", "stop", ["stop"]), ("paused", "stop", ["cueing", "stop"]), ("starting", "stop", ["stop"]),
            ("playing", "cue", ["cueing"]), ("stopped", "repeat", ["repeat"]),
            ("paused", "step_in", ["start"]), ("paused", "step_out", ["stop"])):
        assert await one(transport, name) == (200, None, keys), (transport, name)

    # A stop with the stylus up that never lands: said so, and stop isn't pressed as a step.
    status, error, keys = await one("paused", "stop", lands=False)
    assert status == 400 and "come down" in error and keys == ["cueing"], (error, keys)

    # The stylus has just gone up: the turntable would ignore cueing, and stop would be a step. The bridge waits.
    ctl, table = bench("playing")
    ctl.state.table.up = True
    pressed = asyncio.create_task(ask(ctl, key("stop")))
    await asyncio.sleep(0.015)
    assert table.sent == []
    ctl.state.table.up, ctl.state.table.transport = False, "paused"
    assert (await pressed)[0] == 200 and table.sent == ["cueing", "stop"] and ctl.state.table.due is False

    # A start is known from the press on; cueing is none.
    ctl, table = bench("stopped")
    await ask(ctl, key("play"))
    assert ctl.state.table.due is True
    ctl, table = bench("paused")
    await ask(ctl, key("play"))
    assert ctl.state.table.due is None

    # Refused, with nothing pressed.
    for transport, name in (("playing", "step_in"), ("stopped", "step_out"), ("stopped", "search_out"),
                            ("stopped", "power_toggle"), ("stopped", "start")):
        status, error, keys = await one(transport, name)
        assert status == 400 and error and keys == [], (transport, name)
    ctl, table = bench("stopped")
    ctl.state.table.power = "standby"
    assert (await ask(ctl, key("play")))[1]["error"] == "the turntable is switched off"
    ctl.state.table.power, ctl.state.table.on_ms = "on", 500
    assert "just been switched on" in (await ask(ctl, key("play")))[1]["error"]
    assert table.sent == []
    assert (await ask(ctl, "/control?target=volume&dir=up"))[0] == 400
    assert (await ask(ctl, key("play"), "GET"))[0] == 404

    # Two at once: the second is told, and the first is whole.
    ctl, table = bench("stopped")
    first = asyncio.create_task(ask(ctl, key("play")))
    await asyncio.sleep(0)
    assert (await ask(ctl, key("repeat")))[1]["error"] == "busy"
    assert (await first)[0] == 200 and table.sent == ["start"]

    # A search: down until it is ended; other keys wait; an end with none going on does nothing.
    ctl, table = bench("paused")
    assert (await ask(ctl, key("search_in")))[0] == 200
    assert table.down == "start" and ctl.state.table.searching
    assert (await ask(ctl, key("cue")))[1]["error"] == "busy" and table.down == "start"
    assert (await ask(ctl, key("search_end")))[0] == 200
    assert table.down is None and not ctl.state.table.searching
    assert (await ask(ctl, key("search_end")))[0] == 200
    # The phone goes away: the bridge lets go by itself. A new search isn't ended by the old one's limit.
    await ask(ctl, key("search_out"))
    assert table.down == "stop"
    await asyncio.sleep(0.06)
    await ask(ctl, key("search_end"))
    await ask(ctl, key("search_out"))
    await asyncio.sleep(0.07)
    assert table.down == "stop", "the first one's limit ended the second"
    await asyncio.sleep(0.1)
    assert table.down is None and not ctl.state.table.searching
    # Stop during a search ends it first.
    table.sent.clear()
    await ask(ctl, key("search_in"))
    assert (await ask(ctl, key("stop")))[0] == 200
    assert table.sent == ["start", "cueing", "stop"] and table.down is None

    # Sent to a place on the record: 130 mm is pulse 108, 140 mm pulse 58. The key is let go at the pulse, the stylus comes
    # down once, and outward the arm goes on for the slack the landing takes back.
    for radius, key_down, stops in ((130, "start", 108), (140, "stop", 58 - control.SLACK_PULSES),
                                    (10, "start", 470), (151, "stop", 22 - control.SLACK_PULSES)):
        for transport in ("playing", "paused"):
            ctl, table = bench(transport)
            status, body = await ask(ctl, "/arm?radius_mm=%s" % radius)
            assert status == 200 and table.down == key_down and ctl.state.table.searching, (radius, body)
            ctl.state.table.transport = "searching"
            assert (await ask(ctl, key("cue")))[1]["error"] == "busy"
            assert (await ask(ctl, "/arm?radius_mm=100"))[1]["error"] == "busy"
            await travel(ctl.state.table, stops)
            assert table.down is None and not ctl.state.table.searching and table.sent == [key_down], (radius, ctl.state.table.pulses)
            ctl.state.table.transport = "paused"
            await asyncio.sleep(0.15)
            assert table.sent == [key_down, "cueing"] and ctl.state.table.transport == "playing" and not ctl.busy
    # The same place by its pulses ends on the same pulse, and is kept over the music the same way.
    for query, key_down, stops in (("pulses=108", "start", 108), ("pulses=58", "stop", 58 - control.SLACK_PULSES),
                                   ("pulses=900", "start", 470), ("pulses=0", "stop", 22 - control.SLACK_PULSES)):
        ctl, table = bench("playing")
        assert (await ask(ctl, "/arm?" + query))[0] == 200 and table.down == key_down, query
        await travel(ctl.state.table, stops)
        assert table.down is None and table.sent == [key_down], (query, ctl.state.table.pulses)
    # Already there: nothing moves.
    ctl, table = bench("playing")
    assert (await ask(ctl, "/arm?radius_mm=131.5"))[0] == 200 and table.sent == []
    # Stop on the way: the turntable's own stop, and the bridge doesn't go on with the journey.
    ctl, table = bench("playing")
    await ask(ctl, "/arm?radius_mm=130")
    ctl.state.table.transport = "paused"
    assert (await ask(ctl, key("stop")))[0] == 200
    ctl.state.table.pulses = 108
    await asyncio.sleep(0.1)
    assert table.sent == ["start", "cueing", "stop"] and table.down is None
    # The arm doesn't move, or the power goes: the key is let go, and the stylus is not lowered.
    for gone in (False, True):
        ctl, table = bench("playing")
        await ask(ctl, "/arm?radius_mm=130")
        if gone:
            ctl.state.table.pulses = None
            ctl.powered_off()
        ctl.state.table.transport = "paused"
        await asyncio.sleep(0.2)
        assert table.sent == ["start"] and table.down is None and not ctl.state.table.searching and not ctl.busy
    # Refused, with nothing pressed.
    for transport, change, query in (("stopped", {}, "130"), ("starting", {}, "130"), ("playing", {"pulses": None}, "130"),
                                     ("playing", {"size_cm": None}, "130"), ("playing", {"up": True}, "130"),
                                     ("playing", {"power": "standby"}, "130"), ("playing", {}, "abc"), ("playing", {}, "nan"),
                                     ("playing", {}, "")):
        ctl, table = bench(transport)
        for name, value in change.items():
            setattr(ctl.state.table, name, value)
        status, body = await ask(ctl, "/arm?radius_mm=" + query)
        assert status == 400 and body["error"] and table.sent == [], (transport, change, query)

    for query in ("", "pulses=", "pulses=abc", "pulses=1.5", "pulses=-3", "pulses=nan", "radius_mm=130&pulses=108"):
        ctl, table = bench("playing")
        status, body = await ask(ctl, "/arm?" + query)
        assert status == 400 and "pulses" in body["error"] and table.sent == [], query

    # The speed: only with the turntable's own selector at auto.
    ctl, table = bench("playing")
    assert (await ask(ctl, key("speed_45")))[0] == 200 and table.speed == 45
    assert (await ask(ctl, key("speed_33")))[0] == 200 and table.speed == 33
    assert (await ask(ctl, key("speed_auto")))[0] == 200 and table.speed is None
    for stands in (33, 45, None):
        table.stands = stands
        status, body = await ask(ctl, key("speed_45"))
        assert status == 400 and "selector" in body["error"] and table.speed is None

    # The power goes: everything is let go.
    table.stands = "auto"
    await ask(ctl, key("speed_45"))
    await ask(ctl, key("search_in"))
    ctl.powered_off()
    assert table.speed is None and table.down is None and not ctl.state.table.searching

    # The stylus's hours.
    assert (await ask(ctl, "/stylus?hours=12.5")) == (200, {"down_s": 12.5})
    assert (await ask(ctl, "/stylus?hours=abc"))[0] == 400 and (await ask(ctl, "/stylus"))[0] == 400


asyncio.run(main())
print("all good")
