#!/usr/bin/env python3
"""The C core (core.c) against the MicroPython program's own modules, on the computer: the same input to both, and every
answer compared.

    python3 devices/sp103/bench-c/test_parity.py

- the amp's real captures (captures/*.lac), word by word: the state's JSON, the lines drawn, the log and its CSV;
- made-up screens, whole and damaged; every VU layout over 4000 frames; the settings, right and wrong; the IR codes.
"""

import ctypes as C
import glob
import json
import os
import random
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
clock = [0]
time.ticks_add, time.ticks_diff, time.ticks_ms = lambda a, b: a + b, lambda a, b: a - b, lambda: clock[0]

import amp_state, buslog, device, hd44780, info, ir_codes, names, screens, settings, vu   # noqa: E402,E401
from test_sniffer import SKIP, words_from_lac   # noqa: E402

buslog.time = time
fails = checks = 0


def same(what, py, c, show=True):
    global fails, checks
    if isinstance(py, (dict, list)):
        py = json.loads(json.dumps(py)) if not isinstance(c, list) or not c or not isinstance(c[0], bytes) else py
    checks += 1
    if py != c:
        fails += 1
        if fails <= 12 and show:
            if isinstance(py, list) and isinstance(c, list):
                py, c = [x for x in py if x not in c], [x for x in c if x not in py]
            print("FAIL %s\n   python %.400r\n   C      %.400r" % (what, py, c))
    return py == c


so = os.path.join(tempfile.mkdtemp(), "core.so")
subprocess.run(["cc", "-O2", "-DCORE_DOUBLE", "-shared", "-fPIC", "-o", so, os.path.join(HERE, "core.c"),
                os.path.join(HERE, "shim.c"), "-lm"], check=True)
lib = C.CDLL(so)
for name in ("bus", "amp", "names", "vu", "info", "log"):
    getattr(lib, "size_" + name).restype = C.c_size_t
lib.text.restype = lib.log_csv.restype = C.c_size_t
for name in ("bus_take", "amp_known", "amp_update", "amp_names", "settings_patch", "vu_packet", "vu_active", "info_packet"):
    getattr(lib, name).restype = C.c_bool
lib.info_label.restype = C.c_char_p
lib.vu_glyphs.restype = C.POINTER(C.c_ubyte)


def new(kind):
    return C.create_string_buffer(getattr(lib, "size_" + kind)())


def text(what, thing, now=0):
    out = C.create_string_buffer(8192)
    n = lib.text(what, thing, now, out, 8192)
    return json.loads(out.raw[:n].decode())


def rows(two):
    return [two.raw[:16], two.raw[16:32]]


def codes(lines):
    return [line.encode("latin-1") for line in lines]


CFG = {"inputs": {"TUNER": "Rega Planar 2", "CD": "Yamaha CD-S300"}, "boot": ["Welcome", ""], "about": ["", "Fim"],
       "links": {"cd": "CDS300-D85E"}, "vu": {"on": True, "layout": "deck"}, "on_play": {"power": True, "input": False}}


def c_names(cfg):
    n = new("names")
    lib.names_default(n)
    flat = {k: v for k, v in settings.to_flat(names.validate(cfg)).items()}
    body = json.dumps(flat).encode()
    assert lib.settings_patch(n, body, len(body), C.create_string_buffer(300), 300, C.create_string_buffer(40), 40)
    return n


