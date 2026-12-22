#!/usr/bin/env python3
"""Tests tasktime.timed on the computer, driven as MicroPython's asyncio drives a task: send(None), the values a
coroutine yields passed through, a cancellation thrown in, the result at the end.

    python3 tools/test_tasktime.py
"""

import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

NOW = [0]
time.ticks_us = lambda: NOW[0]
time.ticks_diff = lambda a, b: a - b

import tasktime     # noqa: E402


def work():
    got = []
    for ms in (3, 250, 1):
        NOW[0] += ms * 1000
        got.append((yield ms))
    return got


t = tasktime.timed("w", work())
assert t.send(None) == 3
assert t.send("a") == 250
assert t.send("b") == 1
try:
    t.send("c")
    raise AssertionError("should end")
except StopIteration as e:
    assert e.value == ["a", "b", "c"], e.value
assert tasktime.STATS["w"] == [4, 254000, 250000], tasktime.STATS["w"]


class Cancelled(Exception):
    pass


def loop():
    try:
        while True:
            NOW[0] += 2000
            yield None
    except Cancelled:
        NOW[0] += 1000
        raise


t = tasktime.timed("l", loop())
t.send(None)
t.send(None)
try:
    t.throw(Cancelled())
    raise AssertionError("should raise")
except Cancelled:
    pass
assert tasktime.STATS["l"] == [3, 5000, 2000], tasktime.STATS["l"]

p = open(os.path.join(HERE, "..", "firmware", "ponte.py")).read()
assert p.count("asyncio.create_task(") == p.count("asyncio.create_task(timed(") + 0, "every task timed"
print("all good")
