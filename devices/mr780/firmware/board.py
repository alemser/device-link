"""What only the interposer board lets the bridge read (docs/interposer.md): the temperature inside the amp (U2, an
LM75B on I2C), the standby 5 V that feeds the Pico (flat line 18, on an ADC pin through 20k/10k) and the VOLUME
knob's two lines (ADC, through 200k/100k).

SAFETY: reading only. The sensor lives on the Pico's own 3.3 V; the three ADC pins sit behind dividers of 30 kΩ or
more and are never outputs. Nothing here reaches a line of the amp.

The temperature goes into /state as temperature_c, in steps of SHOW_C so the sensor's last bit does not send an
event every poll, and into GET /temperature as the last day, one reading every EVERY_S (kept in memory: a restart
starts the day again). GET /board shows the rest as read, outside the contract.
"""

SDA_PIN, SCL_PIN, I2C_ID = 20, 21, 0
LM75_ADDR = 0x48
RAIL_PIN = 26                   # line 18 / 3
VOLUME_PINS = (27, 28)          # lines 13 and 14, each / 3
DIVIDER = 3.0                   # 20k/10k and 200k/100k: the pin sees a third of the line
ADC_VOLTS = 3.3 / 65535         # read_u16() against the Pico's 3.3 V
RAIL_READS = 8                  # readings a poll for the rail: the lowest is kept too (a sag under a Wi-Fi burst)

POLL_MS = 2000
STEP_C = 0.125                  # the LM75B's resolution
SHOW_C = 0.5                    # /state follows the sensor in half degrees
EVERY_S, KEPT = 300, 288        # GET /temperature: one reading every 5 minutes, a day of them

def celsius(data):
    """The LM75B's temperature register (two bytes, the high one first: 11 bits, two's complement, 0.125 °C each)."""
    raw = data[0] << 8 | data[1]
    if raw & 0x8000:
        raw -= 0x10000
    return (raw >> 5) * STEP_C


def shown(reading, current):
    """What /state shows for `reading`: `current` until the sensor has moved SHOW_C away from it, then the reading
    rounded to SHOW_C."""
    if reading is None:
        return current
    if current is not None and abs(reading - current) < SHOW_C:
        return current
    return round(reading / SHOW_C) * SHOW_C


def line_volts(raw):
    """The voltage on a line of the flat, from its ADC pin's read_u16()."""
    return round(raw * ADC_VOLTS * DIVIDER, 2)


class Day:
    """The last KEPT readings, oldest first, in eighths of a degree (two bytes each)."""

    def __init__(self):
        from array import array
        self.eighths = array("h")

    def add(self, c):
        if len(self.eighths) == KEPT:
            self.eighths = self.eighths[1:]
        self.eighths.append(round(c / STEP_C))

    def celsius(self):
        return [e * STEP_C for e in self.eighths]


class Board:
    def __init__(self, on_change):
        from machine import ADC, I2C, Pin
        self.i2c = I2C(I2C_ID, sda=Pin(SDA_PIN), scl=Pin(SCL_PIN), freq=100000)
        self.rail = ADC(RAIL_PIN)
        self.volume = [ADC(n) for n in VOLUME_PINS]
        self.on_change = on_change
        self.reading = None             # the sensor's last answer, °C
        self.temperature_c = None       # as /state shows it; null until the sensor has answered
        self.sensor = "not read yet"
        self.day = Day()
        self.rail_v = None
        self.rail_min = self.rail_max = None

    def read_temperature(self):
        try:
            self.reading = celsius(self.i2c.readfrom_mem(LM75_ADDR, 0, 2))
            self.sensor = "ok"
        except OSError as e:
            self.reading = None         # no answer: /state keeps the last value shown, GET /board says why
            self.sensor = repr(e)

    def read_rail(self):
        reads = [self.rail.read_u16() for _ in range(RAIL_READS)]
        self.rail_v = line_volts(sum(reads) // len(reads))
        low, high = line_volts(min(reads)), line_volts(max(reads))
        self.rail_min = low if self.rail_min is None else min(self.rail_min, low)
        self.rail_max = high if self.rail_max is None else max(self.rail_max, high)

    async def task(self):
        import asyncio
        since = EVERY_S * 1000          # the first reading opens the day
        while True:
            self.read_temperature()
            self.read_rail()
            now = shown(self.reading, self.temperature_c)
            if now != self.temperature_c:
                self.temperature_c = now
                self.on_change()
            since += POLL_MS
            if since >= EVERY_S * 1000 and self.reading is not None:
                since = 0
                self.day.add(self.reading)
            await asyncio.sleep_ms(POLL_MS)

    async def handle(self, req, writer):
        """GET /temperature: the sensor's last day (README.md). GET /board: everything as read, outside the
        contract."""
        from web import reply_json, not_found
        if req.method == "GET" and req.path == "/temperature":
            return await reply_json(writer, {"every_s": EVERY_S, "c": self.day.celsius()})
        if req.method == "GET" and req.path == "/board":
            return await reply_json(writer, {
                "sensor": self.sensor, "temperature_c": self.reading,
                "rail_v": self.rail_v, "rail_min_v": self.rail_min, "rail_max_v": self.rail_max,
                "volume_v": [line_volts(a.read_u16()) for a in self.volume]})
        await not_found(writer)
