#!/usr/bin/env python3
"""Tests the player's own settings (firmware/settings.py) on the computer.

    python3 tools/test_settings.py
"""

import asyncio
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import settings     # noqa: E402
import web          # noqa: E402


class FakeWriter:
    def __init__(self):
        self.data = b""

    def write(self, data):
        self.data += data

    async def drain(self):
        pass


class Body:
    def __init__(self, data):
        self.data = data

    async def read(self, n):
        out, self.data = self.data[:n], self.data[n:]
        return out


def call(s, method, body=b""):
    writer = FakeWriter()
    req = web.Request(method, "/settings", {"content-length": str(len(body))}, Body(body))
    asyncio.run(s.handle(req, writer))
    head, _, out = writer.data.partition(b"\r\n\r\n")
    return int(head.split()[1]), json.loads(out)


assert settings.default() == {"amp_power": False, "amp_input": False}    # a new player plays as it always did
assert settings.patch(settings.default(), {"amp_power": True}) == {"amp_power": True, "amp_input": False}
for bad in ({"amp_power": 1}, {"volume": True}, [True]):
    try:
        settings.patch(settings.default(), bad)
        raise AssertionError(bad)
    except settings.Invalid:
        pass

with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "settings.json")
    s = settings.Settings(path)
    assert call(s, "GET") == (200, {"amp_power": False, "amp_input": False})
    assert call(s, "PATCH", b'{"amp_power": true, "amp_input": true}') == (200, {"amp_power": True, "amp_input": True})
    assert settings.Settings(path).cfg == {"amp_power": True, "amp_input": True}      # kept across a restart
    status, body = call(s, "PATCH", b'{"amp_power": "yes"}')
    assert status == 400 and "true or false" in body["error"]
    assert call(s, "PATCH", b"nope")[0] == 400
    assert s.cfg == {"amp_power": True, "amp_input": True}                            # nothing saved on an error
    with open(path, "w") as f:
        f.write('{"amp_power": "x", "amp_input": true}')
    assert settings.load(path) == {"amp_power": False, "amp_input": True}             # a broken value: its default

print("settings: all good")
