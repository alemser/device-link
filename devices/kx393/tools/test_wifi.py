#!/usr/bin/env python3
"""Tests the Pico's Wi-Fi (firmware/wifi.py) on the computer, with a fake Wi-Fi chip.

This file belongs to the shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    python3 tools/test_wifi.py
"""

import builtins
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
        self.txpower = 31       # dBm: what the chip reports as it starts
        self.rssi = -61         # dBm: how well it hears the router

    def active(self, on=None):
        if on is None:
            return self._active
        self._active = on

    def config(self, *args, **kw):
        if args == ("mac",):
            return b"\x2c\xcf\x67\xf2\xd8\x5e"
        if args == ("txpower",):
            return self.txpower
        if "txpower" in kw:
            self.txpower = kw.pop("txpower")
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

    def status(self, what=None):
        return self.rssi if what == "rssi" else self._status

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

async def fake_wait_for(coro, seconds):
    return await coro

wifi.asyncio = types.SimpleNamespace(sleep=fake_sleep, create_task=lambda coro: coro.close(), wait_for=fake_wait_for)

tmp = tempfile.mkdtemp()


def fresh(name, saved=None, routers=None, **more):
    """A Wifi with the chip already up, as task() leaves it on its first round."""
    path = os.path.join(tmp, name + ".json")
    if saved:
        with open(path, "w") as f:
            json.dump(saved, f)
    FakeWLAN.routers = routers or {}
    net = wifi.Wifi(model="demo", hostname="demo", prefix="DEMO", net_file=path, **more)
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


