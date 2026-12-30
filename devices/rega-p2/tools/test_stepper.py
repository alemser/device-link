#!/usr/bin/env python3
"""Plays stepper.py's PIO program on the computer and looks at the pulses the board would get.

    python3 tools/test_stepper.py
"""

import json
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bench"))

now = 0         # us
pins = {}       # GP number: level
log = []        # (us, GP number, level), at every change
fault = False


def level(gp, value):
    if pins.get(gp) != value:
        pins[gp] = value
        log.append((now, gp, value))


class Pin:
    OUT, OPEN_DRAIN, PULL_UP = "out", "open drain", "pull up"

    def __init__(self, gp, mode, pull=None, value=0):
        self.gp, self.mode = gp, mode
        self.value(value)

    def value(self, v=None):
        if v is None:
            return 0 if fault and self.mode == Pin.OPEN_DRAIN else pins[self.gp]
        level(self.gp, int(v))


class Instruction(list):
    def __getitem__(self, i):
        if isinstance(i, int) and len(self) == 1:       # set(...)[7]: the delay is asked for once, while it is written
            self.append(i)
            return self
        return super().__getitem__(i)


def asm_pio(**kw):
    assert kw == {"set_init": 0, "out_shiftdir": 1, "fifo_join": 1}, kw

    def program(f):
        prog, labels = [], {}

        def op(name):
            return lambda *args: prog.append(Instruction([(name, *args)])) or prog[-1]
        words = {w: w for w in ("block", "x", "y", "isr", "pins", "x_dec", "y_dec")}
        words.update({name: op(name) for name in ("pull", "out", "set", "mov", "jmp")}, label=lambda n: labels.__setitem__(n, len(prog)))
        exec(f.__code__, words)
        return [(*i[:1], i[1] if len(i) > 1 else 0) for i in prog], labels
    return program


class StateMachine:
    """Plays each word as soon as it is put: what matters here is the pulses, not the queue."""

    def __init__(self, n, program, freq, set_base):
        self.prog, self.labels = program
        self.us, self.gp, self.on = 1_000_000 / freq, set_base.gp, 0
        level(self.gp, 0)

    def active(self, on):
        self.on = on

    def tx_fifo(self):
        return 0

    def put(self, word):
        global now
        assert self.on and 0 <= word < 1 << 32, word
        pc, x, y, isr, osr = 1, 0, 0, 0, word           # after the pull, which has this word
        assert self.prog[0][0] == ("pull", "block")
        while pc < len(self.prog):
            (name, *a), delay = self.prog[pc]
            pc += 1
            if name == "out":
                value, osr = osr & (1 << a[1]) - 1, osr >> a[1]
                x, isr = (value, isr) if a[0] == "x" else (x, value)
            elif name == "mov":
                assert a == ["y", "isr"]
                y = isr
            elif name == "set":
                level(self.gp, a[1])
            elif name == "jmp":
                count = x if a[0] == "x_dec" else y
                if a[0] == "y_dec" and self.labels[a[1]] == pc - 1:     # it only waits: all its turns at once
                    now += self.us * count
                    count = 0
                if count:
                    pc = self.labels[a[1]]
                if a[0] == "x_dec":
                    x = count - 1
                else:
                    y = count - 1
            now += self.us * (1 + delay)


def sleep(us):
    global now
    now += us


rp2 = types.ModuleType("rp2")
rp2.PIO = types.SimpleNamespace(OUT_LOW=0, SHIFT_RIGHT=1, JOIN_TX=1)
rp2.asm_pio, rp2.StateMachine = asm_pio, StateMachine
machine = types.ModuleType("machine")
machine.Pin = Pin
sys.modules.update(rp2=rp2, machine=machine)

import stepper                                          # noqa: E402

stepper.time = types.SimpleNamespace(sleep_ms=lambda ms: sleep(ms * 1000), sleep_us=sleep)
STEP, DIR, RST, EN = 2, 3, 4, 5


def rises(gp=STEP):
    return [t for t, g, v in log if g == gp and v]


def fresh():
    log.clear()
    pins.clear()
    return stepper.Stepper(STEP, DIR, RST, EN)


def test_wakes_in_sixteenths():
    fresh()
    woke = log.index(next(e for e in log if e[1:] == (RST, 1)))
    before = {g: v for _, g, v in log[:woke]}
    assert before == {EN: 0, RST: 0, STEP: 1, DIR: 1}, before
    assert log[woke + 1][1:] == (STEP, 0) and log[woke + 1][0] > log[woke][0]       # it falls later: not a step


def test_every_pulse_arrives():
    for steps, steps_s, ramp_s in ((1, 10, 1), (7, 530, 0.5), (1000, 530, 0.5), (-1000, 900, 0.05), (2000, 100, 0.5)):
        s = fresh()
        log.clear()
        s.turn(steps, steps_s, ramp_s)
        at = rises()
        assert len(at) == abs(steps) * stepper.MICROSTEPS, (steps, len(at))
        assert pins[DIR] == (steps > 0) and pins[EN] == 0 and pins[STEP] == 0
        on, off = rises(EN)[0], [t for t, g, v in log if g == EN and not v][-1]
        assert on < at[0] and at[-1] < off              # the board is on for all of them


def test_speed_goes_up_and_down():
    s = fresh()
    log.clear()
    s.turn(1000, 530, 0.5)
    at = rises()
    speed = [1_000_000 / (b - a) / stepper.MICROSTEPS for a, b in zip(at, at[1:])]
    assert speed[0] < 20 and speed[-1] < 40, (speed[0], speed[-1])
    assert abs(max(speed) - 530) < 5, max(speed)
    # No jump of speed larger than two segments of the ramp: this is what would be felt as a jerk.
    most = 2 * 530 / 0.5 * stepper.SEGMENT_MS / 1000
    assert max(abs(b - a) for a, b in zip(speed, speed[1:])) < most
    seconds = (at[-1] - at[0]) / 1_000_000
    assert abs(seconds - (1000 / 530 + 0.5)) < 0.1, seconds


def test_lets_go_when_stopped():
    s = fresh()
    real, s.sm.put = s.sm.put, lambda word: (_ for _ in ()).throw(KeyboardInterrupt)
    try:
        s.turn(100, 100, 0.5)
        raise AssertionError("not interrupted")
    except KeyboardInterrupt:
        assert pins[EN] == 0 and not s.sm.on


def test_fault_and_bad_speeds_are_refused():
    global fault
    s = fresh()
    log.clear()
    fault = True
    try:
        for steps_s, wrong in ((100, OSError), (901, ValueError), (0, ValueError)):
            fault = wrong is OSError
            try:
                s.turn(10, steps_s, 0.5)
                raise AssertionError(steps_s)
            except wrong:
                assert not rises() and pins[EN] == 0, steps_s
    finally:
        fault = False


def test_same_motor_as_the_drawing():
    link = json.load(open(os.path.join(HERE, "..", "model", "linkage.json")))
    assert abs(360 / stepper.STEPS_PER_TURN - link["step_deg"]) < 1e-9


def test_bench_runs_and_comes_back():
    import bench
    for name in ("slow", "speeds", "ramps", "back_and_forth"):
        log.clear()
        pins.clear()
        started = now
        getattr(bench, name)()
        assert (now - started) / 1e6 < 60, name
    ends = [v for _, g, v in log if g == DIR]
    assert set(ends) == {0, 1} and len(rises()) > 0


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
