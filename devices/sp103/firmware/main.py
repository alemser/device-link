"""Runs by itself every time the Pico starts (MicroPython runs main.py at boot).

This file belongs to the shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

The program is the bridge (each project's ponte.py). To stop it and get back to the computer, use mpremote: it
interrupts the program (Ctrl-C) before each command.

This file is the "gatekeeper": whatever happens to the program, the Pico must come back on the network, where it can
be mended. So it uses NO other file of the project and can only be replaced over USB (ota.py refuses it).

Updates over Wi-Fi (ota.py, tools/send.py, the device's app):

    update.json = {"state": "trial", "boots": 0}   a new version, still on trial
    1st boot of the new version: boots becomes 1 and a timer gives the program TRIAL_S seconds to call
       ota.confirm() (state becomes "ok"). If it doesn't, the Pico restarts.
    Next boot still on "trial" (hung, crashed or the timer ran out): go back.
    "rollback" (asked for by send.py or the app): go back too.
Going back = copying back the old/ folder (the whole previous version, kept by ota.py).

Boots that never got healthy, whatever the version (health.json; 2026-12-22: a confirmed version stopped coming back
and nothing here went back, since it was no longer on trial):

    every boot counts one, and a "fault" too unless the power brought it (a crash, a hang, the watchdog); wifi.py
    clears both once the Pico has been on the home network for a minute, or has run for 10 minutes (the router may
    be off: that is no fault of the program's)
    LOOP_ROLLBACK faults in a row: go back to old/, as a failed trial does. Power cycles alone never do: on
    2026-12-22 the owner's six to start the rescue would have taken a confirmed version back
    LOOP_RESCUE boots in a row: the rescue (below) instead of the program; the owner switching the device off and on,
    about 20 s on each time, counts, so he can bring it on
    and a program that hangs before the watchdog runs restarts after BOOT_DEADLINE_S, so a hang counts too
    a start the update explains counts nothing: a new version's first start (ota.py restarted the Pico), and the
    start that goes back to old/, which also clears the faults: they were the gone version's. Until 2026-12-23
    these counted, and a fix sent soon after a failed update was taken back on its first start ("boot loop")

An update the power cut while it was applied ("applying": true in update.json) goes back to old/ at the next boot.

The rescue: only this file runs. It joins the home network (wifi.json, else secrets.py) and answers, on port 80:

    GET  /rescue               {"rescue": true, "boots", "files": [...], "crash": the last traceback}
    PUT  /rescue/<name>.py     writes the file (never main.py or secrets.py)
    POST /rescue/done          clears the count and restarts into the program
The count is cleared as the rescue starts, and it runs under a watchdog: whatever happens in it (no network within
JOIN_S, RESCUE_S without a request, an error, a hang), the next start is the program's.
tools/send.py --rescue sends the whole firmware/ folder this way.

Two rules about the flash, here and in every file of a bridge (flash.py tells the whole story; this file can't import
it, it uses no other file):

    Every path is absolute (_at()). MicroPython builds a relative path in one buffer the whole file system shares,
    and a timer callback that touches the file system in the middle of a file operation (they do run there) leaves
    its own path in it: on 2026-12-22 the MR 780's settings were written under the name "time.mpy" that way.
    No timer callback touches the file system. The two timers below ask the program (confirmed(), healthy(): it
    tells this file through __main__), and read a file only when an older program runs that doesn't tell: then by
    an absolute path, which leaves the buffer alone.
"""

import sys

# The built-ins first, whatever is on the flash: on 2026-12-22 a file written as "time.mpy" stood in for the time
# module, main.py died at "import time" on every boot, before any of the rest below, and the Pico was lost until it
# was read over USB. With the flash off sys.path for these imports they are always MicroPython's own; _stray() then
# moves such files aside, so the program's imports are safe too.
_PATH = sys.path[:]
sys.path[:] = [p for p in _PATH if p.startswith(".frozen")]
import os           # noqa: E402
import json         # noqa: E402
import time         # noqa: E402
import machine      # noqa: E402
sys.path[:] = _PATH

ROOT = "/" if sys.implementation.name == "micropython" else ""     # on the computer (tests): the current folder

# What the program tells this file, in memory: ota.confirm() sets told["confirmed"], wifi.py sets told["healthy"]
# (both through `import __main__`). The timers read these, not the flash.
told = {}


def _at(path):
    """path on the flash, absolute (see the top of the file)."""
    return path if path.startswith("/") else ROOT + path


def _ls(folder=""):
    return os.listdir(_at(folder) or ".")       # "." only on the computer

