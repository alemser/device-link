"""Paths on the Pico's flash, always absolute; and what its root directory holds that can't be found.
Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

Why absolute (measured 2026-12-22, reproduced with MicroPython 1.29.0's own file system code:
firmware-base/repro_flash_names.py in the repository):

MicroPython builds every RELATIVE path ("settings.json.tmp") in one buffer shared by the whole file system
(extmod/vfs_lfsx.c, make_path()) and hands littlefs a pointer into it. On the Pico, a timer callback can run in the
middle of a file operation: rp2_flash.c lets pending callbacks run after every block it reads, erases or programs.
If that callback touches the file system in any way, even an `import time` (MicroPython looks for time.py and
time.mpy on the flash at every such statement), the buffer now holds the callback's path, and littlefs goes on with
it. The MR 780's settings were saved as a file named "time.mpy" that way, and the Pico died at `import time` on every
boot after.

Two rules, either of which alone prevents it:

  1. Nothing that runs in a timer callback touches the file system: no import statement, no open(), no os call
     (tools/test_timers.py checks every bridge's callbacks).
  2. Every path the program gives the file system is absolute: at("settings.json") is "/settings.json", which
     MicroPython passes to littlefs as it is, in memory of its own that no callback can change.

    open(at("settings.json.tmp"), "w")
"""

import os
import sys

ROOT = "/" if sys.implementation.name == "micropython" else ""     # on the computer (tests): the current folder


def at(path):
    """path on the flash, absolute. Already absolute: as it is."""
    return path if path.startswith("/") else ROOT + path


def main_has(name):
    """What main.py or boot.py (they share one module) keeps under name; None when it has no such thing."""
    try:
        import __main__
        return getattr(__main__, name, None)
    except Exception as e:
        print("main:", repr(e))


def tell_main(what, value):
    """Tells main.py, in memory, what its two timers wait for ("confirmed": the version on trial confirmed;
    "healthy": the boot got healthy) and boot.py's ("main": the main.py on trial confirmed), so that they needn't read
    the flash (rule 1). main.py keeps it in `told`; one from before 2026-12-22 has none, and its one timer reads the
    file by a relative path (above): it is stopped once the version confirmed, before it is due."""
    told = main_has("told")
    if isinstance(told, dict):
        told[what] = value
    elif what == "confirmed" and value:
        timer = main_has("_timer")
        if timer is not None:
            timer.deinit()


def told_main(what):
    """What tell_main() last said; None when nothing, or when main.py keeps no `told`."""
    told = main_has("told")
    return told.get(what) if isinstance(told, dict) else None


def unfound(folder=""):
    """Names the folder lists but that can't be found by name: the directory is damaged (a name written in the wrong
    place hides others). Nothing can be done to them by name; the cure is a reformat over USB."""
    out = []
    try:
        names = os.listdir(at(folder) or ".")
    except OSError:
        return [folder + "/"]
    for name in names:
        try:
            os.stat(at(folder + "/" + name if folder else name))
        except OSError:
            out.append(name)
    return out
