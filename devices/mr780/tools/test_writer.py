#!/usr/bin/env python3
"""Runs the display writer's PIO program (firmware/writer.py) on the computer, cycle by cycle, checks its timing
against the main board's (measured in captures/on-idle-2026-11-23) and reads its output back with the display
reader's own PIO program.

    python3 tools/test_writer.py
"""

import os
import re
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.join(HERE, "..", "firmware")
sys.path.insert(0, FW)
sys.path.insert(0, HERE)

import test_clocked_bus as bus_test     # noqa: E402  its stand-in rp2 and its interpreter of the reader's program
import clocked_bus                      # noqa: E402
import screen                           # noqa: E402
import writer                           # noqa: E402


def fake_rp2():
    """asm_pio returns the instructions as [op, args, delay], with the [n] delays the program writes."""
    rp2 = types.ModuleType("rp2")
    rp2.PIO = types.SimpleNamespace(SHIFT_RIGHT=1, SHIFT_LEFT=0, OUT_LOW=0, OUT_HIGH=1)

    def asm_pio(**kw):
        assert kw == {"out_init": 0, "set_init": (0, 0), "out_shiftdir": 1}, kw     # every pin starts at 0

        def dec(f):
            prog, labels = [], {}

            class Delay:
                def __getitem__(self, n):
                    assert 0 <= n <= 31, n
                    prog[-1][2] = n

            def op(name):
                def emit(*args):
                    prog.append([name, args, 0])
                    return Delay()
                return emit
            words = {name: name for name in ("pins", "null", "osr", "x", "y", "x_dec", "y_dec", "block")}
            for name in ("pull", "mov", "set", "out", "jmp", "nop"):
                words[name] = op(name)
            words["label"] = lambda name: labels.__setitem__(name, len(prog))
            words["wrap_target"] = lambda: labels.__setitem__("wrap_target", len(prog))
            words["wrap"] = lambda: labels.__setitem__("wrap", len(prog))
            words["invert"] = lambda src: ("invert", src)
            old = f.__globals__.copy()
            f.__globals__.clear()
            f.__globals__.update(words)
            try:
                for _ in range(2):
                    prog.clear()
                    labels.clear()
                    f()
            finally:
                f.__globals__.clear()
                f.__globals__.update(old)
            return prog, labels
        return dec

    rp2.asm_pio = asm_pio
    return rp2


def run(program, fifo, cycles, start=3):
    """The three pins (bit 0 data, bit 1 clock, bit 2 chip select), one value per cycle (1 µs at 1 MHz), while the
    program takes `fifo`. `start`: the set pins' value before (3 = the bus at rest, as Writer._rest leaves it)."""
    prog, labels = program
    assert len(prog) <= 32 - 10, len(prog)          # PIO0 also holds the IR sender's program
    # On the Pico only the instruction before wrap() wraps. Anything else that leaves the program runs what sits
    # next in the PIO's memory, so here it is an error: wrap() closes the program, and no label is past the end.
    assert labels["wrap"] == len(prog) and labels["wrap_target"] == 0
    assert all(at < len(prog) for at in labels.values() if at is not labels["wrap"]) and \
        all(at < len(prog) for name, at in labels.items() if name != "wrap"), labels
    assert prog[-1][0] != "jmp", "the last instruction must fall into the wrap"
    fifo = list(fifo)
    pc, x, y, osr, data, setp, wait = labels["wrap_target"], 0, 0, 0, 0, start, 0
    out = []
    for _ in range(cycles):
        if wait:
            wait -= 1
        else:
            name, args, delay = prog[pc]
            nxt = pc + 1
            if name == "pull":
                if not fifo:
                    out.append(data | setp << 1)    # stalled on an empty FIFO
                    continue
                osr = fifo.pop(0)
            elif name == "mov":
                if args == ("y", "osr"):
                    y = osr
                elif args == ("pins", "null"):
                    data = 0
                else:
                    raise AssertionError(args)
            elif name == "set":
                if args[0] == "pins":
                    assert 0 <= args[1] <= 3
                    setp = args[1]
                else:
                    assert args[0] == "x"
                    x = args[1]
            elif name == "out":
                assert args == ("pins", 1)
                data, osr = osr & 1, osr >> 1
            elif name == "jmp":
                if len(args) == 1:
                    nxt = labels[args[0]]
                else:
                    reg = x if args[0] == "x_dec" else y
                    if reg:
                        nxt = labels[args[1]]
                    if args[0] == "x_dec":
                        x = (x - 1) & 0xFFFFFFFF
                    else:
                        assert args[0] == "y_dec"
                        y = (y - 1) & 0xFFFFFFFF
            else:
                assert name == "nop", name
            assert nxt < len(prog) or (nxt == len(prog) and pc == len(prog) - 1), "ran past the program"
            pc = labels["wrap_target"] if nxt == len(prog) else nxt
            wait = delay
        out.append(data | setp << 1)
    return out