MARKER = "update.json"
STRAY = "stray"                 # where _stray() moves what must not be on the root
# The built-in modules the bridges import: a file of the same name on the root would stand in for them.
BUILTINS = ("array", "asyncio", "binascii", "collections", "errno", "gc", "hashlib", "io", "json", "machine", "math",
            "micropython", "network", "os", "random", "re", "rp2", "select", "socket", "struct", "sys", "time")
OLD = "old"
COMPLETE = ".complete"          # old/.complete: ota.py copied the whole running version there (the same name)
WDT_MS = 8000                   # the rescue's watchdog: a hang anywhere in it restarts the Pico
HEALTH = "health.json"          # wifi.py writes {"boots": 0} here once the Pico is healthy (the same name)
CRASH = "crash.txt"
RADIO = "radio.json"            # wifi.py leaves a weak supply's radio limits here (the same name)
LOCKED = ("main.py", "secrets.py")
TRIAL_S = 180                   # time for the new version to prove healthy (see ponte.py)
LOOP_ROLLBACK = 3
LOOP_RESCUE = 6
BOOT_DEADLINE_S = 720           # longer than wifi.py's 10 minutes: a program that runs is never cut short
RESCUE_S = 1800
JOIN_S = 180                    # the rescue's time to reach the network; then back to the program
_timers = []                    # kept here so the garbage collector doesn't free them


def _read(path):
    """The file's JSON object, or None: missing, broken, or anything but an object (the flash can hold anything)."""
    try:
        with open(_at(path)) as f:
            got = json.load(f)
    except (OSError, ValueError):
        return None
    return got if isinstance(got, dict) else None


def _save(path, m):
    with open(_at(path), "w") as f:
        json.dump(m, f)


def _restore():
    """Puts back the version kept in old/. Safe to repeat (if the power goes midway). Files only the new version had
    are deleted only when old/ is known whole (COMPLETE, written last by ota.py): a partial old/ must never take the
    program's files away."""
    listed = _ls(OLD)
    old = [n for n in listed if n.endswith(".py")]
    if COMPLETE in listed:
        for name in _ls():
            if name.endswith(".py") and name not in LOCKED and name not in old:
                os.remove(_at(name))        # a file that only existed in the new version
    buf = bytearray(1024)
    for name in old:
        if name in LOCKED:
            continue
        with open(_at(OLD + "/" + name), "rb") as src, open(_at(name), "wb") as dst:
            while True:
                n = src.readinto(buf)
                if not n:
                    break
                dst.write(buf[:n])


def _has_old():
    try:
        return any(n.endswith(".py") for n in _ls(OLD))
    except OSError:
        return False


def _check_update():
    """Acts on update.json. Returns what this start is when the update explains it: "trial" (a new version's
    first start) or "back" (this start went back to the previous version); else None."""
    m = _read(MARKER)
    if not m:
        return None
    state = "applying" if m.get("applying") else m.get("state")
    if state in ("rollback", "applying") or (state == "trial" and m.get("boots", 0) >= 1):
        why = (m.get("why") or "requested" if state == "rollback" else
               "the power went while the update was applied" if state == "applying" else
               "the new version did not confirm")
        print("update: going back to the previous version (%s)" % why)
        _restore()
        _save(MARKER, {"state": "rolled_back", "why": why, "version": m.get("version")})
        return "back"
    elif m.get("state") == "trial":
        m["boots"] = 1
        _save(MARKER, m)
        print("update: new version on trial, %d s to confirm" % TRIAL_S)

        _timers.append(machine.Timer(period=TRIAL_S * 1000, mode=machine.Timer.ONE_SHOT, callback=_trial_over))
        return "trial"
    return None


def _trial_over(t):
    """The trial's timer: a version that didn't confirm restarts, and the next boot goes back."""
    if not confirmed():
        machine.reset()


def _boot_over(t):
    """The boot's timer: a program that never got healthy restarts, so the hang counts as a boot."""
    if not healthy():
        machine.reset()


def confirmed():
    """The version on trial confirmed. In memory when the program tells (ota.py, since 2026-12-22); an older program
    doesn't, and only then is the file read: by an absolute path (see the top of the file)."""
    if "confirmed" in told:
        return told["confirmed"]
    return (_read(MARKER) or {}).get("state") != "trial"


def healthy():
    """The program got healthy this boot (wifi.py cleared the count). As confirmed(): the file only when an older
    program runs."""
    if "healthy" in told:
        return told["healthy"]
    return (_read(HEALTH) or {}).get("boots", 0) == 0


def _power_on():
    """This boot came from the power coming on (not a crash, a hang, the watchdog or machine.reset()). Not known:
    False, so the boot counts as a fault."""
    try:
        return machine.reset_cause() == machine.PWRON_RESET
    except Exception:
        return False


