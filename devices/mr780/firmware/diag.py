"""The diagnosis recorder: for the first days with the interposer back in, everything the bridge can see of the amp,
with the time, kept on the Pico's flash so it survives a restart (the owner's request, 2026-12-22).

What it records (one JSON line each; "u" = ms since the Pico started, "b" = which start):
    boot     a start of the Pico: why (reset cause), the firmware version, free flash
    clock    the wall time of this start, once NTP answered (only read, the Pico's clock is never set)
    liga     line 4 (on/standby, GP5) changed          flag   line 6 (the standby flag, GP17) changed
    vol      the VOLUME knob turned (lines 13, 14 on ADC): steps, skipped steps, the levels seen
    src      the SOURCE knob turned (lines 15, 16 on GP18, GP19): the same
    mid      a knob line held between low and high for MID_MS (a bad contact or a dirty encoder shows this way)
    dip      line 18 (the standby 5 V) went under DIP_V: how low and for how long
    lcd      the display's text changed (line 2's scrolling titles left out); bright: the DIM level changed
    bus      the display's lines went silent with the amp on, and came back
    ir       the bridge itself sent a remote key (so the owner's presses can be told from the app's)
    remote   the amp's receiver heard a key that the bridge did not send: the owner's remote (heard.py)
    wifi     the Pico's Wi-Fi went down or came back
    min      once a minute: line 18 (min, mean, max), the knob lines (min, max), the temperatures, Wi-Fi signal,
             free memory, display frames, the levels of lines 4, 6, 15, 16, noise bursts on the remote's line

What it cannot see: the buttons on lines 7-12 (the board has no reader on them), the sound itself.

    GET  /diag                       the state: recording or not, files, counts, every line read now
    GET  /diag?file=0003.jsonl&offset=0   up to CHUNK bytes of a file, as text (tools/diag_pull.py)
    POST /diag?on=0 | on=1           stop or start recording (kept across restarts)
    POST /diag?clear=1               delete the files

SAFETY: reading only. Every pin is read through the object its own module made (lines 15 and 16 through
board.Gated). Nothing here drives a pin.

Flash: written every FLUSH_S, in files of FILE_BYTES, never more than MAX_BYTES in all and never leaving less than
RESERVE_BYTES free; the oldest file goes first.
"""

import json
import os
import time

from screen import scrolled
from flash import at

DIR = "diaglog"                 # NOT "diag": a folder named like a module hides diag.py from import (2026-12-22)
ON_FILE = DIR + "/off"          # present = recording stopped by the owner
FILE_BYTES = 64 * 1024
MAX_BYTES = 1536 * 1024
RESERVE_BYTES = 640 * 1024      # an update whole in new/ (about 400 KB: 41 files in blocks of 4 KB), and half as much again
FLUSH_S = 60
BUFFER_MAX = 12 * 1024          # unwritten text kept at most; above it, lines are dropped and counted
CHUNK = 4096

FAST_MS = 10                    # the knobs, lines 4 and 6, line 18
LOW_V, HIGH_V = 1.0, 2.2        # a knob line's volts: under LOW_V low, over HIGH_V high, else "mid"
MID_MS = 60
TURN_QUIET_MS = 400             # a turn is reported once its lines have been still this long
DIP_V, DIP_END_V = 4.4, 4.5     # line 18 normally reads 4.67 to 4.77 V through the board (2026-12-22)
BUS_SILENT_MS = 3000
SUMMARY_S = 60
NTP_EVERY_S = 600
NTP_PORT = 123
NTP_WAIT_MS = 2000
# By number, never by name: a name is looked up with the whole bridge stopped (_ntp). Asked after the router.
NTP_SERVERS = ("162.159.200.1", "216.239.35.0")     # time.cloudflare.com, time.google.com


def ntp_unix(data):
    """Unix seconds from an NTP answer; None when it is not one (too short, not a server's, no time in it)."""
    if len(data) < 48 or data[0] & 7 != 4:
        return None
    secs = (data[40] << 24) | (data[41] << 16) | (data[42] << 8) | data[43]
    if not secs:
        return None
    if secs < 0x80000000:               # NTP's seconds start again in 2036
        secs += 1 << 32
    return secs - 2_208_988_800


