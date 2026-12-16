#!/usr/bin/env python3
"""Tests, on the computer, what the Pico gets from the board beside the amp: firmware/source.py (finding that board
with nothing typed), firmware/info.py (the "NP" packet) and firmware/screens.py (the stream's name on the amp screen,
and the VU's turn).

    python3 tools/test_info.py
"""

import os
import sys
import time as real_time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

fake_time = types.ModuleType("time")
for k in dir(real_time):
    if not k.startswith("__"):
        setattr(fake_time, k, getattr(real_time, k))
fake_time.ticks_add = lambda a, b: a + b
fake_time.ticks_diff = lambda a, b: a - b
sys.modules["time"] = fake_time

import info      # noqa: E402
import names     # noqa: E402
import screens   # noqa: E402
import source    # noqa: E402

sys.modules["time"] = real_time
fails = 0


def check(ok, what):
    global fails
    fails += not ok
    print("%-5s %s" % ("ok" if ok else "FAIL", what))


def packet(fields, playing=True):
    flags = 1 if playing else 0
    return b"NP\x01" + bytes([flags]) + "\x1f".join(fields).encode()


def time_a4(elapsed, side_left, artist="Pink Floyd", title="Time", pos="A4", track="4"):
    return [artist, title, pos, str(elapsed), "421", "A", track, "5", str(side_left), "312", "62"]


# --- info.py: the packet ---------------------------------------------------------
i = info.Info()
i.on = True
i.feed(packet(time_a4(161, 544)), 1000)
check(i.data["artist"] == "Pink Floyd" and i.data["stylus_hours"] == 312 and i.data["stylus_wear"] == 62,
      "reads the packet's fields")
check(i.playing and i.stream_seq == 0, "playing; no streaming")
i.feed(packet(time_a4(161, 544), playing=False, ), 2000)
check(not i.playing, "stopped")
i.feed(packet(["x"]), 3000)
check(i.data["stylus_hours"] is None, "fields missing at the end: None")
i.feed(packet(time_a4(10, 20)[:9] + ["abc", "62"]), 3500)
check(i.data["stylus_hours"] is None, "broken number: None")
check(i.fresh(3500 + info.STALE_MS - 1) and not i.fresh(3500 + info.STALE_MS), "no packet for 15 s: no longer valid")
check(set(i.status(3500)) == {"on", "packets", "last_packet_ms", "playing", "stream"}, "the status for the app")


BOARD, OTHER = "192.168.178.121", "192.168.178.50"


class FakeSock:
    """The network: keeps the requests, and delivers the queued packets (bytes = from BOARD; or (bytes, ip))."""
    def __init__(self, *a):
        self.sent, self.queue, self.options = [], [], []

    def setblocking(self, f):
        pass

    def setsockopt(self, *a):
        self.options.append(a)

    def sendto(self, data, addr):
        self.sent.append((data, addr))

    def recvfrom(self, n):
        if not self.queue:
            raise OSError(11)
        item = self.queue.pop(0)
        data, ip = item if isinstance(item, tuple) else (item, BOARD)
        return data, (ip, 7091)

    def close(self):
        pass


info.socket = types.SimpleNamespace(socket=FakeSock, AF_INET=2, SOCK_DGRAM=2, SOL_SOCKET=1, SO_BROADCAST=6)
i = info.Info(source.Source(lambda: "192.168.178.255"))
i.configure(True)
check(not i.poll(0) and i.sock.sent == [(b"SUB2\x02", ("192.168.178.255", 7091))],
      "no source yet: asks the whole network, for what is playing only")
check(i.sock.options == [(1, 6, 1)], "the socket may send to the whole network")
i.sock.queue += [b"lixo", "NP\x01\x01Björk".encode("utf-8"), packet(time_a4(1, 2))]
check(i.poll(100) and i.packets == 1, "ignores garbage and non-ASCII packets")
check(i.source.ip == BOARD, "the board that answered is the source")
i.poll(2000)
check(i.sock.sent[-1] == (b"SUB2\x02", (BOARD, 7091)), "from then on asks that board alone")
i.sock.queue.append((packet(time_a4(5, 6, artist="Other")), OTHER))
check(not i.poll(2100) and i.data["artist"] == "Pink Floyd", "a packet from another board is dropped")
i.configure(False)
check(i.sock is None and not i.poll(2200) and not i.fresh(2200), "off: closes and doesn't ask")

# --- source.py: the board is found, kept and looked for again ----------------------------------
src = source.Source(lambda: "10.0.0.255")
check(src.target(0) == ("10.0.0.255", 7091) and src.status(0) == {"ip": None, "last_packet_ms": None, "found": 0},
      "nothing heard: the request goes to everyone")
check(src.heard(BOARD, 100) and src.target(200) == (BOARD, 7091), "the first to answer becomes the source")
check(not src.heard(OTHER, 300) and src.ip == BOARD, "a second board doesn't take its place while it answers")
check(src.target(100 + source.LOST_MS - 1) == (BOARD, 7091), "quiet for less than 15 s: still the source")
check(src.target(100 + source.LOST_MS) == ("10.0.0.255", 7091) and src.ip is None,
      "quiet for 15 s: asks everyone again")
check(src.heard(OTHER, 20000) and src.target(20001) == (OTHER, 7091) and src.found == 2,
      "whoever answers now is the source (a new address, another board)")
shared = source.Source()
a, b = info.Info(shared), info.Info(shared)
check(a.source is b.source and shared.target(0) == ("255.255.255.255", 7091),
      "one source can serve the VU and what is playing; without a network, the plain broadcast")

# --- screens.py: the VU's turn ---------------------------------------------------
i = info.Info()
i.on = True
s = screens.Screens(i)
check(s.pick(0, False, True) == "vu" and s.key == "vu", "music playing: the VU")
check(s.pick(0, False, False) is None, "no music: the amp's screen")
check(s.pick(0, True, True) is None, "standby: the amp's own screen")
i.feed(packet(time_a4(0, 900)), 0)
check(s.pick(100, False, False) is None and not hasattr(s, "lines"),
      "the stylus hours no longer take the display (the Oceano's app shows them)")

# --- streaming: the name on the amp's screen ---------------------------------------------------
EMPTY11 = [""] * 11                     # nothing from groove-identity: no record playing
bt_sbc = packet(EMPTY11 + ["bluetooth", "SBC", "44100", "16", "328"], playing=False)
airplay = packet(EMPTY11 + ["airplay", "", "44100", "16", ""], playing=False)
silent = packet(EMPTY11, playing=False)

i.feed(airplay, 0)
check(s.stream_label(0) == "AirPlay", "AirPlay playing: the name")
check(names.rewrite("Volume -40.00 dB", "DAB" + " " * 13, names.validate({"inputs": {"DAB": "Streaming"}}), "AirPlay")
      == ("Volume -40.00 dB", "AirPlay         "), "on the amp's screen, \"AirPlay\" instead of \"Streaming\"")
check(names.rewrite("Volume -40.00 dB", "DAB" + " " * 13, names.validate({"inputs": {"DAB": "Streaming"}}), None)
      == ("Volume -40.00 dB", "Streaming       "), "no streaming: the chosen name")
check(names.rewrite("Volume -40.00 dB", "CD" + " " * 14, names.validate({}), "AirPlay")[1] == "CD" + " " * 14,
      "  only on the streaming input (DAB)")

i.feed(bt_sbc, 1000)
check(s.stream_label(1000) == chr(screens.BT) + " Bluetooth", "Bluetooth: the symbol and the name")
check(s.pick(1000, False, False) is None, "Bluetooth started: no quality screen (the Oceano's app shows it)")
i.feed(silent, 13000)
check(s.stream_label(13000) is None, "streaming stopped: no name")
check(s.stream_label(13000 + info.STALE_MS) is None, "no packets: no name")

check(screens.with_bt_glyph(bytes(range(64)))[:56] == bytes(range(56))
      and screens.with_bt_glyph(bytes(64))[56:] == screens.BT_GLYPH, "the Bluetooth symbol in glyph 7; the amp's others stay")

# --- names.py: an old names.json ---------------------------------------------------
old = names.validate({"vu": {"on": True, "relay": "192.168.178.99"},
                      "info": {"on": True, "mode": "fixed", "source": "192.168.178.99", "turntable": ["TUNER"]}})
check("info" not in old and old["vu"] == {"on": True, "auto": True, "layout": "bars"},
      "old names.json: the info screens and the source's address are dropped, the VU stays on")

# udp.py: with poll (MicroPython), recv() is only called with a packet queued.
import udp   # noqa: E402


class FakePoll:
    def register(self, sock, mask):
        self.sock = sock

    def ipoll(self, timeout):
        return iter([(self.sock, 1)] if self.sock.queue else [])


class CountingSock(FakeSock):
    recvs = 0

    def recvfrom(self, n):
        CountingSock.recvs += 1
        return FakeSock.recvfrom(self, n)


real_select = udp.select
udp.select = types.SimpleNamespace(poll=FakePoll, POLLIN=1)
info.socket = types.SimpleNamespace(socket=CountingSock, AF_INET=2, SOCK_DGRAM=2, SOL_SOCKET=1, SO_BROADCAST=6)
i = info.Info()
i.configure(True)
for t in range(0, 1000, 10):
    i.poll(t)
check(CountingSock.recvs == 0 and isinstance(i._poll, FakePoll), "empty queue: doesn't even call recv (no error)")
i.sock.queue.append(packet(time_a4(1, 2)))
check(i.poll(1000) and CountingSock.recvs == 1, "with a packet: reads just that one")
i.configure(False)
check(i._poll is None, "off: drops the poll along with the socket")
udp.select = real_select
check(udp.poller(FakeSock()) is None and udp.ready(None), "socket without poll: falls back to recvfrom with an error, as before")

print("\nall good" if not fails else "\n%d failure(s)" % fails)
sys.exit(1 if fails else 0)
