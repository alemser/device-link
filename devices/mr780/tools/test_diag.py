#!/usr/bin/env python3
"""Tests the diagnosis recorder (firmware/diag.py) on the computer: the knob decoding, the scrolling filter, the
files on flash, and that it never drives a pin.

    python3 tools/test_diag.py
"""

import os
import re
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.join(HERE, "..", "firmware")
sys.path.insert(0, FW)

# MicroPython's ticks, for CPython
time.ticks_ms = lambda: int(time.monotonic() * 1000)
time.ticks_diff = lambda a, b: a - b
time.ticks_add = lambda a, b: a + b

import board  # noqa: E402
import diag   # noqa: E402

# By the clock: turns that take 11 ms each still give one "second" a second, and a late turn is not carried over
every, due = diag.Every(1000, 0), []
for ms in range(0, 10_000, 11):
    if every.due(ms):
        due.append(ms)
assert len(due) == 9 and all(0 <= ms - 1000 * (i + 1) < 11 for i, ms in enumerate(due)), due
assert not every.due(9_990) and every.due(14_500) and not every.due(14_990) and every.due(15_000)

# The encoder: each Gray-code step one way is +1, the other way -1; both bits at once is a skip.
for seq, sign in (((0, 1, 3, 2, 0), 1), ((0, 2, 3, 1, 0), -1)):
    for a, b in zip(seq, seq[1:]):
        assert diag.quad(a, b) == (sign, False), (a, b)
assert diag.quad(0, 3) == (0, True) and diag.quad(1, 2) == (0, True)
assert diag.quad(2, 2) == (0, False)

# A knob line's level: the board measured 3.15 V at rest (2026-12-22)
assert diag.level(3.15) == 1 and diag.level(0.3) == 0 and diag.level(1.6) is None

# Line 2's scrolling title is not a change; a new text is
assert diag.scrolled("C 44.1kHz Refuge", " 44.1kHz Refugee")
assert diag.scrolled("C 44.1kHz Refuge", "44.1kHz Refugee-")
assert not diag.scrolled("   Volume  -36dB", "   Volume  -35dB")
assert diag.scrolled("C 44.1kHz Refuge", "kHz Refugee-Oi M")     # 7 characters in a second (seen 2026-12-22)
assert not diag.scrolled(None, "    PHONES      ")
assert not diag.scrolled("    BLUETOOTH   ", "    PHONES      ")
assert not diag.scrolled("  WARM UP  19   ", "  WARM UP  18   ")

# A turn: four steps clockwise, then still: one event once TURN_QUIET_MS has gone by
t = diag.Turn("vol")
ms = 0
for bits in (3, 2, 0, 1, 3):
    t.feed(bits, ms)
    ms += 10
assert t.done(ms) is None
e = t.done(ms + diag.TURN_QUIET_MS)
assert e["steps"] == -4 or e["steps"] == 4, e
assert e["skips"] == 0 and e["changes"] == 4 and e["rest"] == 3
assert t.done(ms + 2 * diag.TURN_QUIET_MS) is None
t.feed(None, ms)                # a line between levels: ignored
assert t.bits == 3

# The store: files roll over at file_bytes; the oldest go once max_bytes is reached
with tempfile.TemporaryDirectory() as tmp:
    d = os.path.join(tmp, "diag")
    s = diag.Store(d, file_bytes=100, max_bytes=350, reserve=0)
    line = "x" * 39 + "\n"
    for _ in range(20):
        assert s.write([line])
    sizes = s.files()
    assert sum(z for _, z in sizes) <= 350, sizes
    assert all(z <= 100 for _, z in sizes), sizes
    assert sizes[-1][0] == "%04d.jsonl" % s.n
    assert s.read(sizes[-1][0], 0).endswith("\n")
    assert s.read("../secrets.py", 0) is None
    s2 = diag.Store(d, file_bytes=100, max_bytes=350, reserve=0)    # a restart goes on from the last file
    assert s2.n == s.n
    s.clear()
    assert s.files() == []

