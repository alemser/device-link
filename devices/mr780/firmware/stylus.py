"""The stylus's wear, from the Oceano board on the network, for the display's line 2 on the inputs with a turntable
(glass.py; docs/stylus.md).

The board's groove-catalog counts the stylus's hours and wear; its relay (mr780-vu-relay, the one that sends the
meters' levels) answers a request on the same port. Nobody types the board's address: the request goes to the whole
network until a board answers, then to that board alone; with no answer for LOST_MS the Pico asks everyone again.

    request   Pico -> board     "MRS1"
    answer    board -> Pico     "MS" 0x01 flags  uint16 hours  uint8 wear      (7 bytes, little-endian; flags: bit 0
                                the catalog was read, bit 1 a stylus is mounted: only then hours and wear count)

Asked every ASK_MS once a reading came, every SEARCH_MS until then. Always on: with no board on the network nothing
shows, and a request every 10 s is all it costs. A reading older than STALE_MS is dropped (the board went away).
"""

import struct
import time

import udp

PORT = 7092                     # the relay's port (levels.py)
REQUEST = b"MRS1"
ANSWER_SIZE = 7
FLAG_READ, FLAG_MOUNTED = 1, 2
ASK_MS = 60_000                 # wear moves a few hundredths of a percent an hour: a minute is plenty
SEARCH_MS = 10_000              # until a reading came: no board yet, or its first answer came before its first read
LOST_MS = 200_000               # three requests a minute apart unanswered: ask the whole network again
STALE_MS = 600_000
WORN = 90                       # % wear from which the line says the stylus is worn
COLUMNS = 16


def lr(left, right, width=COLUMNS):
    """left and right on one line, at least one space between; the right side kept whole if it doesn't fit."""
    if len(left) + 1 + len(right) > width:
        return (right + " " * width)[:width]
    return left + " " * (width - len(left) - len(right)) + right


def line(hours, wear):
    """The display's line 2: "Stylus  136h 14%", or "Stylus worn  95%" from WORN on."""
    if wear >= WORN:
        return lr("Stylus worn", "%d%%" % wear)
    return lr("Stylus", "%dh %d%%" % (hours, wear))


class Stylus:
    def __init__(self, broadcast=lambda: "255.255.255.255", sock_factory=None):
        self.broadcast = broadcast      # () -> the network's broadcast address, read at each request
        self.sock_factory = sock_factory
        self.sock = None
        self._poll = None
        self.ip = None                  # the board, once one answered
        self.heard_at = None            # its last answer
        self.asked_at = None
        self.reading = None             # (hours, wear) while a stylus is mounted; None: none, or not known
        self.read_at = None             # when the catalog's last reading came (mounted or not)
        self.answers = 0
        self.found = 0

    def _open(self):
        if self.sock_factory is not None:
            self.sock = self.sock_factory()
        else:
            import socket
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.setblocking(False)
            try:                        # the request goes to the whole network until a board answers
                self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            except Exception:
                pass
        self._poll = udp.poller(self.sock)

    def _fresh(self, now):
        # Times: ticks_diff is only right for 6.2 days, then it comes out negative for as long. "Within the last
        # N ms" is therefore asked as `0 <= diff < N`, and "not within" as its opposite, never as `diff >= N`.
        return self.read_at is not None and 0 <= time.ticks_diff(now, self.read_at) < STALE_MS

    def poll(self, now):
        """Asks when it is time and reads the answers, without waiting. True if a reading came."""
        if self.sock is None:
            self._open()
        if self.ip is not None and not 0 <= time.ticks_diff(now, self.heard_at) < LOST_MS:
            self.ip = None
        every = ASK_MS if self._fresh(now) else SEARCH_MS
        if self.asked_at is None or not 0 <= time.ticks_diff(now, self.asked_at) < every:
            self.asked_at = now
            try:
                self.sock.sendto(REQUEST, (self.ip or self.broadcast(), PORT))
            except OSError:
                pass                    # no Wi-Fi yet: again later
        new = False
        while udp.ready(self._poll):
            try:
                data, sender = self.sock.recvfrom(32)
            except OSError:
                break
            if len(data) != ANSWER_SIZE or data[:3] != b"MS\x01":
                continue
            if self.ip is None:
                self.ip = sender[0]
                self.found += 1
            if sender[0] != self.ip:
                continue                # another board's
            self.heard_at = now
            self.answers += 1
            flags, hours, wear = struct.unpack("<BHB", data[3:])
            if flags & FLAG_READ:       # unread: the catalog failed or isn't read yet; the last reading stays
                self.reading = (hours, wear) if flags & FLAG_MOUNTED else None
                self.read_at = now
                new = True
        return new

    def text(self, now):
        """Line 2 for an input with a turntable, or None: no board, no stylus mounted, or the reading too old."""
        if self.reading is None or not self._fresh(now):
            return None
        return line(*self.reading)

    def status(self, now):
        def age(t):
            return None if t is None else time.ticks_diff(now, t)
        return {"board": self.ip, "hours": self.reading[0] if self.reading else None,
                "wear": self.reading[1] if self.reading else None, "line": self.text(now),
                "last_answer_ms": age(self.heard_at), "last_reading_ms": age(self.read_at),
                "answers": self.answers, "found": self.found}

    async def task(self):
        import asyncio
        while True:
            try:
                self.poll(time.ticks_ms())
            except Exception as e:
                print("stylus:", repr(e))
            await asyncio.sleep_ms(500)
