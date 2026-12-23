"""The HTTP server on the computer: request parsing, the description route, /events and its listeners, answers
to clients that stop confirming, and waits.until.

This file belongs to the shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    python3 tools/test_web.py
"""

import os
import sys
import json
import types
import asyncio

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "firmware"))

import web      # noqa: E402  (only json, asyncio and listeners)
import waits    # noqa: E402

# --- the query, as the app sends it ---
assert web.Request("POST", "/control?target=key&name=play", {}, None).query == {"target": "key", "name": "play"}
assert web.Request("GET", "/x?a=b%20c+d&e=%C3%A9&f=100%&g", {}, None).query == {"a": "b c d", "e": "é", "f": "100%",
                                                                              "g": ""}
assert web.Request("GET", "/x", {}, None).query == {}
assert web.unquote("%zz%4") == "%zz%4"          # bad escapes stay as they are

# --- hex bytes (/ir/send?code=XX) ---
assert web.hex_byte("05") == 5 and web.hex_byte("0x7A") == 0x7A and web.hex_byte("f") == 15
assert all(web.hex_byte(t) is None for t in (None, "", "0x", "123", "g1", "-1"))

# --- a bad Content-Length is refused, not a crash ---
assert web.Request("PUT", "/wifi", {"content-length": "12"}, None).length == 12
for bad in ("abc", "-5"):
    r = web.Request("PUT", "/wifi", {"content-length": bad}, None)
    assert r.length == 0 and r.bad == "bad Content-Length"


class Writer:
    def __init__(self):
        self.data = b""

    def write(self, data):
        self.data += data

    async def drain(self):
        pass

    def close(self):
        pass

    async def wait_closed(self):
        pass

    def get_extra_info(self, _):
        return ("1.2.3.4", 1)


class Reader:
    def __init__(self, raw):
        self.raw = raw

    async def readline(self):
        line, sep, self.raw = self.raw.partition(b"\n")
        return line + sep

    async def read(self, n):
        out, self.raw = self.raw[:n], self.raw[n:]
        return out


def serve(raw):
    """(status, json body) of one raw request through the server."""
    pub = web.Publisher(types.SimpleNamespace(to_dict=lambda: {"power": None}))
    w = Writer()
    asyncio.run(pub._client(Reader(raw), w))
    head, _, body = w.data.partition(b"\r\n\r\n")
    return int(head.split()[1]), json.loads(body)


assert serve(b"GET /state HTTP/1.1\r\n\r\n") == (200, {"power": None})
assert serve(b"PUT /wifi HTTP/1.1\r\nContent-Length: x\r\n\r\n") == (400, {"error": "bad Content-Length"})
assert serve(b"garbage\r\n\r\n") == (400, {"error": "bad request line"})
assert serve(b"GET /nothing HTTP/1.1\r\n\r\n") == (404, {"error": "not found"})

# --- GET /device: built once, served as stored bytes, rebuilt after forget_description() ---
sys.modules["ota"] = types.SimpleNamespace(current_version=lambda: _version())


async def _version():
    return "abcd1234"


built = []


def build(version):
    built.append(version)
    return {"api": 2, "bridge_version": version, "n": len(built)}


def device(path="/device"):
    w = Writer()
    asyncio.run(web.serve_description(web.Request("GET", path, {}, None), w, build))
    head, _, body = w.data.partition(b"\r\n\r\n")
    return int(head.split()[1]), json.loads(body)


assert device() == (200, {"api": 2, "bridge_version": "abcd1234", "n": 1})
assert device() == (200, {"api": 2, "bridge_version": "abcd1234", "n": 1}) and built == ["abcd1234"]
web.forget_description()
assert device()[1]["n"] == 2
assert device("/device/x") == (404, {"error": "not found"})

# --- waits.until ---
left = [3]


def quiet():
    left[0] -= 1
    return left[0] <= 0


assert asyncio.run(waits.until(quiet, 1000)) is True and left[0] == 0
assert asyncio.run(waits.until(lambda: False, 30)) is False

