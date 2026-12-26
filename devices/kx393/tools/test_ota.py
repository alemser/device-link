#!/usr/bin/env python3
"""Tests, on the computer, how the bridge receives an update's file (firmware/ota.py).
Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    python3 tools/test_ota.py
"""

import asyncio
import hashlib
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))
sys.modules["machine"] = types.SimpleNamespace(reset=lambda: None)
answers = []


async def _reply(writer, obj, status="200 OK"):
    answers.append((status, obj))


async def _discard(req):
    pass

async def _read_some(req, n):
    return await req.reader.read(n)

sys.modules["web"] = types.SimpleNamespace(reply_json=_reply, discard=_discard, read_some=_read_some)

import ota   # noqa: E402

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


def put(name, data, length=None):
    req = types.SimpleNamespace(method="PUT", path="/update/" + name, reader=Reader(data),
                                length=len(data) if length is None else length)
    asyncio.run(ota.handle(req, None))
    return answers[-1]


def no_memory(*a):
    raise MemoryError("memory allocation failed, allocating 16390 bytes")


os.chdir(tempfile.mkdtemp())
code = b"x = 1\n" * 3000
sha = hashlib.sha256(code).hexdigest()
check(put("vu.py", code) == ("200 OK", {"file": "vu.py", "sha256": sha}), "a good file: staged, with its sha256")
status, answer = put("bad.py", b"def (\n")
check(status.startswith("400") and "syntax error" in answer["error"] and os.listdir("new") == ["vu.py"],
      "a syntax error: refused and dropped")
status, answer = put("cut.py", b"x = 1\n", length=100)
check(status.startswith("400") and "incomplete" in answer["error"] and os.listdir("new") == ["vu.py"],
      "cut midway: refused and dropped")


class Stalls(Reader):
    """A client that sends part of the file and goes silent: web.read_some gives up."""

    async def read(self, n):
        if not self.data:
            raise asyncio.TimeoutError()
        return await Reader.read(self, n)


try:
    asyncio.run(ota.handle(types.SimpleNamespace(method="PUT", path="/update/half.py", reader=Stalls(b"x = 1\n"),
                                                 length=100), None))
except asyncio.TimeoutError:        # MicroPython's is no OSError: it goes up to web.py, which drops the client
    pass
check(os.listdir("new") == ["vu.py"], "the client went silent midway: no half file left in new/")
ota.compile = no_memory             # shadows the builtin inside ota.py
check(put("big.py", code) == ("200 OK", {"file": "big.py", "sha256": sha}) and "big.py" in os.listdir("new"),
      "no memory to check the syntax: still staged and answered, not a dropped connection")

ota.compile = compile


def post(action):
    req = types.SimpleNamespace(method="POST", path="/update/" + action, reader=Reader(b""), length=0)
    asyncio.run(ota.handle(req, None))
    return answers[-1]


# new/ that takes no file (2026-12-22, the MR 780: listed, ENOENT on every PUT): set aside and made again
small = b"y = 2\n"
for name in os.listdir("new"):
    os.remove("new/" + name)
os.rmdir("new")
open("new", "w").write("not a folder")                   # a file where the folder should be
check(post("cancel") == ("200 OK", {"staged": []}) and os.path.isdir("new") and os.listdir("stray") == ["new.0"],
      "cancel: a file named new set aside in stray/, new/ made again")
os.rmdir("new")
open("new", "w").write("again")
check(put("a.py", small)[0] == "200 OK" and os.listdir("new") == ["a.py"] and sorted(os.listdir("stray")) == ["new.0", "new.1"],
      "a PUT mends it too, and keeps the earlier one in stray/")
check(open("stray/new.0").read() == "not a folder", "what was set aside is kept as it was")
os.remove("new/a.py")
os.chmod("new", 0o500)                                   # listed as a folder, but takes no file (nor moves, here)
status, answer = put("b.py", small)
os.chmod("new", 0o700)
check(status == "200 OK" and os.listdir("new") == ["b.py"], "a folder that takes no file: set aside, made again")

# new/ that nothing mends (listed, and nothing can be done to it by name: a damaged directory): the update is
# received in the next folder, and applied from there
real_takes = ota._takes_files
ota._takes_files = lambda folder: folder != "new" and real_takes(folder)
post("cancel")                                           # an update starts: the folder is picked here, or at its first file
status, answer = put("c.py", small)
check(status == "200 OK" and ota.NEW == "new1" and os.listdir("new1") == ["c.py"], "new/ unusable: received in new1/")
check(asyncio.run(ota.status())["staged"] == ["c.py"], "and the status lists what is there")
check(put("c2.py", small)[0] == "200 OK" and sorted(os.listdir("new1")) == ["c.py", "c2.py"] and os.listdir("new") == [],
      "the next file goes to the same folder: an update is never split over two")
ota._takes_files = lambda folder: False                  # the folder stops taking files midway
status, answer = put("c3.py", small)
check(status == "400 Bad Request" and "midway" in answer["error"] and sorted(os.listdir("new1")) == ["c.py", "c2.py"]
      and not os.path.exists("stray/new1.0"), "refused in words, and what was received is not moved away")
