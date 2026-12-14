"""One HTTP request from a bridge to another bridge (an amplifier's to the source it holds, wake.py).

This file belongs to the shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    status, body = await request("192.168.178.116", "POST", "/control?target=hold&on=1", 3000)

A short connection each time, closed by the other side (HTTP/1.0): a bridge keeps few connections open
(listeners.py), so nothing is left standing. OSError when the other bridge does not answer in time, or answers
something that is not HTTP with a JSON body.

parse() runs the same in MicroPython and in the computer's Python (the devices' tools/test_wake.py).
"""

import json

try:
    import asyncio
except ImportError:             # pragma: no cover
    import uasyncio as asyncio


def parse(data):
    """(status, body as JSON) of an HTTP answer; OSError when it is not one."""
    head, _, body = data.partition(b"\r\n\r\n")
    try:
        return int(head.split(b" ", 2)[1].decode()), json.loads(body.decode())
    except (IndexError, ValueError, UnicodeError):
        raise OSError("not an answer")


async def _exchange(ip, method, path):
    reader, writer = await asyncio.open_connection(ip, 80)
    try:
        writer.write(("%s %s HTTP/1.0\r\nHost: %s\r\nContent-Length: 0\r\n\r\n" % (method, path, ip)).encode())
        await writer.drain()
        data = b""
        while True:
            chunk = await reader.read(512)
            if not chunk:
                break
            data += chunk
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass
    return data


async def request(ip, method, path, timeout_ms):
    """(status, body as JSON) of one request; OSError when there is no answer in time."""
    try:
        data = await asyncio.wait_for(_exchange(ip, method, path), timeout_ms / 1000)
    except asyncio.TimeoutError:
        raise OSError("timeout")
    return parse(data)
