"""Presses the KX-393's STANDBY/ON key, which has no remote code, on the KEY1 line.

The service manual's schematic: STANDBY/ON (SW1, on its own small board) shorts KEY1 straight to ground. KEY1 is an
analogue input of the microcontroller (IC12 pin 1), pulled to +5 V through 10 kΩ (R142), and shared with STOP, PLAY,
FF, REW and the intro keys, each through a resistor ladder. KEY1 runs on the 27-way flat between the main board (CB7)
and the front board (CB8). Pressing = KEY1 at 0 V for a moment.

Wiring (planned): GP7 on the KEY1 joint of CB8. Same rule as the IR line: GP7 is never driven to 1; its output stays
0 and only the direction changes. Released, the line sits at about 4.8 V through R142: the RP2350's pins tolerate it
while the Pico is powered, and the Pico takes its power from the same deck.

Read too (lines.py): KEY1 going low while the bridge isn't pulling it is a key pressed on the deck's panel. A plain
input reads STANDBY/ON (0 V), STOP (0.5 V) and likely PLAY (1.1 V) alike as 0; deck.py judges which by what follows.

press() runs on the Pico only; PRESS_MS is checked by tools/test_control.py.
"""

import time
import asyncio

from machine import Pin

KEY1_PIN = 7
PRESS_MS = 200                  # long enough for the microcontroller's key scan; to confirm on the deck
SETTLE_MS = 300                 # after the bridge's own press, KEY1 is not read: the line rises through 10 kΩ


class Panel:
    def __init__(self):
        self.key1 = Pin(KEY1_PIN, Pin.IN, pull=None)
        self.key1.value(0)      # the output value stays 0; only the direction changes
        self.pressing = False
        self.presses = 0
        self._released = None

    def panel_down(self):
        """True while KEY1 is low and the bridge isn't the one pulling it: a key held on the deck's panel."""
        if self.pressing:
            return False
        if self._released is not None and time.ticks_diff(time.ticks_ms(), self._released) < SETTLE_MS:
            return False
        return self.key1.value() == 0

    async def press_power(self):
        self.pressing = True
        try:
            self.key1.init(Pin.OUT, value=0)
            await asyncio.sleep_ms(PRESS_MS)
        finally:
            self.key1.init(Pin.IN, pull=None)
            self._released = time.ticks_ms()
            self.pressing = False
        self.presses += 1
