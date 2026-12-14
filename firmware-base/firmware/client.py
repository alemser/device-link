"""One HTTP request from a bridge to another bridge (an amplifier's to the source it holds, wake.py).

This file belongs to the shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    status, body = await request("192.168.178.116", "POST", "/control?target=hold&on=1", 3000)

A short connection each time, on a socket of its own, closed by the other side (HTTP/1.0): a bridge keeps few connections open
(listeners.py), so nothing is left standing. OSError when the other bridge does not answer in time, or answers
something that is not HTTP with a JSON body.

parse() runs the same in MicroPython and in the computer's Python (the devices' tools/test_wake.py).
"""

import json

try:
    import asyncio
except ImportError:             # pragma: no cover
    import uasyncio as asyncio
import errno
import socket
import time

STEP_MS = 30                    # how often the socket is tried: a bridge at home answers in tens of ms
MAX_BYTES = 8192                # a bridge's whole /state is under 1 kB
_AGAIN = (errno.EAGAIN, errno.EINPROGRESS, getattr(errno, 'EALREADY', errno.EAGAIN), 119)    # 119: EINPROGRESS in lwIP


def parse(data):
    """(status, body as JSON) of an HTTP answer; OSError when it is not one."""
    head, _, body = data.partition(b"\r\n\r\n")
    try:
        return int(head.split(b" ", 2)[1].decode()), json.loads(body.decode())
    except (IndexError, ValueError, UnicodeError):
        raise OSError("not an answer")


def _wait(e):
    """A socket call that only has to be tried again later (OSError otherwise)."""
    return e.args and e.args[0] in _AGAIN


def _exchange(sock, ip, method, path, left):
    """The request written and the whole answer read, a little at a time; `left()` says whether there is still time.
    A generator: each yield is a pause for the caller to sleep through."""
    try:
        sock.connect(socket.getaddrinfo(ip, 80)[0][-1])
    except OSError as e:
        if not _wait(e):
            raise
    out = ("%s %s HTTP/1.0\r\nHost: %s\r\nContent-Length: 0\r\n\r\n" % (method, path, ip)).encode()
    while out:
        if not left():
            raise OSError("timeout")
        try:
            out = out[sock.send(out):]
        except OSError as e:
            if not (_wait(e) or e.args and e.args[0] == errno.ENOTCONN):    # still connecting
                raise
            yield
    data = b""
    while True:
        if not left():
            raise OSError("timeout")
        try:
            chunk = sock.recv(512)
        except OSError as e:
            if not _wait(e):
                raise
            yield
            continue
        if not chunk:
            return data
        data += chunk
        if len(data) > MAX_BYTES:
            raise OSError("too long")


async def request(ip, method, path, timeout_ms):
    """(status, body as JSON) of one request; OSError when there is no answer in time.

    The socket is this function's own, never the event loop's: it is tried every STEP_MS and always closed here. A
    wait_for() around a stream left a task cancelled in the middle of a read, its socket still known to the loop
    (suspected of hanging the MR 780's bridge on 2026-12-13, when a source took longer than the time given)."""
    start = time.ticks_ms()
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.setblocking(False)
        steps = _exchange(sock, ip, method, path, lambda: time.ticks_diff(time.ticks_ms(), start) < timeout_ms)
        while True:
            try:
                next(steps)
            except StopIteration as done:
                return parse(done.value)
            await asyncio.sleep_ms(STEP_MS)
    finally:
        sock.close()
