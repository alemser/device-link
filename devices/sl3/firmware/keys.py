"""Presses the SL-3's keys by following its key scan (docs/plan.md, "The keys: a matrix").

The turntable's microcontroller sends a short high pulse down each scan line in turn, and a key passes it on to an input
line. To press a key, the PIO drives its input line high only while its scan line is high: it reacts in well under a
microsecond. The real keys keep working. The pulses, measured on 2026-12-27 (docs/measurements.md): 64 us each and 25 us
apart, CO5, CO6, CO7, and round again every 0.55 ms.

    start   CO5 -> AI2      cueing  CO6 -> AI2      selector at 33  CO7 -> AI2
    stop    CO5 -> AI3      repeat  CO6 -> AI3      selector at 45  CO7 -> AI3

SAFETY: AI2 and AI3 are held low by 33 k only. Their two pins are high or released, NEVER low, and their input buffer is
off (pads.py) but for the instant selector() reads them. The scan pins are inputs, never driven.
"""

import micropython
import rp2
from machine import Pin
from micropython import const

from pads import listen

CO5, CO6, CO7 = 10, 11, 0       # holes 14, 15, 1
AI2, AI3 = 12, 13               # holes 16, 17
KEYS = {"start": (CO5, AI2), "stop": (CO5, AI3), "cueing": (CO6, AI2), "repeat": (CO6, AI3)}
SPEEDS = {33: (CO7, AI2), 45: (CO7, AI3)}
KEY_SM, SPEED_SM = 0, 1         # both in PIO0, since they share the two lines
READS = 10                      # chosen: tries at reading the selector, each on a pulse or after PULSE_WAIT_US without one
PULSE_WAIT_US = const(3000)     # chosen: five scans
RELEASE = rp2.asm_pio_encode("set(pindirs, 0)", 0)      # made here: made while letting go, it would come too late


@rp2.asm_pio(set_init=rp2.PIO.IN_HIGH)      # the output stays 1; only the direction changes
def follow():
    wrap_target()
    set(pindirs, 0)
    wait(0, pin, 0)                         # a pulse already going on is not joined halfway
    wait(1, pin, 0)[7]                      # the delay: by then the other machine has let go of its own pulse
    set(pindirs, 1)
    wait(0, pin, 0)
    wrap()


@micropython.viper
def at_pulse(scan: int, a: int, b: int) -> int:
    """Every pin's level just after `scan` goes high, with the buffers of `a` and `b` on for that instant only; 0 if no pulse
    comes. Native code: a pulse is over before Python has looked at it."""
    levels = ptr32(0xD0000000)                      # SIO; [1] is GPIO_IN
    clock = ptr32(0x400B0000)                       # TIMER0; [10] is its microseconds
    on = ptr32(0x4003A000)                          # pads.py's registers: PADS_BANK0 + 0x2000 and + 0x3000
    off = ptr32(0x4003B000)
    start = clock[10]
    for want in range(2):
        while (levels[1] >> scan) & 1 != want:
            if clock[10] - start > PULSE_WAIT_US:
                return 0
    on[1 + a] = 0x40
    on[1 + b] = 0x40
    now = levels[1]
    now = levels[1]
    now = levels[1]                                 # the buffers and the synchroniser have settled
    off[1 + a] = 0x40
    off[1 + b] = 0x40
    return now


class Keys:
    def __init__(self):
        self.scan = {n: Pin(n, Pin.IN, pull=None) for n in (CO5, CO6, CO7)}
        self.lines = {n: Pin(n) for n in (AI2, AI3)}
        self.key_sm = rp2.StateMachine(KEY_SM)
        self.speed_sm = rp2.StateMachine(SPEED_SM)
        self._aim(self.key_sm, KEYS["start"])       # both lines become the PIO's here, released
        self._aim(self.speed_sm, SPEEDS[45])
        self.down = None                            # the key held now
        self.speed = None                           # the speed held now; None: the turntable's selector decides
        self.presses = 0

    def _aim(self, sm, joint):
        scan, line = joint
        sm.init(follow, in_base=self.scan[scan], set_base=self.lines[line])
        listen(line, False)                         # setting a pin up for the PIO turns its input buffer on

    @staticmethod
    def _let_go(sm):
        """Never past the end of a pulse: the line is another key's in the next one."""
        sm.exec(RELEASE)
        sm.active(0)
        sm.exec(RELEASE)                            # a pulse may have begun in between

    def press(self, key):
        """Holds a key down, until release()."""
        self.release()
        self._aim(self.key_sm, KEYS[key])
        self.key_sm.active(1)
        self.down = key
        self.presses += 1

    def release(self):
        self._let_go(self.key_sm)
        self.down = None

    def hold_speed(self, speed):
        """33 or 45: as if the selector stood there. None: lets go."""
        self._let_go(self.speed_sm)
        if speed is not None:
            self._aim(self.speed_sm, SPEEDS[speed])
            self.speed_sm.active(1)
        self.speed = speed

    def selector(self):
        """Where the turntable's own selector stands: 33, 45 or "auto"; None if the scan doesn't show it. Only to be
        asked while the bridge holds no key and no speed."""
        for _ in range(READS):
            now = at_pulse(CO7, AI2, AI3)
            if now >> CO7 & 1:                      # else the pulse was over before the reading
                return 33 if now >> AI2 & 1 else 45 if now >> AI3 & 1 else "auto"
        return None
