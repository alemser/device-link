#!/usr/bin/env python3
"""main.py changed over Wi-Fi, on the computer: the guard (firmware/boot.py), the order of the steps
(firmware/gatekeeper.py, through ota.py's routes) and the whole of `tools/send.py --main` against a Pico played by
this file on localhost. The power cuts are in firmware-base/check_gate_on_micropython.py, on the Pico's file system.
Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    python3 tools/test_gate.py
"""

import __main__
import asyncio
import contextlib
import hashlib
import http.server
import importlib
import io
import json
import os
import sys
import tempfile
import threading
import types
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
FIRMWARE = os.path.join(HERE, "..", "firmware")
sys.path.insert(0, FIRMWARE)
sys.path.insert(0, HERE)

resets = []


class Timer:
    ONE_SHOT = 0
    made = []

    def __init__(self, period, mode, callback):
        self.period, self.callback, self.stopped = period, callback, False
        Timer.made.append(self)

    def deinit(self):
        self.stopped = True


sys.modules["machine"] = types.SimpleNamespace(reset=lambda: resets.append(1), Timer=Timer)
sys.print_exception = lambda e, f=None: None
answers = []


async def _reply(writer, obj, status="200 OK"):
    answers.append((status, obj))


async def _discard(req):
    pass


async def _read_some(req, n):
    return await req.reader.read(n)

sys.modules["web"] = types.SimpleNamespace(reply_json=_reply, discard=_discard, read_some=_read_some)
os.chdir(tempfile.mkdtemp())
import ota                              # noqa: E402
import flash                            # noqa: E402

with open(os.path.join(FIRMWARE, "boot.py")) as f:
    BOOT = f.read()
with open(os.path.join(FIRMWARE, "main.py"), "rb") as f:
    NEW = f.read()
OLD = b"# the old main.py\n"
fails = 0


def check(ok, what):
    global fails
    fails += not ok
    print("%-5s %s" % ("ok" if ok else "FAIL", what))


class Reader:
    def __init__(self, data):
        self.data = data

    async def read(self, n):
        out, self.data = self.data[:n], self.data[n:]
        return out


def ask(method, path, data=b""):
    path, _, query = path.partition("?")
    req = types.SimpleNamespace(method=method, path=path, reader=Reader(data), length=len(data),
                                query=dict(urllib.parse.parse_qsl(query)))
    asyncio.run(ota.handle(req, None))
    return answers[-1]


