#!/usr/bin/env python3
"""Asks the meters' relay (relay/, port 7092) for 5 s of levels, as the Pico does, and says what came back: frames a
second, music or not, L and R, the bands.

    python3 tools/vu_check.py <board-ip>
"""

import math
import socket
import struct
import sys
import time

PORT = 7092


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    board = sys.argv[1]
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(0.3)
    frames, asked, start = [], 0, time.time()
    while time.time() - start < 5:
        if time.time() - asked > 2:
            sock.sendto(b"MRV1", (board, PORT))
            asked = time.time()
        try:
            data, addr = sock.recvfrom(64)
        except socket.timeout:
            continue
        if len(data) == 28 and data[:3] == b"MV\x01":
            frames.append(data)
    if not frames:
        sys.exit("no frames from %s:%d: is mr780-vu-relay running?" % (board, PORT))
    _, _, flags, left, right = struct.unpack("<2sBBff", frames[-1][:12])
    db = lambda v: "%.1f dBFS" % (20 * math.log10(v)) if v > 0 else "silence"
    print("%.1f frames a second" % (len(frames) / 5))
    print("music: %s, gate read: %s, bands: %s" % (bool(flags & 1), bool(flags & 2), bool(flags & 4)))
    print("L %s, R %s" % (db(left), db(right)))
    print("bands: " + " ".join("%3d" % b for b in frames[-1][12:]))


if __name__ == "__main__":
    main()
