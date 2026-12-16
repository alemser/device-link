#!/usr/bin/env python3
"""Tests, on the computer, the Pico's own temperature: firmware/chip.py and its place in the state.

    python3 tools/test_chip.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import chip        # noqa: E402
import device      # noqa: E402
from amp_state import AmpState   # noqa: E402

fails = 0


def check(ok, what):
    global fails
    fails += not ok
    print("%-5s %s" % ("ok" if ok else "FAIL", what))


def raw(celsius):
    """What read_u16() gives at that temperature."""
    return round((0.706 - (celsius - 27) * 0.001721) / chip.ADC_VOLTS)


class FakeAdc:
    """The sensor: each poll's READS readings wander around `celsius` by a count or two."""
    def __init__(self, celsius):
        self.celsius, self.n = celsius, 0

    def read_u16(self):
        self.n += 1
        return raw(self.celsius) + (self.n % 3 - 1) * 16


check(abs(chip.celsius(raw(27)) - 27) < 0.05 and abs(chip.celsius(raw(45)) - 45) < 0.05,
      "0.706 V is 27 degrees, and 1.721 mV less a degree more")
check(chip.shown(41.4, None) == 41 and chip.shown(41.9, 41) == 41 and chip.shown(42.1, 41) == 42
      and chip.shown(None, 41) == 41, "shown in whole degrees, and only once the sensor has moved one")

adc = FakeAdc(38.2)
c = chip.Chip(adc)
check(c.status() == {"temperature_c": None, "reading_c": None, "error": None}, "nothing before the first poll")
check(c.poll() and c.temperature_c == 38 and adc.n == chip.READS, "the first poll: 16 readings averaged, 38 degrees")
check(abs(c.reading - 38.2) < 0.3 and c.status()["reading_c"] == round(c.reading, 1), "GET /status has it as read")
adc.celsius = 38.7
check(not c.poll() and c.temperature_c == 38, "half a degree warmer: /state stays (no event)")
adc.celsius = 43.6
check(c.poll() and c.temperature_c == 44, "the amp warmed up: it follows")

st = AmpState()
check(st.to_dict()["temperature_c"] is None, "/state: null until the chip is read")
v = st.version
check(st.set_temperature(38) and st.version == v + 1 and st.to_dict()["temperature_c"] == 38 and st.updated_at is None,
      "a new temperature is a change of state, and not of the screen")
check(not st.set_temperature(38) and st.version == v + 1, "the same one is not")
described = {f["id"]: f for f in device.describe("abcd1234", "SP103-D4FE")["state"]}
check(described["temperature_c"] == {"id": "temperature_c", "type": "number", "label": "Bridge chip", "unit": "°C"},
      "GET /device says what it is: the bridge's chip, not the amp")
check(len(json.dumps(device.describe("abcd1234", "SP103-D4FE"))) < 2500, "the description stays small")

print("\nall good" if not fails else "\n%d failure(s)" % fails)
sys.exit(1 if fails else 0)
