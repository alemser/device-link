#!/usr/bin/env python3
"""Tests, on the computer, what keeps the Pico's memory in one piece (firmware/room.py) and that the program starts
with it. What the program needs on a real Pico's memory is measured by firmware-base/emulator/.
Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    python3 tools/test_room.py
"""

import ast
import gc
import os
import sys

FIRMWARE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "firmware")
sys.path.insert(0, FIRMWARE)

limits = []
hole = 200 * 1024                       # the largest piece the fake Pico can give
gc.threshold = limits.append            # MicroPython's
gc.mem_free = lambda: 230 * 1024

import room   # noqa: E402

fails = 0


def check(ok, what):
    global fails
    fails += not ok
    print("%-5s %s" % ("ok" if ok else "FAIL", what))


def pico_bytearray(n):
    if n > hole:
        raise MemoryError
    return b""


room.bytearray = pico_bytearray

check(limits == [room.START_BYTES], "importing it is enough: the memory is cleaned as the program loads")
room.running()
check(limits[-1] == room.RUN_BYTES, "and goes on being cleaned once the program runs")
check(room.status()["piece"] is None, "nothing measured yet: null in /wifi")
got = room.measure()
check(hole - gc.mem_free() // 16 <= got <= hole, "the largest free piece, to a sixteenth")
check(room.status() == {"free": 230 * 1024, "piece": got}, "/wifi tells both")
check(room.enough(), "a whole memory is enough")
hole = 9 * 1024                         # the SP103 on 2026-12-23: plenty free, in small holes
check(not room.enough(), "plenty free but in small holes is not enough")
hole = 0
check(room.measure() == 0, "no piece at all ends too")


def first_import(name):
    """The project's modules this one imports as it loads, in order."""
    with open(os.path.join(FIRMWARE, name)) as f:
        tree = ast.parse(f.read())
    nodes = [n for top in tree.body for n in ([top] + (top.body if isinstance(top, ast.Try) else []))]
    names = [a.name for n in nodes if isinstance(n, ast.Import) for a in n.names]
    names += [] if names else [n.module for n in nodes if isinstance(n, ast.ImportFrom)]
    return [n for n in names if os.path.exists(os.path.join(FIRMWARE, n + ".py"))]


if os.path.exists(os.path.join(FIRMWARE, "ponte.py")):      # a device's copy; the base has no program
    at = "ponte.py"
    order = first_import(at)
    while order and order[0] in ("escuta", "proxy"):        # the SP103's names for its program
        at = order[0] + ".py"
        order = first_import(at)
    if order and order[0] == "hold" and "import hold  " in open(os.path.join(FIRMWARE, at)).read():
        order = order[1:]                                   # the MR 780's pins, before anything else (hold.py)
    check(order[:1] == ["room"], "%s imports room before the rest of the program" % at)

print("\n%s" % ("ALL OK" if not fails else "%d FAILED" % fails))
sys.exit(bool(fails))
