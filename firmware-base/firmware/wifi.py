"""The Pico's Wi-Fi: the home network, the setup network, and discovery by the app.

This file belongs to the shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

The home network lives in wifi.json (written by the setup, never by OTA). Without it, secrets.py's WIFI_SSID and
WIFI_PASSWORD apply, for Picos installed before this version.

With no saved network, or unable to connect for OPEN_SETUP_AFTER_S, the Pico opens the setup network
"DeviceLink-<PREFIX>-XXXX" (WPA2, key SETUP_KEY, the same on every Pico; the app knows it) and keeps trying the saved
network. The app also recognizes the legacy "AmpLink-" prefix for devices that have not yet been updated. Whoever
joins the setup network (the app, or a browser at http://192.168.4.1/) uses the routes below. Once connected, the
setup network closes by itself after CLOSE_SETUP_AFTER_S, time for whoever set it up to read the IP.

    GET    /wifi            {"state", "detail", "ip", "ssid", "setup": {"open", "ssid"}, "health"}
                            health = {"uptime_s", "reset", "watchdog", "drops", "last_drop"}: how long since the Pico started,
                            why it last started ("power_on", "watchdog" — also machine.reset() and updates —
                            or another name), how often the home network was lost since, and the last loss
                            ({"at_uptime_s", "offline_s"}, offline_s null while still offline). For telling a
                            Wi-Fi drop from a restart when a bridge went missing. A loss shorter than the check
                            interval (retry_s, 30 s) can go unseen.
                            state and detail: the last attempt (idle, connecting, connected, or failed with the
                            reason); ip: the address on the home network now; ssid: the saved network
    GET    /wifi/networks   [{"ssid", "rssi", "secure"}, ...], strongest first
    PUT    /wifi            {"ssid": "...", "psk": "..."}: switches network (empty psk = open network).
                            Only with the setup network open. If the new one fails, back to the previous one.
    POST   /wifi/setup      opens the setup network for SETUP_WINDOW_S, without leaving the home network
    DELETE /wifi            forgets the saved network (only with the setup network open)
    GET    /                the setup page, only with the setup network open

Discovery: the app broadcasts "DEVICELINK?" on UDP port DISCOVERY_PORT and the Pico answers {"name", "model", "ip",
"api"}, plus "label" (the full name, to show) and "kind" (the type of device) when the bridge provides them
(docs/contract-v2.md, Discovery). So the app finds the Pico without a fixed IP and knows what it found.

Announcements, on the same port: a bridge tells the others that something happened to it, "DEVICELINK!" followed by
{"name", "ip", "event", "seq"} (docs/contract-v2.md, Announcements). await net.announce("playing") broadcasts one,
three times (a packet is sometimes lost); a bridge that set net.on_announce(msg, ip) hears the others', each once.

Use (with asyncio):
    net = Wifi(model="mr780", hostname="mr780", prefix="MR780",     # each bridge with its own (device.py)
               label="Magnat MR 780", kind="amplifier", api=2)
    asyncio.create_task(net.task(report))     # report(ok, info) once; never raises
    routes={"/wifi": net.handle, "/": net.page, ...}
"""

import json
import time
import network
import asyncio
import socket

import udp

SETUP_KEY = "amplink-setup"
SETUP_PREFIX = "DeviceLink-"
PROBE = b"DEVICELINK?"          # discovery: what an app broadcasts
ANNOUNCE = b"DEVICELINK!"       # an announcement: what a bridge broadcasts when something happened to it
ANNOUNCE_TIMES = 3              # as discovery's probes: the first packet is sometimes lost
ANNOUNCE_GAP_S = 0.15
WATCHDOG_MS = 8000              # the RP2350's watchdog counts at most ~8.3 s; the program feeds it every second
watching = False                # the watchdog is running (/wifi's health says so)
NET_FILE = "wifi.json"
DISCOVERY_PORT = 47800
OPEN_SETUP_AFTER_S = 120    # not connected for this long (with a saved network): open the setup network
CLOSE_SETUP_AFTER_S = 60    # after connecting
SETUP_WINDOW_S = 600        # POST /wifi/setup
CONNECT_TIMEOUT_S = 15
MAX_NETWORKS = 20

# wlan.status() < 0 = failed for good
REASONS = {-1: "connection failed", -2: "network not found", -3: "wrong password"}


