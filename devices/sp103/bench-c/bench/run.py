#!/usr/bin/env python3
"""Runs bench.py, and the whole Python program's start, on the emulator with a clock that counts instructions.

    python3 devices/sp103/bench-c/bench/run.py <emulator with csp: dir with emulator.elf and micropython> [--start]

The emulator runs instructions, not cycles: the figures compare the two languages and are not a Pico's times.
"""

import os
import struct
import subprocess
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..", "..")
sys.path[:0] = [os.path.join(HERE, "..", "..", "tools"), os.path.join(ROOT, "firmware-base", "emulator")]
import start   # noqa: E402
from test_sniffer import SKIP, words_from_lac   # noqa: E402

CAPTURES = os.path.join(HERE, "..", "..", "captures")


def session(elf, flash, lines, last, limit=100):
    p = subprocess.Popen(["qemu-system-arm", "-machine", "mps2-an500", "-nographic", "-monitor", "null", "-semihosting",
                          "-icount", "shift=0,sleep=off", "-kernel", elf,
                          "-device", "loader,file=%s,addr=%#x,force-raw=on" % (flash, start.FLASH_AT),
                          "-device", "loader,addr=%#x,data=%d,data-len=4" % (start.HEAP_AT, start.HEAP)],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    timer = threading.Timer(limit, p.kill)
    timer.start()
    seen, out = b"", []
    try:
        for line in lines:
            while not seen.endswith(b">>> "):
                c = p.stdout.read(1)
                if not c:
                    return out + ["stopped"]
                seen += c
            seen = b""
            for c in line + "\r":
                p.stdin.write(c.encode())
                p.stdin.flush()
                seen += p.stdout.read(1)
        for raw in p.stdout:
            out.append(raw.decode(errors="replace").rstrip())
            if last in out[-1] or out[-1].startswith(start.DEAD + ("AssertionError", "OSError", "TypeError", "ValueError")):
                break
    finally:
        timer.cancel()
        p.kill()
        p.wait()
    return out


def normal_screen():
    """The bus words of one capture that ends on the usual screen: volume and input."""
    sys.path.insert(0, os.path.join(HERE, "..", "..", "firmware"))
    import amp_state
    import hd44780
    best = []
    for name in sorted(os.listdir(CAPTURES)):
        if name.endswith(".lac") and name not in SKIP:
            words, bus, amp = [w for _, w in words_from_lac(os.path.join(CAPTURES, name))], hd44780.Bus(), amp_state.AmpState({})
            for w in words:
                bus.feed(w)
            if words:
                amp.update(*bus.take(), 0, False)
                if amp.screen == "normal" and len(words) > len(best):
                    best = words
    return best


def main():
    tools = os.path.abspath(sys.argv[1])
    elf = os.path.join(tools, "emulator.elf")
    go = "import emu; emu.go(%d, %d, %r)" % (start.FLASH_AT, start.FLASH, start.REQUESTS[:6])
    if "--start" in sys.argv:
        flash, _ = start.image(tools, "sp103", None)
        # Before each of emu.py's reports: ms since the program began, a collection's us (x1000: instructions), bytes in use.
        watch = ["import time,gc;r=emu.report",
                 "exec(%r)" % ("def w(t):\n n=time.ticks_ms()-B;gc.collect();a=time.ticks_us();gc.collect();b=time.ticks_us()\n"
                               " print('TIMES',t,n,b-a,gc.mem_alloc());r(t)\nemu.report=w"),
                 "gc.collect();print('TIMES','begin',gc.mem_alloc());B=time.ticks_ms()"]
        out = session(elf, flash, [go] + watch + ["execfile('boot.py');execfile('main.py')"], "EMU END")
        print("\n".join(line for line in out if "TIMES" in line or "EMUREQ" in line) or "\n".join(out[-20:]))
        return
    words = normal_screen()
    folder = tempfile.mkdtemp()
    with open(os.path.join(folder, "words.bin"), "wb") as f:
        f.write(struct.pack("<%dH" % len(words), *words))
    firmware = os.path.join(HERE, "..", "..", "firmware")
    files = [n for n in sorted(os.listdir(firmware)) if n.endswith(".py") and n not in start.PRIVATE + ("main.py", "boot.py")]
    flash = os.path.join(folder, "flash.img")
    subprocess.run([os.path.join(tools, "micropython"), "-X", "heapsize=64m", os.path.join(ROOT, "firmware-base", "emulator", "flash_image.py"),
                    flash, str(start.FLASH)] + ["%s=%s" % (n, os.path.join(firmware, n)) for n in files] +
                   ["bench.py=" + os.path.join(HERE, "bench.py"), "words.bin=" + os.path.join(folder, "words.bin")],
                   check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    out = session(elf, flash, [go, "execfile('bench.py')"], "BENCH END")
    rows = [line.split("|") for line in out if line.startswith("BENCH|") and line.count("|") == 4]
    if not rows or "BENCH END" not in out[-1]:
        sys.exit("\n".join(out[-25:]))
    print("\n".join(line for line in out if line.startswith(("CLOCK", "SCREEN"))))
    print("%-20s %14s %14s %8s %16s" % ("instructions", "Python", "C", "ratio", "Python garbage B"))
    for _, name, py, cc, garbage in rows:
        print("%-20s %14.0f %14.0f %7.0fx %16s" % (name, float(py) * 1000, float(cc) * 1000, float(py) / float(cc), garbage))


if __name__ == "__main__":
    main()
