# The bridge's REAL files (flash.py, ota.py, the MR 780's settings.py) on MicroPython's own littlefs, mounted at "/"
# as on the Pico, while a callback runs `import time` at every third block the flash reads, erases or programs:
# far worse than what lost the MR 780's Pico on 2026-12-22 (repro_flash_names.py shows that fault by itself).
# Settings saved 30 times, an update received, applied and confirmed: every file must end where it belongs.
# NOT for a Pico. It needs MicroPython's interpreter built for the computer (the unix port, see
# repro_flash_names.py for the make line), of the version the bridges run:
#
#     <micropython>/ports/unix/build-standard/micropython -X heapsize=64m firmware-base/check_on_micropython.py <repo>
#
# About a minute. 2026-12-22, MicroPython 1.29.0: ALL RIGHT, 172558 callbacks.
import gc
import os
import sys
import vfs

REPO = sys.argv[1]
BS = 4096


class RAM:
    def __init__(self, blocks):
        self.d = bytearray(blocks * BS)
        self.hook, self.fired = None, 0

    def _cb(self):
        # Every 3rd access, not every one: the callback's own look-up replaces littlefs's one read cache, so the
        # interrupted read is done again, and a callback at EVERY access would never let it finish. (On the Pico a
        # callback comes when its timer is due, tens of ms apart.)
        if self.hook is None:           # inside a callback (or before the storm): not counted
            return
        self.n = getattr(self, "n", 0) + 1
        h = self.hook if self.n % 3 == 0 else None
        if h is not None:
            self.hook = None
            self.fired += 1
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


def cb_import_time():
    import time                         # noqa: F401  (what the meters' timer did)


def host(path):
    with open(REPO + "/" + path) as f:
        return f.read()


FW = "devices/mr780/firmware/"
files = {name: host(FW + name) for name in os.listdir(REPO + "/" + FW) if name.endswith(".py")}
# what the program needs that this MicroPython lacks: stand-ins with nothing in them
files["asyncio.py"] = "def create_task(c):\n    pass\n"
files["web.py"] = "def reply_json(*a, **k):\n    pass\ndef discard(*a, **k):\n    pass\n"
files["machine.py"] = "mem32 = None\ndef reset():\n    pass\n"

bd = RAM(256)
vfs.VfsLfs2.mkfs(bd)
vfs.umount("/")                         # the computer's files go; from here "/" is the littlefs, as on the Pico
vfs.mount(vfs.VfsLfs2(bd), "/")
os.chdir("/")
sys.path[:] = ["", "/lib"]
for name, text in files.items():
    with open("/" + name, "w") as f:
        f.write(text)
print("flash made: %d files on a littlefs at /" % len(os.listdir("/")))

import flash                            # noqa: E402
assert flash.ROOT == "/" and flash.at("settings.json") == "/settings.json" and flash.at("") == "/"
assert flash.unfound() == [], flash.unfound()
import settings                         # noqa: E402  (the MR 780's own)
import ota                              # noqa: E402
import __main__                         # noqa: E402
__main__.told = {}
flash.tell_main("healthy", True)
assert __main__.told == {"healthy": True}


def names():
    return sorted(os.listdir("/"))


before = names()
bd.hook = cb_import_time                # from here: `import time` runs at every single flash access

# 1. The settings, saved 30 times with different contents
cfg = settings.load()
for i in range(30):
    cfg["vu"]["on"] = bool(i % 2)
    settings.save(cfg)
    assert settings.load()["vu"]["on"] == bool(i % 2), i
assert names() == sorted(before + ["settings.json"]), set(names()) ^ set(before)
print("1. settings saved 30 times under the storm: right every time, no stray name (%d callbacks)" % bd.fired)

# 2. An update: received in new/, applied (the whole version to old/, the files swapped, the marker)
ota._clear(ota.NEW)
assert ota.NEW == "new" and os.listdir("/new") == []
new_text = files["stylus.py"] + "\n# new\n"
with open(ota._path(ota.NEW, "stylus.py"), "w") as f:
    f.write(new_text)
ota._stage_delete("night.py")
m = ota._apply()
assert m["state"] == "trial" and sorted(m["files"]) == ["night.py.del", "stylus.py"], m
with open("/stylus.py") as f:
    assert f.read() == new_text
program = [n for n in before if n.endswith(".py") and n != "main.py"]
assert sorted(n for n in os.listdir("/old") if n.endswith(".py")) == sorted(program), "old/ holds the whole version"
assert ".complete" in os.listdir("/old") and "night.py" not in names() and os.listdir("/new") == []
with open("/old/stylus.py") as f:
    assert f.read() == files["stylus.py"]
assert ota.in_trial() and ota._marker()["version"] == m["version"]
ota.confirm()
assert not ota.in_trial() and __main__.told["confirmed"] is True
print("2. update received, applied and confirmed under the storm: every file where it belongs (%d callbacks)" % bd.fired)

# 3. Nothing misnamed, nothing lost
bd.hook = None
expected = sorted([n for n in before if n != "night.py"] + ["settings.json", "new", "old", "update.json"])
assert names() == expected, set(names()) ^ set(expected)
assert flash.unfound() == [] and flash.unfound("old") == []
assert not [n for n in names() if n.endswith(".mpy") or n.startswith("tim")]
for name in program:
    if name not in ("stylus.py", "night.py"):
        with open("/" + name) as f:
            assert f.read() == files[name], name
print("3. the root lists exactly what it should, every name is found, every program file is intact")

# 4. A new/ that takes no file: the update is received elsewhere
real = ota._takes_files
ota._takes_files = lambda folder: folder != "new" and real(folder)
ota._staging()
assert ota.NEW == "new1" and "new1" in names()
ota._takes_files = real
ota._clear(ota.NEW)
assert ota.NEW == "new"
print("4. new/ refused: new1/ used; mended: back to new/")
gc.collect()
print("ALL RIGHT on", sys.version)
