"""The Pico's Wi-Fi: the home network, the setup network, and discovery by the app.
Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

The home network lives in wifi.json (written by the setup, never by OTA); without it, secrets.py's applies. With no
saved network, or unable to connect for OPEN_SETUP_AFTER_S, the Pico opens the setup network
"DeviceLink-<PREFIX>-XXXX" (WPA2, key SETUP_KEY) and keeps trying; connected, it closes after CLOSE_SETUP_AFTER_S.

    GET    /wifi            {"state", "detail", "ip", "ssid", "setup": {"open", "ssid"}, "health"}; health: uptime_s,
                            reset, watchdog, drops, last_drop, slow_writes, backlog, lwip, last_stall, last_crash,
                            memory: {free, piece} in bytes (room.py)
    GET    /wifi/networks   [{"ssid", "rssi", "secure"}, ...], strongest first
    PUT    /wifi            {"ssid": "...", "psk": "..."}: switches network (empty psk = open network).
                            Only with the setup network open. If the new one fails, back to the previous one.
    POST   /wifi/setup      opens the setup network for SETUP_WINDOW_S, without leaving the home network
    DELETE /wifi            forgets the saved network (only with the setup network open)
    GET    /wifi/radio      {"txpower", "full", "rssi", "ping_s", "trial": {"left_s"} or null,
                            "quiet": {"dbm", "on", "drops"} or null (see QUIET_RSSI)}
    POST   /wifi/radio      ?txpower=<dBm>&ping_s=<1 to 4>&minutes=<1 to 60>: a radio trial (see RADIO_MINUTES);
                            ?end=1 ends it
    GET    /                the setup page, only with the setup network open

Discovery and announcements, on UDP port DISCOVERY_PORT (docs/contract-v2.md): the app broadcasts "DEVICELINK?" and
the Pico answers who it is; net.announce("playing") broadcasts "DEVICELINK!" + JSON three times, and
net.on_announce(msg, ip) hears the other bridges', each once.

    net = Wifi(model="mr780", hostname="mr780", prefix="MR780", label="Magnat MR 780", kind="amplifier", api=2)
    asyncio.create_task(net.task(report))     # report(ok, info) once; never raises
"""

import json
import time
import network
import asyncio
import socket

import room
import udp
from flash import at, tell_main

try:                                    # for _look, the timer: it may not import anything (see _look)
    from machine import mem32
except ImportError:                     # on the computer (tests)
    mem32 = None

SETUP_KEY = "amplink-setup"
SETUP_PREFIX = "DeviceLink-"
PROBE = b"DEVICELINK?"          # discovery: what an app broadcasts
ANNOUNCE = b"DEVICELINK!"       # an announcement: what a bridge broadcasts when something happened to it
ANNOUNCE_TIMES = 3              # as discovery's probes: the first packet is sometimes lost
ANNOUNCE_GAP_S = 0.15
WATCHDOG_MS = 8000              # the RP2350's watchdog counts at most ~8.3 s; the program feeds it every second
watching = False                # the watchdog is running (/wifi's health says so)
NET_FILE = "wifi.json"
HEALTH_FILE = "health.json"     # main.py counts the boots that never got healthy there; cleared here (the same name)
HEALTHY_CONNECTED_MS = 60_000   # healthy: on the home network this long,
HEALTHY_UPTIME_MS = 600_000     # or running this long (the router may be off: no fault of the program's)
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
        with open(at(path)) as f:
            net = json.load(f)
        # Only an object with a name: anything else the flash may hold ([], null, a number) is a missing file, and
        # raised here it stopped the bridge from ever joining a network or opening its setup network.
        if isinstance(net, dict) and isinstance(net.get("ssid"), str) and net["ssid"]:
            psk = net.get("psk")
            return {"ssid": net["ssid"], "psk": psk if isinstance(psk, str) else ""}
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


