"""Keeps the Pico's memory in one piece. Every bridge's program imports it before anything else.
Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

Left alone, MicroPython cleans the memory only when it is full. By then what stays (the program, compiled as it loads)
lies scattered between what was thrown away, and the free memory is all small holes: on 2026-12-23 the SP103 had over
200 KB free and could not start, for want of 16 KB in one piece. Cleaning every few KB keeps what stays together.

Measured with the program of 2026-12-24 on the emulator (firmware-base/emulator/), at the Pico's 446 KB, largest free
piece after 72 requests: 9 KB with no limit, 72 KB with 128 KB, 106 KB with 64 KB or 32 KB (SP103); 8, 91, 91 and 91 KB
(MR 780).
"""

import gc

START_BYTES = 16 * 1024         # while the program loads: compiling throws away the most (measured: starts in the least)
RUN_BYTES = 64 * 1024           # once it runs: the largest that keeps the piece whole (above)
# Chosen: the largest piece any program asks for is 32 KB (sniffer.py's ring, buslog.py, the MR 780's capture.py), and
# half as much again.
MIN_PIECE = 48 * 1024

piece = None                    # the largest free piece at the last measure(), for /wifi's health


def _limit(n):
    if hasattr(gc, "threshold"):        # not on the computer (tests)
        gc.threshold(n)


def running():
    """The program has loaded (wifi.py's task, on every bridge)."""
    gc.collect()
    _limit(RUN_BYTES)


def measure():
    """The largest free piece, to a sixteenth. Takes the memory for an instant: from the loop only, never from a GET."""
    global piece
    gc.collect()
    n = total = gc.mem_free() if hasattr(gc, "mem_free") else MIN_PIECE     # the computer has no such limit
    while n > 0:
        try:
            bytearray(n)
            break
        except MemoryError:
            n -= max(total // 16, 1)
    piece = max(n, 0)
    gc.collect()
    return piece


def enough():
    """False when this version leaves too little: the next start might not find its memory (ota.confirm())."""
    return measure() >= MIN_PIECE


def status():
    """For /wifi's health. piece is as last measured, a minute after the start."""
    return {"free": gc.mem_free() if hasattr(gc, "mem_free") else None, "piece": piece}


_limit(START_BYTES)
