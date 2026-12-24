"""Firmware update over Wi-Fi, with automatic rollback (docs/contract-v2.md). No password: home LAN only.

Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    GET    /update            state: version, files (sha256), staged files, tried (the last update's version)
    PUT    /update/<name>.py  receives a file into new/ (checks its syntax, memory allowing)
    DELETE /update/<name>.py  marks a file for deletion at the next apply
    POST   /update/cancel     drops what was received and not applied
    POST   /update/apply      keeps the running version in old/, applies new/, restarts
    POST   /update/rollback   goes back to the version in old/ and restarts

    main.py and boot.py, apart from the rest (gatekeeper.py says how, and why in that order):
    PUT    /update/gate/<name>          receives one of the two; nothing runs it yet
    POST   /update/gate/<name>?sha256=  puts it in place and restarts
    POST   /update/gate/confirm         the new main.py stays; without it the old one comes back
    POST   /update/gate/rollback        the previous main.py comes back; restarts

After apply the new version is on trial (update.json). The bridge calls confirm() once it proves healthy; if it
doesn't, main.py restores old/.

new/ and old/ mend themselves (_folder()): before they are written, a file is tried in them, and one that takes no
file (a file of that name, a damaged entry) is moved to stray/, or removed, and made again. On 2026-12-22 the MR 780's
new/ was listed but took no file (ENOENT on every PUT), and only USB could have mended it. If "new" can't be mended
(listed, but not found by name: nothing can be done to such an entry), the files are received in the next of
STAGING that works.

Every path is absolute (flash.py says why): a relative one can be swapped under the file system by a timer callback.
"""

import gc
import os
import json
import hashlib
import asyncio
import machine
from binascii import hexlify

import gatekeeper
import room
from flash import at, tell_main, unfound
from web import reply_json, discard, read_some

MARKER = "update.json"          # the same names as main.py
OLD = "old"
NEW = "new"                     # where an update is received: the first of STAGING that takes files
STAGING = ("new", "new1", "new2")
LOCKED = ("main.py", "boot.py", "secrets.py")    # never part of an update: gatekeeper.py's two, and the secrets
DELETE = ".del"                 # new/<name>.py.del = delete <name>.py at apply
STRAY = "stray"                 # where a broken new/ or old/ goes (main.py's name)
PROBE = ".probe"
COMPLETE = ".complete"          # old/.complete: old/ holds the whole previous version (main.py's name)


def _marker():
    """update.json's object; {} when it is missing, broken or anything but an object (the flash can hold anything,
    and this is read as the module loads: it must never raise)."""
    try:
        with open(at(MARKER)) as f:
            m = json.load(f)
    except (OSError, ValueError):
        return {}
    return m if isinstance(m, dict) else {}


def _save(m):
    with open(at(MARKER), "w") as f:
        json.dump(m, f)


def in_trial():
    return _marker().get("state") == "trial"


def confirm():
    """The new version works: it stays (old/ keeps the previous one). Not if it leaves too little memory: a start that
    fails for lack of it reaches no network. Left on trial, main.py takes it back."""
    m = _marker()
    if m.get("state") == "trial":
        if not room.enough():
            print("update: not confirmed, the largest free piece of memory is %d bytes" % room.piece)
            return
        m["state"] = "ok"
        _save(m)
        print("update: new version confirmed")
    tell_main("confirmed", True)


tell_main("confirmed", not in_trial())      # main.py's trial timer asks this, not the flash


def _ls(folder=""):
    try:
        return sorted(os.listdir(at(folder) or "."))     # "." only on the computer (tests)
    except OSError:
        return []


def _path(folder, name):
    """The file's absolute path (flash.at)."""
    return at(folder + "/" + name if folder else name)


def _sha(path):
    h = hashlib.sha256()
    buf = bytearray(1024)
    with open(at(path), "rb") as f:
        while True:
            n = f.readinto(buf)
            if not n:
                break
            h.update(buf[:n])
    return hexlify(h.digest()).decode()


def _copy(src, dst):
    buf = bytearray(1024)
    with open(at(src), "rb") as a, open(at(dst), "wb") as b:
        while True:
            n = a.readinto(buf)
            if not n:
                break
            b.write(buf[:n])


def _takes_files(folder):
    """True when a file can be written in folder and removed again."""
    try:
        open(_path(folder, PROBE), "wb").close()
        os.remove(_path(folder, PROBE))
        return True
    except OSError:
        return False


def _set_aside(name):
    """Moves name to stray/ (kept: it may tell what went wrong); removed if that fails."""
    try:
        os.mkdir(at(STRAY))
    except OSError:
        pass
    n = 0
    while "%s.%d" % (name, n) in _ls(STRAY):
        n += 1
    try:
        os.rename(at(name), _path(STRAY, "%s.%d" % (name, n)))
        return
    except OSError:
        pass
    for drop in (os.remove, os.rmdir):
        try:
            drop(at(name))
            return
        except OSError:
            pass