def refused(answer, words):
    return answer[0].startswith("400") and words in answer[1]["error"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(name):
    with open(name, "rb") as f:
        return f.read()


def write(name, data):
    with open(name, "wb") as f:
        f.write(data)


def start(told=True):
    """The Pico starts: boot.py if it is there (its names are main.py's too), then a main.py that keeps `told`."""
    for name in ("GUARD", "told", "_timer"):
        if hasattr(__main__, name):
            delattr(__main__, name)
    Timer.made.clear()
    resets.clear()
    g = {"__name__": "boot"}
    if os.path.exists("boot.py"):
        with contextlib.redirect_stdout(io.StringIO()):
            exec(read("boot.py").decode(), g)
        if "GUARD" in g:
            __main__.GUARD = g["GUARD"]
    if told:
        g["told"] = __main__.told = {}
    importlib.reload(ota)
    return g


def fresh():
    for name in ("main.json", "main.old", "main.new", "boot.py", "boot.new", "update.json"):
        if os.path.exists(name):
            os.remove(name)
    os.makedirs("old", exist_ok=True)
    write("main.py", OLD)
    write("old/gatekeeper.py", b"")
    write("old/.complete", b"")


def gate():
    return json.load(open("main.json"))["state"]


def on_trial():
    fresh()
    write("boot.py", BOOT.encode())
    start()
    ask("PUT", "/update/gate/main.py", NEW)
    return ask("POST", "/update/gate/main.py?sha256=" + sha(NEW))


# The order: nothing before what it stands on
fresh()
start()
check(refused(ask("PUT", "/update/main.py", NEW), "cannot be updated"), "main.py is no part of an ordinary update")
check(refused(ask("PUT", "/update/boot.py", b"x = 1\n"), "cannot be updated"), "nor boot.py")
check(refused(ask("DELETE", "/update/boot.py"), "cannot be deleted"), "and boot.py can't be deleted")
check(refused(ask("PUT", "/update/gate/secrets.py", b"x = 1\n"), "doesn't go this way"), "secrets.py goes no way")
check(ask("PUT", "/update/gate/main.py", NEW) == ("200 OK", {"file": "main.py", "sha256": sha(NEW)}), "received")
check(read("main.py") == OLD, "received, not in use")
want = "/update/gate/main.py?sha256=" + sha(NEW)
check(refused(ask("POST", want), "did not guard"), "no main.py before boot.py is seen running")
check(refused(ask("PUT", "/update/gate/main.py", b"def (\n"), "syntax error"), "one that can't be read: refused")
write("boot.py", BOOT.encode())
start()
check(__main__.GUARD == 1 and not Timer.made, "never on trial: the guard does nothing")
check(refused(ask("POST", want), "not been received"), "and the bad one was not kept")
ask("PUT", "/update/gate/main.py", NEW)
check(refused(ask("POST", "/update/gate/main.py?sha256=" + sha(OLD)), "not the file"), "the wrong sha256: refused")
check(refused(ask("POST", "/update/gate/main.py"), "not the file"), "none given: refused")
os.remove("old/gatekeeper.py")
check(refused(ask("POST", want), "send the program again"), "old/ from before all this: refused")
write("old/gatekeeper.py", b"")
write("update.json", b'{"state": "trial", "boots": 1}')
check(refused(ask("POST", want), "still on trial"), "the program on trial: refused")
os.remove("update.json")
check(read("main.py") == OLD and not os.path.exists("main.old"), "after all these, nothing has changed")
status = asyncio.run(ota.status())
check("boot.py" not in status["files"] and status["gate"]["boot.py"] == sha(BOOT.encode()),
      "boot.py told apart: the apps delete what the files list and the release doesn't have")

# On trial, confirmed
check(on_trial()[0] == "200 OK" and read("main.py") == NEW and read("main.old") == OLD and gate() == "trial",
      "in place, on trial, the old one kept")
g = start()
check([t.period for t in Timer.made] == [300000], "its first start: the timer runs")
check(refused(ask("POST", "/update/gate/confirm"), "not healthy"), "not confirmed before it is healthy")
check(refused(ask("POST", "/update/apply"), "nothing to apply"), "(an update: nothing sent)")
os.makedirs("new", exist_ok=True)
write("new/x.py", b"x = 1\n")
check(refused(ask("POST", "/update/apply"), "main.py is on trial"), "no program changes under a main.py on trial")
os.remove("new/x.py")
flash.tell_main("healthy", True)
check(ask("POST", "/update/gate/confirm") == ("200 OK", {"state": "ok"}), "healthy and asked for: confirmed")
Timer.made[0].callback(None)
check(not resets, "the timer lets it be")
start()
start()
check(read("main.py") == NEW and gate() == "ok" and not Timer.made, "it stays, start after start")
check(ask("POST", "/update/gate/rollback")[0] == "200 OK", "going back, when asked")
start()
check(read("main.py") == OLD and gate() == "rolled_back", "the old one is back")
check(refused(ask("POST", "/update/gate/rollback"), "no previous"), "and there is no other to go back to")

# On trial, never confirmed
on_trial()
g = start()
Timer.made[0].callback(None)
check(resets == [1], "nobody confirms: the timer restarts the Pico")
start()
check(read("main.py") == OLD and gate() == "rolled_back", "with the old one")
on_trial()
g = start(told=False)                   # main.py died before it made `told`
Timer.made[0].callback(None)
check(resets == [1], "a main.py that dies at once: the timer restarts the Pico all the same")
start()
check(read("main.py") == OLD, "with the old one")
on_trial()
write("main.json", b'{"sta')
start()
check(read("main.py") == OLD, "a broken main.json: the old one")

# An old main.py's timer, which reads the flash by a relative path, is stopped by the confirmation
fresh()
start(told=False)
__main__._timer = Timer(180000, 0, None)
write("update.json", b'{"state": "trial", "boots": 1}')
importlib.reload(ota)
check(not __main__._timer.stopped, "on trial under an old main.py: its timer runs")
ota.confirm()
check(__main__._timer.stopped, "confirmed: it is stopped")

# tools/send.py --main, whole, against a Pico on localhost
sys.modules["device"] = types.SimpleNamespace(NAME="pico")      # the base has no device of its own
import send                             # noqa: E402
real_sleep = send.time.sleep
send.time.sleep = lambda s: real_sleep(0.002)
send.WAIT_S, send.GUARD_S = 1, 1 - 90 + 1


class Pico(http.server.BaseHTTPRequestHandler):
    broken = False                      # the new main.py never gets healthy
    asks = 0
    piece = 150 * 1024                  # its largest free piece of memory

    def log_message(self, *a):
        pass

    def do(self):
        data = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        Pico.asks += 1
        if self.path == "/wifi":
            status, answer = "200 OK", {"health": {"memory": {"free": 200000, "piece": Pico.piece}}}
        else:
            status, answer = ask(self.command, self.path, data)
        body = json.dumps(answer).encode()
        self.send_response(int(status.split()[0]))
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        if answer.get("restarting"):
            start(told=read("main.py") == NEW)
        elif self.command == "GET" and read("main.py") == NEW and Pico.asks % 4 == 0:
            if not Pico.broken:
                flash.tell_main("healthy", True)
            else:
                start()

    do_GET = do_PUT = do_POST = do_DELETE = do


server = http.server.HTTPServer(("127.0.0.1", 0), Pico)
threading.Thread(target=server.serve_forever, daemon=True).start()
HOST = "127.0.0.1:%d" % server.server_port


def send_main():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        st = send.request(HOST, "GET", "/update")
        try:
            return send.send_main(HOST, st), out.getvalue()
        except SystemExit as e:
            return e.code, out.getvalue()


def programmed():
    fresh()
    for name, data in send.local_files(None).items():
        write(name, data)
    start(told=False)


fresh()
start(told=False)
check("Send the program first" in str(send_main()[0]), "send.py --main: the program first")
programmed()
for piece, why in ((9 * 1024, "9 KB free"), (None, "hasn't measured")):
    Pico.piece = piece
    check(why in str(send_main()[0]) and read("main.py") == OLD and not os.path.exists("boot.py"),
          "send.py --main: nothing goes to a Pico whose memory is short or not known (%s)" % why)
Pico.piece = 150 * 1024
ok, said = send_main()
check(ok is True and read("main.py") == NEW and gate() == "ok" and read("boot.py") == BOOT.encode(),
      "send.py --main: the guard, the new main.py, confirmed")
check(send_main()[1].startswith("Nothing changed"), "again: nothing to do")
programmed()
write("main.py", NEW)                   # put there over USB, without the guard: the MR 780's Pico, 2026-12-24
start(told=False)
ok, said = send_main()
check(ok is True and os.path.exists("boot.py") and read("boot.py") == BOOT.encode() and "guarded" in said
      and not os.path.exists("main.json") and not os.path.exists("main.old"),
      "main.py already there: the guard alone, and main.py not on trial")
programmed()
Pico.broken = True
ok, said = send_main()
check(ok is False and read("main.py") == OLD and "back on the old one" in said, "a bad main.py: the old one, and said")
server.shutdown()

print("\nall good" if not fails else "\n%d failure(s)" % fails)
sys.exit(1 if fails else 0)