# A radio trial (POST /wifi/radio): weaker and fewer transmissions for a while, to find how quiet a bridge must be
# inside a device whose sound picks its radio up (the KX-393 in play, 2026-12-21). Nothing of it is saved: it ends
# after its minutes, as soon as the home network is lost, and with any restart.
RADIO_MIN_DBM = 1
RADIO_FULL_DBM = 31             # asked of the chip when the power it reported at the start makes no sense
RADIO_MINUTES = 10
RADIO_MAX_MINUTES = 60

# A quiet bridge (Wifi(quiet_dbm=4)): it transmits at that power while it hears the router well, and at full power
# otherwise: while connecting, with a weak signal, and for good once the quiet power itself seems to lose the network.
QUIET_RSSI = -70                # dBm: the router heard at least this well, and the quiet power reaches it
QUIET_SLACK = 6                 # once quiet, it stays so down to QUIET_RSSI - QUIET_SLACK
QUIET_SOON_S = 600              # the network lost this soon after going quiet counts against the quiet power
QUIET_DROPS = 3                 # that many in a row: full power until the next start

# A bridge on a weak supply (the SL-3's 5 V): Wifi(max_dbm=4, delay_s=3, pm=PM_SAVE). The chip starts delay_s after the
# program, and never transmits above max_dbm: not while connecting, not with a weak signal, not in a trial. The price:
# out of that power's reach the bridge is off the network. main.py's rescue holds to the same, from RADIO_FILE.
PM_OFF = 0xA11140               # no power saving: answers faster
PM_SAVE = 0xA11142              # the chip dozes between beacons after 200 ms idle (MicroPython's PM_PERFORMANCE)
RADIO_FILE = "radio.json"       # {"max_dbm", "pm", "delay_s"}, for main.py (the same name); updates leave it alone


def _whole(query, key, low, high):
    """query[key] as a whole number from low to high; None when not asked for."""
    text = query.get(key)
    if text is None or text == "":
        return None
    try:
        n = int(text)
    except ValueError:
        n = None
    if n is None or not low <= n <= high:
        raise ValueError("%s must be a whole number from %d to %d" % (key, low, high))
    return n


def radio_request(query, full_dbm, ping_max_s):
    """POST /wifi/radio's query as (txpower, ping_s, minutes), the first two None when not asked for. Raises
    ValueError with the message for whoever asked."""
    txpower = _whole(query, "txpower", RADIO_MIN_DBM, full_dbm)
    ping_s = _whole(query, "ping_s", 1, ping_max_s)
    minutes = _whole(query, "minutes", 1, RADIO_MAX_MINUTES)
    if txpower is None and ping_s is None:
        raise ValueError("give txpower, ping_s or both (or end=1)")
    return txpower, ping_s, RADIO_MINUTES if minutes is None else minutes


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
    """WLAN.scan()'s result: one entry per name, strongest first. A hidden network shows an empty name."""
    best = {}
    for ssid, _bssid, _channel, rssi, security, _count in scan:
        if not ssid:
            continue
        name = ssid.decode("utf-8", "replace") if isinstance(ssid, bytes) else ssid
        if name not in best or rssi > best[name]["rssi"]:
            best[name] = {"ssid": name, "rssi": rssi, "secure": security != 0}
    return sorted(best.values(), key=lambda n: -n["rssi"])[:limit]


def announcement(name, ip, event, seq):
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
    """Whether the Pico is powered by USB (the bench): its VBUS sense, on the Wi-Fi chip's GPIO 2."""
    try:
        import machine
        return bool(machine.Pin("WL_GPIO2", machine.Pin.IN).value())
    except Exception:
        return False


STALL_S = 4                     # the loop not turning for this long is written down
GRACE_S = 25                    # and for this long it is waited for: a write can sit 10 s in lwIP (web.py)
STALL_FILE = "stall.txt"
CRASH_FILE = "crash.txt"        # main.py's: the traceback of a program that ended
SCRATCH = 0x400D800C            # the RP2350 watchdog's scratch registers 0-3: 16 bytes that outlive its reset
SCRATCH_MARK = 0x5354           # "a stall is noted here"
tell_main("healthy", False)      # main.py's boot timer asks this, not the flash; True in _note_health()
beat = 0                        # counted by the loop, each second
_stall = [0, 0, None, None]     # the beat last seen, for how many seconds, the timer and the watchdog


