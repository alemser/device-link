"""The Pico in the middle, between the amp's controller and the display (docs/installation.md).

- controller side: GP2..GP12 (E, RS, RW, D0..D7). The Pico only reads (sniffer.py) and answers "free" to busy-flag
  reads (busy.py), pulling D7 to 0;
- display side: GP16..21 (RS, E, D4..D7), 4-bit mode, display RW tied to GND (lcd1602.py).

Each complete controller screen is rebuilt (hd44780.py), read (amp_state) and drawn on the display with the custom
texts (names.rewrite). With the VU on (vu.py) the two lines become the L and R bars while music plays; each
controller redraw brings the amp screen back for 3 s. The board the VU comes from is found by itself (source.py).

Also here: the state on the network (web.py), /bus, the IR line and the volume knob (ir.py), the Function button
(panel.py) and the direct adjustments (control.py). Without Wi-Fi the display keeps working.

Run from the computer:  .venv/bin/mpremote run firmware/proxy.py
"""

# First of all: the controller sits still, asking "busy?", until the Pico answers.
# The Sniffer comes before the Responder (see busy.py).
import room                             # noqa: F401  before anything else: the memory stays in one piece (room.py)
from sniffer import Sniffer
sniffer = Sniffer()
import busy
responder = busy.Responder()
# Right after: remove the pull-down on GP15, which would load the IR line (ir.py).
import ir
remote = ir.Remote()
import panel
front_panel = panel.Panel()
# The log's two large pieces (48 KB) while the memory is still empty.
from hd44780 import Bus, RW
from buslog import BusLog
bus = Bus()
log = BusLog(bus)

import time
import asyncio

import config_page
import info as info_feed
import names
import device
import ota
import screens as screens_mod
import settings
import sp103_screens as s
import vu as vu_meter
from amp_state import AmpState
from control import Control
import chip as chip_mod
from lcd1602 import Lcd1602
from source import Source
from web import Publisher
from wifi import Wifi, broadcast_of

# A screen is complete when the controller goes this long without writing (it redraws both lines in about 8.5 ms).
QUIET_US = 2000
REFRESH_MS = 30_000                     # redraw everything now and then (noise on the wires)
AMP_HOLD_MS = 3000                      # with the VU on, the amp screen stays 3 s after each redraw
PICK_MS = 100                           # choose the screen at most every 100 ms (or on each frame/packet)
CLOCK_EVERY_S = 6 * 3600                # set the clock from the internet every 6 h
D7 = 1 << 10                            # D7 in the sniffer word (hd44780.py)

lcd = Lcd1602()                         # already clears the display
texts = names.load()                    # custom texts (names.py)
state = AmpState(texts["inputs"])
remote.standby = lambda: state.power == "standby"
control = Control(state, remote, front_panel)
# The Pico may power up after the controller has written the characters: start with the ones from the captures.
bus.lcd.cgram[:] = bytes(b for rows in s.CGRAM for b in rows)
net = Wifi(model=device.NAME, hostname=device.NAME, prefix=device.NAME.upper(),   # home network, setup, discovery
           label=device.MODEL, kind=device.KIND, api=device.API)
device.net = net
config_page.net = net
device.input_names = lambda: texts["inputs"]


class _Amp:
    """The amp as wake.py needs it: read off the display, driven through control.py."""

    def power(self):
        return state.power

    def input_id(self):
        return state.input_id

    async def key(self, name):
        """One remote key; False when it could not go out (another change in progress)."""
        try:
            await control.run({"target": "key", "name": name})
            return True
        except ValueError:
            return False


from client import request              # noqa: E402
from wake import Wake                   # noqa: E402
wake = Wake(lambda: texts, _Amp(), request, lambda: net.name)
net.on_announce = wake.heard            # a linked device says it started playing (the base's wifi.py)
pub = None
wifi_ok = False
chip = None                             # the Pico's own temperature (chip.py), once watch_chip() has it
listen_ticks = 0                        # listener loop count: shows it has not hung
busy_high = 0                           # reads in which the controller saw "busy"
answered = False                        # there has been a read with "free" (the Responder is up)
shown = [None, None]                    # what is on the amp's display now
shown_cgram = None
shown_on = None
last_full = time.ticks_ms()


def _broadcast():
    """The home network's broadcast address, for asking which board has the VU (source.py)."""
    try:
        ip, mask = net.sta.ifconfig()[:2]
    except (AttributeError, OSError):   # no Wi-Fi yet
        return "255.255.255.255"
    return broadcast_of(ip, mask)


