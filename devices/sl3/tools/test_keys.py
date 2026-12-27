#!/usr/bin/env python3
"""Tests the wires' side of the bridge (firmware/keys.py, lines.py) against a fake RP2350: the PIO program is run
instruction by instruction against a made-up key scan, and every pad is watched.

    python3 tools/test_keys.py

What must hold (docs/plan.md, "Safety"): no line of the turntable's is ever driven low; a key's line is high only while its
scan line is; the state's pins are never outputs; the key lines' input buffers are off but while they are read.
"""

import os
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))

PADS = 0x40038000
IN_HIGH = "in, high"
now = [0]
time.ticks_ms = lambda: now[0]
time.ticks_diff = lambda a, b: a - b


class Chip:
    """The pins as the outside sees them, and the two state machines."""

    def __init__(self):
        self.outside = {}               # GPIO: the level the turntable gives it
        self.buffer = {}                # GPIO: its input buffer
        self.output = set()             # GPIOs the PIO drives now (always high: see set_init)
        self.machines = {}
        self.late = set()               # lines still driven after their scan pulse, while a release was being prepared


chip = Chip()
RELEASE = 0xE080                        # what the real assembler makes of set(pindirs, 0)


def asm_pio_encode(text, sideset_count):
    assert (text, sideset_count) == ("set(pindirs, 0)", 0)
    return RELEASE


class Ptr32:
    """What native code sees at an address: the pins' levels, the clock and the pads."""
    look = None

    def __init__(self, address):
        self.address = address

    def __getitem__(self, i):
        if self.address + 4 * i == 0x400B0028:
            return now[0]
        assert self.address + 4 * i == 0xD0000004
        self.look()
        return sum(chip.outside.get(n, 0) << n for n in range(30) if chip.buffer.get(n))

    def __setitem__(self, i, value):
        Mem32()[self.address + 4 * i] = value


