"""The deck's mode lines: read here, and handed to the state reader (deck.py) twice a second.

    GET /lines      each line's level now (and KEY1's), the reel pulse's count and rate, the last changes, and what
                    the state reader makes of them

    leg 23  capstan motor   GP8     high while the motor runs
    leg 21  bias            GP10    low while recording
    leg 32  rec/PB select   GP12    low in rec pause and in rec
    leg 7   reel pulse      GP13    pulses while the reels turn

SAFETY: there is no resistor in these wires, so the pins are inputs with no pull and are NEVER driven. Nothing in
this file may call Pin.init(Pin.OUT) or value(x) on them.

The RP2350's pads leak while their input buffer is on (erratum RP2350-E9), enough to hold the capstan motor's driver
on. So the three level pins keep their input buffer OFF except for the instant of each reading (listen()).

KEY1 (GP7, panel.py) is read here too: low while the bridge isn't pressing it is a key on the deck's panel.
"""

import time
import asyncio

from machine import Pin, mem32

from deck import TICK_MS

PINS = (("motor", 8), ("bias", 10), ("rec_pb", 12))
REEL_PIN = 13
SAMPLE_MS = 50
LOG = 40                        # changes kept for /lines


PADS_BANK0 = 0x40038000         # RP2350; pad n at +4 + 4n; +0x2000 sets bits, +0x3000 clears them
PAD_IE = 0x40                   # the pad's input buffer


def listen(n, on):
    """Switches GPIO n's input buffer on or off, leaving the rest of the pad as it is."""
    mem32[PADS_BANK0 + 4 + 4 * n + (0x2000 if on else 0x3000)] = PAD_IE


def level(pin, n):
    listen(n, True)
    v = pin.value()
    v = pin.value()             # the input passes a two-stage synchroniser: the second reading is the settled one
    listen(n, False)
    return v


class Lines:
    def __init__(self, deck=None, on_change=None, panel=None):
        self.deck = deck                        # deck.Deck: gets the lines every TICK_MS
        self.on_change = on_change              # called when the deck's state changed
        self.panel = panel                      # panel.Panel: KEY1, for the keys pressed on the deck
        self.key1_down = False
        self.pins = tuple((name, Pin(n, Pin.IN, pull=None), n) for name, n in PINS)
        self.reel = Pin(REEL_PIN, Pin.IN, pull=None)
        self.edges = 0                          # rising edges of the reel pulse since boot
        self.hz = 0.0                           # over the last second
        self.levels = {name: level(pin, n) for name, pin, n in self.pins}
        self.log = []                           # [ms since boot, line, level], oldest first
        self.reel.irq(self._edge, Pin.IRQ_RISING)

    def _edge(self, pin):
        self.edges += 1

    def _note(self, name, level):
        self.log.append([time.ticks_ms(), name, level])
        if len(self.log) > LOG:
            self.log.pop(0)

    async def task(self):
        """Samples the three level lines and works out the reel pulse's rate once a second."""
        mark, counted, turning = time.ticks_ms(), self.edges, False
        tick = mark
        while True:
            await asyncio.sleep_ms(SAMPLE_MS)
            for name, pin, n in self.pins:
                v = level(pin, n)
                if v != self.levels[name]:
                    self.levels[name] = v
                    self._note(name, v)
            if self.panel is not None:
                down = self.panel.panel_down()
                if down != self.key1_down:
                    self.key1_down = down
                    self._note("key1", 0 if down else 1)
                    if down and self.deck is not None:
                        self.deck.panel_pressed()
            now = time.ticks_ms()
            if self.deck is not None and time.ticks_diff(now, tick) >= TICK_MS:
                tick = now
                lv = self.levels
                if self.deck.update(lv["motor"], lv["bias"], lv["rec_pb"], self.edges) and self.on_change:
                    self.on_change()
            span = time.ticks_diff(now, mark)
            if span >= 1000:
                edges = self.edges
                self.hz = (edges - counted) * 1000 / span
                mark, counted = now, edges
                if (self.hz > 0) != turning:    # the reels starting and stopping, among the level changes
                    turning = self.hz > 0
                    self._note("reel", 1 if turning else 0)

    def read(self):
        out = dict(self.levels)
        out["key1"] = 0 if self.key1_down else 1
        out["reel"] = self.reel.value()
        out["reel_edges"] = self.edges
        out["reel_hz"] = round(self.hz, 1)
        out["ms"] = time.ticks_ms()
        out["log"] = self.log
        if self.deck is not None:
            d = self.deck
            out["deck"] = {"power": d.power, "transport": d.transport, "pulses": d.pulses, "counter": d.counter}
        return out

    async def handle(self, req, writer):
        from web import reply_json
        await reply_json(writer, self.read())
