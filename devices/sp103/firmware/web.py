"""The Pico's HTTP server: publishes the device's state on the network (Wi-Fi is in wifi.py).

This file belongs to the shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    GET /state    the state as JSON
    GET /events   Server-Sent Events: one "data: {json}" on change (at most 2 per second in a run, always the latest)
    others        extra routes, by prefix: routes={"/update": ota.handle, "/device": device.handle}

Use (with asyncio):
    pub = Publisher(state, routes={...})
    (routes: async handler(req, writer); req = Request, below; answers with reply())
    asyncio.create_task(pub.serve())
    ...
    pub.changed()      # call after every state change
"""

import json
import time
import asyncio

from listeners import make_room

# A write that takes this long was stuck in the Pico's network code. When lwIP has no memory left for a write,
# MicroPython waits inside socket.write for up to 10 s, even on a non-blocking socket, and nothing else runs
# meanwhile. What fills the memory is data nobody takes: a /events listener that went quiet without closing (a phone
# that slept or left the Wi-Fi) keeps up to 11 kB queued, more than lwIP has. Found 2026-12-14 on the MR 780, whose
# bridge "vanished" the night before: every write was taking its 10 s. So the first slow write drops every listener
# (the live ones come back by themselves within seconds), which frees what they held.
SLOW_WRITE_MS = 1500
STUCK_S = 3                     # a listener that has not taken what it was sent for this long is dropped
slow_writes = 0                 # since the Pico started (/wifi's health)
last_slow = None                # the last of them: {"ms", "at_uptime_s", "to", "listeners"}
_publishers = []


def _ms():
    return time.ticks_ms() if hasattr(time, "ticks_ms") else int(time.monotonic() * 1000)


def _since(start):
    return time.ticks_diff(time.ticks_ms(), start) if hasattr(time, "ticks_diff") else _ms() - start


def _peer(writer):
    try:
        return writer.get_extra_info("peername")[0]
    except Exception:
        return None


def _slow(start, writer):
    """A write to `writer` that began at `start` just returned: a slow one drops every /events listener, and
    last_slow keeps who was being written to and who was listening, to find what filled the memory."""
    global slow_writes, last_slow
    if _since(start) >= SLOW_WRITE_MS:
        slow_writes += 1
        last_slow = {"ms": _since(start), "at_uptime_s": _ms() // 1000, "to": _peer(writer),
                     "listeners": [ip for pub in _publishers for ip, _ in pub.listeners]}
        print("web: slow write", last_slow)
        for pub in _publishers:
            del pub.listeners[:]


def push(writer):
    """Hands the socket what the stream still holds, as far as it takes now. True when nothing is left."""
    buf = getattr(writer, "out_buf", b"")
    if not buf:
        return True
    start = _ms()
    try:
        n = writer.s.write(buf) or 0
    except OSError as e:
        if not e.args or e.args[0] != 11:       # EAGAIN: the socket is full
            raise
        n = 0
    _slow(start, writer)
    writer.out_buf = buf[n:]
    return not writer.out_buf


def write(writer, data):
    """writer.write(data), timed, and sent as far as the socket takes it now."""
    start = _ms()
    writer.write(data)
    _slow(start, writer)
    push(writer)

CHUNK = 1024                    # the body goes in chunks: the Pico's Wi-Fi has little memory
# /events: at most one state every EVENT_GAP_S, always the latest. Sending one on every change (turning the SP103's
# volume gives dozens per second) fills lwIP's memory, and then each write stalls the Pico for 10 s (SP103 issue #2).
EVENT_GAP_S = 0.25
# While the state keeps changing (a volume ramp, the warm-up's countdown with a key held), a listener gets every
# second gap only: a change after a quiet moment still goes out within EVENT_GAP_S, a run of them at 2 per second.
# Half the packets held in lwIP's little memory for each listener, which is what ran out on 2026-12-14.
BURST_GAPS = 2
PING_S = 1                      # groove-rig gives up after 5 s of silence


MAX_BODY = 4096                 # a route that reads its body whole (PUT /wifi) refuses more; ota.py streams its files


def unquote(text):
    """A query value as sent: "+" is a space and %XX a byte, UTF-8 ("a%20b+c" -> "a b c"). Bad escapes stay as they are."""
    if "%" not in text and "+" not in text:
        return text
    raw = bytearray()
    data = text.replace("+", " ").encode()
    i = 0
    while i < len(data):
        byte = _hex(data[i + 1:i + 3]) if data[i] == 37 else None      # 37 = "%"
        if byte is not None:
            raw.append(byte)
            i += 3
        else:
            raw.append(data[i])
            i += 1
    return bytes(raw).decode("utf-8", "replace")


def _hex(two):
    """Two ASCII hex digits as a byte, or None."""
    if len(two) != 2 or any(c not in b"0123456789abcdefABCDEF" for c in two):
        return None
    return int(two.decode(), 16)


def hex_byte(text):
    """A byte from its hex text ("05", "0x7A"), or None if it isn't one (the /ir/send?code=XX routes)."""
    if not text:
        return None
    if text[:2] in ("0x", "0X"):
        text = text[2:]
    if len(text) == 1:
        text = "0" + text
    return _hex(text.encode())


class Request:
    """An HTTP request read up to its headers. The body is left in reader (length bytes). bad: why it can't be served
    (the server answers 400 with it), or None."""

    def __init__(self, method, path, headers, reader):
        self.method = method
        self.path, _, query = path.partition("?")
        self.query = {}                 # "?tz=120&x=a%20b" -> {"tz": "120", "x": "a b"}
        for p in query.split("&"):
            if p:
                key, _, value = p.partition("=")
                self.query[unquote(key)] = unquote(value)
        self.headers = headers          # names in lower case
        self.reader = reader
        self.bad = None
        try:
            self.length = int(headers.get("content-length", 0))
        except ValueError:
            self.length = 0
            self.bad = "bad Content-Length"
        if self.length < 0:
            self.length = 0
            self.bad = "bad Content-Length"


