"""The first test of a VCNL4040 (Adafruit 4161), from the computer over USB. Not part of the bridge.

    mpremote mount devices/rega-p2/bench exec "import proximity; proximity.find()"
    mpremote mount devices/rega-p2/bench exec "import proximity; proximity.watch()"

Wires: red to 3V3 (hole 36), black to GND (hole 13), blue to GP6 (hole 9), yellow to GP7 (hole 10).
"""

import time

from machine import I2C, Pin

SDA, SCL = 6, 7                 # chosen: free beside the motor's pins, one I2C bus
BUS_HZ = 100_000                # chosen: the slow standard speed, for a cable extended with jumpers
ADDRESS = 0x60                  # Adafruit's driver, as are all the registers and bits below
CONF, LED, PROXIMITY, ID = 0x03, 0x04, 0x08, 0x0C
ID_VALUE = 0x0186
LONGEST_PULSE, SIXTEEN_BITS = 7 << 1, 1 << 11
STRONGEST_LED = 7 << 8          # 200 mA in short pulses, one fortieth of the time
SETTLE_MS = 100                 # chosen: before the first reading


def bus():
    return I2C(1, sda=Pin(SDA), scl=Pin(SCL), freq=BUS_HZ)


def read(i2c, register):
    return int.from_bytes(i2c.readfrom_mem(ADDRESS, register, 2), "little")


def write(i2c, register, value):
    i2c.writeto_mem(ADDRESS, register, value.to_bytes(2, "little"))


def find():
    """Is it there, and is it the right chip?"""
    i2c = bus()
    found = i2c.scan()
    print("addresses:", [hex(a) for a in found])
    if ADDRESS in found:
        value = read(i2c, ID)
        print("id:", hex(value), "right" if value == ID_VALUE else "WRONG")


def watch(seconds=20, every_ms=250, led=STRONGEST_LED):
    """Prints what comes back, more when something is nearer, then the lowest and the highest."""
    i2c = bus()
    write(i2c, LED, led)
    write(i2c, CONF, LONGEST_PULSE | SIXTEEN_BITS)
    time.sleep_ms(SETTLE_MS)
    seen = []
    for _ in range(seconds * 1000 // every_ms):
        seen.append(read(i2c, PROXIMITY))
        print(seen[-1])
        time.sleep_ms(every_ms)
    write(i2c, CONF, 1)         # off
    print("lowest", min(seen), "highest", max(seen))
