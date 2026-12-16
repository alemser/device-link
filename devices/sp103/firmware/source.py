"""Where the VU frames and the "now playing" packets come from: the board running sp103-vu-relay, found by itself.

Nobody types its address. The Pico asks the whole network (a UDP broadcast of the same request, docs/vu.md), and the
first board that answers is the source: from then on the requests go to it alone, and packets from any other address
are dropped, so two boards never mix on the display. When the source says nothing for LOST_MS (switched off, moved,
a new address from the router), the Pico asks the whole network again.

One Source is shared by vu.py and info.py, so both follow the same board. Until 2026-12-16 the address was a setting
("vu.relay", "info.source"): MicroPython resolves no .local names, and a broadcast needs none.
"""

import time

PORT = 7091
LOST_MS = 15000                 # the relay sends "now playing" every 5 s even in silence: three missed in a row


class Source:
    def __init__(self, broadcast=lambda: "255.255.255.255"):
        self.broadcast = broadcast      # () -> the network's broadcast address, read at each request
        self.ip = None
        self.heard_at = None
        self.found = 0                  # how many times a source was taken: more than a few says it keeps dropping

    def target(self, now):
        """Where the next request goes: the source, or everyone while there is none."""
        if self.ip is not None and time.ticks_diff(now, self.heard_at) >= LOST_MS:
            self.ip = None
        return (self.ip if self.ip is not None else self.broadcast(), PORT)

    def heard(self, ip, now):
        """A valid packet came from `ip`: True when it is the source's (the first to answer becomes it)."""
        if self.ip is None:
            self.ip = ip
            self.found += 1
        if ip != self.ip:
            return False
        self.heard_at = now
        return True

    def status(self, now):
        age = None if self.heard_at is None else time.ticks_diff(now, self.heard_at)
        return {"ip": self.ip, "last_packet_ms": age, "found": self.found}
