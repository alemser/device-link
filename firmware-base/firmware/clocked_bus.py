"""Listens to a three-wire clocked bus with the PIO, never driving it, and cuts what it hears into frames.

The bus: chip select (active at 0), clock and data, LSB first, valid on the rising clock edge. A frame is one stretch
with chip select at 0. The pins are GP2, GP3 and GP4, the clock always in the middle. By default GP2 = chip select
and GP4 = data (the CD-S300); Sniffer(cs=2, data=0) takes them the other way round (the MR 780 through its
interposer, where the flat's line 1 is the data and line 3 the chip select).

The PIO pushes MARKER when chip select falls, then one word per byte (bits 24-31); a partial byte is dropped.

SAFETY: the pins are inputs, always, with no pull resistors. Nothing here drives them.
"""

MARKER = 0xFFFFFFFF
BUS_PINS = (2, 3, 4)            # in_base = GP2: bit 0 and bit 2 are chip select and data, bit 1 the clock


def byte_of(word):
    """The data byte of a sniffer word, or None for a frame marker or a malformed word."""
    if word == MARKER or word & 0xFFFFFF:
        return None
    return word >> 24


class Framer:
    """Sniffer words back into frames. A frame ends at the next MARKER, or, with `size`, as soon as it holds `size`
    bytes (the rest until the next MARKER is dropped)."""

    def __init__(self, size=None):
        self.size = size
        self.frame = None               # the frame in progress; None until the first MARKER
        self.bad = 0                    # words that were neither a marker nor a byte

    def feed(self, word):
        """One word. Returns the frame this word closed (a bytearray, never empty), or None."""
        if word == MARKER:
            return self.close(reopen=True)
        b = byte_of(word)
        if b is None:
            self.bad += 1
        elif self.frame is not None:
            self.frame.append(b)
            if len(self.frame) == self.size:
                return self.close()
        return None

    def close(self, reopen=False):
        frame, self.frame = self.frame, (bytearray() if reopen else None)
        return frame or None


def _program(cs, data):
    """The PIO program for chip select on bit `cs` and data on bit `data` of the three pins."""
    import rp2

    @rp2.asm_pio(in_shiftdir=rp2.PIO.SHIFT_RIGHT, out_shiftdir=rp2.PIO.SHIFT_RIGHT)
    def _bus():
        # jmp_pin = chip select. The clock is polled through the OSR so a rising chip select ends the frame mid-byte.
        wrap_target()
        label("start")
        wait(0, pin, cs)            # chip select falls: a frame begins
        mov(isr, invert(null))
        push(block)                 # MARKER
        label("byte")
        set(y, 7)
        label("poll")
        jmp(pin, "start")           # chip select high: the frame is over
        mov(osr, pins)
        out(null, 1)
        out(x, 1)                   # x = clock
        jmp(x_dec, "poll")          # clock still high: keep polling
        wait(1, pin, 1)             # clock rises: data is valid
        if data:
            mov(osr, pins)
            out(null, data)
            in_(osr, 1)             # data into the ISR, LSB first
        else:
            in_(pins, 1)            # data is the lowest pin: straight into the ISR
        jmp(y_dec, "poll")
        push(block)                 # 8 bits: the byte is in bits 24-31
        jmp("byte")
        wrap()

    return _bus


class Sniffer:
    def __init__(self, sm_id, ring_bits, cs=0, data=2):
        """The bus on state machine `sm_id`, its words in a ring of 2^ring_bits bytes. `cs` and `data`: which of
        the three pins (0 = GP2, 2 = GP4) carries the chip select and which the data."""
        from machine import Pin
        from pio_ring import PioRing
        if (cs, data) not in ((0, 2), (2, 0)):
            raise ValueError("cs and data must be 0 and 2, either way round")
        for n in BUS_PINS:
            Pin(n, Pin.IN, pull=None)
        self.ring = PioRing(sm_id, _program(cs, data), ring_bits,
                            in_base=Pin(BUS_PINS[0]), jmp_pin=Pin(BUS_PINS[cs]))

    def read(self):
        return self.ring.read()

    async def follow(self, feed, on_change, poll_ms):
        """Every poll_ms, hands each new word to feed(word, now_ms) (True = the display changed) and calls
        on_change() once after a poll that changed it."""
        import time
        import asyncio
        while True:
            now = time.ticks_ms()
            changed = False
            for w in self.read():
                changed |= feed(w, now)
            if changed and on_change:
                on_change()
            await asyncio.sleep_ms(poll_ms)