ota._takes_files = lambda folder: folder != "new" and real_takes(folder)
ota.unfound = lambda: ["new"]                            # new/ listed and not found, nothing else wrong
open("c.py", "w").write("y = 1\n")
status, answer = post("apply")
check(status == "200 OK" and sorted(answer["files"]) == ["c.py", "c2.py"] and open("c.py").read() == small.decode()
      and os.path.exists("c2.py") and os.listdir("new1") == [], "applied from new1/, whole: %r" % (answer,))
ota._save({"state": "ok"})
os.remove("c.py")
os.remove("c2.py")
ota._takes_files = lambda folder: False
status, answer = put("d.py", small)
check(status == "400 Bad Request" and "USB" in answer["error"], "no folder at all takes a file: refused, in words")
ota._takes_files = real_takes
import flash                                             # noqa: E402
ota.unfound = flash.unfound
check(post("cancel") == ("200 OK", {"staged": []}) and ota.NEW == "new" and os.listdir("new1") == [],
      "cancel empties every one of them and goes back to new/ once it works")
check(asyncio.run(ota.status())["damaged"] == [], "a sound flash: nothing listed that can't be found")

# A damaged directory (names listed that can't be found): nothing is applied, the bridge stays as it runs
check(put("e.py", small)[0] == "200 OK", "staged")
ota.unfound = lambda: ["settings.json", "new"]
status, answer = post("apply")
check(status == "400 Bad Request" and "settings.json" in answer["error"] and "reformat" in answer["error"]
      and os.listdir("new") == ["e.py"] and not os.path.exists("e.py"), "apply refused on a damaged directory")
ota.unfound = flash.unfound
check(post("cancel")[0] == "200 OK", "cancelled")

# Every path is absolute on the Pico (flash.py): "/x" there, the current folder here
check(flash.at("/a/b.py") == "/a/b.py" and flash.at("x.json") == flash.ROOT + "x.json" and flash.ROOT == "",
      "at(): an absolute path as it is")
flash.ROOT = "/"
check(flash.at("settings.json") == "/settings.json" and flash.at("") == "/" and ota._path("new", "a.py") == "/new/a.py"
      and ota._path("", "a.py") == "/a.py", "on the Pico every path starts at the root")
flash.ROOT = ""

# main.py's timers are told in memory (flash.tell_main): nothing for them to read on the flash
import __main__                                          # noqa: E402
__main__.told = {}
ota.tell_main("confirmed", False)
check(__main__.told == {"confirmed": False}, "main.py told, when it has `told`")
# ... by the program itself: a trial says "not confirmed" as ota.py loads, and confirm() says it is
import importlib                                         # noqa: E402
for strange in ("12", "[]", "null", '"x"', "{"):         # update.json can hold anything: ota.py must still load
    open("update.json", "w").write(strange)
    importlib.reload(ota)
    check(__main__.told == {"confirmed": True} and not ota.in_trial(), "update.json = %s: read as no trial" % strange)
ota._save({"state": "trial", "boots": 1})
importlib.reload(ota)
check(__main__.told == {"confirmed": False}, "on trial: main.py's timer is told so as ota.py loads")
ota.confirm()
check(__main__.told == {"confirmed": True} and ota._marker()["state"] == "ok", "confirm() tells main.py")
del __main__.told
ota.tell_main("confirmed", True)                         # a main.py from before: nothing happens, nothing breaks

# Apply: old/ copied whole and marked .complete, "applying" while the files are swapped, "trial" only once they all are
for name in os.listdir("new"):
    os.remove("new/" + name)
open("ponte.py", "w").write("running = 1\n")
saved = []
real_save = ota._save
ota._save = lambda m: (saved.append((dict(m), sorted(os.listdir()))), real_save(m))
check(put("ponte.py", b"running = 2\n")[0] == "200 OK", "the new file staged")
status, answer = post("apply")
ota._save = real_save
check(status == "200 OK" and answer["state"] == "trial" and answer["version"], "applied: on trial, with its version")
check(os.path.exists("old/.complete") and open("old/ponte.py").read() == "running = 1\n", "old/ whole and marked")
check([(m["state"], m.get("applying")) for m, _ in saved] == [("trial", True), ("trial", None)],
      "a trial marked applying before the swap, a plain trial after: %r" % saved)
check(open("ponte.py").read() == "running = 2\n" and ota._marker()["state"] == "trial", "the new file in place")

# A version that leaves too little memory in one piece is never confirmed (2026-12-23, the SP103: confirmed at the edge,
# and the next start found no memory)
ota.room.enough = lambda: False
ota.confirm()
check(ota.in_trial(), "too little memory: stays on trial, and main.py takes it back")
ota.room.enough = lambda: True
ota.confirm()
check(not ota.in_trial(), "enough: confirmed")

print("\nall good" if not fails else "\n%d failure(s)" % fails)
sys.exit(1 if fails else 0)
