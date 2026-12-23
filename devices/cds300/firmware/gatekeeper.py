"""main.py and its guard, boot.py, changed over Wi-Fi (ota.py's /update/gate routes; tools/send.py --main).
Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

Apart from the program's updates, because main.py is what takes those back: here boot.py takes main.py back (its own
text says how). The order is the safety, and each step refuses to run before the one it stands on:

    1. the program: this version running, and one that knows this main.py in old/ too, so that a rollback of the
       program never leaves the new main.py with a program it can't work with
    2. boot.py, then a restart: GUARD in memory proves that it ran here
    3. main.py: the old one kept whole as main.old, the trial written, the new one put in place in one step
    4. confirm(), asked for by the computer that sent it, once the Pico is healthy; without it the old one comes back

Every file arrives as <name>.new and is compared by its sha256 before it takes a name that MicroPython runs.
"""

import json
import os

from flash import at, main_has, tell_main, told_main

GUARD_FILE = "main.json"        # the same names as boot.py
MAIN_OLD = "main.old"
FILES = ("boot.py", "main.py")
NEEDED = "gatekeeper.py"        # a program with this file tells main.py how it stands (flash.tell_main)


def staged(name):
    """The name a file waits under until install(): nothing runs it."""
    return name[:-3] + ".new"


def _there(path):
    try:
        os.stat(at(path))
        return True
    except OSError:
        return False


def state():
    """boot.py's record: "trial", "ok", "rolled_back"; None when main.py never went over Wi-Fi."""
    try:
        with open(at(GUARD_FILE)) as f:
            return json.load(f).get("state")
    except OSError:
        return None
    except (ValueError, AttributeError):
        return "damaged"


def _save(m):
    with open(at(GUARD_FILE), "w") as f:
        json.dump(m, f)


def report(sha):
    """What GET /update says of the two files; sha(path) is ota.py's."""
    return {"state": state(), "guarded": bool(main_has("GUARD")), "healthy": bool(told_main("healthy")),
            "boot.py": sha("boot.py") if _there("boot.py") else None,
            "previous": sha(MAIN_OLD) if _there(MAIN_OLD) else None}


def install(name, want, sha, copy):
    """Puts the received file in place when its sha256 is want. The caller restarts the Pico."""
    if name not in FILES:
        raise ValueError("%s is not one of %s" % (name, ", ".join(FILES)))
    new = staged(name)
    if not _there(new):
        raise ValueError("%s has not been received" % name)
    if state() == "trial":
        raise ValueError("main.py is on trial: confirm it or wait for it to go back")
    if not want or sha(new) != want:
        raise ValueError("%s on the flash is not the file that was sent" % name)
    if name == "main.py":
        if not main_has("GUARD"):
            raise ValueError("boot.py did not guard this start: send it first")
        if not _there("old/" + NEEDED) or not _there("old/.complete"):
            raise ValueError("the previous version kept in old/ doesn't know this main.py: send the program again")
        before = sha("main.py")
        copy("main.py", MAIN_OLD)
        if sha(MAIN_OLD) != before:
            raise OSError("main.old is not a true copy of main.py: nothing was changed")
        _save({"state": "trial", "boots": 0})
    os.rename(at(new), at(name))        # in one step (littlefs): the old file or the new one, never half of one


def confirm():
    """The new main.py stays (main.old too, for rollback()). Only once this start is healthy (wifi.py)."""
    if state() != "trial":
        raise ValueError("no main.py is on trial")
    if not told_main("healthy"):
        raise ValueError("not healthy yet: a minute on the home network first")
    tell_main("main", True)             # boot.py's timer asks this, not the flash
    _save({"state": "ok"})


def rollback():
    """boot.py puts main.old back at the next start. The caller restarts the Pico."""
    if not main_has("GUARD") or not _there(MAIN_OLD):
        raise ValueError("there is no previous main.py to go back to")
    _save({"state": "rollback"})
