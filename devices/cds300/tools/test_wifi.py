#!/usr/bin/env python3
"""Tests the Pico's Wi-Fi (firmware/wifi.py) on the computer, with a fake Wi-Fi chip.

This file belongs to the shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    python3 tools/test_wifi.py
"""

import asyncio
import json
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))


class Clock:
    now = 1000.0

    def time(self):
        return self.now

    def ticks_ms(self):
        return int(self.now * 1000)

    def ticks_diff(self, a, b):
        return a - b


clock = Clock()


class FakeWLAN:
    """The chip's two sides: the home network (STA) and the setup network (AP)."""
    routers = {}                # the networks on the air: ssid -> password ("" = open)

    def __init__(self, kind):
        self.kind = kind
        self._active = False
        self.connected = False
        self._status = 0
        self.cfg = {}

    def active(self, on=None):
        if on is None:
            return self._active
        self._active = on

    def config(self, *args, **kw):
        if args == ("mac",):
            return b"\x2c\xcf\x67\xf2\xd8\x5e"
        self.cfg.update(kw)

    def connect(self, ssid, psk=""):
        if ssid not in self.routers:
            self.connected, self._status = False, -2
        elif self.routers[ssid] != psk:
            self.connected, self._status = False, -3
        else:
            self.connected, self._status = True, 3
            self.ssid = ssid

    def disconnect(self):
        self.connected, self._status = False, 0

    def isconnected(self):
        return self.connected

    def status(self):
        return self._status

    def ifconfig(self):
        return ("192.168.4.1",) if self.kind == "ap" else ("192.168.1.77",)

    def scan(self):
        return [(b"Home", b"x", 6, -50, 3, 1), (b"Home", b"y", 11, -40, 3, 2), (b"", b"z", 1, -30, 3, 1),
                (b"Neighbour", b"w", 1, -70, 0, 1)]


fake_network = types.SimpleNamespace(STA_IF="sta", AP_IF="ap", hostname=lambda h: None,
                                     WLAN=lambda kind: FakeWLAN(kind))
real_time = sys.modules["time"]
sys.modules["network"] = fake_network
sys.modules["time"] = clock
import wifi   # noqa: E402
import web    # noqa: E402
sys.modules["time"] = real_time


async def fake_sleep(s):
    clock.now += s
    await asyncio.sleep(0)

wifi.asyncio = types.SimpleNamespace(sleep=fake_sleep, create_task=lambda coro: coro.close())

tmp = tempfile.mkdtemp()


def fresh(name, saved=None, routers=None):
    """A Wifi with the chip already up, as task() leaves it on its first round."""
    path = os.path.join(tmp, name + ".json")
    if saved:
        with open(path, "w") as f:
            json.dump(saved, f)
    FakeWLAN.routers = routers or {}
    net = wifi.Wifi(model="demo", hostname="demo", prefix="DEMO", net_file=path)
    net.sta, net.ap = FakeWLAN("sta"), FakeWLAN("ap")
    net.name, net.setup_ssid = "DEMO-D85E", "DeviceLink-DEMO-D85E"
    return net


def run(coro):
    return asyncio.run(coro)


class Writer:
    def __init__(self):
        self.data = b""

    def write(self, b):
        self.data += b if isinstance(b, bytes) else b.encode()

    async def drain(self):
        pass


def request(net, method, path, body=None):
    raw = json.dumps(body).encode() if body is not None else b""

    async def readexactly(n):
        return raw[:n]
    req = types.SimpleNamespace(method=method, path=path, length=len(raw),
                                reader=types.SimpleNamespace(readexactly=readexactly))
    w = Writer()
    run((net.page if path == "/" else net.handle)(req, w))
    head, _, payload = w.data.partition(b"\r\n\r\n")
    status = int(head.split()[1])
    return status, (json.loads(payload) if b"application/json" in head else payload.decode())


# --- validate ---

assert wifi.validate({"ssid": "Home", "psk": "12345678"}) == ("Home", "12345678")
assert wifi.validate({"ssid": "Aberta"}) == ("Aberta", "")
for bad in ({"ssid": ""}, {"psk": "12345678"}, {"ssid": "Home", "psk": "1234567"}, {"ssid": "x" * 33}, [1]):
    try:
        wifi.validate(bad)
        raise AssertionError("accepted %r" % (bad,))
    except ValueError:
        pass

# --- collapse: one per name, the strongest, no hidden ones; the 6th field (a count) doesn't matter ---

assert wifi.collapse(FakeWLAN("sta").scan()) == [{"ssid": "Home", "rssi": -40, "secure": True},
                                                 {"ssid": "Neighbour", "rssi": -70, "secure": False}]
assert len(wifi.collapse([(b"n%d" % i, b"", 1, -i, 0, 1) for i in range(30)])) == 20

# --- the saved network: wifi.json first, then older Picos' secrets.py ---

