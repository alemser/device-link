"""The KX-393 bridge: the program main.py imports when the Pico starts.

Wi-Fi without a cable (wifi.py), updates over Wi-Fi (ota.py), /device, the remote-control keys (control.py, ir.py)
and STANDBY/ON on the KEY1 line (panel.py). Since 2026-12-09 the state reader: four of the microcontroller's mode
lines (lines.py) and what they say about the deck (deck.py), published in /state; /lines shows them raw.

Since 2026-12-14 the deck can be held (the base's hold.py): it announces when it starts playing, and an amplifier's
bridge that has to warm up first asks it to wait. The deck has no pause: held, it is stopped; let go, it plays on from
there, the second or two of tape that ran before the stop not played again. The bridge knows nothing of the amplifier.

Run from the computer:  .venv/bin/mpremote run firmware/ponte.py   (or install and reset: see README)
"""

import time
import asyncio

import device
import ota
from control import Control
from deck import Deck
from hold import Hold
from ir import Remote
from lines import Lines
from panel import Panel
from web import Publisher
from wifi import Wifi


class State:
    """The device state in the contract (GET /state and /events). null = not known yet."""

    def __init__(self):
        self.version = 0
        self.deck = Deck()

    def pressed(self, key):
        """A key that went out to the deck (control.py): the reader follows STANDBY/ON and a wind's direction."""
        self.deck.pressed(key)
        changed()

    def to_dict(self):
        # No line tells on from standby (deck.py): power is null until something moves, and so is the rest.
        k = self.deck
        d = {"power": k.power, "updated_at": time.ticks_ms(), "version": self.version}
        if k.power == "on":
            d["transport"] = k.transport
            if k.counter is not None:
                d["counter"] = k.counter
        if hold is not None and hold.by is not None:
            d["hold"] = hold.state()
        return d


hold = None                             # hold.Hold, below
state = State()
net = Wifi(model=device.NAME, hostname=device.NAME, prefix=device.NAME.upper(),
           label=device.MODEL, kind=device.KIND, api=device.API)
device.net = net
# Early: until then GP6 and GP7 have the RP2350's pull-down, which loads the IR and KEY1 lines.
panel = Panel()
control = Control(state, Remote(), panel)
pub = None
wifi_ok = False


def publish():
    state.version += 1
    if pub is not None:
        pub.changed()


def changed():
    """The deck's state changed (the lines, or a key that went out)."""
    publish()
    if hold is not None:
        if state.deck.power == "on":
            hold.seen(state.deck.transport)
        else:
            hold.drop()                 # switched off while it waited: nothing to go on with


async def hold_stop():
    await control.keys(["stop"])


async def hold_play():
    await control.keys(["play"])


hold = Hold(hold_stop, hold_play, announce=net.announce, on_change=publish, waits_stopped=True)
control.hold = hold


lines = Lines(state.deck, changed, panel)   # the mode lines (lines.py): inputs, never driven; KEY1 for the panel


def wifi_result(ok, info):
    global wifi_ok
    wifi_ok = ok
    if not ok:
        print("Wi-Fi:", info)


async def confirm_update():
    """A new version on trial (ota.py): confirm it once it proves healthy, or main.py rolls back to the previous one.
    Healthy = Wi-Fi connected and the server answered someone (tools/send.py asks every 2 s), for 20 s in a row."""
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
                                   "/control": control.handle, "/ir": control.handle, "/lines": lines.handle,
                                   "/wifi": net.handle, "/": net.page})
    asyncio.create_task(net.task(wifi_result))
    await asyncio.sleep(0.1)            # Wi-Fi comes up before the server opens its socket
    await pub.serve()
    asyncio.create_task(confirm_update())
    asyncio.create_task(lines.task())
    while True:
        await asyncio.sleep(60)


asyncio.run(main())