# Saving never needs the whole buffer in one piece of memory: on 2026-12-24 the amp's bridge had no 12 KB piece free, so
# no save worked again and every later line was lost. Each write to the file is one line.
with tempfile.TemporaryDirectory() as tmp:
    real_open, writes = open, []

    class Watched:
        def __init__(self, f):
            self.f = f

        def __enter__(self):
            return self

        def __exit__(self, *_):
            self.f.close()

        def write(self, text):
            writes.append(len(text))
            return self.f.write(text)

    rec = diag.Diag.__new__(diag.Diag)
    rec.store, rec.on, rec.counts, rec.lost, rec.buf, rec.buf_len = diag.Store(os.path.join(tmp, "d")), True, {}, 0, [], 0
    for i in range(200):
        rec.log({"e": "remote", "n": i})
    text = "".join(rec.buf)
    diag.open = lambda *a: Watched(real_open(*a))
    try:
        rec.flush()
    finally:
        del diag.open
    name, size = rec.store.files()[-1]
    assert max(writes) < 100, max(writes)
    assert size == len(text) and real_open(os.path.join(tmp, "d", name)).read() == text
    assert rec.buf == [] and rec.buf_len == 0

# SAFETY: diag.py only reads. No output, no pull, no pin value written, no interrupt on a pin.
src = open(os.path.join(FW, "diag.py")).read()
code = "\n".join(l for l in src.splitlines() if not l.strip().startswith("#"))
code = re.sub(r'"""[\s\S]*?"""', "", code)
assert "Pin.OUT" not in code and "PULL" not in code and "irq(" not in code
assert not re.search(r"\.value\(\s*[^)\s]", code), "a pin's value written"
assert "Pin" not in code             # every pin comes from the module that owns it
assert board.SOURCE_PINS == (18, 19) # lines 15, 16 through 100 kΩ (docs/interposer.md, the pin table)
assert "mem32" not in code and "settime" not in code   # no register written; the Pico's clock is never set

# ponte.py starts it, importing it inside start() so a failure cannot take the bridge down
p = open(os.path.join(FW, "ponte.py")).read()
assert 'routes["/diag"]' in p and 'start("diag", _diag)' in p
assert re.search(r"def _diag\(\):\n\s+from diag import Diag", p)
assert not re.search(r"^    from diag import", p.split("def _diag")[0], re.M)

# The folder on flash must not share a name with a module: on 2026-12-22 a folder "diag" made MicroPython import it
# instead of diag.py on the next start, and the bridge restarted in a loop.
modules = {n[:-3] for n in os.listdir(FW) if n.endswith(".py")}
assert diag.DIR not in modules and diag.DIR not in ("old", "new"), diag.DIR
# The time, asked without ever stopping the bridge: no name looked up, the answer polled for between sleeps. Until
# 2026-12-23 ntptime.time() did both inside one call: 7 to 14 s frozen every 10 minutes with the internet down.
import asyncio   # noqa: E402
import types     # noqa: E402
import ntp       # noqa: E402
assert not re.search(r"import ntptime|getaddrinfo", open(os.path.join(FW, "diag.py")).read())
pkt = bytearray(48)
pkt[0] = 0x24                           # version 4, mode 4: a server's answer
pkt[40:44] = (3_980_000_000).to_bytes(4, "big")


class NtpSock:
    made = []

    def __init__(self, *a):
        self.sent, self.inbox, self.closed, self.blocking = [], [], False, True
        NtpSock.made.append(self)

    def setblocking(self, on):
        self.blocking = on

    def sendto(self, data, addr):
        self.sent.append((data, addr))
        self.inbox = list(NtpSock.answers)

    def recv(self, n):
        if not self.inbox or self.inbox[0] is None:
            del self.inbox[:1]
            raise OSError(11)
        return self.inbox.pop(0)

    def close(self):
        self.closed = True


real_socket = sys.modules.get("socket")
sys.modules["socket"] = types.SimpleNamespace(socket=NtpSock, AF_INET=2, SOCK_DGRAM=2)
NtpSock.answers = [None, bytes(pkt)]    # nothing yet, then the answer
assert asyncio.run(diag.Diag._ntp(None, "192.168.1.1")) == 3_980_000_000 - 2_208_988_800
sock = NtpSock.made[-1]
assert sock.sent == [(b"\x1b" + bytes(47), ("192.168.1.1", 123))] and sock.closed and sock.blocking is False
NtpSock.answers = []                    # no answer at all: None after WAIT_MS, and the loop turned all the while
ntp.WAIT_MS = 300
turns = [0]


async def no_answer():
    async def turning():
        while True:
            turns[0] += 1
            await asyncio.sleep(0.01)
    other = asyncio.create_task(turning())
    got = await diag.Diag._ntp(None, "192.168.1.1")
    other.cancel()
    return got

assert asyncio.run(no_answer()) is None and turns[0] > 10 and NtpSock.made[-1].closed
sys.modules["socket"] = real_socket

print("all good")