net = fresh("empty")
sys.modules["secrets"] = types.SimpleNamespace(WIFI_SSID="Old", WIFI_PASSWORD="old-password")
assert net.saved() == {"ssid": "Old", "psk": "old-password"}
net = fresh("saved", saved={"ssid": "Home", "psk": "12345678"})
assert net.saved() == {"ssid": "Home", "psk": "12345678"}
sys.modules["secrets"] = types.SimpleNamespace(WIFI_SSID="")
assert fresh("nothing").saved() is None

# --- no saved network: the setup network opens at once ---

net = fresh("first-time")
net._supervise()
assert net.setup_open() and net.ap.cfg == {"ssid": "DeviceLink-DEMO-D85E", "key": "amplink-setup"}
assert request(net, "GET", "/")[0] == 200
assert "DEMO-D85E" in request(net, "GET", "/")[1]
status, body = request(net, "GET", "/wifi")
assert status == 200 and body["setup"] == {"open": True, "ssid": "DeviceLink-DEMO-D85E"} and body["ssid"] == ""
assert request(net, "GET", "/wifi/networks")[1][0]["ssid"] == "Home"
assert json.loads(net.answer()) == {"name": "DEMO-D85E", "model": "demo", "ip": "192.168.4.1", "api": 2}
# The full name and the kind only appear when the bridge provides them.
net.label, net.kind = "Demo Player", "cd_player"
assert json.loads(net.answer()) == {"name": "DEMO-D85E", "model": "demo", "ip": "192.168.4.1", "api": 2,
                                    "label": "Demo Player", "kind": "cd_player"}
assert wifi.PROBE == b"DEVICELINK?"
net.label, net.kind = "", ""

# --- setting up: PUT /wifi connects, saves, and the setup network closes 60 s later ---

FakeWLAN.routers = {"Home": "12345678"}
assert request(net, "PUT", "/wifi", {"ssid": "Home", "psk": "123"})[0] == 400
status, body = request(net, "PUT", "/wifi", {"ssid": "Home", "psk": "12345678"})
assert status == 202 and net.pending == ("Home", "12345678")
ssid, psk = net.pending
net.pending = None
run(net._configure(ssid, psk))
assert net.status == {"state": "connected", "detail": "Home", "ip": "192.168.1.77"}
assert net.saved() == {"ssid": "Home", "psk": "12345678"}
assert json.loads(net.answer())["ip"] == "192.168.1.77"
net._supervise()
assert net.setup_open()                     # still: whoever set it up needs to read the IP
clock.now += wifi.CLOSE_SETUP_AFTER_S
net._supervise()
assert not net.setup_open()
assert request(net, "GET", "/")[0] == 404   # without the setup network, no page

# --- connected, a network switch only goes through with the setup network open ---

assert request(net, "PUT", "/wifi", {"ssid": "Outra", "psk": "12345678"})[0] == 403
assert request(net, "DELETE", "/wifi")[0] == 403
status, body = request(net, "POST", "/wifi/setup")
assert status == 200 and body["setup"]["open"] and net.sta.isconnected()
clock.now += wifi.SETUP_WINDOW_S - 1
net._supervise()
assert net.setup_open()
clock.now += 1
net._supervise()
assert not net.setup_open()

# --- the new network fails: the reason stays in the status and the Pico goes back to the previous one ---

net.open_setup(wifi.SETUP_WINDOW_S)
run(net._configure("Home", "wrong-password"))
assert net.status == {"state": "failed", "detail": "wrong password", "ip": ""}
assert net.sta.isconnected() and net.sta.ssid == "Home"
assert net.saved() == {"ssid": "Home", "psk": "12345678"}
run(net._configure("Gone", ""))
assert net.status["detail"] == "network not found" and net.sta.isconnected()

# --- the saved network goes away (router off): setup opens after 2 min; closes when it comes back ---

net = fresh("router", saved={"ssid": "Home", "psk": "12345678"}, routers={})
net._supervise()
assert not net.setup_open()
clock.now += wifi.OPEN_SETUP_AFTER_S - 1
net._supervise()
assert not net.setup_open()
clock.now += 1
net._supervise()
assert net.setup_open()
FakeWLAN.routers = {"Home": "12345678"}
run(net._connect("Home", "12345678"))
net._supervise()
assert net.setup_open()
clock.now += wifi.CLOSE_SETUP_AFTER_S
net._supervise()
assert not net.setup_open()

# --- health: uptime, drops and how long the last one lasted ---