def _count_boot(explained=None):
    """This boot, counted: (boots, faults) in a row that never got healthy, this one included. Faults leave out the
    boots the power brought: the owner switching the device off and on is no fault of the version's.
    explained (_check_update()): a start the update itself brought counts nothing, and going back clears the
    faults."""
    h = _read(HEALTH) or {}
    if explained:
        boots, faults = h.get("boots", 0), 0 if explained == "back" else h.get("faults", 0)
        if faults != h.get("faults", 0):
            _save(HEALTH, {"boots": boots, "faults": faults})
        return boots, faults
    boots = h.get("boots", 0) + 1
    faults = h.get("faults", 0) + (0 if _power_on() else 1)
    _save(HEALTH, {"boots": boots, "faults": faults})
    return boots, faults


def _boot_loop(faults):
    """Too many faults in a row (crashes, hangs) without getting healthy: go back to old/ once, on the
    LOOP_ROLLBACK-th. Power cycles alone never take a confirmed version back. "rollback" is written first, so a cut
    midway is finished by the next boot's _check_update()."""
    if faults == LOOP_ROLLBACK and _has_old():
        print("health: %d faults without coming up, going back to the previous version" % faults)
        m = _read(MARKER) or {}
        _save(MARKER, {"state": "rollback", "why": "boot loop", "version": m.get("version")})
        _restore()
        _save(MARKER, {"state": "rolled_back", "why": "boot loop", "version": m.get("version")})


def _deadline():
    """A program that hangs before its watchdog runs restarts too, so the hang counts as a boot."""
    _timers.append(machine.Timer(period=BOOT_DEADLINE_S * 1000, mode=machine.Timer.ONE_SHOT, callback=_boot_over))


# -- the rescue: only this file, the home network and four routes ----------------------------------------------------

def _network():
    net = _read("wifi.json")
    if net and net.get("ssid"):
        return net["ssid"], net.get("psk", "")
    try:
        import secrets
        return secrets.WIFI_SSID, getattr(secrets, "WIFI_PASSWORD", "")
    except Exception:                   # missing, incomplete, or not even Python
        return None, None


def _nap(s, feed):
    """time.sleep(s), feeding the rescue's watchdog every half second."""
    end = time.time() + s
    while time.time() < end:
        feed()
        time.sleep(0.5)


def _join(ssid, psk, feed=lambda: None):
    """The home network's address, or None after JOIN_S. Until 2026-12-22 this tried for ever, connect() after
    connect() with no disconnect() between, and the MR 780's Pico sat in a rescue that never reached the network,
    coming back to it at every power-up. Joins as wifi.py does: no power saving (answers at once)."""
    import network
    limits = _read(RADIO) or {}         # a bridge on a weak supply (wifi.py, max_dbm): the rescue holds to it too
    if limits.get("delay_s"):
        _nap(limits["delay_s"], feed)
    sta = network.WLAN(network.STA_IF)
    sta.active(True)
    try:
        sta.config(pm=limits.get("pm", 0xA11140))
    except Exception:
        pass
    if limits.get("max_dbm") is not None:
        sta.config(txpower=limits["max_dbm"])       # an error ends the rescue: never on the air above the limit
    start = time.time()
    first = True
    while not sta.isconnected() and time.time() - start < JOIN_S:
        if not first:                   # not before the first: with the chip just up, it makes the attempt fail
            try:
                sta.disconnect()
            except Exception:
                pass
        first = False
        try:
            sta.connect(ssid, psk) if psk else sta.connect(ssid)
        except Exception as e:
            sys.print_exception(e)
        t0 = time.time()
        while not sta.isconnected() and time.time() - t0 < 20 and time.time() - start < JOIN_S:
            feed()
            time.sleep(0.5)
    return sta.ifconfig()[0] if sta.isconnected() else None


def _valid(name):
    return (name.endswith(".py") and name not in LOCKED and 3 < len(name) < 40
            and all(c.isalpha() or c.isdigit() or c in "_." for c in name))


def _answer(conn, status, body):
    data = json.dumps(body).encode()
    conn.send(("HTTP/1.0 %s\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n"
               % (status, len(data))).encode())
    conn.send(data)


def _serve(conn, boots, feed=lambda: None):
    """One request. True when the program should start again."""
    f = conn.makefile("rb")
    line = f.readline().decode().split()
    if len(line) < 2:
        return False
    method, path = line[0], line[1]
    length = 0
    while True:
        h = f.readline()
        if not h or h in (b"\r\n", b"\n"):
            break
        k, _, v = h.decode().partition(":")
        if k.strip().lower() == "content-length":
            length = int(v.strip())
    if method == "GET" and path == "/rescue":
        try:
            with open(_at(CRASH)) as c:
                crash = c.read()
        except OSError:
            crash = None
        _answer(conn, "200 OK", {"rescue": True, "boots": boots, "files": sorted(_ls()), "crash": crash})
    elif method == "PUT" and path.startswith("/rescue/") and _valid(path[8:]):
        left = length
        with open(_at(path[8:]), "wb") as out:
            while left > 0:
                chunk = f.read(min(1024, left))
                if not chunk:
                    break
                out.write(chunk)
                left -= len(chunk)
                feed()
        _answer(conn, "200 OK" if left == 0 else "400 Bad Request", {"name": path[8:], "bytes": length - left})
    elif method == "POST" and path == "/rescue/done":
        _save(HEALTH, {"boots": 0})
        _answer(conn, "200 OK", {"restarting": True})
        return True
    else:
        _answer(conn, "404 Not Found", {"error": "the Pico is in rescue: GET /rescue"})
    return False


