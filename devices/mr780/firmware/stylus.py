"""The stylus's wear, from the Oceano board on the network, for the display's line 2 on the inputs with a turntable
(glass.py; docs/stylus.md).

The board's groove-catalog counts each stylus's hours and wear, and knows which turntable plays into which input of
this amp; its relay (mr780-vu-relay, the one that sends the meters' levels) answers a request on the same port. Nobody types the board's address: the request goes to the whole
network until a board answers, then to that board alone; with no answer for LOST_MS the Pico asks everyone again.

    request   Pico -> board     "MRS2" name     (the bridge's name in discovery: the board may serve another amp too)
    answer    board -> Pico     "MS" 0x02 flags  then for each input with a stylus:
                                uint8 length  the input's id  uint16 hours  uint8 wear
                                (little-endian; flags: bit 0 the catalog was read. An id of length 0: every input)

The wear of every input is kept, so the line is right as soon as the input changes.

Asked every ASK_MS once a reading came, every SEARCH_MS until then. Always on: with no board on the network nothing
shows, and a request every 10 s is all it costs. A reading older than STALE_MS is dropped (the board went away).
"""

import struct
import time

import udp

PORT = 7092                     # the relay's port (levels.py)
REQUEST = b"MRS2"
HEAD = b"MS\x02"
ANSWER_MAX = 256                # derived: eight inputs of at most 9 letters take 4 + 8 * 13 bytes
FLAG_READ = 1
ANY_INPUT = ""                  # the owner has one stylus on and named no turntable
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


def parse(data):
    """The answer's {input id: (hours, wear)}; None when the board hasn't read its catalog. ValueError: no answer."""
    if len(data) < 4 or data[:3] != HEAD:
        raise ValueError("not an answer")
    if not data[3] & FLAG_READ:
        return None
    readings, at = {}, 4
    while at < len(data):
        numbers = at + 1 + data[at]
        if numbers + 3 > len(data):
            raise ValueError("cut short")
        readings[data[at + 1:numbers].decode()] = struct.unpack("<HB", data[numbers:numbers + 3])
        at = numbers + 3
    return readings


class Stylus:
    def __init__(self, name, broadcast=lambda: "255.255.255.255", sock_factory=None):
        self.name = name                # () -> the bridge's name, read at each request: the chip gives its end
        self.broadcast = broadcast      # () -> the network's broadcast address, read at each request
        self.sock_factory = sock_factory
        self.sock = None
        self._poll = None
        self.ip = None                  # the board, once one answered
        self.heard_at = None            # its last answer
        self.asked_at = None
        self.readings = {}              # {input id: (hours, wear)}, replaced whole
        self.read_at = None             # when the catalog's last reading came (with a stylus or not)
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
                self.sock.sendto(REQUEST + self.name().encode(), (self.ip or self.broadcast(), PORT))
            except OSError:
                pass                    # no Wi-Fi yet: again later
        new = False
        while udp.ready(self._poll):
            try:
                data, sender = self.sock.recvfrom(ANSWER_MAX)
            except OSError:
                break
            try:
                readings = parse(data)
            except ValueError:          # UnicodeError is one too
                continue
            if self.ip is None:
                self.ip = sender[0]
                self.found += 1
            if sender[0] != self.ip:
                continue                # another board's
            self.heard_at = now
            self.answers += 1
            if readings is not None:    # unread: the catalog failed or isn't read yet; the last reading stays
                self.readings = readings
                self.read_at = now
                new = True
        return new

    def text(self, now, iid):
        """Line 2 for this input, or None: no board, no stylus known on its turntable, or the reading too old."""
        reading = self.readings.get(iid) or self.readings.get(ANY_INPUT)
        if reading is None or not self._fresh(now):
            return None
        return line(*reading)

    def status(self, now):
        def age(t):
            return None if t is None else time.ticks_diff(now, t)
        return {"board": self.ip,
                "inputs": {i: {"hours": h, "wear": w, "line": self.text(now, i)} for i, (h, w) in self.readings.items()},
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
