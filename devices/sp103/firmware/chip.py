"""The temperature of the Pico's own chip, as a hint of how warm it is inside the amp.

The RP2350 has a sensor on its fifth ADC input: nothing to wire. It reads the chip, not the air: the chip sits a few
degrees above what surrounds it (more while the Wi-Fi is busy), and the sensor is not calibrated, so the number can
be off by several degrees from one Pico to another. What it does show is the amp warming up and cooling down.

/state carries it as temperature_c, in whole degrees and only once the reading has moved a degree, so the sensor's
noise does not send an event every poll. GET /status, field "chip", has the last reading as read.
"""

SENSOR = 4                      # ADC input 4 on the RP2350A (machine.ADC.CORE_TEMP where the port names it)
READS = 16                      # readings averaged in a poll: one alone wanders by more than a degree
POLL_S = 5
SHOW_C = 1.0                    # /state follows the sensor in whole degrees
ADC_VOLTS = 3.3 / 65535         # read_u16() against the Pico's 3.3 V


def celsius(raw):
    """The chip's temperature from read_u16(): 0.706 V at 27 °C, falling 1.721 mV a degree (the RP2350's datasheet)."""
    return 27 - (raw * ADC_VOLTS - 0.706) / 0.001721


def shown(reading, current):
    """What /state shows for `reading`: `current` until the sensor has moved SHOW_C away from it, then the reading
    rounded to SHOW_C."""
    if reading is None:
        return current
    if current is not None and abs(reading - current) < SHOW_C:
        return current
    return round(reading / SHOW_C) * SHOW_C


class Chip:
    def __init__(self, adc=None):
        if adc is None:
            from machine import ADC
            adc = ADC(getattr(ADC, "CORE_TEMP", SENSOR))
        self.adc = adc
        self.reading = None             # the last poll, °C, as read
        self.temperature_c = None       # as /state shows it; None until the first poll
        self.error = None

    def poll(self):
        """Reads the sensor. True when what /state shows changed."""
        total = 0
        for _ in range(READS):
            total += self.adc.read_u16()
        self.reading = celsius(total / READS)
        new = shown(self.reading, self.temperature_c)
        if new == self.temperature_c:
            return False
        self.temperature_c = new
        return True

    def status(self):
        reading = None if self.reading is None else round(self.reading, 1)
        return {"temperature_c": self.temperature_c, "reading_c": reading, "error": self.error}
