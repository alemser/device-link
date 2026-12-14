#!/usr/bin/env python3
"""An MR 780 on the computer, for working on the apps without the amp: it answers discovery and serves /device,
/state, /events and /control as the bridge does (docs/contract-v2.md), with an amp that behaves like the real one on
its display (docs/protocol.md): the warm-up countdown, the texts on line 2 that go away after a few seconds, the
input selector that the first press only opens.

    python3 tools/simulator.py                 # the bridge with the interposer board (docs/interposer.md)
    python3 tools/simulator.py --today         # the bridge as installed today: no panel keys, no temperature
    python3 tools/simulator.py --port 8780     # another port (the app then needs the address typed in: ip:8780)
    python3 tools/simulator.py --warmup 5      # a shorter warm-up than the amp's 30 s

With the board, the description gains what the board adds, all of it in the contract's own terms: the panel's
DIRECT, DIM and MONO as keys, and the board's temperature as a state field. The names are the ones the bridge's
firmware will use once the board is in.

    curl 'localhost/sim?temperature=58'        # holds the temperature there (the alerts); ?temperature= lets it go
    curl 'localhost/sim?hours=1200'            # ages the journal: the valves' hours, as after years of use

The bridge's own routes, for the MR 780 app: /settings (firmware/settings.py), /journal (journal.py) and /sleep
(night.py), with the firmware's own code. With the board, also GET /temperature, the sensor's last day, GET /board, and the
display shows what the board's writer will: the owner's input names on line 1, and the welcome during the warm-up.

The description, the input cycle and the texts come from the firmware's own files (firmware/device.py, screen.py), so
the simulator can't drift from them. What the amp itself does (the timings, the temperature) is made up to look
right; each such number says so.
"""

import argparse
import asyncio
import json
import math
import os
import socket
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import board    # noqa: E402
import device   # noqa: E402
import journal  # noqa: E402
import night    # noqa: E402
import screen   # noqa: E402
import settings  # noqa: E402

NAME = "MR780-SIM0"
VERSION = "simulator"
DISCOVERY_PORT = 47800
PROBE = b"DEVICELINK?"
IDS = [i for i, _ in device.INPUTS]
# What line 1 shows for each input at rest (docs/protocol.md): the tuner inputs show a frequency or a station.
RESTING = {v: k for k, v in screen.SHOWN.items() if k not in ("FM Input", "DAB Input")}
RESTING["fm"] = "FM    100.75MHz"
SELECTOR = {**RESTING, "fm": "FM Input", "dab": "DAB Input"}
BRIGHTNESS = ("low", "medium", "high")      # the order DIM steps through (docs/protocol.md)

# The amp's own timings, as measured (docs/protocol.md, firmware/inputs.py).
LINE2_S = 4.0               # line 2 goes blank "within about 5 s"
STANDBY_TEXT_S = 2.0
SELECTOR_OPEN_S = 5.0
KEY_S = 0.11                # a key on the IR line
ARM_SETTLE_S, STEP_S = 1.5, 0.6

# Made up, to look right: the real range is not measured, and the board has never been in the amp.
VOLUME_MIN, VOLUME_MAX = -80, 2
TEMP_STANDBY_C, TEMP_ON_C, TEMP_TAU_S = 27.0, 46.0, 240.0
TEMP_STEP_C = board.STEP_C  # the LM75B's resolution

PANEL_KEYS = ("direct", "dim", "mono")
# GET /temperature: one reading every HISTORY_EVERY_S, the last day of them (288 numbers: ~2 KB, small for a Pico).
HISTORY_EVERY_S, HISTORY_N = board.EVERY_S, board.KEPT


def centred(text):
    return text.center(screen.COLUMNS)[:screen.COLUMNS]


