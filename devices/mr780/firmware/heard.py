"""Listens to the remote's line (flat line 21, GP6) and decodes what the amp's IR receiver hears: the keys of the
owner's remote, and the bridge's own sends.

SAFETY: reading only. The pin is the one ir.py already holds as an input; this module makes no Pin, sets no level
and no pull. The PIO only samples the line, RATE times a second, into a ring.

NEC: a 9 ms mark (line at 0), a 4.5 ms space, then 32 bits, each a 0.56 ms mark and a 0.56 ms (0) or 1.69 ms (1)
space, LSB first: address, its inverse (or a second address byte), command, its inverse. A held key repeats as a
9 ms mark, a 2.25 ms space and one short mark. Anything else with at least MIN_RUNS runs is kept raw, in samples.

Shorter bursts are noise, counted and not kept: on 2026-12-22 the line carried 62 lows of 0.1 to 0.4 ms, 16.5 ms
apart, for the 18 s after BLUETOOTH was selected (pairing). No remote sends so little.
"""

SM_ID = 9                       # PIO2, state machine 1
RATE = 10_000                   # samples a second: 100 µs each, five or six to a 0.56 ms mark
RING_BITS = 11                  # 2^11 bytes = 512 words = 1.6 s of line
POLL_MS = 100
IDLE = 0xFFFFFFFF               # 32 samples of a released line
GAP = 150                       # samples released (15 ms) that end a burst
KEPT = 16
RAW_KEPT = 80
MIN_RUNS = 9                    # a code has at least four marks and their spaces after its leader
OWN_MS = 400                    # a burst this soon after one of the bridge's sends is the bridge's own


def decode(burst):
    """A burst, as run lengths in samples (line at 0, released, at 0, ...), into what it says. None: noise."""
    n = len(burst)
    if n >= 3 and 70 <= burst[0] <= 110:
        if n >= 67 and 35 <= burst[1] <= 55:
            out = [0, 0, 0, 0]
            for i in range(32):
                if burst[3 + 2 * i] > 11:
                    out[i // 8] |= 1 << (i % 8)
            return {"address": "%02X" % out[0], "address2": "%02X" % out[1], "command": "%02X" % out[2],
                    "ok": out[2] ^ out[3] == 0xFF}
        if n == 3 and 15 <= burst[1] <= 30:
            return {"repeat": True}
    if n < MIN_RUNS:
        return None
    return {"raw": burst[:RAW_KEPT], "runs": n}


class Decoder:
    """Words of 32 samples (the earliest in bit 0) into bursts."""

    def __init__(self):
        self.level = 1
        self.run = 0
        self.burst = []

    def feed(self, word):
        """One word. Returns the burst it ended (a list of run lengths), or None."""
        if word == IDLE and self.level == 1:
            self.run += 32
            return self._gap()
        for i in range(32):
            bit = word >> i & 1
            if bit == self.level:
                self.run += 1
                continue
            if self.burst or self.level == 0:       # the released time before a burst's first mark is not part of it
                self.burst.append(self.run)
            self.level, self.run = bit, 1
        return self._gap()

    def _gap(self):
        if self.level == 1 and self.burst and self.run >= GAP:
            burst, self.burst = self.burst, []
            return burst
        return None


def _program():
    import rp2

    @rp2.asm_pio(in_shiftdir=rp2.PIO.SHIFT_RIGHT, autopush=True, push_thresh=32)
    def _sample():
        in_(pins, 1)

    return _sample


class Listener:
    def __init__(self, remote):
        from pio_ring import PioRing
        import ir_codes
        self.remote = remote
        self.names = {"%02X" % c: k for k, c in ir_codes.COMMANDS.items()}
        self.address = "%02X" % ir_codes.ADDRESS
        self.ring = PioRing(SM_ID, _program(), RING_BITS, freq=RATE, in_base=remote.line)
        self.decoder = Decoder()
        self.heard = []                 # the last KEPT, oldest first
        self.count = 0
        self.noise = 0                  # bursts too short to be a code
        self.noise_ms = None            # when the last one came
        self.on_heard = None            # called with each entry that is not a repeat (the diagnosis recorder)
        self._sent = remote.sent
        self._own_ms = None

    def _take(self, burst, now):
        import time
        what = decode(burst)
        if what is None:
            self.noise += 1
            self.noise_ms = now
            return
        if what.get("repeat"):
            if self.heard:
                self.heard[-1]["repeats"] += 1
            return
        self.count += 1
        what["at_ms"] = now
        what["repeats"] = 0
        what["own"] = self._own_ms is not None and time.ticks_diff(now, self._own_ms) < OWN_MS
        if what.get("address") == self.address and what.get("command") in self.names:
            what["key"] = self.names[what["command"]]
        self.heard.append(what)
        if len(self.heard) > KEPT:
            self.heard.pop(0)
        if self.on_heard:
            self.on_heard(what)

    async def task(self):
        import time
        import asyncio
        while True:
            now = time.ticks_ms()
            if self.remote.sent != self._sent or self.remote.sending():
                self._sent, self._own_ms = self.remote.sent, now
            for w in self.ring.read():
                burst = self.decoder.feed(w)
                if burst:
                    self._take(burst, now)
            await asyncio.sleep_ms(POLL_MS)

    async def handle(self, req, writer):
        """GET /heard: the last codes heard on the remote's line, the newest last."""
        import time
        from web import discard, reply_json
        await discard(req)
        if req.method != "GET":
            return await reply_json(writer, {"error": "GET"}, "405 Method Not Allowed")
        now = time.ticks_ms()
        out = []
        for h in self.heard:
            e = {k: v for k, v in h.items() if k != "at_ms"}
            e["ago_s"] = time.ticks_diff(now, h["at_ms"]) // 1000
            out.append(e)
        noise_ago = None if self.noise_ms is None else time.ticks_diff(now, self.noise_ms) // 1000
        await reply_json(writer, {"count": self.count, "noise": self.noise, "noise_ago_s": noise_ago,
                                  "line": self.remote.line.value(), "heard": out})
