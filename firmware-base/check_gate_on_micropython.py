# main.py changed over Wi-Fi, with the power cut at EVERY write (and halfway through each), on MicroPython's own
# littlefs: the real boot.py, gatekeeper.py, flash.py. After any cut main.py must be whole, the old one or the new
# one; a new one never without its trial; and a new one nobody confirms must be gone after the next starts.
# ("heap is locked" tracebacks are the files a cut left open, closed by the collector on a flash already off.)
# NOT for a Pico. As check_on_micropython.py: the interpreter built for the computer, of the bridges' version:
#
#     <micropython>/ports/unix/build-standard/micropython -X heapsize=64m firmware-base/check_gate_on_micropython.py <repo>
#
import gc
import hashlib
import os
import sys
import vfs
from binascii import hexlify

FW = sys.argv[1] + "/firmware-base/firmware/"
BS = 4096


class Cut(Exception):
    pass


class RAM:
    """A flash that loses its power at the cut-th change; torn: with half of that write done."""

    def __init__(self, d, cut=0, torn=False):
        self.d, self.n, self.cut, self.torn = d, 0, cut, torn

    def readblocks(self, n, buf, off=0):
        a = n * BS + off
        buf[:] = self.d[a:a + len(buf)]

    def _due(self):
        self.n += 1
        return self.cut and self.n >= self.cut

    def writeblocks(self, n, buf, off=0):
        a = n * BS + off
        if self._due():
            if self.torn and self.n == self.cut:
                half = len(buf) // 2
                self.d[a:a + half] = buf[:half]
            raise Cut()
        self.d[a:a + len(buf)] = buf

    def ioctl(self, op, arg):
        if op == 4:
            return len(self.d) // BS
        if op == 5:
            return BS
        if op == 6:
            if self._due():
                raise Cut()
            self.d[arg * BS:(arg + 1) * BS] = b"\xff" * BS
            return 0


def text(name):
    with open(FW + name) as f:
        return f.read()


BOOT, KEEPER, FLASH, NEW = text("boot.py"), text("gatekeeper.py"), text("flash.py"), text("main.py")
QUIET = BOOT.replace("sys.print_exception(e)", "pass")      # every cut raises in it: nothing to read there
OLD = "# the old one\n" + NEW[:9000]


class Machine:
    class Timer:
        ONE_SHOT = 0
        made = 0

        def __init__(self, period, mode, callback):
            Machine.Timer.made += 1

    def reset():
        pass


sys.modules["machine"] = Machine
import __main__                         # noqa: E402
__main__.told = {"healthy": True}


def sha(path):
    h = hashlib.sha256()
    with open("/" + path, "rb") as f:
        h.update(f.read())
    return hexlify(h.digest()).decode()


def copy(a, b):
    with open("/" + a, "rb") as src, open("/" + b, "wb") as dst:
        buf = bytearray(1024)
        while True:
            n = src.readinto(buf)
            if not n:
                break
            dst.write(buf[:n])


def on(d, job, cut=0, torn=False):
    """Runs job with d as the flash; returns (writes made, cut before the end)."""
    bd = RAM(d, cut, torn)
    vfs.mount(vfs.VfsLfs2(bd), "/")
    try:
        job()
        return bd.n, False
    except (Cut, OSError):
        return bd.n, True
    finally:
        vfs.umount("/")


def boot():
    g = {"__name__": "boot", "print": lambda *a: None}
    exec(QUIET, g)
    __main__.GUARD = g["GUARD"]


def look(d):
    got = []

    def read():
        with open("/main.py") as f:
            got.append(f.read())
        got.append(keeper["state"]())
    n, bad = on(d, read)
    assert not bad and got[0] in (OLD, NEW), "main.py missing or not whole"
    return "old" if got[0] == OLD else "new", got[1]


vfs.umount("/")                         # the computer's files go; from here "/" is the littlefs
clean = bytearray(64 * BS)
for i in range(len(clean)):
    clean[i] = 0xFF
vfs.VfsLfs2.mkfs(RAM(clean))


def fill():
    os.mkdir("/old")
    for name, body in (("flash.py", FLASH), ("main.py", OLD), ("main.new", NEW), ("boot.py", BOOT),
                       ("old/gatekeeper.py", KEEPER), ("old/.complete", "")):
        with open("/" + name, "w") as f:
            f.write(body)
    sys.path[:] = ["/"]
    import flash                        # noqa: F401  (read once, while its file is there)


on(clean, fill)
keeper = {"__name__": "gatekeeper"}
exec(KEEPER, keeper)
WANT = hexlify(hashlib.sha256(NEW.encode()).digest()).decode()


def install():
    keeper["install"]("main.py", WANT, sha, copy)


def confirm():
    keeper["confirm"]()


def nothing():
    pass


on(clean, boot)
STEPS = (("install", (), install), ("first start", (install,), boot), ("confirm", (install, boot), confirm),
         ("going back", (install, boot), boot))
total = 0
for what, before, job in STEPS:
    base = bytearray(clean)
    for b in before:
        assert not on(base, b)[1], (what, b)
    whole = bytearray(base)
    writes, bad = on(whole, job)
    assert writes and not bad, what
    ends = {}
    for cut in range(1, writes + 1):
        for torn in (False, True):
            d = bytearray(base)
            on(d, job, cut, torn)
            which, state = look(d)
            assert which == "old" or state in ("trial", "ok"), (what, cut, "a new main.py with no trial", state)
            for i in range(3):          # nobody confirms any more
                on(d, boot)
            after, end = look(d)
            assert after == "old" or (what == "confirm" and end == "ok"), (what, cut, torn, after, end)
            ends[after] = ends.get(after, 0) + 1
            total += 1
            gc.collect()
    print("%-12s %3d writes, cut at each, whole and torn: %s" % (what, writes, ends))
d = bytearray(clean)
for job in (install, boot, confirm, boot, boot):
    assert not on(d, job)[1]
assert look(d) == ("new", "ok"), "confirmed, it stays"
print("ALL RIGHT, %d cuts" % total)