source = Source(_broadcast)             # the board with sp103-vu-relay: one for the VU and for what is playing
vu = vu_meter.Vu(source)
info = info_feed.Info(source)
screens = screens_mod.Screens(info)
own = None                              # our own screen on the display ("vu"); None = the amp's
amp_until = time.ticks_ms()             # until then, the amp screen has the turn


def configure_feeds(cfg):
    """Apply the VU setting. What is playing is always asked for, VU or not: it gives the streaming name on the amp
    screen."""
    vu.configure(cfg["vu"])
    info.configure(True)


configure_feeds(texts)


def draw(full=False):
    """Put the controller's screen on the amp's display, with the custom texts and the name of the stream playing.
    Sends only what changed; full=True resyncs and rewrites everything."""
    global shown_cgram, shown_on, last_full, own
    own = None
    m = bus.lcd
    if full:
        lcd.resync()
        shown[0] = shown[1] = shown_cgram = shown_on = None
        last_full = time.ticks_ms()
    line1, line2 = m.lines()
    label = screens.stream_label(time.ticks_ms())
    lines = names.rewrite(line1, line2, texts, label)
    # "ᛒ Bluetooth" uses character 7, which the controller's screens do not use (only 0, the box).
    bt = label == screens_mod.STREAM_NAMES["bluetooth"] and lines[1].startswith(label)
    cgram = screens_mod.with_bt_glyph(m.cgram) if bt else bytes(m.cgram)
    if cgram != shown_cgram:
        for code in range(8):
            lcd.define_char(code, cgram[8 * code:8 * code + 8])
        shown_cgram = cgram
    for row, text in enumerate(lines):
        if text != shown[row]:
            lcd.write_line(row, text, shown[row])
            shown[row] = text
    if m.display_on != shown_on:
        lcd.display(m.display_on)
        shown_on = m.display_on


def show_own(key, ms, full=False):
    """Put our own screen on the display (the VU). Its characters replace the controller's; the next draw() writes
    the controller's back. Sends only the lines that changed."""
    global shown_cgram, last_full, own
    own = key
    if full:
        lcd.resync()
        shown[0] = shown[1] = shown_cgram = None
        last_full = time.ticks_ms()
    glyphs = vu.glyphs
    if shown_cgram != glyphs:
        for code in range(8):
            lcd.define_char(code, glyphs[8 * code:8 * code + 8])
        shown_cgram = glyphs
    lines = vu.lines()
    for row, text in enumerate(lines):
        if text != shown[row]:
            lcd.write_line(row, text, shown[row])
            shown[row] = text


def set_texts(cfg):
    """Called by PATCH /settings (settings.py): validates, saves to flash and applies at once."""
    global texts
    texts = names.validate(cfg)
    names.save(texts)
    device.forget()                     # the input chips in /device carry the names
    if state.set_names(texts["inputs"], time.ticks_ms()):
        pub.changed()
    configure_feeds(texts)
    draw()


async def status_route(req, writer):
    """GET /status: the bridge's counters (bus, VU, what is playing, the board they come from), for diagnosis with curl."""
    from web import reply_json
    await reply_json(writer, status())


def status():
    ms = time.ticks_ms()
    return {"proxy": {"reads": bus.reads, "writes": bus.writes, "busy_high": busy_high},
            "vu": vu.status(ms), "info": info.status(ms), "source": source.status(ms),
            "chip": chip.status() if chip else None}


