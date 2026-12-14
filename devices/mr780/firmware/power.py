"""On or standby, from the LIGA wire: flat pin 4, the display's 5 V, which the amp switches on with itself
(0.02 V in standby, 4.78 V on; docs/measurements.md). On GP5.

SAFETY: GP5 is an input only, with no pull: the amp drives the line in both states, and the RP2350's pull-down
misbehaves on a pin that was held high (erratum E9).

The line must read the same for STABLE_MS before it counts. "power" stays "on" through the valves' warm-up; the
warm-up itself comes from the display (screen.py).

The interposer also brings flat line 6, the standby flag, to GP17 (3.17 V in standby, 0.12 V on: the opposite of
LIGA). It is only shown, in GET /power, next to LIGA: line 4 read 0 V with the amp on for some hours on 2026-12-14
(docs/interposer.md), and the flag has to be seen right in both states before the power state can lean on it.
"""

LIGA_PIN = 5
FLAG_PIN = 17                   # input only, no pull, behind 4.7 kΩ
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
        self.flag = Pin(FLAG_PIN, Pin.IN, pull=None)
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

    async def handle(self, req, writer):
        """GET /power: the two lines as they read now, outside the contract."""
        from web import reply_json, not_found
        if req.method != "GET" or req.path != "/power":
            return await not_found(writer)
        await reply_json(writer, {"power": self.state, "liga": self.line.value(), "standby_flag": self.flag.value()})
