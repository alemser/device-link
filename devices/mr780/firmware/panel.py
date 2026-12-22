"""The panel's keys the remote doesn't have, pressed through the interposer's pressers (docs/interposer.md): each a
BSS138 that pulls its flat line to ground through 470 Ω while its gate (a Pico pin) is high.

    direct   line 12, GP16   the button itself shorts line 12 to ground (measured 2026-11-07)
    dim      line 11, GP15   through a series resistor; where its other leg returns is not known
    mono     line 9,  GP13   the same

ON/STBY (line 7), ◄◄ and ►► (lines 10, 8) are left alone: the remote's codes do them.

SAFETY: the gate pins are hold.py's outputs, at 0 from the program's first second (RP2350 erratum E9). A press is a
pulse of PRESS_MS that ends by driving 0 whatever happens (requirement 6), one key at a time, with a pause after
each, and only with the amp on and past the warm-up. The key is found in KEYS only: nothing else can be pulsed.

What a press did is read back from the display where it shows: DIRECT writes "Direct on"/"Direct off" on line 2,
DIM sends a brightness frame. MONO shows nothing on the display.
"""

KEYS = {"direct": 16, "dim": 15, "mono": 13}
# The keys seen working on the amp: only these go in /device (device.panel_keys) and so in the app. DIRECT on
# 2026-12-22: two presses, "Direct off" then "Direct on" on the display.
PROVEN = ("direct",)
PRESS_MS = 150
PAUSE_MS = 600                  # between two presses
WATCH_MS = 1500                 # how long the display is watched for the press's effect


def held_index(pin):
    """hold.held is GP7..GP16 in order."""
    return pin - 7


class Panel:
    def __init__(self, power=None, screen=None, keys=KEYS):
        import hold
        self.power, self.screen = power, screen
        self.gates = {k: hold.held[held_index(p)] for k, p in keys.items()}
        self.busy = False
        self.presses = 0
        self.last = None

    def why_not(self, key):
        if key not in self.gates:
            return "no such panel key"
        if self.busy:
            return "busy"
        if not self.power or self.power.state != "on":
            return "the amp is not on"
        if self.screen is not None and self.screen.warmup_s is not None:
            return "the valves are warming up"
        return None

    async def press(self, key):
        """One pulse on `key`'s presser; then what the display showed of it."""
        import asyncio
        import time
        why = self.why_not(key)
        if why:
            raise ValueError(why)
        gate = self.gates[key]
        scr = self.screen
        before = None if scr is None else {"line2": scr.lines[1], "brightness": scr.brightness, "direct": scr.direct}
        self.busy = True
        try:
            gate.value(1)
            t0 = time.ticks_ms()
            try:
                await asyncio.sleep_ms(PRESS_MS)
            finally:
                gate.value(0)
            held = time.ticks_diff(time.ticks_ms(), t0)
            seen = []
            if scr is not None:
                end = time.ticks_add(t0, WATCH_MS)
                while time.ticks_diff(end, time.ticks_ms()) > 0:
                    if scr.lines[1] not in seen and scr.lines[1] != before["line2"]:
                        seen.append(scr.lines[1])
                    await asyncio.sleep_ms(50)
            await asyncio.sleep_ms(PAUSE_MS)
        finally:
            gate.value(0)
            self.busy = False
        self.presses += 1
        after = None if scr is None else {"brightness": scr.brightness, "direct": scr.direct}
        self.last = {"key": key, "held_ms": held, "before": before, "after": after, "line2_seen": seen}
        return self.last

    async def handle(self, req, writer):
        """GET /panel: the keys and the last press. POST /panel?key=direct: one press. Outside the contract until
        each key has been seen working (then device.py lists it and the app shows it)."""
        from web import discard, reply_json
        await discard(req)
        if req.method == "POST":
            try:
                return await reply_json(writer, await self.press(req.query.get("key", "")))
            except ValueError as e:
                return await reply_json(writer, {"error": str(e)}, "409 Conflict")
        if req.method != "GET":
            return await reply_json(writer, {"error": "GET or POST"}, "405 Method Not Allowed")
        await reply_json(writer, {"keys": sorted(self.gates), "presses": self.presses, "last": self.last,
                                  "gates": {k: g.value() for k, g in self.gates.items()}})