def _slow_writes():
    """The writes that got stuck in the network code since the Pico started, and the last of them (web.py)."""
    try:
        import web
        return {"count": web.slow_writes, "last": web.last_slow}
    except Exception:
        return None


def _backlog():
    """What the connections hold unconfirmed (backlog.py)."""
    try:
        import backlog
        return backlog.health()
    except Exception:
        return None


def _lwip():
    """lwIP's memory, where MicroPython was built with the counter (firmware-base/micropython): heap, connections
    and packets, each [size, used, most used, failures]."""
    try:
        import lwipstat
        return lwipstat.read()
    except Exception:
        return None


def note(file):
    """What a note left on the flash says ("" when there is none): the last stall or crash, for /wifi's health."""
    try:
        with open(at(file)) as f:
            return f.read(400)
    except Exception:
        return ""


def pack_stall(what, uptime_s):
    """A stall as the four words of SCRATCH: the mark, the uptime and the first 10 letters of the task's name."""
    parts = what.split("'")             # "<generator object '_client' at 20047250>"
    name = (parts[1] if len(parts) > 2 else what).encode()[:10]
    raw = name + bytes(10 - len(name))
    words = [SCRATCH_MARK << 16 | raw[0] << 8 | raw[1], uptime_s & 0xFFFFFFFF]
    for i in (2, 6):
        words.append(raw[i] << 24 | raw[i + 1] << 16 | raw[i + 2] << 8 | raw[i + 3])
    return words


def unpack_stall(words):
    """The note for STALL_FILE, or None when the words hold no stall."""
    if words[0] >> 16 != SCRATCH_MARK:
        return None
    raw = bytes([words[0] >> 8 & 255, words[0] & 255]
                + [w >> shift & 255 for w in words[2:4] for shift in (24, 16, 8, 0)])
    name = "".join(chr(b) for b in raw if 32 <= b < 127)
    return "%s at uptime %d s" % (name, words[1])


def _keep_stall():
    """Writes to STALL_FILE the stall that _look left in SCRATCH. Only from the loop, never from a timer."""
    try:
        text = unpack_stall([mem32[SCRATCH + 4 * i] & 0xFFFFFFFF for i in range(4)])
        if text is None:
            return
        mem32[SCRATCH] = 0              # first: a flash that hangs here must not hang every start
        with open(at(STALL_FILE), "w") as f:
            f.write(text)
    except Exception as e:
        print("watchdog: stall note", repr(e))


