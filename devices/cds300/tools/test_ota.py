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

print("\nall good" if not fails else "\n%d failure(s)" % fails)
sys.exit(1 if fails else 0)