# A two-contact encoder steps through 00 01 11 10 one way and the reverse the other. (prev << 2 | now) -> step.
_STEP = {0b0001: 1, 0b0111: 1, 0b1110: 1, 0b1000: 1, 0b0010: -1, 0b1011: -1, 0b1101: -1, 0b0100: -1}


def quad(prev, now):
    """(step, skipped) for the encoder's two bits going from prev to now: step +1, -1 or 0; skipped when both bits
    changed at once (a step lost between two reads, or a bounce)."""
    if prev == now:
        return 0, False
    step = _STEP.get(prev << 2 | now)
    if step is None:
        return 0, True
    return step, False


def level(volts):
    """1, 0, or None (between the two)."""
    if volts >= HIGH_V:
        return 1
    if volts <= LOW_V:
        return 0
    return None


class Every:
    """True once each period_ms, by the clock; a late turn does not make the next one late."""

    def __init__(self, period_ms, now_ms):
        self.period, self.last = period_ms, now_ms

    def due(self, now_ms):
        behind = time.ticks_diff(now_ms, self.last)
        if behind < self.period:
            return False
        self.last = time.ticks_add(now_ms, -(behind % self.period))
        return True


class Turn:
    """One knob: its two bits, and the turn in progress until it has been still TURN_QUIET_MS."""

    def __init__(self, name):
        self.name = name
        self.bits = None
        self.reset()

    def reset(self):
        self.steps = self.skips = self.changes = 0
        self.last_ms = None
        self.seen = set()

    def feed(self, bits, now_ms):
        """bits = a << 1 | b, or None while a line is between low and high."""
        if bits is None:
            return
        if self.bits is not None and bits != self.bits:
            step, skipped = quad(self.bits, bits)
            self.steps += step
            self.skips += skipped
            self.changes += 1
            self.seen.add(bits)
            self.last_ms = now_ms
        self.bits = bits

    def done(self, now_ms):
        """The finished turn as an event, or None."""
        if self.last_ms is None or time.ticks_diff(now_ms, self.last_ms) < TURN_QUIET_MS:
            return None
        e = {"e": self.name, "steps": self.steps, "skips": self.skips, "changes": self.changes,
             "rest": self.bits, "seen": sorted(self.seen)}
        self.reset()
        return e


class Store:
    """The lines on flash: numbered files in DIR, the oldest deleted first."""

    def __init__(self, folder=DIR, file_bytes=FILE_BYTES, max_bytes=MAX_BYTES, reserve=RESERVE_BYTES):
        self.dir, self.file_bytes, self.max_bytes, self.reserve = folder, file_bytes, max_bytes, reserve
        try:
            os.mkdir(at(folder))
        except OSError:
            pass
        names = self.names()
        self.n = int(names[-1].split(".")[0]) if names else 0
        self.dropped = 0

    def names(self):
        return sorted(n for n in os.listdir(at(self.dir)) if n.endswith(".jsonl"))

    def _size(self, name):
        try:
            return os.stat(at(self.dir + "/" + name))[6]
        except OSError:
            return 0

    def files(self):
        return [[n, self._size(n)] for n in self.names()]

    def _free(self):
        try:
            s = os.statvfs(at(self.dir))
            return s[0] * s[3]
        except (OSError, AttributeError):
            return 1 << 30

    def write(self, text):
        """Appends text (whole lines). False if it could not be written."""
        if not text:
            return True
        name = "%04d.jsonl" % self.n
        if self.n == 0 or self._size(name) + len(text) > self.file_bytes:
            self.n += 1
            name = "%04d.jsonl" % self.n
        names = self.names()
        while names and (sum(self._size(n) for n in names) + len(text) > self.max_bytes
                         or self._free() - len(text) < self.reserve):
            if names[0] == name:
                break
            os.remove(at(self.dir + "/" + names.pop(0)))
        if self._free() - len(text) < self.reserve:
            self.dropped += text.count("\n")
            return False
        try:
            with open(at(self.dir + "/" + name), "a") as f:
                f.write(text)
            return True
        except OSError:
            self.dropped += text.count("\n")
            return False

    def read(self, name, offset):
        if name not in self.names():
            return None
        with open(at(self.dir + "/" + name)) as f:
            f.seek(offset)
            return f.read(CHUNK)

    def clear(self):
        for n in self.names():
            os.remove(at(self.dir + "/" + n))
        self.n = 0