def _load(path=NET_FILE):
    """The saved network: {"ssid", "psk"}, or None."""
    try:
        with open(path) as f:
            net = json.load(f)
        if net.get("ssid"):
            return net
    except (OSError, ValueError):
        pass
    try:
        import secrets
        if getattr(secrets, "WIFI_SSID", ""):
            return {"ssid": secrets.WIFI_SSID, "psk": getattr(secrets, "WIFI_PASSWORD", "")}
    except ImportError:
        pass
    return None


def validate(data):
    """The PUT /wifi body. Returns (ssid, psk) or raises ValueError with the message for the app."""
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    ssid = data.get("ssid")
    psk = data.get("psk") or ""
    if not isinstance(ssid, str) or not ssid or len(ssid.encode()) > 32:
        raise ValueError("ssid must have 1 to 32 bytes")
    if not isinstance(psk, str) or (psk and not 8 <= len(psk) <= 63):
        raise ValueError("password must have 8 to 63 characters (or be empty for an open network)")
    return ssid, psk


def reset_cause():
    """Why the Pico last started, by name; "" off the Pico."""
    try:
        import machine
        c = machine.reset_cause()
    except Exception:
        return ""
    for name in ("PWRON_RESET", "WDT_RESET", "HARD_RESET", "SOFT_RESET", "DEEPSLEEP_RESET"):
        if getattr(machine, name, None) == c:
            return {"PWRON_RESET": "power_on", "WDT_RESET": "watchdog"}.get(name, name.lower())
    return str(c)


def collapse(scan, limit=MAX_NETWORKS):
    """WLAN.scan()'s result: one entry per name, the strongest signal, strongest first.
    On rp2 the 6th field is a count, not "hidden": a hidden network just shows an empty name."""
    best = {}
    for ssid, _bssid, _channel, rssi, security, _count in scan:
        if not ssid:
            continue
        name = ssid.decode("utf-8", "replace") if isinstance(ssid, bytes) else ssid
        if name not in best or rssi > best[name]["rssi"]:
            best[name] = {"ssid": name, "rssi": rssi, "secure": security != 0}
    return sorted(best.values(), key=lambda n: -n["rssi"])[:limit]


def announcement(name, ip, event, seq):
    """An announcement's packet."""
    return ANNOUNCE + json.dumps({"name": name, "ip": ip, "event": event, "seq": seq}).encode()


def heard(data):
    """The announcement in a packet, {"name", "ip", "event", "seq"}, or None when the packet is not one."""
    if not data.startswith(ANNOUNCE):
        return None
    try:
        msg = json.loads(data[len(ANNOUNCE):].decode())
    except (ValueError, UnicodeError):
        return None
    if not isinstance(msg, dict) or not isinstance(msg.get("name"), str) or not isinstance(msg.get("event"), str):
        return None
    return msg


def broadcast_of(ip, mask):
    """The network's broadcast address: 192.168.178.255 for 192.168.178.116 / 255.255.255.0."""
    try:
        a = [int(x) for x in ip.split(".")]
        m = [int(x) for x in mask.split(".")]
        return ".".join(str(a[i] | (~m[i] & 255)) for i in range(4))
    except (ValueError, IndexError):
        return "255.255.255.255"


def on_usb():
    """Whether the Pico is powered by USB (on the bench, with mpremote): its VBUS sense, on the Wi-Fi chip's GPIO 2.
    Inside a device the Pico is powered on VSYS and this reads low."""
    try:
        import machine
        return bool(machine.Pin("WL_GPIO2", machine.Pin.IN).value())
    except Exception:
        return False


STALL_S = 4                     # the loop not turning for this long is written down
GRACE_S = 25                    # and for this long it is waited for: a write can sit 10 s in lwIP (web.py)
STALL_FILE = "stall.txt"
CRASH_FILE = "crash.txt"        # main.py's: the traceback of a program that ended
beat = 0                        # counted by the loop, each second
_stall = [0, 0, None, None]     # the beat last seen, for how many seconds, the timer and the watchdog


def _slow_writes():
    """The writes that got stuck in the network code since the Pico started, and the last of them (web.py)."""
    try:
        import web
        return {"count": web.slow_writes, "last": web.last_slow}
    except Exception:
        return None


