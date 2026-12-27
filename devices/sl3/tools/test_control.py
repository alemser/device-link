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
for name in ("PRESS_MS", "GAP_MS", "LIFT_MAX_MS", "LAND_MAX_MS", "LANDED_MS", "SEARCH_END_MAX_MS", "HOLD_MAX_MS"):
    setattr(control, name, max(10, getattr(control, name) // 100))


class Table:
    def __init__(self, transport):
        self.power, self.on_ms, self.transport, self.searching = "on", 60000, transport, False
        self.up, self.due = False, None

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
