"""Listens to the amp's LCD bus with the PIO, never driving any signal onto it.

    GP2 = E   GP3 = RS   GP4 = RW   GP5..GP12 = D0..D7   (+ GND on LCD pin 1)

SAFETY RULE: GP2..GP12 receive 5 V from the amp and there are no series resistors. They must NEVER be outputs
driving 1: that would fight the controller. Here they are all inputs; anything else may only PULL to 0 (output
value fixed at 0, changing only the pin direction).

On each falling edge of E (when the LCD reads the byte), the PIO pushes the 11 wires as one word, and a DMA ring
(pio_ring.py) keeps the words while Python is busy. read() returns the new ones (format in hd44780.py).
"""

import rp2
from machine import Pin

from pio_ring import PioRing

BUS_BASE = 2                    # GP2: first bus wire (E)
BUS_PINS = 11                   # E, RS, RW, D0..D7
RING_BITS = 14                  # ring buffer of 2^14 bytes = 4096 words (about 30 screens)


@rp2.asm_pio(in_shiftdir=rp2.PIO.SHIFT_LEFT)
def _sniff():
    # Noise filter: with long wires the E edge "rings". The amp's pulses last 10 µs or more, the noise 1 µs or
    # less: a pulse only counts if it stays at 1 for ~3 µs, followed by E at 0 for ~1.7 µs. (At 150 MHz.)
    label("idle")
    wait(1, pin, 0)             # E rises
    set(x, 31)
    label("high")
    jmp(pin, "high_ok")
    jmp("idle")                 # fell too early: it was noise
    label("high_ok")
    jmp(x_dec, "high") [13]     # 32 x 15 cycles = 3.2 µs
    wait(0, pin, 0)             # E falls: the LCD read the byte; RS, RW and data are still stable
    in_(pins, 11)
    push(noblock)               # FIFO full (should not happen, the DMA drains it): the word is lost
    label("low_restart")
    wait(0, pin, 0)
    set(x, 31)
    label("low")
    jmp(pin, "low_restart")     # rose again right away: noise on the falling edge, wait for it to fall again
    jmp(x_dec, "low") [6]       # 32 x 8 cycles = 1.7 µs


class Sniffer:
    def __init__(self, sm_id=0):
        # sm_id 0 = PIO0, state machine 0. (The Wi-Fi chip uses state machine 8, on PIO2.)
        for n in range(BUS_BASE, BUS_BASE + BUS_PINS):
            Pin(n, Pin.IN, pull=None)   # input only, no pull (the amp already sets every level)
        self.ring = PioRing(sm_id, _sniff, RING_BITS, freq=150_000_000, in_base=Pin(BUS_BASE),
                            jmp_pin=Pin(BUS_BASE))

    def read(self):
        return self.ring.read()
