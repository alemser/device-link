#!/usr/bin/env python3
"""Starts the bridges' real programs on an emulated Pico (README.md) and says how much memory they leave.

    python3 firmware-base/emulator/start.py <build.sh's output dir>                      every bridge
    python3 firmware-base/emulator/start.py <output dir> sp103 --main <an older main.py> one, with the main.py it has

Each program starts at the Pico's own memory, with SPARE of it taken away, and as far down as LEAST, and answers
requests. Fails if one doesn't start with SPARE less, or leaves a largest free piece under room.py's MIN_PIECE.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
DEVICES = os.path.join(HERE, "..", "..", "devices")
HEAP = 457088                   # read in the official RPI_PICO2_W v1.29.0 build: __GcHeapEnd - __GcHeapStart
FLASH = 2621440                 # the same board's MICROPY_HW_FLASH_STORAGE_BYTES
SPARE = 0.25                    # chosen: what a program must be able to do without
HEAPS = (HEAP, int(HEAP * (1 - SPARE)), 300 * 1024, 240 * 1024, 200 * 1024)
FLASH_AT, HEAP_AT = 0x60000000, 0x60BFF000      # emu.py's flash; patch_port.py's EMU_HEAP
REQUESTS = ["GET /state", "GET /update", "GET /wifi", "GET /device", "GET /settings", "GET /"] * 4
LIMIT_S = 50
PRIVATE = ("secrets.py", "secrets.example.py")
DEAD = ("MemoryError", "ImportError", "AttributeError", "NameError")    # the program's last line when it can't start

sys.path.insert(0, os.path.join(HERE, "..", "firmware"))
from room import MIN_PIECE   # noqa: E402


def image(tools, device, main):
    """The flash after an update: the program, the whole previous one in old/, and a made-up network."""
    folder = os.path.join(DEVICES, device, "firmware")
    files = [n for n in sorted(os.listdir(folder)) if n.endswith(".py") and n not in PRIVATE]
    out = tempfile.mkdtemp()
    net = os.path.join(out, "wifi.json")
    with open(net, "w") as f:
        f.write('{"ssid": "emulated", "psk": "emulated1"}')
    args = ["%s=%s" % (n, main if main and n == "main.py" else os.path.join(folder, n)) for n in files]
    args += ["wifi.json=" + net, "old=DIR"]
    args += ["old/%s=%s" % (n, os.path.join(folder, n)) for n in files if n not in ("main.py", "boot.py")]
    path = os.path.join(out, "flash.img")
    done = subprocess.run([os.path.join(tools, "micropython"), "-X", "heapsize=64m", os.path.join(HERE, "flash_image.py"),
                           path, str(FLASH)] + args, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if done.returncode:
        sys.exit(done.stdout + done.stderr)
    return path, done.stdout.strip()


def start(tools, flash, heap):
    """One start. Returns what the console said."""
    p = subprocess.Popen(["qemu-system-arm", "-machine", "mps2-an500", "-nographic", "-monitor", "null", "-semihosting",
                          "-kernel", os.path.join(tools, "emulator.elf"),
                          "-device", "loader,file=%s,addr=%#x,force-raw=on" % (flash, FLASH_AT),
                          "-device", "loader,addr=%#x,data=%d,data-len=4" % (HEAP_AT, heap)],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    timer = threading.Timer(LIMIT_S, p.kill)
    timer.start()
    out = []
    lines = ["import emu; emu.go(%d, %d, %r)" % (FLASH_AT, FLASH, REQUESTS[:6]), "emu.plan *= %d" % (len(REQUESTS) // 6),
             "execfile('boot.py')", "execfile('main.py')"]
    seen = b""
    try:
        for line in lines:                  # each when the prompt is back; in pieces the UART can take
            while not seen.endswith(b">>> "):
                c = p.stdout.read(1)
                if not c:
                    return out + ["the emulator stopped before the program"]
                seen += c
            out += seen.decode(errors="replace").splitlines()
            seen = b""
            for c in line + "\r":           # the console's echo paces it
                p.stdin.write(c.encode())
                p.stdin.flush()
                seen += p.stdout.read(1)
        for raw in p.stdout:
            text = raw.decode(errors="replace").rstrip()
            out.append(text)
            if "EMU END" in text or text.startswith(DEAD) or text == "EMU RESET":
                break
    finally:
        timer.cancel()
        p.kill()
        p.wait()
    return out


def result(out):
    """(served every request, largest free piece in bytes, what to print)."""
    text = "\n".join(out)
    if "EMU END" not in text or text.count("EMUREQ") != len(REQUESTS) or "EMU STUCK" in text:
        return False, 0, "does not start: %s" % (out[-1][:100] if out else "")
    piece = int(re.findall(r"max free sz: (\d+)", text)[-1]) * 16
    free = int(re.findall(r"EMU after free (\d+)", text)[-1])
    return True, piece, "%d KB free, %d KB in one piece" % (free // 1024, piece // 1024)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("tools", help="build.sh's output dir")
    a.add_argument("device", nargs="*", help="devices/<name>; all of them if none is given")
    a.add_argument("--main", help="start it with this main.py")
    a = a.parse_args()
    names = a.device or sorted(d for d in os.listdir(DEVICES) if os.path.isdir(os.path.join(DEVICES, d, "firmware")))
    images = {d: image(a.tools, d, a.main) for d in names}
    jobs = [(d, h) for d in names for h in HEAPS]
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 2)) as pool:
        results = list(pool.map(lambda j: result(start(a.tools, images[j[0]][0], j[1])), jobs))
    bad = 0
    for d in names:
        print("%s   (%s)" % (d, images[d][1]))
        os.remove(images[d][0])
        for (name, heap), (ok, piece, what) in zip(jobs, results):
            if name == d:
                must = heap >= HEAP * (1 - SPARE) - 1
                wrong = must and (not ok or (heap == HEAP and piece < MIN_PIECE))
                bad += wrong
                print("  %-5s %3d KB of memory: %s" % ("FAIL" if wrong else "ok" if must else "", heap // 1024, what))
    print("\n%s" % ("all start, with a quarter of the memory to spare" if not bad else "%d FAILED" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
