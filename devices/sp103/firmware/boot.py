"""The guard of main.py: MicroPython runs this file at every start, before main.py.
Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

main.py takes a bad version of the program back, but nothing could take back a bad main.py: that is what this file is
for, and all it does. gatekeeper.py keeps the old one as main.old and puts the new one on trial:

    main.json = {"state": "trial", "boots": 0}
    1st start: boots becomes 1, and a timer restarts the Pico after GUARD_S unless told["main"] was set
       (gatekeeper.confirm(): on the home network, healthy, and asked for by the computer that sent it)
    any later start still on "trial", or "rollback" (asked for): main.old becomes main.py again
So a main.py that crashes, hangs or never reaches the network is gone by the next start, whether the timer brought it
or someone cutting the device's power.

Kept small on purpose, and nothing in it may stop main.py from running: an error here is printed and passed over. Like
main.py it uses no other file of the project. It shares its names with main.py (MicroPython runs both in __main__).
"""

import sys

# The built-ins, never a file on the flash that has the name of one (main.py says why, at its own imports).
_BOOT_PATH = sys.path[:]
sys.path[:] = [p for p in _BOOT_PATH if p.startswith(".frozen")]
try:
    import os
    import json
    import machine
finally:
    sys.path[:] = _BOOT_PATH

GUARD = 1                       # gatekeeper.py takes a main.py only when this start was guarded
GUARD_S = 300                   # chosen: healthy takes a minute on the network (wifi.py), joining it up to two more
GUARD_FILE = "main.json"
MAIN_OLD = "main.old"
_guard_timer = None             # kept here so the garbage collector doesn't free it


def _at(path):
    """path on the flash, absolute (flash.py says why)."""
    return ("/" if sys.implementation.name == "micropython" else "") + path


def _guard_over(t):
    """The timer: reads memory only (a callback never touches the flash). told is main.py's; none if it died early."""
    if not globals().get("told", {}).get("main"):
        machine.reset()


def _guard_save(m):
    with open(_at(GUARD_FILE), "w") as f:
        json.dump(m, f)


def _guard():
    global _guard_timer
    try:
        with open(_at(GUARD_FILE)) as f:
            m = json.load(f)
        state, boots = m.get("state"), m.get("boots", 0)
    except OSError:
        return                          # never on trial
    except (ValueError, AttributeError):
        state, boots = "trial", 1       # half written: only a trial's start or end writes it, so go back if we can
    if state == "trial" and boots == 0:
        _guard_save({"state": "trial", "boots": 1})
        _guard_timer = machine.Timer(period=GUARD_S * 1000, mode=machine.Timer.ONE_SHOT, callback=_guard_over)
    elif state in ("trial", "rollback"):
        if MAIN_OLD in os.listdir(_at("") or "."):      # gone: a start before this one put it back, and was cut
            os.rename(_at(MAIN_OLD), _at("main.py"))    # littlefs replaces main.py in one step
        _guard_save({"state": "rolled_back"})
        print("boot: the previous main.py is back")


try:
    _guard()
except Exception as e:
    sys.print_exception(e)
