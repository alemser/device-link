"""The MR 780 bridge: the program main.py imports when the Pico starts.

Wi-Fi (wifi.py), updates (ota.py), /device, the remote's keys by wire (control.py, ir.py), on/standby from the LIGA
wire (power.py), the rest of /state from the display (display.py, screen.py) and the wake for a linked device's play
(wake.py). The display is written to through the interposer only when the Pico has something of its own on it
(glass.py: the owner's names, the welcome, the stylus's wear from the Oceano board (stylus.py), a brightness, a test
text); otherwise it is the main board's.

The Pico sits on the interposer board (docs/interposer.md, "Pin map"): the VFD's data, clock and chip select on
GP2, GP3, GP4; LIGA on GP5; IR on GP6 (sent by ir.py, heard by heard.py); the writer's pins GP7-GP9, S on GP10 and
the pressers GP11-GP16 held at 0; line 6 on GP17; SOURCE on GP18, GP19; the sensor on GP20, GP21; line 18 and VOLUME
on GP26-GP28. Powered on VSYS from flat line 18.

Run from the computer:  .venv/bin/mpremote run firmware/ponte.py   (or install and reset: see the README)
"""

import hold                             # noqa: F401  first of all: the interposer's output pins low (hold.py)
import room                             # noqa: F401  before anything else: the memory stays in one piece (room.py)

import time
import asyncio

import device
import ota
from control import Control
from ir import Remote
from settings import Settings
from web import Publisher, forget_description
from wifi import Wifi, broadcast_of


class State:
    """The amp's state in the contract (GET /state and /events). null = not known yet."""

    def __init__(self):
        self.version = 0
        self.power = None               # power.Power, once started
        self.selector = None            # inputs.Selector: the input, from the display (seen()) or tracked presses
        self.display = None             # display.Display, once started
        self.board = None               # board.Board, once started: the interposer's sensor and ADC pins

    def to_dict(self):
        sel = self.selector
        scr = self.display.screen if self.display else None
        d = {"power": self.power.state if self.power else None,
             "warmup_s": scr.warmup_s if scr else None, "volume_db": scr.volume_db if scr else None,
             "muted": scr.muted if scr else None, "direct": scr.direct if scr else None,
             "input": sel.name() if sel else None, "input_id": sel.current if sel else None,
             "lcd": list(scr.lines) if scr and scr.seen else [], "brightness": scr.brightness if scr else None,
             "updated_at": time.ticks_ms(), "version": self.version}
        if self.board:
            d["temperature_c"] = self.board.temperature_c
        if glass is not None:
            d["glass"] = glass.shown()  # what the tube shows while the Pico holds it (glass.py); lcd is the amp's
            d["meters"] = glass.meters_shown()     # the meters' model while they are on the tube, else null
            # the board the levels come from, while the meters are on the tube: the app asks it for them too
            d["levels_from"] = glass.levels.ip if d["meters"] else None
        if wake is not None and wake.task is not None:
            d["wake"] = wake.state()    # turning on for a linked device that started playing (wake.py)
        if wake is not None and wake.cut:
            d["wake_cut"] = wake.cut    # the bridge restarted in the middle of a wake, at this step
        return d


class Amp:
    """The amp as wake.py needs it: read off the LIGA wire and the display, driven by the remote."""

    def power(self):
        return state.power.state if state.power else None

    def warmup_s(self):
        return state.display.screen.warmup_s if state.display else None

    def input_id(self):
        return state.selector.current

    async def power_on(self):
        """The power key, only from standby: it is a toggle. True once it went out."""
        if self.power() != "standby":
            return self.power() == "on"
        return control.press_key("power_toggle") is None

    async def select(self, iid):
        return await state.selector.select(iid) is None


def state_changed():
    state.version += 1
    if pub is not None:
        pub.changed()


state = State()
wake = None                             # wake.Wake, below
net = Wifi(model=device.NAME, hostname=device.NAME, prefix=device.NAME.upper(),
           label=device.MODEL, kind=device.KIND, api=device.API)
device.net = net
remote = Remote()                       # early: until then GP6 has the RP2350's pull-down, which loads the IR line
from inputs import Selector             # noqa: E402
state.selector = Selector(remote, on_change=state_changed)
control = Control(state, remote, state.selector)


def settings_changed(cfg):
    """The owner renamed something (settings.py): /device's select carries the names."""
    device.names = cfg["inputs"]
    forget_description()
    if glass is not None:
        glass.names, glass.welcome = cfg["inputs"], cfg["welcome"]
        glass.vu = cfg["vu"]
        glass.levels.want(cfg["vu"]["on"])
        glass.turntables = tuple(cfg["turntables"])


settings = Settings(on_change=settings_changed)
device.names = settings.cfg["inputs"]
from journal import Journal             # noqa: E402
from night import Night                 # noqa: E402
journal = Journal()
night = Night(control.press_key, time.time)
from client import request              # noqa: E402
from wake import Wake                   # noqa: E402
wake = Wake(settings, Amp(), request, lambda: net.name, on_change=state_changed)
net.on_announce = wake.heard            # a linked device says it started playing (the base's wifi.py)
pub = None
glass = None                            # glass.Glass, in main()
wifi_ok = False


def wifi_result(ok, info):
    global wifi_ok
    wifi_ok = ok
    if not ok:
        print("Wi-Fi:", info)


