"""Listens to a three-wire clocked bus with the PIO, never driving it, and cuts what it hears into frames.

The bus: chip select (active at 0), clock and data, LSB first, valid on the rising clock edge. A frame is one stretch
with chip select at 0. GP2 = chip select, GP3 = clock, GP4 = data.

The PIO pushes MARKER when chip select falls, then one word per byte (bits 24-31); a partial byte is dropped.

SAFETY: the pins are inputs, always, with no pull resistors. Nothing here drives them.
"""

MARKER = 0xFFFFFFFF
CS_PIN = 2                      # in_base: bit 0 = chip select, bit 1 = clock, bit 2 = data
BUS_PINS = (2, 3, 4)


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


def _program():
    import rp2

    @rp2.asm_pio(in_shiftdir=rp2.PIO.SHIFT_RIGHT, out_shiftdir=rp2.PIO.SHIFT_RIGHT)
    def _bus():
        # jmp_pin = chip select. The clock is polled through the OSR so a rising chip select ends the frame mid-byte.
        wrap_target()
        label("start")
        wait(0, pin, 0)             # chip select falls: a frame begins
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
        mov(osr, pins)
        out(null, 2)
        in_(osr, 1)                 # data into the ISR, LSB first
        jmp(y_dec, "poll")
        push(block)                 # 8 bits: the byte is in bits 24-31
        jmp("byte")
        wrap()

    return _bus


class Sniffer:
    def __init__(self, sm_id, ring_bits):
        """The bus on state machine `sm_id`, its words in a ring of 2^ring_bits bytes."""
        from machine import Pin
        from pio_ring import PioRing
        for n in BUS_PINS:
            Pin(n, Pin.IN, pull=None)
        self.ring = PioRing(sm_id, _program(), ring_bits, in_base=Pin(CS_PIN), jmp_pin=Pin(CS_PIN))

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