# 1. The captures, as proxy.py's loop does it: feed, log, and after 2 ms of silence take, rewrite and update
def play(words, cfg, label):
    cfg, cn = names.validate(cfg), c_names(cfg)
    pb, pa = hd44780.Bus(), amp_state.AmpState(cfg["inputs"])
    pl = buslog.BusLog(pb)
    cb, ca, cl = new("bus"), new("amp"), new("log")
    lib.bus_init(cb)
    lib.amp_init(ca)
    pl.clear(0)
    lib.log_clear(cl, cb, 0)
    pl.set_clock(1798000000, 5)
    lib.log_clock(cl, 1798000000, 5)
    seen = 0
    for i, (t, w) in enumerate(words):
        ms = int(t) // 1000 + 1
        pb.feed(w)
        lib.bus_feed(cb, w)
        pl.add(ms, w)
        lib.log_add(cl, ms, w)
        if pb.pending and (i + 1 == len(words) or words[i + 1][0] - t > 2000):
            lines, two = pb.take(), C.create_string_buffer(32)
            lib.bus_take(cb, two)
            same("lines", codes(lines), rows(two))
            cleared, seen = pb.clears != seen, pb.clears
            for stream in (None, "AirPlay"):
                out = C.create_string_buffer(32)
                lib.rewrite(two, cn, stream and stream.encode(), out)
                same("rewrite", codes(names.rewrite(lines[0], lines[1], cfg, stream)), rows(out))
            same("changed", pa.update(lines[0], lines[1], ms, cleared), lib.amp_update(ca, two, cn, ms, cleared))
            same("state " + label, pa.to_dict(), text(0, ca))
            pl.poll(ms, 7)
            lib.log_poll(cl, ms, 7)
            pl.screen(ms, pa.screen != "unknown")
            lib.log_screen(cl, ms, lib.amp_known(ca))
    now = int(words[-1][0]) // 1000 + 2500
    clock[0] = now
    same("log", pl.stats(now), text(1, cl, now))
    out, k, csv = C.create_string_buffer(4096), C.c_uint32(max(0, pl.n - pl.size)), "time,ms,rs,rw,byte,meaning\n"
    while True:
        n = lib.log_csv(cl, C.byref(k), lib.log_count(cl), 60, out, 4096)
        if not n:
            break
        csv += out.raw[:n].decode()
    same("csv", "".join(pl.csv(60)), csv, False)
    return len(words)


total = 0
paths = [p for p in sorted(glob.glob(os.path.join(HERE, "..", "captures", "*.lac"))) if os.path.basename(p) not in SKIP]
for path in paths:
    words = words_from_lac(path)
    if words:
        total += play(words, CFG if total % 2 else {}, os.path.basename(path))
print("captures: %d files, %d bus words, %d checks" % (len(paths), total, checks))

# 2. Made-up screens, some damaged by a character
import sp103_screens as draw   # noqa: E402
random.seed(103)
cfg, cn = names.validate(CFG), c_names(CFG)
pa, ca = amp_state.AmpState(cfg["inputs"]), new("amp")
lib.amp_init(ca)
for i in range(20000):
    kind = random.randrange(9)
    db = -1.25 * random.randrange(64)
    screen = (draw.normal(db, random.choice(amp_state.INPUTS)) if kind == 0 else draw.volume_bar(db) if kind == 1
              else draw.tone(random.choice(("Bass", "Treble")), 2 * random.randrange(-8, 9)) if kind == 2
              else draw.balance(random.choice("LR"), db) if kind == 3 else draw.balance(None, 0) if kind == 4
              else draw.choice(random.choice(("Loudness", "Speakers")), random.random() < .5) if kind == 5
              else draw.boot() if kind == 6 else draw.about() if kind == 7 else (" " * 16,) * 2)
    lines = [list(line) for line in screen]
    if random.random() < .3 and kind != 7:      # not the version's text: there C stops at a character 0
        lines[random.randrange(2)][random.randrange(16)] = random.choice(" \0\1<>.-+9BdV\xff")
    lines = ["".join(line) for line in lines]
    two = C.create_string_buffer(b"".join(codes(lines)), 32)
    cleared = random.random() < .1
    same("changed", pa.update(lines[0], lines[1], i, cleared), lib.amp_update(ca, two, cn, i, cleared))
    if not same("screen %r" % lines, pa.to_dict(), text(0, ca)):
        break
print("made-up screens done, %d checks" % checks)

