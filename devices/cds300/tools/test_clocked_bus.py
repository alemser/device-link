#!/usr/bin/env python3
"""Runs clocked_bus.py's PIO program on the computer, against a bus drawn sample by sample, in both pin orders.

    python3 tools/test_clocked_bus.py

This file belongs to the shared base (firmware-base/): change it there and copy it with copy_base.py --all, never here.

A stand-in for MicroPython's rp2 records the program's instructions the way rp2.asm_pio does (the function's
globals swapped for the PIO words while it runs, twice), and a small interpreter of those instructions plays them
against the samples. Only the instructions the program uses are known to it.
"""

import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

STEPS_PER_SAMPLE = 16           # the PIO runs far faster than the bus: several instructions per 0.5 µs sample


def fake_rp2():
    """A module that looks enough like rp2 for _program(): asm_pio returns the list of instructions."""
    rp2 = types.ModuleType("rp2")
    rp2.PIO = types.SimpleNamespace(SHIFT_RIGHT=1, SHIFT_LEFT=0)

    def asm_pio(**kw):
        assert kw == {"in_shiftdir": 1, "out_shiftdir": 1}, kw      # the interpreter shifts right, both ways

        def dec(f):
            prog, labels = [], {}
            words = {name: name for name in ("pin", "pins", "null", "isr", "osr", "x", "y", "x_dec", "y_dec",
                                             "block")}
            words["invert"] = lambda src: ("invert", src)
            for op in ("wait", "mov", "push", "set", "jmp", "out", "in_"):
                words[op] = (lambda op: lambda *args: prog.append((op,) + args))(op)
            words["label"] = lambda name: labels.__setitem__(name, len(prog))
            words["wrap_target"] = lambda: labels.__setitem__("wrap_target", len(prog))
            words["wrap"] = lambda: None
            old = f.__globals__.copy()
            f.__globals__.clear()                   # as rp2.asm_pio does: the module's own names are gone in there
            f.__globals__.update(words)
            try:
                for _ in range(2):                  # two passes, as on the Pico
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


def run(program, samples):
    """The words the program pushes while `samples` (the three pins as bits 0-2, one value per tick) go by."""
    prog, labels = program
    pc, x, y, isr, osr, out = labels["wrap_target"], 0, 0, 0, 0, []
    for pins in samples:
        for _ in range(STEPS_PER_SAMPLE):
            cur, op = pc, prog[pc]
            pc = cur + 1 if cur + 1 < len(prog) else labels["wrap_target"]
            if op[0] == "wait":
                _, level, src, bit = op
                assert src == "pin"
                if (pins >> bit) & 1 != level:
                    pc = cur                        # stay on this instruction: nothing more happens this tick
                    break
            elif op[0] == "mov":
                _, dst, src = op
                if dst == "isr" and src == ("invert", "null"):
                    isr = 0xFFFFFFFF
                elif dst == "osr" and src == "pins":
                    osr = pins
                else:
                    raise AssertionError(op)
            elif op[0] == "push":
                out.append(isr)
                isr = 0
            elif op[0] == "set":
                assert op[1] == "y"
                y = op[2]
            elif op[0] == "out":
                _, dst, n = op
                assert 1 <= n <= 31, op                 # a count of 0 would mean 32 on the Pico
                val, osr = osr & ((1 << n) - 1), osr >> n
                if dst == "x":
                    x = val
                else:
                    assert dst == "null", op
            elif op[0] == "in_":
                _, src, n = op
                assert n == 1
                bit = (osr if src == "osr" else pins) & 1
                assert src in ("osr", "pins"), op
                isr = (isr >> 1) | (bit << 31)
            elif op[0] == "jmp":
                if len(op) == 2:
                    pc = labels[op[1]]
                elif op[1] == "pin":
                    if (pins >> JMP_BIT[0]) & 1:
                        pc = labels[op[2]]
                elif op[1] == "x_dec":
                    if x:
                        pc = labels[op[2]]
                    x = (x - 1) & 0xFFFFFFFF
                elif op[1] == "y_dec":
                    if y:
                        pc = labels[op[2]]
                    y = (y - 1) & 0xFFFFFFFF
                else:
                    raise AssertionError(op)
            else:
                raise AssertionError(op)
    return out


JMP_BIT = [0]                   # the chip select's bit, as the state machine's jmp_pin


def bus(frames, cs, data, cut=None):
    """Samples (0.5 µs each) of `frames` (lists of bytes) on a bus resting with chip select and clock high, the
    clock on bit 1, chip select on bit `cs` and data on bit `data`. `cut`: bits after which the last frame's chip
    select rises early."""
    CLK = 1 << 1
    idle = (1 << cs) | CLK
    out = [idle] * 40
    for k, frame in enumerate(frames):
        sent = 0
        out += [CLK] * 20                                   # chip select falls, the clock still high
        for byte in frame:
            for i in range(8):
                if cut is not None and k == len(frames) - 1 and sent == cut:
                    break
                d = ((byte >> i) & 1) << data               # LSB first
                out += [d] * 27                             # clock low 13.5 µs, the data already there
                out += [CLK | d] * 12                       # clock high 6 µs: the bit is taken on this edge
                sent += 1
            out += [CLK] * 60                               # between bytes the clock rests high
        out += [idle] * 26                                  # the 13 µs high between two transfers
    return out + [idle] * 40


sys.modules["rp2"] = fake_rp2()
import clocked_bus   # noqa: E402

LINE1 = [0x90, 0x00] + list(b"      EPAT      ")
LINE2 = [0x10, 0x00] + [0x20] * 16
BRIGHT = [0x50, 0x70]
M = clocked_bus.MARKER


def words(frames):
    out = []
    for f in frames:
        out += [M] + [b << 24 for b in f]
    return out


for cs, data in ((0, 2), (2, 0)):
    program = clocked_bus._program(cs, data)
    JMP_BIT[0] = cs
    # The data instruction never shifts by 0 (that would be 32 on the Pico): checked inside run() on every out.
    got = run(program, bus([LINE1, LINE2, BRIGHT], cs, data))
    assert got == words([LINE1, LINE2, BRIGHT]), (cs, data, [hex(w) for w in got[:6]])
    # A frame cut after 11 bits: the whole byte is kept, the partial one dropped, and the next frame is clean.
    got = run(program, bus([LINE1, BRIGHT], cs, data, cut=11) + bus([LINE2], cs, data))
    assert got == words([LINE1, BRIGHT[:1], LINE2]), (cs, data, [hex(w) for w in got[-22:]])
    # The framer gives the lines back.
    framer, frames = clocked_bus.Framer(18), []
    for w in run(program, bus([LINE1, LINE2], cs, data)):
        f = framer.feed(w)
        if f is not None:
            frames.append(list(f))
    assert frames == [LINE1, LINE2], frames

# With the pins the other way round, the same bus reads as noise or nothing: the orders are not interchangeable.
JMP_BIT[0] = 0
assert run(clocked_bus._program(0, 2), bus([LINE1], 2, 0)) != words([LINE1])

print("ok")
