"""The Pico's HTTP server: publishes the device's state on the network (Wi-Fi is in wifi.py).

Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    GET /state    the state as JSON
    GET /events   Server-Sent Events: one "data: {json}" on change (at most 2 per second in a run, always the latest)
    others        extra routes, by prefix: routes={"/update": ota.handle, "/device": device.handle}

    pub = Publisher(state, routes={...})        # routes: async handler(req, writer), answering with reply()
    asyncio.create_task(pub.serve())
    pub.changed()                               # after every state change
"""

import json
import asyncio

import backlog
from backlog import ms as _ms, since as _since
from listeners import make_room

# lwIP keeps what the clients have not confirmed in one small memory. With none left, MicroPython waits inside
# socket.write for up to 10 s, even on a non-blocking socket, and nothing else runs. So a listener is written to only
# after it confirmed the last packet, and an answer runs one packet ahead at most (backlog.py). Should a write still
# take this long, every listener is dropped (the live ones come back).
SLOW_WRITE_MS = 1500
# A client that confirms nothing for this long is dropped. One lost packet is sent again by lwIP after 1.5 to 2.5 s.
STUCK_S = 5
HEAD_S = 5                      # a client has this long to send its request line and headers,
BODY_S = 15                     # and this long for each piece of a body: one that goes silent is dropped. lwIP never
                                # ends a connection that is only read from, and it has few: each silent client held
                                # one for good, and the fifth left the bridge answering nobody
CLOSE_WAIT_MS = 1000            # an answer's connection closes once the client confirmed it all, or after this long
slow_writes = 0                 # since the Pico started (/wifi's health)
last_slow = None                # the last of them: {"ms", "at_uptime_s", "to", "listeners"}
_publishers = []


def _peer(writer):
    try:
        return writer.get_extra_info("peername")[0]
    except Exception:
        return None


def _slow(start, writer):
    """A write that began at `start` just returned: a slow one drops every /events listener, and last_slow keeps who
    was written to and who was listening."""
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
    """writer.write(data), timed."""
    start = _ms()
    writer.write(data)
    _slow(start, writer)


async def send(writer, data, start=0):
    """data[start:] to this connection, a packet at a time, each when lwIP's memory has room for it (backlog.py).
    One packet may still be unconfirmed: a client confirms two at once, and one alone only after a while."""
    mss = backlog.mss(writer)
    for i in range(start, len(data), mss):
        piece = data[i:i + mss]
        began = _ms()
        while not backlog.room(writer, True):
            if _since(began) >= STUCK_S * 1000:
                raise OSError("the client stopped taking data")
            await asyncio.sleep(0.005)
        write(writer, piece)
        await writer.drain()


async def finish(writer, wait_ms=CLOSE_WAIT_MS):
    """Closes the connection once the client confirmed everything, or after wait_ms: closed sooner, what is still
    on its way would count as held by a client that left."""
    began = _ms()
    while backlog.held(writer) and _since(began) < wait_ms:
        await asyncio.sleep(0.01)
    backlog.leave(writer)
    try:
        writer.close()
        await writer.wait_closed()
    except Exception:
        pass


# /events: at most one state every EVENT_GAP_S, always the latest. One per change fills lwIP's memory.
EVENT_GAP_S = 0.25
# While the state keeps changing, a listener gets every second gap only: half the packets held in lwIP's memory.
BURST_GAPS = 2
PING_S = 1                      # groove-rig gives up after 5 s of silence
PING_MAX_S = 4                  # and so does the app (BridgeClient.IDLE_TIMEOUT_S)
ping_s = PING_S                 # the gap in use: a radio trial may stretch it for a while (wifi.py, POST /wifi/radio)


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
    """An HTTP request read up to its headers; the body is left in reader (length bytes). bad: why it can't be
    served (400), or None."""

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


async def read_some(req, n):
    """Up to n bytes of the request's body; asyncio.TimeoutError when the client sends nothing for BODY_S."""
    return await asyncio.wait_for(req.reader.read(n), BODY_S)


async def _head(reader):
    """The request line and the headers (names in lower case)."""
    request = await reader.readline()
    headers = {}
    while True:
        line = await reader.readline()
        if not line or line == b"\r\n":
            break
        name, _, value = line.decode().partition(":")
        headers[name.strip().lower()] = value.strip()
    return request, headers


async def discard(req):
    """Reads and drops the request body: answering without reading it makes lwIP send a reset, and the client never
    sees the answer."""
    left = req.length
    while left > 0:
        chunk = await read_some(req, min(1024, left))
        if not chunk:
            break
        left -= len(chunk)


async def reply(writer, status, ctype, body):
    # no-store: everything here changes with the state and with OTA updates.
    head = ("HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %d\r\nCache-Control: no-store\r\n"
            "Access-Control-Allow-Origin: *\r\nConnection: close\r\n\r\n" % (status, ctype, len(body))).encode()
    first = backlog.mss(writer) - len(head)
    await send(writer, head + body[:first])     # a short answer is one packet
    await send(writer, body, first)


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
        """Marks the state as changed (call after each change); each listener's loop in _events() does the sending."""
        self.version += 1

    async def serve(self):
        await asyncio.start_server(self._client, "0.0.0.0", self.port)

    async def _client(self, reader, writer):
        backlog.watch(writer, self.port)
        wait_ms = CLOSE_WAIT_MS
        try:
            request, headers = await asyncio.wait_for(_head(reader), HEAD_S)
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
                return await self._events(writer)
            elif "/" + route in self.routes:
                await self.routes["/" + route](req, writer)
            else:
                await not_found(writer)
        except Exception as e:
            print("http:", e)
            wait_ms = 0
        await finish(writer, wait_ms)

    def _event(self):
        return ("data: " + self._json() + "\n\n").encode()

    async def _events(self, writer):
        ip = _peer(writer)
        make_room(self.listeners, ip)
        entry = (ip, writer)
        self.listeners.append(entry)
        head = (b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-cache\r\n"
                b"Access-Control-Allow-Origin: *\r\n\r\n")       # goes out with the first state, straight away
        sent = None
        quiet = 0
        stuck = 0
        since = BURST_GAPS              # gaps since the last state went out
        try:
            while entry in self.listeners:      # off the list = another connection took its place, or was dropped
                # Nothing is written to a listener that has not confirmed the last packet: lwIP would keep it all.
                if not push(writer) or backlog.held(writer):
                    stuck += 1
                    if stuck * EVENT_GAP_S >= STUCK_S:
                        break
                else:
                    stuck = 0
                    since += 1
                    data = None
                    if self.version != sent:
                        if since >= BURST_GAPS:
                            data = head + self._event()
                    else:
                        quiet += 1
                        if quiet * EVENT_GAP_S >= ping_s:
                            data = b": ping\n\n"      # SSE comment: keeps the connection alive
                    if data:
                        if self.version != sent:
                            sent = self.version
                            since = 0
                            head = b""
                        quiet = 0
                        write(writer, data)
                await asyncio.sleep(EVENT_GAP_S)
        except Exception:
            pass
        finally:
            if entry in self.listeners:
                self.listeners.remove(entry)
            await finish(writer, 0)
