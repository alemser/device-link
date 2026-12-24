"""Runs on MicroPython with the csp module (csp/): the same work by the bridge's own Python and by core.c, timed on the
same processor. run.py starts it on the emulator, whose clock counts instructions: 1 us there is 1000 instructions.
"""
import gc
import struct
import time

import csp

import amp_state   # noqa: E402
import buslog   # noqa: E402
import device   # noqa: E402
import hd44780   # noqa: E402
import room   # noqa: E402
import json   # noqa: E402
import names   # noqa: E402
import settings   # noqa: E402
import vu   # noqa: E402

FLAT = {"inputs.TUNER": "Rega Planar 2", "inputs.CD": "Yamaha CD-S300", "boot.0": "Welcome"}
PATCH = json.dumps(FLAT)
with open("words.bin", "rb") as f:
    raw = f.read()
words = struct.unpack("<%dH" % (len(raw) // 2), raw)
frames = [struct.pack("<2sBBff", b"VU", 1, 1, 0.01 * (1 + i * 7 % 23), 0.012 * (1 + i * 5 % 19)) for i in range(64)]
all_frames = b"".join(frames)

cfg = settings.patch(names.validate({}), FLAT)
bus = hd44780.Bus()
log = buslog.BusLog(bus)
amp = amp_state.AmpState(cfg["inputs"])
assert csp.setup(PATCH)


class Sock:
    packet = None

    def recvfrom(self, n):
        if self.packet is None:
            raise OSError(11)
        got, self.packet = self.packet, None
        return got, ("192.0.2.1", 7091)

    def sendto(self, *a):
        pass


meter = vu.Vu()
ms = 0


def feed():
    for w in words:
        bus.feed(w)
        log.add(1000, w)


def screen():
    l1, l2 = bus.take()
    names.rewrite(l1, l2, cfg, None)
    amp.update(l1, l2, 1000, False)


def state():
    return json.dumps(amp.to_dict())


at = 0


def frame():
    global at, ms
    ms += 46
    meter.sock.packet = frames[at % 64]
    at += 1
    meter.poll(ms)
    meter.lines()


def describe():
    device.forget()
    return json.dumps(device.describe("c0ffee00", "SP103-TEST", cfg["inputs"]))


def patch():
    settings.patch(cfg, json.loads(PATCH))


def csv():
    n = 0
    for piece in log.csv(0):
        n += piece.count("\n")
        if n > 100:
            return


def timed(fn, times):
    gc.collect()
    t = time.ticks_us()
    for _ in range(times):
        fn()
    return time.ticks_diff(time.ticks_us(), t) / times


def c(what, data, times):
    t = time.ticks_us()
    csp.run(what, data, times)
    return time.ticks_diff(time.ticks_us(), t) / times


def row(name, fn, times, cc, per=1):
    py = timed(fn, times)
    gc.collect()
    gc.disable()
    a = gc.mem_alloc()
    fn()
    a = gc.mem_alloc() - a
    gc.enable()
    print("BENCH|%s|%.3f|%.3f|%d" % (name, py / per, cc / per, a / per))


room.running()                      # collects as often as the bridge does
print("CLOCK", c(8, b"", 100))      # must say 1000: a million instructions
row("bus word", feed, 5, c(0, raw, 50), len(words))
row("screen", screen, 50, c(1, b"", 300))
row("state json", state, 50, c(2, b"", 300))
for i, layout in enumerate(vu.LAYOUTS):
    meter.configure({"on": True, "auto": True, "layout": layout})
    meter.sock = Sock()
    csp.run(7, bytes([i]), 1)
    row("vu " + layout, frame, 200, c(3, all_frames, 300))
row("device json", describe, 10, c(4, b"", 300))
row("settings patch", patch, 10, c(5, PATCH.encode(), 300))
row("log csv, 100 lines", csv, 3, c(6, b"", 50))
print("SCREEN", amp.screen, amp.lcd, csp.run(2, b"", 1), len(state()))
print("BENCH END")
