# How a timer callback renames the file the program is writing, and what stops it. NOT for a Pico and not a test
# that runs with the others: it needs MicroPython's own interpreter built for the computer (the "unix port"), of
# the same version the bridges run (1.29.0), because it exercises MicroPython's own file system code:
#
#     make -C <micropython>/ports/unix VARIANT=standard FROZEN_MANIFEST= MICROPY_PY_BTREE=0 MICROPY_PY_FFI=0 \
#          MICROPY_PY_SSL=0 MICROPY_SSL_MBEDTLS=0 MICROPY_PY_BLUETOOTH=0
#     <micropython>/ports/unix/build-standard/micropython -X heapsize=32m firmware-base/repro_flash_names.py
#
# It takes a few minutes. Run it again when MicroPython is updated: if "import time" in a callback no longer
# misnames anything, rule 1 of firmware/flash.py has become a precaution; rule 2 must still hold either way.
#
# What it models. On the Pico (ports/rp2/rp2_flash.c) pending timer callbacks run after every block of flash read,
# erased or programmed (mp_event_handle_nowait()), so in the middle of a littlefs operation. Here the file system
# is a littlefs on a block device in RAM that calls a hook at those same points. Each case runs one operation of the
# program and fires the callback ONCE, at each possible point in turn, and tallies how the flash ended up.
#
# What it shows (2026-12-22, MicroPython 1.29.0):
#   - a callback that only runs `import time` makes the settings come out as a file named "time.mpy", and can leave
#     names in the directory that are listed but can't be opened (the directory is sorted; a name filed in the
#     wrong place hides others);
#   - the same for a callback that opens a file to read it (main.py's two timers did);
#   - with a callback that touches no file: never;
#   - with absolute paths in the program ("/settings.json"): never, whatever the callback does;
#   - a folder that is listed but not found is mended by making it again (ota._mkdir()).
import gc
import os
import sys
import vfs

BS = 4096
SETTINGS = '{"vu": {"on": false, "model": "b1"}, "inputs": {"cd": "Yamaha CD-S300"}}'
N = [0]


class RAM:
    def __init__(self, blocks):
        self.d = bytearray(blocks * BS)
        self.hook = None
        self.at = None                  # fire only at this event of the program's operation (1 = the first)
        self.events = 0

    def _cb(self):
        h = self.hook
        if h is None:
            return
        self.events += 1
        if self.at is not None and self.events != self.at:
            return
        self.hook = None                # the callback's own file access reads blocks too: no callback inside one
        try:
            h()
        finally:
            self.hook = h

    def readblocks(self, n, buf, off=0):
        a = n * BS + off
        buf[:] = self.d[a:a + len(buf)]
        self._cb()

    def writeblocks(self, n, buf, off=0):
        a = n * BS + off
        self.d[a:a + len(buf)] = buf
        self._cb()

    def ioctl(self, op, arg):
        if op == 4:
            return len(self.d) // BS
        if op == 5:
            return BS
        if op == 6:
            a = arg * BS
            self.d[a:a + BS] = b"\xff" * BS
            self._cb()
            return 0


def fresh(files=16, folders=()):
    if N[0]:
        os.chdir("/")
        vfs.umount("/lfs%d" % N[0])
    gc.collect()
    N[0] += 1
    bd = RAM(64)
    vfs.VfsLfs2.mkfs(bd)
    mount = "/lfs%d" % N[0]
    vfs.mount(vfs.VfsLfs2(bd), mount)
    os.chdir(mount)
    for i in range(files):              # a root with program files in it, as the Pico's
        with open("mod%02d.py" % i, "w") as f:
            f.write("x = %d\n" % i)
    with open("settings.json", "w") as f:
        f.write(SETTINGS.replace("false", "true"))
    for name in folders:
        os.mkdir(name)
    return bd, mount


def unfound():
    out = []
    for name in os.listdir():
        try:
            os.stat(name)
        except OSError:
            out.append(name)
    return out


def listing():
    lost = unfound()
    out = []
    for name, kind, _, size in os.ilistdir():
        if not name.startswith("mod") or name in lost:
            out.append("%-22r %s %4d%s" % (name, "dir " if kind == 0x4000 else "file", size,
                                           "  <-- LISTED BUT NOT FOUND" if name in lost else ""))
    return out


# -- what ran in the timer callbacks ---------------------------------------------------------------------------

def cb_import_time():                   # writer._send(), from the meters' timer (glass._fire), ~20 times a second;
    import time                         # wifi._look() did the same with `from machine import mem32`, on every bridge


