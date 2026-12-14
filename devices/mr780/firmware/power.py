"""On or standby, from the LIGA wire: flat pin 4, the display's 5 V, which the amp switches on with itself
(0.02 V in standby, 4.78 V on; docs/measurements.md). On GP5.

SAFETY: GP5 is an input only, with no pull: the amp drives the line in both states, and the RP2350's pull-down
misbehaves on a pin that was held high (erratum E9).

The line must read the same for STABLE_MS before it counts. "power" stays "on" through the valves' warm-up; the
warm-up itself comes from the display (screen.py).
"""

LIGA_PIN = 5
STABLE_MS = 300
POLL_MS = 100


def decide(level, since_ms, current):
    """The power state for a line that has read `level` for `since_ms`: "on", "standby", or `current` while not
    yet stable."""
    if since_ms < STABLE_MS:
        return current
    return "on" if level else "standby"


class Power:
    def __init__(self, on_change):
        from machine import Pin
        self.line = Pin(LIGA_PIN, Pin.IN, pull=None)
        self.on_change = on_change
        self.state = None               # null in /state until the line has been read long enough

    async def task(self):
        import time
        import asyncio
        level = self.line.value()
        since = time.ticks_ms()
        while True:
            await asyncio.sleep_ms(POLL_MS)
            now = self.line.value()
            if now != level:
                level, since = now, time.ticks_ms()
            state = decide(level, time.ticks_diff(time.ticks_ms(), since), self.state)
            if state != self.state:
                self.state = state
                self.on_change()