sys.modules["rp2"] = fake_rp2()
program = writer._program()
sys.modules["rp2"] = bus_test.fake_rp2()

# The frames: command, 0, then the text with the rightmost column first.
l1 = writer.frame(0, "    BLUETOOTH")
l2 = writer.frame(1, "AlePhone        ")
assert len(l1) == len(l2) == screen.FRAME_BYTES == 18
assert l1[:2] == b"\x90\x00" and l2[:2] == b"\x10\x00"
assert screen.line_of(l1) == (0, "    BLUETOOTH   ") and screen.line_of(l2) == (1, "AlePhone        ")
for bad in ("x" * 17, "café", "a\tb"):
    try:
        writer.frame(0, bad)
        raise AssertionError(bad)
    except ValueError:
        pass
assert writer.words([b"\x50\x70"]) == [1, 0x50, 0x70]
assert writer.words([l1, l2])[0] == 17 and len(writer.words([l1, l2])) == 38

# One screen, cycle by cycle.
samples = run(program, writer.words([l1, l2]), 8000)
D, C, S = ([s >> k & 1 for s in samples] for k in (0, 1, 2))
fall = lambda v: [i for i in range(1, len(v)) if v[i - 1] and not v[i]]     # noqa: E731
rise = lambda v: [i for i in range(1, len(v)) if not v[i - 1] and v[i]]     # noqa: E731
cs_f, cs_r, ck_f, ck_r = fall(S), rise(S), fall(C), rise(C)
assert len(cs_f) == len(cs_r) == 2 and len(ck_f) == len(ck_r) == 2 * 18 * 8
assert samples[0] == 0b110 and samples[-1] == 0b110, "at rest before and after: chip select and clock 1, data 0"

# The timing, against the main board's (µs): 13 to the first clock fall; low 14, high 6; 19 high between bytes;
# chip select up 6.5 after the last rise; 12 to 14 between the two lines; a line lasts 3127 there (its clock
# runs 0.4 % slower than 20 µs a bit) and 3115 here.
for k in (0, 1):
    f, r = cs_f[k], cs_r[k]
    falls = [i for i in ck_f if f <= i <= r]
    rises = [i for i in ck_r if f <= i <= r]
    assert len(falls) == len(rises) == 144
    assert falls[0] - f == 13, falls[0] - f
    assert {b - a for a, b in zip(falls, rises)} == {14}, "clock low"
    highs = [b - a for a, b in zip(rises, falls[1:])]
    assert set(highs) == {6, 19} and highs.count(19) == 17 and all(h == 19 for h in highs[7::8]), set(highs)
    assert r - rises[-1] in (6, 7), r - rises[-1]
    assert 3110 <= r - f <= 3130, r - f
    # the data changes 7 µs after the clock falls, never within 6 µs of a rising edge, and rests at 0 afterwards
    for i in range(f, r):
        if D[i] != D[i - 1]:
            last_fall = max(x for x in falls if x <= i)
            assert i - last_fall == 7, i - last_fall
    assert D[r + 2] == 0
assert 12 <= cs_f[1] - cs_r[0] <= 14, cs_f[1] - cs_r[0]
assert all(S[i] == 0 for i in ck_f + ck_r), "the clock only moves with chip select low"

# The reader's own PIO program (the one that reads the main board, pins the same way round) reads both frames back.
bus_test.JMP_BIT[0] = 2
halves = [s for s in samples for _ in (0, 1)]           # its interpreter wants 0.5 µs samples
framer, got = clocked_bus.Framer(screen.FRAME_BYTES), []
for w in bus_test.run(clocked_bus._program(2, 0), halves):
    fr = framer.feed(w)
    if fr is not None:
        got.append(bytes(fr))
assert got == [l1, l2], got

# From all pins at 0 (how the writer rests between dry runs) nothing is clocked until a frame is given.
idle = run(program, [], 200, start=0)
assert set(idle) == {0}

# find_gap, against the main board's chip select (3127 µs low, 13 high, 3127 low, 19800 high), read every 17 µs
# from every phase: when it says yes, chip select rose at least QUIET_US ago and stays high 19 ms more.
PERIOD = 3127 + 13 + 3127 + 19800