class Amp:
    def __init__(self, board, warmup_s):
        self.board = board
        self.warmup = warmup_s
        self.version = 0
        self.started = time.monotonic()
        self.power = "standby"
        self.warmup_s = None
        self.input_id = "cd"
        self.volume_db = -36
        self.muted = False
        self.direct = False
        self.brightness = "high"
        self.lines = []                 # as on the bridge: empty until the display has shown something
        self.temperature = TEMP_STANDBY_C
        self.held_temperature = None    # /sim?temperature=
        self.selector_until = 0.0
        self.busy = False
        self.changed = asyncio.Event()
        self._line2_task = None
        self._power_task = None
        self.settings = settings.default()
        self.journal = journal.Journal(path=os.devnull)
        self.journal.save = lambda: None
        self.night = night.Night(self.night_press, time.time)
        self.history = self.made_up_day()

    # --- what the bridge publishes ---

    def state(self):
        s = {"power": self.power, "warmup_s": self.warmup_s, "volume_db": float(self.volume_db),
             "muted": self.muted, "direct": self.direct, "input": dict(device.INPUTS)[self.input_id],
             "input_id": self.input_id, "lcd": list(self.lines),
             "updated_at": int((time.monotonic() - self.started) * 1000), "version": self.version}
        if self.board:
            s["temperature_c"] = round(self.temperature / TEMP_STEP_C) * TEMP_STEP_C
            s["brightness"] = self.brightness
        return s

    def description(self):
        device.names = self.settings["inputs"]
        device.temperature = self.board
        d = device.describe(VERSION, NAME)
        if self.board:
            d["controls"].append({"group": "panel", "keys": list(PANEL_KEYS)})
        return d

    def touch(self):
        self.version += 1
        self.changed.set()

    # --- the display ---

    def show(self, line1=None, line2=None, keep=False):
        if not self.lines:
            self.lines = [screen.BLANK, screen.BLANK]
        if line1 is not None:
            self.lines[0] = centred(line1)
        if line2 is not None:
            self.lines[1] = centred(line2)
            if self._line2_task:
                self._line2_task.cancel()
            self._line2_task = None if keep else asyncio.create_task(self._clear_line2())
        self.touch()

    async def _clear_line2(self):
        await asyncio.sleep(LINE2_S)
        self.lines[1] = centred("Mute On") if self.muted else screen.BLANK
        self.touch()

    def rest(self):
        self.show(self.shown_name(RESTING))

    def shown_name(self, table):
        """Line 1's input: with the board, the owner's name for it, as the writer will show it (not on the tuners,
        whose line 1 is the station)."""
        own = self.settings["inputs"].get(self.input_id) if self.board else None
        if own and self.input_id not in ("fm", "dab"):
            return own
        return table[self.input_id]

    # --- power ---

    def toggle_power(self):
        if self._power_task:
            self._power_task.cancel()
        self._power_task = asyncio.create_task(self._power_off() if self.power == "on" else self._power_on())

    async def _power_on(self):
        self.power = "on"
        for left in range(self.warmup, 0, -1):
            self.warmup_s = left
            welcome = self.settings["welcome"] if self.board else ""
            self.show(welcome or "MAGNAT  MR780", "WARM UP  %02d" % left, keep=True)
            await asyncio.sleep(1)
        self.warmup_s = None
        self.lines[1] = screen.BLANK
        self.rest()

    async def _power_off(self):
        self.warmup_s = None
        self.muted = False
        self.show("STANDBY", "", keep=True)
        await asyncio.sleep(STANDBY_TEXT_S)
        self.power = "standby"          # the display keeps no power in standby: the bridge holds the last lines
        self.touch()

    @property
    def playing(self):
        """On and past the warm-up: the amp takes keys other than power."""
        return self.power == "on" and self.warmup_s is None

    # --- keys ---

    async def key(self, name):
        if name == "power_toggle":
            self.toggle_power()
            await asyncio.sleep(KEY_S)
            return None
        if name.startswith("select_"):
            return await self.select(name[len("select_"):])
        known = set(device.ir_codes.KEYS) | (set(PANEL_KEYS) if self.board else set())
        if name not in known:
            return "unknown key"
        await asyncio.sleep(KEY_S)
        if not self.playing:
            return None                 # sent, and the amp ignores it
        if name in ("volume_up", "volume_down"):
            self.volume_db = max(VOLUME_MIN, min(VOLUME_MAX, self.volume_db + (1 if name == "volume_up" else -1)))
            sign = "+" if self.volume_db > 0 else "-" if self.volume_db < 0 else " "
            self.show(line2="   Volume  %s%02ddB" % (sign, abs(self.volume_db)))
        elif name == "mute":
            self.muted = not self.muted
            self.show(line2="Mute On" if self.muted else "Mute Off", keep=self.muted)
        elif name == "direct":
            self.direct = not self.direct
            self.show(line2="Direct on" if self.direct else "Direct off")
        elif name == "dim":
            self.brightness = BRIGHTNESS[(BRIGHTNESS.index(self.brightness) + 1) % len(BRIGHTNESS)]
            self.touch()
        elif name in ("next_input", "prev_input"):
            self.step_input(1 if name == "next_input" else -1)
        return None                     # mono, the transport and the tuner keys show nothing on the display

    def step_input(self, by):
        """One next/prev press: the first only opens the selector (docs/protocol.md)."""
        now = time.monotonic()
        if now < self.selector_until:
            self.input_id = IDS[(IDS.index(self.input_id) + by) % len(IDS)]
        self.selector_until = now + SELECTOR_OPEN_S
        self.show("<" + self.shown_name(SELECTOR)[:screen.COLUMNS - 2].center(screen.COLUMNS - 2) + ">")
        asyncio.create_task(self._close_selector(self.selector_until))

    async def _close_selector(self, until):
        await asyncio.sleep(SELECTOR_OPEN_S)
        if self.selector_until == until and self.playing:
            self.rest()

    async def select(self, target):
        """The input select: the shorter way round the cycle, with the bridge's own waits (firmware/inputs.py)."""
        if target not in IDS:
            return "unknown input"
        if not self.playing:
            return "the amp is not on"
        n = len(IDS)
        fwd = (IDS.index(target) - IDS.index(self.input_id)) % n
        if fwd == 0:
            return None
        by, steps = (1, fwd) if fwd <= n - fwd else (-1, n - fwd)
        if time.monotonic() >= self.selector_until:
            self.step_input(by)         # the arming press
            await asyncio.sleep(ARM_SETTLE_S)
        for _ in range(steps):
            self.step_input(by)
            await asyncio.sleep(STEP_S)
        return None

    def night_press(self, key):
        """The sleep timer's keys (firmware/night.py), as the bridge presses them."""
        if self.busy:
            return "busy"
        asyncio.create_task(self.key(key))
        return None

    async def clock(self):
        """Once a second: the journal and the sleep timer, as on the bridge."""
        while True:
            await asyncio.sleep(1)
            self.journal.tick(1, self.power, self.warmup_s is not None, self.input_id)
            self.night.tick(self.power)

    # --- the temperature ---

    def made_up_day(self):
        """A day of readings to start with, so the chart has something: an evening on, the rest in standby."""
        day = []
        for i in range(HISTORY_N):
            hour = (i * HISTORY_EVERY_S / 3600) % 24
            on = 18 <= hour < 23
            base = TEMP_ON_C if on else TEMP_STANDBY_C
            day.append(round((base + math.sin(i / 7) * 0.8) / TEMP_STEP_C) * TEMP_STEP_C)
        return day

    async def weather(self):
        """The board's sensor: drifts towards the amp's temperature, on or in standby."""
        last = None
        while True:
            await asyncio.sleep(1)
            if self.held_temperature is not None:
                self.temperature = self.held_temperature
            else:
                goal = TEMP_ON_C if self.power == "on" else TEMP_STANDBY_C
                self.temperature += (goal - self.temperature) * (1 - math.exp(-1 / TEMP_TAU_S))
            shown = round(self.temperature / TEMP_STEP_C)
            self.tick_s = getattr(self, "tick_s", 0) + 1
            if self.tick_s % HISTORY_EVERY_S == 0:
                self.history = (self.history + [shown * TEMP_STEP_C])[-HISTORY_N:]
            if self.board and shown != last:
                last = shown
                self.touch()


