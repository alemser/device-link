"""The SL-3 bridge: the program main.py imports when the Pico starts.

Wi-Fi (wifi.py), updates (ota.py), /device, the state reader (lines.py, table.py: /state, and /lines raw), the keys
(control.py, keys.py), the stylus's hours (stylus.py) and the skips announced on the Wi-Fi (skip.py).

The radio is held down (docs/plan.md, "Power"): it starts WIFI_DELAY_S after the power, when the turntable's own start
is over, dozes between packets and never transmits above WIFI_DBM. At 4 dBm the KX-393's sound no longer picks the
bridge up either.

Run from the computer:  .venv/bin/mpremote run firmware/ponte.py   (or install and reset: see README)
"""

import room                             # noqa: F401  before anything else: the memory stays in one piece (room.py)

import time
import asyncio

import device
import ota
from control import Control
from keys import Keys
from lines import Lines
from skip import Skips
from stylus import Stylus
from table import Table
from web import Publisher
from wifi import Wifi, PM_SAVE

WIFI_DELAY_S = 3
WIFI_DBM = 4


class State:
    """The device state in the contract (GET /state and /events). null = not known yet."""

    def __init__(self):
        self.version = 0
        self.table = Table(time.ticks_diff)
        self.stylus = Stylus()

    def to_dict(self):
        d = self.table.published()
        d["speed_select"] = str(keys.speed or "auto")
        d["arm"]["seek"] = True         # control.py: POST /arm
        d["stylus"] = self.stylus.to_dict()
        d["updated_at"] = time.ticks_ms()
        d["version"] = self.version
        return d


# First: until then the two key lines have the RP2350's defaults, and from here on they are released (keys.py).
keys = Keys()
state = State()
net = Wifi(model=device.NAME, hostname=device.NAME, prefix=device.NAME.upper(),
           label=device.MODEL, kind=device.KIND, api=device.API,
           max_dbm=WIFI_DBM, delay_s=WIFI_DELAY_S, pm=PM_SAVE)
device.net = net
pub = None
wifi_ok = False


def publish():
    state.version += 1
    if pub is not None:
        pub.changed()


control = Control(state, keys, publish)
skips = Skips()


def changed():
    """The lines say something new (lines.py)."""
    if state.table.power != "on":
        control.powered_off()
    publish()
    if skips.seen(state.table.transport):
        asyncio.create_task(net.announce("skip"))


lines = Lines(state.table, state.stylus, changed)


def wifi_result(ok, info):
    global wifi_ok
    wifi_ok = ok
    if not ok:
        print("Wi-Fi:", info)


async def confirm_update():
    """A new version on trial (ota.py) is confirmed once healthy: Wi-Fi connected and the server answered someone,
    for 20 s in a row. Otherwise main.py rolls back."""
    if not ota.in_trial():
        return
    start = time.ticks_ms()
    while True:
        await asyncio.sleep(2)
        if not (net.sta is not None and net.sta.isconnected() and pub.served):
            start = time.ticks_ms()
        elif time.ticks_diff(time.ticks_ms(), start) > 20000:
            ota.confirm()
            return


async def main():
    global pub
    pub = Publisher(state, routes={"/update": ota.handle, "/device": device.handle,
                                   "/wifi": net.handle, "/": net.page, "/lines": lines.handle,
                                   "/control": control.handle, "/arm": control.handle, "/stylus": control.handle})
    asyncio.create_task(lines.task())
    asyncio.create_task(net.task(wifi_result))
    while net.sta is None:              # Wi-Fi comes up before the server opens its socket
        await asyncio.sleep(0.1)
    await asyncio.sleep(0.1)
    await pub.serve()
    asyncio.create_task(confirm_update())
    while True:
        await asyncio.sleep(60)


asyncio.run(main())
