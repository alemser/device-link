#!/usr/bin/env python3
"""Tests main.py, the gatekeeper, on the computer: boots that never get healthy go back to the previous version on
the 3rd and start the rescue on the 6th; a healthy boot clears the count; the trial rules still hold; the rescue's
routes write files, keep main.py and secrets.py, and restart into the program.

    python3 firmware-base/tools/test_main.py
"""

import io
import json
import os
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = open(os.path.join(HERE, "..", "firmware", "main.py")).read()


class Reset(Exception):
    pass


class FakeTimer:
    ONE_SHOT = 0
    made = []

    def __init__(self, period, mode, callback):
        self.period, self.callback = period, callback
        FakeTimer.made.append(self)


machine = types.ModuleType("machine")
machine.Timer = FakeTimer


def reset():
    raise Reset()


machine.reset = reset
machine.PWRON_RESET, machine.WDT_RESET = 1, 3
CAUSE = [3]                         # the last restart's cause: a crash or machine.reset() unless a test says power
machine.reset_cause = lambda: CAUSE[0]
sys.modules["machine"] = machine
sys.print_exception = lambda e, f=None: None


def load():
    g = {"__name__": "main", "__test__": True}
    exec(compile(SOURCE, "main.py", "exec"), g)
    return g


def write(name, text):
    with open(name, "w") as f:
        f.write(text)


def read(name):
    with open(name) as f:
        return f.read()


def boot(g, crashes):
    """One boot: ponte crashes (or not); returns how it ended."""
    sys.modules.pop("ponte", None)
    if crashes:
        ponte = types.ModuleType("ponte")
        sys.modules["ponte"] = None     # import fails
    else:
        sys.modules["ponte"] = types.ModuleType("ponte")
    rescued = []
    g["_rescue"] = lambda boots: (rescued.append(boots), reset())
    g["time"].sleep = lambda s: None
    try:
        g["run"]()
    except Reset:
        return "rescue" if rescued else "reset"
    return "running"


os.chdir(tempfile.mkdtemp())
os.mkdir("old")
write("ponte.py", "new")
write("old/ponte.py", "old")
write("secrets.py", "WIFI_SSID = 'home'")
write("old/secrets.py", "stale")
write("update.json", json.dumps({"state": "ok", "version": "v2"}))

g = load()
assert sys.path, "main.py puts sys.path back after its own imports"
# Files that would stand in for a built-in module (2026-12-22: the settings written as "time.mpy" killed every boot):
# moved aside at the start, the program's own files left alone
write("time.mpy", '{"vu": {"on": false}}')
write("asyncio.py", "x")
write("timer.py", "mine")
g["_stray"]()
assert sorted(os.listdir("stray")) == ["asyncio.py", "time.mpy"] and read("stray/time.mpy").startswith('{"vu"')
assert not os.path.exists("time.mpy") and read("timer.py") == "mine"
os.remove("timer.py")
src = SOURCE.split("def _read")[0]
assert src.index("sys.path[:] = [p for p in _PATH") < src.index("\nimport time") < src.index("sys.path[:] = _PATH"), \
    "the built-ins imported with the flash off sys.path"
# A confirmed version that crashes at every boot: 1, 2 crash; the 3rd goes back to old/
assert boot(g, True) == "reset" and json.load(open("health.json")) == {"boots": 1, "faults": 1}
assert boot(g, True) == "reset" and read("ponte.py") == "new"
assert boot(g, True) == "reset" and read("ponte.py") == "old", "the 3rd boot in a row goes back"
assert json.load(open("update.json"))["why"] == "boot loop"
assert read("secrets.py") == "WIFI_SSID = 'home'", "secrets.py is never restored over"
assert os.path.exists("crash.txt")
# The old version crashes too: 4, 5, and the 6th is the rescue, not the program
assert boot(g, True) == "reset"
assert boot(g, True) == "reset"
assert boot(g, True) == "rescue"

# A healthy program clears the count (wifi.py) and nothing is counted against it
write("health.json", json.dumps({"boots": 0}))
FakeTimer.made.clear()
assert boot(g, False) == "running" and json.load(open("health.json")) == {"boots": 1, "faults": 1}
deadline = [t for t in FakeTimer.made if t.period == g["BOOT_DEADLINE_S"] * 1000]
assert deadline, "a hang before the watchdog restarts too"
write("health.json", json.dumps({"boots": 0}))
deadline[0].callback(None)                     # healthy by then: no restart
write("health.json", json.dumps({"boots": 1}))
try:
    deadline[0].callback(None)
    raise AssertionError("a hang must restart")