# ---------------------------------------------------------------- the server

async def reply(writer, body, status="200 OK"):
    data = json.dumps(body).encode()
    writer.write(("HTTP/1.1 %s\r\nContent-Type: application/json\r\nContent-Length: %d\r\nCache-Control: no-store\r\n"
                  "Access-Control-Allow-Origin: *\r\nConnection: close\r\n\r\n" % (status, len(data))).encode() + data)
    await writer.drain()


async def events(amp, writer):
    writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-cache\r\n"
                 b"Access-Control-Allow-Origin: *\r\n\r\n")
    sent = None
    while True:
        if amp.version != sent:
            sent = amp.version
            writer.write(("data: " + json.dumps(amp.state()) + "\n\n").encode())
        else:
            writer.write(b": ping\n\n")
        await writer.drain()
        amp.changed.clear()
        try:
            await asyncio.wait_for(amp.changed.wait(), 1)
            await asyncio.sleep(0.25)   # at most 4 a second, always the latest (the contract)
        except asyncio.TimeoutError:
            pass


async def control(amp, query, writer):
    target = query.get("target")
    if amp.busy:
        return await reply(writer, {"error": "busy"}, "400 Bad Request")
    amp.busy = True
    try:
        if target in device.STEPS:
            direction = query.get("dir")
            if direction not in ("up", "down"):
                return await reply(writer, {"error": "dir must be up or down"}, "400 Bad Request")
            error = await amp.key(device.STEPS[target][direction])
        elif target == "key":
            error = await amp.key(query.get("name", ""))
        else:
            error = "unknown target"
    finally:
        amp.busy = False
    if error:
        return await reply(writer, {"error": error}, "400 Bad Request")
    await reply(writer, amp.state())


