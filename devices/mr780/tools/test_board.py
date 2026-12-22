#!/usr/bin/env python3
"""Tests what the bridge reads from the interposer board (firmware/board.py) on the computer.

    python3 tools/test_board.py

The sensor and the ADC pins are stand-ins: a `machine` module that answers what the test tells it to.
"""

import asyncio
import json
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import board    # noqa: E402
import device   # noqa: E402

# The LM75B's register, as its datasheet gives it: 11 bits, two's complement, an eighth of a degree each.
assert board.celsius(b"\x19\x00") == 25.0
assert board.celsius(b"\x19\x20") == 25.125
assert board.celsius(b"\x7f\xe0") == 127.875
assert board.celsius(b"\x00\x00") == 0.0
assert board.celsius(b"\xff\xe0") == -0.125
assert board.celsius(b"\xc9\x00") == -55.0
assert board.celsius(b"\x2e\x1f") == 46.0, "the five low bits are not part of the reading"

# /state follows in half degrees, and only once the sensor has moved half a degree away.
assert board.shown(None, None) is None and board.shown(None, 31.5) == 31.5
assert board.shown(31.375, None) == 31.5
assert board.shown(31.875, 31.5) == 31.5 and board.shown(31.125, 31.5) == 31.5
assert board.shown(32.0, 31.5) == 32.0 and board.shown(30.875, 31.5) == 31.0
shown, changes = None, 0
for i in range(200):                    # the last bit flickering around a value: one change, the first
    now = board.shown(40.0 + (i % 2) * board.STEP_C, shown)
    changes += now != shown
    shown = now
assert changes == 1 and shown == 40.0

# A line of the flat from its pin: a third of it against 3.3 V. 4.8 V on line 18 is 1.6 V on the pin.
assert board.line_volts(round(1.6 / 3.3 * 65535)) == 4.8
assert board.line_volts(0) == 0.0 and board.line_volts(65535) == 9.9

# The day: KEPT readings at most, oldest first, to the eighth of a degree.
day = board.Day()
for i in range(board.KEPT + 10):
    day.add(20 + i * board.STEP_C)
c = day.celsius()
assert len(c) == board.KEPT and c[0] == 20 + 10 * board.STEP_C and c[-1] == 20 + (board.KEPT + 9) * board.STEP_C
assert board.EVERY_S * board.KEPT == 24 * 3600


# --- the Board itself, on a stand-in machine ---

class I2C:
    answer = b"\x19\x00"

    def __init__(self, bus, sda, scl, freq):
        assert (bus, sda.n, scl.n) == (0, 20, 21), (bus, sda.n, scl.n)     # GP20 and GP21 are I2C0's on the RP2350

    def readfrom_mem(self, addr, reg, n):
        assert (addr, reg, n) == (0x48, 0, 2)
        if I2C.answer is None:
            raise OSError(5)
        return I2C.answer


class ADC:
    volts = {26: 4.8 / 3, 27: 1.0, 28: 0.5}     # on the pins

    def __init__(self, pin):
        self.pin = pin

    def read_u16(self):
        return round(ADC.volts[self.pin] / 3.3 * 65535)


class Pads:
    """The pads' registers: which input buffers are on, through the set and clear aliases only."""
    on = set()
    most = 0

    def __setitem__(self, addr, bits):
        assert bits == 1 << 6, hex(bits)                    # only the input-buffer bit is ever touched
        alias, pad = addr & 0x3000, addr & ~0x3000
        n = (pad - 0x40038000 - 4) // 4
        assert n in board.SOURCE_PINS and alias in (0x2000, 0x3000), hex(addr)
        (Pads.on.add if alias == 0x2000 else Pads.on.discard)(n)
        Pads.most = max(Pads.most, len(Pads.on))


class Pin:
    IN = "in"
    levels = {18: 1, 19: 0}
    made = []

    def __init__(self, n, mode=None, pull="not given"):
        self.n = n
        if mode is not None:
            assert mode == Pin.IN and pull is None, (n, mode, pull)     # an input with no pull, nothing else
            Pin.made.append(n)

    def value(self, *args):
        assert not args, "a pin's value written"
        assert self.n in Pads.on, "read with the input buffer off"
        return Pin.levels[self.n]


sys.modules["machine"] = types.SimpleNamespace(I2C=I2C, ADC=ADC, Pin=Pin, mem32=Pads())


class Writer:
    pass


sent = []


async def reply_json(writer, obj, status="200 OK"):
    sent.append((status, json.loads(json.dumps(obj))))


async def not_found(writer, text="not found"):
    sent.append(("404 Not Found", {"error": text}))

sys.modules["web"] = types.SimpleNamespace(reply_json=reply_json, not_found=not_found)


async def run():
    changes = []
    b = board.Board(on_change=lambda: changes.append(b.temperature_c))
    assert b.temperature_c is None
    # SOURCE's two lines: inputs with no pull, the buffer off except during the read, one pin at a time (E9).
    assert Pin.made == [18, 19] and Pads.on == set()
    assert b.source.read() == [1, 0] and Pads.on == set() and Pads.most == 1
    Pin.levels[19] = 1
    assert b.source.read() == [1, 1] and Pads.on == set()
    real_sleep, slept = asyncio.sleep, []

    async def sleep_ms(ms):
        slept.append(ms)
        if len(slept) == stop[0]:
            raise asyncio.CancelledError
        await real_sleep(0)
    asyncio.sleep_ms = sleep_ms

    async def polls(n):
        slept.clear()
        stop[0] = n
        try:
            await b.task()
        except asyncio.CancelledError:
            pass

    stop = [0]
    await polls(3)
    assert changes == [25.0] and b.sensor == "ok" and b.reading == 25.0
    assert b.day.celsius() == [25.0], "the first reading opens the day"
    assert b.rail_v == b.rail_min == b.rail_max == 4.8

    # The sensor stops answering: /state keeps what it showed, GET /board tells.
    I2C.answer = None
    await polls(2)
    assert changes == [25.0] and b.temperature_c == 25.0 and b.reading is None and "OSError" in b.sensor
    I2C.answer = b"\x2e\x00"                    # back, at 46 °C
    ADC.volts[26] = 4.5 / 3
    await polls(1)
    assert changes == [25.0, 46.0] and b.rail_v == 4.5 and b.rail_min == 4.5 and b.rail_max == 4.8

    # The routes.
    req = types.SimpleNamespace
    await b.handle(req(method="GET", path="/temperature"), Writer())
    assert sent[-1][1]["every_s"] == 300 and sent[-1][1]["c"][0] == 25.0, sent[-1]
    await b.handle(req(method="GET", path="/board"), Writer())
    assert sent[-1] == ("200 OK", {"sensor": "ok", "temperature_c": 46.0, "rail_v": 4.5, "rail_min_v": 4.5,
                                   "rail_max_v": 4.8, "volume_v": [3.0, 1.5], "source": [1, 1]}), sent[-1]
    await b.handle(req(method="POST", path="/board"), Writer())
    assert sent[-1][0] == "404 Not Found"

asyncio.run(run())

# The description names the field only on a bridge that has the board.
assert not any(f["id"] == "temperature_c" for f in device.describe("v", "n")["state"])
device.temperature = True
fields = [f for f in device.describe("v", "n")["state"] if f["id"] == "temperature_c"]
assert fields == [{"id": "temperature_c", "type": "number", "unit": "°C", "label": "Temperature"}]
print("all good")