except Reset:
    pass


# Told in memory by the program (flash.tell_main, from wifi.py and ota.py): the timers read no file at all. A timer
# runs in the middle of the program's file operations, and a file opened there renamed the file being written
# (flash.py; tools/test_timers.py checks the code for it).
def no_file(*a, **kw):
    raise AssertionError("a timer callback opened a file: %r" % (a,))


g["open"] = no_file
g["told"]["healthy"] = True
deadline[0].callback(None)                     # healthy, said in memory: no restart, no file
g["told"]["healthy"] = False
try:
    deadline[0].callback(None)
    raise AssertionError("a hang must restart")
except Reset:
    pass
g["told"]["confirmed"] = True
g["_trial_over"](None)                         # confirmed, said in memory: it stays
g["told"]["confirmed"] = False
try:
    g["_trial_over"](None)
    raise AssertionError("a trial that didn't confirm must restart")
except Reset:
    pass
del g["open"]
g["told"].clear()
# A program from before 2026-12-22 doesn't tell: the file is read, by an absolute path
write("update.json", json.dumps({"state": "ok"}))
g["_trial_over"](None)
write("update.json", json.dumps({"state": "trial", "boots": 1}))
try:
    g["_trial_over"](None)
    raise AssertionError("a trial that didn't confirm must restart")
except Reset:
    pass
os.remove("update.json")
g["ROOT"] = "/"
assert g["_at"]("health.json") == "/health.json" and g["_at"]("/x") == "/x" and g["_at"]("old/a.py") == "/old/a.py"
g["ROOT"] = ""
src = SOURCE.split("def _at(")[1]
assert "open(path" not in src and "os.listdir(" not in src.replace("os.listdir(_at(", ""), "every path through _at()"

# The trial rules still hold: a trial that doesn't confirm goes back on the next boot
write("health.json", json.dumps({"boots": 0}))
write("ponte.py", "trial")
write("update.json", json.dumps({"state": "trial", "boots": 0}))
assert boot(g, True) == "reset" and json.load(open("update.json"))["boots"] == 1
assert boot(g, True) == "reset" and read("ponte.py") == "old"
assert json.load(open("update.json"))["why"] == "the new version did not confirm"

# Power cycles alone (the owner bringing the rescue on, 2026-12-22): the 6th is the rescue, but a confirmed version
# is never taken back on the way
write("health.json", json.dumps({"boots": 0}))
write("ponte.py", "confirmed")
write("update.json", json.dumps({"state": "ok", "version": "v3"}))
CAUSE[0] = machine.PWRON_RESET
for i in range(5):
    assert boot(g, False) == "running" and read("ponte.py") == "confirmed", i
assert json.load(open("health.json")) == {"boots": 5, "faults": 0}
assert boot(g, False) == "rescue" and read("ponte.py") == "confirmed"
CAUSE[0] = machine.WDT_RESET

# The power cut while an update was applied: the next boot goes back to old/, never runs the mix
write("health.json", json.dumps({"boots": 0}))
write("ponte.py", "half")
write("update.json", json.dumps({"state": "trial", "boots": 0, "applying": True, "files": ["ponte.py"]}))
assert boot(g, False) == "running" and read("ponte.py") == "old"
assert json.load(open("update.json"))["state"] == "rolled_back"
assert "power went" in json.load(open("update.json"))["why"]

# A boot-loop rollback cut midway: "rollback" was written first, so the next boot finishes it
write("ponte.py", "broken")
write("update.json", json.dumps({"state": "rollback", "why": "boot loop", "version": "v4"}))
write("health.json", json.dumps({"boots": 3, "faults": 3}))
assert boot(g, False) == "running" and read("ponte.py") == "old"
assert json.load(open("update.json")) == {"state": "rolled_back", "why": "boot loop", "version": "v4"}

# A partial old/ (no .complete: a cut while ota.py copied it) never deletes the program's files on going back;
# a whole one (.complete) removes the files only the new version had
write("extra.py", "only in the new version")
write("update.json", json.dumps({"state": "rollback"}))
write("health.json", json.dumps({"boots": 0}))
boot(g, False)
assert os.path.exists("extra.py") and read("ponte.py") == "old", "old/ not known whole: nothing deleted"
write("old/.complete", "")
write("update.json", json.dumps({"state": "rollback"}))
boot(g, False)
assert not os.path.exists("extra.py") and not os.path.exists(".complete"), "old/ whole: the new version's extra goes"
os.remove("old/.complete")