async def discard(req):
    """Reads and drops the request body: answering without reading it makes lwIP send a reset, and the client never
    sees the answer (an error message included)."""
    left = req.length
    while left > 0:
        chunk = await req.reader.read(min(1024, left))
        if not chunk:
            break
        left -= len(chunk)


async def reply(writer, status, ctype, body):
    # no-store: everything here changes with the state and with OTA updates.
    head = ("HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %d\r\nCache-Control: no-store\r\n"
            "Access-Control-Allow-Origin: *\r\nConnection: close\r\n\r\n" % (status, ctype, len(body))).encode()
    if len(body) <= CHUNK:
        # One write, so one packet and one piece of lwIP's memory for the whole answer: a volume ramp is dozens of
        # these in a row, and head and body apart took two of each (2026-12-14).
        write(writer, head + body)
        return await writer.drain()
    write(writer, head)
    await writer.drain()
    # In chunks: a large answer in one go squeezes the Wi-Fi's memory (SP103 issue #2).
    for i in range(0, len(body), CHUNK):
        write(writer, body[i:i + CHUNK])
        await writer.drain()


async def reply_json(writer, obj, status="200 OK"):
    await reply(writer, status, "application/json", json.dumps(obj).encode())


async def not_found(writer, text="not found"):
    """404 in the contract's error shape: {"error": "text"} (docs/contract-v2.md, Transport)."""
    await reply_json(writer, {"error": text}, "404 Not Found")


_description = None             # GET /device as stored bytes: built on the first request (contract goal 4)


def forget_description():
    """Something the description shows changed (the SP103's input names): the next GET /device rebuilds it."""
    global _description
    _description = None


async def serve_description(req, writer, build):
    """Route /device: build(version) -> the description dict (each device's device.py), served as stored bytes."""
    global _description
    if req.path != "/device":
        return await not_found(writer)
    if _description is None:
        import ota
        _description = json.dumps(build(await ota.current_version())).encode()
    await reply(writer, "200 OK", "application/json", _description)


class Publisher:
    def __init__(self, state, port=80, routes=None):
        self.state = state
        self.port = port
        self.routes = routes or {}
        self.listeners = []             # open /events connections: (ip, writer), see listeners.py
        self.served = 0                 # requests answered since the Pico started
        self.version = 0                # goes up on every changed(); each listener keeps the last one it sent
        _publishers.append(self)

    def _json(self):
        return json.dumps(self.state.to_dict())

    def changed(self):
        """Marks the state as changed (call after each change). Each listener's loop in _events() does the sending, at
        most one state every EVENT_GAP_S, always the latest."""
        self.version += 1

    async def serve(self):
        await asyncio.start_server(self._client, "0.0.0.0", self.port)

    async def _client(self, reader, writer):
        try:
            request = await reader.readline()
            headers = {}
            while True:
                line = await reader.readline()
                if not line or line == b"\r\n":
                    break
                name, _, value = line.decode().partition(":")
                headers[name.strip().lower()] = value.strip()
            parts = request.split()
            target = parts[1].decode("utf-8", "replace") if len(parts) > 1 else ""
            req = Request(parts[0].decode("utf-8", "replace") if parts else "", target or "/", headers, reader)
            if not target.startswith("/"):
                req.bad = "bad request line"
            path = req.path
            route = path.split("/")[1].split(".")[0]    # "/bus.csv" -> "bus"; "/update/x" -> "update"
            self.served += 1

            if req.bad:
                await discard(req)
                await reply_json(writer, {"error": req.bad}, "400 Bad Request")
            elif path == "/state":
                await reply(writer, "200 OK", "application/json", self._json().encode())
            elif path == "/events":
                await self._events(writer)
                return
            elif "/" + route in self.routes:
                await self.routes["/" + route](req, writer)
            else:
                await not_found(writer)
        except Exception as e:
            print("http:", e)
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass

    async def _events(self, writer):
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n"
                     b"Cache-Control: no-cache\r\nAccess-Control-Allow-Origin: *\r\n\r\n")
        try:
            ip = writer.get_extra_info("peername")[0]
        except Exception:
            ip = None
        make_room(self.listeners, ip)
        entry = (ip, writer)
        self.listeners.append(entry)
        write(writer, ("data: " + self._json() + "\n\n").encode())   # the current state straight away
        sent = self.version
        quiet = 0
        stuck = 0
        since = BURST_GAPS              # gaps since the last state went out
        try:
            while entry in self.listeners:      # off the list = another connection took its place, or was dropped
                await asyncio.sleep(EVENT_GAP_S)
                if entry not in self.listeners:
                    break
                # Nothing more is written to a listener that has not taken the last: a drain() that waited for it
                # would wait for ever on a phone that slept, and each new state would pile up in the Pico's memory.
                if not push(writer):
                    stuck += 1
                    if stuck * EVENT_GAP_S >= STUCK_S:
                        break
                    continue
                stuck = 0
                since += 1
                if self.version != sent and since >= BURST_GAPS:
                    sent = self.version
                    quiet = 0
                    since = 0
                    write(writer, ("data: " + self._json() + "\n\n").encode())
                elif self.version == sent:
                    quiet += 1
                    if quiet * EVENT_GAP_S >= PING_S:
                        quiet = 0
                        write(writer, b": ping\n\n")  # SSE comment: keeps the connection alive
        except Exception:
            pass
        finally:
            if entry in self.listeners:
                self.listeners.remove(entry)
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass
