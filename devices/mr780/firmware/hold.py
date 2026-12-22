"""Holds the interposer's output pins low from the first moment the program runs (rev 2.2 board).

ponte.py imports this before anything else, so the pins are set within the first second of every start.

  GP7, GP8, GP9   U1's I1 inputs for lines 1-3 (the writer, not written yet)
  GP10            U1's S: low = the display gets the main board
  GP11-GP16       the six button pressers' MOSFET gates (lines 7-12): never driven high by this firmware

Why outputs at 0 and not inputs: RP2350 erratum E9. A pad left as an input can sit near 2.2 V against a weak pull-down
(the board has 47 kOhm on S and 100 kOhm on each gate), which would hold S on the Pico or turn a presser on. Driven
low, the pad can't. The owner keeps the pressers fitted (2026-12-22): this module and the rule that nothing drives
them is what keeps them off. docs/interposer.md, "Firmware requirements", rules 6 and 7.
"""

WRITER_PINS = (7, 8, 9)
S_PIN = 10
PRESSER_PINS = (11, 12, 13, 14, 15, 16)
PINS = WRITER_PINS + (S_PIN,) + PRESSER_PINS

held = []


def hold():
    from machine import Pin
    for n in PINS:
        held.append(Pin(n, Pin.OUT, value=0))
    return held


try:
    hold()
except ImportError:         # on the computer (tests): no machine module
    pass