# 3. The VU: every layout, 4000 frames of a level that wanders, clips and stops
closest = 0
for number, layout in enumerate(vu.LAYOUTS):
    pv, cv = vu.Vu(), new("vu")
    lib.vu_init(cv)
    pv.configure({"on": True, "auto": True, "layout": layout})
    lib.vu_configure(cv, True, number)
    same("glyphs " + layout, list(pv.glyphs), lib.vu_glyphs(number)[:64])

    class Sock:
        packet = None

        def recvfrom(self, n):
            if not self.packet:
                raise OSError(11)
            got, self.packet = self.packet, None
            return got, ("192.0.2.1", 7091)

        def sendto(self, *a):
            pass
    pv.sock, now, level = Sock(), 1000, -25.0
    for i in range(4000):
        now += random.choice((1, 40, 46, 46, 46, 60, 300))
        level = min(1, max(-70, level + random.uniform(-4, 4)))
        packet = struct.pack("<2sBBff", b"VU", 1, random.random() < .97, 10 ** (level / 20) * random.random(), 10 ** (level / 20))
        if random.random() < .01:
            packet = packet[:-4] + struct.pack("<f", 0)
        pv.sock.packet = packet
        pv.poll(now)
        lib.vu_packet(cv, packet, 12, now)
        out = C.create_string_buffer(32)
        lib.vu_lines(cv, out)
        same("vu %s frame %d" % (layout, i), codes(pv.lines()), rows(out))
        same("active", pv.active(now + 900), lib.vu_active(cv, now + 900))
print("VU done, %d checks" % checks)

# 4. The settings: what is right, what is refused, and in what words
BODIES = [{}, {"inputs.TUNER": "  Rega  "}, {"inputs.CD": "CD"}, {"inputs.CD": "Leitor de \u00e7"}, {"inputs.CD": "a" * 17},
          {"boot.0": "back\\slash"}, {"boot.0": "a~b"}, {"about.1": 'say "hi"'}, {"vu.on": 1}, {"vu.on": False}, {"vu.layout": "disco"},
          {"vu.layout": "history", "vu.on": True}, {"links.cd": "CDS300-D85E"}, {"links.cd": "a b"}, {"links.dab": "x" * 33},
          {"links.dab": ""}, {"on_play.power": True, "on_play.input": True}, {"on_play.power": "yes"}, {"nothing": 1},
          {"inputs.CD": None}, {"inputs.CD": "\u00e9", "inputs.DVD": "ok"}, [], 5, {"inputs.DAB": ["x"]}]
py, cc = names.validate(CFG), c_names(CFG)
for body in [json.dumps(b) for b in BODIES] + ["{", "", "{\"vu.on\": tru}", "nonsense", "{\"vu.on\": true} x"]:
    error, fid = None, ""
    try:
        py = settings.patch(py, json.loads(body))
    except settings.SettingError as e:
        error, fid = str(e), e.id
    except json.JSONDecodeError:
        error = "syntax error in JSON"      # MicroPython's words
    except ValueError as e:
        error = str(e)
    said, which = C.create_string_buffer(300), C.create_string_buffer(40)
    ok = lib.settings_patch(cc, body.encode(), len(body.encode()), said, 300, which, 40)
    same("patch " + body, (error, fid), (None if ok else said.value.decode(), which.value.decode()))
    same("settings after " + body, settings.served(py), text(2, cc))
    same("fields", settings.fields(py["inputs"]), text(3, cc))
    same("device", device.describe("c0ffee00", "SP103-TEST", py["inputs"]), text(4, cc))

# 5. The IR codes, and the stream's name
for k, name in enumerate(ir_codes.COMMANDS):
    out = (C.c_uint32 * 92)()
    n = lib.key_find(name.encode())
    ms = lib.ir_frame(n, out)
    same("ir " + name, (ir_codes.frame(name), sum(ir_codes.frame(name)) // 1000 + 10), (list(out), ms))
for stream in ("airplay", "bluetooth", "spotify", ""):
    pi, ci = info.Info(), new("info")
    packet = b"NP\x01\x01" + b"\x1f".join([b"a", b"t"] + [b""] * 9 + [stream.encode(), b"aac"])
    pi.on = True
    pi.feed(packet, 100)
    lib.info_packet(ci, packet, len(packet), 100)
    for now in (200, 15099, 15100):
        got = lib.info_label(ci, now)
        same("stream", screens.Screens(pi).stream_label(now), got and got.decode())

print("%d checks, %d different" % (checks, fails))
sys.exit(bool(fails))
