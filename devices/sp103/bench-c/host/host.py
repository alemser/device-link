#!/usr/bin/env python3
"""The whole C bridge (pico.c), built for this computer, against a made-up amplifier (fake.c): its web server, control,
VU, discovery and waking, on 127.0.0.1 only. What only a Pico can show stays out: PIO, DMA, the radio, the flash.

    python3 devices/sp103/bench-c/host/host.py
"""

import http.client
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(CORE, "..", "firmware"))
import config_page   # noqa: E402
import device   # noqa: E402
import settings   # noqa: E402

HEADERS = ["hardware/%s.h" % n for n in ("adc", "clocks", "dma", "flash", "pio", "sync", "watchdog")] + [
    "lwip/tcp.h", "lwip/udp.h", "lwip/apps/sntp.h", "pico/cyw43_arch.h", "pico/stdlib.h", "pico/unique_id.h", "pins.pio.h"]
NAME = "SP103-ABCD"
fails = 0
lines = []


def ok(what, good, saw=""):
    global fails
    fails += not good
    print("%-5s%s%s" % ("ok" if good else "FAIL", what, "" if good else "   saw: %.600r" % (saw,)))


def build(folder):
    for name in HEADERS:
        path = os.path.join(folder, "inc", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write('#include "fake.h"\n')
    cc = ["cc", "-std=gnu11", "-O1", "-g", "-fsanitize=address,undefined", "-w", "-I" + HERE, "-I" + os.path.join(folder, "inc"), "-I" + CORE]
    subprocess.run(cc + ["-Dmain=bridge", '-DWIFI_SSID=""', '-DWIFI_KEY=""', "-c", os.path.join(CORE, "pico.c"), "-o", folder + "/pico.o"], check=True)
    subprocess.run(cc + [folder + "/pico.o", os.path.join(HERE, "fake.c"), os.path.join(CORE, "core.c"), "-o", folder + "/bridge", "-lm"],
                   check=True, stderr=subprocess.DEVNULL)
    return folder + "/bridge"


def free_ports():
    while True:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        if port < 65000:
            return port


port = free_ports()
udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp.bind(("127.0.0.1", port + 1))
udp.settimeout(3)
source = socket.socket()
source.bind(("127.0.0.1", port + 3))
source.listen(4)
source.settimeout(8)
bridge = subprocess.Popen([build(tempfile.mkdtemp()), str(port)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
threading.Thread(target=lambda: [lines.append(line.rstrip()) for line in bridge.stdout], daemon=True).start()
time.sleep(1)


def ask(method, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.request(method, path, body)
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, json.loads(data) if "json" in (r.getheader("Content-Type") or "") else data.decode()


def control(q):
    return ask("POST", "/control?" + q)


def lcd():
    for line in reversed(lines):
        if line.startswith("LCD "):
            raw = bytes.fromhex(line[4:])
            return [raw[:16], raw[16:]]


def keys():
    return [line[4:] for line in lines if line.startswith("AMP ")]


status, body = ask("GET", "/state")
ok("starts knowing nothing of the amp", status == 200 and body["power"] is None and body["lcd"] == ["", ""], body)
ok("a control with the amp off is refused", control("target=volume&dir=up") == (400, {"error": "The amp isn't on"}))
status, body = control("target=key&name=power_toggle")
time.sleep(.3)
body = ask("GET", "/state")[1]
ok("turned on: volume and input read", (body["power"], body["volume_db"], body["input_id"]) == ("on", -28.75, "cd"), body)
ok("the bridge's display shows the amp's", lcd() == [b"Volume -28.75 dB", b"CD".ljust(16)], lcd())

for q, field, want in (("target=volume&dir=up", "volume_db", -27.5), ("target=bass&dir=down", "bass_db", -2),
                       ("target=treble&dir=up", "treble_db", 2), ("target=loudness&on=1", "loudness", True),
                       ("target=speakers&on=0", "speakers", False), ("target=key&name=select_dab", "input_id", "dab")):
    status, body = control(q)
    if q.startswith("target=key"):
        time.sleep(.3)
        body = ask("GET", "/state")[1]
    ok("control " + q, status == 200 and body.get(field) == want, body)
ok("an unknown control is refused", control("target=warp&dir=up") == (400, {"error": "Unknown control"}))

time.sleep(2.2)
cfg = settings.patch({"inputs": {}, "boot": ["", ""], "about": ["", ""], "vu": {"on": False, "layout": "bars"}, "links": {},
                      "on_play": {"power": False, "input": False}}, {})
status, body = ask("PATCH", "/settings", json.dumps({"inputs.DAB": "Streaming", "links.cd": "CDS300-D85E", "vu.on": True,
                                                    "on_play.power": True, "on_play.input": True}))
new = settings.patch(cfg, {"inputs.DAB": "Streaming", "links.cd": "CDS300-D85E", "vu.on": True, "on_play.power": True, "on_play.input": True})
ok("PATCH /settings answers as the Python", status == 200 and body == settings.served(new), body)
time.sleep(.3)
ok("the new name is on the display at once", lcd()[1] == b"Streaming".ljust(16), lcd())
ok("/settings/fields as the Python", ask("GET", "/settings/fields") == (200, json.loads(json.dumps(settings.fields(new["inputs"])))))
want = json.loads(json.dumps(device.describe("c-bench", NAME, new["inputs"])))
ok("/device as the Python", ask("GET", "/device") == (200, want))
ok("a bad setting is refused with its id", ask("PATCH", "/settings", '{"vu.on": 3}') ==
   (400, {"error": "VU meter while music plays: must be true or false", "id": "vu.on"}))
ok("/config is the Python's page", ask("GET", "/config") == (200, config_page.PAGE.replace("NAME", NAME)))
for path in ("/status", "/bus.json", "/ir", "/panel", "/wifi"):
    status, body = ask("GET", path)
    ok("GET " + path, status == 200 and isinstance(body, dict), body)
status, csv = ask("GET", "/bus.csv")
stats = ask("GET", "/bus.json")[1]
ok("/bus.csv has every word kept", status == 200 and csv.count("\n") == stats["log_words"] + 1, (csv.count("\n"), stats))
ok("an unknown address", ask("GET", "/nothing")[0] == 404)

# /events: a state, a change, a ping
s = socket.create_connection(("127.0.0.1", port), 5)
s.sendall(b"GET /events HTTP/1.1\r\n\r\n")
got, end = b"", time.time() + 4
s.settimeout(.2)
sent = False
while time.time() < end:
    try:
        got += s.recv(4096)
    except socket.timeout:
        pass
    if not sent and b"data: " in got:
        sent = True
        control("target=volume&dir=down")
events = [json.loads(e[6:]) for e in got.decode().split("\r\n\r\n", 1)[1].split("\n\n") if e.startswith("data: ")]
ok("/events sends the state, its change and pings", len(events) >= 2 and events[0]["volume_db"] == -27.5 and
   events[-1]["volume_db"] == -28.75 and b": ping" in got, got[-300:])
s.close()

# Requests that are wrong, slow or too many
for name, raw in (("rubbish", b"\0\1\2\r\n\r\n"), ("a body too large", b"PATCH /settings HTTP/1.1\r\nContent-Length: 99999\r\n\r\n"),
                  ("a negative length", b"PATCH /settings HTTP/1.1\r\nContent-Length: -5\r\n\r\n")):
    with socket.create_connection(("127.0.0.1", port), 5) as s:
        s.sendall(raw)
        ok(name + " is refused", b" 400 " in s.recv(500))
idle = [socket.create_connection(("127.0.0.1", port), 5) for _ in range(9)]
time.sleep(5.5)
ok("nine silent connections, and it still answers", ask("GET", "/state")[0] == 200)
[s.close() for s in idle]
bad = 0
for i in range(300):
    bad += ask("GET", ("/state", "/device", "/settings", "/config")[i % 4])[0] != 200
ok("300 requests in a row", bad == 0, bad)

# The VU: it asks for frames, and draws them when the amp's screen has had its 3 s
packet = b""
while packet != b"SUB1":
    packet, bridge_at = udp.recvfrom(100)
before = lcd()
for i in range(110):
    udp.sendto(struct.pack("<2sBBff", b"VU", 1, 1, .05, .08), bridge_at)
    time.sleep(.046)
ok("the VU is drawn", lcd()[0][:1] == b"L" and lcd()[1][:1] == b"R" and 4 in lcd()[0], (before, lcd()))
time.sleep(1.6)
ok("the amp's screen is back when the music stops", lcd()[0].startswith(b"Volume"), lcd())

# Discovery, and a linked source that wakes the amp
udp.sendto(b"DEVICELINK?", ("127.0.0.1", port + 2))
found = b"SUB"
while found[:3] in (b"SUB",):
    found = udp.recv(300)
ok("discovery", json.loads(found)["name"] == NAME, found)
control("target=key&name=power_toggle")
time.sleep(.5)
ok("standby is known", ask("GET", "/state")[1]["power"] == "standby")
n = len(keys())
for _ in range(3):
    udp.sendto(b'DEVICELINK! {"name": "CDS300-D85E", "event": "playing", "seq": 7}', ("127.0.0.1", port + 2))
said = []
for _ in range(2):
    c, _a = source.accept()
    said.append(c.recv(200).split(b" HTTP")[0].decode())
    c.sendall(b"HTTP/1.0 200 OK\r\n\r\n")
    c.close()
ok("the source is held, then let go", said == ["POST /control?target=hold&on=%d&by=%s" % (on, NAME) for on in (1, 0)], said)
ok("the amp was turned on and put on its input", keys()[n:] == ["power_toggle", "select_cd"], keys()[n:])

ok("no memory or arithmetic error", bridge.poll() is None and not any("runtime error" in x or "Sanitizer" in x for x in lines),
   [x for x in lines if "error" in x or "Sanitizer" in x][:5])
bridge.kill()
print("\n%s" % ("all right" if not fails else "%d FAILED" % fails))
sys.exit(bool(fails))
