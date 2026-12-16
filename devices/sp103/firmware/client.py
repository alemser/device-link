"""One HTTP request from a bridge to another bridge (the amp's wake.py to the source it holds).

Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    status, body = await request("192.168.178.116", "POST", "/control?target=hold&on=1", 3000)

A short HTTP/1.0 connection each time. OSError when there is no answer in time, or it is not HTTP with a JSON body.
The answer is whole at its Content-Length: the other bridge closes only after this one confirmed the last packet,
and lwIP confirms a lone packet up to 250 ms late.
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


def whole(data):
    """Has the answer arrived whole? Known only when it says its length; without one it ends when the bridge closes."""
    head, sep, body = data.partition(b"\r\n\r\n")
    for line in head.split(b"\r\n")[1:] if sep else ():
        name, _, value = line.partition(b":")
        if name.strip().lower() == b"content-length":
            try:
                return len(body) >= int(value)
            except ValueError:
                return False
    return False


def _wait(e):
    """A socket call that only has to be tried again later (OSError otherwise)."""
    return e.args and e.args[0] in _AGAIN


def _exchange(sock, ip, method, path, left):
    """Writes the request and reads the whole answer; a generator, each yield a pause for the caller to sleep
    through. `left()` says whether there is still time."""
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
        data += chunk
        if not chunk or whole(data):
            return data
        if len(data) > MAX_BYTES:
            raise OSError("too long")


async def request(ip, method, path, timeout_ms):
    """(status, body as JSON) of one request; OSError when there is no answer in time.

    The socket is this function's own, tried every STEP_MS and always closed here: a wait_for() around a stream
    leaves a cancelled task's socket known to the event loop."""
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