def display_changed():
    """The display's text changed: the input it names (if any) goes to the selector."""
    state.selector.seen(state.display.screen.input_id)
    state_changed()


def _power():
    from power import Power
    return Power(on_change=state_changed)


def _display():
    from display import Display
    return Display(on_change=display_changed)


def _board():
    from board import Board
    return Board(on_change=state_changed)


def _writer():
    from writer import Writer
    return Writer(state.display.screen if state.display else None)


def _quiet_first(glass, handle):
    """/update, with the live meters off the tube for a minute from any change to it: an update needs the Pico's
    time (glass.quiet)."""
    async def quiet_then(req, writer):
        if req.method != "GET":
            glass.quiet()
        return await handle(req, writer)
    return quiet_then


def _broadcast():
    """The home network's broadcast address, for asking which board has the music's levels (levels.py)."""
    try:
        ip, mask = net.sta.ifconfig()[:2]
    except (AttributeError, OSError):   # no Wi-Fi yet
        return "255.255.255.255"
    return broadcast_of(ip, mask)


def _glass(writer):
    import glass as glass_mod
    from glass import Glass
    from levels import Levels
    from meter import Live
    g = Glass(writer, state.display.screen, state.power, on_change=state_changed)
    g.names, g.welcome = settings.cfg["inputs"], settings.cfg["welcome"]
    g.vu = settings.cfg["vu"]
    g.levels = Levels(Live(), _broadcast)
    g.levels.want(g.vu["on"])
    from stylus import Stylus
    g.stylus = Stylus(lambda: net.name, _broadcast)     # the wear on line 2 of the inputs with a turntable
    g.turntables = tuple(settings.cfg["turntables"])
    g.quiet(glass_mod.BOOT_QUIET_MS)    # no meters while the Wi-Fi joins and an update confirms
    state.display.on_frame = g.on_frame
    state.display.on_line_again = g.on_line_again
    return g


def _panel():
    from panel import Panel
    return Panel(state.power, state.display.screen if state.display else None)


def _heard():
    from heard import Listener
    return Listener(control.remote)


def _diag():
    from diag import Diag               # imported here: a failure stays inside start() and the bridge stays up
    return Diag(state, net, control.remote)


def start(what, make):
    """make(), or None if it fails: the bridge must stay reachable for updates regardless."""
    try:
        return make()
    except Exception as e:
        print(what + ":", repr(e))
        return None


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
    state.power = start("power", _power)
    state.display = start("display", _display)
    state.board = start("board", _board)
    device.temperature = state.board is not None
    from capture import Capture     # the display lines, raw, for working out the protocol (tools/bus_capture.py)
    capture = Capture(control.remote)
    routes = {"/update": ota.handle, "/device": device.handle, "/control": control.handle, "/ir": control.handle,
              "/capture": capture.handle, "/input": state.selector.handle, "/settings": settings.handle,
              "/journal": journal.handle, "/sleep": night.handle, "/wifi": net.handle, "/": net.page}
    if state.display:
        routes["/display"] = state.display.handle
    if state.power:
        routes["/power"] = state.power.handle
    if state.board:
        routes["/temperature"] = routes["/board"] = state.board.handle
    diag = start("diag", _diag)         # the diagnosis recorder (diag.py): read only, on flash
    if diag:
        routes["/diag"] = diag.handle
    heard = start("heard", _heard)      # the remote's line, listened to (heard.py)
    if heard:
        routes["/heard"] = heard.handle
        if diag:
            heard.on_heard = diag.heard
            diag.listener = heard
    global glass
    dry = start("writer", _writer) if state.display and state.power else None     # writer.py: frames, read back
    glass = start("glass", lambda: _glass(dry)) if dry else None        # glass.py: when the display gets them
    if glass:
        routes["/writer"] = glass.handle
        routes["/update"] = _quiet_first(glass, ota.handle)
        if diag:
            glass.on_event = diag.log
    keys = start("panel", _panel)       # the panel's keys the remote lacks (panel.py), outside the contract for now
    if keys:
        routes["/panel"] = keys.handle
        from panel import PROVEN
        control.panel = keys
        device.panel_keys = PROVEN
    if glass:
        control.writer = glass          # DIM: the brightness, written by the Pico (glass.py)
        device.panel_keys = tuple(device.panel_keys) + ("dim",)
    forget_description()
    import tasktime
    from tasktime import timed
    routes["/tasks"] = tasktime.handle
    pub = Publisher(state, routes=routes)
    asyncio.create_task(timed("wifi", net.task(wifi_result)))
    await asyncio.sleep(0.1)            # Wi-Fi comes up before the server opens its socket
    await pub.serve()
    asyncio.create_task(timed("confirm", confirm_update()))
    for name, part in (("power", state.power), ("display", state.display), ("board", state.board), ("diag", diag),
                       ("heard", heard), ("glass", glass)):
        if part:
            asyncio.create_task(timed(name, part.task()))
    if glass:
        asyncio.create_task(timed("levels", glass.levels.task()))
        asyncio.create_task(timed("stylus", glass.stylus.task()))
    asyncio.create_task(timed("journal", journal.task(state)))
    asyncio.create_task(timed("night", night.task(state)))
    while True:
        await asyncio.sleep(60)


asyncio.run(main())
