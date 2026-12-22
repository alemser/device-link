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

sys.modules["web"] = types.SimpleNamespace(reply_json=_reply, discard=_discard)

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

print("\nall good" if not fails else "\n%d failure(s)" % fails)
sys.exit(1 if fails else 0)
