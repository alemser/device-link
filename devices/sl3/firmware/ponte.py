"""The SL-3 bridge: the program main.py imports when the Pico starts.

Wi-Fi (wifi.py), updates (ota.py), /device, and the 5 V rail's meter on /rail (rail.py), the only pin in use so far
(docs/plan.md): /state says only that the bridge is alive.

The turntable's 5 V is weak, so the radio is held down (docs/plan.md, "Power"): it starts WIFI_DELAY_S after the
power, when the turntable's own start is over, dozes between packets and never transmits above WIFI_DBM. At 4 dBm the
KX-393's sound no longer picks the bridge up either. Whether the Pico reaches the router that way from inside the
turntable is tried before its 5 V wire goes on: out of reach, only USB could bring it back.

Run from the computer:  .venv/bin/mpremote run firmware/ponte.py   (or install and reset: see README)
"""

import room                             # noqa: F401  before anything else: the memory stays in one piece (room.py)

import time
import asyncio

import device
import ota
from rail import Rail
from web import Publisher
from wifi import Wifi, PM_SAVE

WIFI_DELAY_S = 3
WIFI_DBM = 4


class State:
    """The device state in the contract (GET /state and /events). null = not known yet."""

    def __init__(self):
        self.version = 0

    def to_dict(self):
        # Nothing is read yet, so power stays null (the contract: null is "not known", never "off").
        return {"power": None, "updated_at": time.ticks_ms(), "version": self.version}


state = State()
net = Wifi(model=device.NAME, hostname=device.NAME, prefix=device.NAME.upper(),
           label=device.MODEL, kind=device.KIND, api=device.API,
           max_dbm=WIFI_DBM, delay_s=WIFI_DELAY_S, pm=PM_SAVE)
rail = Rail()
device.net = net
pub = None
wifi_ok = False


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
                                   "/wifi": net.handle, "/": net.page, "/rail": rail.handle})
    asyncio.create_task(rail.task())    # before the Wi-Fi: joining the network is what it must see
    asyncio.create_task(net.task(wifi_result))
    while net.sta is None:              # Wi-Fi comes up before the server opens its socket
        await asyncio.sleep(0.1)
    await asyncio.sleep(0.1)
    await pub.serve()
    asyncio.create_task(confirm_update())
    while True:
        await asyncio.sleep(60)


asyncio.run(main())