def request(net, method, path, body=None, query=None):
    raw = json.dumps(body).encode() if body is not None else b""

    async def readexactly(n):
        return raw[:n]
    req = types.SimpleNamespace(method=method, path=path, length=len(raw), query=query or {},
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

# --- a radio trial: weaker and fewer transmissions for a while, and back by itself ---

assert wifi.radio_request({"txpower": "10"}, 31, 4) == (10, None, wifi.RADIO_MINUTES)
assert wifi.radio_request({"ping_s": "4", "minutes": "2"}, 31, 4) == (None, 4, 2)
assert wifi.radio_request({"txpower": "1", "ping_s": "1", "minutes": "60"}, 31, 4) == (1, 1, 60)
for bad in ({}, {"minutes": "5"}, {"txpower": "0"}, {"txpower": "32"}, {"txpower": "loud"}, {"txpower": "-5"},
            {"txpower": "10.5"}, {"ping_s": "0"}, {"ping_s": "5"}, {"txpower": "10", "minutes": "0"},
            {"txpower": "10", "minutes": "61"}, {"txpower": "25", "ping_s": ""}):
    if bad == {"txpower": "25", "ping_s": ""}:
        assert wifi.radio_request(bad, 31, 4) == (25, None, wifi.RADIO_MINUTES)     # an empty value: not asked for
        continue
    try:
        wifi.radio_request(bad, 31, 4)
        raise AssertionError("accepted %r" % bad)
    except ValueError:
        pass
try:
    wifi.radio_request({"txpower": "25"}, 20, 4)        # never above what the chip started with
    raise AssertionError("accepted more than full power")
except ValueError:
    pass

watchers = []
wifi.asyncio.create_task = watchers.append
net = fresh("radio", saved={"ssid": "Home", "psk": "12345678"}, routers={"Home": "12345678"})
status, body = request(net, "GET", "/wifi/radio")
quiet_off = {"full": 31, "rssi": -61, "quiet": None}
assert status == 200 and body == dict(quiet_off, txpower=31, ping_s=1, trial=None), body
assert request(net, "POST", "/wifi/radio", query={"txpower": "10"})[0] == 409       # not on the home network
run(net._connect("Home", "12345678"))
assert request(net, "POST", "/wifi/radio", query={"txpower": "40"})[0] == 400
assert request(net, "POST", "/wifi/radio", query={})[0] == 400
assert net.sta.txpower == 31 and web.ping_s == 1 and not watchers                   # a refusal changes nothing
status, body = request(net, "POST", "/wifi/radio", query={"txpower": "10", "ping_s": "4", "minutes": "2"})
assert status == 200 and body == dict(quiet_off, txpower=10, ping_s=4, trial={"left_s": 120}), body
assert net.sta.txpower == 10 and web.ping_s == 4 and len(watchers) == 1
# Changing a running trial starts no second watcher, keeps what was not asked for, and counts its minutes afresh.
clock.now += 60
assert request(net, "GET", "/wifi/radio")[1]["trial"] == {"left_s": 60}
status, body = request(net, "POST", "/wifi/radio", query={"txpower": "5", "minutes": "3"})
assert body["txpower"] == 5 and body["ping_s"] == 4 and body["trial"] == {"left_s": 180} and len(watchers) == 1


async def watch_until(net, stop_after_s):
    """Runs the trial's watcher for at most stop_after_s of the fake clock."""
    task = asyncio.ensure_future(watchers.pop())
    end = clock.now + stop_after_s
    while not task.done() and clock.now < end:
        await asyncio.sleep(0)
    alive = not task.done()
    if alive:
        task.cancel()
    return alive

# Its minutes over: full power and the usual ping again.
assert run(watch_until(net, 179)) and net.sta.txpower == 5                          # one second short: still on
assert not net._radio_watched                                                       # a watcher that ended says so
net.start_radio(None, None, 1)
assert not run(watch_until(net, 3600))
assert net.sta.txpower == 31 and web.ping_s == 1 and net._radio is None and not net._radio_watched
assert request(net, "GET", "/wifi/radio")[1]["trial"] is None
# The home network lost during a trial: back to full power at once, not after the minutes.
request(net, "POST", "/wifi/radio", query={"txpower": "2", "ping_s": "3", "minutes": "60"})
net.sta.connected = False
before = clock.now
assert not run(watch_until(net, 3600)) and clock.now - before < 5
assert net.sta.txpower == 31 and web.ping_s == 1 and net._radio is None
# ?end=1 ends it by hand, and works even offline; with no trial it does nothing.
net.sta.connected = True
request(net, "POST", "/wifi/radio", query={"txpower": "8"})
status, body = request(net, "POST", "/wifi/radio", query={"end": "1"})
assert status == 200 and body["txpower"] == 31 and body["trial"] is None and web.ping_s == 1
assert not run(watch_until(net, 3600)) and not net._radio_watched                   # its watcher leaves by itself
net.sta.txpower = 17
assert request(net, "POST", "/wifi/radio", query={"end": "1"})[0] == 200 and net.sta.txpower == 17
# Full power is what the chip reports as it starts; when that makes no sense, RADIO_FULL_DBM.
net = fresh("radio-full")
net.sta.txpower = 20
net._read_full()
assert net.full_dbm == 20
for odd in (127, 0, -3, None):
    net = fresh("radio-odd")
    net.sta.txpower = odd
    net._read_full()
    assert net.full_dbm == wifi.RADIO_FULL_DBM, odd
wifi.asyncio.create_task = lambda coro: coro.close()

# --- a quiet bridge: low power while the router is heard well, full power otherwise ---

home = {"Home": "12345678"}
net = fresh("quiet", saved={"ssid": "Home", "psk": "12345678"}, routers=home, quiet_dbm=4)
net._supervise()
assert net.sta.txpower == 31 and not net.quiet                  # not connected yet: full power to get there
run(net._connect("Home", "12345678"))
net._supervise()
assert net.sta.txpower == 4 and net.quiet                       # connected, the router heard at -61
assert request(net, "GET", "/wifi/radio")[1]["quiet"] == {"dbm": 4, "on": True, "drops": 0}
# The signal: quiet down to QUIET_RSSI less the slack, full below that, and quiet again only from QUIET_RSSI up.
for rssi, power in ((wifi.QUIET_RSSI - wifi.QUIET_SLACK, 4), (wifi.QUIET_RSSI - wifi.QUIET_SLACK - 1, 31),
                    (wifi.QUIET_RSSI - 1, 31), (wifi.QUIET_RSSI, 4)):
    net.sta.rssi = rssi
    clock.now += 30
    net._supervise()
    assert net.sta.txpower == power, (rssi, net.sta.txpower)
net.sta.status = lambda what=None: 1 / 0                        # a chip that can't say how it hears: full power
clock.now += 30
net._supervise()
assert net.sta.txpower == 31 and not net.quiet
del net.sta.status
net._supervise()
assert net.sta.txpower == 4
# The router restarts after hours of quiet: full power while away, quiet again once back, and nothing held against it.
clock.now += 7200
net._supervise()
net.sta.connected = False
net._supervise()
assert net.sta.txpower == 31 and net.quiet_drops == 0
net.sta.connected = True
net._supervise()
assert net.sta.txpower == 4
# The network lost soon after going quiet, three times in a row: the quiet power is the suspect, full power stays.
for n in (1, 2, 3):
    clock.now += 60
    net._supervise()
    net.sta.connected = False
    net._supervise()
    assert net.sta.txpower == 31 and net.quiet_drops == n
    net.sta.connected = True
    net._supervise()
    assert net.sta.txpower == (4 if n < 3 else 31), n
clock.now += 7200
net._supervise()
assert net.sta.txpower == 31 and not net.quiet
assert request(net, "GET", "/wifi/radio")[1]["quiet"] == {"dbm": 4, "on": False, "drops": 3}
# Two quick losses, then a long quiet spell before the next: the count starts again.
net = fresh("quiet-forgiven", saved={"ssid": "Home", "psk": "12345678"}, routers=home, quiet_dbm=4)
run(net._connect("Home", "12345678"))
for gap, drops in ((60, 1), (60, 2), (wifi.QUIET_SOON_S, 0)):
    net._supervise()
    clock.now += gap
    net._supervise()
    net.sta.connected = False
    net._supervise()
    assert net.quiet_drops == drops, (gap, net.quiet_drops)
    net.sta.connected = True
# A trial has the radio while it runs, and its end goes back to the quiet power, not to full.
net = fresh("quiet-trial", saved={"ssid": "Home", "psk": "12345678"}, routers=home, quiet_dbm=4)
run(net._connect("Home", "12345678"))
net._supervise()
watchers = []
wifi.asyncio.create_task = watchers.append
assert request(net, "POST", "/wifi/radio", query={"txpower": "12"})[1]["txpower"] == 12
net._supervise()
assert net.sta.txpower == 12                                    # the round leaves the trial's power alone
assert request(net, "POST", "/wifi/radio", query={"end": "1"})[1]["txpower"] == 4
watchers.pop().close()
wifi.asyncio.create_task = lambda coro: coro.close()
# A bridge with no quiet power never touches the chip's power.
net = fresh("loud", saved={"ssid": "Home", "psk": "12345678"}, routers=home)
run(net._connect("Home", "12345678"))
net.sta.txpower = 23
net._supervise()
assert net.sta.txpower == 23 and not net.quiet

# --- a weak supply: never above max_dbm, whatever happens ---

loud = net
radio_file = os.path.join(tmp, "radio.json")
weak = dict(saved={"ssid": "Home", "psk": "12345678"}, max_dbm=4, delay_s=3, pm=wifi.PM_SAVE, radio_file=radio_file)
net = fresh("weak", routers=home, **weak)
net._read_full()
assert net.full_dbm == 4
at_connect = []
connect = net.sta.connect
net.sta.connect = lambda *a: (at_connect.append(net.sta.txpower), connect(*a))
run(net._connect("Home", "12345678"))
assert at_connect == [4], at_connect                            # held before the first packet, not after
for rssi in (-61, -85):
    net.sta.rssi = rssi
    net._supervise()
    assert net.sta.txpower == 4
assert request(net, "POST", "/wifi/radio", query={"txpower": "5"})[0] == 400       # not in a trial either
wifi.asyncio.create_task = lambda coro: coro.close()
assert request(net, "POST", "/wifi/radio", query={"txpower": "2"})[1]["txpower"] == 2
assert request(net, "POST", "/wifi/radio", query={"end": "1"})[1]["txpower"] == 4
net.sta.txpower = 31
net.open_setup()
assert net.sta.txpower == 4                                     # the setup network is the same radio
# A chip that refuses the limit: no connection is tried.
net = fresh("weak-refused", routers=home, **weak)
net._read_full()
net.sta.config = lambda *a, **kw: 1 / 0
try:
    run(net._connect("Home", "12345678"))
    raise AssertionError("connected without the limit")
except ZeroDivisionError:
    assert not net.sta.connected
# main.py's rescue finds the limits in the file; written once, and emptied when the limit goes.
net._keep_limits()
assert json.load(open(radio_file)) == {"max_dbm": 4, "pm": wifi.PM_SAVE, "delay_s": 3}
stamp = os.stat(radio_file).st_mtime_ns
net._keep_limits()
assert os.stat(radio_file).st_mtime_ns == stamp
fresh("unlimited", radio_file=radio_file)._keep_limits()
assert json.load(open(radio_file)) == {}
none = os.path.join(tmp, "none.json")
fresh("never", radio_file=none)._keep_limits()
assert not os.path.exists(none)                                 # the other bridges write nothing
# task() waits delay_s before it touches the chip.
started = []
def chip(kind):
    started.append(clock.now)
    raise KeyboardInterrupt
fake_network.WLAN, wlan = chip, fake_network.WLAN
net = wifi.Wifi(model="demo", hostname="demo", prefix="DEMO", net_file=none, **{k: v for k, v in weak.items() if k != "saved"})
t0 = clock.now
try:
    run(net.task())
except KeyboardInterrupt:
    pass
fake_network.WLAN = wlan
assert started == [t0 + 3], (t0, started)
net = loud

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
wifi.mem32 = mem32                                      # bound as the module loads, on the Pico: the timer imports nothing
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
# Nor may it import: on the Pico an import statement looks for the module's file on the flash every time it runs,
# and from a timer that renames the file the program was writing (flash.py; test_timers.py checks it in the code).
imported, real_import = [], builtins.__import__
builtins.__import__ = lambda name, *a, **kw: imported.append(name) or real_import(name, *a, **kw)
try:
    for _ in range(wifi.STALL_S):
        wifi._look(None)
finally:
    builtins.__import__ = real_import
del wifi.open
assert imported == [], "the timer callback ran an import statement: %s" % imported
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
wifi.mem32 = None

# main.py's count of boots that never got healthy: cleared after a minute on the network, or 10 minutes running
health = os.path.join(tempfile.mkdtemp(), "health.json")


class Sta:
    up = False

    def isconnected(self):
        return self.up


me = types.SimpleNamespace(healthy=False, _connected_at=None, sta=Sta())
clock.now = 10.0
with open(health, "w") as f:
    json.dump({"boots": 4}, f)
wifi.Wifi._note_health(me, health)
me.sta.up = True
clock.now = 20.0
wifi.Wifi._note_health(me, health)
clock.now = 79.0
wifi.Wifi._note_health(me, health)
assert not me.healthy and json.load(open(health)) == {"boots": 4}, "59 s on the network: not yet"
import __main__                                         # noqa: E402
__main__.told = {}                                      # main.py's: its boot timer asks this, not the flash
clock.now = 80.5
wifi.Wifi._note_health(me, health)
assert me.healthy and json.load(open(health)) == {"boots": 0}
assert __main__.told == {"healthy": True}, "main.py is told in memory that the boot got healthy"
# A flash that takes no write: main.py is told all the same (its timer must not restart a bridge that works)
__main__.told = {}
me = types.SimpleNamespace(healthy=False, _connected_at=1, sta=Sta())
me.sta.up = True
try:
    wifi.Wifi._note_health(me, os.path.join(health, "no", "such", "folder"))
    raise AssertionError("the write should have failed")
except OSError:
    pass
assert __main__.told == {"healthy": True} and not me.healthy
del __main__.told
assert "tell_main(\"healthy\", False)" in open(os.path.join(HERE, "..", "firmware", "wifi.py")).read(), \
    "the boot starts not healthy, said as wifi.py loads"
me = types.SimpleNamespace(healthy=False, _connected_at=None, sta=Sta())
clock.now = 599.0
wifi.Wifi._note_health(me, health)
assert not me.healthy
clock.now = 600.0
wifi.Wifi._note_health(me, health)
assert me.healthy, "10 minutes running, no network: healthy all the same (the router may be off)"

# wifi.json holding valid JSON of the wrong shape is a missing file: raised, it stopped the bridge from ever joining a
# network or opening its setup network (the flash can hold anything)
shape = os.path.join(tmp, "shape.json")
for bad in ("[]", "null", "7", '"home"', '{"ssid": 5}', '{"ssid": ""}', "{"):
    with open(shape, "w") as f:
        f.write(bad)
    assert wifi._load(shape) is None, bad
for text, want in (('{"ssid": "home"}', {"ssid": "home", "psk": ""}),
                   ('{"ssid": "home", "psk": ["x"]}', {"ssid": "home", "psk": ""}),
                   ('{"ssid": "home", "psk": "pw", "x": 1}', {"ssid": "home", "psk": "pw"})):
    with open(shape, "w") as f:
        f.write(text)
    assert wifi._load(shape) == want, text


# The chip's start-up fails once: the whole of it is tried again on the next round, and the watchdog's task was
# started before the chip was touched. With sta left set, the block never ran again: no discovery, no watchdog.
class Stop(BaseException):
    pass


def failing_once(kind):
    w = FakeWLAN(kind)
    chips.append(w)
    if len(chips) == 1:
        def refuses(on=None):
            raise OSError("the chip did not start")
        w.active = refuses
    return w


def spy_task(coro):
    started.append(coro.__name__)
    coro.close()


async def two_rounds(seconds):
    rounds.append(1)
    if len(rounds) == 1:
        assert me.sta is None and started == ["watchdog"], (me.sta, started)
    else:
        raise Stop()


chips, started, rounds = [], [], []
real_network, real_asyncio = wifi.network, wifi.asyncio
wifi.network = types.SimpleNamespace(hostname=lambda name: None, WLAN=failing_once, STA_IF=0, AP_IF=1)
wifi.asyncio = types.SimpleNamespace(sleep=fake_sleep, create_task=spy_task, wait_for=fake_wait_for)
me = wifi.Wifi(model="demo", hostname="demo", prefix="DEMO", net_file=os.path.join(tmp, "nothing.json"))
me._wait = two_rounds
me.healthy = True                   # not this test's matter: no health.json written where the test runs
try:
    run(me.task())
    raise AssertionError("task() never ends by itself")
except Stop:
    pass
wifi.network, wifi.asyncio = real_network, real_asyncio
assert me.sta is not None and me.ap is not None and me.name == "DEMO-D85E"
assert started == ["watchdog", "_discovery"], started

print("all good")
