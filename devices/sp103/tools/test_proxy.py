#!/usr/bin/env python3
"""Simulates firmware/proxy.py on the computer with the amp's .lac captures.

1. Responder (busy.py): checks in the captures the PIO program's assumption that RW
   already holds the right value on E's rising edge and doesn't change until the falling edge.
2. Proxy: runs proxy.py's listen() loop with a fake sniffer, clock and display, fed with
   the words from the captures, and checks that the amp's display shows each of the
   controller's screens already with the custom names (names.rewrite).

    python3 tools/test_proxy.py
"""

import asyncio
import glob
import os
import struct
import sys
import time as real_time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

import hd44780_decode as hd   # noqa: E402
from test_sniffer import SKIP, screens_from_words, words_from_lac   # noqa: E402

NAMES = {"inputs": {"TUNER": "Rega Planar 2", "TAPE/AUX": "Yamaha KX-393", "CD": "Yamaha CD-S300",
                    "DAB": "AirPlay/BT - DAC"},
         "boot": ["", ""], "about": ["Oceano Amplifier", "SP103"]}


# --- 1. the Responder's assumption ----------------------------------------------

def check_rw(path):
    freq, pre, _, by_number, by_name = hd.load_lac(path)
    sig = hd.pick_signals(by_number, by_name)
    if "RW" not in sig:
        return None
    e, rw = sig["E"], sig["RW"]
    reads = bad = 0
    rise_rw = None
    for i in range(1, len(e)):
        if e[i] and not e[i - 1]:
            rise_rw = rw[i]
        elif e[i - 1] and not e[i] and rise_rw is not None:
            if rw[i - 1]:
                reads += 1
            if rw[i - 1] != rise_rw:
                bad += 1
    return reads, bad


# --- 2. proxy.py ------------------------------------------------------------

class Clock:
    us = 0


def fake_time():
    t = types.ModuleType("time")
    for k in dir(real_time):
        if not k.startswith("__"):
            setattr(t, k, getattr(real_time, k))
    t.ticks_us = lambda: Clock.us
    t.ticks_ms = lambda: Clock.us // 1000
    t.ticks_diff = lambda a, b: a - b
    t.ticks_add = lambda a, b: a + b
    t.sleep_us = t.sleep_ms = lambda n: None
    return t


class FakeLcd:
    """The amp's display, seen from outside: what the proxy told it to show."""
    def __init__(self, *a, **k):
        self.lines, self.cgram, self.on, self.resyncs = [" " * 16, " " * 16], bytearray(64), True, 0

    def reset(self):
        self.lines = [" " * 16, " " * 16]

    def resync(self):
        self.resyncs += 1

    def display(self, on):
        self.on = on

    def define_char(self, code, rows):
        self.cgram[8 * code:8 * code + 8] = bytes(rows)

    def write_line(self, row, text, old=None):
        assert len(text) == 16, text
        assert old is None or old == self.lines[row], (old, self.lines[row])   # the proxy knows what is there
        self.lines[row] = text


class FakeSniffer:
    words = []                          # (µs, word)

    def read(self):
        while self.words and self.words[0][0] <= Clock.us:
            yield self.words.pop(0)[1]


SOCK = dict(AF_INET=2, SOCK_DGRAM=2, SOL_SOCKET=1, SO_BROADCAST=6)     # what info.py and vu.py use of `socket`


class QuietSource:
    """info.py's UDP socket when the test doesn't use the screens: no packet ever arrives."""
    def __init__(self, *a):
        pass

    def setblocking(self, flag):
        pass

    def setsockopt(self, *a):
        pass

    def sendto(self, data, addr):
        pass

    def recvfrom(self, n):
        raise OSError(11)

    def close(self):
        pass