# Files that hold JSON but not an object, or no JSON at all: read as nothing, never an error
write("wifi.json", "[1, 2]")
write("health.json", "\"x\"")
assert g["_read"]("wifi.json") is None and g["_read"]("health.json") is None
assert boot(g, False) == "running" and json.load(open("health.json"))["boots"] == 1
os.remove("wifi.json")


# The rescue's routes
class Conn:
    def __init__(self, request):
        self.inbox, self.out = io.BytesIO(request), b""

    def makefile(self, mode):
        return self.inbox

    def send(self, data):
        self.out += data


def ask(request, boots=6):
    c = Conn(request)
    done = g["_serve"](c, boots)
    head, _, body = c.out.partition(b"\r\n\r\n")
    return done, head.split(b"\r\n")[0].decode(), json.loads(body)


done, status, body = ask(b"GET /rescue HTTP/1.1\r\nHost: x\r\n\r\n")
assert not done and status.endswith("200 OK") and body["rescue"] and body["boots"] == 6 and "ponte.py" in body["files"]
assert body["crash"] is not None
done, status, body = ask(b"PUT /rescue/ponte.py HTTP/1.1\r\nContent-Length: 5\r\n\r\nfixed")
assert status.endswith("200 OK") and read("ponte.py") == "fixed" and body["bytes"] == 5
for bad in (b"main.py", b"secrets.py", b"../x.py", b"x.txt"):
    done, status, _ = ask(b"PUT /rescue/" + bad + b" HTTP/1.1\r\nContent-Length: 1\r\n\r\nx")
    assert status.endswith("404 Not Found"), bad
assert read("secrets.py") == "WIFI_SSID = 'home'"
write("health.json", json.dumps({"boots": 6}))
done, status, _ = ask(b"POST /rescue/done HTTP/1.1\r\nContent-Length: 0\r\n\r\n")
assert done and json.load(open("health.json")) == {"boots": 0}

# The rescue itself: joins the saved network, serves until /rescue/done, then restarts with the count cleared
class Sta:
    def __init__(self):
        self.tries = 0

    def active(self, on):
        pass

    def isconnected(self):
        return self.tries > 0

    def connect(self, ssid, psk=None):
        assert ssid == "home" and psk == "pw"
        self.tries += 1

    def ifconfig(self):
        return ("192.168.1.30", "255.255.255.0")


network = types.ModuleType("network")
network.STA_IF = 0
network.WLAN = lambda kind: Sta()
sys.modules["network"] = network
requests = [b"GET /rescue HTTP/1.1\r\n\r\n", b"POST /rescue/done HTTP/1.1\r\n\r\n"]


class Server:
    def setsockopt(self, *a):
        pass

    def bind(self, addr):
        assert addr == ("0.0.0.0", 80)

    def listen(self, n):
        pass

    def settimeout(self, s):
        pass

    def accept(self):
        if not requests:
            raise OSError(110)
        c = Conn(requests.pop(0))
        c.settimeout = lambda s: None
        c.close = lambda: None
        return c, ("192.168.1.2", 5000)


fake_socket = types.ModuleType("socket")
fake_socket.socket = Server
fake_socket.SOL_SOCKET, fake_socket.SO_REUSEADDR = 1, 2
sys.modules["socket"] = fake_socket
write("wifi.json", json.dumps({"ssid": "home", "psk": "pw"}))
write("health.json", json.dumps({"boots": 6}))
g = load()
g["time"].sleep = lambda s: None
try:
    g["_rescue"](6)
    raise AssertionError("the rescue must restart")
except Reset:
    pass
assert requests == [] and json.load(open("health.json")) == {"boots": 0}

# A network it can't reach: gives up after JOIN_S with a disconnect() between attempts (none before the first), and
# restarts into the program with the count cleared, never held for ever (the MR 780, 2026-12-22)
class DeafSta(Sta):
    def __init__(self):
        Sta.__init__(self)
        self.calls = []

    def isconnected(self):
        return False

    def connect(self, ssid, psk=None):
        self.calls.append("connect")

    def disconnect(self):
        self.calls.append("disconnect")


deaf = DeafSta()
network.WLAN = lambda kind: deaf
clock = [0.0]
real_time = g["time"]
g["time"] = types.SimpleNamespace(time=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))
write("health.json", json.dumps({"boots": 7}))
requests[:] = [b"GET /rescue HTTP/1.1\r\n\r\n"]
try:
    g["_rescue"](7)
    raise AssertionError("the rescue must restart")
