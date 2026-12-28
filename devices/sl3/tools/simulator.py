#!/usr/bin/env python3
"""An SL-3 on the computer, for working on its app without the turntable: it answers discovery and serves /device,
/state, /events, /control and /arm as the bridge does (docs/plan.md, "What the bridge publishes"), with a turntable that
behaves like the operating instructions say the SL-3 does.

    python3 tools/simulator.py                  # a 30 cm record on the platter, the arm at rest
    python3 tools/simulator.py --port 8783      # another port (the app then needs the address typed in: ip:8783)
    python3 tools/simulator.py --fast 20        # a side goes by 20 times quicker (the arm's own travel does not)

    curl 'localhost/sim?record=17'              # changes what is on the platter: 30, 25, 17 or none
    curl 'localhost/sim?radius=70'              # puts the stylus there, to see the end of a side come

With the phone on a USB cable and not on this Wi-Fi: `adb reverse tcp:8783 tcp:8783`, then 127.0.0.1:8783 in the app.

The description, the names of the keys, the arm's rest and the stylus's hours are the firmware's own (firmware/device.py,
control.py, table.py, stylus.py, on a file in this computer's temporary folder), so none of them can drift from the simulator. What the turntable itself does here (how fast the arm travels, where a side ends) is
made up to look right; each such number says so.
"""

import argparse
import asyncio
import json
import os
import socket
import sys
import tempfile
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import control  # noqa: E402
import device   # noqa: E402
import stylus   # noqa: E402
from table import REST_MM, pulses_at, radius_at  # noqa: E402

NAME = "SL3-SIM0"
VERSION = "simulator"
DISCOVERY_PORT = 47800
PROBE = b"DEVICELINK?"

TICK_S = stylus.TICK_MS / 1000
# Made up, to look right, but for the one that says so.
ARM_MM_S = 18.0             # the arm's travel between its rest and the record
SEARCH_MM_S = 2.4           # not made up: 12 pulses a second, measured on 2026-12-28 (docs/measurements.md)
STEP_MM = 1.0               # a short start or stop with the stylus up (the owner's manual: about 1 mm)
LEAD_IN_MM = 4.0            # where a side begins, in from the record's edge
SIDE_END_MM = {30: 60.0, 25: 60.0, 17: 52.0}       # where the run-out groove sends the arm home
SIDE_S = {30: 20 * 60, 25: 13 * 60, 17: 4 * 60}     # a full side, at this turntable's --fast 1


