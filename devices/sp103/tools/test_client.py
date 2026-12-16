"""client.py on the computer: one request to a real server on this machine, an answer that never comes, a refusal.

    python3 tools/test_client.py
"""
import asyncio
import os
import socket
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "firmware"))

# MicroPython's clock and sleep, for the computer's Python.
if not hasattr(time, "ticks_ms"):
    time.ticks_ms = lambda: int(time.monotonic() * 1000)
    time.ticks_diff = lambda a, b: a - b
if not hasattr(asyncio, "sleep_ms"):
    asyncio.sleep_ms = lambda ms: asyncio.sleep(ms / 1000)

import client  # noqa: E402

assert client.parse(b'HTTP/1.0 200 OK\r\n\r\n{"a": 1}') == (200, {"a": 1})
for bad in (b"", b"hello", b"HTTP/1.0 200 OK\r\n\r\nnot json"):
    try:
        client.parse(bad)
        raise AssertionError(bad)
    except OSError:
        pass


def server(answer, wait_s=0.0, open_s=0.0):
    """A server on this machine that answers one connection (after wait_s; never when answer is None) and closes it
    open_s later."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen(1)
    got = []

    def run():
        c, _ = s.accept()
        got.append(c.recv(1024))
        time.sleep(wait_s)
        if answer is not None:
            c.sendall(answer)
            time.sleep(open_s)
        else:
            time.sleep(1.0)
        c.close()
        s.close()

    threading.Thread(target=run, daemon=True).start()
    return s.getsockname()[1], got


real = socket.getaddrinfo
port = None
client.socket.getaddrinfo = lambda ip, p: real(ip, port)      # the bridge always asks port 80


def ask(timeout_ms):
    return asyncio.run(client.request("127.0.0.1", "POST", "/control?target=hold&on=1&by=amp", timeout_ms))


port, got = server(b'HTTP/1.0 200 OK\r\nContent-Type: application/json\r\n\r\n{"hold": {"by": "amp"}}', wait_s=0.3)
assert ask(3000) == (200, {"hold": {"by": "amp"}})
assert got[0].startswith(b"POST /control?target=hold&on=1&by=amp HTTP/1.0\r\n")

port, _ = server(b'HTTP/1.0 409 Conflict\r\n\r\n{"error": "busy"}')
assert ask(3000) == (409, {"error": "busy"})

# an answer that says its length is whole at that length: the bridge closes later
port, _ = server(b'HTTP/1.1 200 OK\r\nContent-Length: 12\r\nConnection: close\r\n\r\n{"ok": true}', open_s=1.0)
t0 = time.monotonic()
assert ask(3000) == (200, {"ok": True}) and time.monotonic() - t0 < 0.5
assert not client.whole(b"HTTP/1.1 200 OK\r\nContent-Length: 12\r\n\r\n{\"ok\": tr")
assert not client.whole(b"HTTP/1.1 200 OK\r\nContent-Length: 12\r\n")
assert not client.whole(b"HTTP/1.0 200 OK\r\nContent-Length: x\r\n\r\n{}")

port, _ = server(None)                  # it takes the request and never answers
t0 = time.monotonic()
try:
    ask(400)
    raise AssertionError("no timeout")
except OSError as e:
    assert "timeout" in str(e), e
assert 0.3 < time.monotonic() - t0 < 0.9

closed = socket.socket()                # nothing listens there
closed.bind(("127.0.0.1", 0))
port = closed.getsockname()[1]
closed.close()
try:
    ask(1000)
    raise AssertionError("no refusal")
except OSError:
    pass

print("client: all good")