def _watchdog():
    """The rescue's watchdog, fed by its loops: a hang anywhere in it (the Wi-Fi chip, a socket) restarts the Pico.
    A () -> None that feeds it; a no-op where there is none."""
    try:
        return machine.WDT(timeout=WDT_MS).feed
    except Exception:
        return lambda: None


def _rescue(boots):
    """Only this file, for at most JOIN_S to reach the network and RESCUE_S without a request; then the program.

    The count is cleared FIRST: a rescue that fails in any way (an error, a hang, a cut) costs one boot, and the next
    power-up runs the program. Until 2026-12-22 the count was cleared at its end, so a rescue that never ended came
    back at every power-up."""
    import socket
    feed = _watchdog()
    try:
        _save(HEALTH, {"boots": 0})
    except Exception as e:
        sys.print_exception(e)
    print("health: %d boots without coming up: rescue, the program does not start" % boots)
    ssid, psk = _network()
    ip = _join(ssid, psk, feed) if ssid else None
    if not ssid:
        print("rescue: no network saved")
        _nap(RESCUE_S, feed)
    elif ip is None:
        print("rescue: not on the network after %d s: back to the program" % JOIN_S)
    else:
        print("rescue: http://%s/rescue" % ip)
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", 80))
        s.listen(2)
        s.settimeout(2)
        last = time.time()
        while time.time() - last < RESCUE_S:
            feed()
            try:
                conn, _ = s.accept()
            except OSError:
                continue
            last = time.time()
            try:
                conn.settimeout(3)          # under the watchdog's 8 s between two chunks
                done = _serve(conn, boots, feed)
            except Exception as e:
                sys.print_exception(e)
                done = False
            finally:
                conn.close()
            if done:
                break
    _nap(1, feed)
    machine.reset()


def _stray():
    """Moves aside (to stray/) what must never be on the root: any .mpy (the bridges are .py only) and a file named
    as a built-in module. Kept, not deleted: it may tell what went wrong."""
    names = [n for n in _ls() if n.endswith(".mpy") or n in BUILTINS or
             (n.endswith(".py") and n[:-3] in BUILTINS)]     # a folder named as a built-in stands in for it too
    if not names:
        return
    try:
        os.mkdir(_at(STRAY))
    except OSError:
        pass
    for name in names:
        print("main: %s would stand in for a built-in module: moved to %s/" % (name, STRAY))
        try:
            os.remove(_at(STRAY + "/" + name))
        except OSError:
            pass
        try:
            os.rename(_at(name), _at(STRAY + "/" + name))
        except OSError as e:            # one that can't be moved must not keep the others where they are
            print("main: %s stays: %s" % (name, e))


def run():
    try:
        _stray()
    except Exception as e:
        sys.print_exception(e)
    explained = None
    try:
        explained = _check_update()
    except Exception as e:
        sys.print_exception(e)          # no old/ or a flash problem: carry on with what there is
    boots = 1
    try:
        boots, faults = _count_boot(explained)
        if not explained:               # only a start that counted a fault can be the LOOP_ROLLBACK-th
            _boot_loop(faults)
    except Exception as e:
        sys.print_exception(e)
    if boots >= LOOP_RESCUE:
        try:
            _rescue(boots)
        except Exception as e:          # never left standing: an error in the rescue restarts into the program
            sys.print_exception(e)
        machine.reset()
    _deadline()
    try:
        import ponte                    # noqa: F401  (the program runs when imported)
    except Exception as e:
        # Any error: show it and try again in 30 s. The restart counts as a boot (health.json), and on a version on
        # trial it makes _check_update() go back to the previous one.
        sys.print_exception(e)
        try:                            # kept for /wifi's health ("last_crash") and the rescue
            with open(_at(CRASH), "w") as f:
                sys.print_exception(e, f)
        except Exception:
            pass
        time.sleep(30)                  # with the watchdog running (wifi.py) the Pico restarts sooner, by itself
        machine.reset()


if not globals().get("__test__"):      # tools/test_main.py runs the pieces on the computer
    run()
