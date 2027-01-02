"""Turns one geared stepper through an STSPIN220 (Adafruit 6353), starting and stopping gradually.

The PIO makes the pulses, so that a pause of the program's own (a garbage collection) does not show as a jerk.
"""

import math
import time

import rp2
from machine import Pin

FULL_STEP_DEG = 18              # maker: GM15BY-VSM1527-100-10D
GEAR = 100                      # maker
MICROSTEPS = 16                 # maker: the board as it comes, MS1 and MS2 left open
STEPS_PER_TURN = 360 * GEAR // FULL_STEP_DEG    # derived: full steps for one turn of the output shaft
MAX_STEPS_S = 900               # maker: the motor's limit, given at 12 V. On 5 V it may be lower: not known
START_STEPS_S = 10              # chosen: slow enough to start from standing
SEGMENT_MS = 5                  # chosen: the speed changes this often; eight wait in the PIO, 40 ms against a pause
SETTLE_MS = 2                   # chosen: after waking the board, and after a change of direction; its data sheet was not read
PIO_HZ = 10_000_000             # chosen: so fine that taking the next word, 3 cycles, is no jerk; START_STEPS_S still fits in 16 bits
PULSE_CYCLES = 12               # derived: what pulses() takes for one pulse, besides the wait


@rp2.asm_pio(set_init=rp2.PIO.OUT_LOW, out_shiftdir=rp2.PIO.SHIFT_RIGHT, fifo_join=rp2.PIO.JOIN_TX)
def pulses():
    pull(block)                 # a word: how many pulses, less one, in the low half; the wait in the high half
    out(x, 16)
    out(isr, 16)
    label("pulse")
    set(pins, 1)[7]
    mov(y, isr)
    set(pins, 0)
    label("low")
    jmp(y_dec, "low")
    jmp(x_dec, "pulse")


def ramp(steps, steps_s, ramp_s):
    """The move as (pulses, PIO cycles from one to the next): up to steps_s in ramp_s seconds, and down again."""
    if not START_STEPS_S <= steps_s <= MAX_STEPS_S:
        raise ValueError("from %d to %d steps a second" % (START_STEPS_S, MAX_STEPS_S))
    if ramp_s <= 0:
        raise ValueError("the ramp takes some time")
    left, speed, gain = steps * MICROSTEPS, START_STEPS_S, steps_s / ramp_s
    while left:
        # The second term is the speed from which it can still stop in the steps that are left.
        speed = max(START_STEPS_S, min(steps_s, math.sqrt(2 * gain * left / MICROSTEPS), speed + gain * SEGMENT_MS / 1000))
        rate = speed * MICROSTEPS
        count = min(left, max(1, int(rate * SEGMENT_MS / 1000)))
        yield count, round(PIO_HZ / rate)
        left -= count


class Stepper:
    def __init__(self, step, direction, reset, enable, machine=0):
        # The board pulls EN down itself to report a fault (Adafruit's library reads it so): it is never driven high.
        self.enable = Pin(enable, Pin.OPEN_DRAIN, Pin.PULL_UP, value=0)
        reset = Pin(reset, Pin.OUT, value=0)
        # On waking, the board reads its microsteps from STEP and DIR too: both high for sixteenths.
        step = Pin(step, Pin.OUT, value=1)
        self.direction = Pin(direction, Pin.OUT, value=1)
        time.sleep_ms(SETTLE_MS)
        reset.value(1)
        time.sleep_ms(SETTLE_MS)
        self.sm = rp2.StateMachine(machine, pulses, freq=PIO_HZ, set_base=step)

    def turn(self, steps, steps_s, ramp_s):
        """Turns by this many full steps, backwards if negative, then lets go. An interruption lets go at once."""
        self.direction.value(steps > 0)
        self.enable.value(1)
        try:
            time.sleep_ms(SETTLE_MS)
            if not self.enable.value():
                raise OSError("the board reports a fault, or EN is not connected as it should be")
            self.sm.active(1)
            for count, period in ramp(abs(steps), steps_s, ramp_s):
                self.sm.put(count - 1 | (period - PULSE_CYCLES) << 16)       # waits while eight are queued
            while self.sm.tx_fifo():
                time.sleep_ms(1)
            time.sleep_us(count * period * 1_000_000 // PIO_HZ + 1000)     # the last word is still being played
            if not self.enable.value():
                raise OSError("the board reported a fault during the move")
        finally:
            self.enable.value(0)
            self.sm.active(0)
