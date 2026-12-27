"""A level line read with the pad's input buffer on only for the instant of the reading.

Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

The RP2350's pads leak while their input buffer is on (erratum RP2350-E9), enough to hold a released line near 2.2 V.
For wires that go straight to a device's own lines, with no resistor between.
"""

from machine import mem32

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
