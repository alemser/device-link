#!/usr/bin/env python3
"""A stand-in for mr780-vu-relay, on the computer: answers the Pico's "MRV1" with ~21.5 frames a second of made-up
music (a kick, a snare, hats; L, R and 16 bands), so the meters can be tried on the display without the board.
The frame is the relay's (firmware/levels.py, docs/vu.md).

    python3 tools/fake_relay.py [seconds]        # default 60; Ctrl-C ends it
"""

import math
import socket
import struct
import sys
import time

PORT = 7092
RATE = 44100 / 2048             # the detector's frames a second


def levels(t):
    beat = (t * 2.05) % 1
    kick = math.exp(-beat * 7)
    snare = math.exp(-((t * 2.05 + 0.5) % 1) * 8)
    hats = math.exp(-((t * 4.1) % 1) * 11)
    base = 0.08 + 0.03 * math.sin(t * 0.8)
    left = base + 0.22 * kick + 0.05 * snare
    right = base * 0.9 + 0.2 * math.exp(-((t * 2.05 + 0.03) % 1) * 7) + 0.05 * snare
    bands = []
    for i in range(16):
        low, high = max(0.0, 1 - i / 5), max(0.0, (i - 9) / 6)
        mid = 1 - low - high
        v = 0.55 - i * 0.02 + 0.1 * math.sin(t * (1.3 + i * 0.37) + i)
        v += 0.4 * low * kick + 0.3 * mid * snare + 0.35 * high * hats
        bands.append(max(0, min(255, int(v * 255))))
    return min(1.0, left), min(1.0, right), bands


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 60
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("", PORT))
    sock.setblocking(False)
    subs = {}
    start = time.time()
    next_at = start
    sent = 0
    while time.time() - start < seconds:
        now = time.time()
        try:
            while True:
                data, addr = sock.recvfrom(64)
                if data == b"MRV1":
                    if addr not in subs:
                        print("subscriber", addr)
                    subs[addr] = now + 6
        except BlockingIOError:
            pass
        subs = {a: u for a, u in subs.items() if u > now}
        if now >= next_at:
            next_at += 1 / RATE
            left, right, bands = levels(now - start)
            frame = struct.pack("<2sBBff", b"MV", 1, 1 | 2 | 4, left, right) + bytes(bands)
            for addr in subs:
                sock.sendto(frame, addr)
                sent += 1
        time.sleep(0.002)
    print("frames sent:", sent)


if __name__ == "__main__":
    main()