def _mkdir(folder):
    """Makes folder, whatever the listing says: a name that is listed but can't be found (a damaged directory) is no
    folder, and making it again works."""
    try:
        os.mkdir(at(folder))
    except OSError:
        pass                            # there already (or it can't be made: the probe that follows tells)


def _folder(folder):
    """folder as a directory that takes files, made again if it doesn't. Raises OSError if even that fails."""
    _mkdir(folder)
    if _takes_files(folder):
        return
    print("update: %s/ takes no file: set aside and made again" % folder)
    _set_aside(folder)
    _mkdir(folder)
    if not _takes_files(folder):
        raise OSError("%s/ takes no file, even made again: the flash needs a look over USB" % folder)


def _staging():
    """NEW, set to the first of STAGING that takes files. Raises OSError when none does."""
    global NEW
    for folder in STAGING:
        try:
            _folder(folder)
        except OSError as e:
            print("update:", e)
            continue
        NEW = folder
        return folder
    raise OSError("no folder on the flash takes an update's files (%s): the flash needs a look over USB"
                  % ", ".join(STAGING))


def _receiving():
    """The folder for the file arriving now. Picked when the first one comes (_staging()), and kept: an update's
    files are never split over two folders. If the folder stops taking files midway, the update is refused, with
    what was received left where it is."""
    if not _ls(NEW):
        return _staging()
    if not _takes_files(NEW):
        raise OSError("%s/ stopped taking files midway: cancel the update (POST /update/cancel) and send it again"
                      % NEW)
    return NEW


def _clear(folder):
    """Empties old/, or (for NEW) every folder an update may have been received in, and picks the one to use."""
    if folder not in STAGING:
        _folder(folder)
    for each in (STAGING if folder in STAGING else (folder,)):
        for name in _ls(each):
            try:
                os.remove(_path(each, name))
            except OSError as e:
                if each == folder:
                    raise
                print("update: %s/%s stays: %s" % (each, name, e))
    if folder in STAGING:
        _staging()


def _program(folder=""):
    """The program's files in a folder. Left out: secrets.py, and boot.py, since the apps delete from the Pico what
    is listed here and not in the release (status() tells of it under "gate")."""
    return [n for n in _ls(folder) if n.endswith(".py") and n not in ("secrets.py", "boot.py")]


def _files(folder=""):
    return {name: _sha(_path(folder, name)) for name in _program(folder)}


def version(files):
    """A short code that changes whenever a program file changes (main.py left out: it doesn't go to old/)."""
    h = hashlib.sha256()
    for name in sorted(files):
        if name in LOCKED:
            continue
        h.update((name + files[name]).encode())
    return hexlify(h.digest()).decode()[:8]


_running = None                 # the running files' sha256: the program only changes by restarting, computed once


async def _hashes(folder=""):
    """_files(), without stalling the bridge: reading every file in one go takes about 0.6 s."""
    files = {}
    for name in _program(folder):
        files[name] = _sha(_path(folder, name))
        await asyncio.sleep(0)
    return files


async def _running_files():
    global _running
    if _running is None:
        _running = await _hashes()
    return _running


async def current_version():
    return version(await _running_files())


async def status():
    m = _marker()
    files = await _running_files()
    previous = await _hashes(OLD) if _ls(OLD) else None
    return {"version": version(files), "state": m.get("state", "ok"), "why": m.get("why"),
            "previous": version(previous) if previous else None, "files": dict(files),
            "staged": _ls(NEW), "enabled": True, "can_delete": True,
            "tried": m.get("version"),           # the version the last update applied, kept after a rollback too
            "gate": gatekeeper.report(_sha),
            "damaged": unfound()}                # names the flash lists but can't find: [] on a sound one (flash.py)


def _valid_name(name):
    base = name[:-3]
    return (name.endswith(".py") and 0 < len(base) <= 32 and name not in LOCKED
            and all(c.isalpha() or c.isdigit() or c == "_" for c in base))


async def _stage(req, name):
    """Receives a program's file into new/."""
    if not _valid_name(name):
        await discard(req)
        raise ValueError("%s cannot be updated over Wi-Fi" % name)
    _receiving()
    return await _receive(req, name, _path(NEW, name))


async def _receive(req, name, path):
    """Writes the request's body to path and checks that MicroPython can read the code. Returns its sha256."""
    left = req.length
    try:
        with open(at(path), "wb") as f:
            while left > 0:
                chunk = await read_some(req, min(1024, left))
                if not chunk:
                    break
                f.write(chunk)
                left -= len(chunk)
    except Exception:                   # the client went silent (read_some), the flash refused: no half file stays
        try:
            os.remove(at(path))
        except OSError:
            pass
        raise
    if left:
        os.remove(at(path))
        raise ValueError("%s arrived incomplete" % name)
    gc.collect()
    try:
        with open(at(path)) as f:
            compile(f.read(), name, "exec")
    except MemoryError:
        # compile() wants the whole text in one piece, and after hours of running a file over ~13 KB may find no hole
        # that big. Not a fault in the file: it goes unchecked. The sender compares the sha256, and a version that
        # can't start is undone by main.py (and a main.py by boot.py).
        print("update: %s received, no memory to check its syntax" % name)
    except SyntaxError as e:
        os.remove(at(path))
        raise ValueError("%s: syntax error: %s" % (name, e))
    return _sha(path)


