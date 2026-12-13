#!/usr/bin/env python3
"""Tests the network commands (firmware/control.py) on the computer, with a fake IR line.

    python3 tools/test_control.py
"""

import asyncio
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import control   # noqa: E402
import web       # noqa: E402  (the base's web.py runs on the computer: it only uses json and asyncio)


class FakeRemote:
    def __init__(self):
        self.keys = []
        self.busy = False
        self.out = 0            # polls of sending() until the last key is out

    def sending(self):
        if self.out:
            self.out -= 1
            return True
        return self.busy

    def send(self, key):
        self.out = 3
        self.keys.append(key)

    def status(self):
        return {"sent": len(self.keys), "sending": self.busy}


class FakeState:
    def to_dict(self):
        return {"power": None, "version": 0}


class FakeWriter:
    def __init__(self):
        self.data = b""

    def write(self, data):
        self.data += data

    async def drain(self):
        pass


def call(ctl, method, path):
    """(status, body) of a request, as web.Publisher hands it to the route."""
    writer = FakeWriter()
    asyncio.run(ctl.handle(web.Request(method, path, {}, None), writer))
    head, _, body = writer.data.partition(b"\r\n\r\n")
    status = int(head.split()[1])
    return status, (json.loads(body) if b"application/json" in head else body)


assert control.check("play", False) is None
assert control.check("play", True) == "busy"
assert control.check("power_toggle", False) == "unknown key"    # the CD-S300 has no power key
assert control.check(None, False) == "unknown key"

remote = FakeRemote()
ctl = control.Control(FakeState(), remote)

# One key through /control: it goes out, and the answer is the state.
assert call(ctl, "POST", "/control?target=key&name=play") == (200, {"power": None, "version": 0})
assert remote.out == 0   # /control answered only once the key was out (contract: when done)
assert remote.keys == ["play"]

# The same key through /ir/send: the answer is the line's status.
assert call(ctl, "POST", "/ir/send?cmd=next") == (200, {"sent": 2, "sending": False})
assert remote.keys == ["play", "next"]
assert call(ctl, "GET", "/ir") == (200, {"sent": 2, "sending": False})

# Nothing goes out when the request is wrong or the line is busy.
assert call(ctl, "POST", "/control?target=key&name=nope") == (400, {"error": "unknown key"})
assert call(ctl, "POST", "/control?target=key") == (400, {"error": "unknown key"})
assert call(ctl, "POST", "/control?target=volume&dir=up") == (400, {"error": "unknown target"})
assert call(ctl, "POST", "/ir/send") == (400, {"error": "unknown key"})
remote.busy = True
assert call(ctl, "POST", "/control?target=key&name=stop") == (400, {"error": "busy"})
assert call(ctl, "GET", "/control?target=key&name=stop")[0] == 404
assert remote.keys == ["play", "next"]
remote.busy = False


# A play goes through autoplay.py: it plays, starts the wait, or asks (409) until switch=1.
class FakeAutoplay:
    def __init__(self, ask=None):
        self.ask = ask
        self.plays = []
        self.cancels = 0

    async def play(self, switch=False):
        self.plays.append(switch)
        return None if switch else self.ask

    def cancel(self):
        self.cancels += 1


ctl.autoplay = FakeAutoplay({"input_id": "aux1", "input": "Rega Planar 2", "cd_input": "cd",
                             "cd_input_name": "Yamaha CD-S300"})
status, body = call(ctl, "POST", "/control?target=key&name=play")
assert status == 409 and body["error"] == "amp on another input" and body["input"] == "Rega Planar 2", body
assert call(ctl, "POST", "/control?target=key&name=play&switch=1") == (200, {"power": None, "version": 0})
assert ctl.autoplay.plays == [False, True]
assert remote.keys == ["play", "next"]                  # autoplay sends the play itself, when it is time
assert call(ctl, "POST", "/control?target=key&name=stop")[0] == 200
assert ctl.autoplay.cancels == 1 and remote.keys[-1] == "stop"
asyncio.run(ctl.keys(["digit_1", "digit_2"]))           # autoplay's own keys, one after the other
assert remote.keys[-2:] == ["digit_1", "digit_2"] and remote.out == 0

print("all good")
