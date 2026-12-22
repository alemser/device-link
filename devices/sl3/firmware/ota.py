"""Firmware update over Wi-Fi, with automatic rollback (docs/contract-v2.md). No password: home LAN only.

Shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

    GET    /update            state: version, files (sha256), staged files, tried (the last update's version)
    PUT    /update/<name>.py  receives a file into new/ (checks its syntax, memory allowing)
    DELETE /update/<name>.py  marks a file for deletion at the next apply
    POST   /update/cancel     drops what was received and not applied
    POST   /update/apply      keeps the running version in old/, applies new/, restarts
    POST   /update/rollback   goes back to the version in old/ and restarts

After apply the new version is on trial (update.json). The bridge calls confirm() once it proves healthy; if it
doesn't, main.py restores old/.

new/ and old/ mend themselves (_folder()): before they are written, a file is tried in them, and one that takes no
file (a file of that name, a damaged entry) is moved to stray/, or removed, and made again. On 2026-12-22 the MR 780's
new/ was listed but took no file (ENOENT on every PUT), and only USB could have mended it.
"""

import gc
import os
import json
import hashlib
import asyncio
import machine
from binascii import hexlify

from web import reply_json, discard

MARKER = "update.json"          # the same names as main.py
OLD = "old"
NEW = "new"
LOCKED = ("main.py", "secrets.py")   # USB only: the gatekeeper and the secrets
DELETE = ".del"                 # new/<name>.py.del = delete <name>.py at apply
STRAY = "stray"                 # where a broken new/ or old/ goes (main.py's name)
PROBE = ".probe"
COMPLETE = ".complete"          # old/.complete: old/ holds the whole previous version (main.py's name)


def _marker():
    try:
        with open(MARKER) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(m):
    with open(MARKER, "w") as f:
        json.dump(m, f)


def in_trial():
    return _marker().get("state") == "trial"


def confirm():
    """The new version works: it stays (old/ keeps the previous one)."""
    m = _marker()
    if m.get("state") == "trial":
        m["state"] = "ok"
        _save(m)
        print("update: new version confirmed")


def _ls(folder=""):
    try:
        return sorted(os.listdir(folder) if folder else os.listdir())    # the computer's Python refuses ""
    except OSError:
        return []


def _path(folder, name):
    return folder + "/" + name if folder else name


def _sha(path):
    h = hashlib.sha256()
    buf = bytearray(1024)
    with open(path, "rb") as f:
        while True:
            n = f.readinto(buf)
            if not n:
                break
            h.update(buf[:n])
    return hexlify(h.digest()).decode()


def _copy(src, dst):
    buf = bytearray(1024)
    with open(src, "rb") as a, open(dst, "wb") as b:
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
        os.mkdir(STRAY)
    except OSError:
        pass
    n = 0
    while "%s.%d" % (name, n) in _ls(STRAY):
        n += 1
    try:
        os.rename(name, _path(STRAY, "%s.%d" % (name, n)))
        return
    except OSError:
        pass
    for drop in (os.remove, os.rmdir):
        try:
            drop(name)
            return
        except OSError:
            pass


def _folder(folder):
    """folder as a directory that takes files, made again if it doesn't. Raises OSError if even that fails."""
    if folder not in os.listdir():
        os.mkdir(folder)
    if _takes_files(folder):
        return
    print("update: %s/ takes no file: set aside and made again" % folder)
    _set_aside(folder)
    if folder not in os.listdir():
        os.mkdir(folder)
    if not _takes_files(folder):
        raise OSError("%s/ takes no file, even made again: the flash needs a look over USB" % folder)


def _clear(folder):
    _folder(folder)
    for name in _ls(folder):
        os.remove(_path(folder, name))


def _program(folder=""):
    """The program's files in a folder (secrets.py is left out: it holds secrets)."""
    return [n for n in _ls(folder) if n.endswith(".py") and n != "secrets.py"]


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
            "tried": m.get("version")}           # the version the last update applied, kept after a rollback too


def _valid_name(name):
    base = name[:-3]
    return (name.endswith(".py") and 0 < len(base) <= 32 and name not in LOCKED
            and all(c.isalpha() or c.isdigit() or c == "_" for c in base))


async def _stage(req, name):
    """Receives a file into new/ and checks that MicroPython can read the code."""
    if not _valid_name(name):
        await discard(req)
        raise ValueError("%s cannot be updated over Wi-Fi" % name)
    _folder(NEW)
    path = _path(NEW, name)
    left = req.length
    with open(path, "wb") as f:
        while left > 0:
            chunk = await req.reader.read(min(1024, left))
            if not chunk:
                break
            f.write(chunk)
            left -= len(chunk)
    if left:
        os.remove(path)
        raise ValueError("%s arrived incomplete" % name)
    gc.collect()
    try:
        with open(path) as f:
            compile(f.read(), name, "exec")
    except MemoryError:
        # compile() wants the whole text in one piece, and after hours of running a file over ~13 KB may find no hole
        # that big. Not a fault in the file: it goes unchecked. The sender compares the sha256, and a version that
        # can't start is undone by main.py.
        print("update: %s received, no memory to check its syntax" % name)
    except SyntaxError as e:
        os.remove(path)
        raise ValueError("%s: syntax error: %s" % (name, e))
    return _sha(path)


def _stage_delete(name):
    if not _valid_name(name):
        raise ValueError("%s cannot be deleted over Wi-Fi" % name)
    if name not in _program():
        raise ValueError("%s is not on the Pico" % name)
    _folder(NEW)
    open(_path(NEW, name + DELETE), "wb").close()


def _apply():
    staged = _ls(NEW)
    if not staged:
        raise ValueError("nothing to apply: send the files first")
    if in_trial():
        raise ValueError("the last update is still on trial; wait for it to confirm")
    # 1. The whole running version goes to old/ (main.py goes back to it if the new one fails). COMPLETE is written
    #    last: without it main.py never deletes a file on going back (old/ may be partial after a cut here).
    _clear(OLD)
    for name in _ls():
        if name.endswith(".py") and name != "main.py":
            _copy(name, _path(OLD, name))
    open(_path(OLD, COMPLETE), "wb").close()
    # 2. "applying" BEFORE swapping: a boot that finds it (the power went midway) goes back to old/ (main.py). As a
    #    trial with a flag, so a Pico whose main.py predates it (USB only) still treats it as a trial, as before.
    _save({"state": "trial", "boots": 0, "applying": True, "files": staged})
    # 3. Swap (or delete) the files.
    for name in staged:
        target = name[:-len(DELETE)] if name.endswith(DELETE) else name
        if target in os.listdir():
            os.remove(target)
        if target == name:
            os.rename(_path(NEW, name), name)
        else:
            os.remove(_path(NEW, name))
    # 4. All swapped: on trial from the next boot.
    m = {"state": "trial", "boots": 0, "files": staged, "version": version(_files())}
    _save(m)
    return m


async def _reset_soon():
    await asyncio.sleep(1)              # gives the answer time to reach the client
    machine.reset()


async def handle(req, writer):
    if req.method == "GET" and req.path == "/update":
        return await reply_json(writer, await status())
    action = req.path[len("/update/"):]
    try:
        if req.method == "PUT":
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