net = fresh("health", saved={"ssid": "Home", "psk": "12345678"}, routers={"Home": "12345678"})
run(net._connect("Home", "12345678"))
net._supervise()
clock.now += 100
net._supervise()
h = request(net, "GET", "/wifi")[1]["health"]
assert h["uptime_s"] == 100 and h["drops"] == 0 and h["last_drop"] is None and h["reset"] == "", h
net.sta.disconnect()
clock.now += 30
net._supervise()
assert net.describe()["health"]["last_drop"] == {"at_uptime_s": 130, "offline_s": None}
run(net._connect("Home", "12345678"))
clock.now += 30
net._supervise()
h = net.describe()["health"]
assert h["drops"] == 1 and h["last_drop"] == {"at_uptime_s": 130, "offline_s": 30}, h

# --- forgetting the network ---

net.open_setup(wifi.SETUP_WINDOW_S)
assert request(net, "DELETE", "/wifi")[1]["ssid"] == ""
assert net.saved() is None
assert request(net, "GET", "/wifi/nada")[0] == 404

# --- announcements: a bridge tells the others something happened to it ---

packet = wifi.announcement("CDS300-D85E", "192.168.178.116", "playing", 7)
assert packet.startswith(b"DEVICELINK!")
assert wifi.heard(packet) == {"name": "CDS300-D85E", "ip": "192.168.178.116", "event": "playing", "seq": 7}
for junk in (b"DEVICELINK?", b"DEVICELINK!nope", b'DEVICELINK!{"name": 1, "event": "x"}', b'DEVICELINK![1]'):
    assert wifi.heard(junk) is None, junk
assert wifi.broadcast_of("192.168.178.116", "255.255.255.0") == "192.168.178.255"
assert wifi.broadcast_of("10.1.2.3", "255.255.0.0") == "10.1.255.255"
assert wifi.broadcast_of("", "") == "255.255.255.255"


class FakeSocket:
    def __init__(self):
        self.sent = []

    def sendto(self, data, to):
        self.sent.append((data, to))


net = fresh("announce", saved={"ssid": "Home", "psk": "12345678"}, routers={"Home": "12345678"})
got = []
net.on_announce = lambda msg, ip: got.append((msg["name"], msg["event"], ip))
net._heard(packet, "192.168.178.116")
net._heard(packet, "192.168.178.116")                  # the repeat of the same announcement
net._heard(wifi.announcement("CDS300-D85E", "192.168.178.116", "playing", 8), "192.168.178.116")
net._heard(wifi.announcement("DEMO-D85E", "192.168.178.9", "playing", 1), "192.168.178.9")     # its own
net._heard(b"something else", "192.168.178.50")
assert got == [("CDS300-D85E", "playing", "192.168.178.116")] * 2, got

run(net.announce("playing"))                            # offline, or the socket not open yet: nothing
net._sock = FakeSocket()
net.sta.connected = True
net.sta.ifconfig = lambda: ("192.168.178.116", "255.255.255.0", "192.168.178.1", "192.168.178.1")
run(net.announce("playing"))
assert len(net._sock.sent) == wifi.ANNOUNCE_TIMES
assert all(to == ("192.168.178.255", wifi.DISCOVERY_PORT) for _, to in net._sock.sent)
assert wifi.heard(net._sock.sent[0][0])["name"] == "DEMO-D85E" and len({d for d, _ in net._sock.sent}) == 1

# --- the stall note: the timer leaves it in registers, only the loop writes it to the flash ---

mem32 = {wifi.SCRATCH + 4 * i: 0 for i in range(4)}
sys.modules["machine"] = types.SimpleNamespace(mem32=mem32)
stall_file = os.path.join(tempfile.mkdtemp(), "stall.txt")
wifi.STALL_FILE = stall_file


class NoFlash:
    def __call__(self, *a):
        raise AssertionError("the timer callback opened a file")


wifi._keep_stall()
assert not os.path.exists(stall_file)                   # nothing noted, nothing written
clock.now = 967.0
wifi.open = NoFlash()
wifi._stall[:] = [wifi.beat, 0, None, None]
for _ in range(wifi.STALL_S):
    wifi._look(None)
del wifi.open
assert mem32[wifi.SCRATCH] >> 16 == wifi.SCRATCH_MARK and not os.path.exists(stall_file)
wifi._keep_stall()
assert wifi.note(stall_file).endswith(" at uptime 967 s"), wifi.note(stall_file)
assert wifi.unpack_stall([mem32[wifi.SCRATCH + 4 * i] for i in range(4)]) is None      # written once
words = wifi.pack_stall("<generator object '_client' at 200472d0>", 745)
assert all(0 <= w < 1 << 32 for w in words) and wifi.unpack_stall(words) == "_client at uptime 745 s"
assert wifi.unpack_stall(wifi.pack_stall("None", 3)) == "None at uptime 3 s"
assert wifi.unpack_stall(wifi.pack_stall("<generator object 'a_very_long_name' at 2>", 3)) == "a_very_lon at uptime 3 s"
assert wifi.unpack_stall([0x12345678, 1, 2, 3]) is None                                 # power-on garbage
del sys.modules["machine"]

print("all good")