class Turntable:
    def __init__(self, fast):
        self.fast = fast
        self.transport = "stopped"
        self.record = 30            # its diameter in cm, or None: nothing on the platter
        self.radius = REST_MM
        self.repeat = False
        self.select = "auto"        # the speed selector, as the bridge holds it
        self.elapsed = 0.0
        self.stylus = stylus.Stylus(os.path.join(tempfile.gettempdir(), "sl3-simulator-stylus.json"))
        self.version = 0
        self.changed = asyncio.Event()

    @property
    def speed(self):
        """The speed asked for, or the one the turntable picks: 45 for a 17 cm record, 33 for the others."""
        return int(self.select) if self.select != "auto" else 45 if self.record == 17 else 33

    def state(self):
        return {"power": "on", "transport": self.transport,
                "record": {"on": self.record is not None, "size_cm": self.record},
                "speed_rpm": self.speed,
                "speed_select": self.select,
                "repeat": self.repeat,
                "arm": {"radius_mm": round(self.radius, 1), "seek": True,
                        "pulses": pulses_at(self.radius) if self.transport == "playing" else None},
                "media": {"elapsed_s": int(self.elapsed) if self.transport in ("playing", "paused", "searching") else None},
                "stylus": self.stylus.to_dict(),
                "version": self.version}

    def description(self):
        return device.describe(VERSION, NAME)

    def touch(self):
        self.version += 1
        self.changed.set()

    def key(self, name):
        """What the bridge does for each of control.NAMES, on a turntable as the operating instructions describe it."""
        if name not in control.NAMES:
            raise ValueError("unknown key")
        if name == "play" and self.transport == "paused":
            self.transport = "playing"              # the bridge presses cueing
        elif name == "play":
            if self.record is not None:             # with no record, start does nothing
                self.transport = "starting"         # during play too: back to the start of the side
                self.elapsed = 0.0
        elif name == "stop":
            if self.transport != "stopped":
                self.transport = "returning"
            self.repeat = False                     # stop cancels repeat
        elif name == "cue":
            if self.transport in ("playing", "paused"):
                self.transport = "paused" if self.transport == "playing" else "playing"
        elif name == "repeat":
            self.repeat = not self.repeat
        elif name in control.STEPS:
            if self.transport != "paused":
                raise ValueError("the stylus has to be up, over the record")
            self.radius = self.kept(self.radius + (STEP_MM if name == "step_out" else -STEP_MM))
        elif name in control.SEARCHES:
            if self.record is None or self.transport not in ("playing", "paused"):
                raise ValueError("the stylus is not over a record")
            self.transport, self.lands = "searching", False
            self.target = self.kept(0 if name == "search_in" else REST_MM)
        elif name == "search_end":
            if self.transport == "searching" and not self.lands:
                self.transport = "paused"
        else:
            self.select = name[len("speed_"):]
        self.touch()

    def seek(self, radius):
        """The bridge's own /arm: the stylus up, the arm to a radius, the stylus down. Only over the record's music."""
        if self.record is None or self.transport not in ("playing", "paused"):
            raise ValueError("the stylus is not over a record")
        self.target = self.kept(radius)
        self.transport, self.lands = "searching", True
        self.touch()

    def kept(self, radius):
        """The nearest place over the record's music."""
        return min(self.record * 5 - LEAD_IN_MM, max(SIDE_END_MM[self.record] + 1, radius))

    def place(self, record):
        """A hand changes what is on the platter: the arm goes home first, as nobody does it with the stylus down."""
        self.record = record
        self.transport, self.radius, self.elapsed = "stopped", REST_MM, 0.0
        self.touch()

    def tick(self):
        before = (self.transport, round(self.radius, 1), int(self.elapsed), self.stylus.to_dict()["down_s"] // 36)
        if self.transport == "starting":
            # To the lead-in groove, from the rest or (start pressed during a side) back out from where it was.
            lead_in = self.record * 5 - LEAD_IN_MM
            step = ARM_MM_S * TICK_S
            if abs(self.radius - lead_in) <= step:
                self.radius = lead_in
                self.transport = "playing"
            else:
                self.radius += step if self.radius < lead_in else -step
        elif self.transport == "playing":
            end = SIDE_END_MM[self.record]
            self.elapsed += TICK_S
            self.radius -= (self.record * 5 - LEAD_IN_MM - end) / SIDE_S[self.record] * TICK_S * self.fast
            if self.radius <= end:                  # the run-out groove: home, or the side again with repeat
                self.transport = "starting" if self.repeat else "returning"
                self.elapsed = 0.0
        elif self.transport == "searching":
            step = SEARCH_MM_S * TICK_S
            if abs(self.radius - self.target) <= step:
                self.radius = self.target
                if self.lands:
                    self.transport = "playing"
            else:
                self.radius += step if self.radius < self.target else -step
        elif self.transport == "returning":
            self.radius = min(REST_MM, self.radius + ARM_MM_S * TICK_S)
            if self.radius >= REST_MM:
                self.transport = "stopped"
        self.stylus.update(self.transport == "playing")
        if before != (self.transport, round(self.radius, 1), int(self.elapsed), self.stylus.to_dict()["down_s"] // 36):
            self.touch()

    async def run(self):
        while True:
            await asyncio.sleep(TICK_S)
            self.tick()


# ---------------------------------------------------------------- the server

async def reply(writer, body, status="200 OK"):
    data = json.dumps(body).encode()
    writer.write(("HTTP/1.1 %s\r\nContent-Type: application/json\r\nContent-Length: %d\r\nCache-Control: no-store\r\n"
                  "Connection: close\r\n\r\n" % (status, len(data))).encode() + data)
    await writer.drain()


async def events(table, writer):
    writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-cache\r\n\r\n")
    sent = None
    while True:
        if table.version != sent:
            sent = table.version
            writer.write(("data: " + json.dumps(table.state()) + "\n\n").encode())
        else:
            writer.write(b": ping\n\n")
        await writer.drain()
        table.changed.clear()
        try:
            await asyncio.wait_for(table.changed.wait(), 1)
            await asyncio.sleep(0.25)   # at most 4 a second, always the latest (the contract)
        except asyncio.TimeoutError:
            pass


async def sim(table, query, writer):
    """The hand on the turntable, which no key can be: what is on the platter, and where the stylus is."""
    try:
        if "record" in query:
            size = None if query["record"] in ("none", "") else int(query["record"])
            if size not in (None, 30, 25, 17):
                raise ValueError("record is 30, 25, 17 or none")
            table.place(size)
        if "radius" in query and table.record is not None:
            table.radius = min(REST_MM, max(SIDE_END_MM[table.record] + 0.5, float(query["radius"])))
            table.touch()
    except ValueError as e:
        return await reply(writer, {"error": str(e)}, "400 Bad Request")
    await reply(writer, table.state())


async def serve(table, reader, writer):
    try:
        head = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1").split("\r\n")
        method, target, _ = head[0].split(" ", 2)
        url = urllib.parse.urlsplit(target)
        query = dict(urllib.parse.parse_qsl(url.query, keep_blank_values=True))
        print(method, target)
        if url.path == "/device" and method == "GET":
            await reply(writer, table.description())
        elif url.path == "/state" and method == "GET":
            await reply(writer, table.state())
        elif url.path == "/events" and method == "GET":
            await events(table, writer)
        elif url.path == "/update" and method == "GET":
            await reply(writer, {"version": VERSION, "state": "ok", "files": {}})
        elif url.path == "/sim":
            await sim(table, query, writer)
        elif url.path == "/control" and method == "POST" and query.get("target") == "key":
            try:
                table.key(query.get("name", ""))
                await asyncio.sleep(0.3)        # made up: the bridge answers once it has held the key's line
                await reply(writer, {"ok": True})
            except ValueError as e:
                await reply(writer, {"error": str(e)}, "400 Bad Request")
        elif url.path == "/arm" and method == "POST":
            try:
                table.seek(radius_at(control.place_asked(query)))
                await reply(writer, {"ok": True})
            except ValueError as e:
                await reply(writer, {"error": str(e)}, "400 Bad Request")
        elif url.path == "/stylus" and method == "POST":
            try:
                table.stylus.set(query.get("hours", ""))
                table.touch()
                await reply(writer, table.stylus.to_dict())
            except ValueError as e:
                await reply(writer, {"error": str(e)}, "400 Bad Request")
        else:
            await reply(writer, {"error": "not found"}, "404 Not Found")
    except (asyncio.IncompleteReadError, ConnectionError, ValueError):
        pass
    finally:
        try:
            writer.close()
        except OSError:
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
    args.add_argument("--fast", type=float, default=1, help="how many times quicker a side goes by")
    args.add_argument("--no-discovery", action="store_true", help="answer only at the address typed into the app")
    opts = args.parse_args()

    table = Turntable(fast=opts.fast)
    server = await asyncio.start_server(lambda r, w: serve(table, r, w), "0.0.0.0", opts.port)
    if not opts.no_discovery:
        try:
            await asyncio.get_running_loop().create_datagram_endpoint(
                Discovery, local_addr=("0.0.0.0", DISCOVERY_PORT), reuse_port=True)
        except OSError as e:
            print("No discovery (%s): type the address into the app" % e)
    asyncio.create_task(table.run())
    print("SL-3 simulator on port %d" % opts.port)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