def load_proxy():
    stubs = {"time": fake_time(), "sniffer": types.SimpleNamespace(Sniffer=FakeSniffer),
             "busy": types.SimpleNamespace(Responder=lambda: None),
             "ir": types.SimpleNamespace(Remote=lambda: types.SimpleNamespace(handle=None)),
             "panel": types.SimpleNamespace(Panel=lambda: None),
             "lcd1602": types.SimpleNamespace(Lcd1602=FakeLcd),
             "ota": types.SimpleNamespace(in_trial=lambda: False, handle=None),
             "web": types.SimpleNamespace(Publisher=None),
             "wifi": types.SimpleNamespace(Wifi=lambda **kw: types.SimpleNamespace(name="SP103-TEST", on_announce=None),
                                           broadcast_of=lambda ip, mask: "192.168.178.255")}
    saved = {k: sys.modules.get(k) for k in stubs}
    sys.modules.update(stubs)
    run, asyncio.run = asyncio.run, lambda coro: coro.close()   # doesn't run main()
    try:
        import names
        names.load = lambda: names.validate(NAMES)
        names.save = lambda cfg: None
        sys.modules.pop("proxy", None)
        import proxy
        # The Pico always asks for the screen packets: here the source stays silent (nothing goes to the network).
        proxy.info_feed.socket = types.SimpleNamespace(socket=QuietSource, **SOCK)
    finally:
        asyncio.run = run
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k)
            else:
                sys.modules[k] = v
    return proxy


@types.coroutine
def _tick(ms):
    yield ms


def run_capture(proxy, words):
    """Runs the proxy's listen() over the words; returns the screens the display showed."""
    import names
    proxy.asyncio = types.SimpleNamespace(sleep_ms=_tick)
    proxy.powers = []                   # the "power" at each state change
    proxy.pub = types.SimpleNamespace(changed=lambda: proxy.powers.append(proxy.state.power))
    t0 = words[0][0] if words else 0
    FakeSniffer.words = [(int(t - t0) + 1000, w) for t, w in words]
    Clock.us = 0
    end = (FakeSniffer.words[-1][0] if FakeSniffer.words else 0) + 50_000
    shown, loop = [], proxy.listen()
    while Clock.us < end:
        ms = loop.send(None)
        Clock.us += ms * 1000
        cur = tuple(proxy.lcd.lines)
        if not shown or shown[-1] != cur:
            shown.append(cur)
    return shown[1:] if shown and shown[0] == (" " * 16,) * 2 else shown


BOARD = ("192.168.178.121", 7091)     # the board with sp103-vu-relay


class FakeRelay:
    """vu.py's UDP socket: the relay delivers a frame every 46 ms, from start to stop (ms)."""
    start, stop, music = 0, 0, True
    asked = []                          # where each request went

    def __init__(self, *a):
        self.next = FakeRelay.start

    def setblocking(self, flag):
        pass

    def setsockopt(self, *a):
        pass

    def sendto(self, data, addr):
        FakeRelay.asked.append(addr)

    def recvfrom(self, n):
        now = Clock.us // 1000
        if self.next > now or self.next >= FakeRelay.stop:
            raise OSError(11)
        self.next += 46
        return struct.pack("<2sBBff", b"VU", 1, 3 if FakeRelay.music else 2, 0.1, 0.05), BOARD

    def close(self):
        pass