class Mem32:
    def __setitem__(self, address, value):
        assert value == 0x40, "only the input buffer's bit"
        offset = address - PADS
        chip.buffer[((offset & 0xFFF) - 4) // 4] = {0x2000: True, 0x3000: False}[offset & 0xF000]


class Pin:
    IN, OUT, PULL_UP, IRQ_RISING, IRQ_FALLING = "in", "out", "up", 8, 4

    def __init__(self, n, mode=None, pull=None):
        assert mode in (None, self.IN), "GPIO %d made an output" % n
        self.n, self.pull = n, pull
        if mode is not None:
            chip.buffer[n] = True

    def value(self, *new):
        assert not new, "GPIO %d driven" % self.n
        assert chip.buffer.get(self.n), "GPIO %d read with its input buffer off" % self.n
        return chip.outside.get(self.n, 1 if self.pull == self.PULL_UP else 0)

    def irq(self, handler, trigger):
        self.handler, self.trigger = handler, trigger

    def goes(self, level):
        """The turntable moves the line."""
        chip.outside[self.n] = level
        if getattr(self, "trigger", None) == (self.IRQ_RISING if level else self.IRQ_FALLING):
            self.handler(self)


class ADC:
    def __init__(self, n):
        self.n = n

    def read_u16(self):
        return int(chip.outside.get(self.n, 0) / 3.3 * 65535)


class StateMachine:
    def __init__(self, number):
        self.running = False
        chip.machines[number] = self

    def init(self, program, in_base, set_base):
        assert not self.running, "set up while running"
        assert program["set_init"] == IN_HIGH
        self.code, self.top, self.end = program["code"], program["top"], program["end"]
        self.scan, self.line = in_base.n, set_base.n
        self.pc, self.wait = self.top, 0
        chip.output.discard(self.line)
        chip.buffer[self.line] = True   # as pio_gpio_init() does

    def active(self, on):
        self.running = bool(on)

    def exec(self, what):
        if isinstance(what, str):       # the assembler, in Python, in the middle of things: the scan goes on meanwhile
            what = asm_pio_encode(what, 0)
            if chip.output:
                chip.outside[self.scan] = 0
                chip.late.update(chip.output)
        assert what == RELEASE
        chip.output.discard(self.line)

    def step(self):
        """One cycle."""
        if not self.running:
            return
        if self.wait:
            self.wait -= 1
            return
        op, a, delay = self.code[self.pc]
        if op == "wait":
            assert chip.buffer[self.scan]
            if chip.outside.get(self.scan, 0) != a:
                return
        elif a:
            chip.output.add(self.line)
        else:
            chip.output.discard(self.line)
        self.wait = delay
        assert self.pc <= self.end, "ran past the program's end"
        self.pc = self.top if self.pc == self.end else self.pc + 1


def asm_pio(set_init):
    """Collects what the program's function says, as MicroPython's assembler does."""
    def wrap_it(f):
        out = {"set_init": set_init, "code": [], "top": 0, "end": None}

        class Op:
            def __init__(self, *words):
                self.at = len(out["code"])
                out["code"].append(words + (0,))

            def __getitem__(self, delay):
                out["code"][self.at] = out["code"][self.at][:2] + (delay,)

        def set_(target, value):
            assert target == "pindirs", "the output's value is never changed"
            return Op("set", value)

        def wait(value, source, index):
            assert (source, index) == ("pin", 0)
            return Op("wait", value)

        f.__globals__.update(set=set_, wait=wait, pindirs="pindirs", pin="pin",
                             wrap_target=lambda: out.update(top=len(out["code"])),
                             wrap=lambda: out.update(end=len(out["code"]) - 1))
        f()
        for name in ("set", "wait", "pindirs", "pin", "wrap_target", "wrap"):
            del f.__globals__[name]
        return out
    return wrap_it


sys.modules["machine"] = types.SimpleNamespace(Pin=Pin, ADC=ADC, mem32=Mem32())
sys.modules["rp2"] = types.SimpleNamespace(asm_pio=asm_pio, asm_pio_encode=asm_pio_encode, StateMachine=StateMachine,
                                           PIO=types.SimpleNamespace(IN_HIGH=IN_HIGH))
sys.modules["micropython"] = types.SimpleNamespace(viper=lambda f: f, const=lambda n: n)
import keys   # noqa: E402
keys.ptr32 = Ptr32
import lines  # noqa: E402

LINES = (keys.AI2, keys.AI3)
SCAN = (keys.CO7, keys.CO6, keys.CO5)
PULSE = 200                             # cycles, standing for the 0.6 ms pulse


def scan(each=None, turns=3, gap=0):
    """The walking pulse. Returns {(scan line, input line): cycles driven}, and checks what may never happen."""
    driven = {}
    for _ in range(turns):
        for co in SCAN + (None,):
            for c in SCAN:
                chip.outside[c] = int(c == co)
            for cycle in range(PULSE):
                for number in sorted(chip.machines):
                    chip.machines[number].step()
                for line in chip.output:
                    assert line in LINES, "GPIO %d driven" % line
                    if cycle > 2:           # the pulse ended: two cycles to let go
                        assert co is not None, "driven with no scan line high"
                        driven[(co, line)] = driven.get((co, line), 0) + 1
                if each:
                    each(cycle)
    return driven


k = keys.Keys()
assert not chip.output and all(chip.buffer[n] is False for n in LINES), "released, and not listening, from the start"
assert scan() == {}

# Each key drives its own line, during its own scan pulse, for nearly all of it.
for name, joint in keys.KEYS.items():
    k.press(name)
    assert k.down == name and all(chip.buffer[n] is False for n in LINES)
    driven = scan()
    assert list(driven) == [joint], (name, driven)
    assert driven[joint] > 3 * PULSE * 0.9, driven
    k.release()
    assert not chip.output and k.down is None
    assert scan() == {}, name
assert k.presses == 4

# Let go in the middle of a pulse: released at once.
k.press("stop")
for c in SCAN:
    chip.outside[c] = int(c == keys.CO5)
machine = chip.machines[keys.KEY_SM]
machine.pc = machine.top
chip.outside[keys.CO5] = 0
for _ in range(5):
    machine.step()
chip.outside[keys.CO5] = 1
for _ in range(20):
    machine.step()
assert chip.output == {keys.AI3}
k.release()
assert not chip.output and not chip.late, "driven past its pulse, the line is the next key's (repeat let go was a stop, 2026-12-27)"

# A speed held, and a key pressed meanwhile on the same line: both get through, and the speed stays when the key goes.
for speed, joint in keys.SPEEDS.items():
    k.hold_speed(speed)
    assert set(scan()) == {joint}
    for name, other in keys.KEYS.items():
        k.press(name)
        driven = scan()
        assert set(driven) == {joint, other}, (speed, name, driven)
        assert min(driven.values()) > 3 * PULSE * 0.9, driven
        k.release()
    assert set(scan()) == {joint}
k.hold_speed(None)
assert k.speed is None and scan() == {}

# The turntable's own selector, read during its scan pulse: `co7` is that line's level at each look, the last one staying.
def selector(stands, co7):
    levels = list(co7)

    def look():
        now[0] += 50
        chip.outside[keys.CO7] = high = levels.pop(0) if len(levels) > 1 else levels[0]
        chip.outside[keys.AI2], chip.outside[keys.AI3] = high * (stands == 33), high * (stands == 45)

    Ptr32.look = staticmethod(look)
    try:
        return k.selector()
    finally:
        assert not chip.buffer[keys.AI2] and not chip.buffer[keys.AI3]


for stands in (33, 45, "auto"):
    assert selector(stands, (0, 0, 1, 1)) == stands
    assert selector(stands, (1, 1, 0, 1, 1)) == stands, "a pulse already going on is let pass"
    assert selector(stands, (0, 1, 0, 0, 0, 0, 1, 1)) == stands, "over before it was read: the next one"
assert selector(33, (0,)) is None and selector(33, (1,)) is None, "no scan"
chip.outside[keys.CO7] = 0

# The state's lines: read, never driven (Pin checks), their buffers off in between but for the arm's three.
got = []


class Table:
    transport, at_rest = None, False

    def update(self, ms, levels, speed_v, pulses):
        got.append((levels, speed_v, pulses))
        return False

    def published(self):
        return {}


table = Table()
reader = lines.Lines(table, None, None)
chip.outside.update({2: 0, 3: 1, 4: 1, 5: 0, 7: 1, 8: 0, 9: 1, 26: 0.7, 27: 2.25})
reader.sample()
levels, speed_v, _ = got[-1]
assert levels == {"playing": 0, "rest": 1, "arm_in": 1, "arm_out": 0, "record": 1, "repeat": 0, "size": 1}, levels
assert abs(speed_v - 0.7) < 0.01 and abs(reader.point_max_v - 2.25) < 0.01
assert [n for n in (2, 3, 4, 5, 6, 7, 8, 9) if chip.buffer[n]] == [4, 5, 6]
assert reader.playing.pull == Pin.PULL_UP and not [p for _, p, _ in reader.levels if p.pull]
# The arm's pulses. A drive's burst is often over before the motor's next pulse: a step out on 2026-12-27 counted as in.


def turn(times):
    for _ in range(times):
        reader.pulse.goes(1)
        reader.pulse.goes(0)


def burst(line):
    line.goes(0)
    line.goes(1)


reader.arm_out.goes(1)
burst(reader.arm_in)
turn(5)
burst(reader.arm_out)
turn(2)
assert reader.pulses == 3, reader.pulses
reader.arm_in.goes(0)
turn(4)
reader.arm_in.goes(1)
turn(1)                                 # running on
assert reader.pulses == 8 and reader.read()["pulses"] == 8 and len(reader.read()["log"]) == 7
reader.sample()
assert got[-1][2] == 8, "handed to the state reader"
table.at_rest = True
reader.sample()
assert reader.pulses == 0
print("all good")
