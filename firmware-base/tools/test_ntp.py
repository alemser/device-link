#!/usr/bin/env python3
"""Tests ntp.py on the computer: who is asked for the time, and which answers count.
Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    python3 tools/test_ntp.py
"""

import os
import re
import sys
import types

FW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "firmware")
sys.path.insert(0, FW)
import ntp   # noqa: E402

pkt = bytearray(48)
pkt[0] = 0x24                           # version 4, mode 4: a server's answer
pkt[40:44] = (3_980_000_000).to_bytes(4, "big")
assert ntp.unix(bytes(pkt)) == 3_980_000_000 - 2_208_988_800
assert ntp.unix(b"short") is None and ntp.unix(bytes(48)) is None
assert ntp.unix(ntp.REQUEST[:1] + bytes(pkt[1:])) is None, "a client's packet is no answer"
assert ntp.unix(bytes([0x24]) + bytes(39) + (1000).to_bytes(4, "big") + bytes(4)) == (1 << 32) + 1000 - 2_208_988_800


def net(gateway):
    return types.SimpleNamespace(sta=types.SimpleNamespace(ifconfig=lambda: ("1.2.3.4", "", gateway, "")))


assert ntp.hosts(net("192.168.1.1")) == ["192.168.1.1"] + list(ntp.SERVERS)
assert ntp.hosts(net("0.0.0.0")) == ntp.hosts(None) == list(ntp.SERVERS)
assert all(re.match(r"[0-9.]+$", h) for h in ntp.SERVERS), "by number: a name is looked up with the bridge stopped"
print("all good")
