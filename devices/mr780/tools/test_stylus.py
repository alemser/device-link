#!/usr/bin/env python3
"""Tests stylus.py on the computer with a fake socket: the request to the whole network until a board answers, then
to it alone; another board's answers dropped; an unread answer keeps the last reading; no stylus mounted shows
nothing; asked every minute once read, every 10 s until then; the reading dropped when too old; the line's text.

    python3 tools/test_stylus.py
"""

import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

time.ticks_ms = lambda: 0
time.ticks_diff = lambda a, b: a - b

import stylus   # noqa: E402


class FakeSock:
    def __init__(self):
        self.sent, self.inbox = [], []

    def sendto(self, data, addr):
        self.sent.append((data, addr))

    def recvfrom(self, n):
        if not self.inbox:
            raise OSError(11)
        return self.inbox.pop(0)


socks = []


def factory():
    socks.append(FakeSock())
    return socks[-1]


def answer(flags, hours=0, wear=0):
    return b"MS\x01" + struct.pack("<BHB", flags, hours, wear)


READ, MOUNTED = stylus.FLAG_READ, stylus.FLAG_MOUNTED
BOARD = ("192.168.1.20", 7092)

# the text
assert stylus.line(136, 14) == "Stylus  136h 14%"
assert stylus.line(0, 0) == "Stylus     0h 0%"
assert stylus.line(1234, 89) == "Stylus 1234h 89%"
assert stylus.line(950, 95) == "Stylus worn  95%" and stylus.line(1200, 120) == "Stylus worn 120%"
assert stylus.line(65535, 50) == "65535h 50%      ", "too long: the numbers kept whole"
assert all(len(stylus.line(h, w)) == 16 for h in (0, 9, 99, 999, 9999, 65535) for w in (0, 9, 89, 90, 100, 255))

st = stylus.Stylus(lambda: "192.168.1.255", factory)
assert st.text(0) is None
st.poll(0)
s = socks[0]
assert s.sent == [(b"MRS1", ("192.168.1.255", 7092))], "the first request to the whole network"
st.poll(stylus.SEARCH_MS - 1)
assert len(s.sent) == 1
st.poll(stylus.SEARCH_MS)
assert len(s.sent) == 2, "every 10 s until a reading"

# the board answers before its first read of the catalog: found, nothing shown, still asked every 10 s
s.inbox.append((answer(0), BOARD))
s.inbox.append((answer(READ | MOUNTED, 500, 50), ("192.168.1.99", 7092)))
s.inbox.append((b"MS\x01junk", BOARD))
assert not st.poll(10_100) and st.ip == "192.168.1.20" and st.text(10_100) is None
st.poll(20_000)
assert s.sent[-1] == (b"MRS1", BOARD), "then to that board alone"

# a reading: shown, asked every minute from then on
s.inbox.append((answer(READ | MOUNTED, 136, 14), BOARD))
assert st.poll(20_100) and st.text(20_100) == "Stylus  136h 14%"
n = len(s.sent)
st.poll(20_000 + stylus.SEARCH_MS)
assert len(s.sent) == n, "a minute between requests once read"
st.poll(20_000 + stylus.ASK_MS)
assert len(s.sent) == n + 1

# the catalog failed: the last reading stays
s.inbox.append((answer(0), BOARD))
st.poll(80_100)
assert st.text(80_100) == "Stylus  136h 14%"

# the stylus taken off: nothing shown
s.inbox.append((answer(READ), BOARD))
assert st.poll(80_200) and st.text(80_200) is None and st.status(80_200)["wear"] is None
s.inbox.append((answer(READ | MOUNTED, 140, 14), BOARD))
st.poll(80_300)

# the board goes quiet: the reading too old after 10 min, and the whole network asked again
t = 80_300 + stylus.STALE_MS
st.poll(t)
assert st.text(t) is None and st.ip is None
assert s.sent[-1] == (b"MRS1", ("192.168.1.255", 7092))
# After 6.2 days ticks_diff comes out negative: a reading that old is not fresh, and the question goes out again
st.read_at, st.asked_at, st.heard_at, st.ip = 0, 0, 0, "192.168.1.20"
assert not st._fresh(-469_000_000)
n = len(s.sent)
st.poll(-469_000_000)
assert len(s.sent) == n + 1 and st.ip is None

print("all good")