def _look(_timer):
    """Each second, from a timer: feeds the watchdog while the loop turns and for GRACE_S after it stops (a write
    stuck in lwIP), and at STALL_S notes which task holds it. It never runs when the firmware itself is dead:
    the watchdog then restarts the Pico in WATCHDOG_MS.

    It must not touch the flash: MicroPython runs timer callbacks in the middle of a file operation too, and littlefs
    can't be entered twice. Simulated on the computer, a note written from here during an update damages the files,
    so the note goes to SCRATCH and the loop writes it out, once it turns again or after the restart.

    An import statement touches the flash too: MicroPython looks for machine.py and machine.mpy there every time
    `from machine import mem32` runs, and that alone puts "machine.mpy" where the file operation it interrupted
    keeps its path (flash.py). Until 2026-12-22 that statement was here, and ran 4 s into every stall: an update
    being applied is one (ota._apply() holds the loop while it copies the files). So mem32 is the module's, bound at
    the top, and tools/test_timers.py refuses any import, open() or os call in what a timer runs."""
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
        for i, word in enumerate(pack_stall(what, time.ticks_ms() // 1000)):
            mem32[SCRATCH + 4 * i] = word
    except Exception:
        pass


async def watchdog():
    """Restarts the Pico when the program stops running: a hardware watchdog, fed every second from the loop that
    serves everything else. It can't be stopped once started, so on USB power (mpremote) it is left off."""
    _keep_stall()                       # the one the last run ended with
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
        _keep_stall()                   # one the loop came back from
        await asyncio.sleep(1)


class Wifi:
    def __init__(self, model, hostname, prefix, net_file=NET_FILE, retry_s=30, quick_tries=3, label="", kind="",
                 api=2, quiet_dbm=None, max_dbm=None, delay_s=0, pm=PM_OFF, radio_file=RADIO_FILE):
        self.max_dbm = max_dbm          # never above this transmit power; None: no limit
        self.delay_s = delay_s          # the Wi-Fi chip starts this long after the program
        self.pm = pm
        self.radio_file = radio_file
        self.quiet_dbm = quiet_dbm      # the transmit power of a bridge whose device hears its radio; None: full
        self.quiet = False              # the quiet power is in force
        self.quiet_drops = 0            # times in a row the network was lost soon after going quiet
        self._quiet_at = 0              # up_ms when it went quiet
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
        self._watched = False           # the watchdog's task is started (task())
        self.name = prefix              # "MR780-D85E" once the chip is up: the name in discovery
        self.setup_ssid = SETUP_PREFIX + prefix
        self.status = {"state": "idle", "detail": "", "ip": ""}
        self.pending = None             # (ssid, psk) from PUT /wifi, carried out by task()
        self.close_setup_at = None      # time.time() when the setup network closes
        self.offline_since = None
        # health (GET /wifi), counted in _supervise; in ticks, since time.time() jumps if a bridge sets the clock.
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
        self.full_dbm = RADIO_FULL_DBM  # the chip's transmit power as it started (task() reads it)
        self._radio = None              # a radio trial, while one runs: {"start", "for_ms"}
        self._radio_watched = False
        self.healthy = False            # main.py's boot count cleared (health.json)
        self._connected_at = None

    def saved(self):
        return _load(self.net_file)

    def _save(self, ssid, psk):
        with open(at(self.net_file), "w") as f:
            json.dump({"ssid": ssid, "psk": psk}, f)

    def _forget(self):
        import os
        try:
            os.remove(at(self.net_file))
        except OSError:
            pass

    def setup_open(self):
        return self.ap is not None and self.ap.active()

    def open_setup(self, window_s=None):
        """Opens the setup network. window_s: it closes by itself after that, even when connected (POST /wifi/setup)."""
        if not self.setup_open():
            self.ap.config(ssid=self.setup_ssid, key=SETUP_KEY)
            self.ap.active(True)
            self._limit()               # one radio for both networks
            print("Wi-Fi setup network open: %s, http://%s/" % (self.setup_ssid, self.ap.ifconfig()[0]))
        self.close_setup_at = time.time() + window_s if window_s else None

    def close_setup(self):
        self.close_setup_at = None
        if self.setup_open():
            self.ap.active(False)
            print("Wi-Fi setup network closed")

    async def _connect(self, ssid, psk, first=False):
        """One attempt. Returns (True, ip) or (False, reason) and updates the status."""
        self.status = {"state": "connecting", "detail": ssid, "ip": ""}
        if not first:
            # Only after the first: with the chip just up, a disconnect() before connect() makes the attempt fail.
            self.sta.disconnect()
        self._limit()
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
            # "connection failed" (status -1) is sometimes only the first attempt: worth one retry.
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
        """Connects and keeps the Wi-Fi up, in the background; never raises. on_first_result(ok, info) is called
        once: on connecting, or when the quick attempts run out (info = the IP or the reason)."""
        room.running()
        tries = 0
        reported = False
        self._keep_limits()
        if self.delay_s:
            await asyncio.sleep(self.delay_s)
        while True:
            result = None
            try:
                if self.sta is None:
                    if not self._watched:           # first, and once: a chip that fails to start must not leave
                        self._watched = True        # the bridge running with no watchdog
                        asyncio.create_task(watchdog())
                    try:
                        network.hostname(self.hostname)
                        self.sta = network.WLAN(network.STA_IF)
                        self.sta.active(True)
                        self.sta.config(pm=self.pm)
                        self._read_full()
                        self.ap = network.WLAN(network.AP_IF)
                        self._limit()
                        self.ap.active(False)       # may have been left open from before a soft reset
                        mac = self.sta.config("mac")
                        self.name = "%s-%02X%02X" % (self.prefix, mac[-2], mac[-1])
                        self.setup_ssid = SETUP_PREFIX + self.name
                    except Exception:
                        # The whole start-up again next round. With sta left set, a call that failed once here
                        # was never made again: no discovery, and before 2026-12-23 no watchdog either.
                        self.sta = None
                        raise
                    asyncio.create_task(self._discovery())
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
                self._note_health()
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

    def _note_health(self, path=HEALTH_FILE):
        """Clears main.py's count of boots that never got healthy, once: a minute on the home network, or 10 minutes
        running. From the loop, never from a timer (a write from a timer can damage the files)."""
        if self.healthy:
            return
        now = time.ticks_ms()
        if self.sta is not None and self.sta.isconnected():
            if self._connected_at is None:
                self._connected_at = now
        else:
            self._connected_at = None
        if ((self._connected_at is not None and time.ticks_diff(now, self._connected_at) >= HEALTHY_CONNECTED_MS)
                or now >= HEALTHY_UPTIME_MS):
            tell_main("healthy", True)  # first: a flash that takes no write must not make main.py's timer restart
            with open(at(path), "w") as f:      # a bridge that works
                json.dump({"boots": 0}, f)
            self.healthy = True
            room.measure()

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
                if self.quiet:          # lost while quiet: soon after going quiet, the quiet power is the suspect
                    soon = self.up_ms - self._quiet_at < QUIET_SOON_S * 1000
                    self.quiet_drops = self.quiet_drops + 1 if soon else 0
            elif self.last_drop is not None:
                self.last_drop["offline_s"] = up_s - self.last_drop["at_uptime_s"]
            self._online = online
        self._power(online)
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

    def _txpower(self):
        """The chip's transmit power limit now, in dBm; None when it can't say."""
        try:
            return self.sta.config("txpower")
        except Exception:
            return None

    def _read_full(self):
        """Keeps the transmit power the chip starts with as "full": what a trial's end goes back to."""
        full = self._txpower()
        if full is not None and RADIO_MIN_DBM < full <= RADIO_FULL_DBM:
            self.full_dbm = full
        if self.max_dbm is not None:
            self.full_dbm = min(self.full_dbm, self.max_dbm)

    def _limit(self):
        """Holds the chip to max_dbm, before every connection. An error here is raised, and no connection is tried:
        a bridge that needs the limit must not transmit without it."""
        if self.max_dbm is not None and self._radio is None:
            self.sta.config(txpower=self._standing())

    def _keep_limits(self):
        """Leaves the limits where main.py's rescue reads them, when they changed. From the loop, before the Wi-Fi."""
        want = {}
        if self.max_dbm is not None:
            want = {"max_dbm": self.max_dbm, "pm": self.pm, "delay_s": self.delay_s}
        try:
            with open(at(self.radio_file)) as f:
                have = json.load(f)
        except (OSError, ValueError):
            have = {}
        if have == want:
            return
        try:
            with open(at(self.radio_file), "w") as f:
                json.dump(want, f)
        except OSError as e:
            print("radio:", repr(e))

    def _rssi(self):
        """How well the router is heard, in dBm; None when the chip can't say."""
        try:
            return self.sta.status("rssi")
        except Exception:
            return None

    def _standing(self):
        """The transmit power outside a trial."""
        return self.quiet_dbm if self.quiet else self.full_dbm

    def _power(self, online):
        """A quiet bridge's transmit power, looked at on every round of task(): quiet while the router is heard
        well, full otherwise. A trial has the radio until it ends."""
        if self.quiet_dbm is None or self._radio is not None:
            return
        want = False
        if online and self.quiet_drops < QUIET_DROPS:
            rssi = self._rssi()
            want = rssi is not None and rssi >= QUIET_RSSI - (QUIET_SLACK if self.quiet else 0)
        if want == self.quiet:
            return
        self.quiet = want
        if want:
            self._quiet_at = self.up_ms
        try:
            self.sta.config(txpower=self._standing())
        except Exception as e:
            print("radio:", repr(e))

    def radio(self):
        """GET /wifi/radio: the radio now, and how long the trial still has."""
        import web
        rssi = self._rssi()
        trial = self._radio
        if trial is not None:
            left = trial["for_ms"] - time.ticks_diff(time.ticks_ms(), trial["start"])
            trial = {"left_s": max(0, left) // 1000}
        quiet = None
        if self.quiet_dbm is not None:
            quiet = {"dbm": self.quiet_dbm, "on": self.quiet, "drops": self.quiet_drops}
        return {"txpower": self._txpower(), "full": self.full_dbm, "rssi": rssi, "ping_s": web.ping_s,
                "trial": trial, "quiet": quiet}

    def start_radio(self, txpower, ping_s, minutes):
        """Starts a radio trial, or changes the one running: its minutes count from now."""
        import web
        self._radio = {"start": time.ticks_ms(), "for_ms": minutes * 60000}
        if txpower is not None:
            self.sta.config(txpower=txpower)
        if ping_s is not None:
            web.ping_s = ping_s
        if not self._radio_watched:
            self._radio_watched = True
            asyncio.create_task(self._watch_radio())

    def end_radio(self):
        """Back to the usual power (full, or a quiet bridge's own) and the usual ping. Nothing when no trial runs."""
        import web
        if self._radio is None:
            return
        self._radio = None
        web.ping_s = web.PING_S
        try:
            self.sta.config(txpower=self._standing())
        except Exception as e:
            print("radio:", repr(e))

    async def _watch_radio(self):
        """Ends the trial when its minutes are over, or at once when the home network is lost: a bridge that
        whispers too low to be heard must not stay that way."""
        try:
            while self._radio is not None:
                over = time.ticks_diff(time.ticks_ms(), self._radio["start"]) >= self._radio["for_ms"]
                if over or not self.sta.isconnected():
                    self.end_radio()
                    break
                await asyncio.sleep(1)
        finally:
            self._radio_watched = False

    def describe(self):
        """state and detail: the last attempt. ip: the address on the home network now."""
        net = self.saved()
        ip = self.sta.ifconfig()[0] if self.sta is not None and self.sta.isconnected() else ""
        return {"state": self.status["state"], "detail": self.status["detail"], "ip": ip,
                "ssid": net["ssid"] if net else "",
                "setup": {"open": self.setup_open(), "ssid": self.setup_ssid},
                "health": {"uptime_s": self.up_ms // 1000, "reset": self.reset, "watchdog": watching, "drops": self.drops,
                           "last_drop": self.last_drop, "slow_writes": _slow_writes(), "backlog": _backlog(),
                           "lwip": _lwip(), "last_stall": note(STALL_FILE),
                           "last_crash": note(CRASH_FILE), "memory": room.status()}}

    async def handle(self, req, writer):
        from web import reply_json, not_found, discard, MAX_BODY, BODY_S
        path, method = req.path.rstrip("/"), req.method
        # The body is always read before answering: unread bytes make lwIP send a reset, and the answer is lost.
        if req.length > MAX_BODY:
            await discard(req)
            return await reply_json(writer, {"error": "request too large"}, "400 Bad Request")
        body = await asyncio.wait_for(req.reader.readexactly(req.length), BODY_S) if req.length else b""
        if path == "/wifi" and method == "GET":
            return await reply_json(writer, self.describe())
        if path == "/wifi/networks" and method == "GET":
            return await reply_json(writer, collapse(self.sta.scan()) if self.sta else [])
        if path == "/wifi/radio" and method == "GET":
            return await reply_json(writer, self.radio())
        if path == "/wifi/radio" and method == "POST":
            import web
            query = req.query
            if query.get("end"):
                self.end_radio()
                return await reply_json(writer, self.radio())
            if self.sta is None or not self.sta.isconnected():
                return await reply_json(writer, {"error": "not on the home network"}, "409 Conflict")
            try:
                asked = radio_request(query, self.full_dbm, web.PING_MAX_S)
            except ValueError as e:
                return await reply_json(writer, {"error": str(e)}, "400 Bad Request")
            self.start_radio(*asked)
            return await reply_json(writer, self.radio())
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