# --- /events: a listener that stops taking data is dropped, and a write stuck in lwIP drops them all ---
class Sock:
    def __init__(self, takes):
        self.takes = takes              # how many bytes the socket takes on each write
        self.got = b""
        self.sizes = []

    def write(self, buf):
        n = min(self.takes, len(buf))
        self.sizes.append(n)
        self.got += bytes(buf[:n])
        return n or None


class Stream:
    """MicroPython's stream writer, as far as web.py uses it."""

    def __init__(self, takes=10 ** 6):
        self.s = Sock(takes)
        self.out_buf = b""
        self.closed = False

    def write(self, buf):
        n = self.s.write(buf) or 0 if not self.out_buf else 0
        self.out_buf += buf[n:]

    async def drain(self):
        assert not self.out_buf

    def get_extra_info(self, _):
        return ("10.0.0.9", 1)

    def close(self):
        self.closed = True

    async def wait_closed(self):
        pass


async def events():
    web.EVENT_GAP_S, web.STUCK_S = 0.01, 0.05
    pub = web.Publisher(types.SimpleNamespace(to_dict=lambda: {"v": pub.version}))
    live, asleep = Stream(), Stream(takes=0)
    asleep.get_extra_info = lambda _: ("10.0.0.8", 1)
    tasks = [asyncio.create_task(pub._events(w)) for w in (live, asleep)]
    await asyncio.sleep(0.03)
    pub.changed()
    await asyncio.sleep(0.2)
    assert asleep.closed and not live.closed, "only the listener that takes nothing is dropped"
    assert live.s.got.count(b"data: ") == 2 and len(pub.listeners) == 1
    held = len(asleep.out_buf)
    assert held < 200, "nothing piles up for a listener that takes nothing: %d" % held
    # a write that sat in the network code: every listener goes, the live ones come back by themselves
    real, t = web._since, [0]
    web._since = lambda start: 5000
    web.write(Stream(), b"x")
    web._since = real
    assert pub.listeners == [] and web.slow_writes == 1
    assert web.last_slow["to"] == "10.0.0.9" and web.last_slow["listeners"] == ["10.0.0.9"], web.last_slow
    await asyncio.sleep(0.05)
    assert live.closed
    for task in tasks:
        await task


asyncio.run(events())


# --- a client that stopped confirming gets nothing more (backlog.py), whatever its socket still takes ---
async def unconfirmed():
    web.EVENT_GAP_S, web.STUCK_S = 0.01, 0.05
    web.backlog.held = lambda w: len(w.s.got) - getattr(w, "confirmed", len(w.s.got))
    pub = web.Publisher(types.SimpleNamespace(to_dict=lambda: {"v": pub.version}))
    live, gone = Stream(), Stream()
    gone.get_extra_info = lambda _: ("10.0.0.8", 1)
    tasks = [asyncio.create_task(pub._events(w)) for w in (live, gone)]
    await asyncio.sleep(0.005)
    gone.confirmed = 0                          # its first state is never confirmed
    first = gone.s.got
    assert first.startswith(b"HTTP/1.1 200 OK") and first.count(b"data: ") == 1 and gone.s.sizes == [len(first)]
    for _ in range(5):
        pub.changed()
        await asyncio.sleep(0.03)
    assert gone.closed and gone.s.got == first, "nothing more went to the listener that confirms nothing"
    assert not live.closed and live.s.got.count(b"data: ") >= 3
    del pub.listeners[:]
    for task in tasks:
        await task

    # an answer goes a packet at a time, one packet ahead of the client's confirmation at most
    body = bytes(range(256)) * 10
    w = Stream()
    w.confirmed = 0
    task = asyncio.create_task(web.reply(w, "200 OK", "text/plain", body))
    await asyncio.sleep(0.02)
    assert w.s.sizes == [800, 800], w.s.sizes
    w.confirmed = 800
    await asyncio.sleep(0.02)
    assert w.s.sizes == [800, 800, 800]
    while not task.done():
        w.confirmed = len(w.s.got)
        await asyncio.sleep(0.01)
    await task
    assert w.s.got.endswith(b"\r\n\r\n" + body) and max(w.s.sizes) == 800 and sum(w.s.sizes) == len(w.s.got)

    # a short answer is one packet
    w = Stream()
    await web.reply_json(w, {"ok": True})
    assert len(w.s.sizes) == 1 and w.s.got.endswith(b'{"ok": true}')

    # a client that stops confirming midway: the answer is given up, not waited for
    w = Stream()
    w.confirmed = 0
    try:
        await web.reply(w, "200 OK", "text/plain", body)
        assert False, "the answer should have been given up"
    except OSError:
        pass
    assert w.s.sizes == [800, 800]

    # the connection closes when everything was confirmed, or after the wait
    start = web._ms()
    await web.finish(w, 60)
    assert w.closed and web._since(start) >= 60
    w = Stream()
    start = web._ms()
    await web.finish(w, 1000)
    assert w.closed and web._since(start) < 500