async def listen():
    global listen_ticks, busy_high, answered, amp_until
    quiet_since = time.ticks_us()
    picked_at = time.ticks_ms()
    key = None
    clears = 0
    clears_seen = 0                     # bus.clears at the previous screen
    while True:
        n = 0
        ms = time.ticks_ms()
        for word in sniffer.read():
            if word & RW:
                # Before the first "free", "busy" is just the Pico still starting up. After that it is a Responder
                # failure: it should stay at 0.
                if not word & D7:
                    answered = True
                elif answered:
                    busy_high += 1
            bus.feed(word)
            log.add(ms, word)
            n += 1
        log.poll(ms, n)
        listen_ticks += 1
        if bus.clears != clears:
            clears = bus.clears
            print("amp: power on (display reset)")
        now = time.ticks_us()
        if n:
            quiet_since = now
        quiet = time.ticks_diff(now, quiet_since) > QUIET_US
        if not n and bus.pending and quiet:
            screen = bus.take()
            amp_until = time.ticks_add(ms, AMP_HOLD_MS)
            draw()
            cleared, clears_seen = bus.clears != clears_seen, bus.clears
            if state.update(screen[0], screen[1], time.ticks_ms(), cleared):
                pub.changed()           # no print here: turning the volume gives several per second
            log.screen(ms, state.screen != "unknown")
        elif not n and quiet and time.ticks_diff(ms, last_full) > REFRESH_MS:
            if own:
                show_own(own, ms, full=True)
            else:
                draw(full=True)
        # Our own screen (the VU): only with the display on and the amp screen not having the turn. An error here
        # turns it off and keeps the amp display: left on, an error that crashed the program would make the Pico
        # reboot endlessly.
        try:
            new_frame = vu.poll(ms)
            new_info = info.poll(ms)
            if time.ticks_diff(ms, amp_until) < 0 or not bus.lcd.display_on:
                key = None                  # the amp screen has the turn (checked on every loop)
                picked_at = time.ticks_add(ms, -PICK_MS)   # choose as soon as it ends
            elif new_frame or new_info or time.ticks_diff(ms, picked_at) >= PICK_MS:
                picked_at = ms
                key = screens.pick(ms, state.power == "standby", vu.active(ms))
            if key and not bus.pending:
                if new_frame or own != key:
                    show_own(key, ms)
            elif own and not key:
                draw()
            elif new_info and not own and not bus.pending:
                draw()                  # streaming started or stopped: the input name changes
        except Exception as e:
            print("screens: turned off after an error:", repr(e))
            vu.error = repr(e)
            vu.on = False
            vu.close()
            info.configure(False)
            key = None
            draw(full=True)
        await asyncio.sleep_ms(1)


async def watch_chip():
    """Reads the Pico's own temperature every few seconds into /state. An extra: an error here ends the reading
    (GET /status says why) and nothing else."""
    global chip
    try:
        chip = chip_mod.Chip()
        while True:
            if chip.poll() and state.set_temperature(chip.temperature_c) and pub:
                pub.changed()
            await asyncio.sleep(chip_mod.POLL_S)
    except Exception as e:
        print("chip: temperature reading stopped:", repr(e))
        if chip is None:
            chip = _NoChip(repr(e))
        else:
            chip.error = repr(e)


class _NoChip:
    """What GET /status shows when the sensor could not even be opened."""
    def __init__(self, error):
        self.error = error

    def status(self):
        return {"temperature_c": None, "reading_c": None, "error": self.error}


def wifi_result(ok, info):
    global wifi_ok
    wifi_ok = ok
    if not ok:
        print("Wi-Fi failed: offline mode")     # the amp display shows no warnings
    else:
        asyncio.create_task(clock_task())


async def clock_task():
    """Set the clock from the internet (NTP), so the bus log has timestamps."""
    import ntptime
    while True:
        try:
            ntptime.settime()                   # the Pico's clock runs in UTC
            # time.time() has only seconds: wait for the second to tick over to match ticks_ms.
            t0 = time.time()
            while time.time() == t0:
                await asyncio.sleep_ms(5)
            log.set_clock(time.time(), time.ticks_ms())
            print("clock set (UTC):", time.gmtime()[:6])
            await asyncio.sleep(CLOCK_EVERY_S)
        except Exception as e:                  # no internet: try again in 1 min
            print("clock:", e)
            await asyncio.sleep(60)


async def confirm_update():
    """New version on trial (ota.py): confirmed once healthy (the listener runs, Wi-Fi has connected and the server
    has answered someone, for 20 s in a row). Otherwise main.py rolls back."""
    if not ota.in_trial():
        return
    start = time.ticks_ms()
    seen = listen_ticks
    while True:
        await asyncio.sleep(2)
        alive = listen_ticks != seen
        seen = listen_ticks
        if not (alive and wifi_ok and pub.served):
            start = time.ticks_ms()
        elif time.ticks_diff(time.ticks_ms(), start) > 20000:
            ota.confirm()
            return


async def main():
    global pub
    config = settings.Routes(lambda: texts, set_texts).handle
    pub = Publisher(state, routes={"/settings": config, "/status": status_route, "/update": ota.handle,
                                   "/bus": log.handle, "/device": device.handle, "/ir": remote.handle, "/control": control.handle, "/panel": front_panel.handle,
                                   "/wifi": net.handle, "/": config_page.handle, "/config": config_page.handle})
    log.clear(time.ticks_ms())
    asyncio.create_task(net.task(wifi_result))
    await asyncio.sleep(0.1)            # Wi-Fi starts before the server opens the socket
    await pub.serve()                   # serves as soon as there is a network
    asyncio.create_task(confirm_update())
    asyncio.create_task(remote.watch_knob())
    asyncio.create_task(watch_chip())
    await listen()                      # the listener starts right away, with or without Wi-Fi


asyncio.run(main())