def cb_open_health():                   # main.py's timers: _read("update.json"), _read("health.json")
    try:
        open("health.json").close()
    except OSError:
        pass


def cb_nothing():
    pass


# -- what the program was doing --------------------------------------------------------------------------------

def save_settings(root=""):             # settings.save()
    with open(root + "settings.json.tmp", "w") as f:
        f.write(SETTINGS)
    os.rename(root + "settings.json.tmp", root + "settings.json")


def stage(root=""):                     # ota.py: new/ made, a file received in it
    if "new" not in os.listdir():
        os.mkdir(root + "new")
    with open(root + "new/stylus.py", "wb") as f:
        f.write(b"x = 1\n")


def note_health(root=""):               # wifi._note_health()
    with open(root + "health.json", "w") as f:
        f.write('{"boots": 0}')


def once(main, cb, at, absolute, folders=()):
    bd, mount = fresh(folders=folders)
    bd.events, bd.at, bd.hook = 0, at, cb
    try:
        main(mount + "/" if absolute else "")
        err = "ok"
    except OSError as e:
        err = "OSError %d" % e.errno
    bd.hook = None
    return bd.events, err, listing()


def run(title, main, cb, absolute=False, folders=()):
    """The callback fired ONCE, at each possible block read/erase/program of the operation in turn."""
    total, _, clean = once(main, cb_nothing, 0, absolute, folders)
    outcomes, wrong = {}, 0
    for at in range(1, total + 1):
        _, err, ls = once(main, cb, at, absolute, folders)
        outcomes.setdefault((err, tuple(ls)), []).append(at)
    print("\n== %s\n   the operation reads/erases/programs the flash %d times; the callback tried at each" % (title, total))
    for (err, ls), ats in sorted(outcomes.items(), key=lambda kv: -len(kv[1])):
        right = list(ls) == clean and err == "ok"
        wrong += 0 if right else len(ats)
        print("   %4d of %d: program %s%s" % (len(ats), total, err, " (as it should be)" if right else "  <== WRONG"))
        if not right:
            for line in ls:
                print("        " + line)
    return wrong


def ghost():
    """A folder that is listed but can't be found (the MR 780's new/ on 2026-12-22 took no file, ENOENT on every
    PUT), and the cure ota.py now has: make it again, whatever the listing says."""
    total, _, _ = once(note_health, cb_nothing, 0, False, ("new", "old"))
    for at in range(1, total + 1):
        _, err, ls = once(note_health, cb_import_time, at, False, ("new", "old"))
        lost = unfound()
        if "new" in lost:
            print("\n== a ghost folder: health.json written while a callback ran `import time` (at access %d of %d)"
                  % (at, total))
            for line in ls:
                print("        " + line)
            try:
                open("new/probe", "wb").close()
                took = "took a file (?)"
            except OSError as e:
                took = "takes no file: OSError %d, as on the Pico" % e.errno
            print("   new/ before: listed, %s" % took)
            os.mkdir("/lfs%d/new" % N[0])               # ota._mkdir(): no look at the listing first
            open("/lfs%d/new/probe" % N[0], "wb").close()
            os.remove("/lfs%d/new/probe" % N[0])
            print("   new/ after os.mkdir by its absolute path: takes files")
            return True
    print("\n== a ghost folder: none came out of this case")
    return False


sys.path[:] = ["", "/lib"]              # the Pico's: "", ".frozen" (which never reaches the file system), "/lib"
print("MicroPython", sys.version)
bad = {}
bad[1] = run("1. save the settings; the callback touches no file", save_settings, cb_nothing)
bad[2] = run("2. save the settings; the callback runs `import time` (the meters' timer)", save_settings, cb_import_time)
bad[3] = run("3. save the settings; the callback opens a file to read (main.py's timers)", save_settings, cb_open_health)
bad[4] = run("4. receive an update (mkdir new, write new/stylus.py); the callback runs `import time`", stage,
             cb_import_time)
bad[5] = run("5. RULE 2: absolute paths in the program; the callback still runs `import time`", save_settings,
             cb_import_time, True)
bad[6] = run("6. RULE 2 on receiving an update; the callback still opens a file", stage, cb_open_health, True)
found = ghost()
print("\nwrong outcomes:", bad)
assert bad[1] == 0 and bad[5] == 0 and bad[6] == 0, "a rule no longer protects: read the output above"
print("rule 1 %s; rule 2 holds%s" % ("is needed (cases 2-4 go wrong)" if bad[2] or bad[3] or bad[4] else
                                     "has become a precaution (cases 2-4 no longer go wrong)",
                                     "; a ghost folder is mended by mkdir" if found else ""))