def note(file):
    """What a note left on the flash says ("" when there is none): the last stall or crash, for /wifi's health."""
    try:
        with open(file) as f:
            return f.read(400)
    except Exception:
        return ""


def _look(_timer):
    """Each second, from a timer: feeds the watchdog while the loop turns, and for GRACE_S after it stops; when it
    has not turned for STALL_S, writes down which task holds it. It runs between two instructions of whatever Python
    is running and while the firmware waits politely (a write stuck in lwIP), so those get GRACE_S; it never runs
    when the firmware itself is dead, and then the watchdog restarts the Pico in WATCHDOG_MS with nothing written."""
    if beat != _stall[0]:
        _stall[0], _stall[1] = beat, 0
    else:
        _stall[1] += 1
    if _stall[1] < GRACE_S and _stall[3] is not None:
        _stall[3].feed()
    if _stall[1] != STALL_S:
        return
    try:
        task = asyncio.core.cur_task
        what = repr(getattr(task, "coro", task))
    except Exception as e:
        what = repr(e)
    try:
        with open(STALL_FILE, "w") as f:
            f.write("%s at uptime %d s" % (what, time.ticks_ms() // 1000))
    except Exception:
        pass


async def watchdog():
    """Restarts the Pico when the program stops running: a hardware watchdog, fed every second from the same loop
    that serves everything else. Added 2026-12-14, after the MR 780's bridge hung with its Wi-Fi chip still answering
    pings and had to be unplugged: nothing else restarts a program that hangs once its update is confirmed (main.py
    only restarts one that ends). A watchdog can't be stopped once started, and would restart the Pico under
    mpremote's hands, so on USB power it is left off."""
    try:
        import machine
        if on_usb():
            return
        dog = machine.WDT(timeout=WATCHDOG_MS)
    except Exception as e:
        print("watchdog:", repr(e))
        return
    global watching, beat
    watching = True
    try:
        _stall[2] = machine.Timer(period=1000, mode=machine.Timer.PERIODIC, callback=_look)
        _stall[3] = dog                 # from here the timer feeds it (_look)
    except Exception as e:
        print("watchdog: timer", repr(e))
    while True:
        if _stall[3] is None:
            dog.feed()
        beat += 1
        await asyncio.sleep(1)


class Wifi:
    def __init__(self, model, hostname, prefix, net_file=NET_FILE, retry_s=30, quick_tries=3, label="", kind="",
                 api=2):
        self.model = model
        self.label = label              # "Magnat MR 780": for discovery only
        self.kind = kind                # "amplifier", "cd_player"
        self.api = api                  # contract version, in the discovery answer
        self.hostname = hostname
        self.prefix = prefix
        self.net_file = net_file
        self.retry_s = retry_s
        self.quick_tries = quick_tries
        self.sta = None
        self.ap = None
        self.name = prefix              # "MR780-D85E" once the chip is up: the name in discovery
        self.setup_ssid = SETUP_PREFIX + prefix
        self.status = {"state": "idle", "detail": "", "ip": ""}
        self.pending = None             # (ssid, psk) from PUT /wifi, carried out by task()
        self.close_setup_at = None      # time.time() when the setup network closes
        self.offline_since = None
        # health (GET /wifi): a few numbers, counted in _supervise; ticks, since time.time() jumps if a bridge sets
        # the clock (ntptime). _supervise runs at least every retry_s, well inside ticks_diff's range.
        self.reset = reset_cause()
        self.up_ms = 0
        self._tick = time.ticks_ms()
        self._online = False
        self.drops = 0
        self.last_drop = None           # {"at_uptime_s", "offline_s"}
        self.on_announce = None         # on_announce(msg, ip): another bridge's announcement, each once
        self._sock = None               # the discovery socket, once open: announcements go out from it
        self._seq = 0
        self._last_seq = {}             # name -> the last seq heard from it: the repeats are dropped

    # --- the saved network ---

    def saved(self):
        return _load(self.net_file)

    def _save(self, ssid, psk):
        with open(self.net_file, "w") as f:
            json.dump({"ssid": ssid, "psk": psk}, f)

    def _forget(self):
        import os
        try:
            os.remove(self.net_file)
        except OSError:
            pass

    # --- the setup network ---

    def setup_open(self):
        return self.ap is not None and self.ap.active()

    def open_setup(self, window_s=None):
        """Opens the setup network. window_s: it closes by itself after that, even when connected (POST /wifi/setup)."""
        if not self.setup_open():
            self.ap.config(ssid=self.setup_ssid, key=SETUP_KEY)
            self.ap.active(True)
            print("Wi-Fi setup network open: %s, http://%s/" % (self.setup_ssid, self.ap.ifconfig()[0]))
        self.close_setup_at = time.time() + window_s if window_s else None

    def close_setup(self):
        self.close_setup_at = None
        if self.setup_open():
            self.ap.active(False)
            print("Wi-Fi setup network closed")

    # --- connecting ---

    async def _connect(self, ssid, psk, first=False):
        """One attempt. Returns (True, ip) or (False, reason) and updates the status."""
        self.status = {"state": "connecting", "detail": ssid, "ip": ""}
        if not first:
            # Only after the first: with the chip just up, a disconnect() before connect() makes the first attempt
            # fail (status -1).
            self.sta.disconnect()
        if psk:
            self.sta.connect(ssid, psk)
        else:
            self.sta.connect(ssid)
        t0 = time.time()
        while not self.sta.isconnected() and self.sta.status() >= 0 and time.time() - t0 < CONNECT_TIMEOUT_S:
            await asyncio.sleep(0.25)
        if self.sta.isconnected():
            ip = self.sta.ifconfig()[0]
            self.status = {"state": "connected", "detail": ssid, "ip": ip}
            print("Wi-Fi ok: %s, http://%s/device  (or http://%s.local/device)" % (ssid, ip, self.hostname))
            return True, ip
        reason = REASONS.get(self.sta.status(), "timeout")
        self.status = {"state": "failed", "detail": reason, "ip": ""}
        print("Wi-Fi %s: %s" % (ssid, reason))
        return False, reason

    async def _configure(self, ssid, psk):
        """PUT /wifi: tries the new network; if it fails, back to the previous one, and the setup network stays open."""
        previous = self.saved()
        ok, reason = await self._connect(ssid, psk)
        if not ok and reason == REASONS[-1]:
            # "connection failed" (status -1) is sometimes only the first attempt: seen with a phone hotspot on
            # 2026-11-08, as at a chip reset. A wrong password or a missing network don't improve by retrying.
            ok, reason = await self._connect(ssid, psk)
        if ok:
            self._save(ssid, psk)
            self.close_setup_at = time.time() + CLOSE_SETUP_AFTER_S
            return
        failed = self.status
        if previous:
            await self._connect(previous["ssid"], previous["psk"])
        self.status = failed            # whoever set it up needs to see why the new network failed

    async def _wait(self, seconds):
        """Waits, but wakes at once if a PUT /wifi arrives."""
        end = time.time() + seconds
        while self.pending is None and time.time() < end:
            await asyncio.sleep(0.25)

    async def task(self, on_first_result=None):
        """Connects and keeps the Wi-Fi up, in the background. Never raises: without Wi-Fi the rest of the program
        carries on. on_first_result(ok, info) is called once: on connecting, or when the quick attempts run out
        (info = the IP or the reason)."""
        tries = 0
        reported = False
        while True:
            result = None
            try:
                if self.sta is None:
                    network.hostname(self.hostname)
                    self.sta = network.WLAN(network.STA_IF)
                    self.sta.active(True)
                    self.sta.config(pm=0xA11140)    # no power saving: answers faster
                    self.ap = network.WLAN(network.AP_IF)
                    self.ap.active(False)           # may have been left open from before a soft reset
                    mac = self.sta.config("mac")
                    self.name = "%s-%02X%02X" % (self.prefix, mac[-2], mac[-1])
                    self.setup_ssid = SETUP_PREFIX + self.name
                    asyncio.create_task(self._discovery())
                    asyncio.create_task(watchdog())
                if self.pending:
                    ssid, psk = self.pending
                    self.pending = None
                    await self._configure(ssid, psk)
                    tries = 0
                    if self.sta.isconnected():
                        result = (True, self.status["ip"])
                elif not self.sta.isconnected():
                    net = self.saved()
                    if net is None:
                        self.status = {"state": "idle", "detail": "no network saved", "ip": ""}
                        result = (False, "no network saved")
                    else:
                        tries += 1
                        result = await self._connect(net["ssid"], net["psk"], first=tries == 1)
                elif not reported:
                    # Already connected (program restarted by mpremote, without resetting the Wi-Fi chip).
                    result = (True, self.sta.ifconfig()[0])
                    self.status = {"state": "connected", "detail": "", "ip": result[1]}
                self._supervise()
            except Exception as e:      # Wi-Fi chip trouble etc.
                print("Wi-Fi error:", e)
                result = (False, str(e))
            if self.sta is not None and self.sta.isconnected():
                tries = 0               # if it drops later, start again with quick attempts
            if result and not reported and (result[0] or tries >= self.quick_tries or tries == 0):
                reported = True
                if on_first_result:
                    on_first_result(*result)
            await self._wait(2 if 0 < tries < self.quick_tries else self.retry_s)

    def _supervise(self):
        """Opens the setup network when Wi-Fi is missing, and closes it when no longer needed."""
        now = time.time()
        t = time.ticks_ms()
        self.up_ms += time.ticks_diff(t, self._tick)
        self._tick = t
        online = self.sta.isconnected()
        if online != self._online:
            up_s = self.up_ms // 1000
            if self._online:
                self.drops += 1
                self.last_drop = {"at_uptime_s": up_s, "offline_s": None}
            elif self.last_drop is not None:
                self.last_drop["offline_s"] = up_s - self.last_drop["at_uptime_s"]
            self._online = online
        if online:
            self.offline_since = None
            if self.setup_open() and self.close_setup_at is None:
                self.close_setup_at = now + CLOSE_SETUP_AFTER_S   # came back by itself (router restarted)
        else:
            if self.offline_since is None:
                self.offline_since = now
            if not self.setup_open() and (self.saved() is None or now - self.offline_since >= OPEN_SETUP_AFTER_S):
                self.open_setup()
            self.close_setup_at = None   # without Wi-Fi, the setup network stays open
        if self.close_setup_at is not None and now >= self.close_setup_at:
            self.close_setup()

    # --- HTTP ---

    def describe(self):
        """state and detail: the last attempt. ip: the address on the home network now (after a failed switch, the
        previous network's, which the Pico went back to)."""
        net = self.saved()
        ip = self.sta.ifconfig()[0] if self.sta is not None and self.sta.isconnected() else ""
        return {"state": self.status["state"], "detail": self.status["detail"], "ip": ip,
                "ssid": net["ssid"] if net else "",
                "setup": {"open": self.setup_open(), "ssid": self.setup_ssid},
                "health": {"uptime_s": self.up_ms // 1000, "reset": self.reset, "watchdog": watching, "drops": self.drops,
                           "last_drop": self.last_drop, "slow_writes": _slow_writes(), "last_stall": note(STALL_FILE),
                           "last_crash": note(CRASH_FILE)}}

    async def handle(self, req, writer):
        """Routes /wifi (see web.Publisher)."""
        from web import reply_json, not_found, discard, MAX_BODY
        path, method = req.path.rstrip("/"), req.method
        # The body is always read before answering: closing the connection with unread bytes makes lwIP send a
        # reset, and the client loses the answer (seen with PUT's 403). A body too big for the Pico is dropped unread.
        if req.length > MAX_BODY:
            await discard(req)
            return await reply_json(writer, {"error": "request too large"}, "400 Bad Request")
        body = await req.reader.readexactly(req.length) if req.length else b""
        if path == "/wifi" and method == "GET":
            return await reply_json(writer, self.describe())
        if path == "/wifi/networks" and method == "GET":
            return await reply_json(writer, collapse(self.sta.scan()) if self.sta else [])
        if path == "/wifi/setup" and method == "POST":
            self.open_setup(SETUP_WINDOW_S)
            return await reply_json(writer, self.describe())
        if path == "/wifi" and method in ("PUT", "DELETE"):
            if not self.setup_open():
                return await reply_json(writer, {"error": "open the setup network first: POST /wifi/setup"},
                                        "403 Forbidden")
            if method == "DELETE":
                self._forget()
                return await reply_json(writer, self.describe())
            try:
                self.pending = validate(json.loads(body))
            except ValueError as e:
                return await reply_json(writer, {"error": str(e)}, "400 Bad Request")
            return await reply_json(writer, {"state": "connecting", "detail": self.pending[0], "ip": ""},
                                    "202 Accepted")
        return await not_found(writer)

    async def page(self, req, writer):
        """GET /: the setup page, only with the setup network open (the Pico has no web page otherwise)."""
        from web import reply, not_found
        if req.path != "/" or not self.setup_open():
            return await not_found(writer)
        await reply(writer, "200 OK", "text/html; charset=utf-8", PAGE.replace("NAME", self.setup_ssid).encode())

    # --- discovery ---

    def answer(self):
        if self.sta is not None and self.sta.isconnected():
            ip = self.sta.ifconfig()[0]
        else:
            ip = self.ap.ifconfig()[0] if self.setup_open() else ""
        answer = {"name": self.name, "model": self.model, "ip": ip, "api": self.api}
        if self.label:
            answer["label"] = self.label
        if self.kind:
            answer["kind"] = self.kind
        return json.dumps(answer)

    async def announce(self, event):
        """Tells the other bridges on the Wi-Fi that `event` happened here ("playing"). Nothing when offline."""
        if self._sock is None or self.sta is None or not self.sta.isconnected():
            return
        ip, mask = self.sta.ifconfig()[:2]
        self._seq = time.ticks_ms()     # not a count: a bridge that restarted must not repeat its last numbers
        packet = announcement(self.name, ip, event, self._seq)
        to = (broadcast_of(ip, mask), DISCOVERY_PORT)
        for _ in range(ANNOUNCE_TIMES):
            try:
                self._sock.sendto(packet, to)
            except OSError:
                pass
            await asyncio.sleep(ANNOUNCE_GAP_S)

    def _heard(self, data, ip):
        """One packet that is not a probe: another bridge's announcement goes to on_announce, once."""
        msg = heard(data)
        if msg is None or msg["name"] == self.name or self.on_announce is None:
            return
        if self._last_seq.get(msg["name"]) == msg.get("seq"):
            return
        if len(self._last_seq) >= 16:   # a bound: a home has a handful of bridges
            self._last_seq.clear()
        self._last_seq[msg["name"]] = msg.get("seq")
        self.on_announce(msg, ip)

    async def _discovery(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except Exception:
            pass                        # a port without the option sends broadcasts anyway
        sock.bind(("0.0.0.0", DISCOVERY_PORT))
        sock.setblocking(False)
        self._sock = sock
        poll = udp.poller(sock)
        while True:
            try:
                while udp.ready(poll):
                    data, addr = sock.recvfrom(256)
                    if data.strip() == PROBE:
                        sock.sendto(self.answer().encode(), addr)
                    else:
                        self._heard(data, addr[0])
            except OSError:
                pass                    # empty queue (without poll) or Wi-Fi dropped midway
            except Exception as e:      # a listener's own error must not stop discovery
                print("announce:", repr(e))
            await asyncio.sleep(0.1)


PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>NAME</title>
<style>body{font:18px sans-serif;margin:16px;max-width:480px}button,input,select{font-size:18px;width:100%;
margin:6px 0;padding:8px;box-sizing:border-box}pre{background:#eee;padding:8px;white-space:pre-wrap}</style></head>
<body><h2>NAME</h2><p>Wi-Fi setup</p>
<button onclick="scan()">Find networks</button><select id="ssid"></select>
<input id="psk" type="password" placeholder="Password (empty for an open network)">
<button onclick="go()">Connect</button><pre id="out"></pre>
<script>
const $=id=>document.getElementById(id),out=$('out');
async function scan(){out.textContent='searching...';
 const r=await (await fetch('/wifi/networks')).json();
 $('ssid').innerHTML=r.map(n=>`<option>${n.ssid.replace(/</g,'&lt;')}</option>`).join('');
 out.textContent=r.length+' networks';}
async function go(){
 const r=await fetch('/wifi',{method:'PUT',body:JSON.stringify({ssid:$('ssid').value,psk:$('psk').value})});
 out.textContent=await r.text(); if(!r.ok)return;
 for(let i=0;i<40;i++){await new Promise(r=>setTimeout(r,1000));
  try{const s=await (await fetch('/wifi')).json();
   out.textContent=s.state+(s.detail?': '+s.detail:'')+(s.ip?'\\nIP: '+s.ip:'');
   if(s.state=='connected'||s.state=='failed')return;}catch(e){out.textContent='no answer: '+e;}}}
</script></body></html>"""
