#!/usr/bin/env python3
"""Tests the 5 V rail's meter (firmware/rail.py) on the computer: the figures, the arm, the page's routes, and the
converter's set-up against a fake RP2350.

    python3 tools/test_rail.py
"""

import asyncio
import json
import os
import re
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))
now = [0]
time.ticks_ms = lambda: now[0]
time.ticks_diff = lambda a, b: a - b
import rail   # noqa: E402

path = os.path.join(tempfile.mkdtemp(), "rail.json")


def raw(rail_v):
    """The converter's reading for a rail voltage: the divider as the schematic has it, the base at 0.7 V."""
    return round((0.7 + (rail_v - 0.7) * 470 / 1470) / rail.VREF * rail.FULL)


assert 2.0 < rail.volts(raw(5.0)) < 2.2             # the schematic prints 2.2 V
r = rail.Rail(path)
d = r.read()
assert d["rail_v"] is None and d["lowest_v"] is None and d["ok"] is None and not d["calibrated"]
for bad in (5.0, 3.0, 9.6, float("nan")):           # no reading yet; not the 5 V rail; not a number
    try:
        r.calibrate(bad)
        raise AssertionError(bad)
    except ValueError:
        pass

# One reading in a thousand down for a burst: seen, and its depth known before any calibration.
steady = [raw(5.02)] * 999
r.take(steady + [raw(4.42)])
d = r.read()
assert abs(d["drop_v"] - 0.6) < 0.02 and d["lowest_v"] is None, d
r.calibrate(5.02)
d = r.read()
assert abs(d["rail_v"] - 5.02) < 0.01 and abs(d["lowest_v"] - 4.42) < 0.02 and d["ok"] is False, d
# The arm moving in: 0.2 V at the point is not the rail; the whole block goes, its edges too.
r.restart()
r.take([raw(5.02)] * 500 + [raw(0.7) // 2] * 10 + [round(0.2 / 3.3 * 4095)] * 490)
assert r.read()["lowest_v"] is None and r.read()["arm_blocks"] == 1
r.take([raw(4.9)] * 1000)
now[0] = 7000
d = r.read()
assert abs(d["lowest_v"] - 4.9) < 0.02 and d["ok"] is True and d["watched_s"] == 7, d
# The calibration outlives the power switch; a broken file does not stop the bridge.
assert rail.Rail(path).offset == r.offset
for text in ("", "[]", '{"offset": null}'):
    with open(path, "w") as f:
        f.write(text)
    assert rail.Rail(path).offset is None, text


# --- the routes ---

class Writer:
    def __init__(self):
        self.data = b""

    def write(self, b):
        self.data += b

    async def drain(self):
        pass


def ask(method, where, query=None):
    w = Writer()
    req = types.SimpleNamespace(method=method, path=where, query=query or {}, length=0, headers={}, reader=None)
    asyncio.run(r.handle(req, w))
    head, _, body = w.data.partition(b"\r\n\r\n")
    return int(head.split()[1]), body


r = rail.Rail(path)
r.take(steady)
assert ask("POST", "/rail", {"volts": "5.02"})[0] == 200
assert ask("POST", "/rail", {"volts": "9.6"})[0] == 400
assert ask("POST", "/rail", {"volts": "abc"})[0] == 400 and ask("POST", "/rail")[0] == 400
assert abs(json.loads(ask("GET", "/rail")[1])["rail_v"] - 5.02) < 0.01
assert json.loads(ask("POST", "/rail", {"restart": "1"})[1])["readings"] == 0
assert ask("GET", "/rail/x")[0] == 404 and ask("DELETE", "/rail")[0] == 404
status, page = ask("GET", "/rail/page")
assert status == 200 and len(page) < 4000, len(page)
ids = set(re.findall(r"\$\('(\w)'\)", page.decode()))
assert all('id="%s"' % i in page.decode() for i in ids), ids


# --- a sampler that can't start must not stop the bridge ---

def broken():
    raise OSError("no DMA")


asyncio.run(r.task(broken))
assert "no DMA" in r.read()["error"]


# --- the program held for longer than the ring lasts is said, not hidden ---

class Slow:
    def __init__(self):
        self.gaps = [50, 2000]

    def blocks(self):
        if not self.gaps:
            raise KeyboardInterrupt
        now[0] += self.gaps.pop(0)
        return ()


r.restart()
rail.asyncio = types.SimpleNamespace(sleep=lambda s: asyncio.sleep(0))
try:
    asyncio.run(r.task(Slow))
except KeyboardInterrupt:
    pass
assert r.read()["missed_ms"] == 2000 - rail.RING_MS, r.read()


# --- the converter and the ring, on a fake RP2350 ---

class Regs(dict):
    def __getitem__(self, a):
        return self.get(a, 0)


class DMA:
    def pack_ctrl(self, **kw):
        return kw

    def config(self, **kw):
        self.cfg, self.write = kw, kw["write"]


regs = Regs()
sys.modules["machine"] = types.SimpleNamespace(ADC=lambda n: None, mem32=regs)
sys.modules["rp2"] = types.SimpleNamespace(DMA=DMA)
ADDRESS = 0x20001234
sys.modules["uctypes"] = types.SimpleNamespace(addressof=lambda b: ADDRESS)
s = rail.Sampler()
cs = regs[rail.ADC_BASE + rail.CS]
assert cs & 1 and cs >> 3 & 1 and cs >> 12 & 7 == 1, hex(cs)            # on, running, input 1 (GP27)
assert (regs[rail.ADC_BASE + rail.DIV] >> 8) + 1 == 2400                # 48 MHz / 20 kHz
assert regs[rail.ADC_BASE + rail.FCS] & 0b1001 == 0b1001                # FIFO on, DMA asked
cfg = s.dma.cfg
assert cfg["write"] % (1 << rail.RING_BITS) == 0 and cfg["ctrl"]["treq_sel"] == 48 and cfg["ctrl"]["size"] == 1
assert 0 <= s._first and s._first + s._n <= len(s._buf)
assert s.blocks() == ()
for i in range(s._n):
    s._buf[s._first + i] = i
near = s._n - 96
s.dma.write = s._base + 2 * near
assert [len(b) for b in s.blocks()] == [near]
s.dma.write = s._base + 2 * 10                                          # around the end of the ring
a, b = s.blocks()
assert (a[0], a[-1], b[0], b[-1]) == (near, s._n - 1, 0, 9)
s.dma.write = s._base
assert [len(b) for b in s.blocks()] == [s._n - 10]
print("all good")