except Reset:
    pass
g["time"] = real_time
assert g["JOIN_S"] <= clock[0] < g["JOIN_S"] + 30, clock[0]
assert deaf.calls[0] == "connect" and deaf.calls[1] == "disconnect" and deaf.calls.count("connect") >= 8, deaf.calls
assert requests, "no server opened without the network"
assert json.load(open("health.json")) == {"boots": 0}

# On a weak supply (radio.json, left by wifi.py) the rescue waits, and holds the chip to the limit before it joins; a
# chip that refuses the limit is never sent to the network
class WeakSta(DeafSta):
    def isconnected(self):
        return "connect" in self.calls

    def active(self, on):
        self.calls.append(("active", clock[0]))

    def config(self, **kw):
        self.calls.append(kw)
        if refuse and "txpower" in kw:
            raise OSError(-1)


for refuse in (False, True):
    weak = WeakSta()
    network.WLAN = lambda kind: weak
    clock[0] = 100.0
    g["time"] = types.SimpleNamespace(time=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))
    write("radio.json", json.dumps({"max_dbm": 4, "pm": 0xA11142, "delay_s": 3}))
    try:
        ip = g["_join"]("home", "pw")
        assert not refuse and ip == "192.168.1.30"
    except OSError:
        assert refuse
    want = [("active", 103.0), {"pm": 0xA11142}, {"txpower": 4}]
    assert weak.calls == (want if refuse else want + ["connect"]), weak.calls
os.remove("radio.json")
g["time"] = real_time

# An error inside the rescue (here the Wi-Fi chip refusing to start): restarts, with the count already cleared, so the
# next power-up is the program's and never the rescue again (until 2026-12-22 the count stayed and it came back)
def broken_wlan(kind):
    raise OSError(-1)


network.WLAN = broken_wlan
write("wifi.json", json.dumps({"ssid": "home", "psk": "pw"}))
write("health.json", json.dumps({"boots": 5, "faults": 0}))
g["time"] = types.SimpleNamespace(time=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))
try:
    g["run"]()
    raise AssertionError("an error in the rescue must restart")
except Reset:
    pass
g["time"] = real_time
assert json.load(open("health.json")) == {"boots": 0}, "cleared before the rescue began"
# A start the update explains counts nothing (2026-12-23). Before, update A crashed (fault 1), the start that went
# back was fault 2, and a fix sent within the next minute was taken back on its first start, as the 3rd: "boot loop"
network.WLAN = None
CAUSE[0] = 3
for name in ("crash.txt",):
    if os.path.exists(name):
        os.remove(name)
write("old/ponte.py", "good")
write("ponte.py", "A")
write("health.json", json.dumps({"boots": 0}))
write("update.json", json.dumps({"state": "trial", "boots": 0, "version": "A"}))
assert boot(g, True) == "reset" and json.load(open("health.json")) == {"boots": 0}, "a new version's first start"
assert boot(g, True) == "reset" and read("ponte.py") == "good", "A crashed on trial: back"
assert json.load(open("update.json"))["state"] == "rolled_back"
assert json.load(open("health.json")).get("faults", 0) == 0, "going back is no fault of the version it goes back to"
write("ponte.py", "fix")
write("update.json", json.dumps({"state": "trial", "boots": 0, "version": "fix"}))
assert boot(g, False) == "running" and read("ponte.py") == "fix", "the fix runs: its first start is no 3rd fault"
assert json.load(open("update.json"))["state"] == "trial"
# going back (asked for, or a failed trial) clears the faults: they were the gone version's
write("health.json", json.dumps({"boots": 2, "faults": 2}))
write("update.json", json.dumps({"state": "rollback"}))
assert boot(g, False) == "running" and json.load(open("health.json")) == {"boots": 2, "faults": 0}
# and faults left at LOOP_ROLLBACK never take a new version back on the start the update itself brought
write("ponte.py", "newer")
write("health.json", json.dumps({"boots": 3, "faults": 3}))
write("update.json", json.dumps({"state": "trial", "boots": 0, "version": "newer"}))
assert boot(g, False) == "running" and read("ponte.py") == "newer"
# a start nothing explains still counts, as before
write("update.json", json.dumps({"state": "ok"}))
write("health.json", json.dumps({"boots": 0}))
assert boot(g, False) == "running" and json.load(open("health.json")) == {"boots": 1, "faults": 1}

print("all good")