def _stage_delete(name):
    if not _valid_name(name):
        raise ValueError("%s cannot be deleted over Wi-Fi" % name)
    if name not in _program():
        raise ValueError("%s is not on the Pico" % name)
    _receiving()
    open(_path(NEW, name + DELETE), "wb").close()


def _apply():
    staged = _ls(NEW)
    if not staged:
        raise ValueError("nothing to apply: send the files first")
    if in_trial():
        raise ValueError("the last update is still on trial; wait for it to confirm")
    if gatekeeper.state() == "trial":
        raise ValueError("main.py is on trial; wait for it to be confirmed")
    lost = [n for n in unfound() if n not in STAGING]      # those hold nothing of the program: NEW took the files
    if lost:                            # going back to old/ could not be trusted either: the bridge stays as it runs
        raise ValueError("the flash lists files it can't find (%s): its directory is damaged and needs a reformat "
                         "over USB before any update" % ", ".join(lost[:6]))
    # 1. The whole running version goes to old/ (main.py goes back to it if the new one fails). COMPLETE is written
    #    last: without it main.py never deletes a file on going back (old/ may be partial after a cut here).
    _clear(OLD)
    #    boot.py too: going back, main.py deletes what old/ doesn't have.
    for name in _ls():
        if name.endswith(".py") and name != "main.py":
            _copy(at(name), _path(OLD, name))
    open(_path(OLD, COMPLETE), "wb").close()
    # 2. "applying" BEFORE swapping: a boot that finds it (the power went midway) goes back to old/ (main.py). As a
    #    trial with a flag, so a Pico whose main.py predates it (USB only) still treats it as a trial, as before.
    _save({"state": "trial", "boots": 0, "applying": True, "files": staged})
    # 3. Swap (or delete) the files.
    for name in staged:
        target = name[:-len(DELETE)] if name.endswith(DELETE) else name
        if target in _ls():
            os.remove(at(target))
        if target == name:
            os.rename(_path(NEW, name), at(name))
        else:
            os.remove(_path(NEW, name))
    # 4. All swapped: on trial from the next boot.
    m = {"state": "trial", "boots": 0, "files": staged, "version": version(_files())}
    _save(m)
    return m


async def _gate(req, action):
    """The /update/gate routes: main.py and boot.py (gatekeeper.py)."""
    if req.method == "PUT":
        if action not in gatekeeper.FILES:
            await discard(req)
            raise ValueError("%s doesn't go this way" % action)
        return {"file": action, "sha256": await _receive(req, action, at(gatekeeper.staged(action)))}
    if in_trial():
        raise ValueError("the last update is still on trial; wait for it to confirm")
    if action == "confirm":
        gatekeeper.confirm()
        return {"state": "ok"}
    if unfound():
        raise ValueError("the flash lists files it can't find: it needs a reformat over USB before any update")
    if action == "rollback":
        gatekeeper.rollback()
    else:
        gatekeeper.install(action, req.query.get("sha256"), _sha, _copy)
    print("update: gate %s, restarting" % action)
    asyncio.create_task(_reset_soon())
    return {"restarting": True}


async def _reset_soon():
    await asyncio.sleep(1)              # gives the answer time to reach the client
    machine.reset()


async def handle(req, writer):
    if req.method == "GET" and req.path == "/update":
        return await reply_json(writer, await status())
    action = req.path[len("/update/"):]
    try:
        if action.startswith("gate/") and req.method in ("PUT", "POST"):
            answer = await _gate(req, action[len("gate/"):])
        elif req.method == "PUT":
            answer = {"file": action, "sha256": await _stage(req, action)}
        elif req.method == "DELETE":
            _stage_delete(action)
            answer = {"file": action, "delete": True}
        elif req.method == "POST" and action == "cancel":
            _clear(NEW)
            answer = {"staged": []}
        elif req.method == "POST" and action == "apply":
            answer = _apply()
            print("update: applied %s, restarting" % answer["files"])
            asyncio.create_task(_reset_soon())
        elif req.method == "POST" and action == "rollback":
            if not _ls(OLD):
                raise ValueError("there is no previous version saved")
            _save({"state": "rollback"})
            print("update: rollback requested, restarting")
            asyncio.create_task(_reset_soon())
            answer = {"state": "rollback"}
        else:
            return await reply_json(writer, {"error": "unknown request"}, "404 Not Found")
    except (ValueError, OSError) as e:
        return await reply_json(writer, {"error": str(e)}, "400 Bad Request")
    await reply_json(writer, answer)