class Diag:
    def __init__(self, state, net, remote=None):
        self.state, self.net = state, net
        self.store = Store()
        self.on = ON_FILE[len(DIR) + 1:] not in os.listdir(at(DIR))
        self.boot = self._boot_number()
        self.buf = []
        self.buf_len = 0
        self.lost = 0                   # lines dropped because the buffer was full
        self.counts = {}
        self.vol, self.src = Turn("vol"), Turn("src")
        self.mid_since = {}
        self.liga = self.flag = None
        self.dip = None                 # [start ms, lowest V] while line 18 is low
        self.lcd = [None, None]
        self.bright = None
        self.frames, self.frames_ms, self.silent = None, None, False
        self.wifi = None
        self.epoch_at_boot = None
        self.listener = None            # heard.Listener, set by ponte.py: its noise count goes in the summary
        self.noise = 0
        self._minute()
        if remote is not None:
            self._watch_ir(remote)

    # -- the record ---------------------------------------------------------------------------------------------

    def log(self, e):
        e["u"] = time.ticks_ms()
        self.counts[e["e"]] = self.counts.get(e["e"], 0) + 1
        if not self.on:
            return
        line = json.dumps(e) + "\n"
        if self.buf_len + len(line) > BUFFER_MAX:
            self.lost += 1
            return
        self.buf.append(line)
        self.buf_len += len(line)

    def flush(self):
        if self.buf:
            self.store.write("".join(self.buf))
            self.buf, self.buf_len = [], 0

    def _boot_number(self):
        path = DIR + "/boots"
        try:
            with open(at(path)) as f:
                n = int(f.read()) + 1
        except (OSError, ValueError):
            n = 1
        try:
            with open(at(path), "w") as f:
                f.write(str(n))
        except OSError:
            pass
        return n

    def _watch_ir(self, remote):
        sent = remote.send_command

        def send_command(command, *args):
            sent(command, *args)
            self.log({"e": "ir", "key": remote.last})
        remote.send_command = send_command

    # -- reading ------------------------------------------------------------------------------------------------

    def _knob_volts(self):
        board = self.state.board
        if not board:
            return None
        from board import line_volts
        return [line_volts(a.read_u16()) for a in board.volume]

    def _rail(self):
        board = self.state.board
        if not board:
            return None
        from board import line_volts
        return line_volts(board.rail.read_u16())

    def _source(self):
        board = self.state.board
        return board.source.read() if board else None

    def heard(self, what):
        """A code on the remote's line (heard.Listener): recorded unless the bridge sent it itself."""
        if what.get("own"):
            return
        e = {"e": "remote"}
        for k in ("key", "address", "address2", "command", "ok", "runs"):
            if k in what:
                e[k] = what[k]
        self.log(e)

    def _mid(self, name, held, now):
        """A line between low and high: reported once it has stayed there MID_MS."""
        if not held:
            self.mid_since.pop(name, None)
            return
        start = self.mid_since.get(name)
        if start is None:
            self.mid_since[name] = now
        elif start is not False and time.ticks_diff(now, start) >= MID_MS:
            self.mid_since[name] = False        # once per stay
            v = self._knob_volts()
            self.log({"e": "mid", "line": name, "v": v})

    def fast(self, now):
        """Every FAST_MS: lines 4 and 6, the two knobs, line 18."""
        power = self.state.power
        if power:
            liga, flag = power.line.value(), power.flag.value()
            if liga != self.liga:
                if self.liga is not None:
                    self.log({"e": "liga", "to": liga})
                self.liga = liga
            if flag != self.flag:
                if self.flag is not None:
                    self.log({"e": "flag", "to": flag})
                self.flag = flag
        v = self._knob_volts()
        if v is not None:
            a, b = level(v[0]), level(v[1])
            self._mid("13", a is None, now)
            self._mid("14", b is None, now)
            self.vol.feed(None if a is None or b is None else a << 1 | b, now)
            m = self.m
            m["v13"] = [min(m["v13"][0], v[0]), max(m["v13"][1], v[0])]
            m["v14"] = [min(m["v14"][0], v[1]), max(m["v14"][1], v[1])]
        s = self._source()
        if s is not None:
            self.src.feed(s[0] << 1 | s[1], now)
        for turn in (self.vol, self.src):
            e = turn.done(now)
            if e:
                self.log(e)
        rail = self._rail()
        if rail is not None:
            m = self.m
            m["rail"][0], m["rail"][2] = min(m["rail"][0], rail), max(m["rail"][2], rail)
            m["sum"] += rail
            m["n"] += 1
            if self.dip is None and rail < DIP_V:
                self.dip = [now, rail]
            elif self.dip is not None:
                self.dip[1] = min(self.dip[1], rail)
                if rail >= DIP_END_V:
                    self.log({"e": "dip", "low_v": self.dip[1], "ms": time.ticks_diff(now, self.dip[0])})
                    self.dip = None

    def texts(self):
        """Every FAST_MS: the display's two lines. A text shown for less than a second is recorded too."""
        disp = self.state.display
        if not disp:
            return
        for i, text in enumerate(disp.screen.lines):
            old = self.lcd[i]
            if text != old:
                self.lcd[i] = text
                if not (i == 1 and scrolled(old, text)):
                    self.log({"e": "lcd", "line": i + 1, "text": text})

    def slow(self, now):
        """Every second: the display's brightness, the bus, the Wi-Fi."""
        disp = self.state.display
        if disp:
            scr = disp.screen
            if scr.brightness != self.bright:
                if self.bright is not None:
                    self.log({"e": "bright", "to": scr.brightness})
                self.bright = scr.brightness
            if scr.frames != self.frames:
                if self.silent:
                    self.log({"e": "bus", "back_after_ms": time.ticks_diff(now, self.frames_ms)})
                    self.silent = False
                self.frames, self.frames_ms = scr.frames, now
            elif (self.liga and not self.silent and self.frames_ms is not None
                  and time.ticks_diff(now, self.frames_ms) > BUS_SILENT_MS):
                self.silent = True
                self.log({"e": "bus", "silent": True})
        up = self.net.sta is not None and self.net.sta.isconnected()
        if up != self.wifi:
            if self.wifi is not None:
                self.log({"e": "wifi", "up": up})
            self.wifi = up

    def _minute(self):
        self.m = {"rail": [99.0, 0, 0.0], "sum": 0.0, "n": 0, "v13": [99.0, 0.0], "v14": [99.0, 0.0]}
        self.m_frames = self.frames

    def summary(self):
        import gc
        m = self.m
        e = {"e": "min", "liga": self.liga, "flag": self.flag, "src": self.src.bits, "vol": self.vol.bits}
        if m["n"]:
            e["rail"] = [m["rail"][0], round(m["sum"] / m["n"], 2), m["rail"][2]]
            e["v13"], e["v14"] = m["v13"], m["v14"]
        board = self.state.board
        if board:
            e["amp_c"] = board.reading
        e["pico_c"] = pico_celsius()
        try:
            e["rssi"] = self.net.sta.status("rssi")
        except Exception:
            pass
        gc.collect()
        e["mem"] = gc.mem_free()
        if self.frames is not None and self.m_frames is not None:
            e["frames"] = self.frames - self.m_frames
        if self.lost:
            e["lost"] = self.lost
        if self.listener and self.listener.noise != self.noise:
            e["ir_noise"] = self.listener.noise - self.noise
            self.noise = self.listener.noise
        self.log(e)
        self._minute()

    def _ntp_hosts(self):
        """Where to ask the time, by number: the router first (many answer NTP), then NTP_SERVERS."""
        hosts = []
        try:
            gateway = self.net.sta.ifconfig()[2]
            if gateway and gateway != "0.0.0.0":
                hosts.append(gateway)
        except Exception:
            pass
        return hosts + [h for h in NTP_SERVERS if h not in hosts]

    async def _ntp(self, host):
        """Unix seconds from one NTP server, or None after NTP_WAIT_MS. No call here waits: until 2026-12-23 this was
        ntptime.time(), which looks the server's name up and waits for its answer with the whole bridge stopped: 7 to
        14 s every NTP_EVERY_S with the internet down. So no name, and the answer is polled for between sleeps."""
        import asyncio
        import socket
        import udp
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setblocking(False)
            poll = udp.poller(sock)
            sock.sendto(b"\x1b" + bytes(47), (host, NTP_PORT))
            for _ in range(NTP_WAIT_MS // 100):
                await asyncio.sleep(0.1)
                if not udp.ready(poll):
                    continue
                try:
                    data = sock.recv(64)
                except OSError:
                    continue
                return ntp_unix(data)
        except OSError:
            pass
        finally:
            if sock is not None:
                sock.close()
        return None

    async def _clock(self):
        """The wall time of this start, from NTP, without setting the Pico's clock."""
        import asyncio
        while self.epoch_at_boot is None:
            if self.wifi:
                for host in self._ntp_hosts():
                    try:
                        t = await self._ntp(host)
                    except Exception:
                        t = None
                    if t is not None:
                        self.epoch_at_boot = t - time.ticks_ms() // 1000
                        self.log({"e": "clock", "epoch_at_boot": self.epoch_at_boot})
                        return
            await asyncio.sleep(NTP_EVERY_S if self.wifi else 10)

    async def task(self):
        import asyncio
        import machine
        import ota
        try:
            version = await ota.current_version()
        except Exception:
            version = None
        self.log({"e": "boot", "b": self.boot, "cause": machine.reset_cause(), "fw": version,
                  "files": len(self.store.names()), "free": self.store._free()})
        self.flush()
        asyncio.create_task(self._clock())
        # By the clock, not by counting turns: a turn takes longer than FAST_MS, and counted seconds came out 1.1 s
        # long (the warm-up's countdown lost one number in nine, 2026-12-22).
        start = time.ticks_ms()
        slow_at, summary_at, flush_at = Every(1000, start), Every(SUMMARY_S * 1000, start), Every(FLUSH_S * 1000, start)
        while True:
            now = time.ticks_ms()
            try:
                self.fast(now)
                self.texts()
                if slow_at.due(now):
                    self.slow(now)
                if summary_at.due(now):
                    self.summary()
                if flush_at.due(now):
                    self.flush()
            except Exception as e:
                print("diag:", repr(e))
            await asyncio.sleep_ms(FAST_MS)

    # -- GET / POST /diag ---------------------------------------------------------------------------------------

    def now(self):
        """Every line the bridge can read, read now."""
        power = self.state.power
        return {"liga": power.line.value() if power else None, "flag": power.flag.value() if power else None,
                "v13_v14": self._knob_volts(), "l15_l16": self._source(), "l18_v": self._rail(),
                "lcd": list(self.lcd), "bright": self.bright, "frames": self.frames, "pico_c": pico_celsius()}

    async def handle(self, req, writer):
        from web import discard, reply, reply_json
        await discard(req)
        q = req.query
        if req.method == "POST":
            if q.get("clear") == "1":
                self.buf, self.buf_len = [], 0
                self.store.clear()
            elif q.get("on") in ("0", "1"):
                self.flush()
                self.on = q["on"] == "1"
                if self.on:
                    try:
                        os.remove(at(ON_FILE))
                    except OSError:
                        pass
                else:
                    with open(at(ON_FILE), "w") as f:
                        f.write("off")
            else:
                return await reply_json(writer, {"error": "on=0, on=1 or clear=1"}, "400 Bad Request")
        elif req.method != "GET":
            return await reply_json(writer, {"error": "GET or POST"}, "405 Method Not Allowed")
        elif "file" in q:
            self.flush()
            try:
                text = self.store.read(q["file"], int(q.get("offset", 0)))
            except (OSError, ValueError):
                text = None
            if text is None:
                return await reply_json(writer, {"error": "no such file"}, "404 Not Found")
            return await reply(writer, "200 OK", "text/plain", text.encode())
        await reply_json(writer, {"on": self.on, "boot": self.boot, "uptime_s": time.ticks_ms() // 1000,
                                  "epoch_at_boot": self.epoch_at_boot, "files": self.store.files(),
                                  "buffered": self.buf_len, "lost": self.lost, "dropped": self.store.dropped,
                                  "counts": self.counts, "now": self.now()})


def pico_celsius():
    """The RP2350's own sensor (ADC 4), roughly: it says whether the Pico itself runs warm."""
    try:
        from machine import ADC
        v = ADC(4).read_u16() * 3.3 / 65535
        return round(27 - (v - 0.706) / 0.001721, 1)
    except Exception:
        return None
