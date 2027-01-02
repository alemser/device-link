"""Records the platter's sensor while the platter turns: kept in memory, then printed as "ms proximity white-light". Not part of the bridge.

    mpremote mount devices/rega-p2/bench exec "import platter_record"

The wires are proximity.py's. What it recorded: captures/.
"""
import gc
import time
from array import array
import proximity as p

SECONDS = 100                   # chosen: some 55 turns at 33 rpm
EVERY_US = 8000                 # a new proximity value comes about each 20 ms at this pulse (from the trials)
LIGHT_CONF, WHITE = 0x00, 0x0A

i2c = p.bus()
p.write(i2c, LIGHT_CONF, 0)
p.write(i2c, p.LED, p.STRONGEST_LED)
p.write(i2c, p.CONF, 6 << 1 | p.SIXTEEN_BITS)
time.sleep_ms(300)
n = SECONDS * 1_000_000 // EVERY_US
gc.collect()
prox, white = array("H", bytes(2 * n)), array("H", bytes(2 * n))
buf = bytearray(2)
start = time.ticks_us()
lost = 0
for i in range(n):
    while time.ticks_diff(time.ticks_us(), start) < i * EVERY_US:
        pass
    try:
        i2c.readfrom_mem_into(p.ADDRESS, p.PROXIMITY, buf)
        prox[i] = buf[0] | buf[1] << 8
        i2c.readfrom_mem_into(p.ADDRESS, WHITE, buf)
        white[i] = buf[0] | buf[1] << 8
    except OSError:
        lost += 1               # a loose wire does not throw the whole recording away
try:
    p.write(i2c, p.CONF, 1)
    p.write(i2c, LIGHT_CONF, 1)
except OSError:
    pass
print("lost", lost)
for i in range(n):
    print(i * EVERY_US // 1000, prox[i], white[i])
