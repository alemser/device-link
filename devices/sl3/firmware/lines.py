"""The turntable's own lines: read here, and handed to the state reader (table.py) every SAMPLE_MS.

    GET /lines      each line's level now, the two analogue ones in volts, the arm's pulses, the last changes, and what
                    the state reader makes of them

SAFETY (docs/plan.md): there is no resistor in these wires, so the pins are inputs and are NEVER driven. Nothing in this
file may call Pin.init(Pin.OUT) or value(x) on them. Those read now and then keep their input buffer off in between
(pads.py); the arm's three, which are driven hard and listened to all the time, keep it on.
"""

import time
import asyncio

from machine import ADC, Pin

from pads import level, listen
from stylus import TICK_MS

PLAYING_PIN = 2                         # hole 4: an open collector, so the Pico's own pull-up makes its high
LEVELS = (("rest", 3), ("record", 7), ("repeat", 8), ("size", 9))       # holes 5, 10, 11, 12
ARM_IN, ARM_OUT, ARM_PULSE = 4, 5, 6    # holes 6, 7, 9
SPEED_ADC = 26                          # hole 31: 0 V at 33, 0.7 V at 45
POINT_ADC = 27                          # hole 32: R304's point, watched because the hole takes 3.3 V at most
SAMPLE_MS = 20                          # chosen: a few readings within the shortest of table.py's times
LOG = 60                                # changes kept for /lines
VOLTS = 3.3 / 65535


class Lines:
    def __init__(self, table, stylus, on_change):
        self.table = table
        self.stylus = stylus
        self.on_change = on_change
        self.playing = Pin(PLAYING_PIN, Pin.IN, Pin.PULL_UP)
        self.levels = tuple((name, Pin(n, Pin.IN, pull=None), n) for name, n in LEVELS)
        for n in (PLAYING_PIN,) + tuple(n for _, n in LEVELS):
            listen(n, False)
        self.arm_in = Pin(ARM_IN, Pin.IN, pull=None)
        self.arm_out = Pin(ARM_OUT, Pin.IN, pull=None)
        self.pulse = Pin(ARM_PULSE, Pin.IN, pull=None)
        self.speed = ADC(SPEED_ADC)
        self.point = ADC(POINT_ADC)
        self.speed_v = self.point_v = self.point_max_v = 0.0
        self.pulses = 0                 # the arm's: up going in, down going out, 0 at rest
        self._way = 1
        self.now = {}
        self.log = []                   # [ms since boot, line, level], oldest first
        self.arm_in.irq(self._inward, Pin.IRQ_FALLING)
        self.arm_out.irq(self._outward, Pin.IRQ_FALLING)
        self.pulse.irq(self._pulse, Pin.IRQ_RISING)

    def _inward(self, pin):
        self._way = 1

    def _outward(self, pin):
        self._way = -1

    def _pulse(self, pin):
        """The arm's motor has turned, the way it was last driven: a burst is often over before its pulse."""
        self.pulses += self._way

    def sample(self):
        now = {name: level(pin, n) for name, pin, n in self.levels}
        now["playing"] = level(self.playing, PLAYING_PIN)
        now["arm_in"] = self.arm_in.value()
        now["arm_out"] = self.arm_out.value()
        ms = time.ticks_ms()
        for name, v in now.items():
            if self.now.get(name) != v:
                self.log.append([ms, name, v])
                if len(self.log) > LOG:
                    self.log.pop(0)
        self.now = now
        self.speed_v = self.speed.read_u16() * VOLTS
        self.point_v = self.point.read_u16() * VOLTS
        self.point_max_v = max(self.point_max_v, self.point_v)
        changed = self.table.update(ms, now, self.speed_v, self.pulses)
        if self.table.at_rest:
            self.pulses = 0
        return changed

    async def task(self):
        tick = time.ticks_ms()
        while True:
            if self.sample():
                self.on_change()
            if time.ticks_diff(time.ticks_ms(), tick) >= TICK_MS:
                tick = time.ticks_add(tick, TICK_MS)
                self.stylus.update(self.table.down)
            await asyncio.sleep_ms(SAMPLE_MS)

    def read(self):
        return {"levels": self.now, "speed_v": round(self.speed_v, 3), "point_v": round(self.point_v, 3),
                "point_max_v": round(self.point_max_v, 3), "pulses": self.pulses, "ms": time.ticks_ms(),
                "log": self.log, "table": self.table.published()}

    async def handle(self, req, writer):
        from web import reply_json
        await reply_json(writer, self.read())