def cs_at(t):
    t %= PERIOD
    return not (t < 3127 or 3140 <= t < 6267)


for phase in range(0, PERIOD, 211):
    clock = [phase]

    def ticks():
        clock[0] += 17
        return clock[0]
    assert writer.find_gap(lambda: cs_at(clock[0]), ticks, lambda a, b: a - b)
    t = clock[0]
    assert all(cs_at(t + d) for d in range(0, 19_000, 50)), phase
    assert all(cs_at(t - d) for d in range(0, writer.QUIET_US, 10)), phase
# a bus at rest, high or low, never gives a gap: standby (lines at 0) or tuning (no screens)
for level in (True, False):
    clock = [0]

    def ticks():
        clock[0] += 17
        return clock[0]
    assert not writer.find_gap(lambda: level, ticks, lambda a, b: a - b)
    assert writer.FIND_GAP_US <= clock[0] <= writer.FIND_GAP_US + 40

# SAFETY: writer.py makes no Pin and releases none; it takes hold.py's objects: the three writer pins, and S, which
# only _switch sets to 1, and only in a gap; everything else may only put it back to 0.
import hold     # noqa: E402
src = open(os.path.join(FW, "writer.py")).read()
code = re.sub(r'"""[\s\S]*?"""', "", "\n".join(l.split("  #")[0] for l in src.splitlines()))
assert "Pin(" not in code and "Pin.IN" not in code and ".init(" not in code
assert "S_PIN" not in code and "PRESSER" not in code
assert re.findall(r"hold\.held\[(\d)\]", code) == ["0", "1", "2", "3"]
sets = re.findall(r"self\.s\.value\(([^)]+)\)", code)
assert sorted(sets) == ["0", "0", "to"], sets
switch = code.split("def _switch")[1].split("\n    def ")[0]
assert "find_gap" in switch and switch.index("find_gap") < switch.index("self.s.value(to)")
assert "disable_irq" in switch and "enable_irq(irq)" in switch.split("finally")[1]
assert re.findall(r"self\._switch\((\d)\)", code) == ["1", "0"]
assert re.findall(r"mem32\[([^\]]+)\]", code) == ["SIO_GPIO_IN"], "mem32 only read, the input register"
dry = code.split("async def dry_run")[1].split("\n    def ")[0].split("\n    async def ")[0]
assert "self.s" not in dry and "_switch" not in dry, "a dry run never touches S"
show = code.split("async def _take")[1].split("\n    async def ")[0]
assert show.index("self._rest(True)") < show.index("self._switch(1)") < show.index("self._send(frames)")
assert show.index("self._switch(0)") < show.index("self._rest(False)"), "pins to 0 only once S is back"
assert writer.SHOW_MS == (500, 10_000) and writer.CS_MAIN_BIT == 1 << 4
assert "self._take(" in code.split("async def show")[1].split("async def _take")[0]
# Brightness: DIM's own frame, read back by the reader as DIM's levels
assert writer.brightness_frame(0x70) == b"\x50\x70"
for level, name in ((0x20, "low"), (0x70, "medium"), (0xFF, "high")):
    s = screen.Screen()
    s.apply(bytearray(writer.brightness_frame(level)))
    assert s.brightness == name
for bad in (0, 256, -1):
    try:
        writer.brightness_frame(bad)
        raise AssertionError(bad)
    except ValueError:
        pass
samples = run(program, writer.words([writer.brightness_frame(0x70)]), 800)
halves = [s for s in samples for _ in (0, 1)]
words_back = bus_test.run(clocked_bus._program(2, 0), halves)
framer = clocked_bus.Framer()
got = [bytes(f) for f in (framer.feed(w) for w in words_back) if f is not None]
last = framer.close()
got += [bytes(last)] if last else []
assert got == [b"\x50\x70"], got
assert hold.WRITER_PINS == (7, 8, 9) and hold.S_PIN == 10
assert set(re.findall(r"set\(pins, (\d)\)", code)) <= {"0", "1", "3"}       # never clock low with chip select high
assert set(re.findall(r"pindirs, (\w+)", code)) == {"3", "invert"}, "pin directions: outputs only"
assert writer.SM_ID == 1 and writer.BACK_SM_ID == 8                         # not the IR's 0, the capture's 4, the reader's 5
p = open(os.path.join(FW, "ponte.py")).read()
assert re.search(r"def _writer\(\):\n\s+from writer import Writer", p) and 'start("writer", _writer)' in p
print("all good")
