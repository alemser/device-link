#!/usr/bin/env python3
"""Tests levels.py on the computer with a fake socket: the request to the whole network until a board answers, then
to it alone; another board's frames dropped; music on and off; stale after 1 s; the scale following the music; the
bands; nothing sent or read with the VU off.

    python3 tools/test_levels.py
"""

import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

time.ticks_ms = lambda: 0
time.ticks_diff = lambda a, b: a - b

import levels   # noqa: E402
import meter    # noqa: E402


class FakeSock:
    def __init__(self):
        self.sent, self.inbox, self.closed = [], [], False

    def sendto(self, data, addr):
        self.sent.append((data, addr))

    def recvfrom(self, n):
        if not self.inbox:
            raise OSError(11)
        return self.inbox.pop(0)

    def close(self):
        self.closed = True


socks = []


def factory():
    socks.append(FakeSock())
    return socks[-1]


def frame(l, r, flags=1, bands=None):
    data = struct.pack("<2sBBff", b"MV", 1, flags | (4 if bands else 0), l, r)
    return data + bytes(bands if bands else [0] * 16)


live = meter.Live()
lv = levels.Levels(live, lambda: "192.168.1.255", factory)
assert not lv.poll(0) and socks == [], "off: nothing opened, nothing sent"
lv.want(True)
lv.poll(0)
s = socks[0]
assert s.sent == [(b"MRV1", ("192.168.1.255", 7092))], "the first request to the whole network"
lv.poll(1000)
assert len(s.sent) == 1, "again only after 2 s"

# a board answers: from then on, the requests go to it alone, and another board's frames are dropped
s.inbox.append((frame(0.125, 0.0625), ("192.168.1.20", 7092)))
s.inbox.append((frame(0.9, 0.9), ("192.168.1.99", 7092)))
s.inbox.append((b"MV\x01junk", ("192.168.1.20", 7092)))
assert lv.poll(1100) and lv.ip == "192.168.1.20" and lv.frames == 1
assert live.raw_l == levels.tenths_db(0.125) - lv.top10 and live.raw_r < live.raw_l
assert lv.top10 == levels.tenths_db(0.125) + levels.AUTO_HEADROOM_10, "the top: the loudest frame + the headroom"
lv.poll(2000)
assert s.sent[-1] == (b"MRV1", ("192.168.1.20", 7092))
assert lv.playing(2000) and not lv.playing(1100 + levels.STALE_MS), "stale after 1 s without a frame"

# the scale's top falls slowly with quieter music, and rises at once
top = lv.top10
for k in range(10):
    s.inbox.append((frame(0.015625, 0.015625), ("192.168.1.20", 7092)))
    lv.poll(2100 + k * 46)
assert top - 10 <= lv.top10 < top, "1 dB a second"
s.inbox.append((frame(0.5, 0.5), ("192.168.1.20", 7092)))
lv.poll(3000)
assert lv.top10 == levels.tenths_db(0.5) + levels.AUTO_HEADROOM_10

# no music: frames still come, the meters stop
s.inbox.append((frame(0.5, 0.5, flags=0), ("192.168.1.20", 7092)))
lv.poll(3046)
assert not lv.playing(3046) and lv.frames == 13

# the bands, 0..255 -> 0..1000
s.inbox.append((frame(0.5, 0.5, bands=list(range(0, 256, 17))), ("192.168.1.20", 7092)))
lv.poll(3092)
assert live.raw_b == [b * 1000 // 255 for b in range(0, 256, 17)]
live.step(3092)
assert live.b[15] == 1000 and live.b[0] == 0

# the board silent for 15 s: the whole network asked again
lv.poll(3092 + levels.LOST_MS)
assert lv.ip is None and s.sent[-1][1] == ("192.168.1.255", 7092)

# off: closed, nothing more
lv.want(False)
assert s.closed and not lv.playing(3092 + levels.LOST_MS) and not lv.poll(99999)
# After 6.2 days ticks_diff comes out negative: a frame that old is not music playing, and the request goes out again
old = levels.Levels(meter.Live(), lambda: "192.168.1.255", factory)
old.want(True)
old.poll(0)
old.heard_at, old.music, old.ip = 0, True, "192.168.1.20"
assert old.playing(500) and not old.playing(-469_000_000)
n = len(socks[-1].sent)
old.poll(-469_000_000)
assert len(socks[-1].sent) == n + 1 and old.ip is None, "asked again, of the whole network"

print("all good")