def run_vu(proxy, words, end_ms):
    """Runs listen() with the VU on; returns [(ms, "vu" or the amp's screen)] at each change."""
    proxy.asyncio = types.SimpleNamespace(sleep_ms=_tick)
    proxy.pub = types.SimpleNamespace(changed=lambda: None)
    proxy.vu_meter.socket = types.SimpleNamespace(socket=FakeRelay, **SOCK)
    proxy.vu.configure({"on": True, "auto": False, "floor": -40, "top": 0, "layout": "bars"})
    t0 = words[0][0]
    FakeSniffer.words = [(int(t - t0) + 1_000_000, w) for t, w in words]   # the amp's screen at 1 s
    Clock.us = 0
    changes, loop = [], proxy.listen()
    while Clock.us < end_ms * 1000:
        ms = loop.send(None)
        Clock.us += ms * 1000
        lines = proxy.lcd.lines
        kind = "vu" if lines[0][0] == "L" and lines[1][0] == "R" and proxy.own == "vu" else tuple(lines)
        if not changes or changes[-1][1] != kind:
            changes.append((Clock.us // 1000, kind))
    return changes


def check_vu(path):
    """VU on the air; the amp's screen arrives at 1 s and stays 3 s; the frames stop at 6 s."""
    fails = 0
    proxy = load_proxy()
    FakeRelay.start, FakeRelay.stop, FakeRelay.music = 0, 6000, True
    changes = run_vu(proxy, words_from_lac(path), 8000)
    kinds = [k if k == "vu" else "amp" for _, k in changes if k != (" " * 16,) * 2]
    at = {"vu": [], "amp": []}
    for t, k in changes:
        if k != (" " * 16,) * 2:
            at[k if k == "vu" else "amp"].append(t)
    amp = next((k for _, k in changes if k not in ("vu", (" " * 16,) * 2)), None)

    def ok(cond, what):
        nonlocal fails
        fails += not cond
        print("%-5s %s" % ("ok" if cond else "FAIL", what))

    ok(kinds[:4] == ["vu", "amp", "vu", "amp"], "VU, amp screen, VU, amp screen: %s" % kinds)
    ok(amp == ("Volume -28.75 dB", "Rega Planar 2   "), "the amp's screen already with the name: %r" % (amp,))
    if len(changes) >= 4:
        t_amp, t_vu, t_end = at["amp"][0], at["vu"][1], at["amp"][1]
        ok(1000 <= t_amp <= 1020, "the amp's screen comes in when the controller draws (%d ms)" % t_amp)
        ok(3000 <= t_vu - t_amp <= 3060, "and stays 3 s (%d ms)" % (t_vu - t_amp))
        ok(6900 <= t_end <= 7100, "no frames for 1 s, the amp's screen comes back (%d ms)" % t_end)
    ok(bytes(proxy.lcd.cgram) == bytes(proxy.bus.lcd.cgram), "the controller's glyphs come back")

    proxy = load_proxy()
    FakeRelay.start, FakeRelay.stop, FakeRelay.music = 0, 6000, False
    changes = run_vu(proxy, words_from_lac(path), 3000)
    ok(all(k != "vu" for _, k in changes), "without music, the VU doesn't show")
    return fails


class FakeSource:
    """info.py's UDP socket: the source sends an "NP" packet every 5 s, playing Time (A4)
    from 2:41 at instant 0, like sp103-vu-relay (the times hold at send time)."""
    def __init__(self, *a):
        self.next = 0
        self.sent = []

    def setblocking(self, flag):
        pass

    def setsockopt(self, *a):
        pass

    def sendto(self, data, addr):
        self.sent.append(data)

    def recvfrom(self, n):
        now = Clock.us // 1000
        if self.next > now:
            raise OSError(11)
        self.next += 5000
        s = now // 1000
        fields = ["Pink Floyd", "Time", "A4", str(161 + s), "421", "A", "4", "5", str(544 - s), "312", "62"]
        return b"NP\x01\x01" + "\x1f".join(fields).encode(), BOARD

    def close(self):
        pass


def run_info(proxy, words, end_ms):
    """Runs listen() with the VU on and the source saying a record plays; returns the screens at each change."""
    import names
    proxy.asyncio = types.SimpleNamespace(sleep_ms=_tick)
    proxy.pub = types.SimpleNamespace(changed=lambda: None)
    proxy.vu_meter.socket = types.SimpleNamespace(socket=FakeRelay, **SOCK)
    proxy.info_feed.socket = types.SimpleNamespace(socket=FakeSource, **SOCK)
    FakeRelay.start, FakeRelay.stop, FakeRelay.music = 0, end_ms, True
    FakeRelay.asked = []
    cfg = names.validate(dict(NAMES, vu={"on": True}))
    proxy.configure_feeds(cfg)
    proxy.amp_until = 0
    t0 = words[0][0]
    FakeSniffer.words = [(int(t - t0) + 1_000_000, w) for t, w in words]   # the amp's screen at 1 s
    Clock.us = 0
    changes, loop = [], proxy.listen()
    while Clock.us < end_ms * 1000:
        ms = loop.send(None)
        Clock.us += ms * 1000
        kind = proxy.own or tuple(proxy.lcd.lines)
        if not changes or changes[-1][1] != kind:
            changes.append((Clock.us // 1000, kind, tuple(proxy.lcd.lines)))
    return changes


def check_info(path):
    """A record playing on the turntable input, its stylus hours in the packets: only the VU and the amp's screen
    take the display, and the board is found with no address saved."""
    fails = 0

    def ok(cond, what):
        nonlocal fails
        fails += not cond
        print("%-5s %s" % ("ok" if cond else "FAIL", what))

    proxy = load_proxy()
    changes = run_info(proxy, words_from_lac(path), 30000)
    kinds = []
    for _, k, _ in changes:
        k = k if isinstance(k, str) else "amp"
        if not kinds or kinds[-1] != k:
            kinds.append(k)
    ok(kinds == ["vu", "amp", "vu"], "the VU, the amp's screen when it shows the input (TUNER), the VU again; "
       "no stylus screen: %s" % kinds)
    ok(proxy.info.data["stylus_hours"] == 312 and proxy.info.packets >= 5, "what is playing still arrives")
    ok(FakeRelay.asked[0] == ("255.255.255.255", 7091), "no address saved: the first request goes to the whole network")
    ok(FakeRelay.asked[-1] == BOARD and proxy.source.ip == BOARD[0], "then to the board that answered")
    ok(proxy.status()["source"]["ip"] == BOARD[0] and "screens" not in proxy.status(),
       "/status says which board it is")
    return fails


class StreamSource(QuietSource):
    """info.py's UDP socket: the source sends an "NP" packet every 5 s, with the streaming from
    StreamSource.stream ("bluetooth", "airplay" or "") and nothing about the record."""
    stream = ""

    def __init__(self, *a):
        self.next = 0

    def recvfrom(self, n):
        now = Clock.us // 1000
        if self.next > now:
            raise OSError(11)
        self.next += 5000
        fields = [""] * 11 + [StreamSource.stream, "SBC", "44100", "16", "328"]
        return b"NP\x01\x00" + "\x1f".join(fields).encode(), BOARD


def check_stream(path):
    """DAB input (09-dab.lac, named "Streaming"): the streaming's name in its place."""
    import names
    fails = 0

    def ok(cond, what):
        nonlocal fails
        fails += not cond
        print("%-5s %s" % ("ok" if cond else "FAIL", what))

    words = words_from_lac(path)
    for stream, want in (("bluetooth", "\x07 Bluetooth     "), ("airplay", "AirPlay         "),
                         ("", "Streaming       ")):
        proxy = load_proxy()
        proxy.texts = names.validate({"inputs": {"DAB": "Streaming"}})
        proxy.configure_feeds(proxy.texts)
        proxy.info_feed.socket = types.SimpleNamespace(socket=StreamSource, **SOCK)
        StreamSource.stream = stream
        got = run_capture(proxy, words)
        line2 = got[-1][1] if got else None
        ok(line2 == want, "%s: the input line shows %r" % (stream or "no streaming", line2))
        glyph7 = bytes(proxy.lcd.cgram[56:])
        want7 = proxy.screens_mod.BT_GLYPH if stream == "bluetooth" else bytes(proxy.bus.lcd.cgram[56:])
        ok(glyph7 == want7, "  glyph 7: %s" % ("the Bluetooth symbol" if stream == "bluetooth"
                                                 else "the controller's"))
    return fails


UDP_MAX = 5                     # MicroPython's, on this Pico (lwipopts_common.h: 4, and one for sp103.local)
UDP_SYSTEM = 3                  # the address (DHCP), sp103.local, and discovery (wifi.py)


def check_clock():
    """The clock is set with every UDP socket the Pico has in use, as on the SP103 on 2026-12-24 (never set: the server's
    name could not even be looked up, error -1), and the loop is never stopped for it."""
    proxy, open_socks, asked, now = load_proxy(), [], [], [5000]

    class Limited:
        def __init__(self, *a):
            if len(open_socks) + UDP_SYSTEM >= UDP_MAX:
                raise OSError(12)
            open_socks.append(self)
            self.queue = []

        def setblocking(self, f):
            assert f is False

        def setsockopt(self, *a):
            pass

        def sendto(self, data, addr):
            if addr[1] == 123:
                asked.append(addr[0])
                assert len(data) == 48 and data[0] & 7 == 3, "a client's request"
                if addr[0] != "192.168.178.1":              # this router doesn't tell the time
                    answer = bytes([0x24]) + bytes(39) + (3_980_000_000).to_bytes(4, "big") + b"\x80" + bytes(3)
                    self.queue += [(bytes(answer[:40]) + bytes(8), ("192.168.178.50", 123)), (answer, addr)]

        def recvfrom(self, n):
            if not self.queue:
                raise OSError(11)
            return self.queue.pop(0)

        def close(self):
            open_socks.remove(self)

    fake = types.SimpleNamespace(socket=Limited, **SOCK)
    proxy.vu_meter.socket = proxy.info_feed.socket = fake
    proxy.vu.configure({"on": True, "auto": True, "layout": "bars"})
    proxy.info.configure(True)
    proxy.net = types.SimpleNamespace(sta=types.SimpleNamespace(
        ifconfig=lambda: ("192.168.178.108", "255.255.255.0", "192.168.178.1", "192.168.178.1")))
    proxy.time = types.SimpleNamespace(ticks_ms=lambda: now[0], ticks_diff=lambda a, b: a - b, ticks_add=lambda a, b: a + b)
    proxy.asyncio = types.SimpleNamespace(sleep=_tick)
    task = proxy.clock_task()
    for _ in range(200):                # what listen() does between the clock's turns
        proxy.vu.poll(now[0])
        proxy.info.poll(now[0])
        if proxy.log.clock:
            break
        task.send(None)
        now[0] += 100
    task.close()
    # Half a second had gone when the answer was read, two turns of 100 ms ago at most.
    ok = proxy.log.clock is not None and proxy.log.clock[0] == 3_980_000_000 - 2_208_988_800 \
        and 500 <= now[0] - proxy.log.clock[1] <= 700
    print("%-5s the clock is set with all %d UDP sockets in use: %s, asked %s"
          % ("ok" if ok else "FAIL", UDP_MAX, proxy.log.clock, asked))
    return not ok


def main():
    paths = sorted(glob.glob(os.path.join(HERE, "..", "captures", "*.lac")))
    fails = 0
    print("1. Responder: RW the same on E's rising and falling edges")
    for p in paths:
        r = check_rw(p)
        name = os.path.basename(p)
        if r is None:
            print("--    %-24s no RW" % name)
            continue
        reads, bad = r
        ok = bad == 0 or name in SKIP
        fails += not ok
        print("%-5s %-24s %4d reads, %d changes mid-pulse%s"
              % ("ok" if ok else "FAIL", name, reads, bad, " (loose wires)" if bad and ok else ""))

    print("\n2. Proxy: the display shows each of the controller's screens, with the names")
    import names
    for p in paths:
        name = os.path.basename(p)
        if name in SKIP:
            continue
        proxy = load_proxy()
        words = words_from_lac(p)
        expected, _ = screens_from_words(words)
        want = []
        for l1, l2 in expected:
            s = tuple(names.rewrite(l1, l2, proxy.texts))
            if not want or want[-1] != s:
                want.append(s)
        if want and want[0] == (" " * 16,) * 2:
            want = want[1:]             # blank screen: the display already starts that way
        got = run_capture(proxy, words)
        # busy_high here comes from the captures' real display (busy right after
        # "Clear display"); only in the amp, with the Responder, does it need to stay at 0.
        ok = got == want and (not got or bytes(proxy.lcd.cgram) == bytes(proxy.bus.lcd.cgram))
        # No capture has standby: the blank screen at power-on must not become "standby".
        ok = ok and "standby" not in proxy.powers
        fails += not ok
        last = " | ".join(got[-1]) if got else "(nothing)"
        print("%-5s %-24s %3d screens, busy_high=%d, power=%s  ->  %s"
              % ("ok" if ok else "FAIL", name, len(got), proxy.busy_high, proxy.state.power, last))
        if not ok and got != want:
            for i, (g, w) in enumerate(zip(got + [None] * len(want), want + [None] * len(got))):
                if g != w:
                    print("      screen %d: showed %r, expected %r" % (i, g, w))
                    break

    print("\n3. VU: alternates with the amp's screen (05-tuner.lac)")
    fails += check_vu(os.path.join(HERE, "..", "captures", "05-tuner.lac"))
    print("\n4. A record playing, the board found by itself (05-tuner.lac)")
    fails += check_info(os.path.join(HERE, "..", "captures", "05-tuner.lac"))
    print("\n5. Streaming on the DAB input (09-dab.lac)")
    fails += check_stream(os.path.join(HERE, "..", "captures", "09-dab.lac"))
    print("\n6. The clock, with no UDP socket left")
    fails += check_clock()
    print("\nall good" if not fails else "\n%d failure(s)" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