async def serve(amp, reader, writer):
    try:
        head = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1").split("\r\n")
        method, target, _ = head[0].split(" ", 2)
        url = urllib.parse.urlsplit(target)
        query = dict(urllib.parse.parse_qsl(url.query, keep_blank_values=True))
        print(method, target)
        if method == "OPTIONS":
            writer.write(b"HTTP/1.1 204 No Content\r\nAccess-Control-Allow-Origin: *\r\n"
                         b"Access-Control-Allow-Methods: GET, POST, PATCH\r\nConnection: close\r\n\r\n")
        elif url.path == "/device" and method == "GET":
            await reply(writer, amp.description())
        elif url.path == "/state" and method == "GET":
            await reply(writer, amp.state())
        elif url.path == "/events" and method == "GET":
            await events(amp, writer)
        elif url.path == "/control" and method == "POST":
            await control(amp, query, writer)
        elif url.path == "/update" and method == "GET":
            await reply(writer, {"version": VERSION, "state": "ok", "files": {}})
        elif url.path == "/settings" and method == "GET":
            await reply(writer, amp.settings)
        elif url.path == "/settings" and method == "PATCH":
            length = int(dict(h.split(": ", 1) for h in head[1:] if ": " in h).get("Content-Length", 0))
            body = await reader.readexactly(length) if length else b"{}"
            try:
                amp.settings = settings.patch(amp.settings, json.loads(body))
            except ValueError as e:
                return await reply(writer, {"error": str(e) if isinstance(e, settings.Invalid) else "not JSON"},
                                   "400 Bad Request")
            if amp.power == "on" and amp.warmup_s is None and time.monotonic() >= amp.selector_until:
                amp.rest()
            await reply(writer, amp.settings)
        elif url.path == "/journal":
            if method == "POST":
                if query.get("reset") == "valves":
                    amp.journal.reset_valves()
                elif "valves_h" in query or "on_h" in query:
                    amp.journal.estimate(**{k: float(query[k]) for k in ("valves_h", "on_h") if k in query})
                else:
                    return await reply(writer, {"error": "reset=valves, or valves_h / on_h"}, "400 Bad Request")
            await reply(writer, amp.journal.data)
        elif url.path == "/sleep":
            if method == "POST":
                try:
                    minutes = int(query.get("min", ""))
                except ValueError:
                    minutes = -1
                if not 0 <= minutes <= night.MAX_MIN:
                    return await reply(writer, {"error": "min must be 0 to %d" % night.MAX_MIN}, "400 Bad Request")
                amp.night.set(minutes, query.get("fade", "1") != "0")
            await reply(writer, {"left_s": amp.night.left_s(), "fade": amp.night.fade})
        elif url.path == "/temperature" and method == "GET" and amp.board:
            await reply(writer, {"every_s": HISTORY_EVERY_S, "c": amp.history})
        elif url.path == "/board" and method == "GET" and amp.board:
            # As firmware/board.py answers; the voltages are the real board's of 2026-12-14.
            await reply(writer, {"sensor": "ok", "temperature_c": round(amp.temperature / TEMP_STEP_C) * TEMP_STEP_C,
                                 "rail_v": 4.77, "rail_min_v": 4.76, "rail_max_v": 4.84, "volume_v": [0.3, 0.26]})
        elif url.path == "/sim":
            if "temperature" in query:
                amp.held_temperature = float(query["temperature"]) if query["temperature"] else None
            if "hours" in query:
                s = int(float(query["hours"]) * 3600)
                d = amp.journal.data
                d.update(on_s=s, valves_s=s * 2 // 3, cold_starts=s // 9000, valve_cold_starts=s // 13500)
                d["inputs"] = {"phono": s * 45 // 100, "cd": s * 30 // 100, "tape": s // 10, "usb_audio": s // 10}
            await reply(writer, {"held_temperature": amp.held_temperature})
        else:
            await reply(writer, {"error": "not found"}, "404 Not Found")
    except (asyncio.IncompleteReadError, ConnectionError, ValueError):
        pass
    finally:
        try:
            writer.close()
        except Exception:
            pass


def own_ip(peer):
    """The address this computer has towards the one that asked."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(peer)
        return s.getsockname()[0]
    finally:
        s.close()


class Discovery(asyncio.DatagramProtocol):
    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        if data.strip() != PROBE:
            return
        answer = {"name": NAME, "model": device.NAME, "ip": own_ip(addr), "api": device.API,
                  "label": device.MODEL + " (simulator)", "kind": device.KIND}
        self.transport.sendto(json.dumps(answer).encode(), addr)


async def main():
    args = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    args.add_argument("--port", type=int, default=80)
    args.add_argument("--today", action="store_true", help="the bridge as installed today, without the board")
    args.add_argument("--warmup", type=int, default=30, help="the warm-up's seconds")
    args.add_argument("--on", action="store_true", help="start with the amp on")
    opts = args.parse_args()

    amp = Amp(board=not opts.today, warmup_s=opts.warmup)
    if opts.on:
        amp.power = "on"
        amp.rest()
    server = await asyncio.start_server(lambda r, w: serve(amp, r, w), "0.0.0.0", opts.port)
    loop = asyncio.get_running_loop()
    try:
        await loop.create_datagram_endpoint(Discovery, local_addr=("0.0.0.0", DISCOVERY_PORT), reuse_port=True)
    except OSError as e:
        print("No discovery (%s): type the address into the app" % e)
    asyncio.create_task(amp.weather())
    asyncio.create_task(amp.clock())
    print("MR 780 simulator on port %d, %s" % (opts.port, "with the board" if amp.board else "as installed today"))
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
