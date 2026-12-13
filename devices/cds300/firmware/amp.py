"""The amplifier this player plays into, the Magnat MR 780, through its own bridge (devices/mr780): found on the Wi-Fi
the way the app finds every bridge, and asked over HTTP. autoplay.py uses it.

- Finding it: "DEVICELINK?" broadcast to UDP 47800 (docs/contract-v2.md, Discovery); the bridge that answers with
  model "mr780" is the amp. Its address is kept in amp.json, so after the player is switched on the first ask goes
  straight to it; when that address stops answering, it is looked for again.
- GET /state: "power" ("on" / "standby", from the amp's LIGA wire), "warmup_s" (the countdown the display shows after
  power-on, null otherwise) and "input_id" (the input the display names).
- GET /settings: "links" says which input plays this player ({"cd": "CDS300-D85E"}), "inputs" the owner's names.
- POST /control?target=key&name=power_toggle, or select_<id>: the amp's own remote and input select.

Every ask gives None when the amp does not answer: the player then plays as if there were no amp to wait for (the
owner's choice, 2026-12-13).

Amp runs in the computer's Python with fake find() and request() (tools/test_autoplay.py); the sockets only on the Pico.
"""

import json

try:
    import asyncio
except ImportError:             # pragma: no cover
    import uasyncio as asyncio

PORT = 47800
PROBE = b"DEVICELINK?"
MODEL = "mr780"
FILE = "amp.json"
FIND_MS = 1500                  # three probes, 500 ms apart: the first packet is sometimes lost (contract)
ASK_MS = 3000                   # the amp's bridge answers in well under a second at home
SELECT_MS = 15000               # select_<id> answers once the selector has stepped there: up to ~10 s on this amp


def answer_ip(packet):
    """The amp's address out of one discovery answer, or None when the answer is not the MR 780's."""
    try:
        a = json.loads(packet.decode())
    except (ValueError, UnicodeError):
        return None
    if not isinstance(a, dict) or a.get("model") != MODEL:
        return None
    ip = a.get("ip")
    return ip if isinstance(ip, str) and ip else None


def _broadcast():
    """The Wi-Fi's broadcast address (192.168.178.255), or the all-ones one when it can't be told."""
    try:
        import network
        ip, mask = network.WLAN(network.STA_IF).ifconfig()[:2]
        a = [int(x) for x in ip.split(".")]
        m = [int(x) for x in mask.split(".")]
        return ".".join(str(a[i] | (~m[i] & 255)) for i in range(4))
    except Exception:
        return "255.255.255.255"


async def find():
    """The MR 780's bridge's address, or None when none answers."""
    import socket
    from udp import poller, ready
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except Exception:
            pass
        s.setblocking(False)
        p = poller(s)
        to = socket.getaddrinfo(_broadcast(), PORT)[0][-1]
        for _ in range(3):
            try:
                s.sendto(PROBE, to)
            except OSError:
                pass
            for _ in range(10):
                await asyncio.sleep(FIND_MS / 30000)
                while ready(p):
                    try:
                        ip = answer_ip(s.recv(512))
                    except OSError:
                        break
                    if ip:
                        return ip
        return None
    finally:
        s.close()


async def request(ip, method, path, timeout_ms):
    """(status, body as JSON) of one HTTP request to a bridge; OSError when it does not answer in time."""
    async def go():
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
    try:
        data = await asyncio.wait_for(go(), timeout_ms / 1000)
    except asyncio.TimeoutError:
        raise OSError("timeout")
    head, _, body = data.partition(b"\r\n\r\n")
    try:
        status = int(head.split(b" ", 2)[1].decode())
        return status, json.loads(body.decode())
    except (IndexError, ValueError, UnicodeError):
        raise OSError("not an answer")


def _load(path):
    try:
        with open(path) as f:
            ip = json.load(f).get("ip")
        return ip if isinstance(ip, str) and ip else None
    except (OSError, ValueError, AttributeError):
        return None


def _save(path, ip):
    try:
        with open(path, "w") as f:
            json.dump({"ip": ip}, f)
    except OSError:
        pass


class Amp:
    """The MR 780's bridge. own_name(): this player's discovery name, as the amp's "links" carries it (known once
    the Wi-Fi chip is up, so asked each time)."""

    def __init__(self, own_name, find=find, request=request, path=FILE):
        self.own_name = own_name
        self._find = find
        self._request = request
        self.path = path
        self.ip = _load(path) if path else None

    async def _ask(self, method, path, timeout_ms=ASK_MS):
        """The answer's JSON, or None. A kept address that fails is looked for again, once."""
        for attempt in range(2):
            if self.ip is None:
                ip = await self._find()
                if ip is None:
                    return None
                self.ip = ip
                if self.path:
                    _save(self.path, ip)
            try:
                status, body = await self._request(self.ip, method, path, timeout_ms)
                return body if status == 200 else None
            except OSError:
                self.ip = None
        return None

    async def state(self):
        """The amp's /state, or None."""
        s = await self._ask("GET", "/state")
        return s if isinstance(s, dict) else None

    async def cd_input(self):
        """(id, name) of the amp's input linked to this player, or (None, None) when none is."""
        s = await self._ask("GET", "/settings")
        if not isinstance(s, dict):
            return None, None
        for iid, name in (s.get("links") or {}).items():
            if name == self.own_name():
                return iid, (s.get("inputs") or {}).get(iid) or iid.upper()
        return None, None

    async def press(self, key):
        """One of the amp's keys (power_toggle, select_<id>): True once the amp's bridge has done it."""
        long = key.startswith("select_")
        return await self._ask("POST", "/control?target=key&name=" + key, SELECT_MS if long else ASK_MS) is not None

    async def input_name(self, iid):
        """The owner's name for an input of the amp, or the id in capitals."""
        s = await self._ask("GET", "/settings")
        names = s.get("inputs") if isinstance(s, dict) else None
        return (names or {}).get(iid) or (iid or "").upper()