asyncio.run(unconfirmed())


# --- every connection is watched once and left once, before it is closed; only a finished answer is waited for ---
async def lifecycle():
    web.EVENT_GAP_S = 0.01
    web.backlog.held = lambda w: 0
    calls = []
    watch, leave, finish = web.backlog.watch, web.backlog.leave, web.finish
    web.backlog.watch = lambda w, port: calls.append("watch") or watch(w, port)
    web.backlog.leave = lambda w: calls.append("left after the close" if w.closed else "leave") or leave(w)

    async def spy(w, wait_ms=web.CLOSE_WAIT_MS):
        calls.append(wait_ms)
        await finish(w, wait_ms)

    web.finish = spy
    big = {"v": "x" * 2000}
    pub = web.Publisher(types.SimpleNamespace(to_dict=lambda: big))
    w = Stream()
    await pub._client(Reader(b"GET /nothing HTTP/1.1\r\n\r\n"), w)
    assert calls == ["watch", web.CLOSE_WAIT_MS, "leave"] and w.closed, calls

    del calls[:]
    w = Stream()
    w.s.write = lambda buf: (_ for _ in ()).throw(OSError(104))     # the client reset the connection
    await pub._client(Reader(b"GET /state HTTP/1.1\r\n\r\n"), w)
    assert calls == ["watch", 0, "leave"] and w.closed, calls

    del calls[:]
    w = Stream()
    task = asyncio.create_task(pub._client(Reader(b"GET /events HTTP/1.1\r\n\r\n"), w))
    await asyncio.sleep(0.03)
    # a state larger than a packet still goes, whole, to a listener that holds nothing
    assert w.s.sizes[0] > 2000 and w.s.got.count(b"data: ") == 1
    del pub.listeners[:]
    await task
    assert calls == ["watch", 0, "leave"] and w.closed, calls
    web.backlog.watch, web.backlog.leave, web.finish = watch, leave, finish


async def silent():
    """A client that connects and sends nothing, or stops midway through a body, is dropped: lwIP never ends a
    connection that is only read from, and each one held a connection for good."""
    class Silent:
        async def readline(self):
            await asyncio.sleep(3600)

        async def read(self, n):
            await asyncio.sleep(3600)

    head, body = web.HEAD_S, web.BODY_S
    web.HEAD_S = web.BODY_S = 0.05
    pub = web.Publisher(types.SimpleNamespace(to_dict=lambda: {}))
    w = Stream()
    await asyncio.wait_for(pub._client(Silent(), w), 2)
    assert w.closed and not w.s.got, "no request within HEAD_S: closed, nothing answered"
    req = web.Request("PUT", "/x", {"content-length": "10"}, Silent())
    for read in (web.discard(req), web.read_some(req, 10)):
        try:
            await asyncio.wait_for(read, 2)
            raise AssertionError("a body that never comes must time out")
        except asyncio.TimeoutError:
            pass
    web.HEAD_S, web.BODY_S = head, body


asyncio.run(silent())
asyncio.run(lifecycle())

print("all good")
